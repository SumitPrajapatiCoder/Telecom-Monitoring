
import csv
import heapq
import shutil
import zlib

from pathlib import Path
from datetime import datetime, timezone


CHUNK_SIZE = 20_000


def parse_time(value):
    value = str(value).strip().replace("Z", "+00:00")

    parsed = datetime.fromisoformat(value)

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def sort_key(row):
    """
    Sort by:
    1. cell_id
    2. timestamp
    3. ingest_seq

    ingest_seq ascending means the highest sequence
    for a duplicate timestamp appears last.
    """

    return (
        row["cell_id"].strip(),
        parse_time(row["ts"]),
        int(row["ingest_seq"])
    )


def write_sorted_chunk(rows, fieldnames, chunk_path):
    """Sort a bounded chunk and write it to disk."""

    rows.sort(key=sort_key)

    with open(
        chunk_path,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(rows)


def read_chunk_row(reader):
    try:
        return next(reader)
    except StopIteration:
        return None


def merge_sorted_chunks(chunk_paths, output_path, fieldnames):
    """
    Merge multiple already-sorted CSV files.

    Only one current row per chunk is held in memory.
    """

    files = []
    readers = []
    heap = []

    try:
        for index, path in enumerate(chunk_paths):

            file = open(
                path,
                "r",
                newline="",
                encoding="utf-8"
            )

            files.append(file)

            reader = csv.DictReader(file)
            readers.append(reader)

            row = read_chunk_row(reader)

            if row is not None:

                heapq.heappush(
                    heap,
                    (
                        sort_key(row),
                        index,
                        row
                    )
                )

        with open(
            output_path,
            "w",
            newline="",
            encoding="utf-8"
        ) as output:

            writer = csv.DictWriter(
                output,
                fieldnames=fieldnames
            )

            writer.writeheader()

            while heap:

                _, index, row = heapq.heappop(heap)

                writer.writerow(row)

                next_row = read_chunk_row(
                    readers[index]
                )

                if next_row is not None:

                    heapq.heappush(
                        heap,
                        (
                            sort_key(next_row),
                            index,
                            next_row
                        )
                    )

    finally:

        for file in files:
            file.close()


def external_sort_partition(
    partition_path,
    sorted_path,
    temp_dir,
    partition_number,
    fieldnames
):
    """
    External sort using bounded chunks.

    Memory usage is proportional to CHUNK_SIZE,
    not the total partition size.
    """

    chunk_dir = (
        temp_dir / f"chunks_{partition_number}"
    )

    if chunk_dir.exists():
        shutil.rmtree(chunk_dir)

    chunk_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    chunk_paths = []
    rows = []

    with open(
        partition_path,
        "r",
        newline="",
        encoding="utf-8"
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:

            rows.append(row)

            if len(rows) >= CHUNK_SIZE:

                chunk_path = (
                    chunk_dir /
                    f"chunk_{len(chunk_paths)}.csv"
                )

                write_sorted_chunk(
                    rows,
                    fieldnames,
                    chunk_path
                )

                chunk_paths.append(chunk_path)
                rows = []

    # Write the remaining rows.
    if rows:

        chunk_path = (
            chunk_dir /
            f"chunk_{len(chunk_paths)}.csv"
        )

        write_sorted_chunk(
            rows,
            fieldnames,
            chunk_path
        )

        chunk_paths.append(chunk_path)

    # Create an empty sorted CSV if there are no rows.
    if not chunk_paths:

        with open(
            sorted_path,
            "w",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=fieldnames
            )

            writer.writeheader()

    else:

        merge_sorted_chunks(
            chunk_paths,
            sorted_path,
            fieldnames
        )

    # Remove temporary chunks and the unsorted partition.
    shutil.rmtree(chunk_dir)

    partition_path.unlink()


def create_partitions(csv_path, temp_dir, workers=4):
    """
    Stream the original CSV into disk partitions.

    Same cell_id always goes to the same partition.

    Each resulting partition is externally sorted.
    """

    if workers < 1:
        raise ValueError("workers must be at least 1")

    temp_dir = Path(temp_dir)

    if temp_dir.exists():
        shutil.rmtree(temp_dir)

    temp_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    partition_paths = [
        temp_dir / f"partition_{i}_sorted.csv"
        for i in range(workers)
    ]

    raw_paths = [
        temp_dir / f"partition_{i}_raw.csv"
        for i in range(workers)
    ]

    required_columns = {
        "ingest_seq",
        "ts",
        "cell_id",
        "dl_bytes_total",
        "avail_sec",
        "prb_util"
    }

    files = []
    writers = []

    total_rows = 0

    try:

        # Open one raw partition per worker.
        for path in raw_paths:

            file = open(
                path,
                "w",
                newline="",
                encoding="utf-8"
            )

            files.append(file)

        with open(
            csv_path,
            "r",
            newline="",
            encoding="utf-8-sig"
        ) as source:

            reader = csv.DictReader(source)

            if not reader.fieldnames:
                raise ValueError("CSV has no header")

            fieldnames = reader.fieldnames

            missing = (
                required_columns - set(fieldnames)
            )

            if missing:

                raise ValueError(
                    f"Missing required columns: {sorted(missing)}"
                )

            for file in files:

                writer = csv.DictWriter(
                    file,
                    fieldnames=fieldnames
                )

                writer.writeheader()
                writers.append(writer)

            # Stream input rows without loading the whole CSV.
            for row in reader:

                cell_id = row["cell_id"].strip()

                if not cell_id:
                    continue

                partition = (
                    zlib.crc32(
                        cell_id.encode("utf-8")
                    ) % workers
                )

                writers[partition].writerow(row)

                total_rows += 1

    finally:

        for file in files:
            file.close()

    # Sort each partition using bounded-memory external sorting.
    for index in range(workers):

        print(
            f"Sorting partition {index + 1}/{workers}..."
        )

        external_sort_partition(
            raw_paths[index],
            partition_paths[index],
            temp_dir,
            index,
            fieldnames
        )

    return partition_paths, total_rows


def merge_sorted_csv_files(base_path, late_path, output_path):
    """
    Merge two already-sorted CSV files into one sorted CSV file.
    Reads one row at a time instead of loading either file into memory.
    """

    output_path = Path(output_path)
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with (
        open(base_path, "r", newline="", encoding="utf-8-sig") as base_file,
        open(late_path, "r", newline="", encoding="utf-8-sig") as late_file,
        open(output_path, "w", newline="", encoding="utf-8") as output_file
    ):

        base_reader = csv.DictReader(base_file)
        late_reader = csv.DictReader(late_file)

        fieldnames = base_reader.fieldnames

        if not fieldnames:
            raise ValueError("Base partition has no CSV header.")

        if late_reader.fieldnames != fieldnames:
            raise ValueError(
                "Base and late CSV partition headers do not match."
            )

        writer = csv.DictWriter(
            output_file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        base_row = read_chunk_row(base_reader)
        late_row = read_chunk_row(late_reader)

        while base_row is not None and late_row is not None:

            if sort_key(base_row) <= sort_key(late_row):

                writer.writerow(base_row)
                base_row = read_chunk_row(base_reader)

            else:

                writer.writerow(late_row)
                late_row = read_chunk_row(late_reader)

        while base_row is not None:

            writer.writerow(base_row)
            base_row = read_chunk_row(base_reader)

        while late_row is not None:

            writer.writerow(late_row)
            late_row = read_chunk_row(late_reader)
