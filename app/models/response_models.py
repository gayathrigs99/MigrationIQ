from pydantic import BaseModel
from pathlib import Path


class GenerateResponse(BaseModel):
    status: str
    message: str


class IngestedChunks(BaseModel):
    ingested_chunks: int
    total_chunks: int


class KnowledgeStatusResponse(BaseModel):
    chunks: int
    persist_directory: Path


