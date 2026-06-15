package pricecycleml

import (
	"math"

	"quantsaas/internal/quant"
)

const dayMillis = int64(86_400_000)

func closesFromPriceBars(bars []quant.PriceBar) []float64 {
	out := make([]float64, 0, len(bars))
	for _, bar := range bars {
		out = append(out, bar.Close)
	}
	return out
}

func safeLogRatio(a, b float64) float64 {
	if a <= 0 || b <= 0 {
		return 0
	}
	return math.Log(a / b)
}

func simpleReturn(closes []float64, period int) float64 {
	if period <= 0 || len(closes) <= period {
		return 0
	}
	now := closes[len(closes)-1]
	prev := closes[len(closes)-1-period]
	if now <= 0 || prev <= 0 {
		return 0
	}
	return now/prev - 1
}

func logReturn(closes []float64, period int) float64 {
	if period <= 0 || len(closes) <= period {
		return 0
	}
	return safeLogRatio(closes[len(closes)-1], closes[len(closes)-1-period])
}

func logReturns(closes []float64) []float64 {
	if len(closes) < 2 {
		return nil
	}
	out := make([]float64, 0, len(closes)-1)
	for i := 1; i < len(closes); i++ {
		if closes[i] <= 0 || closes[i-1] <= 0 {
			continue
		}
		out = append(out, math.Log(closes[i]/closes[i-1]))
	}
	return out
}

func realizedVol(closes []float64, period int) float64 {
	if len(closes) < 2 || period <= 0 {
		return 0
	}
	start := len(closes) - period - 1
	if start < 0 {
		start = 0
	}
	return quant.StdDev(logReturns(closes[start:]), period)
}

func sma(closes []float64, period int) float64 {
	if period <= 0 || len(closes) < period {
		return 0
	}
	sum := 0.0
	for _, value := range closes[len(closes)-period:] {
		sum += value
	}
	return sum / float64(period)
}

func smaSlope(closes []float64, period int) float64 {
	if len(closes) < period+1 {
		return 0
	}
	return safeLogRatio(sma(closes, period), sma(closes[:len(closes)-1], period))
}

func trueRangeAt(bars []quant.PriceBar, idx int) float64 {
	if idx < 0 || idx >= len(bars) {
		return 0
	}
	bar := bars[idx]
	if bar.High <= 0 || bar.Low <= 0 {
		return 0
	}
	tr := bar.High - bar.Low
	if idx > 0 {
		prevClose := bars[idx-1].Close
		tr = math.Max(tr, math.Abs(bar.High-prevClose))
		tr = math.Max(tr, math.Abs(bar.Low-prevClose))
	}
	if tr < 0 {
		return 0
	}
	return tr
}

func atr(bars []quant.PriceBar, period int) float64 {
	if period <= 0 || len(bars) < period {
		return 0
	}
	start := len(bars) - period
	sum := 0.0
	for i := start; i < len(bars); i++ {
		sum += trueRangeAt(bars, i)
	}
	return sum / float64(period)
}

func highestClose(closes []float64) (float64, int) {
	if len(closes) == 0 {
		return 0, -1
	}
	idx := 0
	highest := closes[0]
	for i, value := range closes {
		if value >= highest {
			highest = value
			idx = i
		}
	}
	return highest, idx
}

func lowestClose(closes []float64) (float64, int) {
	if len(closes) == 0 {
		return 0, -1
	}
	idx := 0
	lowest := closes[0]
	for i, value := range closes {
		if value <= lowest {
			lowest = value
			idx = i
		}
	}
	return lowest, idx
}

func rollingWindow(closes []float64, period int) []float64 {
	if period <= 0 || len(closes) <= period {
		return closes
	}
	return closes[len(closes)-period:]
}

func mean(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sum := 0.0
	for _, value := range values {
		sum += value
	}
	return sum / float64(len(values))
}

func stddev(values []float64) float64 {
	if len(values) < 2 {
		return 0
	}
	m := mean(values)
	sum := 0.0
	for _, value := range values {
		d := value - m
		sum += d * d
	}
	return math.Sqrt(sum / float64(len(values)-1))
}

func zscore(values []float64, current float64) float64 {
	sigma := stddev(values)
	if sigma <= 0 {
		return 0
	}
	return (current - mean(values)) / sigma
}

func percentileRank(values []float64, current float64) float64 {
	if len(values) == 0 {
		return 0
	}
	lessOrEqual := 0
	for _, value := range values {
		if value <= current {
			lessOrEqual++
		}
	}
	return float64(lessOrEqual) / float64(len(values))
}

func returnSeries(closes []float64, period int) []float64 {
	if period <= 0 || len(closes) <= period {
		return nil
	}
	out := make([]float64, 0, len(closes)-period)
	for i := period; i < len(closes); i++ {
		if closes[i-period] <= 0 || closes[i] <= 0 {
			out = append(out, 0)
			continue
		}
		out = append(out, closes[i]/closes[i-period]-1)
	}
	return out
}

func returnWindow(closes []float64, period int, window int) []float64 {
	if period <= 0 || len(closes) <= period {
		return nil
	}
	start := period
	if window > 0 && len(closes)-window > start {
		start = len(closes) - window
	}
	out := make([]float64, 0, len(closes)-start)
	for i := start; i < len(closes); i++ {
		if closes[i-period] <= 0 || closes[i] <= 0 {
			out = append(out, 0)
			continue
		}
		out = append(out, closes[i]/closes[i-period]-1)
	}
	return out
}

func emaSeries(values []float64, period int) []float64 {
	if len(values) == 0 || period <= 0 {
		return nil
	}
	out := make([]float64, len(values))
	alpha := 2.0 / (float64(period) + 1)
	out[0] = values[0]
	for i := 1; i < len(values); i++ {
		out[i] = alpha*values[i] + (1-alpha)*out[i-1]
	}
	return out
}

func macdValues(closes []float64, fast, slow, signal int) (float64, float64, float64) {
	if len(closes) == 0 || fast <= 0 || slow <= 0 || signal <= 0 || fast >= slow {
		return 0, 0, 0
	}
	fastEMA := emaSeries(closes, fast)
	slowEMA := emaSeries(closes, slow)
	if len(fastEMA) != len(slowEMA) {
		return 0, 0, 0
	}
	macd := make([]float64, len(closes))
	for i := range closes {
		macd[i] = fastEMA[i] - slowEMA[i]
	}
	signalLine := emaSeries(macd, signal)
	last := macd[len(macd)-1]
	sig := signalLine[len(signalLine)-1]
	return last, sig, last - sig
}

func inWindow(value, start, end int) bool {
	return value >= start && value <= end
}

func minInt(values ...int) int {
	out := 0
	for i, value := range values {
		if i == 0 || value < out {
			out = value
		}
	}
	return out
}

func roundToAsset(v float64) float64 {
	return math.Round(v*1_000_000) / 1_000_000
}
