"""Destroy one named AI service stack and its matching ECR repository."""

from __future__ import annotations

import argparse
import sys

import boto3
from botocore.exceptions import ClientError


def empty_versioned_bucket(s3, bucket: str) -> None:
    while True:
        page = s3.list_object_versions(Bucket=bucket, MaxKeys=1000)
        objects = [
            {"Key": obj["Key"], "VersionId": obj["VersionId"]}
            for kind in ("Versions", "DeleteMarkers")
            for obj in page.get(kind, [])
        ]
        if not objects:
            break
        s3.delete_objects(Bucket=bucket, Delete={"Objects": objects})
    while True:
        page = s3.list_multipart_uploads(Bucket=bucket, MaxUploads=1000)
        for upload in page.get("Uploads", []):
            s3.abort_multipart_upload(Bucket=bucket, Key=upload["Key"], UploadId=upload["UploadId"])
        if not page.get("Uploads"):
            break


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stack", default="chatbot-ai")
    parser.add_argument("--region", default="ap-south-1")
    parser.add_argument("--yes", action="store_true", help="Confirm permanent deletion")
    args = parser.parse_args()
    if not args.yes:
        parser.error("Pass --yes to permanently delete this stack and its data")
    session = boto3.Session(region_name=args.region)
    cf, s3, ecr = (session.client(name) for name in ("cloudformation", "s3", "ecr"))
    stack = cf.describe_stacks(StackName=args.stack)["Stacks"][0]
    values = {item["OutputKey"]: item["OutputValue"] for item in stack.get("Outputs", [])}
    print(f"Emptying document bucket {values['DocumentsBucketName']}")
    empty_versioned_bucket(s3, values["DocumentsBucketName"])
    cf.delete_stack(StackName=args.stack)
    cf.get_waiter("stack_delete_complete").wait(StackName=args.stack)
    repository = f"{args.stack}-ai"
    try:
        ecr.delete_repository(repositoryName=repository, force=True)
    except ecr.exceptions.RepositoryNotFoundException:
        pass
    print(f"Deleted stack {args.stack}, its data, and ECR repository {repository}")


if __name__ == "__main__":
    try:
        main()
    except (ClientError, RuntimeError) as error:
        print(f"Destruction failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
