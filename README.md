# Private AI chat service

This FastAPI service handles chat, document ingestion, and retrieval for a trusted Node backend. The Node backend authenticates users, checks chatbot ownership, and calls this service with `Authorization: Bearer <AI_SERVICE_TOKEN>`. The browser must not call this API directly.

## Storage

- DynamoDB stores chatbot configuration, chat turns, usage counts, document metadata, ingestion jobs, and extracted chunk text/metadata. The table uses `pk` and `sk` string keys; all records are partitioned by `BOT#<chatbot_id>`.
- S3 stores uploaded source documents under `chatbots/<chatbot_id>/files/`.
- OpenSearch Serverless stores vectors and tenant identifiers for semantic search. Retrieval confirms each hit against the DynamoDB document status.
- SQS hands ingestion jobs to the worker.

The CloudFormation deployment creates these resources. SQLAlchemy models and Alembic migrations are archived under `not used/`. This change does **not** transfer existing SQL data. Export and import any production data before switching traffic.

## API

All routes except health checks require the internal service token. First register each chatbot with `PUT /v1/chatbots/{chatbot_id}` and a body such as `{"status":"active","model_name":null,"model_region":null}`. The Node backend should call this when it creates or updates a chatbot. Calls for unknown or inactive chatbots return 404.

`POST /chat` accepts a message and an optional `conversation_id`. A new UUID is returned when one is omitted. With an existing ID, the service loads the latest 20 stored turns unless the request explicitly supplies `history`. It saves the new user and assistant turns, then increments `chat_count` in DynamoDB. Example:

```json
{"chatbot_id":"00000000-0000-0000-0000-000000000001","conversation_id":"00000000-0000-0000-0000-000000000002","message":"What is the refund policy?"}
```

`GET /v1/chatbots/{chatbot_id}/conversations/{conversation_id}` returns stored turns. `GET /v1/chatbots/{chatbot_id}/analytics` returns the chat count. The trusted Node backend must verify access to the chatbot and conversation before calling these routes.

`GET /v1/bedrock/models` returns the foundation models available in the configured AWS region as `model_name` and `model_id` pairs. Configure `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and `AWS_REGION` in the environment; the region defaults to `ap-south-1`.

`POST /v1/knowledge/{chatbot_id}/documents` uploads a PDF, DOCX, or TXT file and returns a job ID. The same prefix supports document listing, job status/retry, and document deletion. Deletion marks the DynamoDB record deleted, removes matching OpenSearch vectors, and deletes the S3 source object. SQS drives the ingestion worker.

## Development

Use Python 3.14+, copy `deployment/aws.env.example` to `.env`, install with `pip install -r requirements.txt`, then start `uvicorn app.main:app --reload` and `python -m worker.main`. Set `DYNAMODB_TABLE`, `AWS_S3_BUCKET`, `AWS_SQS_QUEUE_URL`, `OPENSEARCH_ENDPOINT`, the model IDs, and AWS credentials. `docker compose -f deployment/compose.yml up --build` starts the API and worker; AWS storage services must already exist. Run `python -m pytest` for tests.

See [deployment/README.md](deployment/README.md) for the `deployment/deploy.sh` and `deployment/destroy.sh` commands. The default inference model may run in a region different from the storage region; choose regions to match your requirements.

## Widget mount database

Configure `DATABASE_URL` and `WIDGET_JWT_SECRET` (at least 32 characters), then run:

```bash
alembic upgrade head
alembic revision --autogenerate -m "describe schema change"
alembic downgrade -1
python -m pytest
```

Migrations run as a deploy step and are never executed at application startup. The existing Prisma-owned `users`, `sessions`, `chatbots`, and `_prisma_migrations` tables are excluded from Alembic autogeneration.
