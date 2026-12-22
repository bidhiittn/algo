"""DX-Y.NYB, ES=F, NQ=F at 5m/15m (and 1h) via yfinance. Reports the REAL coverage; never extends it. Raw timestamps kept."""
import os, pandas as pd, yfinance as yf
from common import ROOT, utcnow
T = [('DX-Y.NYB', 'DXY'), ('ES=F', 'ES'), ('NQ=F', 'NQ')]; rows = []
for sym, folder in T:
    out = os.path.join(ROOT, '01_RAW', folder); os.makedirs(out, exist_ok=True)
    for iv, per in [('5m', '60d'), ('15m', '60d'), ('1h', '730d')]:
        ts = utcnow()
        try: df = yf.Ticker(sym).history(period=per, interval=iv, auto_adjust=False, actions=False)
        except Exception as e: rows.append(dict(symbol=sym, interval=iv, status=f'ERROR {type(e).__name__}', retrieval_timestamp_utc=ts)); continue
        if df.empty: rows.append(dict(symbol=sym, interval=iv, status='EMPTY', retrieval_timestamp_utc=ts)); continue
        tz = str(df.index.tz); df = df.reset_index(); c0 = df.columns[0]
        df.insert(0, 'original_observation_timestamp', df[c0].astype(str)); df.insert(1, 'original_timezone', tz); df['utc_timestamp'] = pd.to_datetime(df[c0], utc=True).dt.strftime('%Y-%m-%dT%H:%M:%SZ')
        df['observation_frequency'] = iv; df['source'] = 'YAHOO_FINANCE'; df['retrieval_timestamp_utc'] = ts; df = df.drop(columns=[c0])
        df.to_csv(f'{out}/{sym.replace("=", "").replace("-", "").replace(".", "")}_{iv}_raw.csv', index=False)
        rows.append(dict(symbol=sym, interval=iv, status='OK', first_utc=df.utc_timestamp.min(), last_utc=df.utc_timestamp.max(), bars=len(df), retrieval_timestamp_utc=ts))
pd.DataFrame(rows).to_csv(os.path.join(ROOT, '03_METADATA', 'YAHOO_COVERAGE_ACTUAL.csv'), index=False); print(pd.DataFrame(rows))
