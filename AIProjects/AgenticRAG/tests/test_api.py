import threading
from pathlib import Path

from fastapi.testclient import TestClient

import app.api as api
from app.config import Settings

client = TestClient(api.app)


def test_upload_saves_document_with_generated_filename(monkeypatch, tmp_path):
    settings = Settings(
        data_dir=tmp_path,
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
    monkeypatch.setattr(api.Settings, "from_env", lambda: settings)
    ingestion_threads = []

    def fake_ingest(file_path: Path, filename: str, document_id: str, _settings: Settings):
        assert file_path.parent == settings.upload_dir
        assert file_path.name == f"{document_id}.pdf"
        assert filename == "../policy.pdf"
        assert file_path.read_bytes() == b"PDF bytes"
        ingestion_threads.append(threading.get_ident())
        return 3

    monkeypatch.setattr(api, "ingest_document", fake_ingest)
    original_run_in_threadpool = api.run_in_threadpool
    request_threads = []

    async def tracked_run_in_threadpool(function, *args):
        request_threads.append(threading.get_ident())
        return await original_run_in_threadpool(function, *args)

    monkeypatch.setattr(api, "run_in_threadpool", tracked_run_in_threadpool)

    response = client.post(
        "/documents",
        files={"file": ("../policy.pdf", b"PDF bytes", "application/pdf")},
    )

    assert response.status_code == 200
    assert response.json()["filename"] == "../policy.pdf"
    assert response.json()["chunks_indexed"] == 3
    assert ingestion_threads[0] != request_threads[0]


def test_upload_rejects_unsupported_file_type():
    response = client.post(
        "/documents",
        files={"file": ("notes.txt", b"plain text", "text/plain")},
    )

    assert response.status_code == 415


def test_upload_returns_bad_request_for_invalid_settings(monkeypatch):
    def invalid_settings():
        raise ValueError("RAG_CHUNK_SIZE must be greater than zero.")

    monkeypatch.setattr(api.Settings, "from_env", invalid_settings)

    response = client.post(
        "/documents",
        files={"file": ("policy.pdf", b"PDF bytes", "application/pdf")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "RAG_CHUNK_SIZE must be greater than zero."


def test_ask_endpoint_returns_answer_sources_and_contexts(monkeypatch):
    expected = {
        "question": "What is the policy?",
        "answer": "It is valid for two years [1].",
        "sources": [{"reference": 1, "document": "policy.pdf", "page": 1}],
        "contexts": ["The policy is valid for two years."],
    }
    monkeypatch.setattr(
        api,
        "answer_question",
        lambda question, _settings: {**expected, "question": question},
    )

    response = client.post("/ask", json={"question": "What is the policy?"})

    assert response.status_code == 200
    assert response.json() == expected
