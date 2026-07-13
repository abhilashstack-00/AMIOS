"""
Opportunity Discovery Engine (architecture doc, Section 3.2).

Runs a ScanCandidate through the progressive elimination funnel:
evidence validation -> liquidity -> technical -> news impact ->
institutional -> macro -> sector strength -> risk -> research quality
validation.

Only the single pipeline controller is allowed to decide elimination
(via CandidateDossier.record), so the audit trail for "why did this
candidate stop here" always lives in one place. The Evidence Validator
(Sprint 2.1) plugs into this exact mechanism: its ValidationResult is
converted to a FilterResult and recorded before any of the existing
filter stages run, so a candidate with missing/stale/unreliable evidence
never reaches liquidity/technical/risk analysis at all.
"""

from __future__ import annotations

from app.core.config import DiscoveryConfig
from app.core.discovery.filters.base import DiscoveryFilterStage
from app.core.discovery.filters.deferred_stage import DeferredStage
from app.core.discovery.filters.liquidity import LiquidityFilter
from app.core.discovery.filters.research_quality import ResearchQualityFilter
from app.core.discovery.filters.risk import RiskFilter
from app.core.discovery.filters.technical import TechnicalFilter
from app.core.models import CandidateDossier, ScanCandidate
from app.validators.evidence_validator import EvidenceValidator


def default_stage_order() -> list[DiscoveryFilterStage]:
    """The eight funnel stages from the architecture doc, in order. The
    three not yet backed by a real Oracle are honest, non-blocking stubs
    (see deferred_stage.py) until Phase 3 (News/Institutional/Macro/Sector)
    lands."""
    return [
        LiquidityFilter(),
        TechnicalFilter(),
        DeferredStage("news_impact_filter", "News Intelligence Oracle", "Phase 3"),
        DeferredStage("institutional_activity_filter", "Institutional Activity Oracle", "Phase 3"),
        DeferredStage("macro_filter", "Macro Oracle", "Phase 3"),
        DeferredStage("sector_strength_filter", "Sector Rotation Oracle", "Phase 3"),
        RiskFilter(),
        ResearchQualityFilter(),
    ]


class OpportunityDiscoveryEngine:
    def __init__(
        self,
        config: DiscoveryConfig,
        validator: EvidenceValidator,
        stages: list[DiscoveryFilterStage] | None = None,
    ):
        self.config = config
        self.validator = validator
        self.stages = stages or default_stage_order()

    def run(self, candidates: list[ScanCandidate]) -> list[CandidateDossier]:
        """Run every scan candidate through the full funnel. Returns ALL
        dossiers (including eliminated ones) so nothing disappears silently
        — callers can filter to `not d.eliminated` for the shortlist, but
        rejected candidates keep their full evidence trail for transparency."""
        dossiers: list[CandidateDossier] = []
        for cand in candidates:
            dossier = CandidateDossier(
                symbol=cand.symbol,
                asset_class=cand.asset_class,
                snapshot=cand.snapshot,
                surfaced_reason=cand.surfaced_reason,
            )

            # Evidence Validator gate: recorded exactly like any other
            # stage, so a hard failure here eliminates the candidate via
            # the same CandidateDossier.record() mechanism used everywhere
            # else, before it ever reaches liquidity/technical/risk.
            validation_result = self.validator.validate(cand)
            dossier.record(validation_result.to_filter_result())

            for stage in self.stages:
                # Stop running further stages once hard-eliminated, but the
                # dossier already retains every result produced so far.
                if dossier.eliminated:
                    break
                result = stage.evaluate(dossier, self.config)
                dossier.record(result)
            dossiers.append(dossier)
        return dossiers

    def shortlist(self, dossiers: list[CandidateDossier]) -> list[CandidateDossier]:
        """Surviving candidates, capped and ranked by research quality score
        (a stand-in ranking key until the Judge Oracle exists in Phase 4)."""
        survivors = [d for d in dossiers if not d.eliminated]
        survivors.sort(key=lambda d: d.research_quality_score or 0.0, reverse=True)
        return survivors[: self.config.max_shortlist_size]
