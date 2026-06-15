package pricecycleml

import (
	"math"

	"quantsaas/internal/quant"
)

type FeatureSnapshot struct {
	BarCount                       int
	Price                          float64
	PreviousClose                  float64
	LogReturn1D                    float64
	LogReturn2D                    float64
	LogReturn3D                    float64
	LogReturn7D                    float64
	LogReturn14D                   float64
	LogReturn30D                   float64
	Return30D                      float64
	Return60D                      float64
	Return90D                      float64
	Return180D                     float64
	Return365D                     float64
	RealizedVol7D                  float64
	RealizedVol14D                 float64
	RealizedVol30D                 float64
	RealizedVol90D                 float64
	RealizedVol180D                float64
	HighLowRange                   float64
	CloseOpenReturn                float64
	TrueRange                      float64
	ATR14D                         float64
	ATR30D                         float64
	ATRPct14D                      float64
	ATRPct30D                      float64
	SMA20D                         float64
	SMA50D                         float64
	SMA100D                        float64
	SMA200D                        float64
	SMA20W                         float64
	SMA50W                         float64
	CloseToSMA20D                  float64
	CloseToSMA50D                  float64
	CloseToSMA100D                 float64
	CloseToSMA200D                 float64
	CloseToSMA20W                  float64
	CloseToSMA50W                  float64
	SMA50DSlope                    float64
	SMA200DSlope                   float64
	SMA20WSlope                    float64
	SMA50WSlope                    float64
	Momentum30D                    float64
	Momentum90D                    float64
	Momentum180D                   float64
	Momentum365D                   float64
	ROC30D                         float64
	ROC90D                         float64
	ROC180D                        float64
	MACDPriceOnly                  float64
	MACDSignalPriceOnly            float64
	MACDHistPriceOnly              float64
	CumulativeATHToDate            float64
	DrawdownFromCumulativeATH      float64
	RollingATH365D                 float64
	DrawdownFromRollingATH365D     float64
	RollingATH730D                 float64
	DrawdownFromRollingATH730D     float64
	RollingLow365D                 float64
	ReboundFromRollingLow365D      float64
	RollingLow730D                 float64
	ReboundFromRollingLow730D      float64
	DaysSinceCumulativeATH         int
	DaysSinceRollingATH365D        int
	DaysSinceRollingATH730D        int
	DaysSinceRollingLow365D        int
	DaysSinceRollingLow730D        int
	RollingPricePercentile365D     float64
	RollingPricePercentile730D     float64
	RollingReturnPercentile365D    float64
	RollingVolPercentile365D       float64
	ZScoreClose365D                float64
	ZScoreClose730D                float64
	CandleBodyPct                  float64
	UpperShadowPct                 float64
	LowerShadowPct                 float64
	ClosePositionInRange           float64
	GapPct                         float64
	DaysSinceHalving               int
	EstimatedDaysToNextHalving     int
	CycleProgressRatio             float64
	CyclePhaseSin                  float64
	CyclePhaseCos                  float64
	DaysSinceHalvingTopWindowScore float64
	TopPreheatWindowFlag           bool
	TopCoreWindowFlag              bool
	TopLateWindowFlag              bool
	TopInvalidWindowFlag           bool
	BottomPreheatWindowFlag        bool
	BottomCoreWindowFlag           bool
	BottomLateWindowFlag           bool
	BottomInvalidWindowFlag        bool
	PreHalvingBottomPreheatFlag    bool
	PreHalvingBottomCoreFlag       bool
	PreHalvingBottomLateFlag       bool
	CrossedAboveSMA200D            bool
	CrossedAboveSMA20W             bool
	CrossedBelowSMA20W             bool
	CrossedBelowSMA50W             bool
	Momentum30DRecovered           bool
	Momentum90DRecovered           bool
}

func BuildFeatureSeries(bars []quant.PriceBar, config Config) []FeatureSnapshot {
	config = ClampConfig(config)
	out := make([]FeatureSnapshot, 0, len(bars))
	for i := range bars {
		out = append(out, buildFeatures(bars[:i+1], config))
	}
	return out
}

