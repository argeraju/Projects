from langchain_core.messages import HumanMessage

from app.models import (
    AnalysisOutput,
    ClaimReview,
    ResearchFact,
    ResearchOutput,
    ReviewOutput,
)
from app.workflow import build_workflow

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

    def with_structured_output(self, schema):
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
