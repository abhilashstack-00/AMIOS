"""
Core canonical data models shared across every Oracle and pipeline stage.

Design rule: nothing in AMIOS carries a bare number without an attached
Evidence trail (source + timestamp + method). This module is the contract
every later Oracle (Technical, Fundamental, Debate, Judge...) will consume,
so it is kept deliberately small and stable.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AssetClass(str, Enum):
    EQUITY = "equity"
    ETF = "etf"
    INDEX = "index"
    COMMODITY = "commodity"
    FOREX = "forex"
    CRYPTO = "crypto"


class ReliabilityTier(str, Enum):
    PRIMARY = "primary"          # official exchange filings, regulatory disclosures
    SECONDARY = "secondary"      # licensed broker/data-vendor APIs
    CORROBORATING = "corroborating"  # permitted RSS/news, IR material, etc.


class SourceRecord(BaseModel):
    """A single declared data source, as required by the Source Registry
    (architecture doc, Section 8). Every Evidence item must reference one."""

    name: str
    category: str  # e.g. "filing", "api", "rss", "broker_feed", "official_announcement"
    legal_basis: str  # e.g. "ToS-permitted API", "licensed feed", "public filing"
    reliability_tier: ReliabilityTier
    refresh_cadence_seconds: int


class Evidence(BaseModel):
    """Attaches a claim to a verifiable source and a freshness timestamp."""

    claim: str
    source_name: str
    observed_at: datetime
    fetched_at: datetime = Field(default_factory=utcnow)
    is_stale: bool = False
    staleness_reason: Optional[str] = None

    def age_seconds(self, now: Optional[datetime] = None) -> float:
        now = now or utcnow()
        return (now - self.observed_at).total_seconds()


class FilterOutcome(str, Enum):
    PASSED = "passed"
    REJECTED = "rejected"
    INSUFFICIENT_DATA = "insufficient_data"


class FilterResult(BaseModel):
    """Result of a single Opportunity Discovery Engine filter stage for one asset."""

    stage_name: str
    outcome: FilterOutcome
    reason: str
    evidence: list[Evidence] = Field(default_factory=list)
    score_contribution: Optional[float] = None  # 0-100, if this stage produces a score


class RawMarketSnapshot(BaseModel):
    """Cheap, quantitative snapshot used by the Market Scanner Oracle.
    This is intentionally minimal — deep research happens later in the funnel."""

    symbol: str
    asset_class: AssetClass
    last_price: float
    prev_close: float
    volume: float
    avg_volume_20d: float
    day_high: float
    day_low: float
    bid_ask_spread_pct: float
    observed_at: datetime
    source_name: str

    @property
    def pct_change(self) -> float:
        if self.prev_close == 0:
            return 0.0
        return (self.last_price - self.prev_close) / self.prev_close * 100.0

    @property
    def relative_volume(self) -> float:
        if self.avg_volume_20d == 0:
            return 0.0
        return self.volume / self.avg_volume_20d


class ScanCandidate(BaseModel):
    """Output of the Market Scanner Oracle: an asset flagged as worth
    running through the Opportunity Discovery Engine funnel."""

    symbol: str
    asset_class: AssetClass
    surfaced_reason: str
    snapshot: RawMarketSnapshot
    scanner_evidence: list[Evidence] = Field(default_factory=list)


class CandidateDossier(BaseModel):
    """A candidate as it moves through the Discovery Engine funnel.
    Each stage appends a FilterResult; the dossier records the full
    evidence trail so a rejection or pass is always explainable."""

    symbol: str
    asset_class: AssetClass
    snapshot: RawMarketSnapshot
    surfaced_reason: str
    stage_results: list[FilterResult] = Field(default_factory=list)
    eliminated: bool = False
    eliminated_at_stage: Optional[str] = None
    research_quality_score: Optional[float] = None

    def record(self, result: FilterResult) -> None:
        """Append a stage result. Only a hard REJECTED outcome eliminates a
        candidate. INSUFFICIENT_DATA (e.g. a not-yet-built Oracle stage) is
        recorded for full auditability and factored into research quality,
        but does not by itself remove the candidate from the funnel —
        otherwise every dossier would be silently killed by stages that
        simply haven't been implemented yet."""
        self.stage_results.append(result)
        if result.outcome == FilterOutcome.REJECTED and not self.eliminated:
            self.eliminated = True
            self.eliminated_at_stage = result.stage_name

    def all_evidence(self) -> list[Evidence]:
        out: list[Evidence] = []
        for r in self.stage_results:
            out.extend(r.evidence)
        return out
