"""Domain-aware, read-only ZIP interpreter for BTCUSDT research artifacts.
Safe scan (zip-slip, bombs) -> classify -> validate -> metrics -> diagnostics.
Never mutates inputs; never fabricates: missing evidence => explicit 'NOT_EVALUABLE'."""
from __future__ import annotations
import io, re, zipfile, posixpath
from dataclasses import dataclass, field
import numpy as np, pandas as pd

MAX_FILES, MAX_TOTAL, MAX_MEMBER, MAX_RATIO = 5000, 2 * 2**30, 512 * 2**20, 200
TS_CANDS = ['available_at_utc', 'utc_timestamp', 'timestamp', 'ts', 'time', 'datetime', 'date', 'open_time']


class UnsafeZip(Exception):
    pass


def safe_scan(zf: zipfile.ZipFile) -> pd.DataFrame:
    infos = zf.infolist()
    if len(infos) > MAX_FILES: raise UnsafeZip(f'too many members ({len(infos)})')
    tot = sum(i.file_size for i in infos)
    if tot > MAX_TOTAL: raise UnsafeZip(f'uncompressed size {tot} exceeds cap')
    rows = []
    for i in infos:
        n = i.filename
        norm = posixpath.normpath(n)
        if n.startswith(('/', '\\')) or '..' in norm.split('/') or re.match(r'^[A-Za-z]:', n) or '\\' in n:
            raise UnsafeZip(f'path traversal: {n!r}')
        if i.file_size > MAX_MEMBER: raise UnsafeZip(f'member too large: {n}')
        if i.compress_size and i.file_size / max(i.compress_size, 1) > MAX_RATIO and i.file_size > 10 * 2**20:
            raise UnsafeZip(f'suspicious compression ratio: {n}')
        if not i.is_dir(): rows.append(dict(path=n, size=i.file_size, ext=posixpath.splitext(n)[1].lower()))
    return pd.DataFrame(rows)


def read_table(zf, path, nrows=None) -> pd.DataFrame | None:
    try:
        with zf.open(path) as f:
            if path.endswith('.parquet'): return pd.read_parquet(io.BytesIO(f.read()))
            comp = 'gzip' if path.endswith('.gz') else None
            return pd.read_csv(f, nrows=nrows, compression=comp, low_memory=False)
    except Exception:
        return None


def find_ts(df):
    for c in TS_CANDS:
        if c in df.columns:
            t = pd.to_datetime(df[c], utc=True, errors='coerce')
            if t.notna().mean() > .9: return c, t
    return None, None


@dataclass
class FileReport:
    path: str; kind: str; rows: int = 0; cols: list = field(default_factory=list)
    start: str = ''; end: str = ''; status: str = 'PASS'; issues: list = field(default_factory=list)


def classify(df: pd.DataFrame, path: str) -> str:
    c = {x.lower() for x in df.columns}; p = path.lower()
    if {'open', 'high', 'low', 'close'} <= c: return 'ohlcv'
    if 'available_at_utc' in c: return 'macro_series'
    if {'n_trades', 'cost_bps', 'folds_net_pos'} & c or 'cost_grid' in p or 'by_fold' in p: return 'summary_table'   # aggregated results, not per-trade
    if {'pnl', 'net'} & c or 'ledger' in p or 'trades' in p or ('entry_ts' in c or 'entry_time' in c): return 'trade_log'
    if 'equity' in c or 'equity' in p: return 'equity_curve'
    if ({'p', 'y'} <= c) or ({'prob', 'label'} <= c) or any(k in c for k in ('p_up', 'prob_up', 'p_hat')): return 'forecast'
    if 'ece' in c or 'calibration' in p or 'reliability' in p: return 'calibration'
    if 'ablation' in p or 'macro' in c and 'baseline' in c: return 'ablation'
    return 'table'


def infer_freq(t: pd.Series):
    d = t.sort_values().diff().dropna()
    return d.mode().iloc[0] if len(d) else None


