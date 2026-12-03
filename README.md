# Instacart-AWS-Snowflake-Dbt-Pipeline

An Instacart Market Basket Analysis data pipeline foundation for a 37M+ row, approximately 680 MB dataset. Python prepares and validates landing data, Amazon S3 stores the Bronze layer, and the planned analytics flow uses AWS Glue, Lambda, SNS, CloudWatch, Snowflake, dbt, and GitHub Actions CI/CD.

## Architecture

1. **Python landing preparation** copies the three large fact CSVs without loading them into memory and combines product, aisle, and department dimensions into nested JSON Lines.
2. **Amazon S3 Bronze** stores validated CSV and JSONL sources in date-partitioned prefixes and publishes a batch manifest with file sizes and row counts.
3. **AWS Glue** catalogs and transforms source data through the Medallion layers; **Lambda** can orchestrate ingestion, with **SNS** notifications and **CloudWatch** logs and monitoring.
4. **Snowflake** and **dbt** provide the warehouse models and analytics layer.
5. **GitHub Actions** is the intended CI/CD entry point for automated checks and deployment workflows.

The local Python preparation and S3 upload steps are implemented in this repository. AWS Glue, Lambda, SNS, CloudWatch, Snowflake, dbt, and CI/CD resources must be configured for the target account and environment.

## Dataset

Place the six Instacart Market Basket Analysis files in `data/raw/`:

| File | Expected columns |
| --- | --- |
| `orders.csv` | `order_id`, `user_id`, `eval_set`, `order_number`, `order_dow`, `order_hour_of_day`, `days_since_prior_order` |
| `order_products__prior.csv` | `order_id`, `product_id`, `add_to_cart_order`, `reordered` |
| `order_products__train.csv` | `order_id`, `product_id`, `add_to_cart_order`, `reordered` |
| `products.csv` | `product_id`, `product_name`, `aisle_id`, `department_id` |
| `aisles.csv` | `aisle_id`, `aisle` |
| `departments.csv` | `department_id`, `department` |

Together these files contain more than 37 million rows and about 680 MB of source data. The `data/` directory is ignored by Git; keep the source and generated landing files local or store them in S3.

## Setup

Requires Python 3.9 or newer.

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set the AWS values in `.env` or configure AWS credentials through an IAM role or AWS profile. Never commit `.env`.

## Prepare landing data

Run from the repository root:

```powershell
python scripts/prepare_landing.py
```

The script writes:

- `data/landing/csv/orders.csv`
- `data/landing/csv/order_products__prior.csv`
- `data/landing/csv/order_products__train.csv`
- `data/landing/json/products_catalog.jsonl`

## Validate and upload to S3

```powershell
python -m src.etl.upload_to_s3
```

The uploader streams through each CSV to validate its schema and count rows, validates every JSONL record and its nested hierarchy, then uploads the batch with 8 MiB multipart transfers. Objects are written under `bronze/csv/<table>/ingest_date=YYYY-MM-DD/` and `bronze/json/products_catalog/ingest_date=YYYY-MM-DD/`. A `manifest.json` containing file metadata and total row counts is written last to `bronze/_manifests/ingest_date=YYYY-MM-DD/manifest.json`.

The uploader validates all local files before contacting AWS. The bucket must already exist and the active AWS identity must have permission to write objects to it.

## Inspect raw data

```powershell
python scripts/inspect_instacart.py
```

This streaming inspector reports schemas, row counts, null cells, and selected dataset distributions without loading the large fact tables into memory.
