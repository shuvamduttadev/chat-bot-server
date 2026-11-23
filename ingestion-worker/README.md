# RAG Ingestion Worker

This is an independently deployable SQS consumer. It resolves S3 object keys against PostgreSQL, processes documents, generates Bedrock embeddings, writes tenant-scoped OpenSearch chunks, and optionally extracts Neptune graph evidence.

## Local run

```bash
cd ingestion-worker
python -m pip install -r requirements.txt
python -m app.main
```

Use IAM role credentials or a local AWS credentials profile. DynamoDB operational state is optional; leave `AWS_DYNAMODB_TABLE` empty for local text/vector testing.

## Docker

```bash
docker build -f ingestion-worker/Dockerfile -t rag-ingestion-worker .
docker run --rm --env-file .env rag-ingestion-worker
```

## ECS

Push the image to ECR, create a task definition with the task role below, configure CloudWatch logs, and run a service with desired count based on queue depth.

```bash
AWS_ACCOUNT_ID=123456789012
AWS_REGION=ap-south-1
REPOSITORY=rag-ingestion-worker

aws ecr get-login-password --region "$AWS_REGION" |
  docker login --username AWS --password-stdin "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com"
docker build -f ingestion-worker/Dockerfile -t "$REPOSITORY:latest" .
docker tag "$REPOSITORY:latest" "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$REPOSITORY:latest"
docker push "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$REPOSITORY:latest"
```
