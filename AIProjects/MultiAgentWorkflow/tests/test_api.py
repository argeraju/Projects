from fastapi.testclient import TestClient

from app import api
from app.config import AzureConfigurationError
from app.models import (
    AnalysisOutput,
    AnalysisRun,
    ClaimReview,
    ResearchFact,
    ResearchOutput,
    ReviewOutput,
)


def _analysis_run() -> AnalysisRun:
    return AnalysisRun(
        research=ResearchOutput(
            facts=[ResearchFact(fact="A fact.", evidence="A fact.")]
        ),
        analysis=AnalysisOutput(
            overview="A summary.",
            themes=["A theme"],
            key_findings=["A finding."],
        ),
        review=ReviewOutput(
            checks=[
                ClaimReview(
                    claim="A finding.",
                    is_supported=True,
                    evidence="A fact.",
                    reason="The source states this.",
                )
            ]
        ),
    )


def test_analyze_endpoint_returns_all_agent_results(monkeypatch):
    monkeypatch.setattr(api, "analyze_document", lambda text: _analysis_run())

    with TestClient(api.app) as client:
        response = client.post(
            "/analyze",
            files={"file": ("notes.txt", b"Source text.", "text/plain")},
        )

    assert response.status_code == 200
    assert set(response.json()) == {"research", "analysis", "review"}
    assert response.json()["review"]["checks"][0]["is_supported"] is True


def test_analyze_rejects_non_text_and_empty_documents():
    with TestClient(api.app) as client:
        unsupported = client.post(
            "/analyze",
            files={"file": ("notes.pdf", b"text", "application/pdf")},
        )
        empty = client.post(
            "/analyze",
            files={"file": ("notes.txt", b"", "text/plain")},
        )

    assert unsupported.status_code == 415
    assert empty.status_code == 400


def test_analyze_returns_service_unavailable_when_azure_is_not_configured(monkeypatch):
    def missing_configuration(_):
        raise AzureConfigurationError("Set the required Azure OpenAI settings.")

    monkeypatch.setattr(api, "analyze_document", missing_configuration)

    with TestClient(api.app) as client:
        response = client.post(
            "/analyze",
            files={"file": ("notes.txt", b"Source text.", "text/plain")},
        )

    assert response.status_code == 503
    assert "Azure OpenAI settings" in response.json()["detail"]
