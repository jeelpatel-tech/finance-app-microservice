# Finance App

> **Project:** Finance App Microservices  
> **Description:** A cloud-native finance application as part of a hands-on learning project, using a microservices architecture with Docker, Kubernetes (Minikube & AWS EKS), and AWS services (RDS, ECR, ALB), covering the complete development-to-production lifecycle.

---

## What Are We Building?

Three independent REST microservices — each owns its own database — that together form a personal finance tracker.

| Service | Purpose |
|---|---|
| `user-service` | Manage users |
| `expense-service` | Track expenses; calls user-service to enrich responses |
| `budget-service` | Set monthly budgets per user/category |

**Key design principle:** *DB-per-service* — each service has its own Postgres instance. No shared database. This is the cornerstone of microservice independence.

---

## Architecture

```
                  ┌─────────────────────────────────────────┐
                  │              Client / Browser           │
                  └─────────────────────────────────────────┘
                                      │
                  ┌───────────────────▼─────────────────────┐
                  │   AWS ALB  (internet-facing)            │
                  │   /expense/* → expense-service :8000    │
                  │   /user/*    → user-service    :8001    │
                  │   /budget/*  → budget-service  :8002    │
                  └─────┬──────────────┬──────────────┬─────┘
                        │              │              │
                  ┌─────────▼──┐  ┌────────▼──┐  ┌───────▼───┐
                  │expense-svc │  │ user-svc  │  │budget-svc │
                  │  Pod :8000 │─▶│ Pod :8001 │  │ Pod :8002 │
                  └─────┬──────┘  └────┬──────┘  └─────┬─────┘
                        │              │               │
                 ┌─────▼──────────────▼────────────────▼──────┐
                 │             AWS RDS PostgreSQL             │
                 │  expense_db  |  user_db  |  budget_db      │
                 └────────────────────────────────────────────┘
```

**Cross-service call:** `expense-service` calls `user-service` (HTTP GET, 2s timeout) to attach a user's name to each expense. On failure it returns `"Unknown User"` — graceful degradation, no crash.

---

## Tech Stack at a Glance

| Layer | Choice | Why |
|---|---|---|
| API | FastAPI + Uvicorn | Auto OpenAPI docs, Pydantic validation, async-ready |
| ORM | SQLAlchemy + `create_all` | Auto-creates tables on startup — great for learning |
| DB | PostgreSQL 16 | Same engine locally and in prod |
| Container | Docker (`python:3.11-slim`) | ~150 MB image; slim = smaller attack surface |
| Local multi-service | Docker Compose | One file defines all containers, networks, healthchecks |
| Local K8s | Minikube | Free single-node cluster to test K8s manifests on laptop |
| Prod cluster | AWS EKS | Managed K8s; nodes are EC2 instances |
| Prod DB | AWS RDS | Managed PostgreSQL, HA, backups |
| Image registry | AWS ECR | Private Docker registry, EKS pulls from here |
| Ingress | AWS ALB (ALB Ingress Controller) | One load balancer, path-based routing to all services |

---

## Data Models

```
users:     id | name | email (unique) | created_at
expenses:  id | category | ispaid (bool) | userid (logical FK)
budgets:   id | userid | category | amount | month | year
```

> `userid` in Expense and Budget references Users by convention only — no DB-level foreign key constraint across services. Enforced in app logic.

---

## Dev Flow: Stage-by-Stage

```
Stage 1 ─ Raw Python     │ Just run the app, understand the code
    ↓                    │
Stage 2 ─ Docker Compose │ Multi-container local env, learn networking
    ↓                    │
Stage 3 ─ Minikube       │ Test K8s manifests locally, learn pods/services/ingress
    ↓                    │
Stage 4 ─ AWS EKS        │ Real production: ECR + RDS + ALB + IAM
```

---

## Stage 1 — Run Locally (Raw Python)

Useful to understand the code before containerising.

```bash
cd expense-service
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql://jeel:jeel@localhost:5432/expense_db
uvicorn index:app --host 0.0.0.0 --port 8000 --reload
```

