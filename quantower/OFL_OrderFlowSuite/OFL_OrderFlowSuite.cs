// ==================================================================================================
// OFL Order Flow Suite - one shared-feed Quantower indicator
// Combines delta candles, Dominator signals, and diagonal delta-stack zones.
// Bar assignment is based on the actual chart bar TimeLeft values (not a fixed time bucket), so the
// same logic follows 1m/5m/15m/1h/4h and other chart aggregations.
// ==================================================================================================
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using TradingPlatform.BusinessLayer;

namespace OFLOrderFlowSuite
{
    public sealed class OFL_OrderFlowSuite : Indicator
    {
        // -------------------------------- Delta candles ----------------------------------------------------
        [InputParameter("Enable Delta Candles", 10)]
        public bool EnableDeltaCandles = true;
        [InputParameter("Delta smoothing (bars)", 11, 1, 30, 1)]
        public int DeltaSmoothing = 4;
        [InputParameter("Delta scale lookback (bars)", 12, 10, 500, 5)]
        public int DeltaScaleLookback = 80;
        [InputParameter("Gradient scale", 13, 0.1, 10, 0.1)]
        public double DeltaGradientScale = 1.5;
        [InputParameter("Neutral threshold (%)", 14, 0, 50, 0.5)]
        public double DeltaNeutralPct = 5.0;
        [InputParameter("Strong buy candle", 15)]
        public Color DeltaBuyColor = Color.FromArgb(55, 165, 235);
        [InputParameter("Strong sell candle", 16)]
        public Color DeltaSellColor = Color.FromArgb(205, 75, 92);
        [InputParameter("Neutral candle", 17)]
        public Color DeltaNeutralColor = Color.FromArgb(105, 110, 120);

        // -------------------------------- Dominator -------------------------------------------------------
        [InputParameter("Enable Dominator stars", 30)]
        public bool EnableDominator = true;
        [InputParameter("Dominator percentile", 31, 60, 99, 1)]
        public int DomPctile = 92;
        [InputParameter("Dominator lookback (bars)", 32, 30, 600, 1)]
        public int DomLookback = 120;
        [InputParameter("Maximum stars (0 = all)", 33, 0, 500, 1)]
        public int DomMaxStars = 0;
        [InputParameter("Dominator star size (px)", 34, 3, 16, 1)]
        public int DomStarSize = 6;
        [InputParameter("Buy star color", 35)]
        public Color DomBuyColor = Color.FromArgb(70, 160, 245);
        [InputParameter("Sell star color", 36)]
        public Color DomSellColor = Color.FromArgb(235, 95, 110);

        // -------------------------------- Delta stack -----------------------------------------------------
        [InputParameter("Enable Delta Stack zones", 50)]
        public bool EnableStack = true;
        [InputParameter("Stack imbalance ratio (x)", 51, 1, 20, 1)]
        public int StackRatio = 3;
        [InputParameter("Minimum volume at price level", 52, 1, 5000, 1)]
        public int StackMinVol = 10;
        [InputParameter("Minimum stacked levels", 53, 2, 12, 1)]
        public int StackMinLevels = 3;
        [InputParameter("Bars to scan for stacks", 54, 20, 3000, 10)]
        public int StackBars = 400;
        [InputParameter("Maximum stack zones", 55, 1, 60, 1)]
        public int StackMaxZones = 14;
        [InputParameter("Require opposite volume at diagonal level", 56)]
        public bool StackRequireOppositeVolume = true;
        [InputParameter("Failed zone break (ticks)", 57, 0, 50, 1)]
        public int StackFailTicks = 2;
        [InputParameter("Zone extension (bars, 0 = chart edge)", 58, 0, 3000, 1)]
        public int StackExtendBars = 120;
        [InputParameter("Buy stack color", 59)]
        public Color StackBuyColor = Color.FromArgb(125, 100, 175, 245);
        [InputParameter("Sell stack color", 60)]
        public Color StackSellColor = Color.FromArgb(125, 235, 105, 125);

        // -------------------------------- Additional candle context ---------------------------------------
        [InputParameter("Enable delta/price divergence markers", 70)]
        public bool EnableDivergence = true;
        [InputParameter("Minimum delta share for divergence (%)", 71, 1, 90, 1)]
        public double DivergenceMinDeltaPct = 20;
        [InputParameter("Tick history (hours, 0 = loaded chart history)", 72, 0, 720, 1)]
        public int HistoryHours = 0;
        [InputParameter("Show feed status text", 73)]
        public bool ShowStatus = true;

        private readonly object sync = new object();
        private sealed class LevelFlow
        {
            public double Ask;
            public double Bid;
        }
        private sealed class BarFlow
        {
            public long Time;
            public double Buy;
            public double Sell;
            public double Total;
            public int Trades;
            public readonly Dictionary<long, LevelFlow> Levels = new Dictionary<long, LevelFlow>();
            public double Delta { get { return Buy - Sell; } }
        }
        private struct PendingTick
        {
            public long Time;
            public double Price;
            public double Volume;
            public sbyte Side;
        }
        private sealed class StackZone
        {
            public long Time;
            public int BarIndex;
            public double Low;
            public double High;
            public bool IsBuy;
            public int Levels;
            public double Volume;
            public double Score;
            public int Status; // 0 fresh, 1 retested/held, 2 failed
            public int EndIndex;
        }
        private sealed class DominatorSignal
        {
            public int BarIndex;
            public bool IsBuy;
        }
        private sealed class ChartCoordinateMap
        {
            public Func<DateTime, float> X;
            public Func<double, double> Y;
            public float GetX(DateTime time) { return this.X(time); }
            public double GetY(double price) { return this.Y(price); }
        }
        private struct ChartBar
        {
            public long Ticks;
            public DateTime Time;
            public double Open;
            public double High;
            public double Low;
            public double Close;
        }

