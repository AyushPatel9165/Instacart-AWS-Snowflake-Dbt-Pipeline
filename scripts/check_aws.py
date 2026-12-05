from dotenv import load_dotenv
import os
import boto3

load_dotenv()

bucket = os.getenv("S3_BUCKET_NAME")
region = os.getenv("AWS_REGION")
key = os.getenv("AWS_ACCESS_KEY_ID")
secret = os.getenv("AWS_SECRET_ACCESS_KEY")

print(f"BUCKET: {bucket}")
print(f"REGION: {region}")
print(f"KEY SET: {bool(key and len(key.strip()) > 5)}")
print(f"SECRET SET: {bool(secret and len(secret.strip()) > 5)}")

if not bucket or not key or not secret:
    print("FAILED: .env me koi value khaali hai. .env check karo.")
else:
    try:
        s3 = boto3.client(
            "s3",
            aws_access_key_id=key.strip(),
            aws_secret_access_key=secret.strip(),
            region_name=region,
        )
        print("Testing connection...")
        s3.list_objects_v2(Bucket=bucket.strip(), MaxKeys=1)
        print("SUCCESS: AWS connected! Ab upload kar sakte ho.")
    except Exception as exc:
        print(f"FAILED: {exc}")
