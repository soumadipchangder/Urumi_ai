"""Configuration for the store provisioning platform."""
import os
import logging
from typing import Optional

# Environment
ENVIRONMENT = os.getenv("ENVIRONMENT", "local")  # local, prod
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Paths
DATABASE_PATH = os.getenv("DATABASE_PATH", "/tmp/platform_stores.db")
VALUES_DIR = os.getenv("VALUES_DIR", "../values")
CHARTS_DIR = os.getenv("CHARTS_DIR", "../charts")

# Helm
HELM_BINARY = os.getenv("HELM_BINARY", "helm")
HELM_CHART_PATH = os.getenv("HELM_CHART_PATH", "../charts/store")
HELM_TIMEOUT = int(os.getenv("HELM_TIMEOUT", "300"))  # 5 minutes

# API
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
API_RELOAD = os.getenv("API_RELOAD", "false").lower() == "true"

# Kubernetes
K8S_CONTEXT = os.getenv("K8S_CONTEXT", "")  # empty = current context


def setup_logging() -> None:
    """Configure logging."""
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


def validate_config() -> None:
    """Validate that required configuration is present."""
    if ENVIRONMENT not in ["local", "prod"]:
        raise ValueError(f"Invalid ENVIRONMENT: {ENVIRONMENT}")
    
    if not os.path.exists(VALUES_DIR):
        raise FileNotFoundError(f"VALUES_DIR not found: {VALUES_DIR}")
    
    values_file = f"{VALUES_DIR}/values-{ENVIRONMENT}.yaml"
    if not os.path.exists(values_file):
        raise FileNotFoundError(f"Values file not found: {values_file}")
    
    # Check Helm availability
    import subprocess
    try:
        result = subprocess.run(
            [HELM_BINARY, "version"],
            capture_output=True,
            timeout=5,
        )
        if result.returncode != 0:
            raise RuntimeError(f"Helm not available: {result.stderr.decode()}")
    except FileNotFoundError:
        raise FileNotFoundError(f"Helm binary not found: {HELM_BINARY}")
    except Exception as e:
        raise RuntimeError(f"Failed to validate Helm: {e}")


if __name__ == "__main__":
    # Print config summary
    print(f"ENVIRONMENT: {ENVIRONMENT}")
    print(f"LOG_LEVEL: {LOG_LEVEL}")
    print(f"DATABASE_PATH: {DATABASE_PATH}")
    print(f"VALUES_DIR: {VALUES_DIR}")
    print(f"HELM_BINARY: {HELM_BINARY}")
    print(f"HELM_CHART_PATH: {HELM_CHART_PATH}")
    print(f"API_HOST: {API_HOST}:{API_PORT}")