        private readonly Dictionary<long, BarFlow> flows = new Dictionary<long, BarFlow>();
        private readonly List<PendingTick> pending = new List<PendingTick>();
        private readonly List<StackZone> zones = new List<StackZone>();
        private readonly List<DominatorSignal> signals = new List<DominatorSignal>();
        private ChartBar[] bars = new ChartBar[0];
        private int barCount;
        private double tickSize = 0.25;
        private double previousTradePrice = double.NaN;
        private sbyte previousTradeSide;
        private long historyEndTicks;
        private volatile bool isLoading;
        private volatile bool cancelLoad;
        private bool isSubscribed;
        private int feedGeneration;
        private int tickVersion;
        private int zoneVersion = -1;
        private int zoneBarCount = -1;
        private int zoneSettingsKey = int.MinValue;
        private int signalVersion = -1;
        private int signalBarCount = -1;
        private int signalSettingsKey = int.MinValue;
        private int lastPaintRefresh;
        private int lastZoneBuild;
        private int lastSignalBuild;
        private DateTime chartFirstBar;
        private DateTime chartMidBar;
        private SynchronizationContext chartContext;
        private Font statusFont;
        private MethodInfo chartRefreshMethod;
        private bool chartRefreshProbed;
        private string feedError = string.Empty;
        private PropertyInfo aggressorProperty;
        private bool aggressorPropertyProbed;

        public OFL_OrderFlowSuite() : base()
        {
            Name = "OFL Order Flow Suite";
            Description = "Delta candles, Dominator stars, and diagonal delta-stack zones using one tick feed.";
            SeparateWindow = false;
            AddLineSeries("internal", Color.Transparent, 1, LineStyle.Solid);
        }

        protected override void OnInit()
        {
            this.tickSize = this.Symbol != null && this.Symbol.TickSize > 0 ? this.Symbol.TickSize : 0.25;
            this.chartContext = SynchronizationContext.Current;
            if (this.statusFont != null) this.statusFont.Dispose();
            this.statusFont = new Font("Segoe UI", 8f, FontStyle.Regular, GraphicsUnit.Point);
            lock (this.sync)
            {
                this.ResetFeedState();
                this.SyncBars();
            }
            this.cancelLoad = false;
            this.isLoading = true;
            int generation = Interlocked.Increment(ref this.feedGeneration);
            if (this.Symbol != null && !this.isSubscribed)
            {
                this.Symbol.NewLast += this.OnNewLast;
                this.isSubscribed = true;
            }
            Task.Run(() => this.LoadHistoryAsync(generation));
        }

        protected override void OnUpdate(UpdateArgs args)
        {
            try
            {
                int index = this.Count - 1;
                if (index < 0 || this.HistoricalData == null || index >= this.HistoricalData.Count)
                {
                    this.SetBarColor(null);
                    return;
                }

                var item = this.HistoricalData[index, SeekOriginHistory.Begin] as HistoryItemBar;
                if (item == null)
                {
                    this.SetBarColor(null);
                    return;
                }

                this.SetValue(double.NaN);
                if (!this.EnableDeltaCandles)
                {
                    this.SetBarColor(null);
                    return;
                }

                Color candleColor;
                lock (this.sync)
                {
                    this.SyncBars();
                    candleColor = this.ComputeDeltaCandleColor(index, item.TimeLeft.Ticks);
                }
                this.SetBarColor(candleColor);
            }
            catch
            {
                // A transient chart rebuild should not interrupt the indicator's calculation cycle.
                this.SetBarColor(null);
            }
        }

        protected override void OnClear()
        {
            this.cancelLoad = true;
            this.isLoading = false;
            Interlocked.Increment(ref this.feedGeneration);
            if (this.isSubscribed && this.Symbol != null)
            {
                this.Symbol.NewLast -= this.OnNewLast;
                this.isSubscribed = false;
            }
            if (this.statusFont != null)
            {
                this.statusFont.Dispose();
                this.statusFont = null;
            }
            lock (this.sync) this.ResetFeedState();
        }

        private void ResetFeedState()
        {
            this.flows.Clear();
            this.pending.Clear();
            this.zones.Clear();
            this.signals.Clear();
            this.previousTradePrice = double.NaN;
            this.previousTradeSide = 0;
            this.historyEndTicks = 0;
            this.tickVersion++;
            this.zoneVersion = -1;
            this.zoneBarCount = -1;
            this.zoneSettingsKey = int.MinValue;
            this.signalVersion = -1;
            this.signalBarCount = -1;
            this.signalSettingsKey = int.MinValue;
            this.feedError = string.Empty;
            this.barCount = 0;
            this.chartFirstBar = DateTime.MinValue;
            this.chartMidBar = DateTime.MinValue;
        }

