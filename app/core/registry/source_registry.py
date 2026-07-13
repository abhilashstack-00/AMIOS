"""
Source Registry (architecture doc, Section 8). Aggregates every declared
SourceRecord across active adapters so compliance/legal basis and refresh
cadence are inspectable in one place — e.g. via GET /sources.
"""

from __future__ import annotations

from typing import Optional

from app.core.adapters.base import AssetClassAdapter
from app.core.models import ReliabilityTier, SourceRecord

# Ordinal ranking so "does this source meet the minimum reliability tier"
# can be a simple integer comparison. Kept next to SourceRegistry since it's
# the single owner of source-quality knowledge in AMIOS — the Evidence
# Validator (and later Oracles) should call SourceRegistry.rank() rather
# than re-deriving their own ordering.
_RELIABILITY_RANK: dict[ReliabilityTier, int] = {
    ReliabilityTier.CORROBORATING: 1,
    ReliabilityTier.SECONDARY: 2,
    ReliabilityTier.PRIMARY: 3,
}


class SourceRegistry:
    def __init__(self, adapters: list[AssetClassAdapter]):
        self.adapters = adapters

    def all_sources(self) -> list[SourceRecord]:
        sources: list[SourceRecord] = []
        seen = set()
        for adapter in self.adapters:
            for src in adapter.declared_sources():
                if src.name not in seen:
                    seen.add(src.name)
                    sources.append(src)
        return sources

    def get(self, name: str) -> Optional[SourceRecord]:
        """Look up a single declared source by name. Returns None if the
        source has never been declared by any registered adapter — callers
        (e.g. the Evidence Validator) must treat an unknown source as
        untrusted, not as an error to swallow."""
        for src in self.all_sources():
            if src.name == name:
                return src
        return None

    @staticmethod
    def rank(tier: ReliabilityTier) -> int:
        return _RELIABILITY_RANK[tier]

    def meets_minimum_reliability(self, name: str, min_tier: ReliabilityTier) -> bool:
        src = self.get(name)
        if src is None:
            return False
        return self.rank(src.reliability_tier) >= self.rank(min_tier)
