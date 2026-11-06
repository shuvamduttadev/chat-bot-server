#!/usr/bin/env bash
set -euo pipefail

stack="${STACK_NAME:-chatbot-ai}"
region="${AWS_REGION:-ap-south-1}"
confirmed=false
usage() { echo "Usage: $0 [--stack NAME] [--region REGION] --yes" >&2; }
while (($#)); do
  case "$1" in
    --stack|--region)
      if (($# < 2)); then usage; exit 2; fi
      if [[ "$1" == --stack ]]; then stack="$2"; else region="$2"; fi
      shift 2 ;;
    --yes) confirmed=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) usage; exit 2 ;;
  esac
done
[[ "$stack" =~ ^[a-z][a-z0-9-]{2,40}$ && "$region" =~ ^[a-z]{2}-[a-z]+-[0-9]+$ ]] || { echo "Invalid stack or region" >&2; exit 2; }
[[ "$confirmed" == true ]] || { echo "Pass --yes to confirm deletion of $stack and its data" >&2; exit 2; }
for command in aws python; do
  command -v "$command" >/dev/null || { echo "$command is required" >&2; exit 1; }
done

if stack_description="$(aws cloudformation describe-stacks --stack-name "$stack" --region "$region" 2>&1)"; then
  :
elif [[ "$stack_description" == *"does not exist"* ]]; then
  echo "Stack $stack does not exist in $region"
  exit 0
else
  echo "$stack_description" >&2
  exit 1
fi

output() {
  aws cloudformation describe-stacks --stack-name "$stack" --region "$region" \
    --query "Stacks[0].Outputs[?OutputKey==\`$1\`].OutputValue | [0]" --output text
}
bucket="$(output DocumentsBucketName)"
repository="$(output EcrRepositoryUri)"
[[ -n "$bucket" && "$bucket" != None ]] || { echo "Stack has no DocumentsBucketName output" >&2; exit 1; }
[[ -n "$repository" && "$repository" != None ]] || { echo "Stack has no EcrRepositoryUri output" >&2; exit 1; }

echo "Emptying versioned S3 bucket $bucket and ECR repository $repository..."
python - "$bucket" "$repository" "$region" <<'PY'
import sys

import boto3

bucket, repository_uri, region = sys.argv[1:]
session = boto3.Session(region_name=region)
s3 = session.client("s3")
while True:
    page = s3.list_object_versions(Bucket=bucket, MaxKeys=1000)
    objects = [
        {"Key": item["Key"], "VersionId": item["VersionId"]}
        for kind in ("Versions", "DeleteMarkers")
        for item in page.get(kind, [])
    ]
    if not objects:
        break
    s3.delete_objects(Bucket=bucket, Delete={"Objects": objects, "Quiet": True})
for page in s3.get_paginator("list_multipart_uploads").paginate(Bucket=bucket):
    for upload in page.get("Uploads", []):
        s3.abort_multipart_upload(Bucket=bucket, Key=upload["Key"], UploadId=upload["UploadId"])

ecr = session.client("ecr")
repository = repository_uri.split("/", 1)[1]
while True:
    ids = ecr.list_images(repositoryName=repository, maxResults=100).get("imageIds", [])
    if not ids:
        break
    for index in range(0, len(ids), 100):
        ecr.batch_delete_image(repositoryName=repository, imageIds=ids[index:index + 100])
PY

echo "Deleting CloudFormation stack $stack..."
aws cloudformation delete-stack --stack-name "$stack" --region "$region"
aws cloudformation wait stack-delete-complete --stack-name "$stack" --region "$region"
echo "Deleted stack $stack and its CloudFormation resources."
