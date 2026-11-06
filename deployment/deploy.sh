#!/usr/bin/env bash
set -euo pipefail

script_path="${BASH_SOURCE[0]}"
if [[ "$script_path" == */* ]]; then
  script_dir="$(cd -- "${script_path%/*}" && pwd)"
else
  script_dir="$PWD"
fi
root_dir="$(cd -- "$script_dir/.." && pwd)"
# Git Bash uses /c/... paths, while the Windows AWS CLI reads file://C:/... paths.
native_path() {
  local parent="${1%/*}"
  local name="${1##*/}"
  if command -v cygpath >/dev/null 2>&1; then
    cygpath -m "$1"
  elif (cd -- "$parent" && pwd -W >/dev/null 2>&1); then
    printf '%s/%s\n' "$(cd -- "$parent" && pwd -W)" "$name"
  else
    printf '%s\n' "$1"
  fi
}
template_path="$(native_path "$script_dir/infrastructure.yaml")"
dockerfile_path="$(native_path "$script_dir/Dockerfile")"
build_context="$(native_path "$root_dir")"
stack="${STACK_NAME:-chatbot-ai}"
project="${PROJECT_NAME:-chatbot-ai}"
region="${AWS_REGION:-ap-south-1}"
chat_model="${BEDROCK_CHAT_MODEL_ID:-google.gemma-4-31b}"
chat_region="${BEDROCK_REGION:-us-east-1}"
embedding_model="${EMBEDDING_MODEL:-amazon.titan-embed-text-v2:0}"
api_count="${API_COUNT:-2}"
worker_count="${WORKER_COUNT:-1}"

usage() {
  echo "Usage: $0 [--stack NAME] [--project NAME] [--region REGION] [--chat-model ID] [--chat-region REGION] [--embedding-model ID] [--api-count N] [--worker-count N]" >&2
}

while (($#)); do
  case "$1" in
    --stack|--project|--region|--chat-model|--chat-region|--embedding-model|--api-count|--worker-count)
      if (($# < 2)); then usage; exit 2; fi
      case "$1" in
        --stack) stack="$2" ;; --project) project="$2" ;; --region) region="$2" ;;
        --chat-model) chat_model="$2" ;; --chat-region) chat_region="$2" ;;
        --embedding-model) embedding_model="$2" ;; --api-count) api_count="$2" ;;
        --worker-count) worker_count="$2" ;;
      esac
      shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) usage; exit 2 ;;
  esac
done

[[ "$stack" =~ ^[a-z][a-z0-9-]{2,40}$ ]] || { echo "Invalid stack name" >&2; exit 2; }
[[ "$project" =~ ^[a-z][a-z0-9-]{2,17}$ ]] || { echo "Invalid project name" >&2; exit 2; }
[[ "$region" =~ ^[a-z]{2}-[a-z]+-[0-9]+$ && "$chat_region" =~ ^[a-z]{2}-[a-z]+-[0-9]+$ ]] || { echo "Invalid region" >&2; exit 2; }
[[ "$api_count" =~ ^[1-9][0-9]*$ && "$worker_count" =~ ^[1-9][0-9]*$ ]] || { echo "Service counts must be positive integers" >&2; exit 2; }
for command in aws docker; do
  command -v "$command" >/dev/null || { echo "$command is required" >&2; exit 1; }
done

aws sts get-caller-identity --region "$region" --query Account --output text >/dev/null
aws cloudformation validate-template --template-body "file://$template_path" --region "$region" >/dev/null

parameters=(
  "ProjectName=$project"
  "ChatModelId=$chat_model"
  "ChatModelRegion=$chat_region"
  "EmbeddingModelId=$embedding_model"
)
deploy_stack() {
  aws cloudformation deploy \
    --stack-name "$stack" \
    --template-file "$template_path" \
    --region "$region" \
    --capabilities CAPABILITY_IAM \
    --no-fail-on-empty-changeset \
    --parameter-overrides "${parameters[@]}" "$@"
}

