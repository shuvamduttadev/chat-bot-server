import boto3
from app.core.config import BEDROCK_REGION

# def list_available_models() -> list[dict[str, str]]:
#     client = boto3.client("bedrock", region_name=BEDROCK_REGION)
#     models = []
#     next_token = None

#     while True:
#         request = {"byProvider": "anthropic"}
#         if next_token:
#             request["nextToken"] = next_token
#         response = client.list_foundation_models(**request)
#         models.extend(
#             {
#                 "model_name": model["modelName"],
#                 "model_id": model["modelId"],
#             }
#             for model in response.get("modelSummaries", [])
#         )
#         next_token = response.get("nextToken")
#         if not next_token:
#             return models


def list_available_models() -> list[dict[str, str]]:
    """
    Returns a hardcoded list of available Bedrock models.
    This is a temporary solution until the Bedrock API is stable and reliable.
    """
    models = [
        # {
        #     "model_name": "Claude Haiku 4.5",
        #     "model_id": "anthropic.claude-haiku-4-5-20251001-v1:0"
        # },
        # {
        #     "model_name": "Claude Opus 5.5",
        #     "model_id": "anthropic.claude-opus-5-5"
        # },
        # {
        #     "model_name": "Claude Fable 5",
        #     "model_id": "anthropic.claude-fable-5"
        # },
        {
            "model_name": "Claude Haiku 5.5",
            "model_id": "anthropic.claude-haiku-5-5"
        },
        {
            "model_name": "Claude Sonnet 4.6",
            "model_id": "anthropic.claude-sonnet-4-6"
        },
        {
            "model_name": "Claude Opus 4.6",
            "model_id": "anthropic.claude-opus-4-6-v1"
        },
        # {
        #     "model_name": "Claude Opus 5",
        #     "model_id": "anthropic.claude-opus-5"
        # },
        # {
        #     "model_name": "Claude Opus 4.8",
        #     "model_id": "anthropic.claude-opus-4-8"
        # },
        # {
        #     "model_name": "Claude Opus 4.7",
        #     "model_id": "anthropic.claude-opus-4-7"
        # },
        # {
        #     "model_name": "Claude Sonnet 4.5",
        #     "model_id": "anthropic.claude-sonnet-4-5-20250929-v1:0"
        # },
        # {
        #     "model_name": "Claude Fable 5.1",
        #     "model_id": "anthropic.claude-fable-5-1"
        # },
        # {
        #     "model_name": "Claude Sonnet 5.5",
        #     "model_id": "anthropic.claude-sonnet-5-5"
        # },
        # {
        #     "model_name": "Claude Sonnet 5",
        #     "model_id": "anthropic.claude-sonnet-5"
        # },
        # {
        #     "model_name": "Claude Fable 5.2",
        #     "model_id": "anthropic.claude-fable-5-2"
        # },
        # {
        #     "model_name": "Claude Opus 4.5",
        #     "model_id": "anthropic.claude-opus-4-5-20251101-v1:0"
        # }
    ]

    return models