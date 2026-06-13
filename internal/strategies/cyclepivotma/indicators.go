package cyclepivotma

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

func simpleMovingAverage(closes []float64, period int) float64 {
	if period <= 0 || len(closes) < period {
		return 0
	}
	window := closes[len(closes)-period:]
	sum := 0.0
	for _, value := range window {
		if value <= 0 {
			return 0
		}
		sum += value
	}
	return sum / float64(period)
}

func highestPrevious(closes []float64, period int) float64 {
	if period <= 0 || len(closes) < period+1 {
		return 0
	}
	window := closes[len(closes)-period-1 : len(closes)-1]
	highest := window[0]
	for _, value := range window[1:] {
		if value > highest {
			highest = value
		}
	}
	return highest
}

func lowestPrevious(closes []float64, period int) float64 {
	if period <= 0 || len(closes) < period+1 {
		return 0
	}
	window := closes[len(closes)-period-1 : len(closes)-1]
	lowest := window[0]
	for _, value := range window[1:] {
		if value < lowest {
			lowest = value
		}
	}
	return lowest
}

func safeLogRatio(a, b float64) float64 {
	if a <= 0 || b <= 0 {
		return 0
	}
	return math.Log(a / b)
}

func roundToAsset(v float64) float64 {
	return math.Round(v*1_000_000) / 1_000_000
}

func maxPeriod(values ...int) int {
	out := 0
	for _, v := range values {
		if v > out {
			out = v
		}
	}
	return out
}

func positiveModulo(v, n int) int {
	if n <= 0 {
		return 0
	}
	out := v % n
	if out < 0 {
		out += n
	}
	return out
}

func circularDistance(a, b, modulo int) int {
	forward := positiveModulo(a-b, modulo)
	backward := positiveModulo(b-a, modulo)
	if forward < backward {
		return forward
	}
	return backward
}

func cycleScore(day, center, band, length int) float64 {
	if band <= 0 || length <= 0 {
		return 0
	}
	distance := circularDistance(day, center, length)
	return quant.ClipFloat64(1-float64(distance)/float64(band), 0, 1)
}

func inForwardArc(day, start, end, length int) bool {
	if length <= 0 {
		return false
	}
	distanceToDay := positiveModulo(day-start, length)
	distanceToEnd := positiveModulo(end-start, length)
	return distanceToDay > 0 && distanceToDay < distanceToEnd
}