        // The chart series uses the platform's own timestamps. No minute/second interval is inferred.
        private void SyncBars()
        {
            int count = this.HistoricalData == null ? 0 : this.HistoricalData.Count;
            if (count <= 0)
            {
                this.barCount = 0;
                return;
            }
            if (this.bars.Length < count) Array.Resize(ref this.bars, count + 128);

            var firstItem = this.HistoricalData[0, SeekOriginHistory.Begin] as HistoryItemBar;
            if (firstItem == null) return;
            long firstTicks = firstItem.TimeLeft.Ticks;
            bool fullReload = this.barCount == 0 || count < this.barCount || count > this.barCount + 1;
            if (!fullReload && this.barCount > 0 && this.bars[0].Ticks != firstTicks) fullReload = true;
            if (!fullReload && this.barCount > 4)
            {
                int mid = this.barCount / 2;
                var midItem = this.HistoricalData[mid, SeekOriginHistory.Begin] as HistoryItemBar;
                if (midItem != null && this.bars[mid].Ticks != midItem.TimeLeft.Ticks) fullReload = true;
            }

            int start = fullReload ? 0 : Math.Max(0, this.barCount - 1);
            for (int i = start; i < count; i++)
            {
                var item = this.HistoricalData[i, SeekOriginHistory.Begin] as HistoryItemBar;
                if (item == null) continue;
                this.bars[i] = new ChartBar
                {
                    Ticks = item.TimeLeft.Ticks,
                    Time = item.TimeLeft,
                    Open = item.Open,
                    High = item.High,
                    Low = item.Low,
                    Close = item.Close
                };
            }
            this.barCount = count;

            if (fullReload)
            {
                DateTime midTime = this.bars[count / 2].Time;
                bool aggregationChanged = this.chartFirstBar != DateTime.MinValue &&
                    (this.chartFirstBar.Ticks != this.bars[0].Time.Ticks || this.chartMidBar.Ticks != midTime.Ticks);
                this.chartFirstBar = this.bars[0].Time;
                this.chartMidBar = midTime;
                if (aggregationChanged && !this.isLoading) this.ScheduleHistoryReload();
            }
        }

        private void ScheduleHistoryReload()
        {
            if (this.Symbol == null || this.isLoading) return;
            this.isLoading = true;
            this.historyEndTicks = 0;
            this.previousTradePrice = double.NaN;
            this.previousTradeSide = 0;
            this.flows.Clear();
            this.pending.Clear();
            this.zones.Clear();
            this.signals.Clear();
            this.tickVersion++;
            this.zoneVersion = -1;
            this.zoneBarCount = -1;
            this.zoneSettingsKey = int.MinValue;
            this.signalVersion = -1;
            this.signalBarCount = -1;
            this.signalSettingsKey = int.MinValue;
            int generation = Interlocked.Increment(ref this.feedGeneration);
            this.cancelLoad = false;
            Task.Run(() => this.LoadHistoryAsync(generation));
        }

        private int FindBarIndex(long timeTicks)
        {
            if (this.barCount <= 0 || timeTicks < this.bars[0].Ticks) return -1;
            int low = 0;
            int high = this.barCount - 1;
            while (low < high)
            {
                int mid = (low + high + 1) >> 1;
                if (this.bars[mid].Ticks <= timeTicks) low = mid;
                else high = mid - 1;
            }
            return low;
        }

        private sbyte ResolveSide(double price, sbyte side)
        {
            if (side == 0 && !double.IsNaN(this.previousTradePrice))
            {
                if (price > this.previousTradePrice) side = 1;
                else if (price < this.previousTradePrice) side = -1;
                else side = this.previousTradeSide;
            }
            this.previousTradePrice = price;
            if (side != 0) this.previousTradeSide = side;
            return side;
        }

        private void IngestTick(long timeTicks, double price, double volume, sbyte side)
        {
            if (volume <= 0 || double.IsNaN(price) || double.IsInfinity(price)) return;
            side = this.ResolveSide(price, side);
            if (side == 0) return;
            int index = this.FindBarIndex(timeTicks);
            if (index < 0 || index >= this.barCount) return;
            long barTime = this.bars[index].Ticks;
            BarFlow flow;
            if (!this.flows.TryGetValue(barTime, out flow))
            {
                flow = new BarFlow { Time = barTime };
                this.flows[barTime] = flow;
            }
            if (side > 0) flow.Buy += volume;
            else flow.Sell += volume;
            flow.Total += volume;
            flow.Trades++;
            long priceKey = (long)Math.Round(price / this.tickSize, MidpointRounding.AwayFromZero);
            LevelFlow level;
            if (!flow.Levels.TryGetValue(priceKey, out level))
            {
                level = new LevelFlow();
                flow.Levels[priceKey] = level;
            }
            if (side > 0) level.Ask += volume;
            else level.Bid += volume;
            this.tickVersion++;
        }

        private void LoadHistoryAsync(int generation)
        {
            try
            {
                this.LoadHistory(generation);
            }
            catch (Exception ex)
            {
                this.feedError = ex.Message;
                try { Core.Instance.Loggers.Log("OFL Order Flow Suite history: " + ex, LoggingLevel.Error); }
                catch { }
            }
            finally
            {
                lock (this.sync)
                {
                    if (generation == this.feedGeneration)
                    {
                        this.pending.Sort((a, b) => a.Time.CompareTo(b.Time));
                        for (int i = 0; i < this.pending.Count; i++)
                        {
                            PendingTick p = this.pending[i];
                            // The history snapshot already contains prints through historyEndTicks.
                            // Strictly newer live prints avoid the boundary double-count.
                            if (p.Time > this.historyEndTicks) this.IngestTick(p.Time, p.Price, p.Volume, p.Side);
                        }
                        this.pending.Clear();
                        this.isLoading = false;
                    }
                }
                this.RequestChartRefresh(true);
            }
        }

