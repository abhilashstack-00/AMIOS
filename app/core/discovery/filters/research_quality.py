from __future__ import annotations

from app.core.config import DiscoveryConfig
from app.core.discovery.filters.base import DiscoveryFilterStage
from app.core.models import (
    CandidateDossier,
    Evidence,
    FilterOutcome,
    FilterResult,
    utcnow,
)


class ResearchQualityFilter(DiscoveryFilterStage):
    """Final funnel gate (architecture doc, Section 3.2, stage 8). Scores
    how complete/fresh the evidence gathered so far actually is, and
    rejects a candidate outright if quality is too low to justify passing
    it on to expensive deep analysis — regardless of how good its raw
    scores looked."""

    name = "research_quality_validation"

    def evaluate(self, dossier: CandidateDossier, config: DiscoveryConfig) -> FilterResult:
        passed_stages = [r for r in dossier.stage_results if r.outcome == r.outcome.PASSED]
        deferred_stages = [r for r in dossier.stage_results if r.outcome == r.outcome.INSUFFICIENT_DATA]
        # Denominator is real (non-deferred) stages only — a stage whose Oracle
        # doesn't exist yet (Phase 3) must not drag down quality the same way a
        # stage that actually ran and found a problem would. Deferred coverage
        # is instead reflected as an explicit cap below, so it's visible but
        # doesn't zero out an otherwise-solid Phase 1 candidate.
        real_stages = [r for r in dossier.stage_results if r.outcome != r.outcome.INSUFFICIENT_DATA]

        freshness_ok = dossier.snapshot.observed_at is not None
        freshness_age = (
            (utcnow() - dossier.snapshot.observed_at).total_seconds() if freshness_ok else None
        )
        stale = (
            freshness_age is not None
            and freshness_age > config.freshness.max_snapshot_age_seconds
        )

        if not real_stages:
            base_quality = 0.0
        else:
            base_quality = len(passed_stages) / len(real_stages) * 100.0

        quality = base_quality * (0.5 if stale else 1.0)
        if deferred_stages:
            # Explicit, disclosed cap: a dossier missing entire Oracle
            # categories (news/institutional/macro/sector) can never claim
            # full research quality, however clean the Phase 1 stages were.
            quality = min(quality, 90.0)

        dossier.research_quality_score = round(quality, 2)

        evidence = [
            Evidence(
                claim=(
                    f"{dossier.symbol} research quality {quality:.1f} "
                    f"({len(passed_stages)} evaluated / {len(deferred_stages)} deferred stages), "
                    f"snapshot age {freshness_age:.0f}s"
                    if freshness_age is not None
                    else f"{dossier.symbol} research quality {quality:.1f}"
                ),
                source_name="AMIOS_SYSTEM",
                observed_at=dossier.snapshot.observed_at,
                fetched_at=utcnow(),
                is_stale=stale,
                staleness_reason=(
                    f"snapshot older than {config.freshness.max_snapshot_age_seconds}s"
                    if stale
                    else None
                ),
            )
        ]

        if quality < config.min_research_quality_score:
            return FilterResult(
                stage_name=self.name,
                outcome=FilterOutcome.REJECTED,
                reason=(
                    f"research quality {quality:.1f} below minimum "
                    f"{config.min_research_quality_score:.1f}"
                ),
                evidence=evidence,
            )

        return FilterResult(
            stage_name=self.name,
            outcome=FilterOutcome.PASSED,
            reason=f"research quality {quality:.1f} sufficient to proceed to deep analysis",
            evidence=evidence,
            score_contribution=round(quality, 2),
        )
