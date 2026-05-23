package quant

import (
	"math"
	"testing"
)

func TestComputeMicroDecisionSignalDirection(t *testing.T) {
	uptrend := ComputeMicroDecision(MicroDecisionInput{
		Closes:                   linearCloses(160, 100, 1),
		CurrentPrice:             259,
		CurrentWeight:            0.5,
		TotalEquity:              1000,
		SigmaFloor:               0.01,
		Beta:                     2,
		Gamma:                    1.2,
		SignalWeightMeanRev:      1,
		SignalWeightTrend:        0,
		SignalWeightAccel:        0,
		BetaMultiplier:           1,
		DeltaWeightThreshold:     0.01,
		VolatilityRatioThreshold: 1.1,
		MinOrderUSDT:             DefaultMinOrderUSDT,
	})
	if uptrend.Signal <= 0 {
		t.Fatalf("expected positive mean-reversion signal, got %.6f", uptrend.Signal)
	}
	if uptrend.TargetWeight >= 0.5 {
		t.Fatalf("expected positive signal to pull target below 0.5, got %.6f", uptrend.TargetWeight)
	}

	downtrend := ComputeMicroDecision(MicroDecisionInput{
		Closes:                   linearCloses(160, 260, -1),
		CurrentPrice:             101,
		CurrentWeight:            0.5,
		TotalEquity:              1000,
		SigmaFloor:               0.01,
		Beta:                     2,
		Gamma:                    1.2,
		SignalWeightMeanRev:      1,
		SignalWeightTrend:        0,
		SignalWeightAccel:        0,
		BetaMultiplier:           1,
		DeltaWeightThreshold:     0.01,
		VolatilityRatioThreshold: 1.1,
		MinOrderUSDT:             DefaultMinOrderUSDT,
	})
	if downtrend.Signal >= 0 {
		t.Fatalf("expected negative mean-reversion signal, got %.6f", downtrend.Signal)
	}
	if downtrend.TargetWeight <= 0.5 {
		t.Fatalf("expected negative signal to pull target above 0.5, got %.6f", downtrend.TargetWeight)
	}
}

func TestComputeMicroDecisionGammaNeutralAtHalfWeight(t *testing.T) {
	output := ComputeMicroDecision(MicroDecisionInput{
		Closes:                   flatCloses(160, 200),
		CurrentPrice:             200,
		CurrentWeight:            0.5,
		TotalEquity:              1000,
		SigmaFloor:               0.01,
		Beta:                     2,
		Gamma:                    3,
		SignalWeightMeanRev:      1,
		SignalWeightTrend:        1,
		SignalWeightAccel:        1,
		BetaMultiplier:           1,
		DeltaWeightThreshold:     0.01,
		VolatilityRatioThreshold: 1.1,
		MinOrderUSDT:             DefaultMinOrderUSDT,
	})
	if math.Abs(output.TargetWeight-0.5) > 1e-9 {
		t.Fatalf("expected flat signal and half inventory to stay at 0.5 target, got %.12f", output.TargetWeight)
	}
}

func TestComputeMicroDecisionDeterministic(t *testing.T) {
	input := MicroDecisionInput{
		Closes:                   linearCloses(160, 150, 0.4),
		CurrentPrice:             213.6,
		CurrentWeight:            0.37,
		TotalEquity:              1250,
		SigmaFloor:               0.01,
		Beta:                     2.4,
		Gamma:                    1.3,
		SignalWeightMeanRev:      1.1,
		SignalWeightTrend:        0.7,
		SignalWeightAccel:        0.3,
		BetaMultiplier:           1.2,
		IsQuiet:                  false,
		DeltaWeightThreshold:     0.02,
		VolatilityRatioThreshold: 1.05,
		MinOrderUSDT:             DefaultMinOrderUSDT,
	}

	first := ComputeMicroDecision(input)
	second := ComputeMicroDecision(input)
	if first != second {
		t.Fatalf("expected deterministic output, first=%+v second=%+v", first, second)
	}
}

func TestComputeMicroDecisionDustOrderGate(t *testing.T) {
	baseInput := MicroDecisionInput{
		Closes:                   linearCloses(160, 100, 1),
		CurrentPrice:             259,
		CurrentWeight:            0.5,
		TotalEquity:              20,
		SigmaFloor:               0.01,
		Beta:                     2,
		Gamma:                    1.2,
		SignalWeightMeanRev:      1,
		SignalWeightTrend:        0,
		SignalWeightAccel:        0,
		BetaMultiplier:           1,
		DeltaWeightThreshold:     0.01,
		VolatilityRatioThreshold: 9,
		MinOrderUSDT:             DefaultMinOrderUSDT,
	}

	quiet := ComputeMicroDecision(func() MicroDecisionInput {
		input := baseInput
		input.IsQuiet = true
		return input
	}())
	if math.Abs(quiet.TheoreticalUSD) >= DefaultMinOrderUSDT {
		t.Fatalf("expected dust-sized theoretical order, got %.2f", quiet.TheoreticalUSD)
	}
	if quiet.OrderUSD != 0 {
		t.Fatalf("expected quiet regime to suppress dust order, got %.2f", quiet.OrderUSD)
	}

	breakout := ComputeMicroDecision(func() MicroDecisionInput {
		input := baseInput
		input.IsQuiet = false
		return input
	}())
	if math.Abs(breakout.TheoreticalUSD) >= DefaultMinOrderUSDT {
		t.Fatalf("expected dust-sized theoretical order, got %.2f", breakout.TheoreticalUSD)
	}
	if math.Abs(breakout.OrderUSD) != DefaultMinOrderUSDT {
		t.Fatalf("expected breakout to force min order %.2f, got %.2f", DefaultMinOrderUSDT, breakout.OrderUSD)
	}
	if math.Signbit(breakout.OrderUSD) != math.Signbit(breakout.TheoreticalUSD) {
		t.Fatalf("expected forced dust order to preserve sign, theoretical=%.2f order=%.2f", breakout.TheoreticalUSD, breakout.OrderUSD)
	}
}

func linearCloses(length int, start, step float64) []float64 {
	closes := make([]float64, length)
	value := start
	for i := range closes {
		closes[i] = value
		value += step
	}
	return closes
}

func flatCloses(length int, value float64) []float64 {
	closes := make([]float64, length)
	for i := range closes {
		closes[i] = value
	}
	return closes
}
