# algo — BTCUSDT Quant Research

This repository contains the BTCUSDT research infrastructure. The existing five-engine forecasting algorithm is intentionally out of scope for the data-ingestion/backtest-station work.

## Safety and research invariants

- Do not modify, retrain, tune, or replace the five-engine algorithm in this workstream.
- Preserve raw provider responses separately from processed features.
- Do not fabricate missing observations, candles, timestamps, publication times, or consensus estimates.
- Align macro observations by `available_at_utc`, never by reference-period date alone.
- Do not forward-fill before availability; do not backfill or use centered windows.
- Do not commit API keys, local data, uploaded archives, or generated outputs.
- No paid provider or subscription is used or authorized by this project.

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Set FRED_API_KEY in .env locally; do not commit it.
python scripts/acquire_macro.py
streamlit run app.py
```

The acquisition script requires a valid FRED key in the environment. It loads `.env` when python-dotenv is installed, otherwise export the variable in your shell. Yahoo Finance intraday history is provider-limited; actual returned coverage is recorded rather than extrapolated.

## Data layout

The acquisition script creates `BTCUSDT_MACRO_DATA/` with raw, processed, metadata, validation, documentation, and script outputs. Local datasets and archives are excluded from Git by `.gitignore`. Keep the original uploaded ZIPs in private/restricted object storage or a GitHub Release asset after checking repository access; do not put 780+ MB archives in ordinary Git history.

## Backtest Station

Run `streamlit run app.py`, upload a ZIP, and inspect the safe archive inventory. The station rejects path traversal, encrypted entries, excessive expansion, and unsupported files. Metrics are computed only when recognized columns are present; the tool does not infer strategy semantics from arbitrary CSVs.

## Sequential integrity

See `docs/INTEGRATION_GUIDE.md` and `docs/DATA_DICTIONARY.md`. The raw macro series' reference dates are not their release dates. The pipeline records source observation dates and retrieval timestamps; where exact historical publication times or vintages cannot be established from the source, it marks availability as unknown and excludes those rows from point-in-time joins rather than guessing.

## Current branch

Data engineering and Backtest Station scaffolding are developed on `data-ingestion/backtest-station`. No changes to the live algorithm are intended.
