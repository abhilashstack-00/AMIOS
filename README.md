# AMIOS — Phase 1 MVP: Market Scanner + Opportunity Discovery Engine

This is a working implementation of the first phase of the AMIOS architecture
(see the companion `AMIOS_Architecture.md`): the **Market Scanner Oracle**
and the **Opportunity Discovery Engine** filter funnel, built in Python /
FastAPI as agreed.

It runs end-to-end today using a mock equities data adapter (clearly labeled
as simulated) so you can see the full pipeline and evidence trail without a
live broker API key. Swapping in a real feed means writing one new adapter
class — no pipeline or filter code changes required.

## What's implemented

- **`app/core/models.py`** — canonical data contracts: `Evidence`,
  `SourceRecord`, `RawMarketSnapshot`, `ScanCandidate`, `CandidateDossier`,
  `FilterResult`. Every later phase (Technical/Fundamental/Debate/Judge
  Oracles) will consume these same objects.
- **`app/core/adapters/`** — the `AssetClassAdapter` interface, plus a mock
  equities adapter. This is the extension point for new asset classes and
  real data sources.
- **`app/core/scanner/market_scanner.py`** — the Market Scanner Oracle:
  cheap quantitative pass, surfaces only assets with a stated reason
  (relative volume spike, intraday move threshold).
- **`app/core/discovery/`** — the 8-stage Opportunity Discovery Engine
  funnel: liquidity → technical → news impact → institutional → macro →
  sector strength → risk → research quality validation.
  - Liquidity, Technical, Risk, and Research Quality are fully implemented.
  - News/Institutional/Macro/Sector are **honest, non-blocking stubs**
    (`deferred_stage.py`) until their backing Oracles are built in Phase 3 —
    they never fabricate a score, and they're capped into the Research
    Quality Score so no dossier can claim more certainty than it's earned.
- **`app/api/`** — FastAPI routes: `/health`, `/sources` (full Source
  Registry with legal basis per source), `/scan` (run one full cycle,
  returns the shortlist *and* the complete audit trail for every candidate
  considered, including eliminated ones).
- **`tests/test_pipeline.py`** — end-to-end tests, including a regression
  test asserting deferred stages never silently eliminate a candidate.

## Running it

```bash
pip install -r requirements.txt
PYTHONPATH=. uvicorn app.main:app --reload
```

Then visit `http://127.0.0.1:8000/docs` for interactive API docs, or:

```bash
curl http://127.0.0.1:8000/scan
```

## Running tests

```bash
PYTHONPATH=. pytest tests/ -v
```

## Design notes carried over from the architecture doc

- **Nothing is a bare number.** Every score is attached to `Evidence`
  (source name, observed-at timestamp, fetched-at timestamp).
- **Elimination is centralized.** Only `CandidateDossier.record()` decides
  whether a candidate is out — filter stages themselves are pure functions
  that return a `FilterResult` and never mutate state directly.
- **Rejected candidates are kept, not discarded.** `/scan` returns
  `full_audit_trail` for every candidate scanned, eliminated or not, so
  "why did X fail to qualify" is always answerable.
- **Freshness matters.** Research Quality Validation checks snapshot age
  against a configurable staleness threshold and halves quality if stale,
  rather than silently treating old data as current.

## Next steps (Phase 2+)

1. Replace `MockEquitiesAdapter` with a real licensed feed adapter.
2. Implement the Technical, Fundamental, and full Risk Oracles to replace
   the current lightweight filter-stage proxies.
3. Implement News Intelligence, Institutional Activity, Macro, and Sector
   Rotation Oracles — this retires the `DeferredStage` stubs.
4. Build the Debate Engine + Judge Oracle to turn the shortlist into
   ranked, verdicted Opportunity DNA objects.
