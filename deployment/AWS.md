# Bedrock, SNS, and S3 setup

The API uses LangChain `ChatBedrockConverse` for chat and `BedrockEmbeddings`
for RAG embeddings. No direct OpenAI client or Pusher subscription remains.
SQLite stays the local database; Redis remains the ingestion queue and Qdrant
remains the vector store.

## Configuration

Use `aws.env.example` as a reference when editing the root `.env`. Configure:

- `BEDROCK_CHAT_MODEL_ID`: a chat model ID or inference profile ARN available to
  your account in `BEDROCK_REGION`. The model must support Converse streaming.
- `EMBEDDING_MODEL` and `EMBEDDING_MODEL_REGION`: your Bedrock embedding model.
  Changing embedding models/dimensions requires re-ingesting documents into a
  compatible Qdrant collection.
- `AWS_SNS_TOPIC_ARN` and `AWS_SNS_REGION`: a topic and its matching region.
- `AWS_S3_BUCKET` and `AWS_S3_BUCKET_REGION`: the private document bucket.
- `AWS_REGION`: fallback region for these services.

Boto3 uses the normal AWS credential chain: local profiles/environment variables
or workload roles on AWS. Do not place credentials in source files. The API and
worker must both have access to the same bucket, database, Redis, and Qdrant.

Existing chatbot rows with a legacy provider use `BEDROCK_CHAT_MODEL_ID`.
For a per-chatbot override, set `model_provider` to `bedrock`, `model_name` to a
Bedrock model/profile ID, and optionally `model_region`. There is no OpenAI fallback.
Global generation controls are `BEDROCK_MAX_TOKENS`, `BEDROCK_TEMPERATURE`, and
`BEDROCK_READ_TIMEOUT`; choose values supported by your selected model.

## Resources and permissions

`aws-services.yaml` is an optional CloudFormation template for a private encrypted
S3 bucket, SNS topic, and application managed policy. Supply the allowed Bedrock
model/profile ARNs, attach the output policy to your application roles, and put
the bucket/topic outputs into `.env` or your deployment environment. No AWS
resources or subscriptions are created by starting the application.

For existing resources, grant scoped `bedrock:InvokeModel`,
`bedrock:InvokeModelWithResponseStream`, `sns:Publish`, `s3:PutObject`,
`s3:GetObject`, and `s3:AbortMultipartUpload`. Application inference profiles may
also need `bedrock:GetInferenceProfile`; cross-region profiles need permissions
for their destination models. If `AWS_S3_KMS_KEY_ID` is set, also grant access
to that key for `kms:GenerateDataKey` and `kms:Decrypt`.

The existing ECS template is a separate deployment scaffold: attach this policy
and configure these environment variables for its task role. Keep SQLite on a
persistent local volume for local use; the existing Compose/ECS database and
replica settings are not a shared SQLite deployment.

## Browser chat and SNS delivery

SNS sends events to subscribers such as SQS, Lambda, or HTTPS endpoints. It does
not replace Pusher's browser SDK. `/v1/pusher/auth` is retired.

Two delivery paths are available, both authenticated with the existing widget cookie:

1. `POST /v1/chatbot/widgets/message/send` keeps its JSON acknowledgement and
   generates the reply in a tracked background task. Your SNS subscriber relays
   events to the frontend; alternatively retrieve persisted conversation messages.
2. `POST /v1/chatbot/widgets/message/stream` returns `text/event-stream` directly
   and also publishes the same logical events to SNS. Send the same JSON payload
   (`chatbot_id`, `conversation_id`, `message`) with `fetch` and
   `credentials: "include"`; read `response.body` as an SSE stream. Native
   `EventSource` cannot send this POST body. Do not call both endpoints for one message.

```javascript
const response = await fetch(`${api}/v1/chatbot/widgets/message/stream`, {
  method: "POST",
  credentials: "include",
  headers: {"Content-Type": "application/json"},
  body: JSON.stringify({chatbot_id, conversation_id, message})
});
if (!response.ok) throw new Error(await response.text());
// Consume response.body with an SSE parser that handles split network frames.
```

SNS JSON messages include `version`, `event_id`, `event`, `sequence`,
`chatbot_id`, `conversation_id`, the initiating user `message_id`, `created_at`,
and `data`. Events are `status`, `message.chunk`, `message.error`, and
`message.completed`. Successful completion includes `assistant_message_id` for
the saved reply. `SNS_CHUNK_SIZE` batches text (default 512 characters).

Standard SNS delivery can be duplicated or reordered. Subscribers should deduplicate
using `event_id` and order by `message_id` plus `sequence`; always authorize the
conversation before forwarding its content to a user. FIFO topics use the
conversation as `MessageGroupId` and event ID as `MessageDeduplicationId`.
Subscribe compatible endpoints yourself and verify signatures for HTTPS deliveries.

SNS failures are logged while successful replies are still saved. There is no
durable notification outbox/replay; use conversation history for recovery.
SSE disconnects cancel generation, so an unfinished assistant reply is not saved.
Background replies survive graceful shutdown but not process crashes.

## Private RAG documents

`POST /v1/chatbot/files/upload` uploads to
`s3://BUCKET/chatbots/CHATBOT_ID/files/UUID.ext` before enqueueing ingestion.
Uploads use SSE-S3 encryption, or SSE-KMS when configured, without a public ACL.
The worker downloads with AWS credentials to a temporary directory, extracts and
chunks content, embeds through Bedrock, and writes vectors to Qdrant.

The existing `s3_url` response field is an object locator, not public access.
An authenticated chatbot owner can call
`GET /v1/chatbot/files/{chatbot_id}/{file_id}/download` for a five-minute presigned
URL. Deleted files cannot be signed and are excluded from retrieval; soft deletion
does not physically erase S3 objects. Configure retention separately.

References: [LangChain Bedrock](https://reference.langchain.com/python/langchain-aws/chat_models/bedrock_converse),
[SNS publishing](https://docs.aws.amazon.com/sns/latest/api/API_Publish.html).
