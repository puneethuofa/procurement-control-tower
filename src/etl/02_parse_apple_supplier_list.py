"""
02_parse_apple_supplier_list.py

Parses Apple's REAL, officially published Supplier List (FY2023) - the
document Apple itself describes as representing "98 percent of our
direct spend for materials, manufacturing, and assembly of our products
worldwide for fiscal year 2023."

Source (official Apple disclosure, mirrored on GitHub by theprepared.org's
public supply-chain-transparency archive):
    https://github.com/theprepared-dot-org/supply-chain-reports/blob/master/Apple/PDFs/2023%20Supplier%20List.pdf

This is a real primary-source procurement document (not a synthetic /
Kaggle dataset): 187 named, real suppliers and 469 real supplier x
manufacturing-location rows across 29 countries.

Method: the PDF text layer is column-aligned (InDesign export). We use
poppler's `pdftotext -layout` and split on runs of 2+ spaces, which
reliably recovers the 3-column table structure:
    [supplier name?]  [location/region]  [country]
A row with only 2 fields is a continuation row for the previous supplier
(same supplier manufacturing in multiple countries).

Output:
    data/processed/apple_supplier_locations.csv
"""
import re
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
PDF = BASE / "data" / "raw" / "apple_2023_supplier_list.pdf"
TXT = BASE / "data" / "raw" / "apple_2023_supplier_list.txt"
OUT = BASE / "data" / "processed" / "apple_supplier_locations.csv"

SKIP_MARKERS = (
    "Supplier List",
    "CLEAN ENERGY",
    "PROGRAM SUPPLIER",
    "SUPPLIER NAME",
    "* Suppliers designated",
    "The Apple supplier list represents",
)


def extract_text():
    subprocess.run(["pdftotext", "-layout", str(PDF), str(TXT)], check=True)


def parse():
    lines = TXT.read_text(encoding="utf-8").splitlines()
    records = []
    current_supplier = None

    for line in lines:
        if not line.strip():
            continue
        if any(marker in line for marker in SKIP_MARKERS):
            continue
        if re.fullmatch(r"\s*\d+\s*", line):
            continue

        parts = [p.strip() for p in re.split(r" {2,}", line) if p.strip()]

        if len(parts) == 3:
            supplier, location, country = parts
            current_supplier = supplier
        elif len(parts) == 2:
            location, country = parts
            supplier = current_supplier
        else:
            continue

        if supplier is None:
            continue

        records.append(
            {"supplier_name": supplier, "location_region": location, "country": country}
        )

    return records


def main():
    if not TXT.exists():
        extract_text()
    records = parse()

    import csv
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["supplier_name", "location_region", "country"])
        w.writeheader()
        w.writerows(records)

    suppliers = {r["supplier_name"] for r in records}
    countries = {r["country"] for r in records}
    print(f"[apple-suppliers] rows      : {len(records)}")
    print(f"[apple-suppliers] suppliers : {len(suppliers)}")
    print(f"[apple-suppliers] countries : {len(countries)}")
    print(f"[apple-suppliers] output    : {OUT}")


if __name__ == "__main__":
    main()
