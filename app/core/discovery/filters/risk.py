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


class RiskFilter(DiscoveryFilterStage):
    """Hard risk exclusions (architecture doc, Section 3.10). This is a
    lightweight proxy for Phase 1 — the full Risk Oracle (Phase 2) adds
    event-calendar and position-sizing analysis on top of this."""

    name = "risk_filter"

    def evaluate(self, dossier: CandidateDossier, config: DiscoveryConfig) -> FilterResult:
        snap = dossier.snapshot
        cfg = config.risk
        day_range_pct = (
            (snap.day_high - snap.day_low) / snap.prev_close * 100.0 if snap.prev_close else 0.0
        )
        evidence = [
            Evidence(
                claim=f"{dossier.symbol} intraday range proxy {day_range_pct:.2f}%",
                source_name=snap.source_name,
                observed_at=snap.observed_at,
                fetched_at=utcnow(),
            )
        ]

        if day_range_pct > cfg.max_volatility_proxy_pct:
            return FilterResult(
                stage_name=self.name,
                outcome=FilterOutcome.REJECTED,
                reason=(
                    f"volatility proxy {day_range_pct:.2f}% exceeds ceiling "
                    f"{cfg.max_volatility_proxy_pct:.2f}%"
                ),
                evidence=evidence,
            )

        risk_score = max(0.0, 100.0 - (day_range_pct / cfg.max_volatility_proxy_pct * 100.0))
        return FilterResult(
            stage_name=self.name,
            outcome=FilterOutcome.PASSED,
            reason="within volatility risk bounds",
            evidence=evidence,
            score_contribution=round(risk_score, 2),
        )
