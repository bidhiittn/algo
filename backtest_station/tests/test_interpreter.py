import io, sys, os, zipfile, numpy as np, pandas as pd, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import interpreter as I

def mkzip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for n, d in files.items(): z.writestr(n, d)
    return zipfile.ZipFile(io.BytesIO(b.getvalue()))

def test_zip_slip_rejected():
    for n in ['../evil.csv', '/abs.csv', 'a/../../b.csv', 'C:/x.csv']:
        with pytest.raises(I.UnsafeZip): I.safe_scan(mkzip({n: 'a\n1'}))

def test_ohlc_violation_flagged():
    df = pd.DataFrame({'timestamp': pd.date_range('2024', periods=5, freq='15min', tz='UTC'), 'open': 1., 'high': [2, 2, .5, 2, 2], 'low': 1., 'close': 1.5})
    r = I.validate_file(df, 'x.csv', I.classify(df, 'x.csv')); assert r.status == 'FAIL' and any('OHLC' in i for i in r.issues)

def test_lookahead_macro_flagged():
    df = pd.DataFrame({'utc_timestamp': ['2024-11-01T00:00:00Z'] * 2, 'available_at_utc': ['2024-12-11T13:30:00Z', '2024-10-01T00:00:00Z'], 'value': [1, 2]})
    r = I.validate_file(df, 'cpi.csv', 'macro_series'); assert r.status == 'FAIL' and any('LOOK-AHEAD' in i for i in r.issues)

def test_clean_macro_passes():
    df = pd.DataFrame({'utc_timestamp': ['2024-11-01T00:00:00Z'], 'available_at_utc': ['2024-12-11T13:30:00Z'], 'value': [1]})
    assert I.validate_file(df, 'cpi.csv', 'macro_series').status == 'PASS'

def test_metrics_known_values():
    rng = np.random.default_rng(0); y = rng.integers(0, 2, 5000); p = np.full(5000, y.mean()); m = I.prob_metrics(p + rng.normal(0, 1e-4, 5000), y)
    assert abs(m['dLL_vs_base_millibits']) < 1 and abs(m['auc'] - .5) < .03
    r = pd.Series([.01, -.01] * 50); out = I.perf_from_returns(r, 252); assert out['win_rate'] == .5 and out['max_drawdown'] < 0

def test_interpret_flags_insignificant_trades():
    rng = np.random.default_rng(1); df = pd.DataFrame({'ts': pd.date_range('2024', periods=2000, freq='h', tz='UTC'), 'net_bps': rng.normal(0, 10, 2000)})
    z = mkzip({'trades_ledger.csv': df.to_csv(index=False)}); res = I.interpret(z); assert any('spans 0' in s or 'negative' in s or 'positive' in s for s in res['findings']['improved'] + res['findings']['failed'] + res['findings']['focus'])

def test_cost_grid_summary_not_treated_as_trade_log():
    df = pd.DataFrame({'framework': ['a'] * 3, 'cost_bps': [0, 4, 8], 'n_trades': 100, 'net': [1, -3, -7]})
    assert I.classify(df, 'metrics/x_cost_grid.csv') == 'summary_table'
