import pytest

from app.config import AzureConfigurationError, Settings


def test_settings_read_azure_environment(monkeypatch):
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.openai.azure.com/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "chat-deployment")

    settings = Settings.from_env()

    settings.require_azure_configuration()
    assert settings.azure_api_version == "2024-10-21"


def test_missing_azure_settings_are_reported():
    settings = Settings(
        azure_endpoint=None,
        azure_api_key=None,
        chat_deployment=None,
        azure_api_version="2024-10-21",
    )

    with pytest.raises(AzureConfigurationError, match="AZURE_OPENAI_ENDPOINT"):
        settings.require_azure_configuration()
