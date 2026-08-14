"""
06_commodity_index_tracker.py

Builds a Qlik-style "commodity index tracker" on top of the real
IMF/World Bank monthly commodity price series ingested in stage 01:

  1. Per-commodity monthly % change, trailing-12-month change, and
     36-month rolling volatility (stdev of monthly returns) for every
     procurement-relevant raw material.
  2. A single "Procurement Commodity Basket Index" - a should-cost-model
     weighted composite (weights = each commodity's aggregate
     material_linked_cost_usd share across the BOM built in stage 05),
     rebased to 100 at the start of the series. This is the number a
     category manager would actually watch on a Qlik landing page.
  3. Threshold breach flags (>10% MoM move, >25% trailing-12M move) -
     the kind of alert row that drives a Qlik "commodity watchlist" KPI.

Output:
    data/processed/commodity_index_tracker_fact.csv   (per-commodity time series + stats)
    data/processed/commodity_basket_index_fact.csv     (composite basket index)
    data/processed/commodity_alert_fact.csv            (threshold-breach events)
"""
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parents[2]
COMMODITY_LONG = BASE / "data" / "processed" / "commodity_prices_long.csv"
BOM_FACT = BASE / "data" / "processed" / "should_cost_bom_fact.csv"
OUT_TRACKER = BASE / "data" / "processed" / "commodity_index_tracker_fact.csv"
OUT_BASKET = BASE / "data" / "processed" / "commodity_basket_index_fact.csv"
OUT_ALERTS = BASE / "data" / "processed" / "commodity_alert_fact.csv"

MOM_ALERT_THRESHOLD = 0.10   # 10% month-over-month
YOY_ALERT_THRESHOLD = 0.25   # 25% trailing-12-month


def build_tracker():
    df = pd.read_csv(COMMODITY_LONG, parse_dates=["date"])
    df = df[df["is_procurement_relevant"]].copy()
    df = df.sort_values(["commodity", "date"])

    df["mom_pct_change"] = df.groupby("commodity")["price"].pct_change()
    df["yoy_pct_change"] = df.groupby("commodity")["price"].pct_change(12)
    df["rolling_36m_volatility"] = (
        df.groupby("commodity")["mom_pct_change"]
        .rolling(36, min_periods=12)
        .std()
        .reset_index(level=0, drop=True)
    )
    df.to_csv(OUT_TRACKER, index=False)
    return df


def build_basket(df):
    bom = pd.read_csv(BOM_FACT)
    weights = bom.groupby("commodity_driver")["material_linked_cost_usd"].sum()
    weights = weights / weights.sum()
    print("[commodity-basket] should-cost-derived basket weights:")
    for driver, w in weights.items():
        print(f"    {driver:12s} {w:.1%}")

    wide = df.pivot_table(index="date", columns="commodity", values="price")
    wide = wide[[c for c in weights.index if c in wide.columns]].dropna(how="any")
    rebased = wide / wide.iloc[0] * 100.0

    basket = (rebased * weights[rebased.columns]).sum(axis=1)
    basket_df = basket.reset_index()
    basket_df.columns = ["date", "procurement_basket_index"]
    basket_df["mom_pct_change"] = basket_df["procurement_basket_index"].pct_change()
    basket_df["yoy_pct_change"] = basket_df["procurement_basket_index"].pct_change(12)
    basket_df.to_csv(OUT_BASKET, index=False)
    return basket_df


def build_alerts(df):
    alerts = df[
        (df["mom_pct_change"].abs() > MOM_ALERT_THRESHOLD)
        | (df["yoy_pct_change"].abs() > YOY_ALERT_THRESHOLD)
    ].copy()
    alerts["alert_type"] = alerts.apply(
        lambda r: "MoM spike" if abs(r["mom_pct_change"] or 0) > MOM_ALERT_THRESHOLD else "YoY trend",
        axis=1,
    )
    alerts = alerts[["date", "commodity", "price", "mom_pct_change", "yoy_pct_change", "alert_type"]]
    alerts = alerts.sort_values("date", ascending=False)
    alerts.to_csv(OUT_ALERTS, index=False)
    return alerts


def main():
    df = build_tracker()
    print(f"[commodity-tracker] wrote {OUT_TRACKER} ({len(df)} rows)")

    basket_df = build_basket(df)
    print(f"[commodity-basket] wrote {OUT_BASKET} ({len(basket_df)} rows)")
    latest = basket_df.dropna(subset=["procurement_basket_index"]).iloc[-1]
    print(f"[commodity-basket] latest basket index ({latest['date'].date()}): "
          f"{latest['procurement_basket_index']:.1f}  (base=100)")

    alerts = build_alerts(df)
    print(f"[commodity-alerts] {len(alerts)} threshold-breach rows -> {OUT_ALERTS}")


if __name__ == "__main__":
    main()
