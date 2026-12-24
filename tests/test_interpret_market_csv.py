import sys
from pathlib import Path
import pandas as pd
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from interpret_market_csv import CSVInterpretationError, interpret_csv

def write(tmp_path, frame, name="BTCUSDT_crypto_15m.csv"):
    path = tmp_path / name
    frame.to_csv(path, index=False)
    return path

def sample():
    return pd.DataFrame({
        "time":["2022-12-02 00:00:00","2022-12-02 00:15:00","2022-12-02 00:30:00"],
        "open":[100,101,102],"high":[102,103,104],"low":[99,100,101],
        "close":[101,102,103],"volume_coin":[1.2,2.3,3.4],"trades":[100,110,120]})

def test_btcusdt_export_schema(tmp_path):
    data, report = interpret_csv(write(tmp_path, sample()))
    assert report["instrument"] == "BTCUSDT" and report["timeframe"] == "15m"
    assert len(data) == 3 and "volume" in data and report["modal_interval_seconds"] == 900
    assert str(data.timestamp.dt.tz) == "UTC"

def test_bad_ohlc_rejected(tmp_path):
    frame = sample(); frame.loc[1,"high"] = 90
    with pytest.raises(CSVInterpretationError, match="OHLC"):
        interpret_csv(write(tmp_path, frame))

def test_duplicates_reported_not_removed(tmp_path):
    frame = sample(); frame.loc[2,"time"] = frame.loc[1,"time"]
    data, report = interpret_csv(write(tmp_path, frame))
    assert len(data) == 3 and report["duplicate_timestamps"] == 1

def test_missing_required_column_rejected(tmp_path):
    with pytest.raises(CSVInterpretationError, match="Missing required"):
        interpret_csv(write(tmp_path, pd.DataFrame({"time":["2024-01-01"],"close":[1]})))
