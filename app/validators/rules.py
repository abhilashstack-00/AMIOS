"""
Individual, modular validation rules (Sprint 2.1, v1 rule set).

Each rule is a plain function: (candidate, config, source_registry) -> RuleCheck.
This shape is deliberately simple so future rules (duplicate news detection,
conflicting sources, missing financial statements, API health, market-hours
awareness, corporate action validation, multi-source consistency, confidence
estimation — see roadmap notes in evidence_validator.py) can be added by
writing one more function and appending it to DEFAULT_RULES, with zero
changes to EvidenceValidator itself.
"""

from __future__ import annotations

import math
from typing import Callable, Optional

from pydantic import BaseModel

from app.core.config import DiscoveryConfig
from app.core.models import Evidence, ScanCandidate, utcnow
from app.core.registry.source_registry import SourceRegistry


class RuleCheck(BaseModel):
    """Result of a single validation rule. `passed=False` is a hard
    failure (goes into ValidationResult.reasons and blocks the funnel).
    `warning`, when set, is attached regardless of pass/fail — it lets a
    rule flag a soft quality concern (e.g. minimum-but-acceptable source
    tier) without rejecting the candidate outright."""

    rule_name: str
    passed: bool
    message: str
    warning: Optional[str] = None
    evidence: Optional[Evidence] = None


RuleFn = Callable[[ScanCandidate, DiscoveryConfig, SourceRegistry], RuleCheck]


def _is_missing_or_invalid(value: float) -> bool:
    return value is None or math.isnan(value) or value <= 0


def rule_price_exists(
    candidate: ScanCandidate, config: DiscoveryConfig, source_registry: SourceRegistry
) -> RuleCheck:
    """Price data must exist and be a real, positive number."""
    snap = candidate.snapshot
    if _is_missing_or_invalid(snap.last_price):
        return RuleCheck(
            rule_name="price_exists",
            passed=False,
            message=f"Missing or invalid price for {candidate.symbol}",
        )
    return RuleCheck(
        rule_name="price_exists",
        passed=True,
        message="price data present",
        evidence=Evidence(
            claim=f"{candidate.symbol} last price {snap.last_price}",
            source_name=snap.source_name,
            observed_at=snap.observed_at,
            fetched_at=utcnow(),
        ),
    )


def rule_volume_exists(
    candidate: ScanCandidate, config: DiscoveryConfig, source_registry: SourceRegistry
) -> RuleCheck:
    """Volume data must exist and be a real, positive number."""
    snap = candidate.snapshot
    if _is_missing_or_invalid(snap.volume):
        return RuleCheck(
            rule_name="volume_exists",
            passed=False,
            message=f"Missing or invalid volume for {candidate.symbol}",
        )
    return RuleCheck(
        rule_name="volume_exists",
        passed=True,
        message="volume data present",
        evidence=Evidence(
            claim=f"{candidate.symbol} volume {snap.volume}",
            source_name=snap.source_name,
            observed_at=snap.observed_at,
            fetched_at=utcnow(),
        ),
    )


def rule_timestamp_fresh(
    candidate: ScanCandidate, config: DiscoveryConfig, source_registry: SourceRegistry
) -> RuleCheck:
    """Timestamp presence is enforced structurally by RawMarketSnapshot's
    schema (observed_at is a required field, so a truly missing timestamp
    can never reach this rule) — so this rule's job is the freshness half
    of the requirement: is the data recent enough per the configurable
    limit already defined in DiscoveryConfig.freshness."""
    snap = candidate.snapshot
    age = (utcnow() - snap.observed_at).total_seconds()
    limit = config.freshness.max_snapshot_age_seconds
    if age > limit:
        return RuleCheck(
            rule_name="timestamp_fresh",
            passed=False,
            message=(
                f"Stale timestamp for {candidate.symbol}: observed {age:.0f}s ago, "
                f"exceeds {limit}s freshness limit"
            ),
        )
    return RuleCheck(
        rule_name="timestamp_fresh",
        passed=True,
        message=f"timestamp fresh ({age:.0f}s old, limit {limit}s)",
    )


def rule_source_reliability(
    candidate: ScanCandidate, config: DiscoveryConfig, source_registry: SourceRegistry
) -> RuleCheck:
    """Source must meet the minimum reliability tier declared in the
    Source Registry. A source sitting exactly at the minimum acceptable
    tier still passes, but is flagged with a warning rather than silently
    treated as equivalent to a primary/official source."""
    snap = candidate.snapshot
    src = source_registry.get(snap.source_name)
    min_tier = config.validation.min_reliability_tier

    if src is None:
        return RuleCheck(
            rule_name="source_reliability",
            passed=False,
            message=f"Source '{snap.source_name}' is not declared in the Source Registry",
        )

    if source_registry.rank(src.reliability_tier) < source_registry.rank(min_tier):
        return RuleCheck(
            rule_name="source_reliability",
            passed=False,
            message=(
                f"Source '{snap.source_name}' reliability tier "
                f"'{src.reliability_tier.value}' is below minimum '{min_tier.value}'"
            ),
        )

    warning = None
    if src.reliability_tier == min_tier:
        warning = f"Low Source Reliability: '{snap.source_name}' is at the minimum acceptable tier"

    return RuleCheck(
        rule_name="source_reliability",
        passed=True,
        message=f"source '{snap.source_name}' meets minimum reliability tier",
        warning=warning,
    )


def rule_asset_class_supported(
    candidate: ScanCandidate, config: DiscoveryConfig, source_registry: SourceRegistry
) -> RuleCheck:
    """Asset must belong to a class AMIOS currently supports for deep
    analysis (configurable, defaults to every AssetClass enum member)."""
    if candidate.asset_class not in config.validation.supported_asset_classes:
        return RuleCheck(
            rule_name="asset_class_supported",
            passed=False,
            message=f"Unsupported Asset: asset class '{candidate.asset_class.value}' not enabled",
        )
    return RuleCheck(
        rule_name="asset_class_supported",
        passed=True,
        message=f"asset class '{candidate.asset_class.value}' supported",
    )


# The v1 rule set. Add future rules (see module docstring) by writing one
# more `RuleFn`-shaped function above and appending it here.
DEFAULT_RULES: list[RuleFn] = [
    rule_price_exists,
    rule_volume_exists,
    rule_timestamp_fresh,
    rule_source_reliability,
    rule_asset_class_supported,
]
