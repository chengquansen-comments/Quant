package cyclepivot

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

func simpleMovingAverage(closes []float64, period int) float64 {
	if period <= 0 || len(closes) < period {
		return 0
	}
	window := closes[len(closes)-period:]
	sum := 0.0
	for _, value := range window {
		sum += value
	}
	return sum / float64(period)
}

func simpleReturn(closes []float64, period int) float64 {
	if period <= 0 || len(closes) <= period {
		return 0
	}
	from := closes[len(closes)-period-1]
	to := closes[len(closes)-1]
	if from <= 0 || to <= 0 {
		return 0
	}
	return to/from - 1
}

func highestClose(closes []float64) (float64, int) {
	if len(closes) == 0 {
		return 0, -1
	}
	highest := closes[0]
	index := 0
	for i, value := range closes[1:] {
		if value > highest {
			highest = value
			index = i + 1
		}
	}
	return highest, index
}

func lowestClose(closes []float64) (float64, int) {
	if len(closes) == 0 {
		return 0, -1
	}
	lowest := closes[0]
	index := 0
	for i, value := range closes[1:] {
		if value < lowest {
			lowest = value
			index = i + 1
		}
	}
	return lowest, index
}

func rollingWindow(closes []float64, period int) []float64 {
	if period <= 0 || len(closes) <= period {
		return closes
	}
	return closes[len(closes)-period:]
}

func drawdownFrom(price, high float64) float64 {
	if price <= 0 || high <= 0 {
		return 0
	}
	return quant.ClipFloat64(1-price/high, 0, 1)
}

func reboundFrom(price, low float64) float64 {
	if price <= 0 || low <= 0 {
		return 0
	}
	return math.Max(0, price/low-1)
}

func smaSlope(closes []float64, period int) float64 {
	if period <= 0 || len(closes) < period+1 {
		return 0
	}
	current := simpleMovingAverage(closes, period)
	previous := simpleMovingAverage(closes[:len(closes)-1], period)
	return safeLogRatio(current, previous)
}

func crossedAbove(closes []float64, period int) bool {
	if len(closes) < period+1 {
		return false
	}
	currentMA := simpleMovingAverage(closes, period)
	previousMA := simpleMovingAverage(closes[:len(closes)-1], period)
	price := closes[len(closes)-1]
	previousPrice := closes[len(closes)-2]
	return price > currentMA && currentMA > 0 && previousPrice <= previousMA && previousMA > 0
}

func crossedBelow(closes []float64, period int) bool {
	if len(closes) < period+1 {
		return false
	}
	currentMA := simpleMovingAverage(closes, period)
	previousMA := simpleMovingAverage(closes[:len(closes)-1], period)
	price := closes[len(closes)-1]
	previousPrice := closes[len(closes)-2]
	return price < currentMA && currentMA > 0 && previousPrice >= previousMA && previousMA > 0
}

func hasConfirmedLowerHigh(closes []float64, confirmBars int, minDropPct float64) bool {
	last, previous := lastTwoConfirmedPivotHighs(closes, confirmBars)
	if previous <= 0 || last <= 0 {
		return false
	}
	return last <= previous*(1-minDropPct)
}

func hasConfirmedHigherLow(closes []float64, confirmBars int, minRisePct float64) bool {
	last, previous := lastTwoConfirmedPivotLows(closes, confirmBars)
	if previous <= 0 || last <= 0 {
		return false
	}
	return last >= previous*(1+minRisePct)
}

func lastTwoConfirmedPivotHighs(closes []float64, confirmBars int) (float64, float64) {
	if confirmBars <= 0 || len(closes) < confirmBars*2+3 {
		return 0, 0
	}
	found := make([]float64, 0, 2)
	for i := len(closes) - confirmBars - 1; i >= confirmBars; i-- {
		value := closes[i]
		ok := true
		for j := i - confirmBars; j <= i+confirmBars; j++ {
			if j == i {
				continue
			}
			if closes[j] >= value {
				ok = false
				break
			}
		}
		if ok {
			found = append(found, value)
			if len(found) == 2 {
				return found[0], found[1]
			}
		}
	}
	return 0, 0
}

func lastTwoConfirmedPivotLows(closes []float64, confirmBars int) (float64, float64) {
	if confirmBars <= 0 || len(closes) < confirmBars*2+3 {
		return 0, 0
	}
	found := make([]float64, 0, 2)
	for i := len(closes) - confirmBars - 1; i >= confirmBars; i-- {
		value := closes[i]
		ok := true
		for j := i - confirmBars; j <= i+confirmBars; j++ {
			if j == i {
				continue
			}
			if closes[j] <= value {
				ok = false
				break
			}
		}
		if ok {
			found = append(found, value)
			if len(found) == 2 {
				return found[0], found[1]
			}
		}
	}
	return 0, 0
}
