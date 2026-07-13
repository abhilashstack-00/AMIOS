"""
Unit tests for the Sprint 2.1 Evidence Validator.

Covers: valid pass, each individual hard-failure rule in isolation,
multiple simultaneous failures, and integration with the Discovery
Pipeline (validator gates the funnel exactly like any other stage).
"""

from datetime import timedelta

from app.core.adapters.base import AssetClassAdapter
from app.core.config import DiscoveryConfig, ValidationThresholds
from app.core.discovery.pipeline import OpportunityDiscoveryEngine
from app.core.models import (
    AssetClass,
    RawMarketSnapshot,
    ReliabilityTier,
    ScanCandidate,
    SourceRecord,
    utcnow,
)
from app.core.registry.source_registry import SourceRegistry
from app.validators.evidence_validator import EvidenceValidator


# --- test fixtures -----------------------------------------------------

RELIABLE_SOURCE = SourceRecord(
    name="TEST_RELIABLE_FEED",
    category="broker_feed",
    legal_basis="test fixture",
    reliability_tier=ReliabilityTier.PRIMARY,
    refresh_cadence_seconds=60,
)

LOW_RELIABILITY_SOURCE = SourceRecord(
    name="TEST_LOW_RELIABILITY_FEED",
    category="rss",
    legal_basis="test fixture",
    reliability_tier=ReliabilityTier.CORROBORATING,
    refresh_cadence_seconds=600,
)


class _FixtureAdapter(AssetClassAdapter):
    """Minimal adapter that only exists to declare sources for the
    registry — snapshots in these tests are built directly, not fetched."""

    asset_class = AssetClass.EQUITY

    def __init__(self, sources: list[SourceRecord]):
        self._sources = sources

    def declared_sources(self) -> list[SourceRecord]:
        return self._sources

    def universe(self) -> list[str]:
        return []

    def fetch_snapshot(self, symbol: str) -> RawMarketSnapshot:
        raise NotImplementedError


def _registry(sources=(RELIABLE_SOURCE,)) -> SourceRegistry:
    return SourceRegistry(adapters=[_FixtureAdapter(list(sources))])


def _snapshot(**overrides) -> RawMarketSnapshot:
    defaults = dict(
        symbol="TESTCO",
        asset_class=AssetClass.EQUITY,
        last_price=100.0,
        prev_close=98.0,
        volume=500_000.0,
        avg_volume_20d=400_000.0,
        day_high=101.0,
        day_low=97.0,
        bid_ask_spread_pct=0.1,
        observed_at=utcnow(),
        source_name=RELIABLE_SOURCE.name,
    )
    defaults.update(overrides)
    return RawMarketSnapshot(**defaults)


def _candidate(snapshot: RawMarketSnapshot, asset_class: AssetClass = AssetClass.EQUITY) -> ScanCandidate:
    return ScanCandidate(
        symbol=snapshot.symbol,
        asset_class=asset_class,
        surfaced_reason="test fixture candidate",
        snapshot=snapshot,
    )


# --- scenario tests ------------------------------------------------------


def test_valid_asset_passes_validation():
    validator = EvidenceValidator(config=DiscoveryConfig(), source_registry=_registry())
    result = validator.validate(_candidate(_snapshot()))

    assert result.passed is True
    assert result.reasons == []
    assert result.research_quality == 100.0
    assert result.confidence > 50.0


def test_missing_price_fails():
    validator = EvidenceValidator(config=DiscoveryConfig(), source_registry=_registry())
    result = validator.validate(_candidate(_snapshot(last_price=0.0)))

    assert result.passed is False
    assert any("price" in r.lower() for r in result.reasons)


def test_missing_volume_fails():
    validator = EvidenceValidator(config=DiscoveryConfig(), source_registry=_registry())
    result = validator.validate(_candidate(_snapshot(volume=0.0)))

    assert result.passed is False
    assert any("volume" in r.lower() for r in result.reasons)


def test_unsupported_asset_class_fails():
    config = DiscoveryConfig(
        validation=ValidationThresholds(supported_asset_classes=[AssetClass.EQUITY])
    )
    validator = EvidenceValidator(config=config, source_registry=_registry())
    result = validator.validate(
        _candidate(_snapshot(asset_class=AssetClass.CRYPTO), asset_class=AssetClass.CRYPTO)
    )

    assert result.passed is False
    assert any("Unsupported Asset" in r for r in result.reasons)


