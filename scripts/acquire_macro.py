#!/usr/bin/env python3
"""Acquire raw FRED and Yahoo Finance series without inventing coverage.

Reads FRED_API_KEY from the process environment or a local .env file.
Never writes credentials to outputs. Publication availability is left unknown
unless independently verified; observation dates are not release timestamps.
"""
from __future__ import annotations
import csv, json, os, time
from datetime import datetime, timezone
from pathlib import Path
import requests
from dotenv import load_dotenv

load_dotenv()
ROOT = Path(os.getenv("DATA_DIR", "./data")) / "BTCUSDT_MACRO_DATA"
FRED = "https://api.stlouisfed.org/fred"
SERIES = {
    "VIX": ("VIXCLS", "daily"), "TREASURY_2Y": ("DGS2", "daily"),
    "TREASURY_10Y": ("DGS10", "daily"), "REAL_YIELD_10Y": ("DFII10", "daily"),
    "FED_FUNDS": ("DFF", "daily"), "CPI": ("CPIAUCSL", "monthly"),
    "FED_BALANCE_SHEET": ("WALCL", "weekly"),
}
YAHOO = {"DXY": "DX-Y.NYB", "ES": "ES=F", "NQ": "NQ=F"}

def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def request_json(url, params, retries=5):
    for attempt in range(retries):
        try:
            response = requests.get(url, params=params, timeout=45)
            if response.status_code == 429 or response.status_code >= 500:
                raise requests.HTTPError(f"retryable HTTP {response.status_code}")
            response.raise_for_status()
            payload = response.json()
            if "error_code" in payload:
                raise RuntimeError(payload.get("error_message", "FRED API error"))
            return payload
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(min(2 ** attempt, 30))

def save_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

def acquire_fred(api_key):
    for folder, (sid, freq) in SERIES.items():
        out = ROOT / "01_RAW" / folder
        base = {"series_id": sid, "api_key": api_key, "file_type": "json"}
        retrieved = utc_now()
        obs = request_json(f"{FRED}/series/observations",
            {**base, "observation_start": "1900-01-01",
             "observation_end": datetime.now(timezone.utc).date().isoformat()})
        meta = request_json(f"{FRED}/series", base)
        vintages = request_json(f"{FRED}/series/vintagedates", base)
        release = request_json(f"{FRED}/series/release", base)
        release_dates = request_json(f"{FRED}/series/release/dates",
            {**base, "include_release_dates_with_no_data": "true"})
        for suffix, payload in [("observations", obs), ("metadata", meta),
             ("vintage_dates", vintages), ("release", release),
             ("release_dates", release_dates)]:
            save_json(out / f"{sid}_{suffix}.json", payload)
        rows = obs.get("observations", [])
        fields = ["original_observation_timestamp","original_timezone","utc_timestamp",
          "observation_frequency","value","publication_timestamp","available_at_utc",
          "retrieval_timestamp_utc","source","vintage_revision_info"]
        with (out / f"{sid}_observations.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
            for row in rows:
                w.writerow({"original_observation_timestamp": row.get("date"),
                  "original_timezone": "date_only_source_reference", "utc_timestamp": "",
                  "observation_frequency": freq, "value": row.get("value"),
                  "publication_timestamp": "", "available_at_utc": "",
                  "retrieval_timestamp_utc": retrieved, "source": "FRED",
                  "vintage_revision_info": row.get("realtime_start", "")})
        print(f"FRED {sid}: {len(rows)} rows; exact availability remains unasserted pending release-time mapping")

def acquire_yahoo():
    import yfinance as yf
    for folder, ticker in YAHOO.items():
        for interval in ("5m", "15m"):
            retrieved = utc_now()
            frame = yf.download(ticker, period="max", interval=interval, auto_adjust=False,
                prepost=False, progress=False, threads=False)
            out = ROOT / "01_RAW" / folder; out.mkdir(parents=True, exist_ok=True)
            safe = ticker.replace("=","_").replace(".","_")
            frame.to_csv(out / f"{safe}_{interval}.csv")
            idx = frame.index
            coverage = {"symbol": ticker, "interval": interval,
              "retrieval_timestamp_utc": retrieved, "rows": int(len(frame)),
              "first_timestamp": str(idx.min()) if len(idx) else None,
              "last_timestamp": str(idx.max()) if len(idx) else None,
              "timezone": str(getattr(idx, "tz", None)), "provider": "Yahoo Finance",
              "note": "Actual returned coverage only; no missing history is fabricated."}
            save_json(out / f"{safe}_{interval}_coverage.json", coverage)
            print(json.dumps(coverage))

def main():
    key = os.getenv("FRED_API_KEY")
    if not key:
        raise SystemExit("FRED_API_KEY is not set. Add a rotated key to local .env or environment.")
    for d in ["01_RAW","02_PROCESSED/MACRO_5M","02_PROCESSED/MACRO_15M",
      "02_PROCESSED/MACRO_DAILY","02_PROCESSED/MACRO_MONTHLY",
      "02_PROCESSED/DERIVED_FEATURES","03_METADATA","04_VALIDATION","05_DOCUMENTATION"]:
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    acquire_fred(key)
    acquire_yahoo()
    print(f"Raw acquisition complete. Output: {ROOT.resolve()}")
    print("Publication/available_at timestamps remain blank until independently verified.")

if __name__ == "__main__":
    main()