Repeat for `user-service` (:8001) and `budget-service` (:8002).  
Verify: `curl http://localhost:8000/` → `{"service 1": "expense-service"}`

---

## Stage 2 — Docker Compose (Local Multi-Container)

### The Dockerfile (identical for all 3 services)

```dockerfile
FROM python:3.11-slim        # small image (~150 MB vs ~900 MB full)
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt  # cached layer
COPY . .
CMD ["uvicorn", "index:app", "--host", "0.0.0.0", "--port", "8000"]
```

**Layer order matters:** `requirements.txt` is copied before source code so pip doesn't re-run on every code change.

### docker-compose.yml — What It Does

- Starts **6 containers**: 3 Postgres DBs + 3 app services
- Each Postgres gets a named volume (data survives `docker compose down`)
- `depends_on: condition: service_healthy` → app waits for `pg_isready` before starting
- Bind mount `./expense-service:/app` + `--reload` flag = live code reload in dev

```bash
docker compose up --build        # build images and start everything
docker compose logs -f expense-service
docker compose down -v           # stop + remove volumes (fresh start)
```

**Verify all services:**
```bash
curl http://localhost:8000/   # expense
curl http://localhost:8001/   # user
curl http://localhost:8002/   # budget
open http://localhost:8000/docs  # Swagger UI
```

**DNS in Docker Compose:** Service names (`user-service`, `postgres-expense`) become hostnames on the shared bridge network. This is why `expense-service` can call `http://user-service:8001/` directly.

---

## Stage 3 — Minikube (Local Kubernetes)

> Minikube = a single-node K8s cluster running in a Docker container on your laptop. **Free. No cloud account needed.**  
> Use this to write and validate all your K8s manifests *before* spending money on EKS.

### Install

```bash
# kubectl — CLI for any K8s cluster
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install kubectl /usr/local/bin/kubectl

# minikube
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube

minikube start --driver=docker   # uses Docker as the VM, no extra setup needed
kubectl get nodes                # minikube   Ready   control-plane
```

### ⚠️ Critical: Build Images Inside Minikube's Docker

Minikube has its **own Docker daemon** — separate from your laptop's. Images built on your laptop are invisible to Minikube.

```bash
eval $(minikube docker-env)           # redirect Docker CLI → Minikube's daemon
docker build -t expense-service:local ./expense-service
docker build -t user-service:local    ./user-service
docker build -t budget-service:local  ./budget-service
minikube image ls | grep -E "expense|user|budget"   # confirm

eval $(minikube docker-env --unset)   # restore your laptop's Docker when done
```

### Adapt Manifests for Minikube

The `k8s/` manifests are written for prod (ECR images, RDS DATABASE_URL). For Minikube, change two things per deployment:

```yaml
# prod (k8s/prod/)
image: 111122223333.dkr.ecr.ap-south-1.amazonaws.com/expense-service
imagePullPolicy: Always

# minikube (k8s/local/)
image: expense-service:local
imagePullPolicy: Never            # use local image, don't try to pull
# DATABASE_URL → postgresql://jeel:jeel@postgres-expense:5432/expense_db
```

> **Tip:** Create `k8s/local/` and `k8s/prod/` folders, or use Helm values files to switch environments.

### Deploy and Access

```bash
kubectl apply -f k8s/expense-service-deployment.yaml
kubectl apply -f k8s/user-service-deployment.yaml
kubectl apply -f k8s/budget-service-deployment.yaml
kubectl apply -f k8s/services.yaml
kubectl get pods -w      # wait for all Running

# Access services (pick one method):
kubectl port-forward deployment/expense-service 8000:8000 &
kubectl port-forward deployment/user-service    8001:8001 &
# OR
minikube service expense-service   # opens browser, prints URL

# For Ingress testing:
minikube addons enable ingress     # enables NGINX ingress controller
minikube tunnel                    # run in a separate terminal (needs sudo)
kubectl apply -f k8s/ingress.yaml  # change ingressClassName: alb → nginx
kubectl get ingress
```

### When to Upgrade from Minikube → EKS

