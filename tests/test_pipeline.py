from app.core.adapters.equities_mock import MockEquitiesAdapter
from app.core.config import DEFAULT_CONFIG
from app.core.discovery.pipeline import OpportunityDiscoveryEngine
from app.core.models import FilterOutcome
from app.core.registry.source_registry import SourceRegistry
from app.core.scanner.market_scanner import MarketScannerOracle
from app.validators.evidence_validator import EvidenceValidator


def _make_engine(adapters, config=DEFAULT_CONFIG) -> OpportunityDiscoveryEngine:
    registry = SourceRegistry(adapters=adapters)
    validator = EvidenceValidator(config=config, source_registry=registry)
    return OpportunityDiscoveryEngine(config=config, validator=validator)


def test_scanner_surfaces_candidates_with_reasons():
    adapter = MockEquitiesAdapter(seed=42)
    scanner = MarketScannerOracle(adapters=[adapter], config=DEFAULT_CONFIG)
    candidates = scanner.scan()
    assert isinstance(candidates, list)
    for c in candidates:
        assert c.surfaced_reason
        assert c.scanner_evidence
        assert c.scanner_evidence[0].source_name == "MOCK_EXCHANGE_FEED"


def test_full_funnel_end_to_end_with_audit_trail():
    adapter = MockEquitiesAdapter(seed=7)
    scanner = MarketScannerOracle(adapters=[adapter], config=DEFAULT_CONFIG)
    engine = _make_engine([adapter])

    candidates = scanner.scan()
    dossiers = engine.run(candidates)
    shortlist = engine.shortlist(dossiers)

    # Every dossier retains a full evidence trail, whether it survived or not.
    assert len(dossiers) == len(candidates)
    for d in dossiers:
        assert len(d.stage_results) > 0
        if d.eliminated:
            assert d.eliminated_at_stage is not None
            rejected = [r for r in d.stage_results if r.outcome == FilterOutcome.REJECTED]
            assert rejected, "eliminated dossier must have a REJECTED stage result"
        else:
            assert d.research_quality_score is not None

    # Shortlist is capped and only contains survivors.
    assert len(shortlist) <= DEFAULT_CONFIG.max_shortlist_size
    assert all(not d.eliminated for d in shortlist)


def test_deferred_stages_do_not_silently_eliminate():
    """A candidate should never be eliminated purely because a Phase 3
    Oracle (news/institutional/macro/sector) doesn't exist yet — that
    would silently starve the funnel before those Oracles are built."""
    adapter = MockEquitiesAdapter(seed=1)
    scanner = MarketScannerOracle(adapters=[adapter], config=DEFAULT_CONFIG)
    engine = _make_engine([adapter])

    candidates = scanner.scan()
    dossiers = engine.run(candidates)

    for d in dossiers:
        deferred_only_elim = (
            d.eliminated
            and d.eliminated_at_stage
            in {
                "news_impact_filter",
                "institutional_activity_filter",
                "macro_filter",
                "sector_strength_filter",
            }
        )
        assert not deferred_only_elim
