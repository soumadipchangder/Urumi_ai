# Store Provisioning Platform API (Phase 3)

Production-grade backend for provisioning isolated ecommerce stores (WooCommerce/MedusaJS) on Kubernetes via Helm.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    FastAPI Backend Service                       │
│  (store-platform-api)                                            │
├─────────────────────────────────────────────────────────────────┤
│  API Layer (FastAPI)                                             │
│  ├─ POST   /stores              Create store                     │
│  ├─ GET    /stores              List stores                      │
│  ├─ GET    /stores/{id}         Get store details                │
│  └─ DELETE /stores/{id}         Delete store                     │
├─────────────────────────────────────────────────────────────────┤
│  Store Service (Business Logic - Idempotent)                     │
│  ├─ Provision (Helm install/upgrade)                            │
│  ├─ Status tracking & retries                                    │
│  ├─ Failure recovery                                             │
│  └─ Cleanup on deletion                                          │
├─────────────────────────────────────────────────────────────────┤
│  Helm Service (CLI Subprocess)                                   │
│  ├─ Helm install/upgrade (--dry-run validation)                 │
│  ├─ Helm uninstall                                               │
│  ├─ kubectl namespace management                                 │
│  └─ Subprocess error handling & timeouts                         │
├─────────────────────────────────────────────────────────────────┤
│  SQLite Persistence (Crash-safe state)                           │
│  ├─ Store records (id, status, namespace, url)                  │
│  ├─ Provisioning history                                         │
│  └─ Error tracking for debugging                                 │
└─────────────────────────────────────────────────────────────────┘
                              ↓
                    Kubernetes Cluster
         ┌──────────────────────────────────────┐
         │    Helm Chart: charts/store          │
         ├──────────────────────────────────────┤
         │ Per-store namespace:                 │
         │ ├─ MySQL StatefulSet + PVC          │
         │ ├─ WordPress Deployment              │
         │ ├─ Ingress (store-id.localhost)     │
         │ └─ Secrets (db credentials)         │
         └──────────────────────────────────────┘
```

## Why This Architecture?

**Helm CLI (subprocess) over Kubernetes Python client:**
- Matches real operational behavior
- Better error messages from Helm
- Easier to troubleshoot via CLI replay
- No need for service account + RBAC
- Environment-agnostic (local, VPS, cloud)

**SQLite for persistence:**
- Simple, no external dependencies
- Stores state for recovery after crashes
- Sufficient for Phase 3 (later: PostgreSQL)
- Enables idempotent retries

**Per-store namespaces + Helm releases:**
- Complete isolation
- Safe deletion (namespace cleanup)
- Scaling to 1000s of stores
- Multi-tenancy ready

## Local Setup

### Prerequisites

```bash
# Kubernetes cluster (kind, minikube, or k3d)
kind create cluster --name urumi-dev

# Helm 3.x (verify)
helm version

# kubectl (configured to your cluster)
kubectl cluster-info

# Python 3.11+
python --version

# Clone the repository
cd /Users/soumyadip/Desktop/Urumi_ai
```

### Run API Locally

#### Option A: Direct Python (Development)

```bash
# Navigate to platform directory
cd platform

# Install dependencies
pip install -r requirements.txt

# Set environment
export ENVIRONMENT=local
export VALUES_DIR=../values
export HELM_CHART_PATH=../charts/store
export LOG_LEVEL=INFO

# Run with auto-reload
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Visit: http://localhost:8000/docs (interactive API docs)

#### Option B: Docker

```bash
# Build image
docker build -t store-platform-api:latest .

# Run container
docker run \
  -p 8000:8000 \
  -v ~/.kube:/home/platform/.kube:ro \
  -e KUBECONFIG=/home/platform/.kube/config \
  -e ENVIRONMENT=local \
  -e VALUES_DIR=../values \
  store-platform-api:latest
```

## Project Structure

```
platform/
├── app/
│   ├── main.py                 # FastAPI application
│   ├── config.py               # Configuration management
│   ├── api/
│   │   └── stores.py           # API endpoints
│   ├── services/
│   │   ├── helm_service.py     # Helm subprocess wrapper
│   │   └── store_service.py    # Business logic (idempotent)
│   └── db/
│       ├── models.py           # Store data model
│       └── database.py         # SQLite persistence
├── Dockerfile                  # Multi-stage Docker build
├── requirements.txt            # Python dependencies
└── README.md                   # This file
```

