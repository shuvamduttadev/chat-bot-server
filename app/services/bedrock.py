import boto3

from app.core.config import AWS_REGION


def list_available_models() -> list[dict[str, str]]:
    client = boto3.client("bedrock", region_name=AWS_REGION)
    models = []
    next_token = None

    while True:
        request = {}
        if next_token:
            request["nextToken"] = next_token
        response = client.list_foundation_models(**request)
        models.extend(
            {
                "model_name": model["modelName"],
                "model_id": model["modelId"],
            }
            for model in response.get("modelSummaries", [])
        )
        next_token = response.get("nextToken")
        if not next_token:
            return models
