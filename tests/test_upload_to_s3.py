import json
import tempfile
import unittest
from pathlib import Path

from src.etl.upload_to_s3 import (
    ValidatedFile,
    build_manifest,
    build_s3_key,
    validate_csv,
    validate_jsonl,
)


class ValidateCsvTests(unittest.TestCase):
    def test_counts_rows_with_streaming_csv_reader(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "orders.csv"
            path.write_text(
                "order_id,user_id\n1,a\n2,b\n",
                encoding="utf-8",
            )

            self.assertEqual(validate_csv(path, ("order_id", "user_id")), 2)

    def test_rejects_unexpected_columns(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "orders.csv"
            path.write_text("order_id,other\n1,a\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "Unexpected columns"):
                validate_csv(path, ("order_id", "user_id"))

    def test_rejects_malformed_record(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "orders.csv"
            path.write_text("order_id,user_id\n1,a,extra\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "Malformed CSV record"):
                validate_csv(path, ("order_id", "user_id"))

    def test_rejects_header_without_data_rows(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "orders.csv"
            path.write_text("order_id,user_id\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "no data rows"):
                validate_csv(path, ("order_id", "user_id"))


class ValidateJsonlTests(unittest.TestCase):
    def test_counts_records_and_checks_nested_schema(self):
        record = {
            "product_id": 1,
            "product_name": "Product",
            "hierarchy": {
                "aisle_id": 1,
                "aisle": "Aisle",
                "department_id": 1,
                "department": "Department",
            },
        }
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "products_catalog.jsonl"
            path.write_text(json.dumps(record) + "\n", encoding="utf-8")

            self.assertEqual(validate_jsonl(path), 1)

    def test_rejects_missing_hierarchy_key(self):
        record = {
            "product_id": 1,
            "product_name": "Product",
            "hierarchy": {"aisle_id": 1},
        }
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "products_catalog.jsonl"
            path.write_text(json.dumps(record) + "\n", encoding="utf-8")

            with self.assertRaisesRegex(
                ValueError, "hierarchy is missing keys"
            ):
                validate_jsonl(path)

    def test_rejects_nonstandard_nan_constant(self):
        record = '{"product_id": 1, "product_name": NaN, "hierarchy": {}}'
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "products_catalog.jsonl"
            path.write_text(record + "\n", encoding="utf-8")

            with self.assertRaisesRegex(
                ValueError, "Non-standard JSON constant"
            ):
                validate_jsonl(path)


class ManifestTests(unittest.TestCase):
    def test_builds_partitioned_keys_and_total_rows(self):
        item = ValidatedFile(
            path=Path("orders.csv"),
            data_format="csv",
            table="orders",
            row_count=2,
            size_bytes=24,
        )

        self.assertEqual(
            build_s3_key(item, "2026-12-03"),
            "bronze/csv/orders/ingest_date=2026-12-03/orders.csv",
        )
        manifest = build_manifest("test-bucket", "2026-12-03", [item])
        self.assertEqual(manifest["total_row_count"], 2)
        self.assertEqual(manifest["files"][0]["size_bytes"], 24)


if __name__ == "__main__":
    unittest.main()
