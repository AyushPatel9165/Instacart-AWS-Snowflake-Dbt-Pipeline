import tempfile
import unittest
from pathlib import Path

from scripts.inspect_instacart import inspect_csv


class InspectCsvTests(unittest.TestCase):
    def test_profiles_rows_nulls_and_selected_value_counts(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "orders.csv"
            path.write_text(
                "order_id,eval_set,days_since_prior_order\n"
                "1,prior,5\n"
                "2,train,\n",
                encoding="utf-8",
            )

            profile = inspect_csv(
                path,
                ("order_id", "eval_set", "days_since_prior_order"),
                ("eval_set",),
            )

        self.assertEqual(profile.row_count, 2)
        self.assertEqual(profile.null_counts["days_since_prior_order"], 1)
        self.assertEqual(
            profile.value_counts["eval_set"], {"prior": 1, "train": 1}
        )

    def test_rejects_unexpected_header(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "orders.csv"
            path.write_text(
                "order_id,wrong_column\n1,value\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "unexpected columns"):
                inspect_csv(path, ("order_id", "eval_set"))

    def test_rejects_records_with_wrong_field_count(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "orders.csv"
            path.write_text(
                "order_id,eval_set\n1,prior,extra\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "record 2 has 3 fields"):
                inspect_csv(path, ("order_id", "eval_set"))


if __name__ == "__main__":
    unittest.main()