        private void LoadHistory(int generation)
        {
            if (this.Symbol == null || this.HistoricalData == null) return;
            DateTime from = DateTime.UtcNow.AddDays(-1);
            lock (this.sync)
            {
                this.SyncBars();
                if (this.barCount > 0) from = this.bars[0].Time;
            }
            if (this.HistoryHours > 0)
            {
                DateTime windowStart = DateTime.UtcNow.AddHours(-this.HistoryHours);
                if (windowStart > from) from = windowStart;
            }

            // Use trade prints (HistoryType.Last), not bid/ask quote updates.
            HistoricalData history = this.Symbol.GetHistory(Period.TICK1, this.Symbol.HistoryType, from);
            if (history == null) return;
            try
            {
                int count = history.Count;
                if (count <= 0) return;
                var lastItem = history[count - 1, SeekOriginHistory.Begin] as HistoryItemLast;
                long lastTicks = lastItem != null ? lastItem.TimeLeft.Ticks : DateTime.UtcNow.Ticks;
                if (!this.aggressorPropertyProbed)
                {
                    this.aggressorPropertyProbed = true;
                    this.aggressorProperty = typeof(HistoryItemLast).GetProperty("AggressorFlag");
                }

                const int chunkSize = 20000;
                for (int start = 0; start < count && !this.cancelLoad && generation == this.feedGeneration; start += chunkSize)
                {
                    int end = Math.Min(count, start + chunkSize);
                    lock (this.sync)
                    {
                        this.SyncBars();
                        for (int i = start; i < end; i++)
                        {
                            var item = history[i, SeekOriginHistory.Begin] as HistoryItemLast;
                            if (item == null) continue;
                            sbyte side = 0;
                            if (this.aggressorProperty != null)
                            {
                                try
                                {
                                    string flag = Convert.ToString(this.aggressorProperty.GetValue(item, null));
                                    if (string.Equals(flag, "Buy", StringComparison.OrdinalIgnoreCase)) side = 1;
                                    else if (string.Equals(flag, "Sell", StringComparison.OrdinalIgnoreCase)) side = -1;
                                }
                                catch { side = 0; }
                            }
                            this.IngestTick(item.TimeLeft.Ticks, item.Price, item.Volume, side);
                        }
                    }
                    this.RequestChartRefresh(false);
                }
                lock (this.sync) this.historyEndTicks = lastTicks;
            }
            finally
            {
                history.Dispose();
            }
        }

        private void OnNewLast(Symbol symbol, Last last)
        {
            if (last == null) return;
            lock (this.sync)
            {
                if (this.isLoading)
                {
                    this.pending.Add(new PendingTick
                    {
                        Time = last.Time.Ticks,
                        Price = last.Price,
                        Volume = last.Size,
                        Side = last.AggressorFlag == AggressorFlag.Buy ? (sbyte)1 :
                               last.AggressorFlag == AggressorFlag.Sell ? (sbyte)-1 : (sbyte)0
                    });
                    return;
                }
                if (last.Time.Ticks < this.historyEndTicks) return;
                this.SyncBars();
                this.IngestTick(last.Time.Ticks, last.Price, last.Size,
                    last.AggressorFlag == AggressorFlag.Buy ? (sbyte)1 :
                    last.AggressorFlag == AggressorFlag.Sell ? (sbyte)-1 : (sbyte)0);
            }
            this.RequestChartRefresh(false);
        }

        private void RequestChartRefresh(bool recalculateIndicator)
        {
            int now = Environment.TickCount;
            if (!recalculateIndicator && now - this.lastPaintRefresh < 80) return;
            this.lastPaintRefresh = now;
            try
            {
                Action refresh = () =>
                {
                    try
                    {
                        if (recalculateIndicator)
                        {
                            MethodInfo indicatorRefresh = this.GetType().GetMethod("Refresh", BindingFlags.Public | BindingFlags.Instance,
                                null, Type.EmptyTypes, null);
                            if (indicatorRefresh != null) indicatorRefresh.Invoke(this, null);
                        }
                        if (this.CurrentChart == null) return;
                        if (!this.chartRefreshProbed)
                        {
                            this.chartRefreshProbed = true;
                            Type type = this.CurrentChart.GetType();
                            foreach (string name in new[] { "Refresh", "Redraw", "Invalidate", "RedrawChart" })
                            {
                                MethodInfo method = type.GetMethod(name, BindingFlags.Public | BindingFlags.Instance,
                                    null, Type.EmptyTypes, null);
                                if (method != null) { this.chartRefreshMethod = method; break; }
                            }
                        }
                        if (this.chartRefreshMethod != null) this.chartRefreshMethod.Invoke(this.CurrentChart, null);
                    }
                    catch { }
                };
                if (this.chartContext != null) this.chartContext.Post(_ => refresh(), null);
                else refresh();
            }
            catch { }
        }

        // -------------------------------- Delta candle colour map ------------------------------------------
        private Color ComputeDeltaCandleColor(int barIndex, long timeKey)
        {
            if (barIndex < 0 || barIndex >= this.barCount) return this.DeltaNeutralColor;
            double weightedDelta = 0;
            double weightedVolume = 0;
            double totalWeight = 0;
            int smoothing = Math.Max(1, this.DeltaSmoothing);
            for (int n = 0; n < smoothing && barIndex - n >= 0; n++)
            {
                BarFlow f;
                if (!this.flows.TryGetValue(this.bars[barIndex - n].Ticks, out f)) continue;
                double weight = smoothing - n;
                weightedDelta += f.Delta * weight;
                weightedVolume += f.Total * weight;
                totalWeight += weight;
            }
            if (totalWeight <= 0 || weightedVolume <= 0) return this.DeltaNeutralColor;
            weightedDelta /= totalWeight;
            weightedVolume /= totalWeight;
            double deltaSharePct = Math.Abs(weightedDelta) / Math.Max(1e-9, weightedVolume) * 100.0;
            if (Math.Abs(weightedDelta) < 1e-9 || deltaSharePct < Math.Max(0, this.DeltaNeutralPct))
                return this.DeltaNeutralColor;

            int lookback = Math.Max(10, this.DeltaScaleLookback);
            double baseline = 0;
            int samples = 0;
            for (int i = Math.Max(0, barIndex - lookback + 1); i <= barIndex; i++)
            {
                BarFlow f;
                if (!this.flows.TryGetValue(this.bars[i].Ticks, out f)) continue;
                baseline += Math.Abs(f.Delta);
                samples++;
            }
            baseline = samples > 0 ? baseline / samples : Math.Abs(weightedDelta);
            double divisor = Math.Max(1e-9, baseline * Math.Max(0.1, this.DeltaGradientScale));
            double intensity = Math.Max(0, Math.Min(1, Math.Abs(weightedDelta) / divisor));
            Color target = weightedDelta > 0 ? this.DeltaBuyColor : this.DeltaSellColor;
            return Blend(this.DeltaNeutralColor, target, intensity);
        }