def test_stale_timestamp_fails():
    config = DiscoveryConfig()
    stale_time = utcnow() - timedelta(
        seconds=config.freshness.max_snapshot_age_seconds + 120
    )
    validator = EvidenceValidator(config=config, source_registry=_registry())
    result = validator.validate(_candidate(_snapshot(observed_at=stale_time)))

    assert result.passed is False
    assert any("stale" in r.lower() for r in result.reasons)


def test_low_source_reliability_fails():
    config = DiscoveryConfig()  # default min tier = SECONDARY
    registry = _registry(sources=(LOW_RELIABILITY_SOURCE,))
    validator = EvidenceValidator(config=config, source_registry=registry)
    result = validator.validate(
        _candidate(_snapshot(source_name=LOW_RELIABILITY_SOURCE.name))
    )

    assert result.passed is False
    assert any("reliability" in r.lower() for r in result.reasons)


def test_source_at_minimum_tier_passes_with_warning():
    """A source exactly at the configured minimum tier should pass but
    surface a 'Low Source Reliability' warning, matching the sprint spec's
    example ValidationResult shape."""
    secondary_source = SourceRecord(
        name="TEST_SECONDARY_FEED",
        category="broker_feed",
        legal_basis="test fixture",
        reliability_tier=ReliabilityTier.SECONDARY,
        refresh_cadence_seconds=60,
    )
    config = DiscoveryConfig()  # min tier defaults to SECONDARY
    registry = _registry(sources=(secondary_source,))
    validator = EvidenceValidator(config=config, source_registry=registry)
    result = validator.validate(_candidate(_snapshot(source_name=secondary_source.name)))

    assert result.passed is True
    assert any("Low Source Reliability" in w for w in result.warnings)


def test_unregistered_source_fails():
    validator = EvidenceValidator(config=DiscoveryConfig(), source_registry=_registry())
    result = validator.validate(_candidate(_snapshot(source_name="NOT_IN_REGISTRY")))

    assert result.passed is False
    assert any("not declared" in r.lower() for r in result.reasons)


def test_multiple_simultaneous_failures_are_reported_correctly():
    config = DiscoveryConfig()
    stale_time = utcnow() - timedelta(seconds=config.freshness.max_snapshot_age_seconds + 60)
    validator = EvidenceValidator(config=config, source_registry=_registry())

    result = validator.validate(
        _candidate(_snapshot(last_price=0.0, volume=0.0, observed_at=stale_time))
    )

    assert result.passed is False
    assert len(result.reasons) == 3
    joined = " ".join(result.reasons).lower()
    assert "price" in joined
    assert "volume" in joined
    assert "stale" in joined
    # research_quality should reflect exactly how many of the 5 rules failed
    assert result.research_quality == 40.0  # 2 of 5 rules still passed


def test_validation_result_never_silently_omits_reasoning():
    """Every failing ValidationResult must carry non-empty structured
    reasoning — never a bare boolean with no explanation."""
    validator = EvidenceValidator(config=DiscoveryConfig(), source_registry=_registry())
    result = validator.validate(_candidate(_snapshot(last_price=0.0)))

    assert result.passed is False
    assert len(result.reasons) > 0
    assert all(isinstance(r, str) and r for r in result.reasons)


# --- pipeline integration --------------------------------------------------


def test_pipeline_rejects_at_evidence_validation_before_other_stages_run():
    """A candidate with missing evidence must be eliminated at the
    evidence_validation stage and never reach liquidity/technical/risk —
    matching the required Scanner -> Validator -> PASS/FAIL -> Discovery
    Engine flow."""
    config = DiscoveryConfig()
    registry = _registry()
    validator = EvidenceValidator(config=config, source_registry=registry)
    engine = OpportunityDiscoveryEngine(config=config, validator=validator)

    bad_candidate = _candidate(_snapshot(last_price=0.0))
    dossiers = engine.run([bad_candidate])

    assert len(dossiers) == 1
    dossier = dossiers[0]
    assert dossier.eliminated is True
    assert dossier.eliminated_at_stage == "evidence_validation"
    # Only the validator stage ran — nothing downstream was evaluated.
    assert len(dossier.stage_results) == 1


def test_pipeline_proceeds_past_evidence_validation_when_valid():
    config = DiscoveryConfig()
    registry = _registry()
    validator = EvidenceValidator(config=config, source_registry=registry)
    engine = OpportunityDiscoveryEngine(config=config, validator=validator)

    good_candidate = _candidate(_snapshot())
    dossiers = engine.run([good_candidate])

    assert len(dossiers) == 1
    dossier = dossiers[0]
    stage_names = [r.stage_name for r in dossier.stage_results]
    assert "evidence_validation" in stage_names
    # Confirms the funnel continued beyond the validator.
    assert "liquidity_filter" in stage_names
