#!/usr/bin/env python3
"""Read-only interpreter for BTCUSDT-style OHLCV CSV exports."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path
import numpy as np
import pandas as pd

ALIASES = {
    "timestamp": ("time", "timestamp", "datetime", "date", "ts", "open_time", "utc_timestamp"),
    "open": ("open", "o"), "high": ("high", "h"),
    "low": ("low", "l"), "close": ("close", "c"),
    "volume": ("volume", "volume_coin", "base_volume", "vol"),
    "trades": ("trades", "trade_count", "n_trades", "number_of_trades"),
}
REQUIRED = ("timestamp", "open", "high", "low", "close")

class CSVInterpretationError(ValueError):
    pass

def interpret_csv(source, timestamp_timezone="UTC"):
    source = Path(source)
    raw = pd.read_csv(source, low_memory=False)
    if raw.empty:
        raise CSVInterpretationError("CSV contains no data rows.")
    cols = {str(c).strip().lower(): str(c) for c in raw.columns}
    mapping = {}
    for target, aliases in ALIASES.items():
        for alias in aliases:
            if alias in cols:
                mapping[target] = cols[alias]
                break
    missing = [c for c in REQUIRED if c not in mapping]
    if missing:
        raise CSVInterpretationError("Missing required columns: " + ", ".join(missing))
    ts = pd.to_datetime(raw[mapping["timestamp"]], errors="coerce")
    if ts.isna().any():
        raise CSVInterpretationError(f"{int(ts.isna().sum())} invalid timestamps.")
    if ts.dt.tz is None:
        ts = ts.dt.tz_localize(timestamp_timezone, ambiguous="raise", nonexistent="raise")
        tz_note = f"Naive timestamps localized to {timestamp_timezone}."
    else:
        tz_note = "Source timestamps included timezone information."
    out = pd.DataFrame({"timestamp": ts.dt.tz_convert("UTC")})
    for c in ("open", "high", "low", "close", "volume", "trades"):
        if c in mapping:
            out[c] = pd.to_numeric(raw[mapping[c]], errors="coerce")
    out["source_row"] = raw.index + 2
    prices = out[["open", "high", "low", "close"]]
    invalid = ~np.isfinite(prices).all(axis=1)
    if invalid.any():
        raise CSVInterpretationError(f"{int(invalid.sum())} rows have missing/non-numeric OHLC.")
    bad = ((out.high < out.low) | (out.open < out.low) | (out.open > out.high)
           | (out.close < out.low) | (out.close > out.high) | (prices <= 0).any(axis=1))
    if bad.any():
        raise CSVInterpretationError(f"{int(bad.sum())} OHLC/positive-price violations; source rows {out.loc[bad, 'source_row'].head(10).tolist()}.")
    for c in ("volume", "trades"):
        if c in out and (out[c].dropna() < 0).any():
            raise CSVInterpretationError(f"{c} contains negative values.")
    ordered = out.timestamp.sort_values()
    diffs = ordered.diff().dropna()
    positive = diffs[diffs > pd.Timedelta(0)]
    modal = positive.mode().iloc[0] if not positive.empty else None
    seconds = int(modal.total_seconds()) if modal is not None else None
    tf = {60:"1m",300:"5m",900:"15m",1800:"30m",3600:"1h",14400:"4h",86400:"1d"}.get(seconds)
    if tf is None and seconds and seconds > 0:
        tf = f"{seconds // 60}m" if seconds % 60 == 0 else f"{seconds}s"
    match = re.search(r"(BTCUSDT|ETHUSDT|NQ|ES|QQQ|GLD)", source.name.upper())
    dup = int(out.timestamp.duplicated().sum())
    sorted_ok = bool(out.timestamp.is_monotonic_increasing)
    gaps = int((positive > modal * 1.5).sum()) if modal is not None else 0
    warnings = []
    if dup: warnings.append("Duplicate timestamps detected; rows retained.")
    if not sorted_ok: warnings.append("Timestamps are not sorted; rows retained in source order.")
    if gaps: warnings.append("Missing intervals detected; no candles fabricated.")
    report = {
        "source_file": source.name, "format": "ohlcv_csv",
        "instrument": match.group(1) if match else None, "timeframe": tf,
        "rows": len(out), "start_utc": out.timestamp.min().isoformat(),
        "end_utc": out.timestamp.max().isoformat(), "source_columns": list(raw.columns),
        "column_mapping": mapping, "timestamp_note": tz_note,
        "duplicate_timestamps": dup, "timestamps_sorted": sorted_ok,
        "modal_interval_seconds": seconds, "gaps_over_1_5x_modal_interval": gaps,
        "warnings": warnings,
    }
    return out, report

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--timezone", default="UTC", help="Timezone for naive source timestamps.")
    p.add_argument("--output", type=Path)
    p.add_argument("--manifest", type=Path)
    a = p.parse_args()
    try:
        data, report = interpret_csv(a.csv, a.timezone)
    except Exception as exc:
        p.error(str(exc))
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        data.to_csv(a.output, index=False)
    if a.manifest:
        a.manifest.parent.mkdir(parents=True, exist_ok=True)
        a.manifest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
if __name__ == "__main__":
    main()