        private static Color Blend(Color from, Color to, double amount)
        {
            amount = Math.Max(0, Math.Min(1, amount));
            return Color.FromArgb(255,
                (int)Math.Round(from.R + (to.R - from.R) * amount),
                (int)Math.Round(from.G + (to.G - from.G) * amount),
                (int)Math.Round(from.B + (to.B - from.B) * amount));
        }

        // -------------------------------- Stack zone calculation -------------------------------------------
        private void RebuildZones()
        {
            int settingsKey = this.StackSettingsKey();
            if (this.zoneVersion == this.tickVersion && this.zoneBarCount == this.barCount && this.zoneSettingsKey == settingsKey) return;
            int buildNow = Environment.TickCount;
            if (buildNow - this.lastZoneBuild < 120 && this.zoneVersion >= 0) return;
            this.lastZoneBuild = buildNow;
            this.zones.Clear();
            if (!this.EnableStack || this.barCount <= 0)
            {
                this.zoneVersion = this.tickVersion;
                this.zoneBarCount = this.barCount;
                this.zoneSettingsKey = settingsKey;
                return;
            }
            int first = Math.Max(0, this.barCount - Math.Max(20, this.StackBars));
            int minimumLevels = Math.Max(2, this.StackMinLevels);
            double ratio = Math.Max(1, this.StackRatio);
            double minimumVolume = Math.Max(0.000001, this.StackMinVol);

            for (int bar = first; bar < this.barCount; bar++)
            {
                BarFlow flow;
                if (!this.flows.TryGetValue(this.bars[bar].Ticks, out flow) || flow.Levels.Count < minimumLevels + 1) continue;
                var keys = new List<long>(flow.Levels.Keys);
                keys.Sort();
                for (int side = 1; side >= -1; side -= 2)
                {
                    long runStart = 0;
                    long previousKey = long.MinValue;
                    int runLength = 0;
                    double runVolume = 0;
                    for (int p = 0; p <= keys.Count; p++)
                    {
                        bool isImbalance = false;
                        long key = p < keys.Count ? keys[p] : long.MaxValue;
                        LevelFlow current = null;
                        if (p < keys.Count) flow.Levels.TryGetValue(key, out current);
                        if (current != null)
                        {
                            long oppositeKey = side > 0 ? key - 1 : key + 1;
                            LevelFlow opposite;
                            bool hasOpposite = flow.Levels.TryGetValue(oppositeKey, out opposite);
                            double dominant = side > 0 ? current.Ask : current.Bid;
                            double other = hasOpposite ? (side > 0 ? opposite.Bid : opposite.Ask) : 0;
                            bool oppositeOk = !this.StackRequireOppositeVolume || (hasOpposite && other > 0);
                            isImbalance = dominant >= minimumVolume && oppositeOk && dominant >= ratio * other;
                            if (isImbalance && runLength > 0 && key != previousKey + 1)
                            {
                                this.TryAddStackZone(bar, side > 0, runStart, previousKey, runLength, runVolume, minimumLevels, minimumVolume);
                                runLength = 0;
                                runVolume = 0;
                            }
                            if (isImbalance)
                            {
                                if (runLength == 0) runStart = key;
                                runLength++;
                                runVolume += dominant;
                            }
                            else if (runLength > 0)
                            {
                                this.TryAddStackZone(bar, side > 0, runStart, previousKey, runLength, runVolume, minimumLevels, minimumVolume);
                                runLength = 0;
                                runVolume = 0;
                            }
                            previousKey = key;
                        }
                        else if (runLength > 0)
                        {
                            this.TryAddStackZone(bar, side > 0, runStart, previousKey, runLength, runVolume, minimumLevels, minimumVolume);
                            runLength = 0;
                            runVolume = 0;
                        }
                    }
                    if (runLength > 0)
                        this.TryAddStackZone(bar, side > 0, runStart, previousKey, runLength, runVolume, minimumLevels, minimumVolume);
                }
            }

            // Zone lifecycle: retests are recorded; a close beyond the invalidation edge ends the zone.
            double failureDistance = Math.Max(0, this.StackFailTicks) * this.tickSize;
            for (int z = 0; z < this.zones.Count; z++)
            {
                StackZone zone = this.zones[z];
                int extensionEnd = this.StackExtendBars > 0
                    ? Math.Min(this.barCount - 1, zone.BarIndex + this.StackExtendBars)
                    : this.barCount - 1;
                zone.EndIndex = extensionEnd;
                for (int j = zone.BarIndex + 1; j < this.barCount; j++)
                {
                    bool failed = zone.IsBuy
                        ? this.bars[j].Close < zone.Low - failureDistance
                        : this.bars[j].Close > zone.High + failureDistance;
                    bool retested = this.bars[j].High >= zone.Low && this.bars[j].Low <= zone.High;
                    if (failed)
                    {
                        zone.Status = 2;
                        zone.EndIndex = Math.Min(extensionEnd, j);
                        break;
                    }
                    if (retested) zone.Status = 1;
                    if (j >= extensionEnd) break;
                }
            }
            this.MergeNearbyZones();
            this.zoneVersion = this.tickVersion;
            this.zoneBarCount = this.barCount;
            this.zoneSettingsKey = settingsKey;
        }

