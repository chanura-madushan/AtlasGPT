# .NET RAG engine

AtlasGPT keeps its existing Python FastAPI application, conversation engine, Telegram bot, job queue, and ChromaDB persistent data. Document ingestion and query retrieval are delegated to a local .NET 8 service.

## Responsibilities

- .NET service (rag-dotnet/): PDF/TXT/DOCX text extraction, chunking, calls to Ollama's embedding endpoint, and retrieval orchestration.
- Python Chroma adapter (src/rag/chroma_adapter.py): the only component that opens the existing embedded ChromaDB PersistentClient and performs upsert/query operations.
- Python facades (src/rag/ingest.py, src/rag/retriever.py): preserve the existing call signatures used by FastAPI, the worker, and the conversation engine.

The adapter uses the existing data/chroma directory and atlasgpt_documents collection. Do not delete or recreate that directory when upgrading.

## Local requirements

- .NET 8 SDK
- Existing Python requirements
- Ollama running with the configured embedding model
- All services running on the same machine and able to access the same project files

## Start-up

Set the same long random ATLASGPT_INTERNAL_TOKEN in the environment for the Python API/worker, Chroma adapter, and .NET process. Keep the token private. The two internal services bind to loopback only.

Start four processes from the repository root:

1. Chroma adapter: python -m uvicorn src.rag.chroma_adapter:app --host 127.0.0.1 --port 8091
2. .NET engine: dotnet run --project rag-dotnet/AtlasRag.csproj
3. FastAPI: python -m uvicorn src.api.main:app --reload
4. Ingestion worker (needed for queued uploads): python -m src.workers.ingestion_worker

For synchronous uploads and chat retrieval, processes 1–3 are required. Process 4 is additionally required for /documents/upload-async.

## Verification

- dotnet build rag-dotnet/AtlasRag.csproj
- python -m pytest -q
- Verify the adapter health endpoint at http://127.0.0.1:8091/health.
- Verify the .NET health endpoint at http://127.0.0.1:8090/health with the X-Atlas-Internal-Token header.
- Upload a small TXT, PDF, and DOCX document through the existing API. Confirm page citations are preserved for PDF.
- Ask a question whose answer is present in the uploaded document. Confirm a relevant source is returned in the answer.
- Upload two documents under separate test users and verify one user cannot retrieve the other user's chunks.
- Re-upload the same filename only after deleting it using the existing document delete endpoint. Confirm the original Chroma collection remains readable.

## Operational notes

- This is a same-host design: the .NET process receives an absolute upload path, so it must share the Python application's filesystem.
- The Chroma adapter must remain private. Do not bind it to a public interface or expose its routes through a public reverse proxy.
- The Python Chroma dependency remains installed because it owns the existing persistent store.
- This migration does not convert authentication, accounts, chat generation, API routes, Telegram, or job management to .NET.
- The migration branch requires a full local build and integration test before it is merged. A successful Python test suite alone does not prove that the .NET pipeline works.
