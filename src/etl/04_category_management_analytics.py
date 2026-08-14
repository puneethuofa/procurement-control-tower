"""
04_category_management_analytics.py

Builds the category-management fact tables:
    1. Category spend estimate  (data/processed/category_spend_fact.csv)
    2. ABC classification       (same file, 'abc_class' column)
    3. Supplier/country concentration risk - Herfindahl-Hirschman Index
       (data/processed/category_concentration_fact.csv)
    4. Kraljic portfolio positioning (spend impact x supply risk)
       (data/processed/kraljic_matrix_fact.csv)

REAL anchor data used:
  - Apple FY2023 Products cost of sales = $189,282M
    (Apple Inc. 2023 Form 10-K, Consolidated Statements of Operations,
     filed with the SEC: https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000320193)
  - Apple FY2023 net sales by product line (iPhone $200,583M, Mac $29,357M,
    iPad $28,300M, Wearables/Home/Accessories $39,845M) - same 10-K.
  - The 187 real suppliers + category taxonomy from stages 02-03.

METHODOLOGY NOTE: Apple does not disclose spend-by-category. To turn the
real $189.28B Products COGS figure into a category-level spend estimate
usable for ABC / Kraljic analysis, category cost SHARE is estimated from
publicly published iPhone teardown / BOM cost analyses (TechInsights /
TD Cowen iPhone 17 Pro Max BOM: processor 22.3%, RF/modem 22.1%, camera
19.6%, display 19.6%, memory 5.3%, storage 5.0%, enclosure 5.1%, battery
1.0% of a $408.13 BOM) blended with supplier headcount-per-category as a
secondary weighting signal for categories a BOM teardown doesn't itemize
(materials, packaging, EMS labor). This mirrors how a should-cost /
category management analyst actually works when a company won't publish
internal spend-by-category: build the estimate from the best public
proxies, and label it as an estimate, not a disclosed figure.
"""
import csv
from pathlib import Path
from collections import defaultdict

BASE = Path(__file__).resolve().parents[2]
SUPPLIER_DIM = BASE / "data" / "processed" / "supplier_dim.csv"
LOC_FACT = BASE / "data" / "processed" / "apple_supplier_locations.csv"
OUT_SPEND = BASE / "data" / "processed" / "category_spend_fact.csv"
OUT_CONC = BASE / "data" / "processed" / "category_concentration_fact.csv"
OUT_KRALJIC = BASE / "data" / "processed" / "kraljic_matrix_fact.csv"

# REAL, cited figure - Apple FY2023 10-K
APPLE_FY2023_PRODUCTS_COGS_USD_M = 189_282

# Category cost-share weights, derived from published BOM teardown %
# splits (see module docstring). Categories not itemized in a teardown
# (materials, packaging, metals, EMS assembly labor, "other") are given
# a residual share proportional to their real supplier headcount, so the
# weights still sum to 1.0 and are traceable to a documented method.
BOM_DERIVED_SHARE = {
    "Semiconductors & ICs": 0.278,       # Applications processor (22.3%) + modem/RF (5.5% slice), both fabbed/sold by chip suppliers already tagged in this category
    "Camera & Optics": 0.196,
    "Display": 0.196,
    "Memory & Storage": 0.103,           # DRAM 5.3% + NAND 5.0%
    "Enclosure & Precision Machining": 0.051,
    "Battery & Power Management": 0.010,
}
BOM_DERIVED_TOTAL = sum(BOM_DERIVED_SHARE.values())  # ~0.834
RESIDUAL_SHARE = 1.0 - BOM_DERIVED_TOTAL             # remainder for non-itemized categories