        private int StackSettingsKey()
        {
            unchecked
            {
                int key = this.EnableStack ? 1 : 0;
                key = key * 31 + this.StackRatio;
                key = key * 31 + this.StackMinVol;
                key = key * 31 + this.StackMinLevels;
                key = key * 31 + this.StackBars;
                key = key * 31 + (this.StackRequireOppositeVolume ? 1 : 0);
                key = key * 31 + this.StackFailTicks;
                key = key * 31 + this.StackExtendBars;
                return key;
            }
        }

        private void TryAddStackZone(int bar, bool isBuy, long firstKey, long lastKey, int levels,
            double volume, int minimumLevels, double minimumVolume)
        {
            if (levels < minimumLevels) return;
            var zone = new StackZone
            {
                Time = this.bars[bar].Ticks,
                BarIndex = bar,
                IsBuy = isBuy,
                Levels = levels,
                Volume = volume,
                Low = firstKey * this.tickSize,
                High = (lastKey + 1) * this.tickSize,
                EndIndex = this.barCount - 1
            };
            zone.Score = levels * (1.0 + Math.Log10(1.0 + volume / minimumVolume));
            this.zones.Add(zone);
        }

        private void MergeNearbyZones()
        {
            // Merge duplicate/overlapping zones from nearby candles to reduce repeated translucent bands.
            this.zones.Sort((a, b) =>
            {
                int side = a.IsBuy.CompareTo(b.IsBuy);
                return side != 0 ? side : a.Low.CompareTo(b.Low);
            });
            var merged = new List<StackZone>();
            for (int i = 0; i < this.zones.Count; i++)
            {
                StackZone current = this.zones[i];
                StackZone match = null;
                for (int j = merged.Count - 1; j >= 0; j--)
                {
                    StackZone candidate = merged[j];
                    if (candidate.IsBuy != current.IsBuy) continue;
                    if (current.Low > candidate.High + this.tickSize || current.High < candidate.Low - this.tickSize) continue;
                    if (Math.Abs(current.BarIndex - candidate.BarIndex) > 12) continue;
                    match = candidate;
                    break;
                }
                if (match == null)
                {
                    merged.Add(current);
                    continue;
                }
                match.Low = Math.Min(match.Low, current.Low);
                match.High = Math.Max(match.High, current.High);
                match.Score = Math.Max(match.Score, current.Score) + current.Score * 0.15;
                match.Volume += current.Volume;
                match.Levels = Math.Max(match.Levels, current.Levels);
                match.BarIndex = Math.Min(match.BarIndex, current.BarIndex);
                match.Time = this.bars[match.BarIndex].Ticks;
                match.EndIndex = Math.Max(match.EndIndex, current.EndIndex);
                if (current.Status > match.Status) match.Status = current.Status;
            }
            this.zones.Clear();
            this.zones.AddRange(merged);
        }

        // -------------------------------- Dominator calculation --------------------------------------------
        private void RebuildDominatorSignals()
        {
            int settingsKey = this.DominatorSettingsKey();
            if (this.signalVersion == this.tickVersion && this.signalBarCount == this.barCount && this.signalSettingsKey == settingsKey) return;
            int buildNow = Environment.TickCount;
            if (buildNow - this.lastSignalBuild < 250 && this.signalVersion >= 0) return;
            this.lastSignalBuild = buildNow;
            this.signals.Clear();
            if (!this.EnableDominator || this.barCount < 35)
            {
                this.signalVersion = this.tickVersion;
                this.signalBarCount = this.barCount;
                this.signalSettingsKey = settingsKey;
                return;
            }
            int lookback = Math.Max(30, this.DomLookback);
            var pace = new double[this.barCount];
            var size = new double[this.barCount];
            var intensity = new double[this.barCount];
            var delta = new double[this.barCount];
            var valid = new bool[this.barCount];
            for (int i = 0; i < this.barCount; i++)
            {
                BarFlow flow;
                if (!this.flows.TryGetValue(this.bars[i].Ticks, out flow) || flow.Trades <= 0 || flow.Total <= 0) continue;
                pace[i] = flow.Trades;
                size[i] = flow.Total / flow.Trades;
                intensity[i] = Math.Abs(flow.Delta) / flow.Total;
                delta[i] = flow.Delta;
                valid[i] = true;
            }

            var pValues = new List<double>(lookback);
            var sValues = new List<double>(lookback);
            var iValues = new List<double>(lookback);
            // Exclude the currently forming bar: a marker is only committed after its candle closes.
            for (int bar = 1; bar < this.barCount - 1; bar++)
            {
                if (!valid[bar] || Math.Abs(delta[bar]) < 1e-9) continue;
                pValues.Clear(); sValues.Clear(); iValues.Clear();
                int start = Math.Max(0, bar - lookback);
                for (int j = start; j < bar; j++)
                {
                    if (!valid[j]) continue;
                    pValues.Add(pace[j]);
                    sValues.Add(size[j]);
                    iValues.Add(intensity[j]);
                }
                if (pValues.Count < 30) continue;
                if (pace[bar] >= Percentile(pValues, this.DomPctile) &&
                    size[bar] >= Percentile(sValues, this.DomPctile) &&
                    intensity[bar] >= Percentile(iValues, this.DomPctile))
                {
                    this.signals.Add(new DominatorSignal { BarIndex = bar, IsBuy = delta[bar] > 0 });
                }
            }
            this.signalVersion = this.tickVersion;
            this.signalBarCount = this.barCount;
            this.signalSettingsKey = settingsKey;
        }

