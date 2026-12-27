"""Python compatibility facade; document processing now runs in the .NET RAG service."""
import os
import requests


def ingest_document(file_path: str, user_id: int) -> int:
    if user_id <= 0:
        raise ValueError("user_id must be greater than zero.")
    base = os.getenv("ATLASGPT_DOTNET_RAG_URL", "http://127.0.0.1:8090").rstrip("/")
    token = os.getenv("ATLASGPT_INTERNAL_TOKEN", "")
    if not token:
        raise RuntimeError("ATLASGPT_INTERNAL_TOKEN must be configured.")
    try:
        response = requests.post(
            f"{base}/ingest",
            json={"filePath": os.path.abspath(file_path), "userId": user_id},
            headers={"X-Atlas-Internal-Token": token},
            timeout=(5, 900),
        )
        response.raise_for_status()
        return int(response.json()["chunks"])
    except requests.RequestException as exc:
        raise RuntimeError(
            "The .NET RAG service is unavailable or rejected ingestion. "
            "Start rag-dotnet and the Chroma adapter, then retry."
        ) from exc
