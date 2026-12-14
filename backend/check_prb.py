
import csv
from collections import defaultdict

stats = defaultdict(lambda: {
    "count": 0,
    "sum": 0.0,
    "min": float("inf"),
    "max": float("-inf"),
    "invalid": 0
})

# Load cell-to-vendor mapping.
vendors = {}

with open("data/cells.csv", newline="", encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        vendors[row["cell_id"].strip()] = row["vendor"].strip().upper()

# Inspect raw PRB values by vendor.
with open("data/kpi_5min.csv", newline="", encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        cell_id = row["cell_id"].strip()
        vendor = vendors.get(cell_id, "UNKNOWN")
        value = row.get("prb_util", "").strip()

        if not value or value.lower() in ("null", "none", "nan"):
            continue

        try:
            value = float(value)
        except ValueError:
            stats[vendor]["invalid"] += 1
            continue

        s = stats[vendor]
        s["count"] += 1
        s["sum"] += value
        s["min"] = min(s["min"], value)
        s["max"] = max(s["max"], value)

for vendor, s in sorted(stats.items()):
    print(f"\nVendor: {vendor}")
    print("Count:", s["count"])
    print("Invalid:", s["invalid"])

    if s["count"]:
        print("Raw minimum:", s["min"])
        print("Raw maximum:", s["max"])
        print("Raw average:", s["sum"] / s["count"])

        if vendor == "BRAVO":
            print("Normalized average:", s["sum"] / s["count"] * 100)
