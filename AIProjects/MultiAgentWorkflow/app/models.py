from pydantic import BaseModel, Field


class ResearchFact(BaseModel):
    fact: str = Field(description="A concise fact stated in the source document.")
    evidence: str = Field(description="An exact supporting quotation from the source.")


class ResearchOutput(BaseModel):
    facts: list[ResearchFact] = Field(
        description="Relevant facts from the source document; empty if none are relevant."
    )


class AnalysisOutput(BaseModel):
    overview: str = Field(description="A concise, source-grounded overview.")
    themes: list[str] = Field(description="The main themes found in the document.")
    key_findings: list[str] = Field(
        description="Important findings, phrased as claims that can be checked."
    )


class ClaimReview(BaseModel):
    claim: str = Field(description="One factual claim from the structured summary.")
    is_supported: bool = Field(
        description="True only when the source document directly supports the claim."
    )
    evidence: str = Field(
        description="An exact source quotation supporting the claim, or empty if unsupported."
    )
    reason: str = Field(description="Brief explanation of the support decision.")


class ReviewOutput(BaseModel):
    checks: list[ClaimReview] = Field(
        description="Support checks for the overview and every key finding."
    )

    @property
    def unsupported_claims(self) -> list[str]:
        return [check.claim for check in self.checks if not check.is_supported]


class AnalysisRun(BaseModel):
    research: ResearchOutput
    analysis: AnalysisOutput
    review: ReviewOutput
