
import csv
from datetime import datetime, timezone

FEED_START = datetime(
    2026, 12, 7,
    tzinfo=timezone.utc
)


def parse_time(value):
    return datetime.fromisoformat(
        value.replace("Z", "+00:00")
    ).astimezone(timezone.utc)


def process_partition(args):

    partition_path, cells = args

    # Deduplicate by cell and timestamp.
    readings = {}

    with open(
        partition_path,
        "r",
        newline="",
        encoding="utf-8"
    ) as file:

        for row in csv.DictReader(file):

            cell_id = row["cell_id"].strip()
            ts = parse_time(row["ts"])

            key = (cell_id, ts)

            seq = int(row["ingest_seq"])

            previous = readings.get(key)

            if (
                previous is None
                or seq > int(previous["ingest_seq"])
            ):
                readings[key] = row

    # A1: count all deduplicated readings.
    clean_count = len(readings)

    by_cell = {}

    for (cell_id, ts), row in readings.items():

        if cell_id not in cells:
            continue

        by_cell.setdefault(
            cell_id, []
        ).append((ts, row))

    total_traffic = 0
    prb_sum = 0.0
    prb_count = 0

    incidents = []
    sleeping_cells = []

    for cell_id, entries in by_cell.items():

        entries.sort(key=lambda item: item[0])

        metadata = cells[cell_id]

        # PRB average uses all deduplicated readings.
        for ts, row in entries:

            value = row.get("prb_util", "").strip()

            if value:

                prb = float(value)

                if metadata["vendor"].upper() == "CHARLIE":
                    prb *= 100

                prb_sum += prb
                prb_count += 1

        previous_counter = None
        previous_ts = None

        down_start = None
        down_end = None
        down_count = 0

        cell_traffic = []

        decommissioned_at = metadata["decommissioned_at"]

        def close_incident():

            nonlocal down_start, down_end, down_count

            if down_count >= 2:

                incidents.append({
                    "cell_id": cell_id,
                    "site_id": metadata["site_id"],
                    "start": down_start.isoformat(),
                    "end": (
                        down_end.timestamp() + 300
                    ),
                    "intervals": down_count,
                })

            down_start = None
            down_end = None
            down_count = 0

        for ts, row in entries:

            # Ignore post-decommission readings for
            # traffic and fault detection.
            if (
                decommissioned_at
                and ts >= decommissioned_at
            ):
                continue

            counter = int(row["dl_bytes_total"])

            if previous_counter is None:

                volume = 0

            elif counter < previous_counter:

                volume = counter

            else:

                volume = counter - previous_counter

            total_traffic += volume

            previous_counter = counter

            interval = int(
                (ts - FEED_START).total_seconds() // 300
            )

            available = int(row["avail_sec"])

            cell_traffic.append({
                "interval": interval,
                "traffic": volume,
                "avail_sec": available,
            })

            is_down = available == 0

            # A missing 5-minute interval breaks
            # the consecutive-down sequence.
            consecutive = (
                previous_ts is not None
                and (ts - previous_ts).total_seconds() == 300
            )

            if not consecutive and down_count:
                close_incident()

            if is_down:

                if down_start is None:
                    down_start = ts

                down_end = ts
                down_count += 1

            elif down_count:

                close_incident()

            previous_ts = ts

        if down_count:
            close_incident()

        # Day 2 vs same 5-minute slot on Day 1.
        lookup = {
            item["interval"]: item
            for item in cell_traffic
        }

        suspicious = []

        for item in cell_traffic:

            interval = item["interval"]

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

            if previous is not None and interval == previous + 1:
                streak += 1
            else:
                streak = 1

            longest = max(longest, streak)
            previous = interval

        if longest >= 6:

            sleeping_cells.append({
                "cell_id": cell_id,
                "site_id": metadata["site_id"],
                "suspicious_intervals": suspicious,
                "longest_zero_traffic_streak": longest,
            })

    return {
        "clean_count": clean_count,
        "total_traffic_bytes": total_traffic,
        "prb_sum": prb_sum,
        "prb_count": prb_count,
        "incidents": incidents,
        "sleeping_cells": sleeping_cells,
    }
