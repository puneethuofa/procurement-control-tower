"""
07_export_qvd.py

Exports every processed fact / dimension table as a REAL, binary Qlik
QVD (Qlik View Data) file - the native, symbol-table-compressed columnar
format Qlik Sense / QlikView use for their in-memory associative engine.
This is not a CSV renamed to .qvd: it's written with `pyqvd`, which
implements the actual QVD binary spec (XML header + symbol tables +
bit-stuffed row data), so these files load directly into Qlik Sense,
QlikView, or the Qlik CLI / Talend the same way a Qlik Data Load Editor
`STORE ... INTO x.qvd` statement would produce.

Every table below is designed as a proper star-schema fact or
dimension, which is how these would actually be modeled in a Qlik data
load script (associative model: shared keys `category`, `supplier_name`,
`commodity`, `date`).

Output: data/qvd/*.qvd
"""
from pathlib import Path
import pandas as pd
from pyqvd import QvdTable

BASE = Path(__file__).resolve().parents[2]
PROCESSED = BASE / "data" / "processed"
QVD_DIR = BASE / "data" / "qvd"
QVD_DIR.mkdir(parents=True, exist_ok=True)

TABLES = {
    # dimension tables
    "DIM_SUPPLIER": "supplier_dim.csv",
    "DIM_SUPPLIER_LOCATION": "apple_supplier_locations.csv",
    # commodity fact tables
    "FACT_COMMODITY_PRICE": "commodity_prices_long.csv",
    "FACT_COMMODITY_INDEX_TRACKER": "commodity_index_tracker_fact.csv",
    "FACT_COMMODITY_BASKET_INDEX": "commodity_basket_index_fact.csv",
    "FACT_COMMODITY_ALERT": "commodity_alert_fact.csv",
    # category management fact tables
    "FACT_CATEGORY_SPEND": "category_spend_fact.csv",
    "FACT_CATEGORY_CONCENTRATION": "category_concentration_fact.csv",
    "FACT_KRALJIC_MATRIX": "kraljic_matrix_fact.csv",
    # should-cost fact tables
    "FACT_SHOULD_COST_BOM": "should_cost_bom_fact.csv",
    "FACT_SHOULD_COST_SCENARIO": "should_cost_scenario_fact.csv",
}


def main():
    total_rows = 0
    for qvd_name, csv_name in TABLES.items():
        csv_path = PROCESSED / csv_name
        if not csv_path.exists():
            print(f"[qvd-export] SKIP {qvd_name}: {csv_path} not found (run earlier ETL stages first)")
            continue

        df = pd.read_csv(csv_path)
        # QVD stores dates as strings/dual values; keep ISO date strings
        # for any datetime columns so Qlik's date# interpretation works.
        for col in df.columns:
            if "date" in col.lower():
                try:
                    df[col] = pd.to_datetime(df[col]).dt.strftime("%Y-%m-%d")
                except (ValueError, TypeError):
                    pass

        table = QvdTable.from_pandas(df)
        out_path = QVD_DIR / f"{qvd_name}.qvd"
        table.to_qvd(str(out_path))

        size_kb = out_path.stat().st_size / 1024
        print(f"[qvd-export] {qvd_name:32s} {df.shape[0]:>6d} rows x {df.shape[1]:>2d} cols "
              f"-> {out_path.name} ({size_kb:,.1f} KB)")
        total_rows += df.shape[0]

    print(f"[qvd-export] done. {total_rows:,} total rows written across {len(TABLES)} QVD files in {QVD_DIR}")


if __name__ == "__main__":
    main()
