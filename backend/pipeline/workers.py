
import csv

from itertools import groupby
from datetime import datetime, timezone, timedelta


FEED_START = datetime(
    2026, 12, 7,
    tzinfo=timezone.utc
)

TOTAL_INTERVALS = 576
INTERVAL_SECONDS = 300

# Updated change request:
# An incident requires at least 3 consecutive down intervals.
MIN_INCIDENT_INTERVALS = 3

# Sleeping-cell detection threshold.
MIN_SLEEPING_INTERVALS = 6


def parse_time(value):

    if isinstance(value, datetime):

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    value = str(value).strip().replace("Z", "+00:00")

    parsed = datetime.fromisoformat(value)

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def parse_optional_float(value):

    if value is None:
        return None

    value = str(value).strip()

    if value.lower() in ("", "null", "none", "nan"):
        return None

    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def get_deduplicated_cell_rows(rows):
    """
    Keep the row with the highest ingest_seq
    for each cell and timestamp.
    """

    latest_by_timestamp = {}

    for row in rows:

        ts = parse_time(row["ts"])

        previous = latest_by_timestamp.get(ts)

        if (
            previous is None
            or int(row["ingest_seq"]) > int(previous["ingest_seq"])
        ):
            latest_by_timestamp[ts] = row

    return sorted(
        latest_by_timestamp.items(),
        key=lambda item: item[0]
    )