def validate_file(df, path, kind) -> FileReport:
    r = FileReport(path, kind, len(df), list(df.columns)[:30])
    c, t = find_ts(df)
    if t is not None:
        r.start, r.end = str(t.min()), str(t.max())
        dup = int(t.duplicated().sum())
        if dup: r.issues.append(f'{dup} duplicate timestamps'); r.status = 'WARN'
        if not t.is_monotonic_increasing: r.issues.append('timestamps not sorted'); r.status = 'WARN'
        if kind == 'ohlcv':
            f = infer_freq(t)
            if f is not None and f > pd.Timedelta(0):
                gaps = int((t.sort_values().diff() > f * 1.5).sum()); 
                if gaps: r.issues.append(f'{gaps} gaps > 1.5x modal spacing ({f})'); r.status = 'WARN'
    elif kind in ('ohlcv', 'macro_series', 'trade_log', 'equity_curve', 'forecast'):
        r.issues.append('no parsable timestamp column'); r.status = 'WARN'
    if kind == 'ohlcv':
        lc = {x.lower(): x for x in df.columns}; o, h, l, cl = (df[lc[k]] for k in ('open', 'high', 'low', 'close'))
        bad = int(((h < l) | (cl > h + 1e-9) | (cl < l - 1e-9) | (o > h + 1e-9) | (o < l - 1e-9)).sum())
        nonpos = int((df[[lc[k] for k in ('open', 'high', 'low', 'close')]] <= 0).any(axis=1).sum())
        if bad: r.issues.append(f'{bad} OHLC violations'); r.status = 'FAIL'
        if nonpos: r.issues.append(f'{nonpos} non-positive prices'); r.status = 'FAIL'
    if kind == 'macro_series':
        # M13.1: availability must not precede the observation reference
        ref = next((x for x in ('utc_timestamp', 'observation_date', 'date', 'original_observation_timestamp') if x in df.columns), None)
        if 'available_at_utc' in df.columns and ref:
            a = pd.to_datetime(df['available_at_utc'], utc=True, errors='coerce'); o = pd.to_datetime(df[ref], utc=True, errors='coerce')
            v = int((a < o).sum())
            if v: r.issues.append(f'LOOK-AHEAD: {v} rows with available_at_utc < {ref}'); r.status = 'FAIL'
            if a.isna().any(): r.issues.append(f'{int(a.isna().sum())} unparsable available_at_utc'); r.status = 'FAIL' if r.status != 'FAIL' else r.status
        if 'available_at_utc' in df.columns and 'utc_timestamp' not in df.columns and not ref:
            r.issues.append('no reference timestamp to verify availability ordering')
    if df.isna().mean().max() > .5: r.issues.append('column with >50% missing'); r.status = 'WARN' if r.status == 'PASS' else r.status
    return r


# ---------------- metrics ----------------
def perf_from_returns(r: pd.Series, periods_per_year: float, n_trades: int | None = None) -> dict:
    r = pd.Series(r).dropna().astype(float)
    if len(r) < 5: return {'status': 'NOT_EVALUABLE', 'n': len(r)}
    eq = (1 + r).cumprod(); dd = eq / eq.cummax() - 1; mu, sd = r.mean(), r.std(ddof=1); dn = r[r < 0].std(ddof=1)
    yrs = len(r) / periods_per_year; cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 and eq.iloc[-1] > 0 else np.nan
    w, l = r[r > 0], r[r < 0]; under = (dd < 0).astype(int); 
    run = under.groupby((under != under.shift()).cumsum()).cumsum().max() if len(under) else 0
    return dict(n=len(r), total_return=eq.iloc[-1] - 1, cagr=cagr, sharpe=mu / sd * np.sqrt(periods_per_year) if sd > 0 else np.nan,
                sortino=mu / dn * np.sqrt(periods_per_year) if dn and dn > 0 else np.nan, max_drawdown=dd.min(),
                calmar=cagr / abs(dd.min()) if dd.min() < 0 else np.nan, dd_duration_periods=int(run), win_rate=(r > 0).mean(),
                profit_factor=w.sum() / abs(l.sum()) if l.sum() != 0 else np.nan, expectancy=mu, avg_win=w.mean() if len(w) else np.nan,
                avg_loss=l.mean() if len(l) else np.nan, turnover_trades=n_trades)


def prob_metrics(p, y, bins=10) -> dict:
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y, float); ok = np.isfinite(p) & np.isfinite(y); p, y = p[ok], y[ok]
    if len(p) < 50: return {'status': 'NOT_EVALUABLE', 'n': len(p)}
    base = np.clip(y.mean(), 1e-6, 1 - 1e-6); ll = -(y * np.log(p) + (1 - y) * np.log(1 - p)).mean(); llb = -(y * np.log(base) + (1 - y) * np.log(1 - base)).mean()
    b = pd.qcut(p, bins, labels=False, duplicates='drop'); ece = sum(abs(p[b == i].mean() - y[b == i].mean()) * (b == i).mean() for i in np.unique(b))
    from math import erf
    ranks = pd.Series(p).rank().values; n1 = y.sum(); n0 = len(y) - n1
    auc = (ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) if n1 and n0 else np.nan
    return dict(n=len(p), log_loss=ll, dLL_vs_base_millibits=(ll - llb) / np.log(2) * 1e3, brier=((p - y) ** 2).mean(), brier_base=((base - y) ** 2).mean(), ece=ece, auc=auc, hit=((p > .5) == (y > .5)).mean())


