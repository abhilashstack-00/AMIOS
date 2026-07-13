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


class TechnicalFilter(DiscoveryFilterStage):
    """Cheap technical sanity check ahead of the full Technical Oracle
    (Phase 2). Confirms there is a real, non-chaotic price move worth
    escalating, and rejects moves so extreme they suggest a data error
    or an untradeable dislocation rather than a genuine opportunity."""

    name = "technical_filter"

    def evaluate(self, dossier: CandidateDossier, config: DiscoveryConfig) -> FilterResult:
        snap = dossier.snapshot
        cfg = config.technical
        pct = snap.pct_change
        evidence = [
            Evidence(
                claim=f"{dossier.symbol} intraday move {pct:.2f}%",
                source_name=snap.source_name,
                observed_at=snap.observed_at,
                fetched_at=utcnow(),
            )
        ]

        if abs(pct) > cfg.max_abs_pct_change_for_stability:
            return FilterResult(
                stage_name=self.name,
                outcome=FilterOutcome.REJECTED,
                reason=(
                    f"move of {pct:.2f}% exceeds stability ceiling "
                    f"{cfg.max_abs_pct_change_for_stability:.2f}% — treated as unverified "
                    "dislocation pending manual/News Oracle confirmation"
                ),
                evidence=evidence,
            )

        if abs(pct) < cfg.min_abs_pct_change_for_momentum:
            return FilterResult(
                stage_name=self.name,
                outcome=FilterOutcome.REJECTED,
                reason=f"move of {pct:.2f}% below minimum momentum threshold",
                evidence=evidence,
            )

        # Simple 0-100 score: scaled distance from the momentum floor toward the
        # stability ceiling. Replaced by the full Technical Oracle in Phase 2.
        span = cfg.max_abs_pct_change_for_stability - cfg.min_abs_pct_change_for_momentum
        score = max(0.0, min(100.0, (abs(pct) - cfg.min_abs_pct_change_for_momentum) / span * 100.0))

        return FilterResult(
            stage_name=self.name,
            outcome=FilterOutcome.PASSED,
            reason=f"move of {pct:.2f}% within acceptable technical bounds",
            evidence=evidence,
            score_contribution=round(score, 2),
        )
