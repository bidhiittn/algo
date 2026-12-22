"""Acquire the 7 FRED series (+metadata, release dates, vintages for CPIAUCSL/WALCL). Raw only; no transformation."""
import os, json, pandas as pd, datetime as dt
from common import ROOT, fred_key, get, utcnow
SERIES = [('VIXCLS', 'VIX'), ('DGS2', 'TREASURY_2Y'), ('DGS10', 'TREASURY_10Y'), ('DFII10', 'REAL_YIELD_10Y'), ('DFF', 'FED_FUNDS'), ('CPIAUCSL', 'CPI'), ('WALCL', 'FED_BALANCE_SHEET')]
B = 'https://api.stlouisfed.org/fred'
key = fred_key(); log = []; end = dt.date.today().isoformat(); meta_rows = []
for sid, folder in SERIES:
    out = os.path.join(ROOT, '01_RAW', folder); os.makedirs(out, exist_ok=True); ts = utcnow(); base = dict(series_id=sid, api_key=key, file_type='json')
    obs = get(f'{B}/series/observations', base | dict(observation_start='1776-07-04', observation_end=end), log)
    df = pd.DataFrame(obs['observations']); df['retrieval_timestamp_utc'] = ts; df['source'] = 'FRED'
    df.rename(columns={'date': 'original_observation_timestamp'}, inplace=True); df.to_csv(f'{out}/{sid}_observations_raw.csv', index=False)   # keeps '.' placeholders
    s = get(f'{B}/series', base, log)['seriess'][0]; meta_rows.append(s | dict(retrieval_timestamp_utc=ts))
    json.dump(s, open(f'{out}/{sid}_series_metadata.json', 'w'), indent=1)
    rel = get(f'{B}/series/release', base, log); json.dump(rel, open(f'{out}/{sid}_release.json', 'w'), indent=1)
    rid = rel['releases'][0]['id']; rd = get(f'{B}/release/dates', dict(release_id=rid, api_key=key, file_type='json', realtime_start='1776-07-04', realtime_end='9999-12-31', include_release_dates_with_no_data='false', limit=10000, sort_order='asc'), log)
    pd.DataFrame(rd['release_dates']).to_csv(f'{out}/{sid}_release_dates.csv', index=False)
    if sid in ('CPIAUCSL', 'WALCL', 'DFII10'):   # revisable / vintage-aware
        vd = get(f'{B}/series/vintagedates', base | dict(realtime_start='1776-07-04', realtime_end='9999-12-31', limit=10000), log)
        pd.DataFrame({'vintage_date': vd['vintage_dates']}).to_csv(f'{out}/{sid}_vintage_dates.csv', index=False)
        al = get(f'{B}/series/observations', base | dict(observation_start='1776-07-04', realtime_start='1776-07-04', realtime_end='9999-12-31', limit=100000), log)   # ALFRED all-vintages
        a = pd.DataFrame(al['observations']); a['retrieval_timestamp_utc'] = ts; a['source'] = 'ALFRED'; a.to_csv(f'{out}/{sid}_alfred_all_vintages_raw.csv', index=False)
    print('ok', sid)
pd.DataFrame(meta_rows).to_csv(os.path.join(ROOT, '03_METADATA', 'SERIES_METADATA.csv'), index=False)
pd.DataFrame(log).to_csv(os.path.join(ROOT, '03_METADATA', 'FRED_REQUEST_LOG.csv'), index=False)
