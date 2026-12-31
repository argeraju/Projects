from app import config


def test_environment_prefers_env_dev(tmp_path, monkeypatch):
    (tmp_path / ".env.dev").write_text("GROQ_API_KEY=dev-key\n", encoding="utf-8")
    (tmp_path / ".env").write_text("GROQ_API_KEY=regular-key\n", encoding="utf-8")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    config._load_environment(tmp_path)

    assert config.os.environ["GROQ_API_KEY"] == "dev-key"
