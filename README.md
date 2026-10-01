# Private AI chat service

This FastAPI application handles chat completions, document RAG, bounded LangGraph reasoning, static tools, and configured MCP servers. The public Node backend owns registration, JWTs, chatbot creation, widget sessions, rate limits, and conversation history. The React iframe calls Node; Node checks chatbot ownership and calls this service over a private network with `AI_SERVICE_TOKEN`.

The layout follows the RAG pipeline: `app/services/ingestion`, `chunking`, `embeddings`, `vectordb`, `retrieval`, `prompts`, and `llm` contain business logic. `app/mcp` handles approved remote tools and resources. All AI HTTP routes live in `app/api/v1/endpoints/ai.py`; `worker/main.py` runs SQS ingestion. `app/models` contains only tables the AI service reads or writes. Historic public code is archived in `not used/` and excluded from Docker builds. Alembic retains the old schema history so existing databases can migrate.

## API

All routes except `/api/health` require `Authorization: Bearer <AI_SERVICE_TOKEN>`. Node must verify tenant ownership before sending any `chatbot_id`. `POST /chat` accepts a message and up to 20 recent turns:

```json
{"chatbot_id":"00000000-0000-0000-0000-000000000001","message":"What is the refund policy?","history":[{"role":"user","content":"I ordered yesterday"}]}
```

It returns `answer`, `sources` with document chunk references, and `tools_used`. Retrieval filters vectors by chatbot ID and checks chunk ownership again in RDS. The agent may call static calculator/time tools and deploy-time configured MCP tools, with a bounded step count. Sources identify retrieved chunks; they are references, not a guarantee every sentence is supported.

`POST /v1/knowledge/{chatbot_id}/documents` accepts a `file` multipart upload (`pdf`, `docx`, or `txt`) and returns a queued job. `GET /v1/knowledge/{chatbot_id}/jobs/{job_id}` reports status. The same prefix provides `GET /documents`, `POST /jobs/{job_id}/retry`, and `DELETE /documents/{file_id}`. Deletion hides a document from retrieval through the RDS filter. The worker downloads from S3, extracts text, chunks, embeds with Bedrock Titan Text v2, writes to OpenSearch Serverless, and stores chunk metadata in RDS.

## Development

Use Python 3.14+, copy `deployment/aws.env.example` to `.env`, install with `pip install -r requirements.txt`, run `python -m scripts.db upgrade`, then `uvicorn app.main:app --reload`. Run `python -m worker.main` separately. `python -m pytest tests` runs focused tests. `docker compose -f deployment/compose.yml up --build` starts the API, worker, and local PostgreSQL; AWS services still require valid configuration and IAM credentials. Never commit `.env`, service tokens, or AWS keys.

Important variables are `AI_SERVICE_TOKEN`, `DATABASE_URL` or `DB_HOST`/`DB_USER`/`DB_PASSWORD`/`DB_NAME`, `AWS_REGION`, `BEDROCK_CHAT_MODEL_ID`, `BEDROCK_REGION`, `EMBEDDING_MODEL`, `OPENSEARCH_ENDPOINT`, `AWS_S3_BUCKET`, and `AWS_SQS_QUEUE_URL`. The production template injects these from CloudFormation and Secrets Manager. `MCP_SERVERS_JSON` is a deploy-time map of trusted HTTPS Streamable HTTP servers, optional headers, and allowlisted resource URIs. Do not accept server addresses from chat requests.

AWS infrastructure and environment output are documented in [deployment/README.md](deployment/README.md). The default stack is in `ap-south-1`; Gemma 4 currently requires a supported inference region, so its default is `us-east-1`. This sends chat prompts and retrieved context across regions. Change to a Mumbai-supported model when data residency requires Mumbai-only inference.
