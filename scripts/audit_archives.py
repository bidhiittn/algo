#!/usr/bin/env python3
"""Profile CSV/Parquet members inside the project's source ZIP archives.

This is a read-only first-pass schema audit: it does not extract, rewrite,
deduplicate, or modify the original archives. It samples CSV rows so the
initial report is quick and safe to run on a desktop machine.
"""
from __future__ import annotations

import csv
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = [
    ROOT / "data" / "raw-archives" / "DATASTACK4BTCUSDT.zip",
    ROOT / "data" / "raw-archives" / "Data.zip",
]
OUTPUT = ROOT / "artifacts" / "archive_schema_audit.json"
SAMPLE_ROWS = 5000
TIMESTAMP_NAMES = {
    "time", "timestamp", "datetime", "date", "ts", "event_time",
    "open_time", "start_time", "time_utc", "timestamp_utc",
}


def profile_csv(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> dict:
    result = {
        "member": info.filename,
        "kind": "csv",
        "uncompressed_bytes": info.file_size,
        "sample_limit": SAMPLE_ROWS,
    }
    with zf.open(info, "r") as raw:
        text = io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline="")
        reader = csv.DictReader(text)
        columns = reader.fieldnames or []
        result["columns"] = columns
        result["sampled_rows"] = 0
        result["blank_values_in_sample"] = {}
        result["timestamp_candidates"] = [
            name for name in columns if name and name.strip().lower() in TIMESTAMP_NAMES
        ]
        blank_counts: Counter[str] = Counter()
        first_values: dict[str, str] = {}
        last_values: dict[str, str] = {}
        for row in reader:
            result["sampled_rows"] += 1
            for key, value in row.items():
                if key is None:
                    continue
                if value is None or not value.strip():
                    blank_counts[key] += 1
            for key in result["timestamp_candidates"]:
                value = row.get(key)
                if value and value.strip():
                    first_values.setdefault(key, value.strip())
                    last_values[key] = value.strip()
            if result["sampled_rows"] >= SAMPLE_ROWS:
                break
        result["blank_values_in_sample"] = dict(blank_counts)
        result["sample_first_timestamp_values"] = first_values
        result["sample_last_timestamp_values"] = last_values
    return result


def main() -> int:
    reports = []
    for archive in ARCHIVES:
        if not archive.is_file():
            print(f"ERROR: archive not found: {archive}", file=sys.stderr)
            return 2
        archive_report = {"archive": archive.name, "bytes": archive.stat().st_size, "members": []}
        with zipfile.ZipFile(archive) as zf:
            infos = [item for item in zf.infolist() if not item.is_dir()]
            archive_report["entry_count"] = len(infos)
            archive_report["unsafe_paths"] = [
                item.filename for item in infos
                if PurePosixPath(item.filename).is_absolute()
                or ".." in PurePosixPath(item.filename).parts
                or "\\" in item.filename
            ]
            archive_report["encrypted_entries"] = [
                item.filename for item in infos if item.flag_bits & 0x1
            ]
            for info in infos:
                name = info.filename.lower()
                if name.startswith("__macosx/") or "/._" in name or name.rsplit("/", 1)[-1].startswith("._"):
                    continue
                if name.endswith(".csv"):
                    archive_report["members"].append(profile_csv(zf, info))
                elif name.endswith(".parquet"):
                    archive_report["members"].append({
                        "member": info.filename,
                        "kind": "parquet",
                        "uncompressed_bytes": info.file_size,
                        "note": "Schema inspection requires a Parquet reader (pyarrow).",
                    })
                else:
                    archive_report["members"].append({
                        "member": info.filename,
                        "kind": "other",
                        "uncompressed_bytes": info.file_size,
                    })
        reports.append(archive_report)
        print(f"Profiled {archive.name}: {len(archive_report['members'])} non-metadata members")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps({
        "sample_rows_per_csv": SAMPLE_ROWS,
        "archives": reports,
        "limitations": [
            "CSV results are sampled, not a full-row validation.",
            "No files were extracted or modified.",
            "Parquet schemas are not inspected by this script.",
            "Timestamp strings are reported as stored; no timezone is inferred.",
        ],
    }, indent=2), encoding="utf-8")
    print(f"Audit report written to: {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
