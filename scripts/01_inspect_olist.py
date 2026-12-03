from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw")

EXPECTED_FILES = [
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "olist_geolocation_dataset.csv",
    "product_category_name_translation.csv",
]


def inspect_dataset():
    print("=" * 100)
    print("OLIST DATASET PROFILING REPORT")
    print("=" * 100)

    missing = [f for f in EXPECTED_FILES if not (RAW_DIR / f).exists()]
    if missing:
        print(f"[ERROR] Ye files data/raw/ mein nahi mili: {missing}")
        return

    total_rows = 0
    total_size_mb = 0.0

    print(f"{'File Name':<42} {'Size(MB)':>9} {'Rows':>12} {'Cols':>6} {'Null Cells':>12}")
    print("-" * 100)

    for filename in EXPECTED_FILES:
        path = RAW_DIR / filename
        size_mb = path.stat().st_size / (1024 * 1024)
        # utf-8-sig handles BOM characters in translation CSV
        df = pd.read_csv(path, encoding="utf-8-sig")
        null_cells = int(df.isna().sum().sum())

        total_rows += len(df)
        total_size_mb += size_mb

        print(f"{filename:<42} {size_mb:>9.2f} {len(df):>12,} {len(df.columns):>6} {null_cells:>12,}")

    print("-" * 100)
    print(f"{'TOTAL':<42} {total_size_mb:>9.2f} {total_rows:>12,}")
    print("=" * 100)

    # Real-world Data Engineering gotchas check!
    print("\nKEY DATA QUALITY OBSERVATIONS (Jo hum Silver Layer mein fix karenge):")

    geo = pd.read_csv(RAW_DIR / "olist_geolocation_dataset.csv")
    print(
        f"1. Geolocation duplicates: Total rows = {len(geo):,}, "
        f"Unique zip prefixes = {geo['geolocation_zip_code_prefix'].nunique():,}"
    )

    cust = pd.read_csv(RAW_DIR / "olist_customers_dataset.csv")
    print(
        f"2. Customers ID vs Unique ID: customer_id = {cust['customer_id'].nunique():,}, "
        f"customer_unique_id = {cust['customer_unique_id'].nunique():,} (Repeat buyers exist!)"
    )

    prod = pd.read_csv(RAW_DIR / "olist_products_dataset.csv")
    typo_cols = [c for c in prod.columns if "lenght" in c]
    print(f"3. Products column typos found: {typo_cols}")

    orders = pd.read_csv(RAW_DIR / "olist_orders_dataset.csv")
    print(f"4. Order statuses: {orders['order_status'].value_counts().to_dict()}")


if __name__ == "__main__":
    inspect_dataset()