def process_cell(cell_id, entries, metadata):

    total_traffic = 0

    prb_sum = 0.0
    prb_count = 0

    incidents = []
    cell_traffic = []

    previous_counter = None
    previous_ts = None

    down_start = None
    down_end = None
    down_count = 0

    decommissioned_at = metadata["decommissioned_at"]

    # Complete 48-hour timeline.
    interval_status = ["missing"] * TOTAL_INTERVALS

    # Mark intervals after decommissioning.
    if decommissioned_at:

        for interval in range(TOTAL_INTERVALS):

            interval_start = (
                FEED_START
                + timedelta(
                    seconds=interval * INTERVAL_SECONDS
                )
            )

            if interval_start >= decommissioned_at:
                interval_status[interval] = "decommissioned"

    # -------------------------------------------------
    # INCIDENT CLOSING FUNCTION
    # -------------------------------------------------

    def close_incident():

        nonlocal down_start, down_end, down_count

        # Updated rule: minimum 3 consecutive down intervals.
        if down_count >= MIN_INCIDENT_INTERVALS:

            incidents.append({

                "cell_id": cell_id,

                "site_id": metadata["site_id"],

                "start": down_start.isoformat(),

                "end": (
                    down_end
                    + timedelta(seconds=INTERVAL_SECONDS)
                ).isoformat(),

                "intervals": down_count

            })

        down_start = None
        down_end = None
        down_count = 0

    # -------------------------------------------------
    # STEP 1: CALCULATE AVERAGE PRB
    # -------------------------------------------------

    # PRB is calculated over all clean readings.
    # CHARLIE stores PRB as a ratio.
    # ALPHA and BRAVO store PRB as a percentage.

    for ts, row in entries:

        value = parse_optional_float(
            row.get("prb_util")
        )

        if value is None:
            continue

        if metadata["vendor"].upper() == "CHARLIE":
            value *= 100

        # PRB percentage must be between 0 and 100.
        # Invalid normalized values are excluded.
        if not 0 <= value <= 100:
            continue

        prb_sum += value
        prb_count += 1

    # -------------------------------------------------
    # STEP 2: CALCULATE TRAFFIC AND AVAILABILITY
    # -------------------------------------------------

    for ts, row in entries:

        # Ignore traffic and availability after decommissioning.
        if decommissioned_at and ts >= decommissioned_at:
            continue

        counter = int(row["dl_bytes_total"])

        # First reading contributes zero traffic.
        if previous_counter is None:

            volume = 0

        # Counter reset: current counter is new traffic.
        elif counter < previous_counter:

            volume = counter

        # Normal traffic calculation.
        else:

            volume = counter - previous_counter

        total_traffic += volume

        previous_counter = counter

        interval = int(
            (ts - FEED_START).total_seconds()
            // INTERVAL_SECONDS
        )

        if not 0 <= interval < TOTAL_INTERVALS:

            previous_ts = ts
            continue

        available = int(row["avail_sec"])

        cell_traffic.append({

            "interval": interval,

            "traffic": volume,

            "avail_sec": available

        })

        is_down = available == 0

        interval_status[interval] = (
            "down" if is_down else "healthy"
        )

        # Consecutive means exactly 5 minutes apart.
        # Missing intervals break a down streak.
        consecutive = (
            previous_ts is not None
            and (ts - previous_ts).total_seconds()
            == INTERVAL_SECONDS
        )

        if not consecutive and down_count > 0:
            close_incident()

        if is_down:

            if down_start is None:
                down_start = ts

            down_end = ts
            down_count += 1

        elif down_count > 0:

            close_incident()

        previous_ts = ts

    # Close any final down streak.
    if down_count > 0:
        close_incident()

    # -------------------------------------------------
    # STEP 3: SLEEPING-CELL DETECTION
    # -------------------------------------------------

    # Compare Day 2 traffic with the same Day 1 interval.

    lookup = {
        item["interval"]: item
        for item in cell_traffic
    }

    suspicious = []

    for item in cell_traffic:

        interval = item["interval"]

        # Only Day 2.
        if not 288 <= interval < 576:
            continue

        yesterday = lookup.get(interval - 288)

        if yesterday is None:
            continue

        if (
            item["avail_sec"] > 0
            and item["traffic"] == 0
            and yesterday["traffic"] > 0
            and yesterday["avail_sec"] > 0
        ):

            suspicious.append(interval)

    suspicious.sort()

    longest = 0
    streak = 0
    previous = None

    for interval in suspicious:

        if (
            previous is not None
            and interval == previous + 1
        ):

            streak += 1

        else:

            streak = 1

        longest = max(longest, streak)

        previous = interval

    sleeping_suspect = (
        longest >= MIN_SLEEPING_INTERVALS
    )

    sleeping_cells = []

    if sleeping_suspect:

        sleeping_cells.append({

            "cell_id": cell_id,

            "site_id": metadata["site_id"],

            "suspicious_intervals": suspicious,

            "longest_zero_traffic_streak": longest

        })

    # -------------------------------------------------
    # STEP 4: CELL-LEVEL METRICS
    # -------------------------------------------------

    average_prb = (
        prb_sum / prb_count
        if prb_count else None
    )

    down_intervals = sum(
        1
        for status in interval_status
        if status == "down"
    )

    # -------------------------------------------------
    # STEP 5: OVERALL NETWORK STATUS
    # -------------------------------------------------

    feed_end = (
        FEED_START
        + timedelta(
            seconds=TOTAL_INTERVALS * INTERVAL_SECONDS
        )
    )

    if decommissioned_at and decommissioned_at <= feed_end:

        overall_status = "decommissioned"

    elif incidents:

        overall_status = "incident"

    elif sleeping_suspect:

        overall_status = "sleeping_suspect"

    elif not cell_traffic:

        overall_status = "insufficient_data"

    elif down_intervals > 0:

        overall_status = "degraded"

    else:

        overall_status = "healthy"

    # -------------------------------------------------
    # STEP 6: CELL STATUS DOCUMENT
    # -------------------------------------------------

    cell_status = {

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

        "traffic_gb": round(
            total_traffic / 1_000_000_000,
            4
        ),

        "average_prb": (
            round(average_prb, 2)
            if average_prb is not None else None
        ),

        "prb_readings": prb_count,

        "down_intervals": down_intervals,

        "incident_count": len(incidents),

        "sleeping_suspect": sleeping_suspect,

        "network_status": overall_status,

        "interval_status": interval_status

    }

    return {

        "total_traffic_bytes": total_traffic,

        "prb_sum": prb_sum,

        "prb_count": prb_count,

        "incidents": incidents,

        "sleeping_cells": sleeping_cells,

        "cell_status": cell_status

    }


def process_partition(args):

    partition_path, cells = args

    clean_count = 0

    total_traffic = 0

    prb_sum = 0.0
    prb_count = 0

    incidents = []
    sleeping_cells = []
    cells_status = []

    with open(
        partition_path,
        "r",
        newline="",
        encoding="utf-8"
    ) as file:

        reader = csv.DictReader(file)

        # Partitions are sorted by cell_id and timestamp.
        for cell_id, rows in groupby(
            reader,
            key=lambda row: row["cell_id"].strip()
        ):

            entries = get_deduplicated_cell_rows(rows)

            clean_count += len(entries)

            metadata = cells.get(cell_id)

            if metadata is None:
                continue

            result = process_cell(
                cell_id,
                entries,
                metadata
            )

            total_traffic += result["total_traffic_bytes"]

            prb_sum += result["prb_sum"]

            prb_count += result["prb_count"]

            incidents.extend(
                result["incidents"]
            )

            sleeping_cells.extend(
                result["sleeping_cells"]
            )

            cells_status.append(
                result["cell_status"]
            )

    return {

        "clean_count": clean_count,

        "total_traffic_bytes": total_traffic,

        "prb_sum": prb_sum,

        "prb_count": prb_count,

        "incidents": incidents,

        "sleeping_cells": sleeping_cells,

        "cells_status": cells_status

    }
