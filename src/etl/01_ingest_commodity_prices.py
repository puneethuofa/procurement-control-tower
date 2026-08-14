"""
01_ingest_commodity_prices.py

Ingests the REAL public commodity price dataset published by the IMF /
World Bank "Pink Sheet" (Commodity Markets), sourced from the open-data
GitHub org `datasets/commodity-prices`:

    https://github.com/datasets/commodity-prices
    Raw file : https://raw.githubusercontent.com/datasets/commodity-prices/main/data/commodity-prices.csv
    Coverage : 53 commodities + 10 composite indexes, monthly, 1980-02 to 2016-12
    License  : IMF terms (personal / non-commercial reuse) - see data/raw/commodity-prices-datapackage.json

This is the same family of data ("Pink Sheet") that a should-cost /
category-management team uses in Qlik to track raw-material cost
pressure (steel, aluminum, copper, crude oil, natural gas ...) against
BOM cost models and supplier price-adjustment (escalation/de-escalation)
clauses.

Output:
    data/processed/commodity_prices_long.csv   (tidy: date, commodity, price)
    data/processed/commodity_prices_wide.csv   (cleaned wide table)
"""
import pandas as pd
from pathlib import Path

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "commodity-prices-monthly.csv"
OUT_DIR = Path(__file__).resolve().parents[2] / "data" / "processed"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# The commodities most relevant to electronics / hardware should-cost models
# (raw materials that show up directly in enclosures, PCBs, connectors,
# batteries and packaging). We keep the full set too, but flag these as the
# "procurement-relevant" basket used later by the commodity index tracker.
PROCUREMENT_RELEVANT = [
    "Aluminum", "Copper", "Nickel", "Zinc", "Lead", "Tin",
    "China import Iron Ore Fines 62% FE spot", "Crude Oil petroleum",
    "Natural Gas - Spot price at the Henry Hub terminal in Louisiana",
    "Coal", "Uranium",
]


def main():
    df = pd.read_csv(RAW, parse_dates=["Date"])
    df = df.rename(columns={"Date": "date"})

    # Drop columns that are entirely empty (some series start later than 1980)
    df = df.dropna(axis=1, how="all")

    # Wide table, cleaned
    wide_path = OUT_DIR / "commodity_prices_wide.csv"
    df.to_csv(wide_path, index=False)

    # Long / tidy table -> this is the shape Qlik (and any BI tool) wants
    # for a proper star-schema fact table: one row per date x commodity.
    long_df = df.melt(id_vars="date", var_name="commodity", value_name="price")
    long_df = long_df.dropna(subset=["price"])
    long_df["is_index"] = long_df["commodity"].str.contains("Index", case=False)
    long_df["is_procurement_relevant"] = long_df["commodity"].isin(PROCUREMENT_RELEVANT)
    long_df = long_df.sort_values(["commodity", "date"]).reset_index(drop=True)

    long_path = OUT_DIR / "commodity_prices_long.csv"
    long_df.to_csv(long_path, index=False)

    print(f"[commodity-prices] wide table : {wide_path}  ({df.shape[0]} rows x {df.shape[1]} cols)")
    print(f"[commodity-prices] long table : {long_path}  ({len(long_df)} rows)")
    print(f"[commodity-prices] date range : {long_df['date'].min().date()} -> {long_df['date'].max().date()}")
    print(f"[commodity-prices] commodities: {df.shape[1] - 1}")


if __name__ == "__main__":
    main()