func buildFeatures(bars []quant.PriceBar, config Config) FeatureSnapshot {
	feature := FeatureSnapshot{BarCount: len(bars)}
	if len(bars) == 0 {
		return feature
	}
	closes := closesFromPriceBars(bars)
	price := closes[len(closes)-1]
	bar := bars[len(bars)-1]
	feature.Price = price
	if len(closes) > 1 {
		feature.PreviousClose = closes[len(closes)-2]
	}

	feature.LogReturn1D = logReturn(closes, 1)
	feature.LogReturn2D = logReturn(closes, 2)
	feature.LogReturn3D = logReturn(closes, 3)
	feature.LogReturn7D = logReturn(closes, 7)
	feature.LogReturn14D = logReturn(closes, 14)
	feature.LogReturn30D = logReturn(closes, 30)
	feature.Return30D = simpleReturn(closes, 30)
	feature.Return60D = simpleReturn(closes, 60)
	feature.Return90D = simpleReturn(closes, 90)
	feature.Return180D = simpleReturn(closes, 180)
	feature.Return365D = simpleReturn(closes, 365)
	feature.RealizedVol7D = math.Max(realizedVol(closes, 7), config.VolFloor)
	feature.RealizedVol14D = math.Max(realizedVol(closes, 14), config.VolFloor)
	feature.RealizedVol30D = math.Max(realizedVol(closes, 30), config.VolFloor)
	feature.RealizedVol90D = math.Max(realizedVol(closes, 90), config.VolFloor)
	feature.RealizedVol180D = math.Max(realizedVol(closes, 180), config.VolFloor)

	if bar.High > 0 && bar.Low > 0 {
		feature.HighLowRange = safeLogRatio(bar.High, bar.Low)
	}
	feature.CloseOpenReturn = safeLogRatio(bar.Close, bar.Open)
	feature.TrueRange = trueRangeAt(bars, len(bars)-1)
	feature.ATR14D = atr(bars, config.ATR14D)
	feature.ATR30D = atr(bars, config.ATR30D)
	if price > 0 {
		feature.ATRPct14D = feature.ATR14D / price
		feature.ATRPct30D = feature.ATR30D / price
	}

	feature.SMA20D = sma(closes, config.SMA20D)
	feature.SMA50D = sma(closes, config.SMA50D)
	feature.SMA100D = sma(closes, config.SMA100D)
	feature.SMA200D = sma(closes, config.SMA200D)
	feature.SMA20W = sma(closes, config.SMA20W)
	feature.SMA50W = sma(closes, config.SMA50W)
	feature.CloseToSMA20D = safeLogRatio(price, feature.SMA20D)
	feature.CloseToSMA50D = safeLogRatio(price, feature.SMA50D)
	feature.CloseToSMA100D = safeLogRatio(price, feature.SMA100D)
	feature.CloseToSMA200D = safeLogRatio(price, feature.SMA200D)
	feature.CloseToSMA20W = safeLogRatio(price, feature.SMA20W)
	feature.CloseToSMA50W = safeLogRatio(price, feature.SMA50W)
	feature.SMA50DSlope = smaSlope(closes, config.SMA50D)
	feature.SMA200DSlope = smaSlope(closes, config.SMA200D)
	feature.SMA20WSlope = smaSlope(closes, config.SMA20W)
	feature.SMA50WSlope = smaSlope(closes, config.SMA50W)

	feature.Momentum30D = feature.Return30D
	feature.Momentum90D = feature.Return90D
	feature.Momentum180D = feature.Return180D
	feature.Momentum365D = feature.Return365D
	feature.ROC30D = feature.Return30D
	feature.ROC90D = feature.Return90D
	feature.ROC180D = feature.Return180D
	feature.MACDPriceOnly, feature.MACDSignalPriceOnly, feature.MACDHistPriceOnly = macdValues(closes, config.MACDFast, config.MACDSlow, config.MACDSignal)

	cumATH, cumATHIdx := highestClose(closes)
	feature.CumulativeATHToDate = cumATH
	feature.DaysSinceCumulativeATH = len(closes) - 1 - cumATHIdx
	feature.DrawdownFromCumulativeATH = drawdown(price, cumATH)
	rolling365 := rollingWindow(closes, 365)
	rolling730 := rollingWindow(closes, 730)
	ath365, ath365Idx := highestClose(rolling365)
	ath730, ath730Idx := highestClose(rolling730)
	low365, low365Idx := lowestClose(rolling365)
	low730, low730Idx := lowestClose(rolling730)
	feature.RollingATH365D = ath365
	feature.DrawdownFromRollingATH365D = drawdown(price, ath365)
	feature.RollingATH730D = ath730
	feature.DrawdownFromRollingATH730D = drawdown(price, ath730)
	feature.RollingLow365D = low365
	feature.ReboundFromRollingLow365D = rebound(price, low365)
	feature.RollingLow730D = low730
	feature.ReboundFromRollingLow730D = rebound(price, low730)
	feature.DaysSinceRollingATH365D = len(rolling365) - 1 - ath365Idx
	feature.DaysSinceRollingATH730D = len(rolling730) - 1 - ath730Idx
	feature.DaysSinceRollingLow365D = len(rolling365) - 1 - low365Idx
	feature.DaysSinceRollingLow730D = len(rolling730) - 1 - low730Idx
	feature.RollingPricePercentile365D = percentileRank(rolling365, price)
	feature.RollingPricePercentile730D = percentileRank(rolling730, price)
	returns30 := returnWindow(closes, 30, 365)
	feature.RollingReturnPercentile365D = percentileRank(returns30, feature.Return30D)
	vol30Series := rollingVolWindow(closes, 30, 365)
	feature.RollingVolPercentile365D = percentileRank(vol30Series, feature.RealizedVol30D)
	feature.ZScoreClose365D = zscore(rolling365, price)
	feature.ZScoreClose730D = zscore(rolling730, price)

	candleRange := bar.High - bar.Low
	if candleRange > 0 {
		feature.CandleBodyPct = math.Abs(bar.Close-bar.Open) / candleRange
		feature.UpperShadowPct = (bar.High - math.Max(bar.Open, bar.Close)) / candleRange
		feature.LowerShadowPct = (math.Min(bar.Open, bar.Close) - bar.Low) / candleRange
		feature.ClosePositionInRange = (bar.Close - bar.Low) / candleRange
	}
	if feature.PreviousClose > 0 {
		feature.GapPct = bar.Open/feature.PreviousClose - 1
	}

	attachCycleFeatures(&feature, bar.OpenTime, config)
	attachCrossFeatures(&feature, bars, config)
	return feature
}

