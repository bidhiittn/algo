from __future__ import annotations
import io, zipfile
from pathlib import PurePosixPath
import pandas as pd
import streamlit as st

MAX_FILES = 5000
MAX_UNCOMPRESSED = 2_000_000_000
MAX_RATIO = 250
st.set_page_config(page_title="BTCUSDT Backtest Station", layout="wide")
st.title("BTCUSDT Backtest Station")
st.caption("ZIP inventory and basic diagnostics. No strategy assumptions are made without an explicit schema.")

upload = st.file_uploader("Upload a market-data or backtest ZIP", type=["zip"])
if upload:
    try:
        zf = zipfile.ZipFile(upload)
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > MAX_FILES:
            st.error(f"Archive rejected: {len(infos)} files exceeds limit {MAX_FILES}.")
            st.stop()
        total = sum(i.file_size for i in infos)
        if total > MAX_UNCOMPRESSED:
            st.error(f"Archive rejected: uncompressed size {total:,} exceeds safety limit.")
            st.stop()
        unsafe = [i.filename for i in infos if PurePosixPath(i.filename).is_absolute()
                  or ".." in PurePosixPath(i.filename).parts or "\\" in i.filename]
        if unsafe:
            st.error("Archive rejected: path traversal / unsafe path entries detected.")
            st.stop()
        encrypted = [i.filename for i in infos if i.flag_bits & 0x1]
        if encrypted:
            st.error("Archive rejected: encrypted entries are not supported.")
            st.stop()
        bombs = [i.filename for i in infos if i.file_size and i.compress_size == 0
                 or i.compress_size and i.file_size / i.compress_size > MAX_RATIO]
        if bombs:
            st.error("Archive rejected: suspicious compression ratio detected.")
            st.stop()
        st.success(f"Archive passed basic safety checks: {len(infos)} files, {total:,} uncompressed bytes.")
        inventory = pd.DataFrame([{"file":i.filename,"compressed_bytes":i.compress_size,
            "uncompressed_bytes":i.file_size,"compression_ratio":round(i.file_size/max(i.compress_size,1),2)}
            for i in infos])
        st.dataframe(inventory, use_container_width=True)
        csvs = [i for i in infos if i.filename.lower().endswith(".csv")]
        if csvs:
            chosen = st.selectbox("Preview CSV", [i.filename for i in csvs])
            info = next(i for i in csvs if i.filename == chosen)
            if info.file_size > 50_000_000:
                st.warning("Preview limited: selected CSV exceeds 50 MB.")
            else:
                raw = zf.read(info)
                try:
                    df = pd.read_csv(io.BytesIO(raw), nrows=10000)
                    st.write("Columns:", ", ".join(map(str, df.columns)))
                    st.dataframe(df.head(100), use_container_width=True)
                    st.metric("Preview rows loaded", f"{len(df):,}")
                except Exception as exc:
                    st.error(f"CSV preview failed: {exc}")
        st.info("Performance metrics require a documented trade log or equity-curve schema. This initial station does not infer returns or execution rules from arbitrary columns.")
    except zipfile.BadZipFile:
        st.error("The uploaded file is not a valid ZIP archive.")
