"""
Data contract for the Evidence Validator (Sprint 2.1).

Deliberately reuses the existing core contracts (Evidence, FilterResult,
FilterOutcome) from app.core.models rather than inventing a parallel
evidence/scoring vocabulary — ValidationResult is an additional, more
detailed view of the same check, not a replacement for the pipeline's
existing audit trail.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.core.models import Evidence, FilterOutcome, FilterResult, utcnow


class ValidationResult(BaseModel):
    """Structured outcome of running an asset's evidence through the
    Evidence Validator. Never a bare boolean — every rejection carries
    structured reasoning, and every acceptance still carries research
    quality, confidence, and any non-fatal warnings."""

    symbol: str
    passed: bool
    research_quality: float  # 0-100: completeness of the evidence checked
    confidence: float        # 0-100: how much this data can be trusted
    reasons: list[str] = Field(default_factory=list)   # hard-failure reasons (empty if passed)
    warnings: list[str] = Field(default_factory=list)  # non-fatal quality concerns
    evidence: list[Evidence] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=utcnow)

    def to_filter_result(self) -> FilterResult:
        """Convert into the pipeline's existing FilterResult/FilterOutcome
        vocabulary so the Discovery Pipeline can record this exactly like
        any other stage — no special-casing required in pipeline.py beyond
        calling this once, before the existing stage loop."""
        outcome = FilterOutcome.PASSED if self.passed else FilterOutcome.REJECTED
        if self.passed:
            reason = "all evidence checks passed" + (
                f" (warnings: {'; '.join(self.warnings)})" if self.warnings else ""
            )
        else:
            reason = "; ".join(self.reasons)

        return FilterResult(
            stage_name="evidence_validation",
            outcome=outcome,
            reason=reason,
            evidence=self.evidence,
            score_contribution=round(self.research_quality, 2),
        )
