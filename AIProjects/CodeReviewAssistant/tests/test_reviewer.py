import pytest
from pydantic import ValidationError

from app.config import Settings
from app.models import CodeFinding, ReviewReport
from app.reviewer import ReviewExecutionError, render_markdown, review_code


def _settings() -> Settings:
    return Settings(
        azure_endpoint="https://example.openai.azure.com",
        azure_api_key="test-key",
        chat_deployment="review-model",
        azure_api_version="2024-10-21",
    )


class FakeCompletion:
    def __init__(self, report):
        self.choices = [FakeChoice(report)]


class FakeChoice:
    def __init__(self, report):
        self.message = FakeMessage(report)


class FakeMessage:
    def __init__(self, report):
        self.parsed = report


class FakeCompletions:
    def __init__(self, report):
        self.report = report
        self.arguments = None

    def parse(self, **arguments):
        self.arguments = arguments
        return FakeCompletion(self.report)


class FakeClient:
    def __init__(self, report):
        self.completions = FakeCompletions(report)
        self.beta = FakeBeta(self.completions)


class FakeBeta:
    def __init__(self, completions):
        self.chat = FakeChat(completions)


class FakeChat:
    def __init__(self, completions):
        self.completions = completions


def _model_report(line_number=1):
    return ReviewReport(
        summary="A focused review.",
        findings=[
            CodeFinding(
                category="bug",
                severity="low",
                confidence="high",
                file_name="wrong-name.py",
                line_number=line_number,
                explanation="The operation may fail for empty input.",
                suggested_improvement="Handle empty input explicitly.",
            )
        ],
        suggested_tests=["Test empty input."],
    )


def test_review_uses_structured_output_and_trusts_supplied_filename(monkeypatch):
    fake_client = FakeClient(_model_report())
    monkeypatch.setattr("app.reviewer.AzureOpenAI", lambda **_: fake_client)

    report = review_code("def run():\n    pass\n", "actual.py", _settings())

    assert fake_client.completions.arguments["response_format"] is ReviewReport
    assert "never execute" in fake_client.completions.arguments["messages"][0]["content"]
    assert report.findings[0].file_name == "actual.py"


def test_review_rejects_out_of_range_model_line_numbers(monkeypatch):
    monkeypatch.setattr(
        "app.reviewer.AzureOpenAI", lambda **_: FakeClient(_model_report(line_number=3))
    )

    with pytest.raises(ReviewExecutionError, match="invalid line number"):
        review_code("one line\n", "actual.py", _settings())


def test_review_reports_invalid_structured_output(monkeypatch):
    fake_client = FakeClient(_model_report())
    monkeypatch.setattr(
        fake_client.completions,
        "parse",
        lambda **_: ReviewReport.model_validate({}),
    )
    monkeypatch.setattr("app.reviewer.AzureOpenAI", lambda **_: fake_client)

    with pytest.raises(ReviewExecutionError, match="could not complete"):
        review_code("one line\n", "actual.py", _settings())


def test_finding_line_number_must_be_one_based():
    with pytest.raises(ValidationError):
        _model_report(line_number=0)


def test_markdown_report_labels_confidence_and_includes_tests():
    markdown = render_markdown(_model_report())

    assert "high confidence" in markdown
    assert "Test empty input." in markdown
    assert "wrong-name.py:1" in markdown
