# User-supplied archive transfer

## Source archives currently staged in the ChatGPT work session

| Archive | Bytes | SHA-256 |
|---|---:|---|
| DATASTACK4BTCUSDT.zip | 353,045,154 | 13637c0fe9093f445025a67c889a49ee2241aca0fb19265e724247027a888822 |
| Data.zip | 427,616,840 | 3b4af563c562a82808c9ab23339ed7e7930ec2736794abb77c8dbb10c63e0a0b |

The combined 780,661,994 bytes cannot be committed as ordinary Git blobs: each archive is larger than GitHub's 100 MiB regular Git file limit. The connected GitHub workflow available here can create text blobs/commits but does not expose a Git LFS object upload or GitHub Release asset upload action. Therefore this branch stores the exact inventory, manifest, and checksums, not the binary ZIP payloads. It would be misleading to add Git LFS pointer stubs without uploading the corresponding LFS objects.

## Recommended transfer from a machine that has the original archives

Install Git LFS and clone this branch, then track the source archives:

```bash
git lfs install
git clone --branch data-ingestion/backtest-station https://github.com/bidhiittn/algo.git
cd algo
git lfs track "data/raw-archives/*.zip"
mkdir -p data/raw-archives
# Copy DATASTACK4BTCUSDT.zip and Data.zip into data/raw-archives/
sha256sum data/raw-archives/*.zip
git add .gitattributes data/raw-archives/
git commit -m "Add source market data archives via Git LFS"
git push origin data-ingestion/backtest-station
```

Compare the SHA-256 values with `data/manifests/SHA256SUMS` before committing. Git LFS storage and bandwidth quotas may apply. Do not put API keys or credentials in this repository.

## Archive contents

See `data/manifests/UPLOAD_INVENTORY.md` and `data/manifests/UPLOAD_MANIFEST.csv`. Exact duplicate payloads were identified in both archives. Keep original archives immutable; deduplicate only in a derived copy with a logged mapping.
