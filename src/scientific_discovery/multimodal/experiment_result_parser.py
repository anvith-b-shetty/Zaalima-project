import csv
import json
import math
from pathlib import Path


REQUIRED_COLUMNS = [
    "sample_id",
    "temperature_c",
    "pH",
    "enzyme_activity_u_ml",
]


def parse_experiment_results(csv_path, output_path=None):
    """Parse enzyme experiment results from a CSV file."""

    csv_path = Path(csv_path)

    if not csv_path.is_file():
        raise FileNotFoundError(f"Dataset not found: {csv_path}")

    if csv_path.suffix.lower() != ".csv":
        raise ValueError("Input file must be a CSV.")

    records = []

    try:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)

            if reader.fieldnames is None:
                raise ValueError("CSV is empty or has no header row.")

            duplicate_columns = sorted({
                column for column in reader.fieldnames
                if reader.fieldnames.count(column) > 1
            })
            if duplicate_columns:
                raise ValueError(
                    "Duplicate CSV columns: "
                    + ", ".join(duplicate_columns)
                )

            missing_columns = [
                column for column in REQUIRED_COLUMNS
                if column not in reader.fieldnames
            ]

            if missing_columns:
                raise ValueError(
                    f"Missing required columns: {', '.join(missing_columns)}"
                )

            for row_number, row in enumerate(reader, start=2):
                try:
                    if None in row:
                        raise ValueError("row has extra fields")

                    sample_id_value = row.get("sample_id")
                    if sample_id_value is None or not str(sample_id_value).strip():
                        raise ValueError("sample_id is missing")
                    sample_id = str(sample_id_value).strip()

                    record = {}
                    for field in (
                        "temperature_c",
                        "pH",
                        "enzyme_activity_u_ml",
                    ):
                        value = row.get(field)
                        if value is None or not str(value).strip():
                            raise ValueError(f"{field} is missing")

                        numeric_value = float(value)
                        if not math.isfinite(numeric_value):
                            raise ValueError(
                                f"{field} must be a finite number"
                            )
                        record[field] = numeric_value

                    record = {
                        "sample_id": sample_id,
                        **record,
                    }
                    records.append(record)

                except (AttributeError, TypeError, ValueError) as error:
                    raise ValueError(
                        f"Invalid data on CSV row {row_number}: {error}"
                    ) from error
    except csv.Error as error:
        raise ValueError(f"Malformed CSV: {error}") from error

    result = {
        "source_file": csv_path.name,
        "record_count": len(records),
        "units": {
            "temperature_c": "°C",
            "pH": "unitless",
            "enzyme_activity_u_ml": "U/mL",
        },
        "records": records,
    }

    if output_path is not None:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with output_path.open("w", encoding="utf-8") as file:
            json.dump(result, file, indent=4, ensure_ascii=False)

        print(f"Parsed results saved to: {output_path}")

    return result