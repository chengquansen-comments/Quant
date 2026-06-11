package trendvol

import (
	"math"

	"quantsaas/internal/quant"
)

func logReturns(closes []float64) []float64 {
	if len(closes) < 2 {
		return nil
	}
	returns := make([]float64, 0, len(closes)-1)
	for i := 1; i < len(closes); i++ {
		if closes[i] <= 0 || closes[i-1] <= 0 {
			continue
		}
		returns = append(returns, math.Log(closes[i]/closes[i-1]))
	}
	return returns
}

func stdDevLogReturns(closes []float64, period int) float64 {
	return quant.StdDev(logReturns(closes), period)
}

func safeLogRatio(a, b float64) float64 {
	if a <= 0 || b <= 0 {
		return 0
	}
	return math.Log(a / b)
}

func logistic(v float64) float64 {
	if v > 60 {
		return 1
	}
	if v < -60 {
		return 0
	}
	return 1 / (1 + math.Exp(-v))
}

func roundToAsset(v float64) float64 {
	return math.Round(v*1_000_000) / 1_000_000
}

func maxInt(values ...int) int {
	out := 0
	for _, v := range values {
		if v > out {
			out = v
		}
	}
	return out
}
