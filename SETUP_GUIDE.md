# Local Development Setup Guide

This guide explains how to set up your local environment for the Urumi AI store platform.

## Prerequisites

- macOS or Linux
- Docker Desktop or Docker Engine
- kubectl (configured for your cluster)
- Helm 3.x
- Python 3.9+
- A running Kubernetes cluster (kind, k3s, or minikube)

---

## Step 1: Configure /etc/hosts

Add these entries to your `/etc/hosts` file so you can access stores via hostnames:

```bash
# Open hosts file
sudo nano /etc/hosts

# Add these entries
127.0.0.1 store-demo.localhost
127.0.0.1 mystore.localhost
127.0.0.1 *.localhost

# Or add any store hostname you create via the API
# Format: 127.0.0.1 {store-id}.localhost
```

**Why?** Kubernetes Ingress routes traffic by hostname. This maps those hostnames to localhost on your machine.

---

## Step 2: Kubernetes Cluster

Verify your cluster is running:

```bash
kubectl cluster-info
kubectl get nodes
```

---

## Step 3: Port-Forward to Ingress Controller

To access WordPress stores via localhost:8080:

```bash
kubectl port-forward -n ingress-nginx svc/ingress-nginx-controller 8080:80 &
```

Verify:
```bash
curl -I -H "Host: store-demo.localhost" http://localhost:8080/
# Should return HTTP 302 or 301 (WordPress redirect)
```

---

## Step 4: Start the Platform API

```bash
cd platform

# Install dependencies
pip install -r requirements.txt

# Start API server (on localhost:8000)
export ENVIRONMENT=local
export VALUES_DIR=../values
export HELM_CHART_PATH=../charts/store

python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Verify:
```bash
curl http://localhost:8000/health
# Response: {"status": "healthy", "version": "1.0.0", "environment": "local"}
```

---

## Step 5: Create a Store via API

```bash
curl -X POST http://localhost:8000/stores \
  -H "Content-Type: application/json" \
  -d '{
    "store_id": "myshop",
    "engine": "woocommerce"
  }'

# Response: HTTP 201 with store object
```

---

## Step 6: Access Store in Browser

After ~10 seconds, check if store is Ready:

```bash
curl http://localhost:8000/stores/myshop
```

Then visit: **http://myshop.localhost:8080**

(Remember: 8080 is the Ingress port-forward, not the API port)

---

## Common Issues

### "Cannot connect to myshop.localhost"

1. ✅ Port-forward running? `ps aux | grep port-forward`
2. ✅ Hosts file entry exists? `grep myshop /etc/hosts`
3. ✅ Ingress ready? `kubectl get ingress -A`

### "API returns 500 error"

1. Check logs: `tail -50 /tmp/platform_api.log`
2. Verify Helm chart path: `ls ../charts/store/Chart.yaml`
3. Verify values file: `ls ../values/values-{local,prod}.yaml`

### "Helm command failed: command not found"

1. Verify Helm installed: `which helm`
2. Test Helm: `helm version`
3. Check config: `grep HELM_BINARY ../app/config.py`

---

## Quick Demo Script

Run all steps automatically:

```bash
#!/bin/bash

# 1. Port-forward
kubectl port-forward -n ingress-nginx svc/ingress-nginx-controller 8080:80 > /dev/null 2>&1 &
echo "✓ Port-forward started"

# 2. Start API
cd platform
pip install -q -r requirements.txt
ENVIRONMENT=local VALUES_DIR=../values HELM_CHART_PATH=../charts/store \
  python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 > /tmp/platform_api.log 2>&1 &
echo "✓ API server started (localhost:8000)"

# 3. Wait for API to be ready
sleep 2
curl -s http://localhost:8000/health | python3 -m json.tool
echo ""

# 4. Create a test store
echo "Creating test store..."
curl -X POST http://localhost:8000/stores \
  -H "Content-Type: application/json" \
  -d '{"store_id": "test-shop", "engine": "woocommerce"}' | python3 -m json.tool

echo ""
echo "✓ Setup complete!"
echo "Visit: http://localhost:8000/docs for API documentation"
echo "Wait ~10s then visit: http://test-shop.localhost:8080 for WordPress"
```

---

## Environment Variables Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `ENVIRONMENT` | local | local or prod |
| `DATABASE_PATH` | /tmp/platform_stores.db | SQLite database |
| `VALUES_DIR` | ../values | Helm values directory |
| `HELM_CHART_PATH` | ../charts/store | Store Helm chart |
| `API_HOST` | 0.0.0.0 | API bind address |
| `API_PORT` | 8000 | API port |
| `LOG_LEVEL` | INFO | Python logging level |

---

## File Structure

```
Urumi_ai/
├── helm/                              # Helm configuration
│   └── (not used directly)
├── charts/
│   └── store/                         # Store Helm chart
│       ├── Chart.yaml
│       ├── values.yaml
│       └── templates/
├── values/
│   ├── values-local.yaml              # Local dev values
│   └── values-prod.yaml               # Production values
├── platform/                          # Phase 3: Backend API
│   ├── app/
│   ├── requirements.txt
│   ├── Dockerfile
│   └── README.md
├── dashboard/                         # Phase 5: UI (not yet)
├── provisioner/                       # Phase 4: Orchestration (not yet)
└── docs/
    ├── PHASE_3_SUMMARY.md
    └── SETUP_GUIDE.md (← you are here)
```

---

## Next Steps

1. **Test the API completely** - Run all endpoints (create, list, get, delete)
2. **Test deletion** - Verify namespace cleanup
3. **Implement Provisioner Service** (Phase 4)
4. **Build Dashboard UI** (Phase 5)
5. **Add AI orchestration** (Phase 6+)

---

## Support

If something doesn't work:

1. Check the [PHASE_3_SUMMARY.md](PHASE_3_SUMMARY.md) for architecture details
2. Read [platform/README.md](platform/README.md) for API documentation
3. Check [platform/app/config.py](platform/app/config.py) for configuration validation
4. Review logs: `tail -100 /tmp/platform_api.log`

Good luck! 🚀
