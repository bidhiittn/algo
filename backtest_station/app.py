"""Streamlit Backtest Station. Run: streamlit run backtest_station/app.py"""
import io, zipfile, sys, os
import numpy as np, pandas as pd, streamlit as st, plotly.graph_objects as go
sys.path.insert(0, os.path.dirname(__file__))
import interpreter as I

st.set_page_config(page_title='BTCUSDT Backtest Station', layout='wide')
st.title('BTCUSDT Backtest Station — ZIP interpreter')
st.caption('Read-only analysis. Does not modify the five-engine algorithm. M13.1: point-in-time integrity checks on every upload.')
up = st.file_uploader('Upload ZIP (market / macro / backtest outputs)', type=['zip'])
if not up: st.info('Upload a .zip to begin.'); st.stop()
try:
    zf = zipfile.ZipFile(io.BytesIO(up.getvalue())); res = I.interpret(zf)
except I.UnsafeZip as e:
    st.error(f'Rejected unsafe archive: {e}'); st.stop()
except zipfile.BadZipFile:
    st.error('Not a valid ZIP.'); st.stop()
B = {'PASS': '🟢', 'WARN': '🟡', 'FAIL': '🔴'}
t1, t2, t3, t4, t5 = st.tabs(['Explorer', 'Interpreter', 'Performance', 'Forecast quality', 'Macro regimes'])
with t1:
    st.dataframe(pd.DataFrame([dict(health=B[r.status], path=r.path, kind=r.kind, rows=r.rows, start=r.start, end=r.end, issues='; '.join(r.issues)) for r in res['reports']]), use_container_width=True)
    st.write('Inventory'); st.dataframe(res['inventory'], use_container_width=True)
    sel = st.selectbox('Preview file', [r.path for r in res['reports'] if r.path in res['tables']] or [None])
    if sel: st.dataframe(res['tables'][sel][1].head(200))
F = res['findings']
with t2:
    c1, c2, c3 = st.columns(3)
    for c, k, h in [(c1, 'improved', '✅ What improved'), (c2, 'failed', '❌ What failed'), (c3, 'focus', '🎯 Where to focus next')]:
        with c:
            st.subheader(h); [st.markdown('- ' + x) for x in F[k]] or st.write('None detected.')
def get(kind): return [(p, df) for p, (k, df) in res['tables'].items() if k == kind]
with t3:
    for p, df in get('trade_log'):
        d = I.trade_diagnostics(df); st.subheader(p); st.json({k: (str(v) if isinstance(v, tuple) else v) for k, v in d.items()})
        col = d.get('pnl_column')
        if col:
            x = pd.to_numeric(df[col], errors='coerce').dropna().values; st.plotly_chart(go.Figure(go.Histogram(x=x, nbinsx=80)).update_layout(title='Per-trade return distribution'), use_container_width=True)
            eq = np.cumsum(x); st.plotly_chart(go.Figure([go.Scatter(y=eq, name='cum PnL'), go.Scatter(y=eq - np.maximum.accumulate(eq), name='underwater', fill='tozeroy')]).update_layout(title='Cumulative PnL & drawdown (additive, trade units)'), use_container_width=True)
            rs = pd.Series(x).rolling(100); st.plotly_chart(go.Figure(go.Scatter(y=(rs.mean() / rs.std()).values, name='rolling 100-trade t-ish')).update_layout(title='Rolling mean/std (100 trades)'), use_container_width=True)
    for p, df in get('equity_curve'):
        ec = next((c for c in df.columns if 'equity' in c.lower()), None)
        if ec:
            r = df[ec].pct_change(); ppy = st.number_input(f'periods/year for {p}', 1, 100000, 365, key=p); st.json(I.perf_from_returns(r, ppy))
            st.plotly_chart(go.Figure(go.Scatter(y=df[ec].values)).update_layout(title=p), use_container_width=True)
    if not get('trade_log') and not get('equity_curve'): st.info('No trade log / equity curve recognised.')
with t4:
    for p, df in get('forecast'):
        pc = next((c for c in ('p', 'prob', 'p_up', 'prob_up', 'p_hat') if c in df.columns), None); yc = next((c for c in ('y', 'label') if c in df.columns), None)
        if pc and yc:
            st.subheader(p); st.json(I.prob_metrics(df[pc], df[yc])); rl = I.reliability(df[pc], df[yc])
            st.plotly_chart(go.Figure([go.Scatter(x=rl.pred, y=rl.real, mode='lines+markers', name='model'), go.Scatter(x=[0, 1], y=[0, 1], name='ideal', line=dict(dash='dash'))]).update_layout(title='Reliability'), use_container_width=True)
    if not get('forecast'): st.info('No forecast table (columns p,y) recognised.')
with t5:
    st.write('Upload an archive containing both a trade log with a timestamp and a macro series (columns incl. available_at_utc, value) to get regime splits.')
    macro = [(p, df) for p, df in get('macro_series')]; tl = get('trade_log')
    if macro and tl:
        mp, mdf = macro[st.selectbox('macro series', range(len(macro)), format_func=lambda i: macro[i][0])]; tp, tdf = tl[0]
        vc = next((c for c in ('value', 'close') if c in mdf.columns), None); tc, tt = I.find_ts(tdf); col = next((c for c in ('net_bps', 'net', 'pnl_bps', 'pnl') if c in tdf.columns), None)
        if vc and tt is not None and col:
            m = mdf.assign(a=pd.to_datetime(mdf['available_at_utc'], utc=True)).sort_values('a'); t = pd.DataFrame({'ts': tt, 'x': pd.to_numeric(tdf[col], errors='coerce')}).dropna().sort_values('ts')
            j = pd.merge_asof(t, m[['a', vc]].rename(columns={vc: 'v'}), left_on='ts', right_on='a', direction='backward')   # strictly as-available
            j['regime'] = pd.qcut(j.v, 3, labels=['low', 'mid', 'high'], duplicates='drop'); g = j.groupby('regime', observed=True).x.agg(['count', 'mean', lambda s: (s > 0).mean()]); g.columns = ['n', 'mean', 'hit']
            st.dataframe(g); st.plotly_chart(go.Figure(go.Bar(x=g.index.astype(str), y=g['mean'])).update_layout(title='Mean PnL by macro tercile (as-available join)'), use_container_width=True)
    else: st.info('Need both a macro_series and a trade_log in the archive.')
