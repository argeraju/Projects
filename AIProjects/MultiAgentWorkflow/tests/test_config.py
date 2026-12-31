import pytest

from app import config
from app.config import GroqConfigurationError, Settings


def test_settings_read_groq_environment(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")

    settings = Settings.from_env()

    settings.require_groq_configuration()
    assert settings.groq_api_base_url == "https://api.groq.com/openai/v1"


def test_missing_groq_settings_are_reported():
    settings = Settings(
        groq_api_key=None,
        groq_api_base_url="https://api.groq.com/openai/v1",
        groq_model="openai/gpt-oss-120b",
    )

    with pytest.raises(GroqConfigurationError, match="GROQ_API_KEY"):
        settings.require_groq_configuration()


def test_environment_prefers_env_dev(tmp_path, monkeypatch):
    (tmp_path / ".env.dev").write_text("GROQ_API_KEY=dev-key\n", encoding="utf-8")
    (tmp_path / ".env").write_text("GROQ_API_KEY=regular-key\n", encoding="utf-8")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    config._load_environment(tmp_path)

    assert config.os.environ["GROQ_API_KEY"] == "dev-key"
