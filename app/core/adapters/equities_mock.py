"""
Mock Equities Adapter.

IMPORTANT: This adapter generates SIMULATED market data. It exists so the
Market Scanner + Discovery Engine pipeline can run end-to-end without a
live broker/exchange API key. In production this class is replaced by a
real adapter (e.g. NSE/BSE-licensed feed, broker API) implementing the
same AssetClassAdapter interface — no pipeline code changes required.

The simulation is deterministic per-symbol-per-run-seed so behavior is
reproducible in tests, but varies run to run to emulate live movement.
"""

from __future__ import annotations

import random

from app.core.adapters.base import AssetClassAdapter
from app.core.models import AssetClass, RawMarketSnapshot, ReliabilityTier, SourceRecord, utcnow


MOCK_UNIVERSE = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
    "LT", "SBIN", "BHARTIARTL", "ITC", "HINDUNILVR",
    "TATAMOTORS", "AXISBANK", "MARUTI", "SUNPHARMA", "WIPRO",
]

_BASE_PRICES = {
    "RELIANCE": 2950.0, "TCS": 3850.0, "HDFCBANK": 1650.0, "INFY": 1580.0,
    "ICICIBANK": 1180.0, "LT": 3600.0, "SBIN": 830.0, "BHARTIARTL": 1520.0,
    "ITC": 435.0, "HINDUNILVR": 2400.0, "TATAMOTORS": 980.0, "AXISBANK": 1140.0,
    "MARUTI": 12800.0, "SUNPHARMA": 1780.0, "WIPRO": 480.0,
}


class MockEquitiesAdapter(AssetClassAdapter):
    asset_class = AssetClass.EQUITY

    def __init__(self, seed: int | None = None):
        self._rng = random.Random(seed)

    def declared_sources(self) -> list[SourceRecord]:
        return [
            SourceRecord(
                name="MOCK_EXCHANGE_FEED",
                category="broker_feed",
                legal_basis="SIMULATED — replace with licensed NSE/BSE or broker API feed",
                reliability_tier=ReliabilityTier.SECONDARY,
                refresh_cadence_seconds=60,
            )
        ]

    def universe(self) -> list[str]:
        return list(MOCK_UNIVERSE)

    def fetch_snapshot(self, symbol: str) -> RawMarketSnapshot:
        base = _BASE_PRICES.get(symbol, 1000.0)
        pct_move = self._rng.uniform(-6.0, 6.0)
        last_price = round(base * (1 + pct_move / 100.0), 2)
        prev_close = base
        avg_volume = self._rng.uniform(200_000, 2_000_000)
        # Occasionally simulate a volume spike so the scanner has signal to find
        spike = self._rng.random() < 0.35
        volume = avg_volume * (self._rng.uniform(1.8, 4.0) if spike else self._rng.uniform(0.4, 1.4))
        spread_pct = self._rng.uniform(0.02, 0.6)

        return RawMarketSnapshot(
            symbol=symbol,
            asset_class=self.asset_class,
            last_price=last_price,
            prev_close=prev_close,
            volume=volume,
            avg_volume_20d=avg_volume,
            day_high=max(last_price, prev_close) * 1.01,
            day_low=min(last_price, prev_close) * 0.99,
            bid_ask_spread_pct=spread_pct,
            observed_at=utcnow(),
            source_name="MOCK_EXCHANGE_FEED",
        )
