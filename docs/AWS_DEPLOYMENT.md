# AWS deployment design (planning guide)

DocMind currently runs locally through Docker Compose. This guide maps that stack to AWS for a future deployment. It does not create resources, estimate a fixed bill, or certify the local account system for production use.

## Service map

| Local component | Proposed AWS component | Notes |
| --- | --- | --- |
| Next.js frontend | ECS service behind an Application Load Balancer | Route public HTTPS to the frontend. Set `BACKEND_URL` to the private API service address and `COOKIE_SECURE=true`. |
| FastAPI API | Private ECS service | Only the frontend proxy and operations endpoints should reach it. Keep health checks on `/health`. |
| Ingestion worker | Separate private ECS service | Run the same backend image with the worker command; size CPU and memory for OCR and embedding. |
| PostgreSQL + pgvector | RDS for PostgreSQL | Confirm the selected engine version supports the required `vector` extension and HNSW index before migration. [RDS extension matrix](https://docs.aws.amazon.com/AmazonRDS/latest/PostgreSQLReleaseNotes/postgresql-extensions.html). |
| Upload volume | EFS access point mounted by API and worker | The current code stores hash-named files on a shared filesystem. ECS supports persistent EFS volumes. [ECS storage options](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/using_data_volumes.html). |
| Local Ollama | Isolated ECS service on an EC2 GPU host, or a benchmarked CPU host | Keep the default provider local to the deployment. ECS documents GPU tasks on EC2. Size only after measuring model latency and memory. [ECS GPU tasks](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ecs-gpu.html). |
| Local environment secrets | AWS Secrets Manager | Store database credentials and any future provider keys there; task definitions reference secrets. Rotate by replacing tasks because injected values are not refreshed in a running task. [ECS secrets](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html). |

Use private subnets for RDS, API, worker, and model services. Limit security groups to the exact traffic paths: load balancer to frontend, frontend to API, API and worker to RDS and EFS, and API/worker to the model service. Give each task a separate least-privilege role. Keep database and model endpoints off the public internet.

## Work required before rollout

1. **Identity and session review:** The demo uses locally managed passwords and eight-hour bearer sessions. Decide whether to retain that model or integrate an identity provider, add account recovery and audit controls, and verify HTTPS and secure cookie behavior before any real documents are accepted.
2. **Schema migration:** Move `db.initialize_schema` out of API startup into a versioned migration job. Test migrations against a restored database copy, including pgvector extension availability and HNSW index build time. Deploy migration before new API and worker tasks; retain a rollback plan for incompatible schema changes.
3. **Storage lifecycle:** Keep the current EFS mount until upload persistence is refactored. Define deletion, retention, and reindex behavior for stored originals, derived chunks, and model versions. Encrypt storage and test permissions from both tasks.
4. **Model readiness:** Build or pull the Ollama model into a persistent model cache, pin the model revision, and test cold start, inference latency, and memory on the chosen host. Keep embedding and reranker model versions pinned with the indexed vectors; changing dimensions requires a database migration and reindex.
5. **Observability:** Record request latency, job lag and failures, database connections, model errors, and answer not-found rates. Send structured logs to CloudWatch without raw document passages, passwords, or bearer tokens. Add alerts for unhealthy tasks and exhausted storage.
6. **Backups and restore:** Set an RDS backup retention period and test point-in-time restore into an isolated instance. Back up the upload filesystem with a matching retention policy. A database restore without matching upload bytes leaves document rows that cannot be reindexed. [RDS backup and restore](https://docs.aws.amazon.com/AmazonRDS/latest/gettingstartedguide/managing-backup-restore.html).
7. **Load and security checks:** Repeat the evaluation on a 200+ document corpus, test concurrent uploads and questions, verify access filters under multiple roles, review dependencies and container images, and measure OCR throughput. Do not infer production scale from the ten-document M4 labeled set.

## Cost worksheet

Build a region-specific estimate before provisioning. Include continuously running frontend/API/worker tasks, Ollama compute and model storage, RDS instance and storage, EFS capacity and throughput, load balancer, NAT or private endpoints, log retention, backups, data transfer, and image storage. Model inference may dominate cost if a GPU host is kept running for low traffic. Compare measured utilization with an on-demand schedule. Use the [AWS Pricing Calculator](https://aws.amazon.com/aws-cost-management/aws-pricing-calculator/) and record its region, assumptions, and date with the estimate. Prices are intentionally absent here because they change.

## Release sequence

Build immutable images, run CI and the synthetic evaluation, publish images to ECR, apply a reviewed migration, start private model and worker services, then roll the API and frontend. Smoke-test authenticated upload, document processing, permission grants, a cited answer, an inaccessible-document question, and a restore drill in a nonproduction environment before routing production traffic. Revert task definitions if the service fails; restore the database only when a migration cannot be safely reversed.
