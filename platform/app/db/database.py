"""SQLite persistence layer for store provisioning."""
import sqlite3
import logging
from pathlib import Path
from typing import List, Optional
from datetime import datetime

from .models import Store, StoreStatus

logger = logging.getLogger(__name__)


class StoreDatabase:
    """SQLite database for store provisioning state."""
    
    def __init__(self, db_path: str = "/tmp/platform_stores.db"):
        """Initialize database connection."""
        self.db_path = db_path
        self._init_db()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection with row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_db(self) -> None:
        """Initialize database schema."""
        conn = self._get_connection()
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS stores (
                    store_id TEXT PRIMARY KEY,
                    engine TEXT NOT NULL,
                    status TEXT NOT NULL,
                    namespace TEXT NOT NULL,
                    url TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    error_message TEXT
                )
            """)
            conn.commit()
            logger.info(f"Database initialized at {self.db_path}")
        finally:
            conn.close()
    
    def create_store(self, store: Store) -> None:
        """Create new store record."""
        conn = self._get_connection()
        try:
            conn.execute(
                """
                INSERT INTO stores 
                (store_id, engine, status, namespace, url, created_at, updated_at, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    store.store_id,
                    store.engine,
                    store.status.value,
                    store.namespace,
                    store.url,
                    store.created_at.isoformat(),
                    store.updated_at.isoformat(),
                    store.error_message,
                ),
            )
            conn.commit()
            logger.info(f"Store {store.store_id} created in database")
        finally:
            conn.close()
    
    def get_store(self, store_id: str) -> Optional[Store]:
        """Get store by ID."""
        conn = self._get_connection()
        try:
            row = conn.execute(
                "SELECT * FROM stores WHERE store_id = ?", 
                (store_id,)
            ).fetchone()
            if row:
                return Store.from_dict(dict(row))
            return None
        finally:
            conn.close()
    
    def list_stores(self) -> List[Store]:
        """List all stores."""
        conn = self._get_connection()
        try:
            rows = conn.execute("SELECT * FROM stores ORDER BY created_at DESC").fetchall()
            return [Store.from_dict(dict(row)) for row in rows]
        finally:
            conn.close()
    
    def update_store_status(
        self, 
        store_id: str, 
        status: StoreStatus, 
        error_message: Optional[str] = None
    ) -> None:
        """Update store status and error message."""
        conn = self._get_connection()
        try:
            conn.execute(
                """
                UPDATE stores 
                SET status = ?, error_message = ?, updated_at = ?
                WHERE store_id = ?
                """,
                (
                    status.value,
                    error_message,
                    datetime.utcnow().isoformat(),
                    store_id,
                ),
            )
            conn.commit()
            logger.info(f"Store {store_id} status updated to {status.value}")
        finally:
            conn.close()
    
    def delete_store(self, store_id: str) -> None:
        """Delete store record."""
        conn = self._get_connection()
        try:
            conn.execute("DELETE FROM stores WHERE store_id = ?", (store_id,))
            conn.commit()
            logger.info(f"Store {store_id} deleted from database")
        finally:
            conn.close()
