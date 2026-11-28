"""HTTP routes for migration and knowledge-base operations."""

import logging
from time import perf_counter
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request

from agent.graph import run_migration
from models.response_models import IngestedChunks, KnowledgeStatusResponse
from schemas.migration import KnowledgeReference, MigrationRequest, MigrationResult

logger = logging.getLogger(__name__)

migration_router = APIRouter(prefix="/v1")


@migration_router.post(
    "/db/migration",
    responses={500: {"description": "Migration workflow failed."}},
)
def migrate_db(request: Request, payload: MigrationRequest) -> MigrationResult:
    started = perf_counter()
    logger.info("POST /v1/db/migration started: sql_length=%d", len(payload.sql))
    try:
        result = run_migration(request.app.state.migration_graph, payload.sql)
        logger.info(
            "POST /v1/db/migration completed: status=%s attempts=%d elapsed_ms=%.1f",
            result.status,
            result.attempts,
            (perf_counter() - started) * 1000,
        )
        return result
    except Exception:
        logger.exception("Migration workflow failed")
        raise HTTPException(
            status_code=500, detail="Migration workflow failed"
        ) 


@migration_router.get(
    "/knowledge/status",
    responses={500: {"description": "Knowledge status lookup failed."}},
)
def knowledge_status(request: Request) -> KnowledgeStatusResponse:
    try:
        settings = request.app.state.settings
        chunks = request.app.state.rag.collection_count()
        logger.info("GET /v1/knowledge/status completed: chunks=%d", chunks)
        return KnowledgeStatusResponse(
            chunks=chunks,
            persist_directory=settings.chroma_persist_directory,
        )
    except Exception as error:
        logger.exception("Knowledge status lookup failed")
        raise HTTPException(
            status_code=500, detail="Knowledge status lookup failed."
        ) from error


@migration_router.post(
    "/knowledge/ingest",
    responses={
        404: {"description": "Knowledge base directory not found."},
        500: {"description": "Knowledge ingestion failed."},
    },
)
def ingest(request: Request) -> IngestedChunks:
    directory = request.app.state.settings.knowledge_base_directory
    if not directory.is_dir():
        logger.warning("Knowledge ingestion rejected: directory does not exist at %s", directory)
        raise HTTPException(status_code=404, detail="Knowledge base directory not found.")
    try:
        started = perf_counter()
        logger.info("POST /v1/knowledge/ingest started")
        ingested = request.app.state.rag.ingest_directory(directory)
        total = request.app.state.rag.collection_count()
        logger.info(
            "POST /v1/knowledge/ingest completed: ingested=%d total=%d elapsed_ms=%.1f",
            ingested,
            total,
            (perf_counter() - started) * 1000,
        )
        return IngestedChunks(
            ingested_chunks=ingested,
            total_chunks=total,
        )
    except Exception as error:
        logger.exception("Knowledge ingestion failed")
        raise HTTPException(
            status_code=500, detail="Knowledge ingestion failed."
        ) from error


@migration_router.get(
    "/knowledge/search",
    responses={500: {"description": "Knowledge search failed."}},
)
def knowledge_search(
    request: Request,
    query: Annotated[str, Query(min_length=1, max_length=2_000)],
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[KnowledgeReference]:
    logger.info(
        "GET /v1/knowledge/search started: query_length=%d result_limit=%d",
        len(query),
        limit,
    )
    try:
        return request.app.state.rag.search(query, limit)
    except Exception as e:
        logger.exception("Knowledge search failed")
        raise HTTPException(
            status_code=500, detail=str(e)
        ) 
