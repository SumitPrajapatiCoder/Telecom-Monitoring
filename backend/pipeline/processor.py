
import csv
import json
import os
import shutil

from pathlib import Path
from datetime import datetime, timezone, timedelta
from concurrent.futures import ProcessPoolExecutor

from pipeline.reader import create_partitions
from pipeline.workers import process_partition


BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
TEMP_DIR = BASE_DIR / "temp_partitions"
OUTPUT_DIR = BASE_DIR / "processed"

KPI_FILE = DATA_DIR / "kpi_5min.csv"
CELLS_FILE = DATA_DIR / "cells.csv"
MAINTENANCE_FILE = DATA_DIR / "maintenance.csv"

HANDOVER_REF = "NOC-5194"

FEED_START = datetime(2026, 12, 7, tzinfo=timezone.utc)
TOTAL_INTERVALS = 576
INTERVAL_SECONDS = 300

IST = timezone(timedelta(hours=5, minutes=30))


def parse_utc(value):

    if not value:
        return None

    if isinstance(value, datetime):

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(
            value,
            tz=timezone.utc
        )

    value = str(value).strip().replace("Z", "+00:00")

    parsed = datetime.fromisoformat(value)

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def load_cells():

    cells = {}

    with open(
        CELLS_FILE,
        "r",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:

            cell_id = row["cell_id"].strip()

            cells[cell_id] = {
                "site_id": row["site_id"].strip(),
                "cluster": row["cluster"].strip(),
                "vendor": row["vendor"].strip(),
                "band_mhz": int(row["band_mhz"]),
                "status": row["status"].strip(),
                "decommissioned_at": parse_utc(
                    row.get("decommissioned_at")
                )
            }

    return cells


def load_maintenance():

    maintenance = []

    with open(
        MAINTENANCE_FILE,
        "r",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:

            start = datetime.fromisoformat(
                row["start_ist"].strip()
            )

            end = datetime.fromisoformat(
                row["end_ist"].strip()
            )

            if start.tzinfo is None:
                start = start.replace(tzinfo=IST)

            if end.tzinfo is None:
                end = end.replace(tzinfo=IST)

            maintenance.append({
                "site_id": row["site_id"].strip(),
                "start": start.astimezone(timezone.utc),
                "end": end.astimezone(timezone.utc)
            })

    return maintenance


def merge_site_incidents(incidents):

    grouped = {}

    for item in incidents:

        grouped.setdefault(
            item["site_id"],
            []
        ).append({
            "start": parse_utc(item["start"]),
            "end": parse_utc(item["end"]),
            "cell_ids": {item["cell_id"]},
            "intervals": item["intervals"]
        })

    merged = []

    for site_id, records in grouped.items():

        records.sort(
            key=lambda x: x["start"]
        )

        current = None

        for item in records:

            if current is None:
                current = item.copy()
                continue

            # Merge overlapping incidents at the same site.
            if item["start"] < current["end"]:

                current["end"] = max(
                    current["end"],
                    item["end"]
                )

                current["cell_ids"].update(
                    item["cell_ids"]
                )

                current["intervals"] = max(
                    current["intervals"],
                    item["intervals"]
                )

            else:

                merged.append({
                    "site_id": site_id,
                    **current
                })

                current = item.copy()

        if current is not None:

            merged.append({
                "site_id": site_id,
                **current
            })

    return merged


def classify_incidents(incidents, maintenance):

    result = []

    for incident in incidents:

        planned = False

        for window in maintenance:

            if (
                window["site_id"] == incident["site_id"]
                and incident["start"] >= window["start"]
                and incident["end"] <= window["end"]
            ):

                planned = True
                break

        result.append({

            "site_id": incident["site_id"],

            "cell_ids": sorted(
                incident["cell_ids"]
            ),

            "start": incident["start"].isoformat(),

            "end": incident["end"].isoformat(),

            "duration_minutes": (
                incident["end"] - incident["start"]
            ).total_seconds() / 60,

            "classification": (
                "planned" if planned else "unplanned"
            )

        })

    return result


def write_json(filename, data):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = OUTPUT_DIR / filename

    document = {
        "handover_ref": HANDOVER_REF,
        **data
    }

    temporary_path = output_path.with_suffix(".tmp")

    with open(
        temporary_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            document,
            file,
            indent=2
        )

    os.replace(
        temporary_path,
        output_path
    )

    print(
        f"Generated {filename}: {output_path.stat().st_size} bytes"
    )


def build_missing_cell_status(cell_id, metadata):

    decommissioned_at = metadata["decommissioned_at"]

    interval_status = ["missing"] * TOTAL_INTERVALS

    if decommissioned_at:

        for interval in range(TOTAL_INTERVALS):

            interval_start = (
                FEED_START
                + timedelta(seconds=INTERVAL_SECONDS * interval)
            )

            if interval_start >= decommissioned_at:
                interval_status[interval] = "decommissioned"

    return {
        "cell_id": cell_id,
        "site_id": metadata["site_id"],
        "cluster": metadata["cluster"],
        "vendor": metadata["vendor"],
        "band_mhz": metadata["band_mhz"],
        "metadata_status": metadata["status"],
        "decommissioned_at": (
            decommissioned_at.isoformat()
            if decommissioned_at else None
        ),
        "traffic_gb": 0,
        "average_prb": None,
        "prb_readings": 0,
        "down_intervals": 0,
        "incident_count": 0,
        "sleeping_suspect": False,
        "network_status": (
            "decommissioned"
            if decommissioned_at else "insufficient_data"
        ),
        "interval_status": interval_status
    }


def run_pipeline(workers=4):

    print(f"\nRunning pipeline with {workers} workers...")

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Step 1: Load metadata.
    cells = load_cells()
    maintenance = load_maintenance()

    print("Cells loaded:", len(cells))
    print("Maintenance windows:", len(maintenance))

    # Step 2: Partition and externally sort the KPI CSV.
    partition_paths, total_rows = create_partitions(
        KPI_FILE,
        TEMP_DIR,
        workers
    )

    print("CSV rows partitioned:", total_rows)

    # Step 3: Process partitions using multiple workers.
    arguments = [
        (str(path), cells)
        for path in partition_paths
    ]

    with ProcessPoolExecutor(
        max_workers=workers
    ) as executor:

        results = list(
            executor.map(
                process_partition,
                arguments
            )
        )

    print("Workers completed:", len(results))

    # Step 4: Aggregate worker results.
    clean_count = sum(
        item["clean_count"]
        for item in results
    )

    total_traffic_bytes = sum(
        item["total_traffic_bytes"]
        for item in results
    )

    prb_sum = sum(
        item["prb_sum"]
        for item in results
    )

    prb_count = sum(
        item["prb_count"]
        for item in results
    )

    all_incidents = [
        incident
        for item in results
        for incident in item["incidents"]
    ]

    all_sleeping_cells = [
        cell
        for item in results
        for cell in item["sleeping_cells"]
    ]

    # Step 5: Aggregate cell-level timeline status.
    all_cells_status = [
        cell
        for item in results
        for cell in item["cells_status"]
    ]

    # Include metadata cells that had no KPI readings.
    processed_cell_ids = {
        cell["cell_id"]
        for cell in all_cells_status
    }

    for cell_id, metadata in cells.items():

        if cell_id not in processed_cell_ids:

            all_cells_status.append(
                build_missing_cell_status(
                    cell_id,
                    metadata
                )
            )

    all_cells_status.sort(
        key=lambda cell: cell["cell_id"]
    )

    print("Cell status records:", len(all_cells_status))

    # Step 6: Merge overlapping incidents at the same site.
    site_incidents = merge_site_incidents(
        all_incidents
    )

    classified_incidents = classify_incidents(
        site_incidents,
        maintenance
    )

    # Step 7: Calculate summary metrics.
    total_traffic_gb = (
        total_traffic_bytes / 1_000_000_000
    )

    average_prb = (
        prb_sum / prb_count
        if prb_count else 0
    )

    unplanned_incidents = [
        incident
        for incident in classified_incidents
        if incident["classification"] == "unplanned"
    ]

    summary = {

        "total_cells": len(cells),

        "clean_readings": clean_count,

        "total_traffic_gb": round(
            total_traffic_gb,
            2
        ),

        "total_incidents": len(
            classified_incidents
        ),

        "unplanned_incidents": len(
            unplanned_incidents
        ),

        "average_prb": round(
            average_prb,
            2
        ),

        "sleeping_cells_count": len(
            all_sleeping_cells
        )

    }

    # Step 8: Write processed JSON files.
    write_json(
        "summary.json",
        summary
    )

    write_json(
        "traffic.json",
        {
            "total_traffic_gb": round(
                total_traffic_gb,
                2
            )
        }
    )

    write_json(
        "incidents.json",
        {
            "incidents": classified_incidents,
            "unplanned_count": len(
                unplanned_incidents
            )
        }
    )

    write_json(
        "sleeping_cells.json",
        {
            "sleeping_cells": all_sleeping_cells
        }
    )

    write_json(
        "cells_status.json",
        {
            "total_cells": len(all_cells_status),
            "intervals_per_cell": TOTAL_INTERVALS,
            "interval_duration_minutes": 5,
            "cells": all_cells_status
        }
    )

    print("\nPipeline completed successfully!")

    print("\nSummary:")
    print(json.dumps(summary, indent=2))

    return summary


if __name__ == "__main__":

    try:

        run_pipeline(workers=1)

        run_pipeline(workers=4)

    finally:

        shutil.rmtree(
            TEMP_DIR,
            ignore_errors=True
        )
