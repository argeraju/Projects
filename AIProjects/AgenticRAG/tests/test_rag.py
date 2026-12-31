import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config import Settings
from app.rag import NO_ANSWER, answer_question


def settings() -> Settings:
    return Settings(
        data_dir=Path("."),
        chunk_size=1000,
        chunk_overlap=100,
        retrieval_k=4,
        groq_api_key="test-key",
        groq_api_base_url="https://api.groq.com/openai/v1",
        groq_model="openai/gpt-oss-120b",
        azure_endpoint=None,
        azure_api_key=None,
        azure_api_version="2024-10-21",
        embedding_deployment=None,
    )


def test_chat_model_uses_groq_configuration(monkeypatch):
    import app.rag

    client_options = {}
    client_marker = object()

    def create_client(**kwargs):
        client_options.update(kwargs)
        return client_marker

    monkeypatch.setitem(
        sys.modules,
        "langchain_openai",
        SimpleNamespace(ChatOpenAI=create_client),
    )

    assert app.rag.get_chat_model(settings()) is client_marker
    assert client_options == {
        "model": "openai/gpt-oss-120b",
        "base_url": "https://api.groq.com/openai/v1",
        "api_key": "test-key",
        "temperature": 0,
    }


def test_returns_abstention_when_no_documents_are_retrieved(monkeypatch):
    import app.rag

    monkeypatch.setattr(
        app.rag,
        "get_vector_store",
        lambda _: SimpleNamespace(similarity_search=lambda *_args, **_kwargs: []),
    )

    result = answer_question("What is in the documents?", settings())

    assert result["answer"] == NO_ANSWER
    assert result["sources"] == []
    assert result["contexts"] == []


def test_returns_source_references_and_increases_pdf_page_number(monkeypatch):
    import app.rag

    document = SimpleNamespace(
        metadata={"source": "guide.pdf", "page": 1},
        page_content="The policy is valid for two years.",
    )
    monkeypatch.setattr(
        app.rag,
        "get_vector_store",
        lambda _: SimpleNamespace(similarity_search=lambda *_args, **_kwargs: [document]),
    )

    class FakeModel:
        def invoke(self, prompt):
            assert "[1] guide.pdf, page 2" in prompt
            return SimpleNamespace(content="The policy lasts two years [1].")

    monkeypatch.setattr(app.rag, "get_chat_model", lambda _: FakeModel())

    result = answer_question("How long is the policy?", settings())

    assert result["sources"] == [
        {"reference": 1, "document": "guide.pdf", "page": 2}
    ]
    assert result["contexts"] == ["The policy is valid for two years."]
    assert "[1]" in result["answer"]


def test_rejects_evaluation_without_retrieved_context():
    from app.evaluation import evaluate_answer

    with pytest.raises(ValueError, match="context"):
        evaluate_answer("question", "answer", [], "reference", settings())
