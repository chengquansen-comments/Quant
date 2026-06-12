package cyclesigdonchian

import (
	"testing"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclesig"
)

func TestParamsRoundTrip(t *testing.T) {
	params := DefaultParams()
	params.Donchian.EntryN = 60
	params.Donchian.ExitN = 25
	params.Chromosome.MacroBaseOrderPct = 0.07

	raw, err := EncodeParams(params)
	if err != nil {
		t.Fatalf("encode params: %v", err)
	}
	decoded, err := DecodeParams(raw)
	if err != nil {
		t.Fatalf("decode params: %v", err)
	}
	if decoded.Donchian.EntryN != 60 || decoded.Donchian.ExitN != 25 {
		t.Fatalf("unexpected donchian config: %+v", decoded.Donchian)
	}
	if decoded.Chromosome.MacroBaseOrderPct != params.Chromosome.MacroBaseOrderPct {
		t.Fatalf("unexpected chromosome: %+v", decoded.Chromosome)
	}
}

func TestAdjustDonchianForCycleIsDefensiveNearTop(t *testing.T) {
	base := DefaultParams().Donchian
	adjusted := adjustDonchianForCycle(base, cyclesig.PhaseTopDistribution)
	if adjusted.MaxWeightCap >= base.MaxWeightCap {
		t.Fatalf("expected top phase to reduce max weight cap: base=%f adjusted=%f", base.MaxWeightCap, adjusted.MaxWeightCap)
	}
	if adjusted.BreakoutBufferZ < 0.75 {
		t.Fatalf("expected top phase breakout buffer >= 0.75, got %f", adjusted.BreakoutBufferZ)
	}
}

func TestStepStoresNestedRuntimeStates(t *testing.T) {
	params := DefaultParams()
	input := quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     make([]float64, 300),
		Timestamps: make([]int64, 300),
		Portfolio:  quant.PortfolioSnapshot{USDTBalance: 1000},
		RuntimeState: map[string]any{
			"decision_count": 3,
		},
	}
	start := time.Date(2020, 1, 1, 0, 0, 0, 0, time.UTC).UnixMilli()
	for i := range input.Closes {
		input.Closes[i] = 10000 + float64(i*10)
		input.Timestamps[i] = start + int64(i)*86_400_000
	}
	input.NowMS = input.Timestamps[len(input.Timestamps)-1]

	output := Step(input, params)
	if output.RuntimeStateNext["sigbalance_state"] == nil {
		t.Fatalf("expected sigbalance nested runtime state")
	}
	if output.RuntimeStateNext["donchian_state"] == nil {
		t.Fatalf("expected donchian nested runtime state")
	}
	if output.RuntimeStateNext["decision_count"] != 4 {
		t.Fatalf("expected decision_count 4, got %v", output.RuntimeStateNext["decision_count"])
	}
	if output.Diagnostics["cycle_phase"] == "" {
		t.Fatalf("expected cycle phase diagnostic")
	}
}