Move to EKS when:
- All pods run cleanly in Minikube (`kubectl get pods` → all `Running`)
- You need real AWS networking (ALB, VPC, Security Groups)
- You need multi-node scaling or HA
- You're ready to wire up RDS, ECR, and Secrets Manager

---

## Stage 4 — AWS EKS (Production)

### AWS Services Used

| Service | Role |
|---|---|
| **ECR** | Private Docker registry — EKS pulls images from here |
| **EKS** | Managed K8s cluster (region: `ap-south-1`) |
| **RDS** | Managed PostgreSQL — replaces in-cluster Postgres pods |
| **ALB** | Application Load Balancer — path routing, created by ALB Ingress Controller |
| **IAM + IRSA** | Grants ALB controller AWS permissions via K8s ServiceAccount |

### Step 1 — Push Images to ECR

```bash
aws ecr get-login-password --region ap-south-1 | \
  docker login --username AWS --password-stdin <account-id>.dkr.ecr.ap-south-1.amazonaws.com

docker build -t expense-service ./expense-service
docker tag  expense-service:latest <account-id>.dkr.ecr.ap-south-1.amazonaws.com/expense-service:latest
docker push <account-id>.dkr.ecr.ap-south-1.amazonaws.com/expense-service:latest
# repeat for user-service and budget-service
```

### Step 2 — Install ALB Ingress Controller

```bash
# Create IAM policy (file included in repo)
aws iam create-policy \
  --policy-name AWSLoadBalancerControllerIAMPolicy \
  --policy-document file://iam_policy.json

# Link K8s ServiceAccount to IAM role (IRSA)
eksctl create iamserviceaccount \
  --cluster=<your-cluster> --namespace=kube-system \
  --name=aws-load-balancer-controller \
  --attach-policy-arn=arn:aws:iam::<account-id>:policy/AWSLoadBalancerControllerIAMPolicy \
  --approve

# Install via Helm
helm repo add eks https://aws.github.io/eks-charts
helm install aws-load-balancer-controller eks/aws-load-balancer-controller \
  -n kube-system \
  --set clusterName=<your-cluster> \
  --set serviceAccount.create=false \
  --set serviceAccount.name=aws-load-balancer-controller
```

### Step 3 — Deploy to EKS

```bash
aws eks update-kubeconfig --region ap-south-1 --name <your-cluster>
kubectl apply -f crds.yaml      # ALB controller CRDs
kubectl apply -f k8s/           # all deployments, services, ingress
kubectl get pods -w
kubectl get ingress             # ALB DNS appears after ~2 min
```

### Local vs Prod: What Changes

| Concern | Docker Compose | Minikube | EKS (Prod) |
|---|---|---|---|
| Images | `docker build` local | Local (`imagePullPolicy: Never`) | AWS ECR |
| Database | Postgres container | In-cluster Postgres + PVC | AWS RDS |
| Ingress | Port mapping | NGINX addon + `minikube tunnel` | AWS ALB |
| Secrets | Plain env in compose file | Plain env in YAML | K8s `Secret` / AWS Secrets Manager |
| Scaling | `docker compose scale` | `kubectl scale` | HPA + EKS node groups |

---

## K8s Manifest Structure

Each `k8s/*-deployment.yaml` bundles 3 objects:

```
PersistentVolumeClaim (1Gi, ReadWriteOnce)
  └─ storage for in-cluster Postgres pod

Deployment: postgres-{service}   image: postgres:16, mounts PVC
Deployment: {service-name}       image: ECR URL, env: DATABASE_URL → RDS
```

Services (`services.yaml`): All **ClusterIP** — internal only. ALB is the sole public entry point.

Ingress (`ingress.yaml`): ALB Ingress Controller watches this and provisions a real ALB.
```yaml
alb.ingress.kubernetes.io/scheme: internet-facing
alb.ingress.kubernetes.io/target-type: ip
/expense/*  → expense-service:8000
/user/*     → user-service:8001
/budget/*   → budget-service:8002
```

> **Known bug:** `services.yaml` defines `nodePort` on `ClusterIP` services — K8s silently ignores it. Remove those fields.

---

## Why These Tech Choices?

