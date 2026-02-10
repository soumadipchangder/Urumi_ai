"""FastAPI endpoints for store provisioning."""
import logging
from typing import List, Optional
from pydantic import BaseModel

from fastapi import APIRouter, HTTPException, status, Depends

from ..services.store_service import StoreService
from ..db.models import StoreStatus

logger = logging.getLogger(__name__)

# Pydantic models for request/response
class CreateStoreRequest(BaseModel):
    """Request to create a new store."""
    store_id: str
    engine: str = "woocommerce"


class StoreResponse(BaseModel):
    """Store response in API."""
    store_id: str
    engine: str
    status: str
    namespace: str
    url: str
    created_at: str
    updated_at: str
    error_message: Optional[str] = None


# Global store service reference (set by main.py after startup)
_store_service: Optional[StoreService] = None


def set_store_service(service: StoreService) -> None:
    """Set the global store service (called from main.py on startup)."""
    global _store_service
    _store_service = service


def get_store_service() -> StoreService:
    """Dependency function to get store service."""
    if _store_service is None:
        raise RuntimeError("Store service not initialized")
    return _store_service


def create_stores_router() -> APIRouter:
    """
    Create the stores API router.
    
    Returns:
        APIRouter with all store endpoints
    """
    router = APIRouter(prefix="/stores", tags=["stores"])
    
    @router.post("", response_model=StoreResponse, status_code=status.HTTP_201_CREATED)
    async def create_store(
        req: CreateStoreRequest,
        service: StoreService = Depends(get_store_service)
    ):
        """
        Create a new store.
        
        Returns immediately with Provisioning status.
        Actual provisioning happens asynchronously.
        """
        try:
            logger.info(f"POST /stores - Creating store {req.store_id}")
            
            # Validate store_id
            if not req.store_id or len(req.store_id) < 3:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="store_id must be at least 3 characters",
                )
            
            # Create store (returns immediately with Provisioning status)
            store = service.create_store(
                store_id=req.store_id.lower(),
                engine=req.engine,
            )
            
            return StoreResponse(**store.to_dict())
            
        except ValueError as e:
            logger.error(f"Validation error: {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e),
            )
        except Exception as e:
            logger.error(f"Unexpected error creating store: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create store",
            )
    
    @router.get("", response_model=List[StoreResponse])
    async def list_stores(
        status_filter: Optional[str] = None,
        service: StoreService = Depends(get_store_service)
    ):
        """
        List all stores with optional status filter.
        """
        try:
            filter_status = None
            if status_filter:
                try:
                    filter_status = StoreStatus(status_filter)
                except ValueError:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Invalid status: {status_filter}",
                    )
            
            logger.info(f"GET /stores - Listing stores (filter: {filter_status})")
            stores = service.list_stores(filter_status=filter_status)
            
            return [StoreResponse(**store.to_dict()) for store in stores]
            
        except Exception as e:
            logger.error(f"Error listing stores: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to list stores",
            )
    
    @router.get("/{store_id}", response_model=StoreResponse)
    async def get_store(
        store_id: str,
        service: StoreService = Depends(get_store_service)
    ):
        """
        Get detailed status for a specific store.
        """
        try:
            logger.info(f"GET /stores/{store_id}")
            store = service.get_store(store_id)
            
            if not store:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Store {store_id} not found",
                )
            
            return StoreResponse(**store.to_dict())
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error getting store {store_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to get store",
            )
    
    @router.delete("/{store_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete_store(
        store_id: str,
        service: StoreService = Depends(get_store_service)
    ):
        """
        Delete a store completely.
        """
        try:
            logger.info(f"DELETE /stores/{store_id}")
            service.delete_store(store_id)
            return None  # 204 No Content
            
        except ValueError as e:
            logger.error(f"Not found: {e}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(e),
            )
        except Exception as e:
            logger.error(f"Error deleting store {store_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to delete store",
            )
    
    return router
