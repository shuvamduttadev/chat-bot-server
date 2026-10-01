"""Build and deploy the complete private AI service stack in Mumbai."""

from __future__ import annotations

import argparse
import base64
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Path(__file__).with_name("infrastructure.yaml")


def run(*command: str, input_text: str | None = None) -> None:
    subprocess.run(command, cwd=ROOT, input=input_text, text=True, check=True)


def outputs(stack: dict) -> dict[str, str]:
    return {item["OutputKey"]: item["OutputValue"] for item in stack.get("Outputs", [])}


def print_environment(
    values: dict[str, str], *, region: str, chat_region: str, chat_model: str, embedding_model: str
) -> None:
    rows = [
        ("AI_INTERNAL_URL", values["InternalApiUrl"], "Node backend, within the VPC"),
        ("AI_SERVICE_TOKEN", values["ServiceTokenSecretArn"], "Read secret; never send to browser"),
        (
            "DATABASE_URL",
            f"postgresql://ai_app:<secret>@{values['DatabaseHost']}:5432/{values['DatabaseName']}",
            "Password from DatabaseSecretArn",
        ),
        ("DATABASE_SECRET_ARN", values["DatabaseSecretArn"], "RDS-managed master password"),
        ("DB_HOST", values["DatabaseHost"], "Injected into ECS task"),
        ("DB_NAME", values["DatabaseName"], "Injected into ECS task"),
        ("AWS_REGION", region, "Infrastructure, S3, SQS, embeddings"),
        ("BEDROCK_CHAT_MODEL_ID", chat_model, "Gemma 4 or selected model"),
        ("BEDROCK_REGION", chat_region, "Inference processing region"),
        ("EMBEDDING_MODEL", embedding_model, "RAG embedding model"),
        ("OPENSEARCH_ENDPOINT", values["VectorCollectionEndpoint"], "Private vector collection"),
        ("OPENSEARCH_INDEX", "chatbot-documents", "Created by worker on first ingestion"),
        ("AWS_S3_BUCKET", values["DocumentsBucketName"], "Private document storage"),
        ("AWS_SQS_QUEUE_URL", values["IngestionQueueUrl"], "Document ingestion jobs"),
        (
            "MCP_SERVERS_JSON",
            values["McpConfigSecretArn"],
            "Update this secret; redeploy API tasks",
        ),
    ]
    print("\n| Variable | Value or source | Purpose |")
    print("| --- | --- | --- |")
    for key, value, purpose in rows:
        print(f"| `{key}` | `{value}` | {purpose} |")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stack", default="chatbot-ai")
    parser.add_argument("--region", default="ap-south-1")
    parser.add_argument("--project", default="chatbot-ai")
    parser.add_argument("--chat-model", default="google.gemma-4-31b")
    parser.add_argument("--chat-region", default="us-east-1")
    parser.add_argument("--embedding-model", default="amazon.titan-embed-text-v2:0")
    parser.add_argument("--api-count", type=int, default=2)
    parser.add_argument("--worker-count", type=int, default=1)
    parser.add_argument("--image-tag", default=None)
    args = parser.parse_args()
    if args.api_count < 1 or args.worker_count < 1:
        parser.error("API and worker counts must be positive")

    session = boto3.Session(region_name=args.region)
    ecr, cf, ecs, sts = (session.client(name) for name in ("ecr", "cloudformation", "ecs", "sts"))
    account = sts.get_caller_identity()["Account"]
    repository = f"{args.stack}-ai"
    try:
        ecr.create_repository(
            repositoryName=repository, imageScanningConfiguration={"scanOnPush": True}
        )
    except ecr.exceptions.RepositoryAlreadyExistsException:
        pass
    registry = f"{account}.dkr.ecr.{args.region}.amazonaws.com"
    image_tag = args.image_tag or datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    image = f"{registry}/{repository}:{image_tag}"
    auth_data = ecr.get_authorization_token()["authorizationData"][0]
    password = base64.b64decode(auth_data["authorizationToken"]).decode().split(":", 1)[1]
    run(
        "docker",
        "login",
        "--username",
        "AWS",
        "--password-stdin",
        registry,
        input_text=password + "\n",
    )
    run("docker", "build", "-f", "deployment/Dockerfile", "-t", image, ".")
    run("docker", "push", image)

    parameters = {
        "ProjectName": args.project,
        "ImageUri": image,
        "ApiDesiredCount": "0",
        "WorkerDesiredCount": "0",
        "ChatModelId": args.chat_model,
        "ChatModelRegion": args.chat_region,
        "EmbeddingModelId": args.embedding_model,
    }
    template_body = TEMPLATE.read_text(encoding="utf-8")
    cf.validate_template(TemplateBody=template_body)
    try:
        cf.describe_stacks(StackName=args.stack)
        exists = True
    except ClientError as exc:
        if "does not exist" not in str(exc):
            raise
        exists = False

    if exists:
        try:
            cf.update_stack(
                StackName=args.stack,
                TemplateBody=template_body,
                Parameters=[
                    {"ParameterKey": key, "ParameterValue": value}
                    for key, value in parameters.items()
                ],
                Capabilities=["CAPABILITY_IAM"],
            )
            cf.get_waiter("stack_update_complete").wait(StackName=args.stack)
        except ClientError as exc:
            if "No updates are to be performed" not in str(exc):
                raise
    else:
        cf.create_stack(
            StackName=args.stack,
            TemplateBody=template_body,
            Parameters=[
                {"ParameterKey": key, "ParameterValue": value} for key, value in parameters.items()
            ],
            Capabilities=["CAPABILITY_IAM"],
        )
        cf.get_waiter("stack_create_complete").wait(StackName=args.stack)

    values = outputs(cf.describe_stacks(StackName=args.stack)["Stacks"][0])
    migration = ecs.run_task(
        cluster=values["ClusterArn"],
        taskDefinition=values["ApiTaskArn"],
        launchType="FARGATE",
        count=1,
        overrides={
            "containerOverrides": [
                {
                    "name": "api",
                    "command": [
                        "python",
                        "-m",
                        "scripts.db",
                        "upgrade",
                    ],
                }
            ]
        },
        networkConfiguration={
            "awsvpcConfiguration": {
                "subnets": [values["PrivateSubnetA"], values["PrivateSubnetB"]],
                "securityGroups": [values["TaskSecurityGroup"]],
                "assignPublicIp": "DISABLED",
            }
        },
    )
    if migration.get("failures") or not migration.get("tasks"):
        raise RuntimeError(f"Could not start database migration: {migration.get('failures')}")
    task_arn = migration["tasks"][0]["taskArn"]
    ecs.get_waiter("tasks_stopped").wait(cluster=values["ClusterArn"], tasks=[task_arn])
    task = ecs.describe_tasks(cluster=values["ClusterArn"], tasks=[task_arn])["tasks"][0]
    if task["containers"][0].get("exitCode") != 0:
        raise RuntimeError(f"Database migration failed: {task.get('stoppedReason')}")

    cf.update_stack(
        StackName=args.stack,
        UsePreviousTemplate=True,
        Parameters=[
            {"ParameterKey": "ApiDesiredCount", "ParameterValue": str(args.api_count)},
            {"ParameterKey": "WorkerDesiredCount", "ParameterValue": str(args.worker_count)},
            *[
                {"ParameterKey": key, "UsePreviousValue": True}
                for key in parameters
                if key not in {"ApiDesiredCount", "WorkerDesiredCount"}
            ],
        ],
        Capabilities=["CAPABILITY_IAM"],
    )
    cf.get_waiter("stack_update_complete").wait(StackName=args.stack)
    ecs.get_waiter("services_stable").wait(
        cluster=values["ClusterArn"],
        services=[values["ApiServiceName"], values["WorkerServiceName"]],
    )
    print_environment(
        values,
        region=args.region,
        chat_region=args.chat_region,
        chat_model=args.chat_model,
        embedding_model=args.embedding_model,
    )
    print("\nDeployment complete. Internal API:", values["InternalApiUrl"])


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Deployment failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
