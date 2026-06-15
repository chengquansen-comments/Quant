package pricecyclemllab

import (
	"math"
	"strconv"

	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/pricecycleml"
)

type featureMetric struct {
	Name string
	Get  func(pricecycleml.FeatureSnapshot) float64
}

var baseFeatureMetrics = []featureMetric{
	{Name: "log_return_1d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.LogReturn1D }},
	{Name: "log_return_2d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.LogReturn2D }},
	{Name: "log_return_3d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.LogReturn3D }},
	{Name: "log_return_7d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.LogReturn7D }},
	{Name: "log_return_14d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.LogReturn14D }},
	{Name: "log_return_30d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.LogReturn30D }},
	{Name: "return_30d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Return30D }},
	{Name: "return_60d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Return60D }},
	{Name: "return_90d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Return90D }},
	{Name: "return_180d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Return180D }},
	{Name: "return_365d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Return365D }},
	{Name: "realized_vol_7d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RealizedVol7D }},
	{Name: "realized_vol_14d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RealizedVol14D }},
	{Name: "realized_vol_30d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RealizedVol30D }},
	{Name: "realized_vol_90d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RealizedVol90D }},
	{Name: "realized_vol_180d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RealizedVol180D }},
	{Name: "high_low_range", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.HighLowRange }},
	{Name: "close_open_return", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CloseOpenReturn }},
	{Name: "atr_pct_14d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.ATRPct14D }},
	{Name: "atr_pct_30d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.ATRPct30D }},
	{Name: "close_to_sma_20d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CloseToSMA20D }},
	{Name: "close_to_sma_50d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CloseToSMA50D }},
	{Name: "close_to_sma_100d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CloseToSMA100D }},
	{Name: "close_to_sma_200d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CloseToSMA200D }},
	{Name: "close_to_sma_20w", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CloseToSMA20W }},
	{Name: "close_to_sma_50w", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CloseToSMA50W }},
	{Name: "sma_50d_slope", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.SMA50DSlope }},
	{Name: "sma_200d_slope", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.SMA200DSlope }},
	{Name: "sma_20w_slope", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.SMA20WSlope }},
	{Name: "sma_50w_slope", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.SMA50WSlope }},
	{Name: "momentum_30d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Momentum30D }},
	{Name: "momentum_90d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Momentum90D }},
	{Name: "momentum_180d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Momentum180D }},
	{Name: "momentum_365d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Momentum365D }},
	{Name: "macd_hist_price_ratio", Get: func(f pricecycleml.FeatureSnapshot) float64 { return safeRatio(f.MACDHistPriceOnly, f.Price) }},
	{Name: "drawdown_from_cumulative_ath", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.DrawdownFromCumulativeATH }},
	{Name: "drawdown_from_rolling_ath_365d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.DrawdownFromRollingATH365D }},
	{Name: "drawdown_from_rolling_ath_730d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.DrawdownFromRollingATH730D }},
	{Name: "rebound_from_rolling_low_365d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.ReboundFromRollingLow365D }},
	{Name: "rebound_from_rolling_low_730d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.ReboundFromRollingLow730D }},
	{Name: "days_since_cumulative_ath_scaled", Get: func(f pricecycleml.FeatureSnapshot) float64 { return scaledDays(f.DaysSinceCumulativeATH) }},
	{Name: "days_since_rolling_ath_365d_scaled", Get: func(f pricecycleml.FeatureSnapshot) float64 { return scaledDays(f.DaysSinceRollingATH365D) }},
	{Name: "days_since_rolling_low_365d_scaled", Get: func(f pricecycleml.FeatureSnapshot) float64 { return scaledDays(f.DaysSinceRollingLow365D) }},
	{Name: "rolling_price_percentile_365d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RollingPricePercentile365D }},
	{Name: "rolling_price_percentile_730d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RollingPricePercentile730D }},
	{Name: "rolling_return_percentile_365d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RollingReturnPercentile365D }},
	{Name: "rolling_vol_percentile_365d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RollingVolPercentile365D }},
	{Name: "zscore_close_365d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.ZScoreClose365D }},
	{Name: "zscore_close_730d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.ZScoreClose730D }},
	{Name: "candle_body_pct", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CandleBodyPct }},
	{Name: "upper_shadow_pct", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.UpperShadowPct }},
	{Name: "lower_shadow_pct", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.LowerShadowPct }},
	{Name: "close_position_in_range", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.ClosePositionInRange }},
	{Name: "gap_pct", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.GapPct }},
	{Name: "days_since_halving_scaled", Get: func(f pricecycleml.FeatureSnapshot) float64 { return scaledDays(f.DaysSinceHalving) }},
	{Name: "estimated_days_to_next_halving_scaled", Get: func(f pricecycleml.FeatureSnapshot) float64 { return scaledDays(f.EstimatedDaysToNextHalving) }},
	{Name: "cycle_progress_ratio", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CycleProgressRatio }},
	{Name: "cycle_phase_sin", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CyclePhaseSin }},
	{Name: "cycle_phase_cos", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CyclePhaseCos }},
	{Name: "top_window_score", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.DaysSinceHalvingTopWindowScore }},
	{Name: "top_core_window_flag", Get: func(f pricecycleml.FeatureSnapshot) float64 { return boolFloat(f.TopCoreWindowFlag) }},
	{Name: "bottom_core_window_flag", Get: func(f pricecycleml.FeatureSnapshot) float64 { return boolFloat(f.BottomCoreWindowFlag) }},
	{Name: "pre_halving_bottom_core_flag", Get: func(f pricecycleml.FeatureSnapshot) float64 { return boolFloat(f.PreHalvingBottomCoreFlag) }},
	{Name: "crossed_above_sma_200d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return boolFloat(f.CrossedAboveSMA200D) }},
	{Name: "crossed_above_sma_20w", Get: func(f pricecycleml.FeatureSnapshot) float64 { return boolFloat(f.CrossedAboveSMA20W) }},
	{Name: "crossed_below_sma_20w", Get: func(f pricecycleml.FeatureSnapshot) float64 { return boolFloat(f.CrossedBelowSMA20W) }},
	{Name: "crossed_below_sma_50w", Get: func(f pricecycleml.FeatureSnapshot) float64 { return boolFloat(f.CrossedBelowSMA50W) }},
	{Name: "momentum_30d_recovered", Get: func(f pricecycleml.FeatureSnapshot) float64 { return boolFloat(f.Momentum30DRecovered) }},
	{Name: "momentum_90d_recovered", Get: func(f pricecycleml.FeatureSnapshot) float64 { return boolFloat(f.Momentum90DRecovered) }},
}

var patchMetrics = []featureMetric{
	{Name: "return_30d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Return30D }},
	{Name: "return_90d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Return90D }},
	{Name: "return_180d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.Return180D }},
	{Name: "realized_vol_30d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RealizedVol30D }},
	{Name: "realized_vol_90d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RealizedVol90D }},
	{Name: "close_to_sma_200d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CloseToSMA200D }},
	{Name: "drawdown_from_cumulative_ath", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.DrawdownFromCumulativeATH }},
	{Name: "rolling_price_percentile_365d", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.RollingPricePercentile365D }},
	{Name: "cycle_progress_ratio", Get: func(f pricecycleml.FeatureSnapshot) float64 { return f.CycleProgressRatio }},
}

var patchWindows = []int{30, 90, 180}

func TCNFeatureNames() []string {
	out := make([]string, 0, len(baseFeatureMetrics))
	for _, metric := range baseFeatureMetrics {
		out = append(out, metric.Name)
	}
	return out
}

func PatchTSTFeatureNames() []string {
	out := TCNFeatureNames()
	for _, window := range patchWindows {
		for _, metric := range patchMetrics {
			out = append(out, patchName(metric.Name, window, "mean"))
			out = append(out, patchName(metric.Name, window, "delta"))
		}
	}
	return out
}

func BuildFeaturePointsFromKLines(rows []store.KLine, strategyConfig pricecycleml.Config, cfg DatasetConfig) ([]FeaturePoint, error) {
	cfg = normalizeDatasetConfig(cfg)
	bars := priceBarsFromKLines(rows)
	if len(bars) <= cfg.WarmupBars {
		return nil, errNotEnoughRows(len(bars), cfg.WarmupBars+1)
	}
	series := pricecycleml.BuildFeatureSeries(bars, strategyConfig)
	points := make([]FeaturePoint, 0, len(series)-cfg.WarmupBars)
	for i := cfg.WarmupBars; i < len(series); i++ {
		point := FeaturePoint{
			BarIndex:         i,
			OpenTimeMS:       bars[i].OpenTime,
			CloseTimeMS:      rows[i].CloseTime,
			Close:            bars[i].Close,
			TCNFeatures:      baseFeatureVector(series[i]),
			PatchTSTFeatures: patchFeatureVector(series, i),
		}
		if !allFinite(point.TCNFeatures) || !allFinite(point.PatchTSTFeatures) {
			continue
		}
		points = append(points, point)
	}
	return points, nil
}

func priceBarsFromKLines(rows []store.KLine) []quant.PriceBar {
	bars := make([]quant.PriceBar, 0, len(rows))
	for _, row := range rows {
		bars = append(bars, quant.PriceBar{
			OpenTime: row.OpenTime,
			Open:     row.Open,
			High:     row.High,
			Low:      row.Low,
			Close:    row.Close,
		})
	}
	return bars
}

func baseFeatureVector(feature pricecycleml.FeatureSnapshot) []float64 {
	out := make([]float64, 0, len(baseFeatureMetrics))
	for _, metric := range baseFeatureMetrics {
		out = append(out, cleanFloat(metric.Get(feature)))
	}
	return out
}

func patchFeatureVector(series []pricecycleml.FeatureSnapshot, index int) []float64 {
	out := baseFeatureVector(series[index])
	current := series[index]
	for _, window := range patchWindows {
		for _, metric := range patchMetrics {
			mean := rollingMean(series, index, window, metric.Get)
			out = append(out, mean)
			out = append(out, cleanFloat(metric.Get(current)-mean))
		}
	}
	return out
}

func rollingMean(series []pricecycleml.FeatureSnapshot, index int, window int, getter func(pricecycleml.FeatureSnapshot) float64) float64 {
	if window <= 0 || index < 0 || len(series) == 0 {
		return 0
	}
	start := index - window + 1
	if start < 0 {
		start = 0
	}
	var sum float64
	var count int
	for i := start; i <= index && i < len(series); i++ {
		value := getter(series[i])
		if math.IsNaN(value) || math.IsInf(value, 0) {
			continue
		}
		sum += value
		count++
	}
	if count == 0 {
		return 0
	}
	return cleanFloat(sum / float64(count))
}

func patchName(name string, window int, suffix string) string {
	return "patch_" + itoa(window) + "d_" + name + "_" + suffix
}

func boolFloat(v bool) float64 {
	if v {
		return 1
	}
	return 0
}

func scaledDays(v int) float64 {
	if v <= 0 {
		return 0
	}
	return float64(v) / 1000.0
}

func safeRatio(v, base float64) float64 {
	if base == 0 {
		return 0
	}
	return v / base
}

func cleanFloat(v float64) float64 {
	if math.IsNaN(v) || math.IsInf(v, 0) {
		return 0
	}
	return v
}

func allFinite(values []float64) bool {
	for _, value := range values {
		if math.IsNaN(value) || math.IsInf(value, 0) {
			return false
		}
	}
	return true
}

func itoa(v int) string {
	return strconv.Itoa(v)
}
