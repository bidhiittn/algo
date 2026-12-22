#!/usr/bin/env bash
set -euo pipefail; cd "$(dirname "$0")"
pip install -q requests pandas numpy yfinance pyarrow
python acquire_fred.py; python acquire_yahoo.py; python process_features.py; python audit.py
python secret_scan.py .. ; (cd ../.. && zip -qr BTCUSDT_MACRO_DATA_COMPLETE.zip macro_data -x 'macro_data/.env')
