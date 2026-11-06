# AWS deployment

Run these commands from a trusted machine with AWS CLI v2, Docker, Bash, Python with `boto3`, and AWS credentials. The account needs permissions for the resources in `infrastructure.yaml`, including IAM creation. The scripts use the same region and stack name for creation and deletion.

```bash
bash deployment/deploy.sh --stack chatbot-ai --project chatbot-ai --region ap-south-1
bash deployment/destroy.sh --stack chatbot-ai --region ap-south-1 --yes
```

`deploy.sh` validates the template, creates a CloudFormation stack with ECS services at zero on first run, builds and pushes the Docker image to the stack's ECR repository, and updates the stack to start the API and worker. It waits for both services to stabilize. Re-running updates the image and stack. CloudFormation assigns a unique ECR repository name. Options include `--chat-model`, `--chat-region`, `--embedding-model`, `--api-count`, and `--worker-count`; run `bash deployment/deploy.sh --help` for the full list. Matching uppercase environment variables can also set the options.

After deployment, the script prints tables of every CloudFormation resource, stack outputs, and environment variable values or secret sources. `AI_INTERNAL_URL` is private to the VPC. `AI_SERVICE_TOKEN_SECRET_ARN` identifies the secret to read for the trusted Node backend; do not place its value in a browser. ECS receives the secret directly from Secrets Manager. `MCP_CONFIG_SECRET_ARN` identifies the MCP configuration secret. The OpenSearch index is created by the worker on first ingestion.

`destroy.sh --yes` deletes all versions and multipart uploads from the document bucket, empties the ECR repository, then deletes the CloudFormation stack and waits for completion. The DynamoDB table is deleted with the stack. This permanently removes stored data. Use the exact stack and region from deployment.

Existing SQL data is not copied to DynamoDB. Export and import any production data before switching traffic. A repository left by an older deployment is not modified or deleted by these scripts; review it separately after the new stack is running. Review CloudFormation changes before updating a production stack.

For local development, copy `aws.env.example` to `.env` and run `docker compose -f deployment/compose.yml up --build`. Configure existing AWS DynamoDB, S3, SQS, Bedrock, and OpenSearch resources in `.env`.
