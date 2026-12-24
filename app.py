from __future__ import annotations
import io, json, tempfile, zipfile
from pathlib import Path, PurePosixPath
import pandas as pd
import streamlit as st
from scripts.interpret_market_csv import CSVInterpretationError, interpret_csv

MAX_FILES, MAX_UNCOMPRESSED, MAX_RATIO, MAX_CSV = 5000, 2_000_000_000, 250, 100_000_000
st.set_page_config(page_title="BTCUSDT Backtest Station", layout="wide")
st.title("BTCUSDT Backtest Station")
st.caption("Read-only CSV interpretation and ZIP inventory. Source files are never modified.")
upload = st.file_uploader("Upload a market-data CSV or ZIP archive", type=["csv", "zip"])
timezone = st.selectbox("Timezone for timestamps without timezone markers",
    ["UTC", "America/New_York", "America/Chicago", "Europe/London"])
if upload:
    if upload.name.lower().endswith(".csv"):
        if upload.size > MAX_CSV:
            st.error("CSV exceeds the 100 MB upload limit."); st.stop()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / Path(upload.name).name
            path.write_bytes(upload.getvalue())
            try:
                data, report = interpret_csv(path, timezone)
            except Exception as exc:
                st.error(f"CSV interpretation failed: {exc}"); st.stop()
        st.subheader("Interpretation")
        a,b,c,d = st.columns(4)
        a.metric("Instrument", report["instrument"] or "Unknown")
        b.metric("Timeframe", report["timeframe"] or "Unknown")
        c.metric("Rows", f'{report["rows"]:,}')
        d.metric("Duplicate timestamps", f'{report["duplicate_timestamps"]:,}')
        st.write(f'**UTC coverage:** {report["start_utc"]} → {report["end_utc"]}')
        st.write(f'**Timestamp handling:** {report["timestamp_note"]}')
        st.write(f'**Modal interval:** {report["modal_interval_seconds"]} seconds · **Gaps:** {report["gaps_over_1_5x_modal_interval"]:,} · **Sorted:** {report["timestamps_sorted"]}')
        for warning in report["warnings"]: st.warning(warning)
        st.dataframe(data.head(200), use_container_width=True)
        st.download_button("Download normalized CSV", data.to_csv(index=False).encode(),
            file_name=f"{Path(upload.name).stem}_normalized.csv", mime="text/csv")
        st.download_button("Download manifest", json.dumps(report, indent=2).encode(),
            file_name=f"{Path(upload.name).stem}_manifest.json", mime="application/json")
    else:
        try:
            zf = zipfile.ZipFile(io.BytesIO(upload.getvalue()))
            infos = [i for i in zf.infolist() if not i.is_dir()]
            if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_UNCOMPRESSED:
                st.error("Archive exceeds safety limits."); st.stop()
            unsafe = [i.filename for i in infos if PurePosixPath(i.filename).is_absolute()
                or ".." in PurePosixPath(i.filename).parts or "\\" in i.filename]
            if unsafe or any(i.flag_bits & 1 for i in infos):
                st.error("Archive contains unsafe paths or encrypted entries."); st.stop()
            if any(i.compress_size and i.file_size / i.compress_size > MAX_RATIO for i in infos):
                st.error("Archive compression ratio exceeds safety limit."); st.stop()
            st.success(f"Archive passed checks: {len(infos)} files.")
            st.dataframe(pd.DataFrame([{"file":i.filename,"bytes":i.file_size} for i in infos]), use_container_width=True)
            csvs = [i for i in infos if i.filename.lower().endswith(".csv")]
            if csvs:
                selected = st.selectbox("Preview CSV", [i.filename for i in csvs])
                info = next(i for i in csvs if i.filename == selected)
                if info.file_size <= MAX_CSV:
                    df = pd.read_csv(io.BytesIO(zf.read(info)), nrows=10000)
                    st.write("Columns:", ", ".join(map(str, df.columns)))
                    st.dataframe(df.head(100), use_container_width=True)
                else: st.warning("Preview limited: selected CSV exceeds 100 MB.")
            st.info("Upload an individual CSV to run schema interpretation and normalization.")
        except zipfile.BadZipFile:
            st.error("The uploaded file is not a valid ZIP archive.")
