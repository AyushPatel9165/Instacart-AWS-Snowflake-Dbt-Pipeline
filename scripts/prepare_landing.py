import json
import shutil
from pathlib import Path

import pandas as pd

RAW_DIR = Path("data/raw")
CSV_OUT = Path("data/landing/csv")
JSON_OUT = Path("data/landing/json")


def clean_val(val):
    if pd.isna(val):
        return None
    if hasattr(val, "item"):
        return val.item()
    return val


def main():
    CSV_OUT.mkdir(parents=True, exist_ok=True)
    JSON_OUT.mkdir(parents=True, exist_ok=True)

    # 1. Copy 3 Large Fact CSV files (~678 MB, 37M+ rows — fast zero-RAM copy)
    csv_files = [
        "orders.csv",
        "order_products__prior.csv",
        "order_products__train.csv",
    ]
    print("=== 1. Preparing CSV Sources (Fact Tables) ===")
    for name in csv_files:
        src = RAW_DIR / name
        dst = CSV_OUT / name
        if not src.exists():
            raise FileNotFoundError(f"Missing file: {src}")
        shutil.copy2(src, dst)
        size_mb = dst.stat().st_size / (1024 * 1024)
        print(f"  [CSV]  {dst} ({size_mb:.1f} MB)")

    # 2. Merge products + aisles + departments into Nested JSONL
    print("\n=== 2. Preparing Nested JSON Source (Product Catalog) ===")
    products = pd.read_csv(RAW_DIR / "products.csv")
    aisles = pd.read_csv(RAW_DIR / "aisles.csv")
    departments = pd.read_csv(RAW_DIR / "departments.csv")

    merged = (
        products
        .merge(aisles, on="aisle_id", how="left")
        .merge(departments, on="department_id", how="left")
    )

    json_path = JSON_OUT / "products_catalog.jsonl"
    with json_path.open("w", encoding="utf-8") as f:
        for row in merged.to_dict(orient="records"):
            record = {
                "product_id": clean_val(row["product_id"]),
                "product_name": clean_val(row["product_name"]),
                "hierarchy": {
                    "aisle_id": clean_val(row["aisle_id"]),
                    "aisle": clean_val(row["aisle"]),
                    "department_id": clean_val(row["department_id"]),
                    "department": clean_val(row["department"]),
                },
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    json_mb = json_path.stat().st_size / (1024 * 1024)
    print(
        f"  [JSON] {json_path} "
        f"({len(merged):,} nested records, {json_mb:.2f} MB)"
    )
    print("\nDONE! Landing data (CSV + Nested JSON) ready hai!")


if __name__ == "__main__":
    main()
