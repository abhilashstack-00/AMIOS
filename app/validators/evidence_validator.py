"""
Evidence Validator (Sprint 2.1).

Sits immediately after the Market Scanner and before the Opportunity
Discovery Engine:

    Market Scanner -> Evidence Validator -> PASS/FAIL -> Discovery Engine

Its job is narrow and deliberate: confirm that a ScanCandidate carries
complete, fresh, adequately-sourced, in-scope evidence *before* AMIOS
spends any further filtering/analysis effort on it. It never fabricates
data, never guesses at missing fields, and never silently drops a
candidate — every rejection is structured and explained.

Integration note: rather than inventing a second elimination mechanism,
`validate()` returns a `ValidationResult` that the Discovery Pipeline
converts to the existing `FilterResult`/`FilterOutcome` vocabulary via
`ValidationResult.to_filter_result()` and records on the CandidateDossier
exactly like any other stage (see app/core/discovery/pipeline.py). That
dossier-level PASSED/REJECTED result is what actually enforces the
PASS/FAIL gate — this class only computes the judgment.
"""

from __future__ import annotations

from app.core.config import DiscoveryConfig
from app.core.models import ScanCandidate
from app.core.registry.source_registry import SourceRegistry
from app.validators.models import ValidationResult
from app.validators.rules import DEFAULT_RULES, RuleFn

# Reliability tiers below get a confidence penalty even when they pass the
# hard minimum-tier check — this is what lets `confidence` differ from a
# simple pass/fail research_quality figure.
_RELIABILITY_CONFIDENCE_PENALTY = {
    "primary": 0.0,
    "secondary": 10.0,
    "corroborating": 25.0,
}


class EvidenceValidator:
    """Reusable, stateless-per-call validator. Exposes a single clean
    `validate()` method so future Oracles (Technical, Fundamental, Debate,
    Judge...) can reuse it directly on any ScanCandidate without depending
    on the Discovery Pipeline at all.
    """

    def __init__(
        self,
        config: DiscoveryConfig,
        source_registry: SourceRegistry,
        rules: list[RuleFn] | None = None,
    ):
        self.config = config
        self.source_registry = source_registry
        self.rules = rules or list(DEFAULT_RULES)

    def validate(self, candidate: ScanCandidate) -> ValidationResult:
        checks = [rule(candidate, self.config, self.source_registry) for rule in self.rules]

        reasons = [c.message for c in checks if not c.passed]
        warnings = [c.warning for c in checks if c.warning]
        evidence = [c.evidence for c in checks if c.evidence is not None]

        passed = len(reasons) == 0
        research_quality = self._research_quality(checks)
        confidence = self._confidence(candidate, passed)

        return ValidationResult(
            symbol=candidate.symbol,
            passed=passed,
            research_quality=research_quality,
            confidence=confidence,
            reasons=reasons,
            warnings=warnings,
            evidence=evidence,
        )

    @staticmethod
    def _research_quality(checks) -> float:
        """Evidence completeness: share of rules that passed, minus a
        small penalty per warning. Each rule in a 5-rule v1 set is worth
        20 points; failing one costs 20, a warning costs 5."""
        if not checks:
            return 0.0
        per_rule = 100.0 / len(checks)
        passed_count = sum(1 for c in checks if c.passed)
        warning_count = sum(1 for c in checks if c.warning)
        quality = passed_count * per_rule - warning_count * 5.0
        return round(max(0.0, min(100.0, quality)), 2)

    def _confidence(self, candidate: ScanCandidate, passed: bool) -> float:
        """Trust in the data itself, distinct from research_quality
        (completeness). Starts at 100 and is reduced by data staleness and
        source reliability tier; capped low if a hard check already
        failed, since untrustworthy data shouldn't score high confidence
        even where individual numbers happen to be present."""
        snap = candidate.snapshot
        from app.core.models import utcnow  # local import avoids a cycle at module load

        age = (utcnow() - snap.observed_at).total_seconds()
        limit = max(1, self.config.freshness.max_snapshot_age_seconds)
        freshness_ratio = age / limit
        freshness_penalty = min(50.0, max(0.0, freshness_ratio * 20.0))

        src = self.source_registry.get(snap.source_name)
        reliability_penalty = (
            _RELIABILITY_CONFIDENCE_PENALTY.get(src.reliability_tier.value, 50.0)
            if src is not None
            else 50.0
        )

        confidence = 100.0 - freshness_penalty - reliability_penalty
        confidence = max(0.0, min(100.0, confidence))
        if not passed:
            confidence = min(confidence, 30.0)
        return round(confidence, 2)
