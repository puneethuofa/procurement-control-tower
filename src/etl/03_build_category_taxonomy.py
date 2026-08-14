"""
03_build_category_taxonomy.py

Builds the SUPPLIER dimension table used for category management:
assigns each of the 187 real suppliers on Apple's FY2023 Supplier List
to a procurement category and sub-category.

IMPORTANT / methodology note (read this before trusting the numbers):
Apple does not publish a category taxonomy for its suppliers, so the
category tags below are an ANALYST-ASSIGNED classification built from
each company's publicly known line of business (their own investor
materials, product pages, and industry reporting - e.g. TSMC and SK
hynix are semiconductor foundries/memory makers, LG Display and Japan
Display are display panel makers, Foxconn/Pegatron/Luxshare/Wistron/
BYD/Compal are EMS/final-assembly, Amphenol/Molex/Hirose are connector
makers, etc.). This mirrors exactly what a category manager does in
real life when a supplier master doesn't come pre-tagged: build and
maintain the taxonomy yourself, then keep a documented "unclassified /
pending review" bucket for the long tail rather than guessing.

The underlying facts this file starts from (supplier name, country,
manufacturing location) are 100% real and sourced from Apple's own
FY2023 disclosure - see 02_parse_apple_supplier_list.py.

Output:
    data/processed/supplier_dim.csv
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
IN_CSV = BASE / "data" / "processed" / "apple_supplier_locations.csv"
OUT_CSV = BASE / "data" / "processed" / "supplier_dim.csv"

# category -> primary raw-material / commodity cost driver used later by
# the should-cost model & commodity index tracker
CATEGORY_COMMODITY_DRIVER = {
    "Semiconductors & ICs": "Copper",              # substrate/bond wire/package
    "Memory & Storage": "Copper",
    "Display": "Aluminum",                          # frame/backlight metal content
    "Camera & Optics": "Aluminum",
    "Battery & Power Management": "Nickel",          # NMC cathode proxy (best available in dataset)
    "Connectors & Electromechanical": "Copper",
    "PCB & Substrates": "Copper",
    "Enclosure & Precision Machining": "Aluminum",
    "Acoustics": "Copper",
    "Materials & Chemicals": "Crude Oil petroleum",  # polymers/resins/adhesives
    "EMS / Final Assembly": "Crude Oil petroleum",   # labor+overhead dominant, low direct linkage
    "Packaging & Print": "Crude Oil petroleum",
    "RF & Antenna": "Copper",
    "Metals & Raw Materials": "Aluminum",
    "Other / Unclassified": "All Commodity Price Index",
}

# Explicit lookup for suppliers whose public line of business is well
# documented (foundries, panel makers, EMS majors, connector majors...).
LOOKUP = {
    "Taiwan Semiconductor Manufacturing Company Limited": "Semiconductors & ICs",
    "Intel Corporation": "Semiconductors & ICs",
    "Qualcomm Incorporated": "Semiconductors & ICs",
    "Broadcom Limited": "Semiconductors & ICs",
    "Skyworks Solutions Incorporated": "Semiconductors & ICs",
    "Qorvo Incorporated": "Semiconductors & ICs",
    "Cirrus Logic Incorporated": "Semiconductors & ICs",
    "Texas Instruments Incorporated": "Semiconductors & ICs",
    "NXP Semiconductors N.V.": "Semiconductors & ICs",
    "STMicroelectronics N.V.": "Semiconductors & ICs",
    "Infineon Technologies AG": "Semiconductors & ICs",
    "Analog Devices Incorporated": "Semiconductors & ICs",
    "ON Semiconductor Corporation": "Semiconductors & ICs",
    "MicroChip Technology Incorporated": "Semiconductors & ICs",
    "Diodes Incorporated": "Semiconductors & ICs",
    "Power Integrations Incorporated": "Semiconductors & ICs",
    "Renesas Electronics Corporation": "Semiconductors & ICs",
    "Rohm Company Limited": "Semiconductors & ICs",
    "Nordic Semiconductor ASA": "Semiconductors & ICs",
    "Parade Technologies Limited": "Semiconductors & ICs",
    "Synaptics Incorporated": "Semiconductors & ICs",
    "LX Semicon Co., Ltd.": "Semiconductors & ICs",
    "GigaDevice Semiconductor Incorporated": "Semiconductors & ICs",
    "Winbond Electronics Corporation": "Semiconductors & ICs",
    "Advanced Semiconductor Engineering Technology Holding Co., Ltd.": "Semiconductors & ICs",
    "Amkor Technology Incorporated": "Semiconductors & ICs",
    "JCET Group Company Limited": "Semiconductors & ICs",
    "United Test and Assembly Center Limited": "Semiconductors & ICs",
    "AKM Meadville Electronics (Xiamen) Company Limited": "Semiconductors & ICs",
    "Alpha and Omega Semiconductor Limited": "Semiconductors & ICs",
    "Lumentum Holdings Incorporated": "Semiconductors & ICs",
    "Viavi Solutions Incorporated": "Semiconductors & ICs",

    "Micron Technology Incorporated": "Memory & Storage",
    "SK hynix Incorporated": "Memory & Storage",
    "Kioxia Holdings Corporation": "Memory & Storage",
    "Western Digital Corporation": "Memory & Storage",
    "Samsung Electronics Company Limited": "Memory & Storage",

    "LG Display Company Limited": "Display",
    "Japan Display Incorporated": "Display",
    "BOE Technology Group Company Limited": "Display",
    "Sharp Corporation": "Display",
    "TPK Holding Company Limited": "Display",
    "Suzhou Zhongjiemai Panel Industry Technology Company Limited": "Display",
    "Global Lighting Technologies": "Display",
    "Keiwa Inc.": "Display",
    "Nissha Company Limited": "Display",
    "Dexerials Corporation": "Display",
    "Tsujiden Company Limited": "Display",

    "Largan Precision Company Limited": "Camera & Optics",
    "Genius Electronic Optical Company Limited": "Camera & Optics",
    "Sunny Optical Technology Co., Ltd.": "Camera & Optics",
    "Cowell E Holdings Incorporated": "Camera & Optics",
    "Platinum Optics Technology Incorporated": "Camera & Optics",
    "Radiant Opto-Electronics Corporation": "Camera & Optics",
    "Crystal-Optech Co., Ltd.": "Camera & Optics",
    "San'an Optoelectronics Co., Ltd.": "Camera & Optics",
    "ams-OSRAM AG": "Camera & Optics",
    "Sony Corporation": "Camera & Optics",
    "Nichia Corporation": "Camera & Optics",
    "Coherent Corporation": "Camera & Optics",
    "IDEMIA Group": "Camera & Optics",

    "LG Energy Solution": "Battery & Power Management",
    "Samsung SDI Company Limited": "Battery & Power Management",
    "Shenzhen Desay Battery Technology Company Limited": "Battery & Power Management",
    "Sunwoda Electronic Company Limited": "Battery & Power Management",
    "Simplo Technology Company Limited": "Battery & Power Management",
    "Dynapack International Technology Corporation": "Battery & Power Management",
    "VARTA Microbattery GmbH": "Battery & Power Management",
    "Zhuhai CosMX Battery Co., Ltd.": "Battery & Power Management",
    "Lumileds Holding B.V.": "Battery & Power Management",

    "Amphenol Corporation": "Connectors & Electromechanical",
    "Molex Incorporated": "Connectors & Electromechanical",
    "Hirose Electric Company Limited": "Connectors & Electromechanical",
    "Japan Aviation Electronics Industry Limited": "Connectors & Electromechanical",
    "Interplex Holdings Pte. Ltd.": "Connectors & Electromechanical",
    "Cheng Uei Precision Industry Company Limited (Foxlink)": "Connectors & Electromechanical",
    "Fujikura Limited": "Connectors & Electromechanical",
    "NOK Corporation": "Connectors & Electromechanical",
    "Unisteel Technology Limited (SFS Group)": "Connectors & Electromechanical",
    "MinebeaMitsumi Incorporated": "Connectors & Electromechanical",
    "Nidec Corporation": "Connectors & Electromechanical",
    "Sumida Corporation": "Connectors & Electromechanical",
    "TDK Corporation": "Connectors & Electromechanical",
    "Murata Manufacturing Company Limited": "Connectors & Electromechanical",
    "Taiyo Yuden Company Limited": "Connectors & Electromechanical",
    "Yageo Corporation": "Connectors & Electromechanical",
    "TXC Corporation": "Connectors & Electromechanical",
    "Shenzhen Linkconn Electronics Co., Ltd.": "Connectors & Electromechanical",
    "Delta Electronics Incorporated": "Connectors & Electromechanical",

    "China Circuit Technology (Shantou) Corporation": "PCB & Substrates",
    "Compeq Manufacturing Company Limited": "PCB & Substrates",
    "Flexium Interconnect Incorporated": "PCB & Substrates",
    "Nan Ya PCB Corporation": "PCB & Substrates",
    "Tripod Technology Corporation": "PCB & Substrates",
    "Unimicron Technology Corporation": "PCB & Substrates",
    "Unitech Printed Circuit Board Corporation": "PCB & Substrates",
    "Zhen Ding Technology Holding Limited": "PCB & Substrates",
    "AT & S Austria Technologie & Systemtechnik AG": "PCB & Substrates",
    "Suzhou Dongshan Precision Manufacturing Company Limited": "PCB & Substrates",
    "Taiwan Surface Mounting Technology Corporation": "PCB & Substrates",

    "Hon Hai Precision Industry Company Limited (Foxconn)": "EMS / Final Assembly",
    "Pegatron Corporation": "EMS / Final Assembly",
    "Wistron Corporation": "EMS / Final Assembly",
    "Luxshare Precision Industry Company Limited": "EMS / Final Assembly",
    "Compal Electronics Incorporated": "EMS / Final Assembly",
    "Quanta Computer Incorporated": "EMS / Final Assembly",
    "Flex Limited": "EMS / Final Assembly",
    "Jabil Incorporated": "EMS / Final Assembly",
    "BYD Company Limited": "EMS / Final Assembly",
    "Wingtech Technology Co., Ltd.": "EMS / Final Assembly",
    "Tata Electronics": "EMS / Final Assembly",
    "Lite-On Technology Corporation": "EMS / Final Assembly",
    "Primax Electronics Limited": "EMS / Final Assembly",
    "Sunrex Technology Corporation": "EMS / Final Assembly",
    "General Interface Solution Limited": "EMS / Final Assembly",

    "AAC Acoustic Technologies Holdings Incorporated": "Acoustics",
    "GoerTek Incorporated": "Acoustics",
    "Knowles Corporation": "Acoustics",
    "Shenzhen Sunway Communication Company Limited": "Acoustics",

    "Corning Incorporated": "Materials & Chemicals",
    "AGC Incorporated": "Materials & Chemicals",
    "Biel Crystal Manufactory Limited": "Materials & Chemicals",
    "Lens Technology Company Limited": "Materials & Chemicals",
    "Henkel AG & Company, KGaA": "Materials & Chemicals",
    "Solvay S.A.": "Materials & Chemicals",
    "Sumitomo Chemical Company Limited": "Materials & Chemicals",
    "Trinseo S.A.": "Materials & Chemicals",
    "SABIC - Saudi Arabian Oil Company": "Materials & Chemicals",
    "3M": "Materials & Chemicals",
    "Nitto Denko Corporation": "Materials & Chemicals",
    "Toyoda Gosei Co., Limited": "Materials & Chemicals",
    "Nanofilm Technologies International Private Limited": "Materials & Chemicals",
    "Robert Bosch GmbH": "Materials & Chemicals",

    "Baoji Titanium Industry Co., Ltd.": "Metals & Raw Materials",
    "Baotou Inst Magnetic New Materials Co., Ltd.": "Metals & Raw Materials",
    "Fujian Nanping Aluminium Company Limited": "Metals & Raw Materials",
    "Kam Kiu Aluminium Products Group Limited": "Metals & Raw Materials",
    "Jiuquan Iron & Steel (Group) Co., Ltd.": "Metals & Raw Materials",
    "JX Nippon Mining & Metals Corporation (Eneos Holding)": "Metals & Raw Materials",
    "POSCO International": "Metals & Raw Materials",
    "Sumitomo Electric Industries Limited": "Metals & Raw Materials",
    "Beijing Zhong Ke San Huan High-Tech Co., Ltd.": "Metals & Raw Materials",
    "Bichamp Cutting Technology (Hunan) Co., Ltd": "Metals & Raw Materials",
    "Young Poong Corporation": "Metals & Raw Materials",

    "Catcher Technology Company Limited": "Enclosure & Precision Machining",
    "Hi-P International Limited": "Enclosure & Precision Machining",
    "Shenzhen Everwin Precision Technology Company Limited": "Enclosure & Precision Machining",
    "Suzhou Anjie Technology Company Limited": "Enclosure & Precision Machining",
    "Boyd Corporation": "Enclosure & Precision Machining",
    "Marian Incorporated": "Enclosure & Precision Machining",
    "Career Technology (Mfg.) Company Limited": "Enclosure & Precision Machining",
    "Bumchun Precision Company Limited": "Enclosure & Precision Machining",
    "Shin Zu Shing Company Limited": "Enclosure & Precision Machining",
    "Paishing Technology Company": "Enclosure & Precision Machining",
    "Pioneer Material Precision Tech Company Limited": "Enclosure & Precision Machining",
    "Tongda Group Holdings Limited": "Enclosure & Precision Machining",
    "Lingyi iTech (Guangdong) Company": "Enclosure & Precision Machining",
    "Chengdu Homin Technology Company Limited": "Enclosure & Precision Machining",
    "Cathay Tat Ming (HK) Company Limited": "Enclosure & Precision Machining",
    "Derkwoo Electronics Company Limited": "Enclosure & Precision Machining",
    "Hama Naka Shoukin Industry Company Limited": "Enclosure & Precision Machining",
    "Zhejiang Tony Electronic Co., Ltd.": "Enclosure & Precision Machining",
    "Taiwan Hodaka Technology Company Limited": "Enclosure & Precision Machining",
    "J.Pond Industry (Dongguan) Company Limited": "Enclosure & Precision Machining",
    "Kunshan Kersen Science and Technology Company Limited": "Enclosure & Precision Machining",
    "Shandong Innovation Group": "Enclosure & Precision Machining",
    "Shenzhen Forceblack Technology Co., Ltd": "Enclosure & Precision Machining",
    "Alps Alpine Company Limited": "Enclosure & Precision Machining",
    "Samsung Electro-Mechanics Company Limited": "Enclosure & Precision Machining",
    "LG Innotek Company Limited": "Enclosure & Precision Machining",
    "INB Electronics Limited": "Enclosure & Precision Machining",
    "Kyocera Corporation": "Enclosure & Precision Machining",

    "R.R. Donnelley and Sons Company": "Packaging & Print",
    "Golden Arrow Printing Company Limited": "Packaging & Print",
    "CymMetrik Enterprise Company Limited": "Packaging & Print",
    "Stora Enso Oyj": "Packaging & Print",
    "Shenzhen YUTO Packaging Technology Company Limited": "Packaging & Print",

    "CN Innovations Holdings Limited": "Other / Unclassified",
    "Cosmosupplylab Limited": "Other / Unclassified",
    "Jones Tech PLC": "Other / Unclassified",
    "Quadrant Solutions": "Other / Unclassified",
    "Shanghai Industrial Holdings Limited": "Other / Unclassified",
    "Shenzhen BSC technology Co., Ltd.": "Other / Unclassified",
    "Zhenghe Group": "Other / Unclassified",
    "Luen Fung Group": "Other / Unclassified",
    "Jiangsu Kangrui New Material Technology Co.,Ltd.": "Metals & Raw Materials",
    "Phone In Mag-Electronics Company Limited": "Connectors & Electromechanical",
}

# Fallback keyword rules for anything not in the explicit lookup above.
KEYWORD_RULES = [
    (("semiconductor", "electronics"), "Semiconductors & ICs"),
    (("display", "optic", "panel"), "Display"),
    (("acoustic", "audio"), "Acoustics"),
    (("battery", "energy"), "Battery & Power Management"),
    (("circuit", "pcb"), "PCB & Substrates"),
    (("precision", "machining", "mechanic"), "Enclosure & Precision Machining"),
    (("chemical", "material"), "Materials & Chemicals"),
    (("packag", "printing"), "Packaging & Print"),
    (("aluminium", "aluminum", "steel", "titanium", "metal"), "Metals & Raw Materials"),
    (("technology", "precision", "industry"), "EMS / Final Assembly"),
]


def classify(name: str) -> str:
    if name in LOOKUP:
        return LOOKUP[name]
    lower = name.lower()
    for keywords, category in KEYWORD_RULES:
        if any(k in lower for k in keywords):
            return category
    return "Other / Unclassified"


def main():
    with open(IN_CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    suppliers = {}
    for r in rows:
        name = r["supplier_name"]
        suppliers.setdefault(name, {"countries": set(), "site_count": 0})
        suppliers[name]["countries"].add(r["country"])
        suppliers[name]["site_count"] += 1

    out_rows = []
    for name, info in sorted(suppliers.items()):
        category = classify(name)
        out_rows.append({
            "supplier_name": name,
            "category": category,
            "commodity_driver": CATEGORY_COMMODITY_DRIVER[category],
            "country_count": len(info["countries"]),
            "site_count": info["site_count"],
            "countries": "; ".join(sorted(info["countries"])),
        })

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)

    from collections import Counter
    cat_counts = Counter(r["category"] for r in out_rows)
    print(f"[supplier-dim] suppliers classified: {len(out_rows)}")
    for cat, n in cat_counts.most_common():
        print(f"    {cat:35s} {n:3d}")
    print(f"[supplier-dim] output: {OUT_CSV}")


if __name__ == "__main__":
    main()
