# Screenshot guide: Week 4 Day 3 ECS challenge

**How:** press `Cmd + Shift + 4`, then `Spacebar`, and click the Chrome window.
Rename each file as listed below, put it in this repo's [`screenshots/`](screenshots/) folder, then push:

```bash
cd ~/Desktop/week-4-day-3-ecs-challenge && git add screenshots && git commit -m "Add screenshots" && git push
```

**AWS console region:** **US East (N. Virginia) / us-east-1**, top right.
**Never** capture an access key, a secret key or a password.

| # | File name | Where to go | What must be visible |
|---|---|---|---|
| 1 | `01_dockerhub_repo.png` | [hub.docker.com](https://hub.docker.com) → **My Hub** → `voice-generator-backend` → **Tags** | Tag `v1` with **linux/amd64** and **linux/arm64** |
| 2 | `02_ecs_cluster.png` | ECS → **Clusters** → `chardon-flask-backend-cluster` | Cluster **Active**, 1 service, 1 running task, Fargate |
| 3 | `03_task_definition.png` | ECS → **Task definitions** → `chardon-flask-backend-task` → revision **1** | 0.5 vCPU / 1 GB, container `flask-backend`, image `cjphillips/voice-generator-backend:v1`, port 5000 |
| 4 | `04_service_running.png` | Cluster → **Services** → `chardon-flask-backend-service` | Status **Active**, Desired 1 / Running 1, Fargate |
| 5 | `05_task_public_ip.png` | Cluster → **Tasks** tab → click the RUNNING task → **Configuration** / **Networking** | **Public IP** (currently `54.204.88.190`), status **Running**, health **Healthy** |
| 6 | `06_security_group.png` | EC2 → **Security Groups** → `chardon-ecs-flask-backend-sg` → **Inbound rules** | Custom TCP **5000** from **0.0.0.0/0** |
| 7 | `07_health_in_browser.png` | Open `http://<PUBLIC-IP>:5000/health` in Chrome | `{"status":"healthy","service":"flask-polly-api",...}` with the IP in the address bar |
| 8 | `08_curl_tests_terminal.png` | Terminal: run the 3 curl commands below | `/health` and `/api/voices` return 200 (and `/api/generate` once Polly credentials are added) |
| 9 | `09_recovery_stopped_task.png` | Cluster → **Tasks** tab → filter **Desired status: Stopped** | Task `26306eb3…` **Stopped**, reason **"W4D3 recovery test"** |
| 10 | `10_recovery_service_events.png` | Service → **Events** tab | "has started 1 tasks: (task 045f7c49…)", then "has reached a steady state" |
| 11 | `11_cloudwatch_logs.png` | CloudWatch → **Log groups** → `/ecs/chardon-flask-backend` → newest `flask/...` stream | gunicorn startup lines and `GET /health` access lines |
| 12 *(after the Polly fix)* | `12_generate_success.png` | Terminal: the `POST /api/generate` curl | `"message": "Audio generated successfully"` |

## Curl commands for screenshots 8 and 12

Replace the IP if the task has been replaced since. Get the current IP from screenshot 5, or run:

```bash
C=chardon-flask-backend-cluster; T=$(aws ecs list-tasks --cluster $C --query 'taskArns[0]' --output text); ENI=$(aws ecs describe-tasks --cluster $C --tasks $T --query 'tasks[0].attachments[0].details[?name==`networkInterfaceId`]|[0].value' --output text); aws ec2 describe-network-interfaces --network-interface-ids $ENI --query 'NetworkInterfaces[0].Association.PublicIp' --output text
```

```bash
IP=54.204.88.190
curl http://$IP:5000/health
curl http://$IP:5000/api/voices
curl -X POST http://$IP:5000/api/generate -H "Content-Type: application/json" -d '{"text": "Hello from ECS deployed Flask backend", "voiceId": "Joanna"}' | head -c 200
```

## Optional: redo the recovery test live for screenshots

Cluster → **Tasks** → select the running task → **Stop** → refresh after ~30 seconds. A new task appears in
**Provisioning → Running**. Take screenshots of the stop and of the new task, then curl `/health` on the new task's public IP.
