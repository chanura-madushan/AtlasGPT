"""Python compatibility facade; query embedding and retrieval run in .NET."""
import os
import requests


def retrieve_context(
    question: str,
    user_id: int,
    n_results: int = 3,
    source: str | list[str] | None = None,
) -> list[dict]:
    if not question.strip():
        raise ValueError("question cannot be blank.")
    if user_id <= 0:
        raise ValueError("user_id must be greater than zero.")
    if n_results <= 0:
        raise ValueError("n_results must be greater than zero.")
    base = os.getenv("ATLASGPT_DOTNET_RAG_URL", "http://127.0.0.1:8090").rstrip("/")
    token = os.getenv("ATLASGPT_INTERNAL_TOKEN", "")
    if not token:
        raise RuntimeError("ATLASGPT_INTERNAL_TOKEN must be configured.")
    sources = [source] if isinstance(source, str) else (source or [])
    try:
        response = requests.post(
            f"{base}/retrieve",
            json={"question": question, "userId": user_id, "nResults": n_results, "source": sources},
            headers={"X-Atlas-Internal-Token": token},
            timeout=(5, 120),
        )
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        raise RuntimeError(
            "The .NET RAG service is unavailable or retrieval failed. "
            "Start rag-dotnet and the Chroma adapter, then retry."
        ) from exc
