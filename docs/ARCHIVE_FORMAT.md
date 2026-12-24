# Archive format and safety

The Backtest Station accepts ZIP uploads and inventories file names, compressed/uncompressed sizes, and CSV previews. It rejects path traversal, encrypted entries, excessive file counts, oversized expanded archives, and extreme compression ratios. It does not extract archive contents to disk.

For reliable performance analytics, supply an explicit schema:
- Equity curve: timestamp, equity (and preferably benchmark_equity).
- Trades: entry_timestamp, exit_timestamp, side, entry_price, exit_price, quantity, fees.
- Forecasts: forecast_timestamp, target_timestamp, probability / quantiles, realized outcome.
- Market bars: timestamp, open, high, low, close, volume, symbol, interval.

Do not interpret arbitrary CSVs as trade results. Define execution, fees, funding, slippage, and annualization conventions before calculating Sharpe, drawdown, or profit factor.
