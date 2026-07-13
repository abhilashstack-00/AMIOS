"""
Market Scanner Oracle (architecture doc, Section 3.1).

Cheap, quantitative first pass over the full universe. Its only job is to
decide "is this worth spending Discovery Engine / deep-analysis effort on?"
It must never itself make a trade judgment — only surface candidates with
a stated, evidence-backed reason.
"""

from __future__ import annotations

from app.core.adapters.base import AssetClassAdapter
from app.core.config import DiscoveryConfig
from app.core.models import Evidence, RawMarketSnapshot, ScanCandidate, utcnow


class MarketScannerOracle:
    def __init__(self, adapters: list[AssetClassAdapter], config: DiscoveryConfig):
        self.adapters = adapters
        self.config = config

    def _surfaced_reason(self, snap: RawMarketSnapshot) -> str | None:
        cfg = self.config.scanner
        reasons = []
        if snap.relative_volume >= cfg.min_relative_volume:
            reasons.append(f"relative volume {snap.relative_volume:.2f}x 20d average")
        if abs(snap.pct_change) >= cfg.min_abs_pct_change:
            direction = "up" if snap.pct_change > 0 else "down"
            reasons.append(f"moved {direction} {abs(snap.pct_change):.2f}% intraday")
        if not reasons:
            return None
        return "; ".join(reasons)

    def scan(self) -> list[ScanCandidate]:
        """Run one full scan cycle across all registered adapters."""
        candidates: list[ScanCandidate] = []
        for adapter in self.adapters:
            for snap in adapter.fetch_all():
                reason = self._surfaced_reason(snap)
                if reason is None:
                    continue
                evidence = [
                    Evidence(
                        claim=f"{snap.symbol} {reason}",
                        source_name=snap.source_name,
                        observed_at=snap.observed_at,
                        fetched_at=utcnow(),
                    )
                ]
                candidates.append(
                    ScanCandidate(
                        symbol=snap.symbol,
                        asset_class=snap.asset_class,
                        surfaced_reason=reason,
                        snapshot=snap,
                        scanner_evidence=evidence,
                    )
                )
        return candidates