| Choice | Why this? | What else could work? |
|---|---|---|
| **FastAPI** | Auto Swagger docs, Pydantic validation, async-ready — least boilerplate for a REST API | Flask (simpler, no built-in validation), Django REST (heavier, more batteries) |
| **SQLAlchemy + `create_all`** | ORM maps Python classes to tables; `create_all` auto-creates schema on startup — zero migration config for learning | Alembic (proper versioned migrations for prod), Tortoise ORM (async-native) |
| **PostgreSQL** | Production-grade, same engine locally and on RDS — no surprises when switching envs | SQLite (easy start, not concurrent), MySQL |
| **DB-per-Service** | Core microservice principle — services are independently deployable with no shared state | Shared DB (simpler but creates tight coupling, defeats the point) |
| **Docker Compose** | Entire multi-service topology in one file; built-in DNS, healthchecks, volumes | `docker run` manually (tedious), Podman Compose |
| **Minikube** | Free local K8s cluster; validates all manifests before spending on cloud | kind (also free, lighter), k3s (good for CI), Docker Desktop K8s |
| **AWS EKS** | Managed control plane, integrates natively with ECR/RDS/ALB/IAM | AWS ECS (simpler, less K8s learning), Fargate (serverless containers) |
| **ALB Ingress Controller** | One load balancer for all services, path-based routing, native AWS integration | NGINX Ingress (cloud-agnostic, works on Minikube too), Traefik |
| **ClusterIP Services** | Internal-only — correct for services that shouldn't be directly internet-exposed | NodePort (exposes on every node, less secure), LoadBalancer (one LB per service, expensive) |

---

## What-If Scenarios

| Scenario | Current behaviour | Fix |
|---|---|---|
| `user-service` is down | `expense-service` returns `"Unknown User"`, no crash | Add retry + alerting (use `tenacity`) |
| DB not ready on pod start | Local: `depends_on` handles it. K8s: CrashLoopBackOff until RDS ready | Add `readinessProbe` + `initialDelaySeconds` |
| Scale expense-service to 3 replicas | Works; risk of exhausting RDS connections | Add PgBouncer or RDS Proxy |
| DB schema change needed | `create_all` won't alter existing tables | Integrate Alembic migrations |
| Need HTTPS | HTTP only right now | Add ACM cert ARN to Ingress annotations |
| ECR image deleted | Pod fails to pull, stays in `ImagePullBackOff` | Pin images by digest, not `:latest` |

---

## Improvements & Security Gaps

**Must fix before calling it production:**
- Move DB passwords to K8s `Secret` or AWS Secrets Manager (currently hardcoded in YAML)
- Add `readinessProbe` + `livenessProbe` to all deployments
- Replace `create_all` with Alembic migrations
- Add HTTPS (ACM cert on ALB Ingress)
- Add `resources.requests/limits` to all containers
- Pin image tags to digests (not `:latest`)
- Add JWT/OAuth2 — all endpoints are currently public

**Should-have for scale:**
- HPA (Horizontal Pod Autoscaler)
- PgBouncer / RDS Proxy for connection pooling
- CI/CD: GitHub Actions → build → ECR push → `kubectl rollout`
- Helm chart to manage local vs prod config cleanly
- K8s `NetworkPolicy` to restrict inter-pod traffic
- OpenTelemetry + AWS X-Ray for distributed tracing

---

## Quick-Reference Commands

```bash
# ── Stage 2: Docker Compose ──────────────────────────────
docker compose up --build
docker compose logs -f expense-service
docker compose down -v

# ── Stage 3: Minikube ────────────────────────────────────
minikube start --driver=docker
eval $(minikube docker-env)           # point Docker at Minikube
minikube stop / delete / dashboard
kubectl port-forward deployment/expense-service 8000:8000
minikube addons enable ingress
minikube tunnel

# ── Stage 4: ECR + EKS ──────────────────────────────────
aws eks update-kubeconfig --region ap-south-1 --name <cluster>
kubectl apply -f crds.yaml && kubectl apply -f k8s/
kubectl get pods / svc / ingress
kubectl logs -f deployment/expense-service
kubectl describe ingress finance-app-ingress   # ALB DNS
```
