from fastapi.testclient import TestClient

from app import api
from app.models import CodeFinding, ReviewReport

client = TestClient(api.app)


def _report() -> ReviewReport:
    return ReviewReport(
        summary="A possible input-validation issue was found.",
        findings=[
            CodeFinding(
                category="security",
                severity="medium",
                confidence="low",
                file_name="model.py",
                line_number=2,
                explanation="The input is not validated before use.",
                suggested_improvement="Validate the value before using it.",
            )
        ],
        suggested_tests=["Test an empty input."],
    )


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_review_returns_structured_report_and_markdown(monkeypatch):
    monkeypatch.setattr(api.Settings, "from_env", lambda: object())
    monkeypatch.setattr(api, "review_code", lambda *_: _report())

    response = client.post(
        "/review",
        files={"file": ("src\\model.py", b"def value():\n    return input()\n")},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["report"]["findings"][0]["file_name"] == "model.py"
    assert result["report"]["findings"][0]["confidence"] == "low"
    assert "## Suggested Unit Tests" in result["markdown"]
    assert "model.py:2" in result["markdown"]


def test_review_accepts_csharp_files(monkeypatch):
    monkeypatch.setattr(api.Settings, "from_env", lambda: object())
    received_filenames = []

    def fake_review(_source, filename, _settings):
        received_filenames.append(filename)
        return _report()

    monkeypatch.setattr(api, "review_code", fake_review)

    response = client.post(
        "/review",
        files={"file": ("Program.CS", b"class Program { }")},
    )

    assert response.status_code == 200
    assert received_filenames == ["Program.CS"]


def test_review_rejects_unsupported_file_type():
    response = client.post(
        "/review",
        files={"file": ("script.txt", b"source", "text/plain")},
    )

    assert response.status_code == 415


def test_review_rejects_empty_and_invalid_utf8_uploads():
    empty = client.post("/review", files={"file": ("main.py", b"")})
    invalid = client.post("/review", files={"file": ("main.cs", b"\xff")})

    assert empty.status_code == 400
    assert invalid.status_code == 422


def test_review_rejects_oversized_upload():
    response = client.post(
        "/review",
        files={"file": ("main.py", b"x" * (api.MAX_UPLOAD_BYTES + 1))},
    )

    assert response.status_code == 413


def test_review_rejects_source_over_character_limit():
    response = client.post(
        "/review",
        files={"file": ("main.py", b"x" * (api.MAX_SOURCE_CHARACTERS + 1))},
    )

    assert response.status_code == 413


def test_review_returns_service_unavailable_without_azure_configuration(monkeypatch):
    from app.config import AzureConfigurationError

    monkeypatch.setattr(api.Settings, "from_env", lambda: object())

    def missing_configuration(*_):
        raise AzureConfigurationError("Set the required Azure OpenAI settings.")

    monkeypatch.setattr(api, "review_code", missing_configuration)
    response = client.post("/review", files={"file": ("main.py", b"print('safe')")})

    assert response.status_code == 503
    assert "Azure OpenAI settings" in response.json()["detail"]
