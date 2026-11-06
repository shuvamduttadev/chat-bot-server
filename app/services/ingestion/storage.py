from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import BinaryIO, Optional
from urllib.parse import quote

import boto3
from botocore.config import Config

from app.core.config import AWS_S3_BUCKET, AWS_S3_BUCKET_REGION, AWS_S3_KMS_KEY_ID


def _require_bucket() -> str:
    if not AWS_S3_BUCKET:
        raise RuntimeError("AWS_S3_BUCKET is not configured.")
    return AWS_S3_BUCKET


@lru_cache(maxsize=1)
def get_s3_client():
    kwargs = {}
    if AWS_S3_BUCKET_REGION:
        kwargs["region_name"] = AWS_S3_BUCKET_REGION
    return boto3.client(
        "s3",
        config=Config(
            connect_timeout=5, read_timeout=60, retries={"mode": "standard", "max_attempts": 3}
        ),
        **kwargs,
    )


def build_s3_url(*, bucket: str, key: str, region: Optional[str]) -> str:
    # A stable object locator, not public access. Downloads use short-lived signed URLs.
    key = quote(key, safe="/")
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
    extra = {"ContentType": content_type, "ServerSideEncryption": "AES256"}
    if AWS_S3_KMS_KEY_ID:
        extra.update(ServerSideEncryption="aws:kms", SSEKMSKeyId=AWS_S3_KMS_KEY_ID)
    client.upload_fileobj(
        Fileobj=fileobj,
        Bucket=bucket,
        Key=key,
        ExtraArgs=extra,
    )
    return build_s3_url(bucket=bucket, key=key, region=AWS_S3_BUCKET_REGION)


def download_to_path(*, key: str, path: Path) -> None:
    bucket = _require_bucket()
    client = get_s3_client()
    path.parent.mkdir(parents=True, exist_ok=True)
    client.download_file(Bucket=bucket, Key=key, Filename=str(path))


def delete_object(*, key: str) -> None:
    get_s3_client().delete_object(Bucket=_require_bucket(), Key=key)


def create_download_url(*, key: str, expires_in: int = 300) -> str:
    if not 1 <= expires_in <= 3600:
        raise ValueError("Download expiry must be between 1 and 3600 seconds.")
    bucket = _require_bucket()
    return get_s3_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expires_in,
    )
