from dotenv import load_dotenv
import os
import boto3

load_dotenv()

bucket = os.getenv("S3_BUCKET_NAME").strip()
s3 = boto3.client(
    "s3",
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID").strip(),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY").strip(),
    region_name=os.getenv("AWS_REGION").strip(),
)
def _strip_expect_header(request, **_kwargs):
    request.headers.pop("Expect", None)


s3.meta.events.register("before-send.s3.*", _strip_expect_header)
s3.upload_file("aws/glue/glue_etl.py", bucket, "scripts/glue/glue_etl.py")
print(f"UPLOADED to s3://{bucket}/scripts/glue/glue_etl.py")
