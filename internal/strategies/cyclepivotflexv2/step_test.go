package cyclepivotflexv2

import (
	"testing"
	"time"

	"quantsaas/internal/quant"
)

func TestPriceDangerBypassEscapesBeforeTopMissionWindow(t *testing.T) {
	params := DefaultParams()
	params.Config = compactTestConfig(params.Config)
	params.Config.TopScoreThreshold = 0.80
	params.Config.DangerSoftDrawdownPct = 0.05
	params.Config.DangerHardDrawdownPct = 0.18
	params.Config.DangerChannelLog = 0.03
	params.Config.TopEscapePressure = 0.65
	params.Config.TopEscapeWeight = 0.05
	params.Config.TopTrimWeight = 0.70
	params.Config.ConfirmBars = 1
	params.Config.RebalanceBand = 0.005
	params.Config.MaxWeightStep = 1

	config := ClampConfig(params.Config)
	closes := append(flatCloses(100, 100), 120, 70)
	price := closes[len(closes)-1]
	out := Step(quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: dailyTimestamps(len(closes)),
		NowMS:      cycleMS(config, 100),
		Portfolio:  quant.PortfolioSnapshot{FloatBTC: 1},
		RuntimeState: map[string]any{
			"position_state":            PositionCoreLong,
			"highest_close_since_entry": float64(120),
			"last_target_weight":        float64(1),
		},
	}, params)

	if out.Diagnostics["cycle_top_mission_score"].(float64) >= config.TopScoreThreshold {
		t.Fatalf("expected top mission window to be inactive, got diagnostics %#v", out.Diagnostics)
	}
	if out.Diagnostics["top_escape_signal"] != true {
		t.Fatalf("expected price danger bypass to trigger escape, got diagnostics %#v", out.Diagnostics)
	}
	if len(out.Orders) != 1 {
		t.Fatalf("expected one sell order, got %#v", out.Orders)
	}
	order := out.Orders[0]
	if order.Action != "SELL" || order.LotType != quant.SpotLotTypeFloating || order.Reason != "cyclepivotflexv2_top_escape" {
		t.Fatalf("unexpected escape order: %#v", order)
	}
	if order.QtyAsset*price < quant.DefaultMinOrderUSDT {
		t.Fatalf("expected actionable sell notional")
	}
	if out.RuntimeStateNext["position_state"] != PositionTopEscaped {
		t.Fatalf("expected top escaped state, got %#v", out.RuntimeStateNext)
	}
	if out.RuntimeStateNext["top_escape_price"] != price {
		t.Fatalf("expected escape price %.2f, got %#v", price, out.RuntimeStateNext["top_escape_price"])
	}
}

func TestTopRiskAloneDoesNotForceDerisk(t *testing.T) {
	params := DefaultParams()
	params.Config = compactTestConfig(params.Config)
	params.Config.TopScoreThreshold = 0.25
	params.Config.TopTrimPressure = 0.30
	params.Config.TopEscapePressure = 0.45
	params.Config.RebalanceBand = 0.005

	config := ClampConfig(params.Config)
	closes := append(risingCloses(100, 100, 0.002), 130, 132)
	price := closes[len(closes)-1]
	currentFloatBTC := (800.0 / price)
	out := Step(quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: dailyTimestamps(len(closes)),
		NowMS:      cycleMS(config, config.TopCenterDay),
		Portfolio:  quant.PortfolioSnapshot{USDTBalance: 200, FloatBTC: currentFloatBTC},
		RuntimeState: map[string]any{
			"position_state":            PositionCoreLong,
			"highest_close_since_entry": price,
			"last_target_weight":        float64(0.80),
		},
	}, params)

	if out.Diagnostics["cycle_top_risk"].(float64) <= 0 {
		t.Fatalf("expected active top risk, got diagnostics %#v", out.Diagnostics)
	}
	if out.Diagnostics["top_trim_signal"] != false || out.Diagnostics["top_escape_signal"] != false {
		t.Fatalf("top risk alone should not trim or escape, got diagnostics %#v", out.Diagnostics)
	}
	for _, order := range out.Orders {
		if order.Action == "SELL" {
			t.Fatalf("expected no derisk sell from top risk alone, got %#v", out.Orders)
		}
	}
}

func TestTopEscapePriceRecordedOnce(t *testing.T) {
	params := DefaultParams()
	params.Config = compactTestConfig(params.Config)
	params.Config.TopScoreThreshold = 0.80
	params.Config.DangerSoftDrawdownPct = 0.05
	params.Config.DangerHardDrawdownPct = 0.18
	params.Config.TopEscapePressure = 0.65
	params.Config.TopEscapeWeight = 0.05
	params.Config.ConfirmBars = 1

	config := ClampConfig(params.Config)
	out := Step(quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     append(flatCloses(100, 100), 120, 70),
		Timestamps: dailyTimestamps(102),
		NowMS:      cycleMS(config, 100),
		Portfolio:  quant.PortfolioSnapshot{USDTBalance: 1000, FloatBTC: 0.2},
		RuntimeState: map[string]any{
			"position_state":            PositionTopEscaped,
			"highest_close_since_entry": float64(120),
			"top_escape_price":          float64(100),
			"last_target_weight":        float64(0.05),
		},
	}, params)

	if out.Diagnostics["top_escape_signal"] != true {
		t.Fatalf("expected ongoing danger to keep escape signal active, got diagnostics %#v", out.Diagnostics)
	}
	if out.RuntimeStateNext["position_state"] != PositionTopEscaped {
		t.Fatalf("expected top escaped state, got %#v", out.RuntimeStateNext)
	}
	if out.RuntimeStateNext["top_escape_price"] != float64(100) {
		t.Fatalf("expected original escape price to remain, got %#v", out.RuntimeStateNext["top_escape_price"])
	}
}

