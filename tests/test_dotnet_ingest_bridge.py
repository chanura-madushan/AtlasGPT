from unittest.mock import Mock, patch

import pytest
import requests

from src.rag.ingest import ingest_document


def test_ingest_document_delegates_to_dotnet(monkeypatch, tmp_path):
    monkeypatch.setenv("ATLASGPT_INTERNAL_TOKEN", "test-secret")
    path = tmp_path / "notes.txt"
    path.write_text("RAG pipeline test", encoding="utf-8")
    response = Mock()
    response.json.return_value = {"chunks": 4}
    response.raise_for_status.return_value = None

    with patch("src.rag.ingest.requests.post", return_value=response) as post:
        assert ingest_document(str(path), user_id=42) == 4

    args, kwargs = post.call_args
    assert args[0].endswith("/ingest")
    assert kwargs["json"] == {"filePath": str(path.resolve()), "userId": 42}
    assert kwargs["headers"]["X-Atlas-Internal-Token"] == "test-secret"


def test_ingest_rejects_invalid_user_id(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("content", encoding="utf-8")
    with pytest.raises(ValueError, match="user_id must be greater than zero"):
        ingest_document(str(path), user_id=0)


def test_ingest_requires_internal_token(monkeypatch, tmp_path):
    monkeypatch.delenv("ATLASGPT_INTERNAL_TOKEN", raising=False)
    path = tmp_path / "notes.txt"
    path.write_text("content", encoding="utf-8")
    with pytest.raises(RuntimeError, match="ATLASGPT_INTERNAL_TOKEN"):
        ingest_document(str(path), user_id=1)


def test_ingest_reports_dotnet_unavailable(monkeypatch, tmp_path):
    monkeypatch.setenv("ATLASGPT_INTERNAL_TOKEN", "test-secret")
    path = tmp_path / "notes.txt"
    path.write_text("content", encoding="utf-8")
    with patch("src.rag.ingest.requests.post", side_effect=requests.ConnectionError):
        with pytest.raises(RuntimeError, match=".NET RAG service is unavailable"):
            ingest_document(str(path), user_id=1)
