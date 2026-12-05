import os
import re
import json
import boto3
import urllib.parse

glue = boto3.client("glue")
sns = boto3.client("sns")
GLUE_JOB = os.environ.get("GLUE_JOB_NAME", "instacart-bronze-to-silver")
SNS_ARN = os.environ.get("SNS_TOPIC_ARN", "")


def lambda_handler(event, context):
    print(json.dumps(event))
    try:
        r = event["Records"][0]["s3"]
        bucket = r["bucket"]["name"]
        key = urllib.parse.unquote_plus(r["object"]["key"])
        m = re.search(r"ingest_date=(\d{4}-\d{2}-\d{2})", key)
        ingest_date = m.group(1) if m else "2026-12-04"
        resp = glue.start_job_run(
            JobName=GLUE_JOB,
            Arguments={"--S3_BUCKET": bucket, "--INGEST_DATE": ingest_date},
        )
        msg = f"Glue started {GLUE_JOB} for {ingest_date} RunId={resp['JobRunId']}"
        print(msg)
        if SNS_ARN:
            sns.publish(TopicArn=SNS_ARN, Subject="Glue Started", Message=msg)
        return {"status": "started"}
    except Exception as e:
        print(f"FAILED: {e}")
        if SNS_ARN:
            sns.publish(TopicArn=SNS_ARN, Subject="Lambda Failed", Message=str(e))
        raise e
