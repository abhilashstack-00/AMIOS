from __future__ import annotations

from app.core.config import DiscoveryConfig
from app.core.discovery.filters.base import DiscoveryFilterStage
from app.core.models import CandidateDossier, Evidence, FilterOutcome, FilterResult, utcnow


class DeferredStage(DiscoveryFilterStage):
    """Transparent placeholder for a Discovery Engine stage whose backing
    Oracle is not yet built (per the roadmap in the architecture doc).

    It deliberately does NOT assert PASSED with a fabricated score, and it
    does NOT silently disappear from the audit trail — it records exactly
    why no judgment was made, so no dossier can claim a News/Institutional/
    Macro/Sector score it never actually earned. Downstream, the Judge
    Oracle (Phase 4) must treat any dossier carrying a NOT_EVALUATED stage
    as having a capped Research Quality Score.
    """

    def __init__(self, name: str, backing_oracle: str, planned_phase: str):
        self.name = name
        self.backing_oracle = backing_oracle
        self.planned_phase = planned_phase

    def evaluate(self, dossier: CandidateDossier, config: DiscoveryConfig) -> FilterResult:
        return FilterResult(
            stage_name=self.name,
            outcome=FilterOutcome.INSUFFICIENT_DATA,
            reason=(
                f"{self.backing_oracle} not yet implemented ({self.planned_phase}); "
                "stage not evaluated — this dossier's Research Quality Score is capped "
                "until this stage is live"
            ),
            evidence=[
                Evidence(
                    claim=f"{self.name} deferred pending {self.backing_oracle}",
                    source_name="AMIOS_SYSTEM",
                    observed_at=utcnow(),
                    fetched_at=utcnow(),
                )
            ],
            score_contribution=None,
        )
