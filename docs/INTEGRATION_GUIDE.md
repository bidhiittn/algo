# Integration guide — point-in-time macro research

## Separation from the live model

This workstream is a research-data layer only. Do not import these features into the live five-engine algorithm. Future baseline-versus-macro experiments must use a separate experimental branch and preserve an unchanged baseline.

## Availability contract

A macro record may enter a forecast-origin dataset only when a verified `available_at_utc` is less than or equal to the forecast origin. Reference period / observation date is not publication time. If the exact release time or historical vintage is not verified, availability remains null and the record is excluded from causal joins.

- DXY, ES, NQ: intraday market data, subject to Yahoo Finance retention and session limitations.
- VIXCLS, DGS2, DGS10, DFII10, DFF: daily reference observations; source observation date alone is not a sufficient publication timestamp.
- WALCL: weekly reference period; use the actual H.4.1 release time before exposing a value.
- CPIAUCSL: monthly reference period; use ALFRED vintages / verified BLS release schedule. Never expose a month's value during that month merely because the observation is dated on its first day.

## Feature engineering

Only trailing, causal windows are permitted. Candidate features include returns, trailing realized volatility, momentum, yield changes, DGS10-DGS2 curve spread, CPI MoM/YoY changes, and WALCL trailing changes. Every feature must carry its source availability lineage. No centered windows, backward fill, or interpolation across future observations.

## Future ablation protocol

1. Freeze and hash the baseline five-engine code and data snapshot.
2. Create a distinct experimental branch from the same baseline commit.
3. Compare baseline vs. macro-conditioned variant on identical chronological splits.
4. Fit transforms only on each training window; use walk-forward evaluation.
5. Report calibration, directional metrics, drawdowns, transaction costs, sample sizes, and regime breakdowns.
6. Do not promote experimental changes without independent review and reproducibility.

## Known limitations

Yahoo Finance free intraday history is limited and may not cover the 2022-09-01 research start for 5m/15m bars. The acquisition report must use the actual returned first/last timestamps and row counts. Missing coverage must remain missing.
