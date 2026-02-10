# Urumi Store Provisioning Platform

A production-grade Kubernetes-based platform for provisioning isolated ecommerce stores (WooCommerce/MedusaJS).

## Architecture Overview

This platform consists of:

- **Control Plane**: React Dashboard, Platform API, Provisioner Service
- **Data Plane**: Namespace-isolated stores with WooCommerce/MedusaJS

## Repository Structure

```
urumi-store-platform/
├── dashboard/          # React Dashboard (Phase 5)
├── api/                # Platform API (Phase 3)
├── provisioner/        # Helm-based Provisioner Service (Phase 4)
├── charts/
│   └── store/          # Helm chart for store provisioning
├── values/
│   ├── values-local.yaml   # Local development values
│   └── values-prod.yaml    # Production values
├── docs/
│   └── system-design.md    # Architecture documentation
└── README.md
```

## Current Status

**Phase 1**: ✅ Repository scaffolded, Helm chart initialized

## Prerequisites

- Kubernetes cluster (kind/minikube/k3d for local, k3s for production)
- Helm 3.x
- kubectl configured to access your cluster

## Local Setup

To deploy a local WooCommerce store with MySQL:

```bash
# Create a namespace for the store
kubectl create namespace store-demo

# Deploy using the local values file
helm install my-store ./charts/store \
  -n store-demo \
  -f values/values-local.yaml \
  --set store.id=demo \
  --set store.name="Demo Store" \
  --set ingress.host=store-demo.localhost
```

**Important**: The default local passwords are set for development only. For production, override them:

```bash
helm install my-store ./charts/store \
  -n store-prod \
  -f values/values-prod.yaml \
  --set store.id=prod-store \
  --set store.name="Production Store" \
  --set ingress.host=my-store.yourdomain.com \
  --set mysql.rootPassword="SECURE_ROOT_PASSWORD" \
  --set mysql.password="SECURE_APP_PASSWORD"
```

## Store Creation

_To be completed in Phase 3-4_

## Checkout Verification

_To be completed in Phase 2_

## Store Deletion

_To be completed in Phase 6_

## Local vs Production Differences

_To be documented in Phase 7_
