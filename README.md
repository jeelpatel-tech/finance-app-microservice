# Finance App — Microservices

A cloud-native personal finance tracker built with three independent microservices, containerised with Docker, orchestrated on Kubernetes (Minikube → AWS EKS), and backed by PostgreSQL on AWS RDS.

```
                ┌──────────────────────────────────────┐
                │           Client / Browser           │
                └──────────────────────────────────────┘
                                    │
                ┌───────────────────▼──────────────────┐
                │   AWS ALB  (internet-facing)         │
                │   /expense/* → expense-service:8000  │
                │   /user/*    → user-service:8001     │
                │   /budget/*  → budget-service:8002   │
                └────┬──────────────┬─────────────┬────┘
                     │              │             │
               ┌─────▼────┐  ┌─────▼────┐  ┌─────▼────┐
               │ expense  │  │  user    │  │ budget   │
               │ Pod:8000 │─▶│ Pod:8001 │  │ Pod:8002 │
               └─────┬────┘  └─────┬────┘  └─────┬────┘
                     │              │             │
               ┌─────▼──────────────▼─────────────▼────┐
               │          AWS RDS PostgreSQL            │
               │   expense_db | user_db | budget_db    │
               └───────────────────────────────────────┘
```

> **Cross-service call:** `expense-service` fetches user names from `user-service` via HTTP (2s timeout). On failure, it degrades gracefully and returns `"Unknown User"`.

---

## Tech Stack

| Layer | Technology |
|---|---|
| API Framework | FastAPI + Uvicorn |
| ORM | SQLAlchemy (auto `create_all` on startup) |
| Validation | Pydantic v2 |
| Database | PostgreSQL 16 |
| Container | Docker (`python:3.11-slim`, ~150 MB) |
| Local Multi-Service | Docker Compose |
| Local K8s | Minikube |
| Production K8s | AWS EKS (`ap-south-1`) |
| Image Registry | AWS ECR |
| Production DB | AWS RDS (managed PostgreSQL) |
| Ingress / LB | AWS ALB (via ALB Ingress Controller) |
| IAM | IRSA (IAM Roles for Service Accounts) |

---

## Services

### user-service `:8001`

Manages user accounts. Enforces unique emails.

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/users/` | Create user |
| `GET` | `/users/` | List users (skip/limit) |
| `GET` | `/users/{id}` | Get user by ID |
| `PUT` | `/users/{id}` | Update user |
| `DELETE` | `/users/{id}` | Delete user |

**Schema:** `id`, `name`, `email` (unique), `created_at`

### expense-service `:8000`

Tracks expenses. Enriches responses with user names by calling `user-service`.

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/expenses/` | Create expense |
| `GET` | `/expenses/` | List expenses (skip/limit) |
| `GET` | `/expenses/{id}` | Get expense by ID |
| `PUT` | `/expenses/{id}` | Update expense |
| `DELETE` | `/expenses/{id}` | Delete expense |

**Schema:** `id`, `category`, `ispaid` (bool), `userid`, `user_name` (enriched at runtime)

### budget-service `:8002`

Sets monthly budgets per user and category.

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/budgets/` | Create budget |
| `GET` | `/budgets/` | List budgets (skip/limit) |
| `GET` | `/budgets/{id}` | Get budget by ID |
| `GET` | `/budgets/user/{userid}` | Get all budgets for a user |
| `PUT` | `/budgets/{id}` | Update budget |
| `DELETE` | `/budgets/{id}` | Delete budget |

**Schema:** `id`, `userid`, `category`, `amount`, `month`, `year`

> All services expose auto-generated **Swagger UI** at `/docs` and **ReDoc** at `/redoc`.

---

## Project Structure

```
finance-app/
├── expense-service/          # Expense microservice
│   ├── Dockerfile
│   ├── index.py              # FastAPI app & routes
│   ├── models.py             # SQLAlchemy models
│   ├── schemas.py            # Pydantic schemas
│   ├── crud.py               # DB operations
│   ├── database.py           # Engine & session config
│   └── requirements.txt
├── user-service/             # User microservice (same structure)
├── budget-service/           # Budget microservice (same structure)
├── k8s/
│   ├── expense-service-deployment.yaml   # PVC + Postgres + App deployments
│   ├── user-service-deployment.yaml
│   ├── budget-service-deployment.yaml
│   ├── services.yaml                     # ClusterIP services
│   └── ingress.yaml                      # ALB Ingress (path-based routing)
├── docker-compose.yml        # Local multi-container setup (6 containers)
├── iam_policy.json           # IAM policy for ALB Ingress Controller
├── crds.yaml                 # ALB controller CRDs
└── docs/
    └── architecture_deep_dive.md
