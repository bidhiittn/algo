"""Writes TIMESTAMP_AUDIT / DATA_QUALITY / MISSING_DATA / VINTAGE_AUDIT / HISTORICAL_COVERAGE from what is ACTUALLY on disk."""
import os, glob, pandas as pd, numpy as np
from common import ROOT
rows, dq, miss, cov = [], [], [], []
for p in sorted(glob.glob(f'{ROOT}/02_PROCESSED/MACRO_*/*_processed.csv')):
    d = pd.read_csv(p); sid = os.path.basename(p).split('_')[0]; a = pd.to_datetime(d.available_at_utc, utc=True); o = pd.to_datetime(d.utc_timestamp, utc=True); pub = pd.to_datetime(d.publication_timestamp, utc=True)
    rows.append(dict(dataset=sid, rows=len(d), available_before_observation=int((a < o).sum()), available_before_publication=int((a < pub).sum()), min_lag_hours=float(((a - o).dt.total_seconds() / 3600).min()), assertion='PASS' if (a >= o).all() and (a >= pub).all() else 'FAIL'))
    dq.append(dict(dataset=sid, rows=len(d), dup_obs=int(o.duplicated().sum()), nonmonotonic=int(not o.is_monotonic_increasing), nonfinite_values=int((~np.isfinite(d.value)).sum())))
    cov.append(dict(dataset=sid, first=o.min(), last=o.max(), rows=len(d), pct_of_2022_09_01_window=float(((o >= '2022-09-01').sum()))))
for p in glob.glob(f'{ROOT}/01_RAW/*/*_observations_raw.csv'):
    d = pd.read_csv(p); miss.append(dict(file=os.path.relpath(p, ROOT), placeholder_dot_values=int((d['value'].astype(str) == '.').sum()), rows=len(d)))
pd.DataFrame(rows).to_csv(f'{ROOT}/04_VALIDATION/TIMESTAMP_AUDIT.csv', index=False); pd.DataFrame(dq).to_csv(f'{ROOT}/04_VALIDATION/DATA_QUALITY_REPORT.csv', index=False)
pd.DataFrame(miss).to_csv(f'{ROOT}/04_VALIDATION/MISSING_DATA_REPORT.csv', index=False); pd.DataFrame(cov).to_csv(f'{ROOT}/03_METADATA/HISTORICAL_COVERAGE.csv', index=False)
v = []
for p in glob.glob(f'{ROOT}/01_RAW/*/*_alfred_all_vintages_raw.csv'):
    a = pd.read_csv(p); a['value'] = pd.to_numeric(a['value'], errors='coerce'); g = a.groupby('date').value.agg(['nunique', 'first', 'last']); v.append(dict(series=os.path.basename(p).split('_')[0], obs=len(g), obs_revised=int((g['nunique'] > 1).sum()), mean_abs_rev=float((g['last'] - g['first']).abs().mean())))
pd.DataFrame(v).to_csv(f'{ROOT}/04_VALIDATION/VINTAGE_AUDIT.csv', index=False); print('audit written')
