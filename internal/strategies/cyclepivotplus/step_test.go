package cyclepivotplus

import (
	"math"
	"testing"

	"quantsaas/internal/quant"
)

func TestBottomWaitPreservesRetryWeight(t *testing.T) {
	config := DefaultConfig()
	config.ConfirmBars = 1
	config.BottomRetryWeight = 0.11
	closes := flatCloses(requiredBars(config), 100)

	output := Step(testInput(config, dayMS(config, config.BottomCenterDay), closes, 0.0, nil), Params{
		Config:     config,
		SpawnPoint: DefaultSpawnPoint,
	})

	assertTarget(t, output, config.BottomRetryWeight)
	if got := output.RuntimeStateNext["position_state"]; got != PositionFlat {
		t.Fatalf("position_state = %v, want %s", got, PositionFlat)
	}
}

func TestTopHarvestKeepsLargeRunner(t *testing.T) {
	config := DefaultConfig()
	config.ConfirmBars = 1
	config.TopHarvestDrawdownPct = 0.10
	config.TopBreakDrawdownPct = 0.22
	config.TopDrawdownPct = 0.30
	config.TopHarvestWeight = 0.76
	config.TopBreakWeight = 0.46
	config.TopEscapeWeight = 0.14
	closes := flatCloses(requiredBars(config), 95)
	closes[len(closes)-10] = 80
	closes[len(closes)-1] = 92

	output := Step(testInput(config, dayMS(config, config.TopCenterDay), closes, 0.90, map[string]any{
		"position_state":            PositionCoreLong,
		"highest_close_since_entry": 105.0,
	}), Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	assertTarget(t, output, config.TopHarvestWeight)
	if got := output.RuntimeStateNext["position_state"]; got != PositionTopHarvest {
		t.Fatalf("position_state = %v, want %s", got, PositionTopHarvest)
	}
	if got := output.Diagnostics["top_escape_signal"]; got != false {
		t.Fatalf("top_escape_signal = %v, want false", got)
	}
}

func TestTopBreakIsPartialDefense(t *testing.T) {
	config := DefaultConfig()
	config.ConfirmBars = 1
	config.TopHarvestDrawdownPct = 0.10
	config.TopBreakDrawdownPct = 0.20
	config.TopDrawdownPct = 0.30
	config.TopHarvestWeight = 0.78
	config.TopBreakWeight = 0.44
	config.TopEscapeWeight = 0.12
	closes := flatCloses(requiredBars(config), 95)
	closes[len(closes)-10] = 70
	closes[len(closes)-1] = 85

	output := Step(testInput(config, dayMS(config, config.TopCenterDay), closes, 0.90, map[string]any{
		"position_state":            PositionCoreLong,
		"highest_close_since_entry": 110.0,
	}), Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	assertTarget(t, output, config.TopBreakWeight)
	if got := output.RuntimeStateNext["position_state"]; got != PositionTopBreak {
		t.Fatalf("position_state = %v, want %s", got, PositionTopBreak)
	}
}

func TestSeverePriceDamageCanBypassNarrowTopWindow(t *testing.T) {
	config := DefaultConfig()
	config.ConfirmBars = 1
	config.TopHarvestDrawdownPct = 0.10
	config.TopBreakDrawdownPct = 0.20
	config.TopDrawdownPct = 0.30
	config.TopEscapeWeight = 0.13
	closes := flatCloses(requiredBars(config), 100)
	closes[len(closes)-1] = 65

	output := Step(testInput(config, dayMS(config, 500), closes, 0.90, map[string]any{
		"position_state":            PositionCoreLong,
		"highest_close_since_entry": 100.0,
	}), Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	assertTarget(t, output, config.TopEscapeWeight)
	if got := output.Diagnostics["price_danger_bypass"]; got != true {
		t.Fatalf("price_danger_bypass = %v, want true", got)
	}
	if got := output.RuntimeStateNext["position_state"]; got != PositionTopEscaped {
		t.Fatalf("position_state = %v, want %s", got, PositionTopEscaped)
	}
}

func flatCloses(n int, price float64) []float64 {
	closes := make([]float64, n)
	for i := range closes {
		closes[i] = price
	}
	return closes
}

func dayMS(config Config, cycleDay int) int64 {
	return config.CycleAnchorBottomMS + int64(cycleDay)*86_400_000
}

func testInput(config Config, nowMS int64, closes []float64, currentWeight float64, state map[string]any) quant.StrategyInput {
	price := closes[len(closes)-1]
	totalEquity := 1000.0
	btcValue := currentWeight * totalEquity
	timestamps := make([]int64, len(closes))
	start := nowMS - int64(len(closes)-1)*86_400_000
	for i := range timestamps {
		timestamps[i] = start + int64(i)*86_400_000
	}
	return quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: timestamps,
		Portfolio: quant.PortfolioSnapshot{
			USDTBalance: totalEquity - btcValue,
			FloatBTC:    btcValue / price,
		},
		RuntimeState: state,
		NowMS:        nowMS,
	}
}

func assertTarget(t *testing.T, output quant.StrategyOutput, want float64) {
	t.Helper()
	got, ok := output.Diagnostics["target_weight"].(float64)
	if !ok {
		t.Fatalf("target_weight missing or not float64: %#v", output.Diagnostics["target_weight"])
	}
	if math.Abs(got-want) > 1e-9 {
		t.Fatalf("target_weight = %.8f, want %.8f", got, want)
	}
}