if stack_status="$(aws cloudformation describe-stacks --stack-name "$stack" --region "$region" --query 'Stacks[0].StackStatus' --output text 2>&1)"; then
  if [[ "$stack_status" == "REVIEW_IN_PROGRESS" ]]; then
    echo "Resuming CloudFormation stack creation after a failed change set..."
    deploy_stack "ImageUri=public.ecr.aws/docker/library/python:3.14-slim" "ApiDesiredCount=0" "WorkerDesiredCount=0"
  fi
elif [[ "$stack_status" == *"does not exist"* ]]; then
  echo "Creating CloudFormation resources with services scaled to zero..."
  deploy_stack "ImageUri=public.ecr.aws/docker/library/python:3.14-slim" "ApiDesiredCount=0" "WorkerDesiredCount=0"
else
  echo "$stack_status" >&2
  exit 1
fi

repository="$(aws cloudformation describe-stacks --stack-name "$stack" --region "$region" --query 'Stacks[0].Outputs[?OutputKey==`EcrRepositoryUri`].OutputValue | [0]' --output text)"
[[ -n "$repository" && "$repository" != "None" ]] || { echo "Stack has no EcrRepositoryUri output; update or import the existing stack before continuing" >&2; exit 1; }
printf -v image_tag '%(%Y%m%d%H%M%S)T' -1
image="$repository:$image_tag-$RANDOM"
registry="${repository%%/*}"
aws ecr get-login-password --region "$region" | docker login --username AWS --password-stdin "$registry"
docker build -f "$dockerfile_path" -t "$image" "$build_context"
docker push "$image"

echo "Deploying ECS services with image $image..."
deploy_stack "ImageUri=$image" "ApiDesiredCount=$api_count" "WorkerDesiredCount=$worker_count"

output() {
  aws cloudformation describe-stacks --stack-name "$stack" --region "$region" \
    --query "Stacks[0].Outputs[?OutputKey==\`$1\`].OutputValue | [0]" --output text
}
cluster="$(output ClusterArn)"
api_service="$(output ApiServiceName)"
worker_service="$(output WorkerServiceName)"
aws ecs wait services-stable --cluster "$cluster" --services "$api_service" "$worker_service" --region "$region"

echo
echo "CloudFormation resources ($stack, $region):"
aws cloudformation list-stack-resources --stack-name "$stack" --region "$region" \
  --query 'StackResourceSummaries[].[LogicalResourceId,ResourceType,PhysicalResourceId,ResourceStatus]' --output table
echo
echo "Stack outputs:"
aws cloudformation describe-stacks --stack-name "$stack" --region "$region" \
  --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output table
echo
echo "Environment variable                         Value / source"
echo "--------------------------------------------------------------------------------"
printf '%-44s %s\n' \
  AI_INTERNAL_URL "$(output InternalApiUrl)" \
  AI_SERVICE_TOKEN_SECRET_ARN "$(output ServiceTokenSecretArn)" \
  MCP_CONFIG_SECRET_ARN "$(output McpConfigSecretArn)" \
  DYNAMODB_TABLE "$(output DynamoDbTableName)" \
  AWS_REGION "$region" \
  BEDROCK_CHAT_MODEL_ID "$chat_model" \
  BEDROCK_REGION "$chat_region" \
  EMBEDDING_MODEL "$embedding_model" \
  EMBEDDING_MODEL_REGION "$region" \
  OPENSEARCH_ENDPOINT "$(output VectorCollectionEndpoint)" \
  OPENSEARCH_INDEX chatbot-documents \
  AWS_S3_BUCKET "$(output DocumentsBucketName)" \
  AWS_S3_BUCKET_REGION "$region" \
  AWS_SQS_QUEUE_URL "$(output IngestionQueueUrl)" \
  ECR_REPOSITORY_URI "$repository"
echo "AI_SERVICE_TOKEN is stored in Secrets Manager at AI_SERVICE_TOKEN_SECRET_ARN."
