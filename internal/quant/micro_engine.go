package quant

import "math"

const (
	MicroSignalEMABars     = 21
	MicroSignalStdDevBars  = 21
	MicroTrendFastEMABars  = 8
	MicroTrendSlowEMABars  = 34
	MicroVolRatioShortBars = 16
	MicroVolRatioLongBars  = 112
	DefaultMinOrderUSDT    = 10.1
)

type MicroDecisionInput struct {
	Closes                   []float64
	CurrentPrice             float64
	CurrentWeight            float64
	TotalEquity              float64
	SigmaFloor               float64
	Beta                     float64
	Gamma                    float64
	SignalWeightMeanRev      float64
	SignalWeightTrend        float64
	SignalWeightAccel        float64
	BetaMultiplier           float64
	IsQuiet                  bool
	DeltaWeightThreshold     float64
	VolatilityRatioThreshold float64
	MinOrderUSDT             float64
}

type MicroDecisionOutput struct {
	TargetWeight    float64 `json:"target_weight"`
	Signal          float64 `json:"signal"`
	TheoreticalUSD  float64 `json:"theoretical_usd"`
	OrderUSD        float64 `json:"order_usd"`
	VolatilityRatio float64 `json:"volatility_ratio"`
}

// ComputeMicroDecision implements the Sigmoid dynamic balance engine.
// Signal is the market force, InventoryBias is the spring recovery force,
// Beta is spring stiffness, Gamma decides whether the spring participates,
// and VolatilityRatio gates wedge-zone dust orders during quiet regimes.
func ComputeMicroDecision(input MicroDecisionInput) MicroDecisionOutput {
	price := input.CurrentPrice
	if price <= 0 && len(input.Closes) > 0 {
		price = input.Closes[len(input.Closes)-1]
	}
	if price <= 0 || len(input.Closes) == 0 || input.TotalEquity <= 0 {
		return MicroDecisionOutput{}
	}

	ema21 := EMA(input.Closes, MicroSignalEMABars)
	ema8 := EMA(input.Closes, MicroTrendFastEMABars)
	ema34 := EMA(input.Closes, MicroTrendSlowEMABars)
	logReturns := computeLogReturns(input.Closes)
	sigma := math.Max(StdDev(logReturns, MicroSignalStdDevBars), input.SigmaFloor)
	if sigma <= 0 {
		return MicroDecisionOutput{
			TargetWeight:    ClipFloat64(input.CurrentWeight, 0, 1),
			VolatilityRatio: 1,
		}
	}

	x1 := clipLogRatio(price, ema21, sigma)
	x2 := clipLogRatio(ema8, ema34, sigma) * -1
	x3 := 0.0
	if len(input.Closes) >= 4 {
		x3 = clipLogRatio(price, input.Closes[len(input.Closes)-4], sigma) * -1
	}

	signal := input.SignalWeightMeanRev*x1 +
		input.SignalWeightTrend*x2 +
		input.SignalWeightAccel*x3

	effectiveBeta := math.Max(0.01, input.Beta*input.BetaMultiplier)
	inventoryBias := ClipFloat64(input.CurrentWeight, 0, 1) - 0.5
	exponent := effectiveBeta*signal + input.Gamma*inventoryBias
	targetWeight := ClipFloat64(1/(1+math.Exp(exponent)), 0, 1)

	deltaWeight := targetWeight - input.CurrentWeight
	theoreticalUSD := deltaWeight * input.TotalEquity

	volRatio := 1.0
	shortMAV := MAVAbsChange(input.Closes, MicroVolRatioShortBars)
	longMAV := MAVAbsChange(input.Closes, MicroVolRatioLongBars)
	if shortMAV > 0 && longMAV > 0 {
		volRatio = ClipFloat64(shortMAV/longMAV, 0.1, 3.0)
	}

	minOrder := input.MinOrderUSDT
	if minOrder <= 0 {
		minOrder = DefaultMinOrderUSDT
	}

	orderUSD := 0.0
	absTheo := math.Abs(theoreticalUSD)
	if absTheo >= minOrder {
		orderUSD = theoreticalUSD
	} else if absTheo > 0 && !input.IsQuiet &&
		(math.Abs(deltaWeight) >= input.DeltaWeightThreshold || volRatio >= input.VolatilityRatioThreshold) {
		orderUSD = math.Copysign(minOrder, theoreticalUSD)
	}

	return MicroDecisionOutput{
		TargetWeight:    targetWeight,
		Signal:          signal,
		TheoreticalUSD:  RoundToUSDT(theoreticalUSD),
		OrderUSD:        RoundToUSDT(orderUSD),
		VolatilityRatio: volRatio,
	}
}
