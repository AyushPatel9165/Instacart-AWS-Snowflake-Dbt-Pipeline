import csv
import json
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
LANDING_DIR = ROOT_DIR / "data" / "landing"
CSV_SCHEMAS = {
    "orders": (
        "order_id",
        "user_id",
        "eval_set",
        "order_number",
        "order_dow",
        "order_hour_of_day",
        "days_since_prior_order",
    ),
    "order_products__prior": (
        "order_id",
        "product_id",
        "add_to_cart_order",
        "reordered",
    ),
    "order_products__train": (
        "order_id",
        "product_id",
        "add_to_cart_order",
        "reordered",
    ),
}
REQUIRED_HIERARCHY_KEYS = {
    "aisle_id",
    "aisle",
    "department_id",
    "department",
}
MULTIPART_SIZE = 8 * 1024 * 1024


@dataclass(frozen=True)
class ValidatedFile:
    path: Path
    data_format: str
    table: str
    row_count: int
    size_bytes: int


def _require_nonempty_file(path: Path) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"Required landing file not found: {path}")
    if path.stat().st_size == 0:
        raise ValueError(f"Landing file is empty: {path}")


def validate_csv(path: Path, expected_columns: tuple[str, ...]) -> int:
    _require_nonempty_file(path)

    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.reader(csv_file)
        try:
            columns = tuple(next(reader))
        except StopIteration as exc:
            raise ValueError(f"CSV has no header: {path}") from exc

        if columns != expected_columns:
            raise ValueError(
                f"Unexpected columns in {path}: {columns}; "
                f"expected {expected_columns}"
            )

        row_count = 0
        for row_count, row in enumerate(reader, start=1):
            if len(row) != len(columns):
                raise ValueError(
                    f"Malformed CSV record {row_count + 1} in {path}: "
                    f"found {len(row)} fields, expected {len(columns)}"
                )

    if row_count == 0:
        raise ValueError(f"CSV contains a header but no data rows: {path}")
    return row_count


def _reject_non_json_constant(value: str) -> None:
    raise ValueError(f"Non-standard JSON constant: {value}")


def validate_jsonl(path: Path) -> int:
    _require_nonempty_file(path)
    row_count = 0

    with path.open("r", encoding="utf-8") as json_file:
        for line_number, line in enumerate(json_file, start=1):
            if not line.strip():
                raise ValueError(f"Blank JSONL record at {path}:{line_number}")
            try:
                record = json.loads(
                    line, parse_constant=_reject_non_json_constant
                )
            except ValueError as exc:
                raise ValueError(
                    f"Invalid JSON at {path}:{line_number}: {exc}"
                ) from exc

            if not isinstance(record, dict):
                raise ValueError(
                    f"JSONL record must be an object at {path}:{line_number}"
                )
            if "product_id" not in record or "product_name" not in record:
                raise ValueError(
                    f"JSONL record is missing product fields "
                    f"at {path}:{line_number}"
                )
            hierarchy = record.get("hierarchy")
            if not isinstance(hierarchy, dict):
                raise ValueError(
                    f"JSONL hierarchy must be an object "
                    f"at {path}:{line_number}"
                )
            missing_keys = REQUIRED_HIERARCHY_KEYS.difference(hierarchy)
            if missing_keys:
                raise ValueError(
                    f"JSONL hierarchy is missing keys {sorted(missing_keys)} "
                    f"at {path}:{line_number}"
                )
            row_count += 1

    if row_count == 0:
        raise ValueError(f"JSONL contains no records: {path}")
    return row_count


def validate_landing_files(
    landing_dir: Path = LANDING_DIR,
) -> list[ValidatedFile]:
    validated_files = []
    csv_dir = landing_dir / "csv"
    for table, columns in CSV_SCHEMAS.items():
        path = csv_dir / f"{table}.csv"
        row_count = validate_csv(path, columns)
        validated_files.append(
            ValidatedFile(
                path=path,
                data_format="csv",
                table=table,
                row_count=row_count,
                size_bytes=path.stat().st_size,
            )
        )

    json_path = landing_dir / "json" / "products_catalog.jsonl"
    row_count = validate_jsonl(json_path)
    validated_files.append(
        ValidatedFile(
            path=json_path,
            data_format="jsonl",
            table="products_catalog",
            row_count=row_count,
            size_bytes=json_path.stat().st_size,
        )
    )
    return validated_files


def build_s3_key(validated_file: ValidatedFile, ingest_date: str) -> str:
    if validated_file.data_format == "csv":
        return (
            f"bronze/csv/{validated_file.table}/"
            f"ingest_date={ingest_date}/{validated_file.path.name}"
        )
    return (
        "bronze/json/products_catalog/"
        f"ingest_date={ingest_date}/products_catalog.jsonl"
    )


def build_manifest(
    bucket: str, ingest_date: str, validated_files: list[ValidatedFile]
) -> dict:
    files = [
        {
            "format": item.data_format,
            "table": item.table,
            "source_file": item.path.name,
            "s3_uri": f"s3://{bucket}/{build_s3_key(item, ingest_date)}",
            "size_bytes": item.size_bytes,
            "row_count": item.row_count,
        }
        for item in validated_files
    ]
    return {
        "dataset": "instacart",
        "ingest_date": ingest_date,
        "bucket": bucket,
        "total_row_count": sum(item.row_count for item in validated_files),
        "files": files,
    }


def upload_batch(
    bucket: str,
    region: str,
    ingest_date: str,
    validated_files: list[ValidatedFile],
) -> None:
    try:
        import boto3
        from boto3.s3.transfer import TransferConfig
    except ImportError as exc:
        raise RuntimeError(
            "boto3 is required for S3 upload; install requirements.txt first"
        ) from exc

    transfer_config = TransferConfig(
        multipart_threshold=MULTIPART_SIZE,
        multipart_chunksize=MULTIPART_SIZE,
    )
    client = boto3.client("s3", region_name=region)

    for item in validated_files:
        key = build_s3_key(item, ingest_date)
        print(f"Uploading {item.path} to s3://{bucket}/{key}")
        client.upload_file(
            str(item.path), bucket, key, Config=transfer_config
        )

    manifest = build_manifest(bucket, ingest_date, validated_files)
    manifest_key = f"bronze/_manifests/ingest_date={ingest_date}/manifest.json"
    client.put_object(
        Bucket=bucket,
        Key=manifest_key,
        Body=json.dumps(manifest, indent=2).encode("utf-8"),
        ContentType="application/json",
    )
    print(f"Uploaded batch manifest to s3://{bucket}/{manifest_key}")


def load_aws_configuration() -> tuple[str, str]:
    try:
        from dotenv import load_dotenv
    except ImportError as exc:
        raise RuntimeError(
            "python-dotenv is required; install requirements.txt first"
        ) from exc

    load_dotenv(ROOT_DIR / ".env")
    bucket = os.environ.get("S3_BUCKET_NAME")
    region = os.environ.get("AWS_REGION", "ap-south-1")
    if not bucket:
        raise ValueError(
            "S3_BUCKET_NAME is not set in the environment or .env"
        )
    return bucket, region


def main() -> None:
    validated_files = validate_landing_files()
    bucket, region = load_aws_configuration()
    ingest_date = date.today().isoformat()
    upload_batch(bucket, region, ingest_date, validated_files)


if __name__ == "__main__":
    main()
