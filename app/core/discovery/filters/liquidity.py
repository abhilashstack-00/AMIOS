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


class LiquidityFilter(DiscoveryFilterStage):
    name = "liquidity_filter"

    def evaluate(self, dossier: CandidateDossier, config: DiscoveryConfig) -> FilterResult:
        snap = dossier.snapshot
        cfg = config.liquidity
        evidence = [
            Evidence(
                claim=(
                    f"{dossier.symbol} avg 20d volume {snap.avg_volume_20d:,.0f}, "
                    f"spread {snap.bid_ask_spread_pct:.2f}%"
                ),
                source_name=snap.source_name,
                observed_at=snap.observed_at,
                fetched_at=utcnow(),
            )
        ]

        if snap.avg_volume_20d < cfg.min_avg_volume_20d:
            return FilterResult(
                stage_name=self.name,
                outcome=FilterOutcome.REJECTED,
                reason=(
                    f"avg volume {snap.avg_volume_20d:,.0f} below minimum "
                    f"{cfg.min_avg_volume_20d:,.0f}"
                ),
                evidence=evidence,
            )

        if snap.bid_ask_spread_pct > cfg.max_bid_ask_spread_pct:
            return FilterResult(
                stage_name=self.name,
                outcome=FilterOutcome.REJECTED,
                reason=(
                    f"bid/ask spread {snap.bid_ask_spread_pct:.2f}% exceeds "
                    f"maximum {cfg.max_bid_ask_spread_pct:.2f}%"
                ),
                evidence=evidence,
            )

        return FilterResult(
            stage_name=self.name,
            outcome=FilterOutcome.PASSED,
            reason="liquidity within acceptable bounds",
            evidence=evidence,
            score_contribution=100.0,
        )
