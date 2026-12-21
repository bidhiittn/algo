# Uploaded archive integrity audit

Verified locally from the two uploaded ZIP files on 2026-12-21. Both ZIP central directories and every compressed member passed `zipfile.testzip()`; no CRC failure was reported.

| Archive | Compressed bytes | Uncompressed bytes | Entries | SHA-256 |
|---|---:|---:|---:|---|
| DATASTACK4BTCUSDT.zip | 353,045,154 | 1,145,885,369 | 15 | `13637c0fe9093f445025a67c889a49ee2241aca0fb19265e724247027a888822` |
| Data.zip | 427,616,840 | 2,186,249,601 | 43 | `3b4af563c562a82808c9ab23339ed7e7930ec2736794abb77c8dbb10c63e0a0b` |

## Duplicate-content audit

- BTCUSDT archive: 15 files, 13 unique payloads. The same BTCUSDT 1-minute CSV appears three times byte-for-byte.
- Futures/options archive: 43 ZIP entries, of which 13 are macOS `__MACOSX` metadata entries and 30 are data files. Those 30 data files contain 15 unique payloads. Exact duplicate groups include ES 30-second bars (six copies), ES tick data (three), NQ 1-minute parquet (three), NQ 15-second bars (three), NQ 30-second bars (three), and ES 15-second bars (three).
- Original archives remain the authoritative immutable inputs. Do not delete duplicate entries from the source ZIPs; deduplicate only in a derived copy with a source-to-derived mapping.

## Transfer state

The repository branch contains inventory, manifest, checksums, and Git LFS instructions. It does **not** contain the two binary archives. Each archive exceeds GitHub's 100 MiB ordinary Git file limit. Git LFS tracking rules are now included, but the LFS payload transfer must be performed from a machine with the original ZIP files and Git LFS installed.

## Integrity boundaries

This audit validates archive integrity and duplicate payloads only. It does not validate candle schema, market session alignment, price continuity, option contract metadata, futures roll methodology, or timestamp semantics. Those require per-file parsing and domain-specific checks after the archives are staged in the repository's data transfer area.
