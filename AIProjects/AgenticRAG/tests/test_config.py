from pathlib import Path

import pytest

from app import config
from app.config import AzureConfigurationError, GroqConfigurationError, Settings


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
        groq_api_key="test-key",
        groq_api_base_url="https://api.groq.com/openai/v1",
        groq_model="openai/gpt-oss-120b",
        azure_endpoint=None,
        azure_api_key=None,
        azure_api_version="2024-10-21",
        embedding_deployment=None,
    )

    with pytest.raises(AzureConfigurationError, match="AZURE_OPENAI_ENDPOINT"):
        settings.require_embedding_configuration()


def test_settings_read_groq_environment(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")

    settings = Settings.from_env()

    settings.require_groq_configuration()
    assert settings.groq_api_base_url == "https://api.groq.com/openai/v1"


def test_groq_configuration_requires_api_key():
    settings = Settings(
        data_dir=Path("."),
        chunk_size=1000,
        chunk_overlap=100,
        retrieval_k=4,
        groq_api_key=None,
        groq_api_base_url="https://api.groq.com/openai/v1",
        groq_model="openai/gpt-oss-120b",
        azure_endpoint=None,
        azure_api_key=None,
        azure_api_version="2024-10-21",
        embedding_deployment=None,
    )

    with pytest.raises(GroqConfigurationError, match="GROQ_API_KEY"):
        settings.require_groq_configuration()


def test_environment_prefers_env_dev(tmp_path, monkeypatch):
    (tmp_path / ".env.dev").write_text("GROQ_API_KEY=dev-key\n", encoding="utf-8")
    (tmp_path / ".env").write_text("GROQ_API_KEY=regular-key\n", encoding="utf-8")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    config._load_environment(tmp_path)

    assert config.os.environ["GROQ_API_KEY"] == "dev-key"
