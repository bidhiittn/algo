# algo — BTCUSDT Quant Research

This repository contains the BTCUSDT research infrastructure. The existing five-engine forecasting algorithm is intentionally out of scope for the data-ingestion/backtest-station work.

## Safety and research invariants

- Do not modify, retrain, tune, or replace the five-engine algorithm in this workstream.
- Preserve raw provider responses separately from processed features.
- Do not fabricate missing observations, candles, timestamps, publication times, or consensus estimates.
- Align macro observations by \`available_at_utc\`, never by reference-period date alone.
- Do not forward-fill before availability; do not backfill or use centered windows.
- Do not commit API keys, local data, uploaded archives, or generated outputs.
- No paid provider or subscription is used or authorized by this project.

## Quick start

\`\`\`bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Set FRED_API_KEY in .env locally; do not commit it.
python scripts/acquire_macro.py
streamlit run app.py
\`\`\`

## CSV market-data interpreter

The Backtest Station accepts individual CSV files and ZIP archives. Individual CSV uploads are interpreted read-only and can be downloaded in normalized form.

The supported BTCUSDT 15-minute export schema is:

\`\`\`csv
time,open,high,low,close,volume_coin,trades
2022-12-02 00:00:00,16977.37,16983.96,16953.07,16959.92,1222.58242,19553
\`\`\`

The parser maps \`time\` to \`timestamp\`, \`volume_coin\` to \`volume\`, and retains \`trades\`. It validates OHLC values, infers the instrument from the filename and timeframe from timestamp spacing, and reports row count, UTC coverage, modal interval, gaps, duplicate timestamps, and sort order. It never fills missing candles or silently removes duplicates/reorders rows.

Naive timestamps in the provided export have no timezone marker. The default is to localize them to UTC; the selected assumption is recorded in the manifest. Select another timezone in the UI or use \`--timezone\` when the source timezone is known to differ.

Run from the repository root:

\`\`\`bash
python scripts/interpret_market_csv.py path/to/BTCUSDT_crypto_15m.csv
python scripts/interpret_market_csv.py path/to/input.csv --timezone UTC --output normalized.csv --manifest manifest.json
streamlit run app.py
\`\`\`

For development tests, install \`requirements-dev.txt\` and run \`python -m pytest\`.

## Data layout and sequential integrity

Local datasets and archives are excluded from Git by \`.gitignore\`. Keep original uploaded ZIPs in private/restricted object storage or a GitHub Release asset after checking repository access; do not put large archives in ordinary Git history.

See \`docs/INTEGRATION_GUIDE.md\` and \`docs/DATA_DICTIONARY.md\`. Raw macro series' reference dates are not their release dates. Where exact historical publication times or vintages cannot be established, availability remains unknown and those rows are excluded from point-in-time joins.

## Current branch

Data engineering and Backtest Station scaffolding are developed on \`data-ingestion/backtest-station\`. No changes to the live algorithm are intended.
