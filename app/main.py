"""FastAPI application exposing migration and knowledge-base operations."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from core.config import get_settings
from core.container import create_migration_graph, create_rag_service
from models.response_models import GenerateResponse
from routes.migration_routes import migration_router
from constants.constants import SUCCESS

logger = logging.getLogger(__name__)

app_settings = get_settings()
logging.basicConfig(
    level=getattr(logging, app_settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """For handling application start-up and shutdown events"""
    logger.info("Starting the MigrationIQ API")
    logger.info(
        "ChromaDB persistence directory: %s", app_settings.chroma_persist_directory
    )
    logger.info("Knowledge base directory: %s", app_settings.knowledge_base_directory)
    try:
        rag = create_rag_service(app_settings)
        migration_graph = create_migration_graph(app_settings, rag_service=rag)
    except Exception:
        logger.exception("Application startup failed while building services")
        raise

    app.state.settings = app_settings
    app.state.rag = rag
    app.state.migration_graph = migration_graph
    logger.info(
        "API services ready; LangGraph flow: analyze -> retrieve -> convert -> validate -> report"
    )
    yield
    logger.info("Shutting down MigrationIQ API")


app = FastAPI(
    title="MigrationIQ API",
    description="Oracle to PostgreSQL migration assistant and knowledge-base API.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(migration_router)


@app.get("/health", tags=["system"])
def health_check():
    logger.debug("GET /health")
    return GenerateResponse(message="Everything is good", status=SUCCESS)
