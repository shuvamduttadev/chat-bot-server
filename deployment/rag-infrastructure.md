# RAG ingestion AWS infrastructure

## S3

- Create a private bucket with Block Public Access enabled and SSE-S3 or SSE-KMS.
- Enable bucket versioning and a lifecycle policy for superseded source versions.
- Configure CORS for the dashboard origin and allow `PUT`, `HEAD`, and `OPTIONS`.
- Configure an `ObjectCreated:*` notification for prefix `organizations/` and suffix `/source/`, publishing to the ingestion SQS queue.
- Set the presigned PUT URL expiry to 900 seconds.

## SQS

Create:

- Main queue: `rag-document-ingestion`
- Dead-letter queue: `rag-document-ingestion-dlq`

Use a standard queue, visibility timeout of at least 900 seconds, long polling of 20 seconds, redrive policy with at most 5 receives, and `sqs:SendMessage` restricted to the S3 bucket principal and account.

Example AWS CLI:

```bash
aws sqs create-queue --queue-name rag-document-ingestion-dlq
aws sqs create-queue --queue-name rag-document-ingestion \
  --attributes VisibilityTimeout=900,ReceiveMessageWaitTimeSeconds=20
```

After assigning the DLQ ARN and redrive policy, configure the S3 notification to use the main queue.

## DynamoDB

Create table `RagOperationalState` with partition key `PK` and sort key `SK`, both strings. Billing mode may be on-demand. Optional TTL attribute is `ttl`.

## OpenSearch

Create a shared collection/index for the environment. The worker creates the index with one vector dimension per embedding model pool. The index stores tenant, agent, knowledge-base, document, and document-version fields as keywords.

## Neptune

Use a private Neptune cluster. The ECS task role needs `neptune-db:*` access. Keep graph queries tenant-scoped and parameterized. Graph extraction is mandatory only when `graph_enabled` is true for a knowledge base.

## IAM

API role:

- `s3:PutObject` on `arn:aws:s3:::BUCKET/organizations/*`
- `kms:Encrypt` and `kms:GenerateDataKey` if SSE-KMS is used
- PostgreSQL access

Worker role:

- `s3:GetObject` and `s3:HeadObject` on the source prefix
- `sqs:ReceiveMessage`, `sqs:DeleteMessage`, and `sqs:ChangeMessageVisibility`
- Bedrock `InvokeModel`
- DynamoDB access to `RagOperationalState`
- OpenSearch and Neptune network access
- PostgreSQL access

Do not use AWS access keys in containers or `.env` committed to source control.