## API Usage Examples

### 1. Create a Store

```bash
curl -X POST http://localhost:8000/stores \
  -H "Content-Type: application/json" \
  -d '{
    "store_id": "acme-corp",
    "engine": "woocommerce"
  }'
```

**Response** (202 Accepted - Provisioning started):
```json
{
  "store_id": "acme-corp",
  "engine": "woocommerce",
  "status": "Provisioning",
  "namespace": "store-acme-corp",
  "url": "http://acme-corp.localhost",
  "created_at": "2026-02-10T10:20:00Z",
  "updated_at": "2026-02-10T10:20:00Z",
  "error_message": null
}
```

### 2. Check Store Status

```bash
# Wait a few seconds, then check status
curl http://localhost:8000/stores/acme-corp
```

**Response when Ready:**
```json
{
  "store_id": "acme-corp",
  "status": "Ready",
  "url": "http://acme-corp.localhost",
  "created_at": "2026-02-10T10:20:00Z",
  "updated_at": "2026-02-10T10:20:15Z"
}
```

### 3. List All Stores

```bash
curl http://localhost:8000/stores
```

**Response:**
```json
[
  {
    "store_id": "acme-corp",
    "engine": "woocommerce",
    "status": "Ready",
    "namespace": "store-acme-corp",
    "url": "http://acme-corp.localhost",
    "created_at": "2026-02-10T10:20:00Z",
    "updated_at": "2026-02-10T10:20:15Z",
    "error_message": null
  },
  {
    "store_id": "walmart-xyz",
    "status": "Provisioning",
    "created_at": "2026-02-10T10:25:00Z"
  }
]
```

### 4. Filter by Status

```bash
# List only ready stores
curl "http://localhost:8000/stores?status_filter=Ready"

# List failed stores
curl "http://localhost:8000/stores?status_filter=Failed"
```

### 5. Delete a Store

```bash
curl -X DELETE http://localhost:8000/stores/acme-corp
```

**Response** (204 No Content - deleted successfully)

### 6. Health Check

```bash
curl http://localhost:8000/health
```

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "environment": "local"
}
```

## Store Lifecycle

```
┌─────────────┐
│  Provisioning | (API returns immediately)
└──────┬──────┘
       │ (Background Helm install/upgrade)
       ├─ Validate chart
       ├─ Create namespace
       ├─ Install/upgrade Helm release
       └─ Poll for readiness
       │
       ├─ Success ──→ ┌───────┐
       │              │ Ready │ ← Query /stores/{id} here
       │              └───────┘
       │
       └─ Failure ──→ ┌────────┐
                      │ Failed │ ← Error message in response
                      └────────┘
                        │
                        └─ Retry allowed (POST /stores again)
```

### Statuses

| Status | Meaning | Next Steps |
|--------|---------|-----------|
| `Provisioning` | Helm deployment in progress | Wait & poll `/stores/{id}` |
| `Ready` | Store is live | Access at `http://{store_id}.localhost` |
| `Failed` | Deployment error | Check `error_message`, retry |
| `Deleted` | Store is deleted | Cannot be recovered |

## Failure Handling & Retry Strategy

### Design Principles

1. **Idempotent**: Safe to call multiple times
2. **Retry-safe**: Can restart API without losing state
3. **Crash-safe**: Survives API restarts via SQLite
4. **Helm-driven**: All retry logic in Helm (not custom)

### Failure Scenarios

#### Scenario: Helm install fails (e.g., invalid values)

```
1. POST /stores → status: Provisioning
2. Helm install fails (e.g., syntax error in chart)
3. Database updated: status: Failed, error_message: "..."
4. User calls DELETE /stores/{id} to retry or cleanup
5. Or: User fixes chart, calls POST /stores again
6. Idempotent: Helm sees release exists, performs upgrade
```

#### Scenario: API crashes during provisioning

```
1. POST /stores → Store record saved to SQLite
2. API crashes during Helm install
3. API restarts
4. Query GET /stores → Still shows Provisioning (from DB)
5. Background check (TODO: implement monitoring) retries
6. Or: Manual retry via DELETE + POST
```

#### Scenario: Kubernetes node goes down

```
1. MySQL StatefulSet has PVC
2. Pod restarts on another node
3. PVC re-attaches
4. Service auto-discovers new pod
5. No API changes needed - status remains Ready
```

#### Scenario: Network timeout during Helm install

