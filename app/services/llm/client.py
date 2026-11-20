"""Bedrock model factory, including SigV4 access to Gemma 4 on Mantle."""

from functools import lru_cache

import boto3
import httpx
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.config import Config
from langchain_aws import ChatBedrockConverse
from langchain_openai import ChatOpenAI

from app.core.config import (
    BEDROCK_CHAT_MODEL_ID,
    BEDROCK_MAX_TOKENS,
    BEDROCK_READ_TIMEOUT,
    BEDROCK_REGION,
    BEDROCK_TEMPERATURE,
)

GEMMA4_REGIONS = {"us-east-1", "us-east-2", "us-west-2", "eu-central-1"}


# class BedrockMantleSigV4(httpx.Auth):
#     """Sign every request using refreshable ECS task role credentials."""

#     def __init__(self, region: str):
#         self.region = region
#         self.credentials = boto3.Session().get_credentials()
#         if self.credentials is None:
#             raise RuntimeError("AWS credentials are required for Bedrock Mantle")

#     def auth_flow(self, request: httpx.Request):
#         aws_request = AWSRequest(
#             method=request.method,
#             url=str(request.url),
#             data=request.content,
#             headers=dict(request.headers),
#         )
#         aws_request.headers.pop("Authorization", None)
#         SigV4Auth(
#             self.credentials.get_frozen_credentials(), "bedrock-mantle", self.region
#         ).add_auth(aws_request)
#         for name in ("Authorization", "X-Amz-Date", "X-Amz-Security-Token"):
#             if name in aws_request.headers:
#                 request.headers[name] = aws_request.headers[name]
#         yield request


@lru_cache(maxsize=16)
def get_chat_model(model_id: str | None = None, region_name: str | None = None):
    model_id = model_id or BEDROCK_CHAT_MODEL_ID
    if not model_id:
        raise RuntimeError("BEDROCK_CHAT_MODEL_ID is not configured")
    region_name = region_name or BEDROCK_REGION
    # if model_id.startswith("google.gemma-4-"):
    #     if region_name not in GEMMA4_REGIONS:
    #         raise RuntimeError(
    #             f"Gemma 4 is unavailable in {region_name}; choose a supported region"
    #         )
    #     auth = BedrockMantleSigV4(region_name)
    #     base_url = f"https://bedrock-mantle.{region_name}.api.aws/openai/v1"
    #     return ChatOpenAI(
    #         model=model_id,
    #         base_url=base_url,
    #         api_key="aws-sigv4",
    #         temperature=BEDROCK_TEMPERATURE,
    #         max_completion_tokens=BEDROCK_MAX_TOKENS,
    #         timeout=BEDROCK_READ_TIMEOUT,
    #         max_retries=2,
    #         http_client=httpx.Client(auth=auth, timeout=BEDROCK_READ_TIMEOUT),
    #         http_async_client=httpx.AsyncClient(auth=auth, timeout=BEDROCK_READ_TIMEOUT),
    #     )
    return ChatBedrockConverse(
        model=model_id,
        region_name=region_name,
        max_tokens=BEDROCK_MAX_TOKENS,
        temperature=BEDROCK_TEMPERATURE,
        config=Config(
            connect_timeout=5,
            read_timeout=BEDROCK_READ_TIMEOUT,
            retries={"mode": "standard", "max_attempts": 3},
        ),
    )
