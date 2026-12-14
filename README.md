# Week 4 Day 3 Challenge: Deploy a Flask Backend with ECS (Fargate)

Containerize a Flask + AWS Polly API, push it to Docker Hub as a multi-platform image, and run it on
Amazon ECS with Fargate. Then stop the container and watch ECS replace it on its own.

Challenge brief: `Module01-Systems/Week04-Deployment/Day03-Launch_Templates/challenges/challenge-1-deploy-flask-backend-with-ecs.md`

## What's in this repo

| Path | What it is |
|---|---|
| [`backend/app.py`](backend/app.py) | Flask API: `GET /health`, `GET /api/voices`, `POST /api/generate` (Polly → base64 MP3) |
| [`backend/Dockerfile`](backend/Dockerfile) | `python:3.11-slim`, gunicorn on port 5000, non-root user |
| [`backend/requirements.txt`](backend/requirements.txt) | Pinned dependencies |
| [`ecs/task-definition.json`](ecs/task-definition.json) | Fargate task definition (0.5 vCPU / 1 GB, port 5000, health check, CloudWatch logs) |
| [`ecs/task-role-*.json`](ecs/) | IAM task role with Polly access (I wasn't allowed to create it; see "Polly credentials" below) |
| [`docker_push_log.txt`](docker_push_log.txt) | Multi-platform build and push output |
| [`ecs_cli_log.txt`](ecs_cli_log.txt) | Every AWS CLI command for the deployment, with output |
| [`SCREENSHOTS.md`](SCREENSHOTS.md) | Where to take each console screenshot |
| [`screenshots/`](screenshots/) | Console screenshots (proof for the instructor) |

I used **Option B** from the brief (the simplified Polly API). My Week 3 backend needs PostgreSQL to start,
and the brief makes RDS optional.

## Part 2: Docker Hub

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  -t cjphillips/voice-generator-backend:v1 --push .
```

Image: [`cjphillips/voice-generator-backend:v1`](https://hub.docker.com/r/cjphillips/voice-generator-backend),
with manifests for `linux/amd64` (what Fargate runs) and `linux/arm64` (Apple Silicon).

Before pushing, I tested the image on my Mac: `/health` returned 200, and `/api/generate` returned real Polly MP3 audio.

## Part 3: ECS deployment (us-east-1)

Everything is prefixed `chardon-` because a classmate already uses `flask-backend-cluster` in this shared account.

| Resource | Name / ID |
|---|---|
| Cluster | `chardon-flask-backend-cluster` (Fargate) |
| Task definition | `chardon-flask-backend-task:1`: 0.5 vCPU, 1 GB, container `flask-backend`, port 5000/TCP |
| Execution role | `ecsTaskExecutionRole` (pulls the image, writes logs) |
| Service | `chardon-flask-backend-service`, desired tasks: 1, public IP **on** |
| Security group | `chardon-ecs-flask-backend-sg` (`sg-06e8c399734bc54e6`): inbound TCP 5000 from 0.0.0.0/0 |
| Network | Default VPC `vpc-087ca062ead18dc4c`, all 6 default subnets |
| Logs (Part 5.1) | CloudWatch log group `/ecs/chardon-flask-backend`, stream prefix `flask` |

### Test results

```text
$ curl http://44.204.27.106:5000/health
{"host":"ip-172-31-89-126.ec2.internal","service":"flask-polly-api","status":"healthy"}   HTTP 200

$ curl http://44.204.27.106:5000/api/voices
{"voices":["Joanna","Matthew","Amy","Brian","Emma","Justin"]}                              HTTP 200

$ curl -X POST http://44.204.27.106:5000/api/generate -H "Content-Type: application/json" \
    -d '{"text": "Hello from ECS deployed Flask backend", "voiceId": "Joanna"}'
{"error":"Polly request failed: NoCredentialsError"}                                        HTTP 502
```

The `502` is expected until Polly credentials are added (see below). The API itself is deployed and reachable.

### Step 3.6: Automatic recovery

| Time (UTC) | Event |
|---|---|
| 21:33:44 | I stopped task `26306eb3…` (reason: "W4D3 recovery test") |
| 21:34:16 | ECS: "has started 1 tasks: (task 045f7c49…)" (replacement scheduled ~30 s later) |
| 21:34:44 | ECS: "has reached a steady state" |
| 21:35:09 | `curl http://54.204.88.190:5000/health` returned **HTTP 200** from the new container |

I didn't restart anything by hand. The service saw that 0 of 1 desired tasks were running and started a new one.
The public IP changed (`44.204.27.106` → `54.204.88.190`), which is why Part 5.2 recommends an ALB for a stable DNS name.

## Polly credentials (to finish `/api/generate`)

The secure fix is an **ECS task role** with `polly:SynthesizeSpeech`. The policy is in
[`ecs/task-role-polly-policy.json`](ecs/task-role-polly-policy.json) and the trust policy in
[`ecs/task-role-trust.json`](ecs/task-role-trust.json). My IAM user can't create roles in the class account
(`iam:CreateRole` AccessDenied), so either:

1. **Ask the instructor** to create `chardon-flask-polly-task-role` from those two files. Then add
   `"taskRoleArn"` to the task definition, register revision 2, and update the service. No keys are needed.
2. **Do what the brief says:** in the ECS console, open **Task definitions → `chardon-flask-backend-task` → Create new revision**.
   Under the container's **Environment variables**, add `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` yourself, then go to
   **Service → Update** and pick the new revision. **Don't screenshot the key values or commit them.**

After either fix, rerun the `POST /api/generate` curl. It should return `{"audioData": "...", "message": "Audio generated successfully"}`.

## Part 4: Launch Templates vs ECS (what I saw)

| | Launch Templates (AM lab) | ECS Fargate (this challenge) |
|---|---|---|
| Setup | EC2 instance + user data | Cluster + task definition + service (more pieces) |
| Recovery | Manual: SSH in and restart | **Automatic**: replacement running ~30 s after I stopped the task |
| Debugging | SSH into the box | CloudWatch Logs (`/ecs/chardon-flask-backend`), no SSH |
| Addressing | Instance IP (or Elastic IP) | Task IP changes on every replacement, so you need an ALB |
| Best for | Simple apps, learning, full control | APIs that must stay up, rolling deploys |

## Cleanup

```bash
aws ecs update-service --cluster chardon-flask-backend-cluster --service chardon-flask-backend-service --desired-count 0
aws ecs delete-service --cluster chardon-flask-backend-cluster --service chardon-flask-backend-service --force
aws ecs deregister-task-definition --task-definition chardon-flask-backend-task:1
aws ecs delete-cluster --cluster chardon-flask-backend-cluster
aws ec2 delete-security-group --group-id sg-06e8c399734bc54e6   # after the task's network interface is gone (~1 min)
aws logs delete-log-group --log-group-name /ecs/chardon-flask-backend
```

The Docker Hub image can stay, since it's reusable.
