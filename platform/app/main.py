"""Main FastAPI application for store provisioning platform."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from . import config
from .db.database import StoreDatabase
from .services.helm_service import HelmService
from .services.store_service import StoreService

logger = logging.getLogger(__name__)


# Global instances (initialized at startup)
db: StoreDatabase = None
helm_service: HelmService = None
store_service: StoreService = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage application startup and shutdown.
    
    Startup: Initialize services
    Shutdown: Cleanup
    """
    global db, helm_service, store_service
    
    logger.info("Starting store provisioning platform...")
    
    # Startup
    config.setup_logging()
    config.validate_config()
    
    # Initialize services
    db = StoreDatabase(db_path=config.DATABASE_PATH)
    helm_service = HelmService(
        helm_binary=config.HELM_BINARY,
        chart_path=config.HELM_CHART_PATH,
        timeout=config.HELM_TIMEOUT,
    )
    store_service = StoreService(
        db=db,
        helm_service=helm_service,
        values_dir=config.VALUES_DIR,
        environment=config.ENVIRONMENT,
    )
    
    logger.info(f"✓ Database initialized: {config.DATABASE_PATH}")
    logger.info(f"✓ Helm service ready (chart: {config.HELM_CHART_PATH})")
    logger.info(f"✓ Environment: {config.ENVIRONMENT}")
    logger.info("Store provisioning platform ready!")
    
    # Set the store service in the API routes
    from .api.stores import set_store_service
    set_store_service(store_service)
    
    yield
    
    # Shutdown
    logger.info("Shutting down store provisioning platform...")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Store Provisioning Platform API",
        description="Kubernetes-native ecommerce store provisioning via Helm",
        version="1.0.0",
        lifespan=lifespan,
    )
    
    # Include routers
    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        return {
            "status": "healthy",
            "version": "1.0.0",
            "environment": config.ENVIRONMENT,
        }
    
    @app.get("/")
    async def root():
        """Root endpoint."""
        return {
            "service": "Store Provisioning Platform",
            "version": "1.0.0",
            "docs": "/docs",
            "health": "/health",
            "stores_api": "/stores",
        }
    
    # Add stores API router
    from .api.stores import create_stores_router, set_store_service as set_stores_service
    
    app.include_router(create_stores_router())
    
    # Set the store service after lifespan startup
    original_lifespan = app.router.lifespan
    
    async def new_lifespan_wrapper(app: FastAPI):
        async with lifespan(app) as app_context:
            # After startup, set the store service in the router
            set_stores_service(store_service)
            yield
    
    app.router.lifespan_context = lifespan
    
    # Global exception handler
    @app.exception_handler(Exception)
    async def global_exception_handler(request, exc):
        logger.error(f"Unhandled exception: {exc}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )
    
    return app


# Create app instance for uvicorn
app = create_app()


if __name__ == "__main__":
    import uvicorn
    
    config.setup_logging()
    logger.info(f"Starting API server on {config.API_HOST}:{config.API_PORT}")
    
    uvicorn.run(
        "app.main:app",
        host=config.API_HOST,
        port=config.API_PORT,
        reload=config.API_RELOAD,
        log_level=config.LOG_LEVEL.lower(),
    )