        private int DominatorSettingsKey()
        {
            unchecked
            {
                int key = this.EnableDominator ? 1 : 0;
                key = key * 31 + this.DomPctile;
                key = key * 31 + this.DomLookback;
                return key;
            }
        }

        private static double Percentile(List<double> values, int percentile)
        {
            if (values.Count == 0) return double.MaxValue;
            var sorted = new List<double>(values);
            sorted.Sort();
            int index = (int)Math.Floor((sorted.Count - 1) * Math.Max(0, Math.Min(100, percentile)) / 100.0);
            return sorted[index];
        }

        // -------------------------------- Chart rendering --------------------------------------------------
        public override void OnPaintChart(PaintChartEventArgs args)
        {
            base.OnPaintChart(args);
            if (this.CurrentChart == null || this.HistoricalData == null || this.statusFont == null) return;
            var nativeConverter = this.CurrentChart.MainWindow.CoordinatesConverter;
            var converter = new ChartCoordinateMap
            {
                X = time => (float)nativeConverter.GetChartX(time),
                Y = price => nativeConverter.GetChartY(price)
            };
            Graphics graphics = args.Graphics;
            GraphicsState saved = graphics.Save();
            SmoothingMode oldSmoothing = graphics.SmoothingMode;
            try
            {
                graphics.SetClip(args.Rectangle);
                graphics.SmoothingMode = SmoothingMode.AntiAlias;
                lock (this.sync)
                {
                    this.SyncBars();
                    if (this.barCount < 3) return;
                    this.RebuildZones();
                    this.RebuildDominatorSignals();
                    float barWidth = Math.Max(1f, this.CurrentChart.BarsWidth);
                    int firstVisible = this.FindFirstVisible(args.Rectangle, converter);
                    int lastVisible = this.FindLastVisible(args.Rectangle, converter);
                    if (firstVisible < 0 || lastVisible < firstVisible) return;
                    this.PaintStackZones(graphics, args.Rectangle, converter, firstVisible, lastVisible, barWidth);
                    this.PaintDivergence(graphics, converter, firstVisible, lastVisible);
                    this.PaintDominator(graphics, converter, firstVisible, lastVisible);
                    if (this.ShowStatus)
                    {
                        string message = this.isLoading ? "OFL Order Flow Suite · loading trade history" :
                            this.feedError.Length > 0 ? "OFL Order Flow Suite · feed warning" :
                            "OFL Order Flow Suite · live";
                        Color c = this.feedError.Length > 0 ? Color.FromArgb(220, 245, 135, 105) :
                            this.isLoading ? Color.FromArgb(220, 235, 195, 105) : Color.FromArgb(165, 155, 165, 180);
                        using (var brush = new SolidBrush(c)) graphics.DrawString(message, this.statusFont, brush, args.Rectangle.Left + 7, args.Rectangle.Top + 5);
                    }
                }
            }
            catch (Exception ex)
            {
                this.feedError = ex.Message;
            }
            finally
            {
                graphics.SmoothingMode = oldSmoothing;
                graphics.Restore(saved);
            }
        }

        private int FindFirstVisible(Rectangle rectangle, ChartCoordinateMap converter)
        {
            int first = -1;
            for (int i = 0; i < this.barCount; i++)
            {
                float x = (float)converter.GetX(this.bars[i].Time) + this.CurrentChart.BarsWidth / 2f;
                if (x >= rectangle.Left - this.CurrentChart.BarsWidth && x <= rectangle.Right + this.CurrentChart.BarsWidth)
                {
                    first = i;
                    break;
                }
            }
            return first;
        }

        private int FindLastVisible(Rectangle rectangle, ChartCoordinateMap converter)
        {
            int last = -1;
            for (int i = this.barCount - 1; i >= 0; i--)
            {
                float x = (float)converter.GetX(this.bars[i].Time) + this.CurrentChart.BarsWidth / 2f;
                if (x >= rectangle.Left - this.CurrentChart.BarsWidth && x <= rectangle.Right + this.CurrentChart.BarsWidth)
                {
                    last = i;
                    break;
                }
            }
            return last;
        }

        private float BarX(int index, ChartCoordinateMap converter)
        {
            return (float)converter.GetX(this.bars[index].Time) + this.CurrentChart.BarsWidth / 2f;
        }

