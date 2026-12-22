"""Raw -> processed + strictly causal features. Conservative availability rules (documented, never earlier than truth):
 H.15 yields (DGS2/DGS10/DFII10/DFF) and VIXCLS: obs date D available next calendar day 16:15 ET (D+1), i.e. >= actual publication.
 CPIAUCSL: first-release date = ALFRED realtime_start of the first vintage of each observation, at 08:30 ET; value = FIRST-RELEASE value.
 WALCL: first-release date from ALFRED realtime_start, at 16:30 ET (H.4.1, Thursday).
 Series without ALFRED first-release data are skipped (unavailable), never guessed."""
import os, glob, numpy as np, pandas as pd
from common import ROOT
ET = 'America/New_York'
def et_to_utc(d, hh, mm, add_days=0): return (pd.to_datetime(d) + pd.Timedelta(days=add_days, hours=hh, minutes=mm)).dt.tz_localize(ET, nonexistent='shift_forward', ambiguous='NaT').dt.tz_convert('UTC')
def load(folder, sid):
    df = pd.read_csv(f'{ROOT}/01_RAW/{folder}/{sid}_observations_raw.csv'); df['value'] = pd.to_numeric(df['value'], errors='coerce')   # '.' -> NaN (kept as NaN, logged in audit)
    df['obs'] = pd.to_datetime(df['original_observation_timestamp']); return df
def first_release(folder, sid):
    p = f'{ROOT}/01_RAW/{folder}/{sid}_alfred_all_vintages_raw.csv'
    if not os.path.exists(p): return None
    a = pd.read_csv(p); a['value'] = pd.to_numeric(a['value'], errors='coerce'); a['rt'] = pd.to_datetime(a['realtime_start']); a['obs'] = pd.to_datetime(a['original_observation_timestamp'] if 'original_observation_timestamp' in a else a['date'])
    return a.sort_values(['obs', 'rt']).groupby('obs', as_index=False).first()[['obs', 'rt', 'value']]
out = {}
for sid, folder, hh, mm, add in [('DGS2', 'TREASURY_2Y', 16, 15, 1), ('DGS10', 'TREASURY_10Y', 16, 15, 1), ('DFII10', 'REAL_YIELD_10Y', 16, 15, 1), ('DFF', 'FED_FUNDS', 16, 15, 1), ('VIXCLS', 'VIX', 16, 15, 1)]:
    d = load(folder, sid).dropna(subset=['value']); d['publication_timestamp'] = et_to_utc(d.obs, hh, mm, add); d['available_at_utc'] = d.publication_timestamp
    d['original_timezone'] = 'date_only_exchange_local'; d['utc_timestamp'] = d.obs.dt.strftime('%Y-%m-%dT00:00:00Z'); d['observation_frequency'] = '1d'; d['vintage_revision_info'] = 'not_revised_series_assumed_see_VINTAGE_AUDIT'; out[sid] = d
for sid, folder, hh, mm, add, fr in [('CPIAUCSL', 'CPI', 8, 30, 0, '1mo'), ('WALCL', 'FED_BALANCE_SHEET', 16, 30, 0, '1w')]:
    fr_ = first_release(folder, sid); d = load(folder, sid).dropna(subset=['value'])
    if fr_ is None: print('no ALFRED first-release for', sid, '-> unavailable'); continue
    d = d.drop(columns=['value']).merge(fr_.rename(columns={'value': 'value'}), on='obs', how='inner')   # value = FIRST-RELEASE value
    d['publication_timestamp'] = et_to_utc(d.rt, hh, mm, 0); d['available_at_utc'] = d.publication_timestamp; d['utc_timestamp'] = d.obs.dt.strftime('%Y-%m-%dT00:00:00Z'); d['observation_frequency'] = fr
    d['original_timezone'] = 'date_only_exchange_local'; d['vintage_revision_info'] = 'initial_release_ALFRED'; out[sid] = d
keep = ['original_observation_timestamp', 'original_timezone', 'utc_timestamp', 'observation_frequency', 'publication_timestamp', 'available_at_utc', 'retrieval_timestamp_utc', 'source', 'vintage_revision_info', 'value']
for sid, d in out.items():
    dd = d[[c for c in keep if c in d]].copy(); dd['available_at_utc'] = pd.to_datetime(dd['available_at_utc']).dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    dd['publication_timestamp'] = pd.to_datetime(dd['publication_timestamp']).dt.strftime('%Y-%m-%dT%H:%M:%SZ'); dd.to_csv(f'{ROOT}/02_PROCESSED/{"MACRO_MONTHLY" if sid == "CPIAUCSL" else "MACRO_DAILY"}/{sid}_processed.csv', index=False)
# ---- causal features: computed on the AVAILABLE sequence (ordered by available_at), so a change is only known when its later leg is available
feat = {}
def chg(s, n): return s - s.shift(n)
for sid in ['DGS2', 'DGS10', 'DFII10', 'DFF', 'VIXCLS']:
    if sid not in out: continue
    d = out[sid].sort_values('available_at_utc').set_index('available_at_utc')['value']; f = pd.DataFrame({sid: d})
    for n in (1, 5, 20): f[f'{sid}_chg{n}d_bps' if sid != 'VIXCLS' else f'{sid}_chg{n}d'] = chg(d, n) * (100 if sid != 'VIXCLS' else 1)
    f[f'{sid}_mom20'] = d.rolling(20).apply(lambda x: np.polyfit(np.arange(len(x)), x, 1)[0], raw=True) if len(d) > 20 else np.nan; feat[sid] = f
if 'DGS2' in out and 'DGS10' in out:
    a = out['DGS2'].set_index('obs')['value']; b = out['DGS10'].set_index('obs')['value']; ava = out['DGS10'].set_index('obs')['available_at_utc'].combine(out['DGS2'].set_index('obs')['available_at_utc'], max)
    s = pd.DataFrame({'spread_10y2y': b - a, 'available_at_utc': ava}).dropna().sort_values('available_at_utc').set_index('available_at_utc'); s['curve_chg5d'] = chg(s.spread_10y2y, 5); s['inverted'] = (s.spread_10y2y < 0).astype(int); feat['curve'] = s
if 'CPIAUCSL' in out:
    c = out['CPIAUCSL'].sort_values('obs').set_index('obs'); f = pd.DataFrame({'cpi_first_release': c['value'], 'available_at_utc': c['available_at_utc']}); f['mom'] = f.cpi_first_release.pct_change() * 100; f['yoy'] = f.cpi_first_release.pct_change(12) * 100
    f['d_mom'] = f.mom.diff(); f['d_yoy'] = f.yoy.diff(); f['surprise'] = 'UNAVAILABLE_NO_VERIFIED_CONSENSUS'; feat['cpi'] = f.set_index('available_at_utc')   # NOTE: mom/yoy use first-release levels of both legs (approximation; true point-in-time would use the vintage known then)
if 'WALCL' in out:
    w = out['WALCL'].sort_values('obs').set_index('obs'); f = pd.DataFrame({'walcl': w['value'], 'available_at_utc': w['available_at_utc']}); f['chg_abs'] = f.walcl.diff(); f['chg_pct'] = f.walcl.pct_change() * 100
    for n in (4, 13, 26): f[f'trend_{n}w_pct'] = f.walcl.pct_change(n) * 100
    f['expanding_13w'] = (f.trend_13w_pct > 0).astype(int); feat['walcl'] = f.set_index('available_at_utc')
for k, f in feat.items(): f.to_csv(f'{ROOT}/02_PROCESSED/DERIVED_FEATURES/{k}_features.csv')
print('features:', list(feat))
