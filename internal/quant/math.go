package quant

import "math"

func EMA(values []float64, period int) float64 {
	if len(values) == 0 || period <= 0 {
		return 0
	}

	alpha := 2.0 / float64(period+1)
	ema := values[0]
	for i := 1; i < len(values); i++ {
		ema = alpha*values[i] + (1-alpha)*ema
	}
	return ema
}

func StdDev(values []float64, period int) float64 {
	if len(values) == 0 || period <= 0 {
		return 0
	}

	start := 0
	if len(values) > period {
		start = len(values) - period
	}
	window := values[start:]
	if len(window) < 2 {
		return 0
	}

	var sum float64
	for _, v := range window {
		sum += v
	}
	mean := sum / float64(len(window))

	var variance float64
	for _, v := range window {
		diff := v - mean
		variance += diff * diff
	}

	return math.Sqrt(variance / float64(len(window)-1))
}

func MAVAbsChange(values []float64, length int) float64 {
	if length < 2 || len(values) < length {
		return 0
	}

	window := values[len(values)-length:]
	var total float64
	for i := 1; i < len(window); i++ {
		total += math.Abs(window[i] - window[i-1])
	}
	return total / float64(len(window)-1)
}

func ClipFloat64(v, lo, hi float64) float64 {
	if lo > hi {
		lo, hi = hi, lo
	}
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}

func RoundToUSDT(v float64) float64 {
	return math.Round(v*100) / 100
}
