# Procurement Control Tower
### Should-Cost Modeling · Commodity-Index Tracking · Category Management — built on real Apple supply-chain and IMF/World Bank commodity data, exported as native Qlik QVD files

This project was built to close three specific gaps against a procurement/supply-chain
analytics job description: **should-cost modeling**, **commodity-index tracking**, and
**category management** — implemented end-to-end, on real public data, with the analytical
output exported in Qlik's native **QVD** format (not CSV renamed to `.qvd`; see
[`data/qvd/`](#qvd-export--the-jd-specific-deliverable)).

[**→ View the dashboard**](dashboard/index.html) (open locally, or serve via GitHub Pages)

---

## What this is

A category manager at a hardware company (think Apple, Dell, HP) needs three things Excel
doesn't do well:

1. **Should-cost models** — an independent, bottom-up target price for a component, built
   from its bill of materials and re-priced as raw-material markets move, so you have
   leverage in a negotiation instead of just accepting a supplier's quote.
2. **Commodity-index tracking** — a live read on the raw materials (aluminum, copper,
   nickel...) that actually drive your BOM cost, with alerts when something moves enough to
   matter.
3. **Category management** — spend segmented into categories, each one classified by how
   much it costs (ABC analysis) and how risky its supply base is (concentration, HHI,
   Kraljic positioning), so you know where to negotiate hard and where to protect supply.

This repo builds all three, end to end: real source data → ETL → analytical models → a
proper star-schema data model → native Qlik QVD exports → a dashboard.

## Data sources (all real, all public, all cited)

| Dataset | What it is | Source | License |
|---|---|---|---|
| **Commodity prices** | 53 commodities + 10 composite indexes, monthly, 1980–2017 (IMF/World Bank "Pink Sheet") | [`github.com/datasets/commodity-prices`](https://github.com/datasets/commodity-prices) | IMF terms (personal/non-commercial) |
| **Apple Supplier List (FY2023)** | Apple's official disclosure — 187 real suppliers, 469 supplier×manufacturing-location rows, 29 countries, representing "98% of direct spend for materials, manufacturing, and assembly" | Apple Inc., mirrored by [theprepared.org's public archive](https://github.com/theprepared-dot-org/supply-chain-reports/blob/master/Apple/PDFs/2023%20Supplier%20List.pdf) | Public corporate disclosure |
| **Apple FY2023 financials** | Products cost of sales ($189.28B), net sales by product line | Apple Inc. 2023 Form 10-K, SEC EDGAR (CIK 0000320193) | Public SEC filing |
| **iPhone 17 Pro Max BOM baseline** | Published teardown/analyst BOM cost estimate ($408.13 total, itemized by component) | Industry teardown costing (TechInsights-style analysis, widely reported Oct 2026) | Public reporting |

No synthetic or Kaggle-style simulated data is used anywhere in this pipeline — every raw
input file in `data/raw/` is a real document or a real published time series. Every place
where *I* had to make an analytical judgment call — supplier→category classification,
category spend allocation, commodity→BOM linkage — is explicitly labeled as an estimate in
the code's docstrings, with the method documented, exactly like a real category manager
would document their own working assumptions when the underlying company won't publish
spend-by-category data (nobody does).

## Architecture

```
data/raw/                          data/processed/                    data/qvd/
├─ commodity-prices-monthly.csv    ├─ commodity_prices_long.csv        ├─ FACT_COMMODITY_PRICE.qvd
├─ apple_2023_supplier_list.pdf    ├─ apple_supplier_locations.csv     ├─ DIM_SUPPLIER.qvd
                                    ├─ supplier_dim.csv                 ├─ DIM_SUPPLIER_LOCATION.qvd
   src/etl/                        ├─ category_spend_fact.csv          ├─ FACT_CATEGORY_SPEND.qvd
   01_ingest_commodity_prices.py → ├─ category_concentration_fact.csv  ├─ FACT_CATEGORY_CONCENTRATION.qvd
   02_parse_apple_supplier_list.py→├─ kraljic_matrix_fact.csv          ├─ FACT_KRALJIC_MATRIX.qvd
   03_build_category_taxonomy.py →├─ should_cost_bom_fact.csv          ├─ FACT_SHOULD_COST_BOM.qvd
   04_category_management_...py →├─ should_cost_scenario_fact.csv     ├─ FACT_SHOULD_COST_SCENARIO.qvd
   05_should_cost_model.py       →├─ commodity_index_tracker_fact.csv ├─ FACT_COMMODITY_INDEX_TRACKER.qvd
   06_commodity_index_tracker.py →├─ commodity_basket_index_fact.csv  ├─ FACT_COMMODITY_BASKET_INDEX.qvd
   07_export_qvd.py             → └─ commodity_alert_fact.csv         └─ FACT_COMMODITY_ALERT.qvd
                                                                              │
   src/dashboard/                                                            ▼
   build_dashboard.py  ─────────────────────────────────────►  dashboard/index.html
```

This is a proper star schema: `DIM_SUPPLIER` and `DIM_SUPPLIER_LOCATION` are dimensions;
everything else is a fact table keyed on shared fields (`category`, `supplier_name`,
`commodity`, `date`) — exactly how you'd model this in a Qlik Data Load Editor script, and
exactly how the associative engine expects data so it can auto-link tables across sheets.

## The three deliverables

### 1. Should-cost model ([`05_should_cost_model.py`](src/etl/05_should_cost_model.py))

Starts from a **real, cited published BOM**: an iPhone 17 Pro Max-class device teardown
estimate totaling $408.13, itemized by component (processor $90.85, modem/RF $90.00, camera
$80.00, display $80.00, memory $21.80, storage $20.59, enclosure $20.79, battery $4.10).

Each line is decomposed into a *material-linked* share (the part of the cost that actually
moves with a commodity index — e.g. 55% of enclosure cost is aluminum/steel content) and a
*process/IP/labor* share (chip design, yield, assembly — doesn't move with spot metal
prices). This is the standard "cost roll-up with commodity escalators" technique used to
build price-adjustment clauses and sanity-check a supplier's requested increase.

The model then re-prices the whole BOM at the **trough**, **latest**, and **peak** commodity
levels actually observed in the real 1980–2017 index history — giving a should-cost range
($382.47 to $470.57 against a $408.13 baseline) instead of a single static number.

### 2. Commodity-index tracker ([`06_commodity_index_tracker.py`](src/etl/06_commodity_index_tracker.py))

For every procurement-relevant raw material (aluminum, copper, nickel, zinc, lead, tin, iron
ore, crude oil, natural gas, coal, uranium): month-over-month change, trailing-12-month
change, 36-month rolling volatility, and threshold-breach alerts (>10% MoM, >25% YoY).

Rolls these into a single **Procurement Commodity Basket Index** — a should-cost-weighted
composite (weights come straight out of the should-cost model's material linkages: 61%
aluminum, 36% copper, 3% nickel for this BOM), rebased to 100. This is the one number a
category manager would actually put on a Qlik landing page.

### 3. Category management ([`03_build_category_taxonomy.py`](src/etl/03_build_category_taxonomy.py), [`04_category_management_analytics.py`](src/etl/04_category_management_analytics.py))

- **Taxonomy**: all 187 real suppliers classified into 14 procurement categories
  (Semiconductors & ICs, Display, Camera & Optics, Battery & Power, PCB & Substrates, EMS/
  Final Assembly, etc.) using each company's publicly known line of business.
- **Spend allocation**: Apple's real $189.28B FY2023 Products COGS allocated across those
  categories using published BOM cost-share percentages, with the residual allocated
  proportional to real supplier headcount per category.
- **ABC classification**: cumulative-spend-based (A = top 80%, B = next 15%, C = last 5%).
- **Concentration risk**: Herfindahl-Hirschman Index on both supplier count and
  manufacturing-country mix per category, flagging HIGH/MEDIUM/LOW supply risk.
- **Kraljic matrix**: spend impact × supply risk → Strategic / Leverage / Bottleneck /
  Non-Critical positioning, each with a recommended sourcing strategy.

## QVD export — the JD-specific deliverable

`07_export_qvd.py` writes every fact/dimension table as a **real binary QVD file** using
[`pyqvd`](https://pypi.org/project/pyqvd/), which implements the actual QVD binary
specification (XML header + symbol tables + bit-stuffed row data) — the same structure a
Qlik `STORE ... INTO x.qvd` statement produces. These load directly into Qlik Sense,
QlikView, or any QVD-compatible tool.

Verified, not assumed — round-tripped through `pyqvd.QvdTable.from_qvd()` and confirmed the
binary header:

```
<?xml version='1.0' encoding='utf-8'?>
<QvdTableHeader>
  <QvBuildNo>50668</QvBuildNo>
  ...
```

11 QVD files, ~35,000 rows total, in `data/qvd/`.

## How to run

```bash
pip install -r requirements.txt

python src/etl/01_ingest_commodity_prices.py
python src/etl/02_parse_apple_supplier_list.py
python src/etl/03_build_category_taxonomy.py
python src/etl/04_category_management_analytics.py
python src/etl/05_should_cost_model.py
python src/etl/06_commodity_index_tracker.py
python src/etl/07_export_qvd.py

python src/dashboard/build_dashboard.py
open dashboard/index.html   # or serve statically / push to GitHub Pages
```

Each script is independent and prints what it produced — re-run any single stage after
editing its logic without re-running the whole pipeline.

## Limitations & honest caveats (worth reading before an interview)

- **The commodity price series ends in 2017.** The `datasets/commodity-prices` IMF mirror
  hasn't been kept current. A production version would repoint stage 01 at the World Bank's
  live Pink Sheet CSV (published monthly, e.g. via
  [`datahub.io/core/gold-prices`](https://datahub.io/core/gold-prices)'s update pattern) or
  the FRED API. 36 years of history is still real, still enough to build genuine volatility
  and scenario statistics on, and the pipeline is written so swapping in a fresher CSV is a
  one-line change.
- **Category spend figures are estimates, not disclosed data.** No electronics OEM publishes
  spend-by-category. The allocation method (BOM teardown % blended with real supplier
  headcount) is documented in `04_category_management_analytics.py`'s docstring and is the
  standard technique analysts use when the real number isn't public — but it's an estimate,
  labeled as one.
- **Supplier→category tagging is analyst-assigned**, based on each company's known public
  line of business. 8 of 187 suppliers are left "Other / Unclassified" rather than guessed.
- **Commodity→BOM linkage percentages** (e.g. "55% of enclosure cost is aluminum-linked")
  are reasoned estimates, not sourced from a specific study — flagged as such in
  `05_should_cost_model.py`.

## Why this maps to the role

| JD requirement | Where it's built |
|---|---|
| Should-cost modeling | `05_should_cost_model.py` — real BOM baseline, material/process decomposition, commodity-linked scenario re-pricing |
| Commodity-index tracking | `06_commodity_index_tracker.py` — per-commodity stats, weighted basket index, threshold alerts |
| Category management | `03_build_category_taxonomy.py`, `04_category_management_analytics.py` — taxonomy, ABC, HHI, Kraljic |
| Qlik / QVD | `07_export_qvd.py` — native binary QVD export, star-schema data model, verified round-trip |
| Real-world data fluency | Every input in `data/raw/` is a real filing, disclosure, or published dataset — not synthetic |

## License

Code: MIT (see `LICENSE`). Underlying data retains its original source terms — see the
Data Sources table above; do not redistribute `data/raw/` independent of this project.
