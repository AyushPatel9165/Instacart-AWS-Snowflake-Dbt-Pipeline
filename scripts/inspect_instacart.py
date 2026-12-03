import csv
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "data" / "raw"

EXPECTED_FILES = {
    "aisles.csv": ("aisle_id", "aisle"),
    "departments.csv": ("department_id", "department"),
    "orders.csv": (
        "order_id",
        "user_id",
        "eval_set",
        "order_number",
        "order_dow",
        "order_hour_of_day",
        "days_since_prior_order",
    ),
    "order_products__prior.csv": (
        "order_id",
        "product_id",
        "add_to_cart_order",
        "reordered",
    ),
    "order_products__train.csv": (
        "order_id",
        "product_id",
        "add_to_cart_order",
        "reordered",
    ),
    "products.csv": (
        "product_id",
        "product_name",
        "aisle_id",
        "department_id",
    ),
}

DISTRIBUTION_COLUMNS = {
    "orders.csv": ("eval_set",),
    "order_products__prior.csv": ("reordered",),
    "order_products__train.csv": ("reordered",),
}


@dataclass(frozen=True)
class CsvProfile:
    row_count: int
    null_counts: dict[str, int]
    value_counts: dict[str, Counter[str]]


def inspect_csv(
    path: Path,
    expected_columns: tuple[str, ...],
    distribution_columns: tuple[str, ...] = (),
) -> CsvProfile:
    null_counts = {column: 0 for column in expected_columns}
    value_counts = {column: Counter() for column in distribution_columns}

    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.reader(csv_file)
        try:
            columns = tuple(next(reader))
        except StopIteration as exc:
            raise ValueError(f"{path} is empty and has no header") from exc

        if columns != expected_columns:
            raise ValueError(
                f"{path} has unexpected columns: {columns}; "
                f"expected {expected_columns}"
            )

        distribution_indexes = {
            column: columns.index(column) for column in distribution_columns
        }
        row_count = 0
        for row_count, row in enumerate(reader, start=1):
            if len(row) != len(columns):
                raise ValueError(
                    f"{path} record {row_count + 1} has {len(row)} fields; "
                    f"expected {len(columns)}"
                )

            for index, value in enumerate(row):
                if not value.strip():
                    null_counts[columns[index]] += 1
            for column, index in distribution_indexes.items():
                value_counts[column][row[index]] += 1

    return CsvProfile(row_count, null_counts, value_counts)


def inspect_dataset(raw_dir: Path = RAW_DIR) -> None:
    missing = [
        filename
        for filename in EXPECTED_FILES
        if not (raw_dir / filename).is_file()
    ]
    if missing:
        raise FileNotFoundError(
            f"Missing required Instacart CSVs in {raw_dir}: "
            f"{', '.join(missing)}"
        )

    profiles = {}
    total_rows = 0
    total_size_mib = 0.0

    print("=" * 92)
    print("INSTACART DATASET PROFILING REPORT")
    print("=" * 92)
    print(
        f"{'File Name':<32} {'Size(MiB)':>10} "
        f"{'Rows':>14} {'Cols':>6} {'Null Cells':>14}"
    )
    print("-" * 92)

    for filename, expected_columns in EXPECTED_FILES.items():
        path = raw_dir / filename
        profile = inspect_csv(
            path, expected_columns, DISTRIBUTION_COLUMNS.get(filename, ())
        )
        size_mb = path.stat().st_size / (1024 * 1024)
        null_cells = sum(profile.null_counts.values())
        profiles[filename] = profile
        total_rows += profile.row_count
        total_size_mib += size_mb
        print(
            f"{filename:<32} {size_mb:>10.2f} {profile.row_count:>14,} "
            f"{len(expected_columns):>6} {null_cells:>14,}"
        )

    print("-" * 92)
    print(f"{'TOTAL':<32} {total_size_mib:>10.2f} {total_rows:>14,}")
    print("=" * 92)

    orders = profiles["orders.csv"]
    first_order_nulls = orders.null_counts["days_since_prior_order"]
    print("\nKEY DATA QUALITY OBSERVATIONS:")
    print(
        "- Orders with no days_since_prior_order value: "
        f"{first_order_nulls:,}"
    )
    for filename, profile in profiles.items():
        for column, counts in profile.value_counts.items():
            distribution = ", ".join(
                f"{value or '<blank>'}={count:,}"
                for value, count in sorted(counts.items())
            )
            print(
                f"- {filename} {column} distribution: {distribution}"
            )


if __name__ == "__main__":
    try:
        inspect_dataset()
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        raise SystemExit(f"[ERROR] {exc}") from exc
