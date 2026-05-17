package quant

import "math"

const (
	SpotLotTypeDeadStack  = "DEAD_STACK"
	SpotLotTypeFloating   = "FLOATING"
	SpotLotTypeColdSealed = "COLD_SEALED"
)

func computeLogReturns(closes []float64) []float64 {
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

func safeLogRatio(a, b float64) float64 {
	if a <= 0 || b <= 0 {
		return 0
	}
	return math.Log(a / b)
}

func clipLogRatio(a, b, sigma float64) float64 {
	if sigma <= 0 {
		return 0
	}
	return ClipFloat64(safeLogRatio(a, b)/sigma, -4, 4)
}

func minFloat64(a, b float64) float64 {
	if a < b {
		return a
	}
	return b
}

func maxFloat64(a, b float64) float64 {
	if a > b {
		return a
	}
	return b
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}
