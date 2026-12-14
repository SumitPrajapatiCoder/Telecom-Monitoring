
import csv
import zlib
from pathlib import Path


def create_partitions(csv_path, temp_dir, workers=4):
    """
    Stream the original CSV and distribute rows into disk partitions.

    Same cell_id always goes to the same partition.
    """

    temp_dir = Path(temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)

    partition_paths = [
        temp_dir / f"partition_{i}.csv"
        for i in range(workers)
    ]

    required_columns = {
        "ingest_seq",
        "ts",
        "cell_id",
        "dl_bytes_total",
        "avail_sec",
        "prb_util",
    }

    files = []
    writers = []

    try:
        for path in partition_paths:
            file = open(path, "w", newline="", encoding="utf-8")
            files.append(file)

        with open(csv_path, "r", newline="", encoding="utf-8-sig") as source:
            reader = csv.DictReader(source)

            if not reader.fieldnames:
                raise ValueError("CSV has no header")

            missing = required_columns - set(reader.fieldnames)

            if missing:
                raise ValueError(
                    f"Missing required columns: {sorted(missing)}"
                )

            for file in files:
                writers.append(
                    csv.DictWriter(
                        file,
                        fieldnames=reader.fieldnames
                    )
                )
                writers[-1].writeheader()

            total_rows = 0

            for row in reader:
                cell_id = row["cell_id"].strip()

                if not cell_id:
                    continue

                # Stable hashing: same cell always reaches same worker.
                partition = (
                    zlib.crc32(cell_id.encode("utf-8")) % workers
                )

                writers[partition].writerow(row)
                total_rows += 1

        return partition_paths, total_rows

    finally:
        for file in files:
            file.close()