def load_supplier_dim():
    with open(SUPPLIER_DIM, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_locations():
    with open(LOC_FACT, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def build_category_spend(supplier_dim):
    cat_supplier_count = defaultdict(int)
    for r in supplier_dim:
        cat_supplier_count[r["category"]] += 1

    non_bom_categories = [c for c in cat_supplier_count if c not in BOM_DERIVED_SHARE]
    non_bom_supplier_total = sum(cat_supplier_count[c] for c in non_bom_categories)

    shares = dict(BOM_DERIVED_SHARE)
    for c in non_bom_categories:
        shares[c] = RESIDUAL_SHARE * (cat_supplier_count[c] / non_bom_supplier_total)

    rows = []
    for category, share in sorted(shares.items(), key=lambda kv: -kv[1]):
        spend_usd_m = round(APPLE_FY2023_PRODUCTS_COGS_USD_M * share, 1)
        rows.append({
            "category": category,
            "supplier_count": cat_supplier_count.get(category, 0),
            "estimated_cost_share_pct": round(share * 100, 2),
            "estimated_annual_spend_usd_millions": spend_usd_m,
        })

    # ABC classification by cumulative spend share (A = top 80%, B = next 15%, C = last 5%)
    rows.sort(key=lambda r: -r["estimated_annual_spend_usd_millions"])
    total = sum(r["estimated_annual_spend_usd_millions"] for r in rows)
    cum = 0.0
    for r in rows:
        cum += r["estimated_annual_spend_usd_millions"]
        cum_pct = cum / total
        r["cumulative_spend_pct"] = round(cum_pct * 100, 1)
        r["abc_class"] = "A" if cum_pct <= 0.80 else ("B" if cum_pct <= 0.95 else "C")

    return rows


def herfindahl(shares):
    """HHI on percentage shares (0-100 scale). >2500 = highly concentrated."""
    return round(sum((s) ** 2 for s in shares), 1)


def build_concentration(supplier_dim):
    by_category = defaultdict(list)
    for r in supplier_dim:
        by_category[r["category"]].append(r)

    rows = []
    for category, suppliers in by_category.items():
        n = len(suppliers)
        # naive equal-weight HHI proxy across suppliers in the category
        # (a real system would weight by $ spend per supplier; here spend
        # per supplier isn't disclosed, so this documents supplier-count
        # concentration, a standard first-pass category-risk screen)
        supplier_share = 100.0 / n
        supplier_hhi = herfindahl([supplier_share] * n)

        country_counts = defaultdict(int)
        for s in suppliers:
            for c in s["countries"].split("; "):
                country_counts[c] += 1
        total_sites = sum(country_counts.values())
        country_shares = [100.0 * v / total_sites for v in country_counts.values()]
        country_hhi = herfindahl(country_shares)
        top_country = max(country_counts, key=country_counts.get)
        top_country_pct = round(100.0 * country_counts[top_country] / total_sites, 1)

        rows.append({
            "category": category,
            "supplier_count": n,
            "supplier_hhi": supplier_hhi,
            "country_hhi": country_hhi,
            "top_country": top_country,
            "top_country_site_share_pct": top_country_pct,
            "risk_flag": "HIGH" if (country_hhi > 4000 or n <= 3) else
                         ("MEDIUM" if (country_hhi > 2500 or n <= 6) else "LOW"),
        })

    rows.sort(key=lambda r: -r["country_hhi"])
    return rows


def build_kraljic(spend_rows, concentration_rows):
    conc_by_cat = {r["category"]: r for r in concentration_rows}
    spend_values = [r["estimated_annual_spend_usd_millions"] for r in spend_rows]
    spend_median = sorted(spend_values)[len(spend_values) // 2]

    rows = []
    for s in spend_rows:
        cat = s["category"]
        conc = conc_by_cat.get(cat, {})
        risk_score = conc.get("country_hhi", 0)
        risk_high = risk_score > 3000
        spend_high = s["estimated_annual_spend_usd_millions"] >= spend_median

        if spend_high and risk_high:
            quadrant = "Strategic"
        elif spend_high and not risk_high:
            quadrant = "Leverage"
        elif not spend_high and risk_high:
            quadrant = "Bottleneck"
        else:
            quadrant = "Non-Critical"

        rows.append({
            "category": cat,
            "estimated_annual_spend_usd_millions": s["estimated_annual_spend_usd_millions"],
            "supply_risk_hhi": risk_score,
            "kraljic_quadrant": quadrant,
            "recommended_strategy": {
                "Strategic": "Partner / dual-source, long-term agreements, joint cost roadmaps",
                "Leverage": "Competitive bidding, consolidate volume for price leverage",
                "Bottleneck": "Secure supply, qualify alternates, safety stock",
                "Non-Critical": "Simplify ordering, reduce transaction cost",
            }[quadrant],
        })
    rows.sort(key=lambda r: -r["estimated_annual_spend_usd_millions"])
    return rows


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main():
    supplier_dim = load_supplier_dim()

    spend_rows = build_category_spend(supplier_dim)
    write_csv(OUT_SPEND, spend_rows)

    concentration_rows = build_concentration(supplier_dim)
    write_csv(OUT_CONC, concentration_rows)

    kraljic_rows = build_kraljic(spend_rows, concentration_rows)
    write_csv(OUT_KRALJIC, kraljic_rows)

    print("[category-mgmt] Category spend (top 5):")
    for r in spend_rows[:5]:
        print(f"    {r['category']:35s} ${r['estimated_annual_spend_usd_millions']:>9,.1f}M  "
              f"class {r['abc_class']}  ({r['supplier_count']} suppliers)")
    print(f"[category-mgmt] wrote {OUT_SPEND}")
    print(f"[category-mgmt] wrote {OUT_CONC}")
    print(f"[category-mgmt] wrote {OUT_KRALJIC}")


if __name__ == "__main__":
    main()
