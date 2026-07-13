"""
Filter stage interface. Each Discovery Engine stage (architecture doc,
Section 3.2) is a pure function: (CandidateDossier, DiscoveryConfig) ->
FilterResult. Stages never mutate the dossier themselves — the pipeline
controller (pipeline.py) is the only place that records results, so the
elimination logic stays in one auditable location.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.core.config import DiscoveryConfig
from app.core.models import CandidateDossier, FilterResult


class DiscoveryFilterStage(ABC):
    name: str

    @abstractmethod
    def evaluate(self, dossier: CandidateDossier, config: DiscoveryConfig) -> FilterResult:
        raise NotImplementedError
