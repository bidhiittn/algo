#!/usr/bin/env python3
"""Acquire free FRED macro series and publicly accessible Yahoo Finance market data.

Secrets are read from FRED_API_KEY in the environment or local .env file.
Raw outputs are local, git-ignored, and never committed by this script.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "macro"
FRED_BASE = "https://api.stlouisfed.org/fred"

FRED_SERIES = {
    "VIXCLS": "VIX volatility index",
    "DGS2": "US Treasury 2-year constant maturity rate",
    "DGS10": "US Treasury 10-year constant maturity rate",
    "DFII10": "US 10-year inflation-indexed Treasury real yield",
    "DFF": "Effective federal funds rate",
    "CPIAUCSL": "Consumer Price Index for All Urban Consumers, seasonally adjusted",
    "WALCL": "Federal Reserve total assets",
}
YAHOO_SYMBOLS = {
    "DX-Y.NYB": "US Dollar Index",
    "ES=F": "E-mini S&P 500 continuous futures proxy",
    "NQ=F": "E-mini Nasdaq-100 continuous futures proxy",
}


def fred_get(path: str, params: dict, api_key: str) -> dict:
    p = dict(params, api_key=api_key, file_type="json")
    response = requests.get(f"{FRED_BASE}/{path}", params=p, timeout=45)
    response.raise_for_status()
    return response.json()


def acquire_fred(series_id: str, label: str, start: str, end: str, api_key: str) -> dict:
    series_meta = fred_get("series", {"series_id": series_id}, api_key)["seriess"][0]
    all_rows: list[dict] = []
    offset = 0
    while True:
        payload = fred_get(
            "series/observations",
            {
                "series_id": series_id,
                "observation_start": start,
                "observation_end": end,
                "sort_order": "asc",
                "limit": 100000,
                "offset": offset,
            },
            api_key,
        )
        rows = payload.get("observations", [])
        all_rows.extend(rows)
        if len(rows) < 100000:
            break
        offset += len(rows)
        time.sleep(0.25)

    target = OUT / "raw" / "fred" / f"{series_id}.csv"
    target.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(all_rows)
    if not frame.empty:
        frame.to_csv(target, index=False)
    else:
        frame = pd.DataFrame(columns=["date", "value", "realtime_start", "realtime_end"])
        frame.to_csv(target, index=False)

    return {
        "provider": "FRED",
        "series_id": series_id,
        "description": label,
        "title": series_meta.get("title"),
        "frequency": series_meta.get("frequency"),
        "units": series_meta.get("units"),
        "observation_start_requested": start,
        "observation_end_requested": end,
        "rows_returned": len(all_rows),
        "first_observation": all_rows[0].get("date") if all_rows else None,
        "last_observation": all_rows[-1].get("date") if all_rows else None,
        "file": str(target.relative_to(ROOT)),
        "notes": "Observation date is not necessarily publication/availability time; use point-in-time vintages for strict backtests.",
    }


def acquire_yahoo(symbol: str, label: str, start: str, end: str, intraday_period: str) -> list[dict]:
    try:
        import yfinance as yf
    except ImportError as exc:
        raise RuntimeError("Install yfinance from requirements-macro.txt") from exc

    results = []
    ticker = yf.Ticker(symbol)
    for interval, kwargs in [
        ("1d", {"start": start, "end": end}),
        ("15m", {"period": intraday_period}),
        ("5m", {"period": intraday_period}),
    ]:
        try:
            data = ticker.history(interval=interval, auto_adjust=False, actions=True, **kwargs)
            data = data.reset_index()
            target = OUT / "raw" / "yahoo" / f"{symbol.replace('=', '_').replace('-', '_')}_{interval}.csv"
            target.parent.mkdir(parents=True, exist_ok=True)
            data.to_csv(target, index=False)
            time_col = "Datetime" if "Datetime" in data.columns else "Date" if "Date" in data.columns else None
            first = str(data[time_col].iloc[0]) if time_col and len(data) else None
            last = str(data[time_col].iloc[-1]) if time_col and len(data) else None
            results.append({
                "provider": "Yahoo Finance via yfinance (unofficial access)",
                "symbol": symbol,
                "description": label,
                "interval": interval,
                "rows_returned": int(len(data)),
                "first_timestamp_returned": first,
                "last_timestamp_returned": last,
                "file": str(target.relative_to(ROOT)),
                "status": "returned_data" if len(data) else "empty_response",
                "notes": "Verify provider terms, session timezone, contract rolls and actual historical coverage.",
            })
        except Exception as exc:  # provider failures must be visible in the summary
            results.append({
                "provider": "Yahoo Finance via yfinance (unofficial access)",
                "symbol": symbol,
                "description": label,
                "interval": interval,
                "rows_returned": 0,
                "status": "failed",
                "error": f"{type(exc).__name__}: {exc}",
            })
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2022-09-01", help="Inclusive historical start date (YYYY-MM-DD)")
    parser.add_argument("--end", default=datetime.now(timezone.utc).date().isoformat(), help="End date (YYYY-MM-DD)")
    parser.add_argument("--intraday-period", default="60d", help="Yahoo intraday period; provider limits apply")
    args = parser.parse_args()

    api_key = os.getenv("FRED_API_KEY", "").strip()
    if not api_key or api_key == "PASTE_YOUR_FRED_KEY_HERE":
        print("ERROR: Set FRED_API_KEY in .env or environment.", file=sys.stderr)
        return 2

    OUT.mkdir(parents=True, exist_ok=True)
    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "requested_start": args.start,
        "requested_end": args.end,
        "fred": [],
        "yahoo": [],
        "warnings": [
            "No data are synthesized or interpolated.",
            "FRED observation dates are not publication timestamps.",
            "Yahoo intraday history may not cover the requested multi-year period.",
            "Yahoo continuous futures require roll and session validation.",
        ],
    }

    for sid, label in FRED_SERIES.items():
        try:
            summary["fred"].append(acquire_fred(sid, label, args.start, args.end, api_key))
            print(f"FRED {sid}: acquired")
        except Exception as exc:
            summary["fred"].append({"series_id": sid, "status": "failed", "error": f"{type(exc).__name__}: {exc}"})
            print(f"FRED {sid}: FAILED — {exc}", file=sys.stderr)

    for symbol, label in YAHOO_SYMBOLS.items():
        summary["yahoo"].extend(acquire_yahoo(symbol, label, args.start, args.end, args.intraday_period))
        print(f"Yahoo {symbol}: acquisition attempted")

    metadata = OUT / "metadata"
    metadata.mkdir(parents=True, exist_ok=True)
    (metadata / "acquisition_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    register_rows = []
    for item in summary["fred"] + summary["yahoo"]:
        register_rows.append({k: item.get(k) for k in (
            "provider", "series_id", "symbol", "description", "frequency", "interval",
            "rows_returned", "first_observation", "last_observation",
            "first_timestamp_returned", "last_timestamp_returned", "file", "status", "error", "notes"
        )})
    pd.DataFrame(register_rows).to_csv(metadata / "source_register.csv", index=False)

    print(f"Summary written: {metadata / 'acquisition_summary.json'}")
    failures = sum(1 for x in summary["fred"] if x.get("status") == "failed")
    failures += sum(1 for x in summary["yahoo"] if x.get("status") == "failed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
