from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest

from app.config import Settings
from app.ingestion import DocumentProcessingError, load_and_split_document


def settings() -> Settings:
    return Settings(
        data_dir=Path("."),
        chunk_size=100,
        chunk_overlap=10,
        retrieval_k=4,
        groq_api_key="test-key",
        groq_api_base_url="https://api.groq.com/openai/v1",
        groq_model="openai/gpt-oss-120b",
        azure_endpoint=None,
        azure_api_key=None,
        azure_api_version="2024-10-21",
        embedding_deployment=None,
    )


def test_rejects_unsupported_document_before_loading(tmp_path):
    with pytest.raises(DocumentProcessingError, match="PDF and DOCX"):
        load_and_split_document(tmp_path / "notes.txt", "notes.txt", "id", settings())


def test_loads_pdf_and_preserves_source_metadata(monkeypatch, tmp_path):
    document = SimpleNamespace(
        page_content="Important text",
        metadata={"page": 0},
    )
    loaders = ModuleType("langchain_community.document_loaders")
    loaders.PyPDFLoader = lambda _: SimpleNamespace(load=lambda: [document])
    loaders.Docx2txtLoader = lambda _: SimpleNamespace(load=lambda: [document])
    community = ModuleType("langchain_community")
    community.__path__ = []
    splitter_module = ModuleType("langchain_text_splitters")

    class FakeSplitter:
        def __init__(self, chunk_size, chunk_overlap, add_start_index):
            assert chunk_size == 100
            assert chunk_overlap == 10
            assert add_start_index

        def split_documents(self, pages):
            return pages

    splitter_module.RecursiveCharacterTextSplitter = FakeSplitter
    monkeypatch.setitem(sys.modules, "langchain_community", community)
    monkeypatch.setitem(sys.modules, "langchain_community.document_loaders", loaders)
    monkeypatch.setitem(sys.modules, "langchain_text_splitters", splitter_module)

    chunks = load_and_split_document(
        tmp_path / "file.pdf",
        "source.pdf",
        "document-id",
        settings(),
    )

    assert chunks[0].metadata["source"] == "source.pdf"
    assert chunks[0].metadata["document_id"] == "document-id"
    assert chunks[0].metadata["page"] == 0
