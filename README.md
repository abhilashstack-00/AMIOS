# AMIOS: market scanner prototype (phase 1)

AMIOS is an early prototype of a stock market scanner, written in Python with FastAPI. This first phase covers two parts of a bigger plan: a **market scanner** that picks out stocks doing something unusual, and a **discovery funnel** that runs each of those stocks through a series of checks and keeps a record of why each one passed or failed.

It runs on **simulated data only**. The data comes from a mock adapter that labels everything as simulated, so you can run the whole pipeline without a broker API key. It doesn't trade and it doesn't give advice. Connecting a real data feed later should only need one new adapter class; the pipeline and the filters wouldn't change.

## What's in it

- **`app/core/models.py`**: the data shapes everything else passes around, like `Evidence`, `SourceRecord`, `RawMarketSnapshot`, `ScanCandidate`, `CandidateDossier` and `FilterResult`. Later phases are meant to reuse these.
- **`app/core/adapters/`**: the `AssetClassAdapter` interface and the mock equities adapter. A new data source or asset class goes here.
- **`app/core/scanner/market_scanner.py`**: the first, cheap pass. A stock only gets through if there's a stated reason, for example volume well above its 20-day average or a big move during the day.
- **`app/validators/`**: the evidence validator, which runs before the funnel. Each rule is a small function (price exists, volume exists, timestamp is fresh, source is reliable enough, asset class is supported). A stock with missing or stale data stops here.
- **`app/core/discovery/`**: the funnel itself, eight stages in this order: liquidity, technical, news impact, institutional activity, macro, sector strength, risk, research quality.
  - Liquidity, technical, risk and research quality are working.
  - News, institutional, macro and sector are placeholders for now (`deferred_stage.py`). They never make up a score and never knock a stock out. Because they're empty, the research quality score is capped, so no result looks more certain than the data behind it.
- **`app/api/`**: three FastAPI routes. `/health`, `/sources` (every data source with its legal basis) and `/scan`, which runs one full cycle and returns the shortlist plus the full record for every stock it looked at, including the ones that got rejected.
- **`tests/`**: 15 tests. `test_evidence_validator.py` covers the validation rules; `test_pipeline.py` runs the whole flow and checks that the placeholder stages never quietly reject a stock.

## Running it

```bash
pip install -r requirements.txt
PYTHONPATH=. uvicorn app.main:app --reload
```

Then open `http://127.0.0.1:8000/docs` for the interactive API docs, or call the scan directly:

```bash
curl http://127.0.0.1:8000/scan
```

## Running the tests

```bash
PYTHONPATH=. pytest tests/ -v
```

## How it's designed

- **Every score comes with its evidence.** A number is always attached to an `Evidence` record: where it came from, when it was observed and when it was fetched.
- **Only one place decides that a stock is out.** That's `CandidateDossier.record()`. The filter stages just return a `FilterResult` and don't change anything themselves, which keeps them easy to test.
- **Rejected stocks are kept.** `/scan` returns `full_audit_trail` for everything it scanned, so you can always answer "why didn't X make the list?"
- **Old data counts for less.** The research quality stage checks how old each snapshot is against a setting in `config.py`. If the data is stale, the quality score is halved instead of being treated as current.

## What's next

1. Replace `MockEquitiesAdapter` with a real, licensed data feed.
2. Build proper technical, fundamental and risk checks to replace the simple versions in the filter stages now.
3. Build the news, institutional activity, macro and sector stages, so the placeholders can go.
4. Add a step that compares the arguments for and against each shortlisted stock and ranks the final list.
