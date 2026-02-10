"""Store provisioning business logic service."""
import logging
from typing import List, Optional
from pathlib import Path

from ..db.database import StoreDatabase
from ..db.models import Store, StoreStatus
from .helm_service import HelmService, HelmCommandError

logger = logging.getLogger(__name__)


class StoreService:
    """
    Business logic for store provisioning.
    
    Handles idempotent provisioning, retries, and failure recovery.
    """
    
    def __init__(
        self,
        db: StoreDatabase,
        helm_service: HelmService,
        values_dir: str = "../values",
        environment: str = "local",
    ):
        """
        Initialize store service.
        
        Args:
            db: Database instance
            helm_service: Helm service for deployments
            values_dir: Directory with values-local.yaml, values-prod.yaml
            environment: "local" or "prod"
        """
        self.db = db
        self.helm = helm_service
        self.values_dir = values_dir
        self.environment = environment
        self.values_file = f"{values_dir}/values-{environment}.yaml"
    
    def create_store(self, store_id: str, engine: str = "woocommerce") -> Store:
        """
        Create a new store (idempotent).
        
        If store already exists, returns existing record.
        If provisioning or failed, attempt retry.
        
        Args:
            store_id: Unique store identifier
            engine: ecommerce engine (woocommerce, medusa, etc.)
            
        Returns:
            Store object with status (Provisioning, Ready, or Failed)
        """
        logger.info(f"Creating store: {store_id}")
        
        # Check if store already exists
        existing = self.db.get_store(store_id)
        if existing:
            logger.info(f"Store {store_id} already exists with status {existing.status}")
            
            # If failed, allow retry
            if existing.status == StoreStatus.FAILED:
                logger.info(f"Retrying failed store {store_id}")
                self._provision_store(existing)
                return self.db.get_store(store_id)
            
            # If provisioning, retry
            if existing.status == StoreStatus.PROVISIONING:
                logger.info(f"Retrying provisioning store {store_id}")
                self._provision_store(existing)
                return self.db.get_store(store_id)
            
            # If ready or deleted, return as-is
            return existing
        
        # Create new store record
        namespace = f"store-{store_id}"
        store = Store(
            store_id=store_id,
            engine=engine,
            status=StoreStatus.PROVISIONING,
            namespace=namespace,
            url=f"http://{store_id}.localhost",
        )
        
        self.db.create_store(store)
        logger.info(f"Created store record: {store_id} in {namespace}")
        
        # Attempt provisioning (fire and forget - returns Provisioning status)
        self._provision_store(store)
        
        return store
    
    def _provision_store(self, store: Store) -> None:
        """
        Provision a store using Helm (idempotent).
        
        Updates database status after success/failure.
        Safe to call multiple times.
        
        Args:
            store: Store object to provision
        """
        logger.info(f"Provisioning {store.store_id} to {store.namespace}")
        
        try:
            # Validate values file exists
            if not Path(self.values_file).exists():
                raise FileNotFoundError(f"Values file not found: {self.values_file}")
            
            # Install or upgrade Helm release (idempotent)
            self.helm.helm_install_or_upgrade(
                release_name=f"store-{store.store_id}",
                namespace=store.namespace,
                values_file=self.values_file,
                sets={
                    "store.id": store.store_id,
                    "store.name": store.store_id.replace("-", " ").title(),
                    "ingress.host": f"{store.store_id}.localhost",
                },
            )
            
            # Mark as ready after successful deployment
            self.db.update_store_status(store.store_id, StoreStatus.READY)
            logger.info(f"Store {store.store_id} provisioning complete (Ready)")
            
        except HelmCommandError as e:
            error_msg = f"Helm provisioning failed: {str(e)[:200]}"  # Truncate long errors
            logger.error(error_msg)
            self.db.update_store_status(
                store.store_id,
                StoreStatus.FAILED,
                error_message=error_msg,
            )
        except Exception as e:
            error_msg = f"Provisioning error: {str(e)[:200]}"
            logger.error(error_msg)
            self.db.update_store_status(
                store.store_id,
                StoreStatus.FAILED,
                error_message=error_msg,
            )
    
    def get_store(self, store_id: str) -> Optional[Store]:
        """Get store details by ID."""
        store = self.db.get_store(store_id)
        if store:
            logger.info(f"Retrieved store {store_id}: {store.status}")
        return store
    
    def list_stores(self, filter_status: Optional[StoreStatus] = None) -> List[Store]:
        """
        List all stores.
        
        Args:
            filter_status: Optional status to filter by
            
        Returns:
            List of stores
        """
        stores = self.db.list_stores()
        
        if filter_status:
            stores = [s for s in stores if s.status == filter_status]
        
        logger.info(f"Listed {len(stores)} stores")
        return stores
    
    def delete_store(self, store_id: str) -> None:
        """
        Delete a store completely (idempotent).
        
        Uninstalls Helm release and removes namespace.
        
        Args:
            store_id: Store to delete
            
        Raises:
            ValueError: If store not found
        """
        store = self.db.get_store(store_id)
        if not store:
            raise ValueError(f"Store {store_id} not found")
        
        logger.info(f"Deleting store {store_id}")
        
        try:
            # Uninstall Helm release
            self.helm.helm_uninstall(
                release_name=f"store-{store_id}",
                namespace=store.namespace,
            )
            
            # Delete namespace (cascade deletes pods, services, etc.)
            self._delete_namespace(store.namespace)
            
            # Mark as deleted in database
            self.db.update_store_status(store_id, StoreStatus.DELETED)
            logger.info(f"Store {store_id} deleted successfully")
            
        except Exception as e:
            error_msg = f"Deletion error: {str(e)[:200]}"
            logger.error(error_msg)
            self.db.update_store_status(
                store_id,
                StoreStatus.FAILED,
                error_message=error_msg,
            )
            raise
    
    def _delete_namespace(self, namespace: str) -> None:
        """
        Delete a Kubernetes namespace (cascade cleanup).
        
        Args:
            namespace: Namespace to delete
        """
        import subprocess
        
        cmd = ["kubectl", "delete", "namespace", namespace, "--ignore-not-found"]
        logger.info(f"Deleting namespace {namespace}...")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if result.returncode != 0:
                logger.warning(f"Namespace deletion warning: {result.stderr}")
            else:
                logger.info(f"Namespace {namespace} deleted")
        except subprocess.TimeoutExpired:
            logger.warning(f"Namespace deletion timeout for {namespace}")
