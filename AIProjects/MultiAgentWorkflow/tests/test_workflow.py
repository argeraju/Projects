from langchain_core.messages import HumanMessage

from app.models import (
    AnalysisOutput,
    ClaimReview,
    ResearchFact,
    ResearchOutput,
    ReviewOutput,
)
from app.workflow import build_workflow
from app.config import Settings
from app.workflow import _create_chat_model

SOURCE = "Northwind opened a solar-powered warehouse in May 2025."


class FakeStructuredModel:
    def __init__(self, schema, calls):
        self.schema = schema
        self.calls = calls

    def invoke(self, messages):
        self.calls.append((self.schema, messages))
        if self.schema is ResearchOutput:
            return ResearchOutput(
                facts=[
                    ResearchFact(
                        fact="Northwind opened a solar-powered warehouse in May 2025.",
                        evidence="Northwind opened a solar-powered warehouse in May 2025.",
                    )
                ]
            )
        if self.schema is AnalysisOutput:
            return AnalysisOutput(
                overview="Northwind opened a solar-powered warehouse in May 2025.",
                themes=["Warehouse opening", "Solar power"],
                key_findings=["The warehouse opened in May 2025."],
            )
        return ReviewOutput(
            checks=[
                ClaimReview(
                    claim="The warehouse opened in May 2025.",
                    is_supported=True,
                    evidence="Northwind opened a solar-powered warehouse in May 2025.",
                    reason="The source states the opening date.",
                ),
                ClaimReview(
                    claim="The warehouse employs 500 people.",
                    is_supported=False,
                    evidence="",
                    reason="No staffing number appears in the source.",
                ),
            ]
        )


class FakeChatModel:
    def __init__(self):
        self.calls = []

    def with_structured_output(self, schema, method=None):
        assert method == "function_calling"
        return FakeStructuredModel(schema, self.calls)


def test_workflow_runs_three_structured_agents_in_order_and_shares_state():
    model = FakeChatModel()

    result = build_workflow(model).invoke(
        {"source_text": SOURCE, "research": None, "analysis": None, "review": None}
    )

    assert [call[0] for call in model.calls] == [
        ResearchOutput,
        AnalysisOutput,
        ReviewOutput,
    ]
    assert result["research"].facts[0].evidence in SOURCE
    assert result["analysis"].key_findings == ["The warehouse opened in May 2025."]
    assert result["review"].unsupported_claims == ["The warehouse employs 500 people."]
    for _, messages in model.calls:
        assert any(isinstance(message, HumanMessage) and SOURCE in message.content for message in messages)


def test_chat_model_uses_groq_settings(monkeypatch):
    settings = Settings(
        groq_api_key="test-key",
        groq_api_base_url="https://api.groq.com/openai/v1",
        groq_model="openai/gpt-oss-120b",
    )
    client_options = {}
    client_marker = object()

    def create_client(**kwargs):
        client_options.update(kwargs)
        return client_marker

    monkeypatch.setattr("langchain_openai.ChatOpenAI", create_client)

    assert _create_chat_model(settings) is client_marker
    assert client_options == {
        "model": "openai/gpt-oss-120b",
        "base_url": "https://api.groq.com/openai/v1",
        "api_key": "test-key",
        "temperature": 0,
    }
