# Data dictionary

All timestamps are ISO-8601 UTC where known. Null means unknown/unverified, not midnight or an inferred value.

| Field | Meaning |
|---|---|
| original_observation_timestamp | Provider's original date/time string |
| original_timezone | Provider timezone or explicit date-only convention |
| utc_timestamp | Normalized observation timestamp, if unambiguous |
| observation_frequency | 5m, 15m, 1d, 1w, or 1mo |
| publication_timestamp | Verified release timestamp in UTC |
| available_at_utc | Earliest verified time the observation could be consumed |
| retrieval_timestamp_utc | Exact acquisition time in UTC |
| source | FRED, ALFRED, YAHOO_FINANCE, or EXISTING_PROJECT_DATA |
| vintage_revision_info | Vintage date / revision status, where supplied |
| is_forward_filled | Explicit indicator for any post-availability carry-forward |
| staleness_age | Age of a carried-forward value at forecast origin |

Raw files are immutable source snapshots. Processed features must retain source lineage and be generated only from records legally available at the forecast origin.
