# AI service deployment

The CloudFormation template provisions a private two-AZ VPC, internal ALB, ECS API and ingestion worker, PostgreSQL RDS, private S3 bucket, SQS with a dead-letter queue, a private OpenSearch Serverless vector collection, task roles, logs, and Secrets Manager secrets. The Node backend must run in this VPC or reach it through private networking. The browser and widget never call the AI service directly.

Prerequisites: Python 3.14+, `boto3`, Docker, an AWS identity authorized to manage these services and CloudFormation IAM resources, access to Gemma 4 in the selected inference region, and enough account quota for OpenSearch Serverless, NAT gateways, RDS, and ECS. `python deployment/deploy.py --help` shows options. The command builds and pushes the image, creates or updates the stack, runs database migrations, starts the services, waits for ECS stability, and prints an environment table. It does not print passwords or bearer token values.

```powershell
python deployment/deploy.py --stack chatbot-ai --project chatbot-ai --region ap-south-1 --chat-model google.gemma-4-31b --chat-region us-east-1
```

Gemma 4 is currently served through Bedrock Mantle in supported regions such as `us-east-1`, and is unavailable in `ap-south-1`. With the example above, the infrastructure, document storage, embeddings, and vector collection are in Mumbai, while chat prompts and retrieved context are sent to US East for inference. If all inference data must stay in Mumbai, choose a model actually offered there and pass its model ID and region instead. Check the [Gemma 4 model card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-google-gemma-4-31b.html) before deployment because availability can change.

The output table includes the internal API URL, RDS host and database name, Secrets Manager ARNs, S3 bucket, SQS queue URL, OpenSearch endpoint and index, model IDs, and regions. Retrieve `AI_SERVICE_TOKEN` from the shown secret ARN only in the trusted Node backend. `DATABASE_URL` contains a placeholder for the RDS-managed password; ECS obtains that password from Secrets Manager automatically. The Node backend must create chatbot records in the shared `chatbots` table or provide an equivalent data contract. It must authenticate end users, check chatbot ownership, keep chat history, and call `/chat` with the internal token. Update the `MCP_SERVERS_JSON` secret with a JSON map of trusted HTTPS servers, then restart the API tasks to read it; the default is `{}`.

The ALB is internal and uses HTTP within the VPC. Use private TLS or a service mesh if your internal traffic policy requires encryption in transit. The example uses RDS single-AZ and two NAT gateways; enable Multi-AZ for the database and tune ECS task sizes, quotas, and costs for production. Monitor ECS errors, SQS dead letters, RDS capacity, Bedrock throttling, and OpenSearch latency. The deploy script is for this AI stack only; the public Next.js, widget, Node API, and CloudFront deployment belong to their own stack.

```powershell
python deployment/destroy.py --stack chatbot-ai --region ap-south-1 --yes
```

Destroy permanently empties the versioned document bucket, deletes the CloudFormation stack, and force-deletes the corresponding ECR repository. Take a database snapshot and export documents first if they must be retained.

For local development, copy `aws.env.example` to `.env`, fill the AWS resource values, and run `docker compose -f deployment/compose.yml up --build`. Compose starts PostgreSQL, API, and worker; S3, SQS, Bedrock, and OpenSearch Serverless still need configured AWS resources.