func rollingVolWindow(closes []float64, period int, window int) []float64 {
	if len(closes) <= period {
		return nil
	}
	start := period
	if window > 0 && len(closes)-window > start {
		start = len(closes) - window
	}
	out := make([]float64, 0, len(closes)-start)
	for i := start; i < len(closes); i++ {
		out = append(out, realizedVol(closes[:i+1], period))
	}
	return out
}

func drawdown(price, high float64) float64 {
	if price <= 0 || high <= 0 {
		return 0
	}
	return quant.ClipFloat64(1-price/high, 0, 1)
}

func rebound(price, low float64) float64 {
	if price <= 0 || low <= 0 {
		return 0
	}
	return price/low - 1
}

func attachCycleFeatures(feature *FeatureSnapshot, nowMS int64, config Config) {
	lastHalving := latestHalvingAtOrBefore(config.HalvingDatesMS, nowMS)
	if lastHalving == 0 {
		return
	}
	feature.DaysSinceHalving = int((nowMS - lastHalving) / dayMillis)
	nextHalving := estimateNextHalving(config, lastHalving, nowMS)
	if nextHalving > nowMS {
		feature.EstimatedDaysToNextHalving = int((nextHalving - nowMS) / dayMillis)
	}
	if config.AverageCycleDays > 0 {
		feature.CycleProgressRatio = quant.ClipFloat64(float64(feature.DaysSinceHalving)/float64(config.AverageCycleDays), 0, 2)
		phase := 2 * math.Pi * feature.CycleProgressRatio
		feature.CyclePhaseSin = math.Sin(phase)
		feature.CyclePhaseCos = math.Cos(phase)
	}
	feature.TopPreheatWindowFlag = inWindow(feature.DaysSinceHalving, config.TopPreheatStartDays, config.TopPreheatEndDays)
	feature.TopCoreWindowFlag = inWindow(feature.DaysSinceHalving, config.TopCoreStartDays, config.TopCoreEndDays)
	feature.TopLateWindowFlag = inWindow(feature.DaysSinceHalving, config.TopLateStartDays, config.TopLateEndDays)
	feature.TopInvalidWindowFlag = feature.DaysSinceHalving > config.TopInvalidAfterDays
	switch {
	case feature.TopCoreWindowFlag:
		feature.DaysSinceHalvingTopWindowScore = 1
	case feature.TopPreheatWindowFlag || feature.TopLateWindowFlag:
		feature.DaysSinceHalvingTopWindowScore = 0.5
	default:
		feature.DaysSinceHalvingTopWindowScore = 0
	}
	bottomAges := []int{feature.DaysSinceCumulativeATH, feature.DaysSinceRollingATH365D, feature.DaysSinceRollingATH730D}
	for _, age := range bottomAges {
		feature.BottomPreheatWindowFlag = feature.BottomPreheatWindowFlag || inWindow(age, config.BottomPreheatStartDays, config.BottomPreheatEndDays)
		feature.BottomCoreWindowFlag = feature.BottomCoreWindowFlag || inWindow(age, config.BottomCoreStartDays, config.BottomCoreEndDays)
		feature.BottomLateWindowFlag = feature.BottomLateWindowFlag || inWindow(age, config.BottomLateStartDays, config.BottomLateEndDays)
		feature.BottomInvalidWindowFlag = feature.BottomInvalidWindowFlag || age > config.BottomInvalidAfterDays
	}
	daysToNext := feature.EstimatedDaysToNextHalving
	feature.PreHalvingBottomCoreFlag = inWindow(daysToNext, config.PreHalvingCoreStartDays, config.PreHalvingCoreEndDays)
	feature.PreHalvingBottomPreheatFlag = inWindow(daysToNext, config.PreHalvingWideStartDays, config.PreHalvingCoreStartDays-1)
	feature.PreHalvingBottomLateFlag = inWindow(daysToNext, config.PreHalvingCoreEndDays+1, config.PreHalvingWideEndDays)
}

