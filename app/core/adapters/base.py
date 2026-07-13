"""
Asset Class Adapter interface (architecture doc, Section 12: Extensibility).

New asset classes are added by implementing this interface, not by
modifying core Oracle/pipeline logic. Each adapter is responsible for:
  - declaring which SourceRecord(s) it pulls from (Source Registry)
  - fetching a normalized RawMarketSnapshot per symbol
  - declaring its own universe of symbols to scan
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.core.models import AssetClass, RawMarketSnapshot, SourceRecord


class AssetClassAdapter(ABC):
    asset_class: AssetClass

    @abstractmethod
    def declared_sources(self) -> list[SourceRecord]:
        """Return the Source Registry entries this adapter relies on."""
        raise NotImplementedError

    @abstractmethod
    def universe(self) -> list[str]:
        """Return the list of symbols this adapter is responsible for scanning."""
        raise NotImplementedError

    @abstractmethod
    def fetch_snapshot(self, symbol: str) -> RawMarketSnapshot:
        """Fetch a single normalized, timestamped market snapshot for a symbol."""
        raise NotImplementedError

    def fetch_all(self) -> list[RawMarketSnapshot]:
        """Default implementation: fetch snapshots for the full universe.
        Adapters may override for batch-fetching efficiency."""
        return [self.fetch_snapshot(sym) for sym in self.universe()]
