"""Private HTTP bridge to the existing embedded ChromaDB collection.

Run with: python -m uvicorn src.rag.chroma_adapter:app --host 127.0.0.1 --port 8091
"""
import hmac
import os

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from src.rag.vector_store import add_documents, search_documents

TOKEN = os.getenv("ATLASGPT_INTERNAL_TOKEN", "")
if not TOKEN:
    raise RuntimeError("ATLASGPT_INTERNAL_TOKEN must be configured for the Chroma adapter.")

app = FastAPI(title="AtlasGPT private Chroma adapter", docs_url=None, redoc_url=None)


def authorize(value: str | None) -> None:
    if not value or not hmac.compare_digest(value, TOKEN):
        raise HTTPException(status_code=401, detail="Unauthorized internal service request")


class Chunk(BaseModel):
    text: str
    page: int | None = None


class UpsertRequest(BaseModel):
    chunks: list[Chunk]
    embeddings: list[list[float]]
    source: str
    user_id: int = Field(gt=0)


class SearchRequest(BaseModel):
    embedding: list[float]
    user_id: int = Field(gt=0)
    n_results: int = Field(default=3, gt=0, le=20)
    source: list[str] = []


@app.get("/health")
def health():
    return {"status": "ok", "storage": "existing-chromadb"}


@app.post("/internal/chroma/upsert")
def upsert(request: UpsertRequest, x_atlas_internal_token: str | None = Header(default=None)):
    authorize(x_atlas_internal_token)
    if len(request.chunks) != len(request.embeddings):
        raise HTTPException(status_code=400, detail="Each chunk must have one embedding.")
    add_documents(
        [chunk.text for chunk in request.chunks],
        request.embeddings,
        request.source,
        request.user_id,
        page_numbers=[chunk.page for chunk in request.chunks]
        if any(chunk.page is not None for chunk in request.chunks) else None,
    )
    return {"stored": len(request.chunks)}


@app.post("/internal/chroma/search")
def search(request: SearchRequest, x_atlas_internal_token: str | None = Header(default=None)):
    authorize(x_atlas_internal_token)
    return search_documents(
        request.embedding,
        user_id=request.user_id,
        n_results=request.n_results,
        source=request.source or None,
    )
