package shorttcnlab

import (
	"crypto/sha256"
	"encoding/hex"
	"math"
	"strings"
)

var allowedFeatureNames = []string{
	"log_return_1", "log_return_2", "log_return_3", "log_return_6", "log_return_12", "log_return_24", "log_return_48",
	"true_range", "atr_14", "atr_24", "realized_vol_6", "realized_vol_12", "realized_vol_24", "realized_vol_48",
	"sma_10", "sma_20", "sma_50", "sma_100", "sma_200",
	"close_to_sma_10", "close_to_sma_20", "close_to_sma_50", "close_to_sma_100", "close_to_sma_200",
	"sma_20_slope", "sma_50_slope", "sma_100_slope",
	"roc_6", "roc_12", "roc_24", "roc_48",
	"macd_price_only", "macd_signal_price_only", "macd_hist_price_only", "rsi_14_price_only", "rsi_24_price_only",
	"donchian_high_20", "donchian_low_20", "donchian_high_50", "donchian_low_50",
	"distance_to_donchian_high_20", "distance_to_donchian_low_20", "distance_to_donchian_high_50", "distance_to_donchian_low_50",
	"rolling_drawdown_24", "rolling_drawdown_48", "rolling_drawdown_96",
	"rebound_from_rolling_low_24", "rebound_from_rolling_low_48", "rebound_from_rolling_low_96",
	"candle_body_pct", "upper_shadow_pct", "lower_shadow_pct", "close_position_in_range", "gap_pct",
}

var forbiddenFeatureTerms = []string{
	"volume", "cycle", "halving", "macro", "onchain", "etf", "funding", "open_interest", "sentiment", "news",
}

func AllowedFeatureNames() []string {
	out := make([]string, len(allowedFeatureNames))
	copy(out, allowedFeatureNames)
	return out
}

func BuildFeatureSchema() FeatureSchema {
	names := AllowedFeatureNames()
	sum := sha256.Sum256([]byte(strings.Join(names, "|")))
	return FeatureSchema{
		StrategyID:     StrategyID,
		FeatureNames:   names,
		Hash:           hex.EncodeToString(sum[:]),
		DataPolicy:     DataPolicy,
		ForbiddenTerms: append([]string(nil), forbiddenFeatureTerms...),
	}
}

func AuditFeatureSchema(schema FeatureSchema) FeatureAudit {
	hits := make([]string, 0)
	for _, name := range schema.FeatureNames {
		lower := strings.ToLower(name)
		for _, term := range forbiddenFeatureTerms {
			if strings.Contains(lower, term) {
				hits = append(hits, name)
				break
			}
		}
	}
	return FeatureAudit{
		Passed:            len(hits) == 0 && schema.DataPolicy == DataPolicy,
		ForbiddenHits:     hits,
		FeatureCount:      len(schema.FeatureNames),
		FeatureSchemaHash: schema.Hash,
		DataPolicy:        schema.DataPolicy,
	}
}

func BuildFeaturePoints(symbol, timeframe string, bars []PriceBar) ([]FeaturePoint, FeatureSchema, error) {
	schema := BuildFeatureSchema()
	closes := make([]float64, len(bars))
	for i := range bars {
		closes[i] = bars[i].Close
	}
	ema12 := emaSeries(closes, 12)
	ema26 := emaSeries(closes, 26)
	macd := make([]float64, len(bars))
	for i := range bars {
		if bars[i].Close > 0 {
			macd[i] = (ema12[i] - ema26[i]) / bars[i].Close
		}
	}
	macdSignal := emaSeries(macd, 9)

	points := make([]FeaturePoint, 0, len(bars))
	for i := range bars {
		values := make([]float64, 0, len(schema.FeatureNames))
		for _, name := range schema.FeatureNames {
			values = append(values, featureValue(name, i, bars, macd, macdSignal))
		}
		points = append(points, FeaturePoint{
			Symbol:    symbol,
			Timeframe: timeframe,
			Index:     i,
			OpenTime:  bars[i].OpenTime,
			Open:      bars[i].Open,
			High:      bars[i].High,
			Low:       bars[i].Low,
			Close:     bars[i].Close,
			Values:    values,
		})
	}
	return points, schema, nil
}

