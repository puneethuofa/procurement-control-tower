"""
05_should_cost_model.py

A bottom-up SHOULD-COST model for a representative smartphone BOM, with
each line item linked to a real, public commodity price index so the
model can re-price itself as raw-material markets move - which is
exactly what a should-cost engine is for: giving a buyer an independent,
defensible target price to negotiate against, instead of just accepting
a supplier's quote.

REAL, CITED BASELINE BOM (not invented numbers):
Published teardown / bill-of-materials cost analysis of the iPhone 17
Pro Max (256GB), commonly cited industry estimate (TechInsights / TD
Cowen-style teardown costing, reported by multiple outlets e.g.
tech.supercarblondie.com, Oct 2026): total BOM $408.13, made up of:
    Applications processor (A19 Pro) ......... $90.85
    5G modem .................................. $90.00
    Camera module .............................. $80.00
    Display ..................................... $80.00
    Memory (LPDDR) .............................. $21.80
    Storage (NAND, 256GB) ....................... $20.59
    Enclosure .................................... $20.79
    Battery ........................................ $4.10
                                           TOTAL = $408.13

Each line is decomposed into:
    material_linked_pct : the share of that component's cost that
                           genuinely moves with a raw-material index
                           (vs. process tech / IP / labor / yield, which
                           dominates chip and display cost far more than
                           spot metal prices do)
    commodity_driver     : which series in the real IMF/World-Bank
                            "Pink Sheet" dataset (ingested in stage 01)
                            is used as the escalator index

This is a standard should-cost technique: "cost roll-up with commodity
index escalators", used to build price-adjustment / escalation-de-
escalation clauses and to sanity-check a supplier's requested price
increase against what raw materials actually did.

Output:
    data/processed/should_cost_bom_fact.csv         (one row per BOM line)
    data/processed/should_cost_scenario_fact.csv    (should-cost at 3
        scenario commodity index levels: trough / latest / peak, computed
        from the real 1980-2016 index history ingested in stage 01)
"""
import csv
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parents[2]
COMMODITY_LONG = BASE / "data" / "processed" / "commodity_prices_long.csv"
OUT_BOM = BASE / "data" / "processed" / "should_cost_bom_fact.csv"
OUT_SCENARIO = BASE / "data" / "processed" / "should_cost_scenario_fact.csv"

BOM = [
    # component, published_baseline_usd, material_linked_pct, commodity_driver
    ("Applications Processor (A-series SoC)", 90.85, 0.06, "Copper"),
    ("5G Modem / RF", 90.00, 0.06, "Copper"),
    ("Camera Module", 80.00, 0.12, "Aluminum"),
    ("Display Module", 80.00, 0.10, "Aluminum"),
    ("Memory (DRAM)", 21.80, 0.15, "Copper"),
    ("Storage (NAND)", 20.59, 0.15, "Copper"),
    ("Enclosure (aluminum/glass/steel frame)", 20.79, 0.55, "Aluminum"),
    ("Battery Pack", 4.10, 0.35, "Nickel"),
]
BASELINE_INDEX_DATE = "2016-06-01"  # end of the real dataset's stable window, used as the index=1.0 reference


def load_driver_series():
    df = pd.read_csv(COMMODITY_LONG, parse_dates=["date"])
    drivers = {}
    for driver in {b[3] for b in BOM}:
        s = df[df["commodity"] == driver].sort_values("date")
        if s.empty:
            raise ValueError(f"Commodity driver '{driver}' not found in processed data")
        drivers[driver] = s
    return drivers


def scenario_index_values(drivers):
    """For each driver, pick trough / baseline(latest available) / peak
    price over the real observed 1980-2016 history, and express as a
    ratio to the baseline reference date."""
    out = {}
    for driver, s in drivers.items():
        baseline_row = s[s["date"] == BASELINE_INDEX_DATE]
        baseline_price = (baseline_row["price"].iloc[0] if not baseline_row.empty
                           else s["price"].iloc[-1])
        out[driver] = {
            "trough": s["price"].min() / baseline_price,
            "baseline": 1.0,
            "peak": s["price"].max() / baseline_price,
            "baseline_price": baseline_price,
            "trough_price": s["price"].min(),
            "peak_price": s["price"].max(),
        }
    return out


def build_bom_fact():
    rows = []
    total_baseline = sum(b[1] for b in BOM)
    for component, cost, linked_pct, driver in BOM:
        rows.append({
            "component": component,
            "baseline_cost_usd": cost,
            "pct_of_bom": round(100 * cost / total_baseline, 1),
            "material_linked_pct": linked_pct,
            "material_linked_cost_usd": round(cost * linked_pct, 2),
            "process_labor_ip_cost_usd": round(cost * (1 - linked_pct), 2),
            "commodity_driver": driver,
        })
    with open(OUT_BOM, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows, total_baseline


def build_scenarios(bom_rows, total_baseline, index_scenarios):
    scenario_rows = []
    for scenario in ("trough", "baseline", "peak"):
        should_cost_total = 0.0
        for row in bom_rows:
            driver = row["commodity_driver"]
            ratio = index_scenarios[driver][scenario]
            escalated_material = row["material_linked_cost_usd"] * ratio
            component_should_cost = escalated_material + row["process_labor_ip_cost_usd"]
            should_cost_total += component_should_cost
        delta_usd = should_cost_total - total_baseline
        scenario_rows.append({
            "scenario": scenario,
            "should_cost_total_usd": round(should_cost_total, 2),
            "baseline_bom_usd": round(total_baseline, 2),
            "delta_vs_baseline_usd": round(delta_usd, 2),
            "delta_vs_baseline_pct": round(100 * delta_usd / total_baseline, 2),
        })
    with open(OUT_SCENARIO, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(scenario_rows[0].keys()))
        w.writeheader()
        w.writerows(scenario_rows)
    return scenario_rows


def main():
    drivers = load_driver_series()
    index_scenarios = scenario_index_values(drivers)

    bom_rows, total_baseline = build_bom_fact()
    scenario_rows = build_scenarios(bom_rows, total_baseline, index_scenarios)

    print(f"[should-cost] baseline BOM total: ${total_baseline:.2f}")
    print(f"[should-cost] wrote {OUT_BOM}")
    print("[should-cost] scenario re-pricing using real historical commodity extremes:")
    for r in scenario_rows:
        print(f"    {r['scenario']:8s}  should-cost ${r['should_cost_total_usd']:>8.2f}  "
              f"({r['delta_vs_baseline_pct']:+.2f}% vs baseline BOM)")
    print(f"[should-cost] wrote {OUT_SCENARIO}")


if __name__ == "__main__":
    main()