func latestHalvingAtOrBefore(halvings []int64, nowMS int64) int64 {
	latest := int64(0)
	for _, halving := range halvings {
		if halving <= nowMS && halving > latest {
			latest = halving
		}
	}
	return latest
}

func estimateNextHalving(config Config, lastHalving, nowMS int64) int64 {
	average := int64(config.AverageCycleDays) * dayMillis
	next := lastHalving + average
	for next <= nowMS {
		next += average
	}
	lastConfigured := int64(0)
	for _, halving := range config.HalvingDatesMS {
		if halving > lastConfigured {
			lastConfigured = halving
		}
	}
	if nowMS >= lastConfigured && config.EstimatedNextHalvingMS > nowMS {
		return config.EstimatedNextHalvingMS
	}
	return next
}

func attachCrossFeatures(feature *FeatureSnapshot, bars []quant.PriceBar, config Config) {
	if len(bars) < 2 {
		return
	}
	current := bars[len(bars)-1].Close
	prev := bars[len(bars)-2].Close
	prevBars := bars[:len(bars)-1]
	prevCloses := closesFromPriceBars(prevBars)
	prevSMA200 := sma(prevCloses, config.SMA200D)
	prevSMA20W := sma(prevCloses, config.SMA20W)
	prevSMA50W := sma(prevCloses, config.SMA50W)
	feature.CrossedAboveSMA200D = prev <= prevSMA200 && current > feature.SMA200D && feature.SMA200D > 0
	feature.CrossedAboveSMA20W = prev <= prevSMA20W && current > feature.SMA20W && feature.SMA20W > 0
	feature.CrossedBelowSMA20W = prev >= prevSMA20W && current < feature.SMA20W && feature.SMA20W > 0
	feature.CrossedBelowSMA50W = prev >= prevSMA50W && current < feature.SMA50W && feature.SMA50W > 0
	prevReturn30 := simpleReturn(prevCloses, 30)
	prevReturn90 := simpleReturn(prevCloses, 90)
	feature.Momentum30DRecovered = prevReturn30 <= 0 && feature.Return30D > 0
	feature.Momentum90DRecovered = prevReturn90 <= 0 && feature.Return90D > 0
}

func priceBarsFromInput(input quant.StrategyInput) []quant.PriceBar {
	if len(input.PriceBars) > 0 {
		return input.PriceBars
	}
	out := make([]quant.PriceBar, 0, len(input.Closes))
	for i, close := range input.Closes {
		openTime := int64(0)
		if i < len(input.Timestamps) {
			openTime = input.Timestamps[i]
		}
		out = append(out, quant.PriceBar{
			OpenTime: openTime,
			Open:     close,
			High:     close,
			Low:      close,
			Close:    close,
		})
	}
	return out
}