func featureValue(name string, i int, bars []PriceBar, macd, macdSignal []float64) float64 {
	switch name {
	case "log_return_1":
		return logReturn(i, 1, bars)
	case "log_return_2":
		return logReturn(i, 2, bars)
	case "log_return_3":
		return logReturn(i, 3, bars)
	case "log_return_6":
		return logReturn(i, 6, bars)
	case "log_return_12":
		return logReturn(i, 12, bars)
	case "log_return_24":
		return logReturn(i, 24, bars)
	case "log_return_48":
		return logReturn(i, 48, bars)
	case "true_range":
		return safeDiv(trueRange(i, bars), bars[i].Close)
	case "atr_14":
		return safeDiv(atr(i, 14, bars), bars[i].Close)
	case "atr_24":
		return safeDiv(atr(i, 24, bars), bars[i].Close)
	case "realized_vol_6":
		return realizedVol(i, 6, bars)
	case "realized_vol_12":
		return realizedVol(i, 12, bars)
	case "realized_vol_24":
		return realizedVol(i, 24, bars)
	case "realized_vol_48":
		return realizedVol(i, 48, bars)
	case "sma_10":
		return safeLogRatio(sma(i, 10, bars), bars[i].Close)
	case "sma_20":
		return safeLogRatio(sma(i, 20, bars), bars[i].Close)
	case "sma_50":
		return safeLogRatio(sma(i, 50, bars), bars[i].Close)
	case "sma_100":
		return safeLogRatio(sma(i, 100, bars), bars[i].Close)
	case "sma_200":
		return safeLogRatio(sma(i, 200, bars), bars[i].Close)
	case "close_to_sma_10":
		return safeLogRatio(bars[i].Close, sma(i, 10, bars))
	case "close_to_sma_20":
		return safeLogRatio(bars[i].Close, sma(i, 20, bars))
	case "close_to_sma_50":
		return safeLogRatio(bars[i].Close, sma(i, 50, bars))
	case "close_to_sma_100":
		return safeLogRatio(bars[i].Close, sma(i, 100, bars))
	case "close_to_sma_200":
		return safeLogRatio(bars[i].Close, sma(i, 200, bars))
	case "sma_20_slope":
		return smaSlope(i, 20, bars)
	case "sma_50_slope":
		return smaSlope(i, 50, bars)
	case "sma_100_slope":
		return smaSlope(i, 100, bars)
	case "roc_6":
		return simpleReturn(i, 6, bars)
	case "roc_12":
		return simpleReturn(i, 12, bars)
	case "roc_24":
		return simpleReturn(i, 24, bars)
	case "roc_48":
		return simpleReturn(i, 48, bars)
	case "macd_price_only":
		return valueAt(macd, i)
	case "macd_signal_price_only":
		return valueAt(macdSignal, i)
	case "macd_hist_price_only":
		return valueAt(macd, i) - valueAt(macdSignal, i)
	case "rsi_14_price_only":
		return rsi(i, 14, bars) / 100
	case "rsi_24_price_only":
		return rsi(i, 24, bars) / 100
	case "donchian_high_20":
		return safeLogRatio(rollingHigh(i, 20, bars), bars[i].Close)
	case "donchian_low_20":
		return safeLogRatio(rollingLow(i, 20, bars), bars[i].Close)
	case "donchian_high_50":
		return safeLogRatio(rollingHigh(i, 50, bars), bars[i].Close)
	case "donchian_low_50":
		return safeLogRatio(rollingLow(i, 50, bars), bars[i].Close)
	case "distance_to_donchian_high_20":
		return safeLogRatio(bars[i].Close, rollingHigh(i, 20, bars))
	case "distance_to_donchian_low_20":
		return safeLogRatio(bars[i].Close, rollingLow(i, 20, bars))
	case "distance_to_donchian_high_50":
		return safeLogRatio(bars[i].Close, rollingHigh(i, 50, bars))
	case "distance_to_donchian_low_50":
		return safeLogRatio(bars[i].Close, rollingLow(i, 50, bars))
	case "rolling_drawdown_24":
		return safeDiv(bars[i].Close, rollingCloseHigh(i, 24, bars)) - 1
	case "rolling_drawdown_48":
		return safeDiv(bars[i].Close, rollingCloseHigh(i, 48, bars)) - 1
	case "rolling_drawdown_96":
		return safeDiv(bars[i].Close, rollingCloseHigh(i, 96, bars)) - 1
	case "rebound_from_rolling_low_24":
		return safeDiv(bars[i].Close, rollingCloseLow(i, 24, bars)) - 1
	case "rebound_from_rolling_low_48":
		return safeDiv(bars[i].Close, rollingCloseLow(i, 48, bars)) - 1
	case "rebound_from_rolling_low_96":
		return safeDiv(bars[i].Close, rollingCloseLow(i, 96, bars)) - 1
	case "candle_body_pct":
		return safeDiv(bars[i].Close-bars[i].Open, bars[i].Open)
	case "upper_shadow_pct":
		return safeDiv(bars[i].High-math.Max(bars[i].Open, bars[i].Close), bars[i].Close)
	case "lower_shadow_pct":
		return safeDiv(math.Min(bars[i].Open, bars[i].Close)-bars[i].Low, bars[i].Close)
	case "close_position_in_range":
		return safeDiv(bars[i].Close-bars[i].Low, bars[i].High-bars[i].Low)
	case "gap_pct":
		if i == 0 {
			return 0
		}
		return safeDiv(bars[i].Open, bars[i-1].Close) - 1
	default:
		return 0
	}
}

