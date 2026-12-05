import sys
import json
import boto3
from datetime import datetime, timezone
from awsglue.utils import getResolvedOptions
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.context import SparkContext
from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, IntegerType, StringType, FloatType

# Job params: --S3_BUCKET and --INGEST_DATE
args = getResolvedOptions(sys.argv, ["JOB_NAME", "S3_BUCKET", "INGEST_DATE"])
BUCKET = args["S3_BUCKET"]
INGEST_DATE = args["INGEST_DATE"]

sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)
job.init(args["JOB_NAME"], args)

print(f"START Glue ETL: bucket={BUCKET}, ingest_date={INGEST_DATE}")

# Actual S3 paths (double underscore wale, jo upload hue hai)
orders_path = f"s3://{BUCKET}/bronze/csv/orders/ingest_date={INGEST_DATE}/"
prior_path = f"s3://{BUCKET}/bronze/csv/order_products__prior/ingest_date={INGEST_DATE}/"
train_path = f"s3://{BUCKET}/bronze/csv/order_products__train/ingest_date={INGEST_DATE}/"
products_path = f"s3://{BUCKET}/bronze/json/products_catalog/ingest_date={INGEST_DATE}/"

orders_schema = StructType([
    StructField("order_id", IntegerType(), False),
    StructField("user_id", IntegerType(), True),
    StructField("eval_set", StringType(), True),
    StructField("order_number", IntegerType(), True),
    StructField("order_dow", IntegerType(), True),
    StructField("order_hour_of_day", IntegerType(), True),
    StructField("days_since_prior_order", FloatType(), True),
])

op_schema = StructType([
    StructField("order_id", IntegerType(), False),
    StructField("product_id", IntegerType(), False),
    StructField("add_to_cart_order", IntegerType(), True),
    StructField("reordered", IntegerType(), True),
])

print("Reading bronze files...")
orders_df = spark.read.schema(orders_schema).option("header", True).csv(orders_path)
prior_df = spark.read.schema(op_schema).option("header", True).csv(prior_path)
train_df = spark.read.schema(op_schema).option("header", True).csv(train_path)
products_raw = spark.read.json(products_path)

print(f"Bronze counts: orders={orders_df.count():,}, prior={prior_df.count():,}, train={train_df.count():,}, products={products_raw.count():,}")

# Transform
orders_clean = (orders_df.dropDuplicates(["order_id"])
    .filter("order_id IS NOT NULL")
    .withColumn("ingest_date", F.lit(INGEST_DATE)))

order_products_clean = (prior_df.unionByName(train_df)
    .dropDuplicates(["order_id", "product_id", "add_to_cart_order"])
    .filter("order_id IS NOT NULL AND product_id IS NOT NULL")
    .withColumn("ingest_date", F.lit(INGEST_DATE)))

products_clean = (products_raw
    .select(
        F.col("product_id").cast("int").alias("product_id"),
        F.col("product_name").alias("product_name"),
        F.col("hierarchy.aisle_id").cast("int").alias("aisle_id"),
        F.col("hierarchy.aisle").alias("aisle"),
        F.col("hierarchy.department_id").cast("int").alias("department_id"),
        F.col("hierarchy.department").alias("department")
    )
    .dropDuplicates(["product_id"])
    .filter("product_id IS NOT NULL")
    .withColumn("ingest_date", F.lit(INGEST_DATE)))

# DQ Checks
orders_cnt = orders_clean.count()
op_cnt = order_products_clean.count()
prod_cnt = products_clean.count()
print(f"Silver counts: orders={orders_cnt:,}, order_products={op_cnt:,}, products={prod_cnt:,}")

if orders_cnt == 0 or op_cnt == 0 or prod_cnt == 0:
    raise Exception("DQ FAILED: Silver count is 0!")

# Write Parquet to Silver
print("Writing silver parquet...")
orders_clean.write.mode("overwrite").parquet(f"s3://{BUCKET}/silver/parquet/orders/")
order_products_clean.write.mode("overwrite").parquet(f"s3://{BUCKET}/silver/parquet/order_products/")
products_clean.write.mode("overwrite").parquet(f"s3://{BUCKET}/silver/parquet/products/")

# Silver manifest
manifest = {
    "layer": "silver",
    "ingest_date": INGEST_DATE,
    "processed_at_utc": datetime.now(timezone.utc).isoformat(),
    "counts": {"orders": orders_cnt, "order_products": op_cnt, "products": prod_cnt}
}
s3 = boto3.client("s3")
s3.put_object(Bucket=BUCKET, Key=f"silver/_manifests/ingest_date={INGEST_DATE}/manifest.json",
              Body=json.dumps(manifest, indent=2).encode("utf-8"), ContentType="application/json")

print(f"SUCCESS: Silver ETL done! {manifest}")
job.commit()
