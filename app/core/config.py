"""
Central configuration for the Market Scanner + Opportunity Discovery Engine
MVP. Thresholds live here (not scattered in filter code) so they can be
regime-adjusted later (architecture doc, Section 6) without touching logic.
"""

from pydantic import BaseModel, Field

from app.core.models import AssetClass, ReliabilityTier


class ScannerThresholds(BaseModel):
    min_relative_volume: float = 1.5       # vs 20d average, to be scan-worthy
    min_abs_pct_change: float = 1.0        # % move to be scan-worthy


class LiquidityThresholds(BaseModel):
    min_avg_volume_20d: float = 100_000.0
    max_bid_ask_spread_pct: float = 0.5


class TechnicalThresholds(BaseModel):
    max_abs_pct_change_for_stability: float = 15.0  # beyond this, flag as too erratic
    min_abs_pct_change_for_momentum: float = 1.0


class RiskThresholds(BaseModel):
    max_volatility_proxy_pct: float = 12.0  # naive volatility proxy ceiling for MVP


class FreshnessThresholds(BaseModel):
    max_snapshot_age_seconds: int = 300  # 5 minutes for intraday price data


class ValidationThresholds(BaseModel):
    """Thresholds for the Evidence Validator (Sprint 2.1). Reuses
    FreshnessThresholds above for the timestamp-recency check rather than
    duplicating a second staleness setting."""

    # Below this tier, a source fails validation outright. At exactly this
    # tier, validation still passes but a "Low Source Reliability" warning
    # is attached — matching Source Registry tiers already defined in
    # app/core/models.py (PRIMARY > SECONDARY > CORROBORATING).
    min_reliability_tier: ReliabilityTier = ReliabilityTier.SECONDARY
    supported_asset_classes: list[AssetClass] = Field(default_factory=lambda: list(AssetClass))


class DiscoveryConfig(BaseModel):
    scanner: ScannerThresholds = ScannerThresholds()
    liquidity: LiquidityThresholds = LiquidityThresholds()
    technical: TechnicalThresholds = TechnicalThresholds()
    risk: RiskThresholds = RiskThresholds()
    freshness: FreshnessThresholds = FreshnessThresholds()
    validation: ValidationThresholds = ValidationThresholds()
    min_research_quality_score: float = 50.0
    max_shortlist_size: int = 15


DEFAULT_CONFIG = DiscoveryConfig()