```

> **Key principle:** DB-per-service — each microservice owns its own Postgres database. No shared DB.

---

## Getting Started

### Prerequisites

- Python 3.11+
- Docker & Docker Compose
- PostgreSQL 16 (for raw local dev)

### 1. Run Locally (Raw Python)

```bash
cd expense-service
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql://user:pass@localhost:5432/expense_db
uvicorn index:app --host 0.0.0.0 --port 8000 --reload
```

Repeat for `user-service` (port 8001) and `budget-service` (port 8002).

### 2. Run with Docker Compose

Starts **6 containers** — 3 Postgres DBs + 3 app services, with healthchecks, named volumes, and live code reload.

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| expense-service | http://localhost:8000 |
| user-service | http://localhost:8001 |
| budget-service | http://localhost:8002 |
| Swagger UI (expense) | http://localhost:8000/docs |

```bash
docker compose down -v    # stop + remove volumes for fresh start
```

### 3. Run on Minikube (Local Kubernetes)

```bash
minikube start --driver=docker

# Build images inside Minikube's Docker daemon
eval $(minikube docker-env)
docker build -t expense-service:local ./expense-service
docker build -t user-service:local    ./user-service
docker build -t budget-service:local  ./budget-service

# Deploy (update image + imagePullPolicy: Never in manifests for local)
kubectl apply -f k8s/
kubectl get pods -w

# Access
kubectl port-forward deployment/expense-service 8000:8000
# OR
minikube addons enable ingress
minikube tunnel   # separate terminal
```

> **Note:** The `k8s/` manifests point to ECR images and RDS by default. For Minikube, override `image` to local tags and `DATABASE_URL` to in-cluster Postgres.

---

## Production Deployment (AWS EKS)

### AWS Services Used

| Service | Purpose |
|---|---|
| **ECR** | Private Docker image registry |
| **EKS** | Managed Kubernetes cluster |
| **RDS** | Managed PostgreSQL (replaces in-cluster Postgres) |
| **ALB** | Internet-facing load balancer with path-based routing |
| **IAM + IRSA** | Grants ALB controller permissions via K8s ServiceAccount |

### Deploy Steps

**1. Push images to ECR:**

```bash
aws ecr get-login-password --region ap-south-1 | \
  docker login --username AWS --password-stdin <account-id>.dkr.ecr.ap-south-1.amazonaws.com

docker build -t expense-service ./expense-service
docker tag  expense-service:latest <account-id>.dkr.ecr.ap-south-1.amazonaws.com/expense-service:latest
docker push <account-id>.dkr.ecr.ap-south-1.amazonaws.com/expense-service:latest
# repeat for user-service and budget-service
```

**2. Install ALB Ingress Controller:**

```bash
aws iam create-policy \
  --policy-name AWSLoadBalancerControllerIAMPolicy \
  --policy-document file://iam_policy.json

eksctl create iamserviceaccount \
  --cluster=<cluster-name> --namespace=kube-system \
  --name=aws-load-balancer-controller \
  --attach-policy-arn=arn:aws:iam::<account-id>:policy/AWSLoadBalancerControllerIAMPolicy \
  --approve

helm repo add eks https://aws.github.io/eks-charts
helm install aws-load-balancer-controller eks/aws-load-balancer-controller \
  -n kube-system \
  --set clusterName=<cluster-name> \
  --set serviceAccount.create=false \
  --set serviceAccount.name=aws-load-balancer-controller
```

**3. Deploy to EKS:**

```bash
aws eks update-kubeconfig --region ap-south-1 --name <cluster-name>
kubectl apply -f crds.yaml
kubectl apply -f k8s/
kubectl get ingress   # ALB DNS appears after ~2 min
```

---

## Environment Variables

Each service reads a single env var for DB connectivity:

| Variable | Example | Used By |
|---|---|---|
| `DATABASE_URL` | `postgresql://user:pass@host:5432/expense_db` | All services |

The `expense-service` also resolves `user-service` at `http://user-service:8001/users/` — this works automatically via Docker Compose DNS and K8s Service DNS.

---

## Local vs Production Comparison

| Concern | Docker Compose | Minikube | AWS EKS |
|---|---|---|---|
| Images | Local `docker build` | Local (imagePullPolicy: Never) | AWS ECR |
| Database | Postgres containers | In-cluster Postgres pods | AWS RDS |
| Ingress | Port mapping | NGINX addon + `minikube tunnel` | AWS ALB |
| Secrets | Env vars in compose | Env vars in YAML | K8s Secrets / Secrets Manager |
| Scaling | `docker compose scale` | `kubectl scale` | HPA + node groups |

---

## Known Limitations

- **No authentication** — all endpoints are public
- **DB credentials hardcoded** in compose and K8s YAML (should use K8s Secrets / AWS Secrets Manager)
- **No health probes** — K8s deployments lack `readinessProbe` / `livenessProbe`
- **`create_all` for schema** — no migration tooling (Alembic recommended for prod)
- **HTTP only** — no TLS; add ACM certificate on ALB for HTTPS
- **No resource limits** — containers missing `resources.requests/limits`

---

## Documentation

Detailed architecture notes, stage-by-stage walkthroughs, and design rationale are available in [`docs/architecture_deep_dive.md`](docs/architecture_deep_dive.md).