def reliability(p, y, bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float); b = pd.qcut(p, bins, labels=False, duplicates='drop')
    return pd.DataFrame([dict(pred=p[b == i].mean(), real=y[b == i].mean(), n=int((b == i).sum())) for i in np.unique(b)])


def block_boot_mean(x, ts=None, B=1000, block=50, seed=7):
    x = np.asarray(x, float); x = x[np.isfinite(x)]; n = len(x)
    if n < 2 * block: block = max(1, n // 10)
    rng = np.random.default_rng(seed); nb = max(n // block, 1); idx = rng.integers(0, max(n - block, 1), size=(B, nb))
    m = np.array([x[i[:, None] + np.arange(block)].mean() for i in idx]); return x.mean(), np.percentile(m, 2.5), np.percentile(m, 97.5)


# ---------------- diagnostics ----------------
def trade_diagnostics(df: pd.DataFrame) -> dict:
    col = next((c for c in ('net_bps', 'net', 'pnl_bps', 'pnl', 'ret', 'return') if c in df.columns), None)
    out = {'pnl_column': col}
    if not col: return out | {'status': 'NOT_EVALUABLE'}
    x = pd.to_numeric(df[col], errors='coerce').dropna(); m, lo, hi = block_boot_mean(x.values)
    out |= dict(n=len(x), mean=m, ci95=(lo, hi), hit=(x > 0).mean(), avg_win=x[x > 0].mean(), avg_loss=x[x < 0].mean(),
                payoff=x[x > 0].mean() / abs(x[x < 0].mean()) if (x < 0).any() and (x > 0).any() else np.nan)
    return out


def interpret(zf: zipfile.ZipFile, sample_rows=None) -> dict:
    inv = safe_scan(zf); reports, tables = [], {}
    for p in inv.path:
        if p.lower().endswith(('.csv', '.csv.gz', '.parquet')):
            df = read_table(zf, p, sample_rows)
            if df is None: reports.append(FileReport(p, 'unreadable', status='FAIL', issues=['could not parse'])); continue
            k = classify(df, p); reports.append(validate_file(df, p, k)); tables[p] = (k, df)
    return dict(inventory=inv, reports=reports, tables=tables, findings=findings(reports, tables, inv))


def findings(reports, tables, inv) -> dict:
    improved, failed, focus = [], [], []
    for r in reports:
        if r.status == 'FAIL': failed.append(f'[{r.kind}] {r.path}: ' + '; '.join(r.issues))
    if any('LOOK-AHEAD' in i for r in reports for i in r.issues): focus.append('P0: resolve look-ahead (available_at_utc precedes reference time) before any backtest use.')
    for p, (k, df) in tables.items():
        if k == 'trade_log':
            d = trade_diagnostics(df)
            if d.get('n'):
                lo, hi = d['ci95']; tag = f"{p}: n={d['n']}, mean {d['mean']:.2f} (95% CI {lo:.2f},{hi:.2f}), hit {d['hit']:.2%}, payoff {d['payoff']:.2f}"
                (improved if lo > 0 else failed if hi < 0 else focus).append(tag + (' — CI excludes 0 (positive)' if lo > 0 else ' — negative' if hi < 0 else ' — CI spans 0: not significant'))
                if d['n'] < 300: focus.append(f'{p}: sample size {d["n"]} < 300; results fragile.')
                if d['avg_loss'] == d['avg_loss'] and abs(d['avg_loss']) > d['avg_win']: focus.append(f'{p}: avg loss exceeds avg win; hit rate must stay > {abs(d["avg_loss"])/(d["avg_win"]+abs(d["avg_loss"])):.0%} to break even.')
        if k == 'forecast':
            pc = next((c for c in ('p', 'prob', 'p_up', 'prob_up', 'p_hat') if c in df.columns), None); yc = next((c for c in ('y', 'label') if c in df.columns), None)
            if pc and yc:
                m = prob_metrics(df[pc], df[yc])
                if m.get('n') and 'status' not in m:
                    (improved if m['dLL_vs_base_millibits'] < -1 else failed).append(f"{p}: ΔLL vs base {m['dLL_vs_base_millibits']:.2f} mb, ECE {m['ece']:.4f}, AUC {m['auc']:.3f}")
                    if m['ece'] > .03: focus.append(f'{p}: ECE {m["ece"]:.3f} > 0.03 — recalibrate.')
    if not (improved or failed or focus): focus.append('No evaluable trade/forecast tables recognised; check schema in README.')
    return dict(improved=improved, failed=failed, focus=focus)