        private void PaintStackZones(Graphics g, Rectangle rectangle, ChartCoordinateMap converter,
            int firstVisible, int lastVisible, float barWidth)
        {
            if (!this.EnableStack || this.zones.Count == 0) return;
            var visible = new List<StackZone>();
            for (int i = 0; i < this.zones.Count; i++)
            {
                StackZone zone = this.zones[i];
                int right = Math.Min(this.barCount - 1, zone.EndIndex);
                if (right < firstVisible || zone.BarIndex > lastVisible) continue;
                visible.Add(zone);
            }
            visible.Sort((a, b) => b.Score.CompareTo(a.Score));
            if (visible.Count > Math.Max(1, this.StackMaxZones)) visible.RemoveRange(Math.Max(1, this.StackMaxZones), visible.Count - Math.Max(1, this.StackMaxZones));
            visible.Sort((a, b) => a.Score.CompareTo(b.Score));
            double maxScore = 1;
            for (int i = 0; i < visible.Count; i++) maxScore = Math.Max(maxScore, visible[i].Score);

            for (int i = 0; i < visible.Count; i++)
            {
                StackZone zone = visible[i];
                int leftIndex = Math.Max(0, zone.BarIndex);
                int rightIndex = Math.Max(leftIndex, Math.Min(this.barCount - 1, zone.EndIndex));
                float x1 = Math.Max(rectangle.Left, BarX(leftIndex, converter) - barWidth / 2f);
                float x2 = Math.Min(rectangle.Right, BarX(rightIndex, converter) + barWidth / 2f);
                if (x2 <= x1) continue;
                float yTop = (float)converter.GetY(zone.High);
                float yBottom = (float)converter.GetY(zone.Low);
                if (yBottom < rectangle.Top || yTop > rectangle.Bottom) continue;
                Color baseColor = zone.IsBuy ? this.StackBuyColor : this.StackSellColor;
                int alpha = (int)Math.Max(18, Math.Min(95, 24 + 70 * zone.Score / maxScore));
                if (zone.Status == 2) alpha = Math.Max(12, alpha / 2);
                Color fill = Color.FromArgb(alpha, baseColor.R, baseColor.G, baseColor.B);
                Color edge = Color.FromArgb(Math.Min(220, alpha + 65), baseColor.R, baseColor.G, baseColor.B);
                using (var fillBrush = new SolidBrush(fill))
                using (var edgePen = new Pen(edge, 1f))
                {
                    if (zone.Status == 2) edgePen.DashStyle = DashStyle.Dash;
                    g.FillRectangle(fillBrush, x1, yTop, x2 - x1, Math.Max(2f, yBottom - yTop));
                    g.DrawRectangle(edgePen, x1, yTop, x2 - x1, Math.Max(2f, yBottom - yTop));
                    if (zone.Status == 1)
                    {
                        float defendedEdge = zone.IsBuy ? yBottom : yTop;
                        using (var defendedPen = new Pen(Color.FromArgb(210, baseColor.R, baseColor.G, baseColor.B), 2f))
                            g.DrawLine(defendedPen, x1, defendedEdge, x2, defendedEdge);
                    }
                }
            }
        }

        private void PaintDominator(Graphics g, ChartCoordinateMap converter, int firstVisible, int lastVisible)
        {
            if (!this.EnableDominator || this.signals.Count == 0) return;
            int firstSignal = Math.Max(0, this.signals.Count - Math.Max(1, this.DomMaxStars));
            if (this.DomMaxStars == 0) firstSignal = 0;
            for (int i = firstSignal; i < this.signals.Count; i++)
            {
                DominatorSignal signal = this.signals[i];
                int index = signal.BarIndex;
                if (index < firstVisible || index > lastVisible || index >= this.barCount) continue;
                float x = this.BarX(index, converter);
                double price = signal.IsBuy ? this.bars[index].Low : this.bars[index].High;
                float y = (float)converter.GetY(price) + (signal.IsBuy ? 10f : -10f);
                float radius = Math.Max(2f, this.DomStarSize);
                Color color = signal.IsBuy ? this.DomBuyColor : this.DomSellColor;
                PointF[] points = StarPoints(x, y, radius);
                using (var brush = new SolidBrush(color))
                using (var pen = new Pen(Color.FromArgb(210, color.R, color.G, color.B), 1f))
                {
                    g.FillPolygon(brush, points);
                    g.DrawPolygon(pen, points);
                }
            }
        }

        private void PaintDivergence(Graphics g, ChartCoordinateMap converter, int firstVisible, int lastVisible)
        {
            if (!this.EnableDivergence) return;
            int start = Math.Max(1, firstVisible);
            for (int i = start; i <= lastVisible; i++)
            {
                BarFlow flow;
                if (!this.flows.TryGetValue(this.bars[i].Ticks, out flow) || flow.Total <= 0) continue;
                double share = Math.Abs(flow.Delta) / flow.Total * 100.0;
                if (share < Math.Max(1, this.DivergenceMinDeltaPct)) continue;
                bool bullish = this.bars[i].Close < this.bars[i - 1].Close && flow.Delta > 0;
                bool bearish = this.bars[i].Close > this.bars[i - 1].Close && flow.Delta < 0;
                if (!bullish && !bearish) continue;
                float x = this.BarX(i, converter);
                float y = (float)converter.GetY(bullish ? this.bars[i].Low : this.bars[i].High) + (bullish ? 16f : -16f);
                PointF[] triangle = new PointF[3];
                if (bullish)
                {
                    triangle[0] = new PointF(x, y - 5f);
                    triangle[1] = new PointF(x - 4.5f, y + 3.5f);
                    triangle[2] = new PointF(x + 4.5f, y + 3.5f);
                }
                else
                {
                    triangle[0] = new PointF(x, y + 5f);
                    triangle[1] = new PointF(x - 4.5f, y - 3.5f);
                    triangle[2] = new PointF(x + 4.5f, y - 3.5f);
                }
                Color color = bullish ? Color.FromArgb(220, 115, 125, 255) : Color.FromArgb(220, 235, 125, 145);
                using (var brush = new SolidBrush(color)) g.FillPolygon(brush, triangle);
            }
        }

        private static PointF[] StarPoints(float cx, float cy, float radius)
        {
            var points = new PointF[10];
            for (int i = 0; i < 10; i++)
            {
                double angle = -Math.PI / 2 + i * Math.PI / 5;
                double r = i % 2 == 0 ? radius : radius * 0.43;
                points[i] = new PointF(cx + (float)(Math.Cos(angle) * r), cy + (float)(Math.Sin(angle) * r));
            }
            return points;
        }
    }
}