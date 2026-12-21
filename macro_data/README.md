# BTCUSDT macro-data acquisition

This branch adds a reproducible, non-invasive acquisition scaffold. It does not modify the trading/forecasting engines.

## Sources and series

FRED: `VIXCLS`, `DGS2`, `DGS10`, `DFII10`, `DFF`, `CPIAUCSL`, `WALCL`.

Yahoo Finance symbols: `DX-Y.NYB`, `ES=F`, `NQ=F`. Yahoo access is unofficial through yfinance; availability, licensing, intraday history and rate limits are not guaranteed. Existing project ES data should take precedence when supplied and validated.

## Setup

1. Create a FRED API key at https://fredaccount.stlouisfed.org/apikeys.
2. Copy `.env.example` to `.env` and set `FRED_API_KEY`.
3. Install dependencies: `python -m pip install -r requirements-macro.txt`.
4. Run: `python scripts/acquire_macro.py --start 2022-09-01`.

Output is written under `data/macro/` and is intentionally git-ignored. Do not commit raw datasets or secrets.

## Important limitations

- FRED series are published at daily, weekly or monthly frequencies. They are not 5-minute observations.
- CPIAUCSL is a monthly index, not a real-time release-surprise series. Consensus estimates are not supplied by this pipeline.
- FRED observations are saved with observation dates and realtime fields, but this alone is not a complete point-in-time vintage archive. For strict historical replay, obtain and retain ALFRED vintage snapshots and exact release timestamps.
- Yahoo Finance intraday history is generally limited (commonly about 60 days for 5m/15m intervals). The script records returned coverage; it does not fabricate older bars. Daily data are requested separately.
- Yahoo continuous futures symbols may roll contracts. Do not calculate returns across unadjusted roll discontinuities without a documented adjustment policy.
- No macro series is automatically forward-filled onto BTC forecast origins. That must happen in a separate point-in-time alignment step using actual publication/availability timestamps.

## Outputs

- `data/macro/raw/fred/<series>.csv`
- `data/macro/raw/yahoo/<symbol>_<interval>.csv`
- `data/macro/metadata/source_register.csv`
- `data/macro/metadata/acquisition_summary.json`

This is acquisition scaffolding, not proof that all requested history is available. Review the summary and provider limitations before research use.
