# Acquisition status

This branch initially contains acquisition tooling and documentation, not the 10 downloaded macro datasets.

The supplied ZIP archives are approximately 353 MB and 428 MB compressed. Their inventory is documented in the conversation deliverables; neither archive has been uploaded to this Git branch. They exceed GitHub's ordinary 100 MB per-file limit. Keep them outside normal Git history and transfer via approved large-file/object storage or a release asset workflow.

The FRED key previously pasted into the conversation must be rotated. The script reads only `FRED_API_KEY` from the local environment. No credential is stored in this repository.

The Yahoo Finance free intraday endpoint may return only recent history. The script records actual coverage and does not claim multi-year 5m/15m history when unavailable.

Historical publication timestamps and ALFRED vintages require additional verification. Rows with unknown availability are not eligible for point-in-time feature joins.
