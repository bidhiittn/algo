# BTCUSDT Project Data Upload Inventory

Generated from the two user-supplied ZIP archives. Source archives are left unchanged.

## Source archives

| Archive | Compressed size | Uncompressed entries total | Data entries (excluding folders/macOS sidecars) |
|---|---:|---:|---:|
| `DATASTACK4BTCUSDT.zip` | 353,045,154 bytes | 1,145,885,369 bytes | 15 |
| `Data.zip` | 427,616,840 bytes | 2,186,249,601 bytes | 30 |

Combined compressed size: 780,661,994 bytes. Combined uncompressed archive content: 3,332,134,970 bytes.

## BTCUSDT archive (`DATASTACK4BTCUSDT.zip`)

All CSV files use columns `time, open, high, low, close, volume_coin, trades`.

| File | Rows | First timestamp | Last timestamp |
|---|---:|---|---|
| `BTCUSDT_crypto_5m_2023-01-02_2026-12-19.csv` | 416,699 | 2023-01-02 00:00:00 | 2026-12-18 23:55:00 |
| `BTCUSDT_crypto_15m_2020-01-01_2023-02-01.csv` | 108,135 | 2020-01-01 00:00:00 | 2023-02-01 23:45:00 |
| `BTCUSDT_crypto_5m_2019-12-02_2022-12-28.csv` | 322,957 | 2019-12-02 00:00:00 | 2022-12-28 23:55:00 |
| `BTCUSDT_crypto_5m_2020-01-01_2023-02-01.csv` | 324,397 | 2020-01-01 00:00:00 | 2023-02-01 23:55:00 |
| `BTCUSDT_crypto_1m_2023-01-02_2026-12-19.csv` | 2,083,491 | 2023-01-02 00:00:00 | 2026-12-18 23:59:00 |
| `BTCUSDT_crypto_1m_2022-09-01_2026-12-16.csv` | 2,254,851 | 2022-09-01 00:00:00 | 2026-12-14 23:59:00 |
| `BTCUSDT_crypto_1m_2022-08-31_2026-12-16.csv` | 2,256,291 | 2022-08-31 00:00:00 | 2026-12-14 23:59:00 |
| `BTCUSDT_crypto_15m_2023-12-31_2026-12-18.csv` | 103,870 | 2023-12-31 00:00:00 | 2026-12-16 23:45:00 |
| `BTCUSDT_crypto_1m_2021-12-27_2026-09-01.csv` | 2,462,248 | 2021-12-27 00:00:00 | 2026-09-01 23:59:00 |
| `BTCUSDT_crypto_15m_2020-12-01_2023-12-31.csv` | 107,996 | 2020-12-01 00:00:00 | 2023-12-31 23:45:00 |
| `BTCUSDT_crypto_15m_2019-12-02_2022-12-28.csv` | 107,655 | 2019-12-02 00:00:00 | 2022-12-28 23:45:00 |
| `BTCUSDT_crypto_15m_2023-01-02_2026-12-19.csv` | 138,900 | 2023-01-02 00:00:00 | 2026-12-18 23:45:00 |
| `BTCUSDT_crypto_1m_2020-01-01_2023-02-06.csv` | 1,629,172 | 2020-01-01 00:00:00 | 2023-02-06 23:59:00 |

There are 15 non-directory data entries but only 13 unique payloads: the 1-minute file `BTCUSDT_crypto_1m_2023-01-02_2026-12-19.csv` appears three times with identical size and CRC (the base filename and `(1)` / `(2)` copies).

## Futures/options archive (`Data.zip`)

| File | Rows | First timestamp | Last timestamp |
|---|---:|---|---|
| `futures_NQ.F_30s.csv` | 737,380 | 2025-09-19T00:00:00Z | 2026-10-16T20:59:30Z |
| `futures_ES.F_tick.csv` | 2,494,355 | 2026-10-09T00:00:00.032607Z | 2026-10-16T20:59:56.759800Z |
| `futures_ES.F_30s.csv` | 738,011 | 2025-09-19T00:00:00Z | 2026-10-16T20:59:30Z |
| `futures_NQ.F_15s.csv` | 1,462,196 | 2025-09-19T00:00:00Z | 2026-10-16T20:59:45Z |
| `futures_NQ.F_15m.csv` | 143,180 | 2020-09-16T00:00:00Z | 2026-10-16T20:45:00Z |
| `options_QQQ_3m (1).csv` | 1,638,667 | 2026-09-01T13:30:00Z | 2026-09-30T20:15:00Z |
| `futures_NQ.F_5m.csv` | 429,503 | 2020-09-16T00:00:00Z | 2026-10-16T20:55:00Z |
| `options_QQQ_3m (2).csv` | 1,478,750 | 2026-08-03T13:30:00Z | 2026-08-28T20:12:00Z |
| `options_QQQ_3m (3).csv` | 1,897,621 | 2026-07-01T13:30:00Z | 2026-07-30T20:39:00Z |
| `futures_NQ.F_30m.csv` | 71,702 | 2020-09-16T00:00:00Z | 2026-10-16T20:30:00Z |
| `options_QQQ_3m.csv` | 1,300,220 | 2026-10-01T13:30:00Z | 2026-10-20T20:12:00Z |
| `futures_NQ.F_1d.csv` | 1,893 | 2020-09-16T00:00:00Z | 2026-10-16T00:00:00Z |
| `futures_ES.F_15s.csv` | 1,459,918 | 2025-09-19T00:00:00Z | 2026-10-16T20:59:45Z |
| `options_GLD_3m.csv` | 2,423,820 | 2026-05-01T13:30:00Z | 2026-10-20T20:12:00Z |

These CSVs contain futures bars/ticks and QQQ/GLD option bars. One unique NQ 1-minute Parquet payload is also present (three identical copies); it has not been schema-inspected because a Parquet reader is not installed in this environment.

The archive has 30 data entries but 15 unique payloads after exact duplicate removal, plus `__MACOSX` metadata sidecars. Exact duplicate groups include repeated ES 30-second bars, ES 15-second bars, ES tick data, NQ 15-second bars, NQ 30-second bars, and NQ 1-minute Parquet data.

## Repository handling notes

- Preserve the original ZIPs byte-for-byte as source artifacts; do not unpack them into ordinary Git history.
- Both source ZIPs exceed GitHub's 100 MB regular Git object limit. Store them as Git LFS objects or GitHub Release assets, then keep a small manifest and retrieval instructions in the repository.
- The archive inventory is not a full data-quality audit. It records headers, row counts, and first/last timestamps only; it does not certify every row, timestamp, rollover, or market-session value.
- The FRED/Yahoo macro datasets specified in the project directive are not present in these two archives and still need a separate acquisition run.