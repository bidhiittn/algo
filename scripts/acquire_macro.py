import csv
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("FRED_API_KEY")
if not API_KEY:
    raise SystemExit("FRED_API_KEY missing. Add your rotated key to .env.")

START = "2022-01-01"
END = datetime.now(timezone.utc).date().isoformat()
ROOT = Path("data/BTCUSDT_MACRO_DATA/01_RAW")
BASE = "https://api.stlouisfed.org/fred"

SERIES = {
    "VIX": "VIXCLS",
    "TREASURY_2Y": "DGS2",
    "TREASURY_10Y": "DGS10",
    "REAL_YIELD_10Y": "DFII10",
    "FED_FUNDS": "DFF",
    "CPI": "CPIAUCSL",
    "FED_BALANCE_SHEET": "WALCL",
}

def get_json(endpoint, params):
    params = {
        **params,
        "api_key": API_KEY,
        "file_type": "json",
    }
    for attempt in range(5):
        try:
            response = requests.get(
                f"{BASE}/{endpoint}",
                params=params,
                timeout=45,
            )
            response.raise_for_status()
            payload = response.json()
            if "error_code" in payload:
                raise RuntimeError(payload.get("error_message"))
            return payload
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)

def save_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )

def main():
    retrieved = datetime.now(timezone.utc).isoformat()
    manifest = []

    for name, series_id in SERIES.items():
        folder = ROOT / name
        folder.mkdir(parents=True, exist_ok=True)

        params = {
            "series_id": series_id,
            "observation_start": START,
            "observation_end": END,
            "limit": 100000,
            "sort_order": "asc",
        }

        observations = get_json("series/observations", params)
        metadata = get_json(
            "series",
            {"series_id": series_id},
        )
        vintages = get_json(
            "series/vintagedates",
            {"series_id": series_id},
        )

        rows = observations.get("observations", [])

        save_json(folder / f"{series_id}_observations.json", observations)
        save_json(folder / f"{series_id}_metadata.json", metadata)
        save_json(folder / f"{series_id}_vintage_dates.json", vintages)

        csv_path = folder / f"{series_id}.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "date",
                    "series_id",
                    "value",
                    "realtime_start",
                    "realtime_end",
                    "retrieved_at_utc",
                    "source",
                ],
            )
            writer.writeheader()
            for row in rows:
                writer.writerow({
                    "date": row.get("date"),
                    "series_id": series_id,
                    "value": row.get("value"),
                    "realtime_start": row.get("realtime_start"),
                    "realtime_end": row.get("realtime_end"),
                    "retrieved_at_utc": retrieved,
                    "source": "FRED",
                })

        valid = [r for r in rows if r.get("value") not in ("", ".")]
        item = {
            "name": name,
            "series_id": series_id,
            "rows": len(rows),
            "valid_values": len(valid),
            "first_observation": rows[0].get("date") if rows else None,
            "last_observation": rows[-1].get("date") if rows else None,
            "csv": str(csv_path).replace("\\", "/"),
        }
        manifest.append(item)
        print(
            f"{series_id}: {len(rows):,} rows | "
            f"{item['first_observation']} -> {item['last_observation']}"
        )

    save_json(
        Path("data/BTCUSDT_MACRO_DATA/03_METADATA/fred_manifest.json"),
        {
            "source": "Federal Reserve Bank of St. Louis FRED API",
            "observation_start": START,
            "observation_end_requested": END,
            "retrieved_at_utc": retrieved,
            "series": manifest,
            "note": (
                "Observation dates are not publication timestamps. "
                "Use vintage/release information for point-in-time "
                "backtesting; do not assume values were available "
                "to a strategy on the observation date."
            ),
        },
    )

    print("\nFRED acquisition complete.")
    print("Output: data/BTCUSDT_MACRO_DATA/")

if __name__ == "__main__":
    main()