func TestTopEscapedAllowsTacticalReboundSleeve(t *testing.T) {
	params := DefaultParams()
	params.Config = compactTestConfig(params.Config)
	params.Config.TopEscapeWeight = 0.10
	params.Config.TopSwingWeight = 0.35
	params.Config.TopReentryCapWhenRisky = 0.55
	params.Config.TopHighRiskThreshold = 0.50
	params.Config.TopReentryPct = 0.30
	params.Config.FloatBreakoutZ = 0.05
	params.Config.RebalanceBand = 0.005
	params.Config.MaxWeightStep = 1

	config := ClampConfig(params.Config)
	closes := append(risingCloses(100, 90, 0.003), 118, 122)
	price := closes[len(closes)-1]
	out := Step(quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: dailyTimestamps(len(closes)),
		NowMS:      cycleMS(config, config.TopCenterDay),
		Portfolio:  quant.PortfolioSnapshot{USDTBalance: 900, FloatBTC: 100 / price},
		RuntimeState: map[string]any{
			"position_state":            PositionTopEscaped,
			"highest_close_since_entry": float64(100),
			"top_escape_price":          float64(100),
			"last_target_weight":        float64(0.10),
		},
	}, params)

	if out.Diagnostics["top_bounce_signal"] != true {
		t.Fatalf("expected tactical rebound signal, got diagnostics %#v", out.Diagnostics)
	}
	if out.Diagnostics["target_weight"].(float64) <= config.TopEscapeWeight {
		t.Fatalf("expected rebound target above escape weight, got diagnostics %#v", out.Diagnostics)
	}
	if len(out.Orders) != 1 || out.Orders[0].Action != "BUY" || out.Orders[0].Reason != "cyclepivotflexv2_tactical_rebound" {
		t.Fatalf("expected tactical rebound buy, got %#v", out.Orders)
	}
}

func TestBottomWatchDoesNotOpenRetryPosition(t *testing.T) {
	params := DefaultParams()
	params.Config = compactTestConfig(params.Config)
	params.Config.BottomScoreThreshold = 0.25
	params.Config.BottomDiscountZ = 0.80
	params.Config.BottomReversalZ = 0.20
	params.Config.BottomRetryWeight = 0.25
	params.Config.ConfirmBars = 1

	config := ClampConfig(params.Config)
	out := Step(quant.StrategyInput{
		Symbol:       "BTCUSDT",
		Closes:       flatCloses(100, 100),
		Timestamps:   dailyTimestamps(100),
		NowMS:        cycleMS(config, config.BottomCenterDay),
		Portfolio:    quant.PortfolioSnapshot{USDTBalance: 1000},
		RuntimeState: map[string]any{},
	}, params)

	if out.Diagnostics["cycle_phase"] != CycleBottomHunt {
		t.Fatalf("expected bottom hunt phase, got diagnostics %#v", out.Diagnostics)
	}
	if out.Diagnostics["bottom_probe_signal"] != false || out.Diagnostics["bottom_confirm_signal"] != false {
		t.Fatalf("expected no bottom signal, got diagnostics %#v", out.Diagnostics)
	}
	if len(out.Orders) != 0 {
		t.Fatalf("expected no retry buy order during bottom watch, got %#v", out.Orders)
	}
	if out.RuntimeStateNext["position_state"] != PositionFlat {
		t.Fatalf("expected flat state, got %#v", out.RuntimeStateNext)
	}
	if out.Diagnostics["target_weight"] != float64(0) {
		t.Fatalf("expected zero target weight, got %#v", out.Diagnostics["target_weight"])
	}
}

func compactTestConfig(config Config) Config {
	config.BottomLookbackN = 20
	config.BottomReversalN = 8
	config.TopExitN = 10
	config.FloatBreakoutN = 20
	config.VolN = 10
	config.FastEMAN = 20
	config.SlowEMAN = 80
	config.CycleLengthDays = 1000
	config.TopCenterDay = 500
	config.BottomCenterDay = 10
	config.TopRiskBandDays = 180
	config.TopEscapeBandDays = 90
	config.BottomBandDays = 90
	return config
}

func flatCloses(n int, value float64) []float64 {
	out := make([]float64, n)
	for i := range out {
		out[i] = value
	}
	return out
}

func risingCloses(n int, start float64, stepPct float64) []float64 {
	out := make([]float64, n)
	price := start
	for i := range out {
		out[i] = price
		price *= 1 + stepPct
	}
	return out
}

func dailyTimestamps(n int) []int64 {
	start := time.Date(2019, 1, 1, 0, 0, 0, 0, time.UTC).UnixMilli()
	out := make([]int64, n)
	for i := range out {
		out[i] = start + int64(i)*86_400_000
	}
	return out
}

func cycleMS(config Config, day int) int64 {
	return config.CycleAnchorBottomMS + int64(day)*86_400_000
}
