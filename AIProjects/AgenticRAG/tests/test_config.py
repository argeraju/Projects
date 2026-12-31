from pathlib import Path

import pytest

from app.config import AzureConfigurationError, Settings


def test_settings_validate_chunking_configuration(monkeypatch, tmp_path):
    monkeypatch.setenv("RAG_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("RAG_CHUNK_SIZE", "200")
    monkeypatch.setenv("RAG_CHUNK_OVERLAP", "200")

    with pytest.raises(ValueError, match="smaller than"):
        Settings.from_env()


def test_azure_configuration_lists_missing_values():
    settings = Settings(
        data_dir=Path("."),
        chunk_size=1000,
        chunk_overlap=100,
        retrieval_k=4,
        azure_endpoint=None,
        azure_api_key=None,
        azure_api_version="2024-10-21",
        chat_deployment=None,
        embedding_deployment=None,
    )

    with pytest.raises(AzureConfigurationError, match="AZURE_OPENAI_ENDPOINT"):
        settings.require_azure_configuration()
