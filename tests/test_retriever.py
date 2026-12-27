from unittest.mock import Mock, patch

import pytest
import requests

from src.rag.retriever import retrieve_context


def test_retrieve_context_rejects_blank_question():
    with pytest.raises(ValueError, match="question cannot be blank"):
        retrieve_context("   ", user_id=1)


def test_retrieve_context_rejects_invalid_user_id():
    with pytest.raises(ValueError, match="user_id must be greater than zero"):
        retrieve_context("What is AI?", user_id=0)


def test_retrieve_context_rejects_invalid_n_results():
    with pytest.raises(ValueError, match="n_results must be greater than zero"):
        retrieve_context("What is AI?", user_id=1, n_results=0)


@patch("src.rag.retriever.requests.post")
def test_retrieve_context_calls_dotnet_engine(mock_post, monkeypatch):
    monkeypatch.setenv("ATLASGPT_INTERNAL_TOKEN", "test-secret")
    response = Mock()
    response.json.return_value = [{"text": "AI content", "source": "ai.txt", "distance": 0.2}]
    response.raise_for_status.return_value = None
    mock_post.return_value = response

    result = retrieve_context("What is AI?", user_id=123, n_results=3, source=["ai.txt"])

    assert result == [{"text": "AI content", "source": "ai.txt", "distance": 0.2}]
    args, kwargs = mock_post.call_args
    assert args[0].endswith("/retrieve")
    assert kwargs["json"] == {
        "question": "What is AI?",
        "userId": 123,
        "nResults": 3,
        "source": ["ai.txt"],
    }
    assert kwargs["headers"]["X-Atlas-Internal-Token"] == "test-secret"


def test_retrieve_context_reports_dotnet_unavailable(monkeypatch):
    monkeypatch.setenv("ATLASGPT_INTERNAL_TOKEN", "test-secret")
    with patch("src.rag.retriever.requests.post", side_effect=requests.ConnectionError):
        with pytest.raises(RuntimeError, match=".NET RAG service is unavailable"):
            retrieve_context("What is AI?", user_id=1)
