package quant

import "math"

const (
	MarketStateQuiet = "QUIET"
	MarketStatePanic = "PANIC"
	MarketStateBull  = "BULL"
	MarketStateBear  = "BEAR"
	MarketStateRange = "RANGE"
)

type MarketStateInput struct {
	Closes       []float64
	CurrentPrice float64
	SigmaFloor   float64
}

type MarketState struct {
	State                  string  `json:"state"`
	TimeDilationMultiplier float64 `json:"time_dilation_multiplier"`
	BetaMultiplier         float64 `json:"beta_multiplier"`
	IsQuiet                bool    `json:"is_quiet"`
	TrendSlope             float64 `json:"trend_slope"`
	PriceDistance          float64 `json:"price_distance"`
	DistanceZ              float64 `json:"distance_z"`
	VolatilityRatio        float64 `json:"volatility_ratio"`
	EMAFast                float64 `json:"ema_fast"`
	EMASlow                float64 `json:"ema_slow"`
}

func ComputeMarketState(input MarketStateInput) MarketState {
	price := input.CurrentPrice
	if price <= 0 && len(input.Closes) > 0 {
		price = input.Closes[len(input.Closes)-1]
	}
	if price <= 0 || len(input.Closes) == 0 {
		return MarketState{
			State:                  MarketStateRange,
			TimeDilationMultiplier: 1,
			BetaMultiplier:         1,
		}
	}

	emaFast := EMA(input.Closes, 64)
	emaSlow := EMA(input.Closes, 256)
	emaSlowPrev := emaSlow
	if len(input.Closes) > 1 {
		emaSlowPrev = EMA(input.Closes[:len(input.Closes)-1], 256)
	}

	trendSlope := safeLogRatio(emaSlow, emaSlowPrev)
	priceDistance := safeLogRatio(price, emaSlow)
	logReturns := computeLogReturns(input.Closes)
	sigma := math.Max(StdDev(logReturns, 21), input.SigmaFloor)
	distanceZ := 0.0
	if sigma > 0 {
		distanceZ = priceDistance / sigma
	}

	volRatio := 1.0
	shortMAV := MAVAbsChange(input.Closes, MicroVolRatioShortBars)
	longMAV := MAVAbsChange(input.Closes, MicroVolRatioLongBars)
	if shortMAV > 0 && longMAV > 0 {
		volRatio = ClipFloat64(shortMAV/longMAV, 0.1, 3.0)
	}

	switch {
	case volRatio < 0.60 && math.Abs(distanceZ) < 0.50:
		return MarketState{
			State:                  MarketStateQuiet,
			TimeDilationMultiplier: 1.30,
			BetaMultiplier:         0.70,
			IsQuiet:                true,
			TrendSlope:             trendSlope,
			PriceDistance:          priceDistance,
			DistanceZ:              distanceZ,
			VolatilityRatio:        volRatio,
			EMAFast:                emaFast,
			EMASlow:                emaSlow,
		}
	case emaFast < emaSlow && trendSlope < 0 && distanceZ <= -2.20:
		return MarketState{
			State:                  MarketStatePanic,
			TimeDilationMultiplier: 0.70,
			BetaMultiplier:         1.35,
			TrendSlope:             trendSlope,
			PriceDistance:          priceDistance,
			DistanceZ:              distanceZ,
			VolatilityRatio:        volRatio,
			EMAFast:                emaFast,
			EMASlow:                emaSlow,
		}
	case emaFast > emaSlow && trendSlope > 0 && distanceZ > -0.20:
		return MarketState{
			State:                  MarketStateBull,
			TimeDilationMultiplier: 1.20,
			BetaMultiplier:         1.15,
			TrendSlope:             trendSlope,
			PriceDistance:          priceDistance,
			DistanceZ:              distanceZ,
			VolatilityRatio:        volRatio,
			EMAFast:                emaFast,
			EMASlow:                emaSlow,
		}
	case emaFast < emaSlow && trendSlope < 0 && distanceZ < 0.20:
		return MarketState{
			State:                  MarketStateBear,
			TimeDilationMultiplier: 0.85,
			BetaMultiplier:         0.95,
			TrendSlope:             trendSlope,
			PriceDistance:          priceDistance,
			DistanceZ:              distanceZ,
			VolatilityRatio:        volRatio,
			EMAFast:                emaFast,
			EMASlow:                emaSlow,
		}
	default:
		return MarketState{
			State:                  MarketStateRange,
			TimeDilationMultiplier: 1.00,
			BetaMultiplier:         1.00,
			TrendSlope:             trendSlope,
			PriceDistance:          priceDistance,
			DistanceZ:              distanceZ,
			VolatilityRatio:        volRatio,
			EMAFast:                emaFast,
			EMASlow:                emaSlow,
		}
	}
}
