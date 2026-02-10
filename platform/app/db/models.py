"""Database models for store provisioning."""
from datetime import datetime
from typing import Optional
from enum import Enum


class StoreStatus(str, Enum):
    """Store provisioning status."""
    PROVISIONING = "Provisioning"
    READY = "Ready"
    FAILED = "Failed"
    DELETED = "Deleted"


class Store:
    """In-memory representation of a store."""
    
    def __init__(
        self,
        store_id: str,
        engine: str,
        status: StoreStatus = StoreStatus.PROVISIONING,
        namespace: Optional[str] = None,
        url: Optional[str] = None,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None,
        error_message: Optional[str] = None,
    ):
        self.store_id = store_id
        self.engine = engine
        self.status = status
        self.namespace = namespace or f"store-{store_id}"
        self.url = url or f"http://{store_id}.localhost"
        self.created_at = created_at or datetime.utcnow()
        self.updated_at = updated_at or datetime.utcnow()
        self.error_message = error_message

    def to_dict(self) -> dict:
        """Convert to dictionary for API responses."""
        return {
            "store_id": self.store_id,
            "engine": self.engine,
            "status": self.status.value,
            "namespace": self.namespace,
            "url": self.url,
            "created_at": self.created_at.isoformat() + "Z",
            "updated_at": self.updated_at.isoformat() + "Z",
            "error_message": self.error_message,
        }

    @staticmethod
    def from_dict(data: dict) -> "Store":
        """Create Store from dictionary (e.g., from database)."""
        return Store(
            store_id=data["store_id"],
            engine=data["engine"],
            status=StoreStatus(data.get("status", StoreStatus.PROVISIONING)),
            namespace=data.get("namespace"),
            url=data.get("url"),
            created_at=datetime.fromisoformat(data["created_at"].replace("Z", "+00:00")) if data.get("created_at") else None,
            updated_at=datetime.fromisoformat(data["updated_at"].replace("Z", "+00:00")) if data.get("updated_at") else None,
            error_message=data.get("error_message"),
        )
