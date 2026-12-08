import csv
import json
import re
from collections import defaultdict
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path


SOURCE_PATTERN = re.compile(
    r"Streaming_History_(Audio|Video)_\d{4}(?:_\d+)?\.json"
)


def load_records(source_path):
    with source_path.open(encoding="utf-8") as source_file:
        records = json.load(source_file)

    if not isinstance(records, list):
        raise ValueError(f"{source_path} must contain a JSON array")

    return records


def get_record_year(record, source_path, record_number):
    if not isinstance(record, dict):
        raise ValueError(
            f"{source_path}: record {record_number} must be a JSON object"
        )

    timestamp = record.get("ts")
    if not isinstance(timestamp, str):
        raise ValueError(
            f"{source_path}: record {record_number} has no valid 'ts' value"
        )

    try:
        return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).year
    except ValueError as error:
        raise ValueError(
            f"{source_path}: record {record_number} has invalid timestamp "
            f"{timestamp!r}"
        ) from error


def convert_extended_history():
    project_dir = Path(__file__).resolve().parent
    input_dir = project_dir / "spotify_data_json" / "Spotify Extended Streaming History"
    output_dir = project_dir / "spotify_data_csv"
    source_files = sorted(
        path
        for path in input_dir.glob("Streaming_History_*.json")
        if SOURCE_PATTERN.fullmatch(path.name)
    )

    if not source_files:
        raise FileNotFoundError(
            f"No extended streaming history JSON files found in {input_dir}"
        )

    counts = defaultdict(int)
    columns = []
    known_columns = set()

    for source_path in source_files:
        media_type = SOURCE_PATTERN.fullmatch(source_path.name).group(1)
        for record_number, record in enumerate(load_records(source_path), start=1):
            year = get_record_year(record, source_path, record_number)
            counts[(media_type, year)] += 1
            for column in record:
                if column not in known_columns:
                    columns.append(column)
                    known_columns.add(column)

    output_dir.mkdir(parents=True, exist_ok=True)

    with ExitStack() as output_stack:
        writers = {}
        all_writers = {}
        for media_type in sorted({media_type for media_type, _ in counts}):
            output_path = output_dir / f"Streaming_History_{media_type}_All.csv"
            output_file = output_stack.enter_context(
                output_path.open("w", encoding="utf-8-sig", newline="")
            )
            writer = csv.DictWriter(
                output_file,
                fieldnames=columns,
                extrasaction="raise",
            )
            writer.writeheader()
            all_writers[media_type] = writer

        for media_type, year in sorted(counts):
            output_path = output_dir / (
                f"Streaming_History_{media_type}_{year}.csv"
            )
            output_file = output_stack.enter_context(
                output_path.open("w", encoding="utf-8-sig", newline="")
            )
            writer = csv.DictWriter(
                output_file,
                fieldnames=columns,
                extrasaction="raise",
            )
            writer.writeheader()
            writers[(media_type, year)] = writer

        for source_path in source_files:
            media_type = SOURCE_PATTERN.fullmatch(source_path.name).group(1)
            for record_number, record in enumerate(load_records(source_path), start=1):
                year = get_record_year(record, source_path, record_number)
                writers[(media_type, year)].writerow(record)
                all_writers[media_type].writerow(record)

    for media_type, year in sorted(counts):
        output_path = output_dir / f"Streaming_History_{media_type}_{year}.csv"
        print(f"Wrote {counts[(media_type, year)]:,} records to {output_path}")

    for media_type in sorted(all_writers):
        total_records = sum(
            count for (record_media_type, _), count in counts.items()
            if record_media_type == media_type
        )
        output_path = output_dir / f"Streaming_History_{media_type}_All.csv"
        print(f"Wrote {total_records:,} records to {output_path}")


if __name__ == "__main__":
    convert_extended_history()