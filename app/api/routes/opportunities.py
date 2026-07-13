from __future__ import annotations

from fastapi import APIRouter

from app.core.adapters.equities_mock import MockEquitiesAdapter
from app.core.config import DEFAULT_CONFIG
from app.core.discovery.pipeline import OpportunityDiscoveryEngine
from app.core.registry.source_registry import SourceRegistry
from app.core.scanner.market_scanner import MarketScannerOracle
from app.validators.evidence_validator import EvidenceValidator

router = APIRouter()

# Phase 1 wiring: a single mock equities adapter. Adding a real adapter
# (or a new asset class) means appending here — no pipeline changes.
_adapters = [MockEquitiesAdapter()]
_scanner = MarketScannerOracle(adapters=_adapters, config=DEFAULT_CONFIG)
_registry = SourceRegistry(adapters=_adapters)
# Sprint 2.1: Evidence Validator sits between the scanner and the funnel.
# It needs the Source Registry to check reliability tiers, so it's built
# after _registry and handed into the engine.
_validator = EvidenceValidator(config=DEFAULT_CONFIG, source_registry=_registry)
_engine = OpportunityDiscoveryEngine(config=DEFAULT_CONFIG, validator=_validator)


@router.get("/sources")
def list_sources() -> list[dict]:
    """Full Source Registry: every declared data source, its legal basis,
    reliability tier, and refresh cadence."""
    return [s.model_dump() for s in _registry.all_sources()]


@router.get("/scan")
def run_scan() -> dict:
    """Run one full Market Scanner -> Discovery Engine cycle and return
    the shortlist plus full audit trail for every candidate considered
    (including eliminated ones, so nothing is hidden)."""
    scan_candidates = _scanner.scan()
    dossiers = _engine.run(scan_candidates)
    shortlist = _engine.shortlist(dossiers)

    return {
        "scanned_count": len(scan_candidates),
        "shortlist_count": len(shortlist),
        "shortlist": [d.model_dump() for d in shortlist],
        "full_audit_trail": [d.model_dump() for d in dossiers],
    }
