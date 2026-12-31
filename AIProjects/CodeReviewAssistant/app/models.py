from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CodeFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Literal["bug", "code_quality", "security", "performance"]
    severity: Literal["low", "medium", "high", "critical"]
    confidence: Literal["low", "medium", "high"] = Field(
        description="Confidence in this finding, not its severity."
    )
    file_name: str = Field(description="The uploaded source file name.")
    line_number: int | None = Field(
        ge=1,
        description="One-based line number, or null when it cannot be identified."
    )
    explanation: str = Field(min_length=1, max_length=2000)
    suggested_improvement: str = Field(min_length=1, max_length=2000)


class ReviewReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=2000)
    findings: list[CodeFinding] = Field(max_length=100)
    suggested_tests: list[str] = Field(max_length=30)


class ReviewResponse(BaseModel):
    report: ReviewReport
    markdown: str