func logReturn(i, n int, bars []PriceBar) float64 {
	if i < n {
		return 0
	}
	return safeLogRatio(bars[i].Close, bars[i-n].Close)
}

func simpleReturn(i, n int, bars []PriceBar) float64 {
	if i < n {
		return 0
	}
	return safeDiv(bars[i].Close, bars[i-n].Close) - 1
}

func realizedVol(i, n int, bars []PriceBar) float64 {
	if i < n {
		return 0
	}
	var sum, sumSq float64
	for j := i - n + 1; j <= i; j++ {
		ret := logReturn(j, 1, bars)
		sum += ret
		sumSq += ret * ret
	}
	mean := sum / float64(n)
	variance := sumSq/float64(n) - mean*mean
	if variance <= 0 {
		return 0
	}
	return math.Sqrt(variance)
}

func trueRange(i int, bars []PriceBar) float64 {
	highLow := bars[i].High - bars[i].Low
	if i == 0 {
		return highLow
	}
	highPrev := math.Abs(bars[i].High - bars[i-1].Close)
	lowPrev := math.Abs(bars[i].Low - bars[i-1].Close)
	return math.Max(highLow, math.Max(highPrev, lowPrev))
}

func atr(i, n int, bars []PriceBar) float64 {
	if i < 0 {
		return 0
	}
	start := i - n + 1
	if start < 0 {
		start = 0
	}
	var sum float64
	count := 0
	for j := start; j <= i; j++ {
		sum += trueRange(j, bars)
		count++
	}
	return safeDiv(sum, float64(count))
}

func sma(i, n int, bars []PriceBar) float64 {
	if i < 0 {
		return 0
	}
	start := i - n + 1
	if start < 0 {
		start = 0
	}
	var sum float64
	count := 0
	for j := start; j <= i; j++ {
		sum += bars[j].Close
		count++
	}
	return safeDiv(sum, float64(count))
}

func smaSlope(i, n int, bars []PriceBar) float64 {
	if i == 0 {
		return 0
	}
	return safeLogRatio(sma(i, n, bars), sma(i-1, n, bars))
}

func rsi(i, n int, bars []PriceBar) float64 {
	if i == 0 {
		return 50
	}
	start := i - n + 1
	if start < 1 {
		start = 1
	}
	var gains, losses float64
	for j := start; j <= i; j++ {
		change := bars[j].Close - bars[j-1].Close
		if change >= 0 {
			gains += change
		} else {
			losses -= change
		}
	}
	if losses == 0 {
		if gains == 0 {
			return 50
		}
		return 100
	}
	rs := gains / losses
	return 100 - 100/(1+rs)
}

func emaSeries(values []float64, n int) []float64 {
	out := make([]float64, len(values))
	if len(values) == 0 {
		return out
	}
	alpha := 2.0 / float64(n+1)
	out[0] = values[0]
	for i := 1; i < len(values); i++ {
		out[i] = alpha*values[i] + (1-alpha)*out[i-1]
	}
	return out
}

func rollingHigh(i, n int, bars []PriceBar) float64 {
	start := i - n + 1
	if start < 0 {
		start = 0
	}
	highest := bars[start].High
	for j := start + 1; j <= i; j++ {
		highest = math.Max(highest, bars[j].High)
	}
	return highest
}

func rollingLow(i, n int, bars []PriceBar) float64 {
	start := i - n + 1
	if start < 0 {
		start = 0
	}
	lowest := bars[start].Low
	for j := start + 1; j <= i; j++ {
		lowest = math.Min(lowest, bars[j].Low)
	}
	return lowest
}

func rollingCloseHigh(i, n int, bars []PriceBar) float64 {
	start := i - n + 1
	if start < 0 {
		start = 0
	}
	highest := bars[start].Close
	for j := start + 1; j <= i; j++ {
		highest = math.Max(highest, bars[j].Close)
	}
	return highest
}

func rollingCloseLow(i, n int, bars []PriceBar) float64 {
	start := i - n + 1
	if start < 0 {
		start = 0
	}
	lowest := bars[start].Close
	for j := start + 1; j <= i; j++ {
		lowest = math.Min(lowest, bars[j].Close)
	}
	return lowest
}

func valueAt(values []float64, i int) float64 {
	if i < 0 || i >= len(values) {
		return 0
	}
	return values[i]
}

func safeLogRatio(a, b float64) float64 {
	if a <= 0 || b <= 0 {
		return 0
	}
	return math.Log(a / b)
}

func safeDiv(a, b float64) float64 {
	if b == 0 || math.IsNaN(a) || math.IsNaN(b) || math.IsInf(a, 0) || math.IsInf(b, 0) {
		return 0
	}
	return a / b
}

func clamp(v, lo, hi float64) float64 {
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}
