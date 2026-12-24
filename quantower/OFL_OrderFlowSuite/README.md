# OFL Order Flow Suite (Quantower)

A single chart indicator combining three candle-focused order-flow tools:

1. **Delta Candles** — colors candle bodies/wicks by weighted smoothed bar delta. Positive delta fades from neutral gray toward cyan/blue; negative delta fades toward muted red.
2. **Dominator** — small buy/sell stars when trade pace, average trade size, and one-sided delta intensity all exceed their own recent lookback percentile.
3. **Delta Stack** — translucent blue/red price bands derived from consecutive diagonal footprint imbalances. Retested zones get a defended-edge line; failed zones fade and use a dashed outline.
4. **Delta/price divergence markers** — small arrows when price direction and bar delta disagree.

The delta profile is intentionally not included.

## Timeframe handling

The indicator does not assume that a bar is one minute, five minutes, or any fixed number of seconds. It maps each trade to the most recent actual chart bar start (`HistoryItemBar.TimeLeft`) using a binary search. The same mapping is used for time-based periods and chart aggregations that expose a bar timestamp. When Quantower reinitializes an indicator after a chart aggregation change, the tick feed is loaded again against the new bar timestamps.

The footprint is accumulated per bar as ticks arrive. It does not retain a capped two-million-tick list, so older bars in the chart's loaded range keep their aggregates for Delta Candles, Dominator, and Stack calculations.

## Build and install

Requirements:

- Quantower installed locally.
- .NET 10 SDK (the supplied project targets `net10.0-windows`).
- `TradingPlatform.BusinessLayer.dll` from the Quantower `TradingPlatform\bin` folder.

Open PowerShell in this folder and run:

```powershell
.\Build-OFL-OrderFlowSuite.ps1
```

For a non-default installation:

```powershell
.\Build-OFL-OrderFlowSuite.ps1 `
  -QuantowerBin 'D:\Quantower\TradingPlatform\bin' `
  -IndicatorOut 'D:\Quantower\Settings\Scripts\Indicators\OFL_OrderFlowSuite'
```

The script builds only this project and does not delete existing indicator folders or shared build directories.

## Important calculation notes

- Trade side uses the feed's aggressor flag when present. If the feed marks a trade neutral/unknown, a tick rule is used (up = buy, down = sell, unchanged = previous side).
- A bar's delta is aggressive buy volume minus aggressive sell volume.
- Delta candle smoothing is a weighted trailing average; gradient intensity is scaled against average absolute delta over the selected lookback. This is a clean recreation based on the visual reference and the available `delta_heatmap.dll` metadata, not a claim that its unavailable original source has been exactly reproduced.
- Stack diagonal comparisons follow the documented formulas: `Ask[k] >= ratio × Bid[k-1]` for buy stacks and `Bid[k] >= ratio × Ask[k+1]` for sell stacks. By default, the opposite diagonal level must contain actual volume; enable the corresponding setting only if you intentionally want zero-volume comparisons.
- Dominator signals are calculated on completed candles (the currently forming candle is excluded), so stars do not flicker intrabar.

## Data/history

`Tick history (hours, 0 = loaded chart history)` defaults to `0`, so the indicator requests trade history starting at the oldest loaded chart bar. Set a positive number to reduce history download and limit calculations to that recent window. Tick availability and aggressor classification depend on the connected broker/data feed.

## Visual defaults

- Delta candles: neutral gray, cyan/blue buy pressure, muted red sell pressure.
- Stack zones: translucent blue for buy stacks and red for sell stacks.
- Dominator stars: blue for positive delta, red for negative delta.

The default layout is intentionally candle-first. No delta profile or histogram is drawn.