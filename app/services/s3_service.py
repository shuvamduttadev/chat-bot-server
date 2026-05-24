from __future__ import annotations

import os
from pathlib import Path
from typing import BinaryIO, Optional

import boto3

from app.core.config import AWS_S3_BUCKET, AWS_S3_BUCKET_REGION


def _require_bucket() -> str:
    if not AWS_S3_BUCKET:
        raise RuntimeError("AWS_S3_BUCKET is not configured.")
    return AWS_S3_BUCKET


def get_s3_client():
    kwargs = {}
    if AWS_S3_BUCKET_REGION:
        kwargs["region_name"] = AWS_S3_BUCKET_REGION
    return boto3.client("s3", **kwargs)


def build_s3_url(*, bucket: str, key: str, region: Optional[str]) -> str:
    # This is sufficient for typical public/object URLs; presigned URLs can be added later if needed.
    if region:
        return f"https://{bucket}.s3.{region}.amazonaws.com/{key}"
    return f"https://{bucket}.s3.amazonaws.com/{key}"


def upload_fileobj(
    *,
    fileobj: BinaryIO,
    key: str,
    content_type: str,
) -> str:
    bucket = _require_bucket()
    client = get_s3_client()
    client.upload_fileobj(
        Fileobj=fileobj,
        Bucket=bucket,
        Key=key,
        ExtraArgs={"ContentType": content_type},
    )
    return build_s3_url(bucket=bucket, key=key, region=AWS_S3_BUCKET_REGION)


def download_to_path(*, key: str, path: Path) -> None:
    bucket = _require_bucket()
    client = get_s3_client()
    path.parent.mkdir(parents=True, exist_ok=True)
    client.download_file(Bucket=bucket, Key=key, Filename=str(path))