```
HelmService._run_command():
├─ Subprocess timeout → HelmCommandError
├─ Caught by StoreService._provision_store()
├─ Update DB: status = Failed, error_message = "Timeout"
└─ Return error to API

User can retry by:
├─ POST /stores again (idempotent Helm upgrade)
└─ Or DELETE + re-create
```

### Retry Logic in Code

**Idempotent Helm upgrade:**
```python
# From helm_service.py
cmd = [
    "helm",
    "upgrade",
    "--install",  # ← KEY: Idempotent!
    release_name,
    chart_path,
]
```

**API-level retry gracefully:**
```python
# From store_service.py
existing = db.get_store(store_id)
if existing and existing.status == StoreStatus.FAILED:
    # Allowed to retry
    self._provision_store(existing)
```

## Production Deployment (k3s VPS)

### Configuration Changes Only

**Environment variables:**
```bash
export ENVIRONMENT=prod
export VALUES_DIR=../values  # Uses values-prod.yaml
export HELM_CHART_PATH=../charts/store
export API_HOST=0.0.0.0
export API_PORT=8000
export KUBECONFIG=/etc/kubernetes/admin.conf
```

**What changes in values-prod.yaml:**
- TLS via cert-manager (Let's Encrypt)
- Replica counts (HA)
- Resource limits (production)
- Storage class (local-path for k3s)
- No code changes needed!

### Deploy by helm

```bash
# Build and push image
docker build -t your-registry/store-platform-api:latest .
docker push your-registry/store-platform-api:latest

# Deploy via Helm (for the API itself)
helm install store-api ./charts/api \
  -n platform \
  --create-namespace \
  -f values/values-prod.yaml
```

## Monitoring & Observability

### Logs

```bash
# See all provisioning attempts
tail -f /tmp/platform_stores.db

# API logs (json-structured recommended for prod)
docker logs <container-id>

# Helm debug output
helm install --debug store-{id} ...
```

### Metrics to Track

- Stores created per hour
- Provisioning success rate
- Average provisioning time
- Failed deployments (by reason)
- API response times

### Health Checks

```bash
# Kubernetes liveness probe
curl http://localhost:8000/health

# Database connectivity
SELECT COUNT(*) FROM stores;

# Helm availability
helm list --all-namespaces
```

## Phase 4 Roadmap

This API becomes the **backend for the Provisioner Service** (Phase 4), which:

- Orchestrates store creation via the API
- Manages SLA enforcement (uptime, resource limits)
- Coordinates with the Dashboard (Phase 5)
- Integrates AI logic for recommendations (Phase 6+)

Current API design supports:

✅ Async provisioning (returns immediately)
✅ State persistence (SQLite → PostgreSQL in Phase 4)
✅ Retry logic (ready for queue-based retries)
✅ Helm abstraction (easy to swap for Terraform/Pulumi later)

## Troubleshooting

### Issue: "Helm binary not found"

```bash
# Check Helm is installed
which helm

# Or set custom path
export HELM_BINARY=/usr/local/bin/helm
```

### Issue: "Values file not found"

```bash
# Check paths are correct
ls -la ../values/values-local.yaml

# Or override
export VALUES_DIR=$(pwd)/../values
```

### Issue: Store stuck in "Provisioning"

```bash
# Check Helm release
kubectl get all -n store-{store-id}

# Check logs
kubectl logs -n store-{store-id} -l app.kubernetes.io/component=wordpress

# Manual check
curl -H "Host: {store-id}.localhost" http://localhost:8080/wp-admin/install.php
```

### Issue: Store creation fails with "namespace already exists"

```bash
# This is idempotent - re-run the same request
curl -X POST http://localhost:8000/stores \
  -d '{"store_id": "test", "engine": "woocommerce"}'
```

## Testing

### Local Testing Script

```bash
#!/bin/bash

# Create store
echo "Creating store..."
curl -X POST http://localhost:8000/stores \
  -H "Content-Type: application/json" \
  -d '{"store_id": "test-1", "engine": "woocommerce"}'

# Wait for provisioning
echo "Waiting for provisioning..."
sleep 10

# Check status
echo "Checking status..."
curl http://localhost:8000/stores/test-1

# List all
echo "Listing all stores..."
curl http://localhost:8000/stores

# Delete
echo "Deleting store..."
curl -X DELETE http://localhost:8000/stores/test-1
```

## Code Comments & Design Decisions

### Why subprocess over Kubernetes Python client?

```python
# From helm_service.py
# We use subprocess + Helm CLI because:
# 1. Matches "real ops" behavior (engineers use helm CLI)
# 2. Better error messages ("chart not found" vs generic K8s error)
# 3. Easier to replay: copy the generated helm command, run it
# 4. No service account management needed
# 5. Works identically on local (kind) vs VPS (k3s) vs cloud
```

### Why SQLite + in-memory to dict?

```python
# From models.py + database.py
# SQLite provides:
# - Crash recovery (reboot API, state persists)
# - Simple query (no ORM overhead for Phase 3)
# - Future migration path (→ PostgreSQL in Phase 4)
#
# In-memory Store class provides:
# - Clean separation (DB queries → Python objects)
# - Type safety for API responses
# - Easy to unit test
```

### Why fire-and-forget provisioning?

```python
# From stores.py POST endpoint
# We return Provisioning immediately because:
# - Fast API response (good UX)
# - Helm handles retries (idempotent)
# - Client polls GET /stores/{id} for status
# - Future: WebSocket for real-time updates
```

## Production / VPS Deployment (k3s)

This API is designed to run identically on local (kind) and production (k3s VPS). **No code changes are required** — only Helm values differ.

### Key Principle

The **same Helm charts** (`../charts/store`) work for both environments. Configuration is driven entirely by values files:
- Local development: `values-local.yaml`
- Production VPS: `values-prod.yaml`

### Deployment Matrix

| Concern | Local Development | Production (VPS k3s) |
|---------|-------------------|----------------------|
| **Kubernetes** | kind (containerized) | k3s (lightweight, single-node or HA) |
| **Ingress Host** | *.localhost | *.example.com (your domain) |
| **Storage Class** | standard (local volumes) | local-path or longhorn (persistent) |
| **TLS/SSL** | Disabled (http://) | Optional (enable in values-prod.yaml) |
| **Secrets Management** | Kubernetes Secrets (plaintext) | Kubernetes Secrets (rotate regularly) |
| **Database** | MySQL 8.0 in pod | MySQL 8.0 in pod (or external RDS) |
| **WordPress** | Latest tag | Pinned version in values-prod.yaml |
| **Resource Limits** | Not enforced | Enforced (ResourceQuota + LimitRange) |
| **Monitoring** | Logs only | Logs + Prometheus + Grafana (optional) |

### Running on k3s VPS

```bash
# 1. Install k3s on VPS
curl -sfL https://get.k3s.io | sh -

# 2. Configure kubectl to use remote cluster
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml

# 3. Start API (only env vars change)
export ENVIRONMENT=prod
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
export VALUES_DIR=../values
export HELM_CHART_PATH=../charts/store

python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# 4. API automatically uses values-prod.yaml
# No other changes needed
```

### Configuration via values-prod.yaml

Example production values:

```yaml
# values-prod.yaml
wordpress:
  image:
    tag: "6.4.2"  # Pin version instead of latest
  replicaCount: 2  # High availability

mysql:
  password: "{{ secrets.mysql_password }}"  # Use secrets management
  resources:
    requests:
      memory: "512Mi"
      cpu: "250m"

ingress:
  enabled: true
  className: "traefik"  # k3s default
  annotations:
    cert-manager.io/cluster-issuer: "letsencrypt-prod"  # Optional: TLS
  hosts:
    - host: "*.example.com"  # Your domain
      paths:
        - path: /
          pathType: Prefix

globalResourceQuotas:
  enabled: true  # Enforces namespace-level limits
```

### No Code Changes Required

The API code is environment-agnostic:
- ✅ Reads `ENVIRONMENT` variable
- ✅ Uses values file from `VALUES_DIR`
- ✅ Applies same Helm charts across all clusters
- ✅ Persists state to SQLite (or easily swap to PostgreSQL)

### Migrate from Local to Production

```bash
# 1. Backup local database (optional)
cp /tmp/platform_stores.db /backups/platform_stores.db.backup

# 2. Copy values-prod.yaml to VPS
scp values/values-prod.yaml ubuntu@vps.example.com:/home/ubuntu/values/

# 3. On VPS: Update environment variables and restart
export ENVIRONMENT=prod
# ... restart API ...

# 4. Existing stores in SQLite will remain (DB migration optional)
# Or: Start fresh with new production stores
```

## License

License details here (if applicable).
