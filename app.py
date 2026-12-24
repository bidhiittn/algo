from __future__ import annotations
import io, json, tempfile, zipfile
from pathlib import Path, PurePosixPath
import pandas as pd
import streamlit as st
from scripts.interpret_market_csv import interpret_csv

MAX_FILES, MAX_UNCOMPRESSED, MAX_RATIO, MAX_CSV = 5000, 2_000_000_000, 250, 100_000_000
st.set_page_config(page_title="BTCUSDT Backtest Station", layout="wide")
st.title("BTCUSDT Backtest Station")
st.caption("Read-only CSV interpretation and ZIP inventory. Source files are never modified.")
uploads = st.file_uploader("Upload one or more market-data CSVs, or a ZIP archive",
    type=["csv", "zip"], accept_multiple_files=True)
timezone = st.selectbox("Timezone for timestamps without timezone markers",
    ["UTC", "America/New_York", "America/Chicago", "Europe/London"])
if uploads:
    csv_uploads = [u for u in uploads if u.name.lower().endswith(".csv")]
    zip_uploads = [u for u in uploads if u.name.lower().endswith(".zip")]
    if csv_uploads and zip_uploads:
        st.error("Upload CSV files or ZIP archives in one run, not both."); st.stop()
    if csv_uploads:
        interpreted = []
        for upload in csv_uploads:
            if upload.size > MAX_CSV:
                st.error(f"{upload.name}: exceeds the 100 MB upload limit."); continue
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / Path(upload.name).name
                path.write_bytes(upload.getvalue())
                try:
                    data, report = interpret_csv(path, timezone)
                    interpreted.append((upload.name, data, report))
                except Exception as exc:
                    st.error(f"{upload.name}: {exc}")
        for name, data, report in interpreted:
            st.subheader(name)
            a,b,c,d = st.columns(4)
            a.metric("Instrument", report["instrument"] or "Unknown")
            b.metric("Timeframe", report["timeframe"] or "Unknown")
            c.metric("Rows", f'{report["rows"]:,}')
            d.metric("Duplicate timestamps", f'{report["duplicate_timestamps"]:,}')
            st.write(f'**UTC coverage:** {report["start_utc"]} → {report["end_utc"]}')
            st.write(f'**Timestamp handling:** {report["timestamp_note"]}')
            st.write(f'**Modal interval:** {report["modal_interval_seconds"]} seconds · **Gaps:** {report["gaps_over_1_5x_modal_interval"]:,} · **Sorted:** {report["timestamps_sorted"]}')
            for warning in report["warnings"]: st.warning(warning)
            st.dataframe(data.head(100), use_container_width=True)
            st.download_button(f"Download {name} normalized CSV", data.to_csv(index=False).encode(),
                file_name=f"{Path(name).stem}_normalized.csv", mime="text/csv", key=f"csv_{name}")
            st.download_button(f"Download {name} manifest", json.dumps(report, indent=2).encode(),
                file_name=f"{Path(name).stem}_manifest.json", mime="application/json", key=f"json_{name}")
        if len(interpreted) > 1:
            st.subheader("Cross-file overlap audit")
            for i, (left_name, left, _) in enumerate(interpreted):
                for right_name, right, _ in interpreted[i+1:]:
                    common = [c for c in ("open","high","low","close","volume","trades")
                        if c in left.columns and c in right.columns]
                    joined = left.merge(right, on="timestamp", how="inner",
                        suffixes=("_left","_right"))
                    equal = pd.Series(True, index=joined.index)
                    for col in common:
                        equal &= joined[f"{col}_left"].eq(joined[f"{col}_right"]) | (
                            joined[f"{col}_left"].isna() & joined[f"{col}_right"].isna())
                    st.write(f"**{left_name} ↔ {right_name}:** {len(joined):,} overlapping timestamps; "
                        f"{int(equal.sum()):,} matching rows; {int((~equal).sum()):,} conflicting rows.")
            st.info("Files are audited separately. No automatic concatenation or deduplication is performed.")
    else:
        for upload in zip_uploads:
            try:
                zf = zipfile.ZipFile(io.BytesIO(upload.getvalue()))
                infos = [i for i in zf.infolist() if not i.is_dir()]
                if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_UNCOMPRESSED:
                    st.error(f"{upload.name}: archive exceeds safety limits."); continue
                unsafe = [i.filename for i in infos if PurePosixPath(i.filename).is_absolute()
                    or ".." in PurePosixPath(i.filename).parts or "\\" in i.filename]
                if unsafe or any(i.flag_bits & 1 for i in infos):
                    st.error(f"{upload.name}: unsafe paths or encrypted entries detected."); continue
                if any(i.compress_size and i.file_size / i.compress_size > MAX_RATIO for i in infos):
                    st.error(f"{upload.name}: compression ratio exceeds safety limit."); continue
                st.success(f"{upload.name}: passed checks ({len(infos)} files).")
                st.dataframe(pd.DataFrame([{"file":i.filename,"bytes":i.file_size} for i in infos]),
                    use_container_width=True)
                csvs = [i for i in infos if i.filename.lower().endswith(".csv")]
                if csvs:
                    selected = st.selectbox(f"Preview CSV in {upload.name}",
                        [i.filename for i in csvs], key=f"zip_{upload.name}")
                    info = next(i for i in csvs if i.filename == selected)
                    if info.file_size <= MAX_CSV:
                        df = pd.read_csv(io.BytesIO(zf.read(info)), nrows=10000)
                        st.write("Columns:", ", ".join(map(str, df.columns)))
                        st.dataframe(df.head(100), use_container_width=True)
                    else: st.warning("Preview limited: selected CSV exceeds 100 MB.")
                st.info("Upload individual CSVs to run schema interpretation and normalization.")
            except zipfile.BadZipFile:
                st.error(f"{upload.name}: not a valid ZIP archive.")
