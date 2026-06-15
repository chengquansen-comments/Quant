package cyclepivot

import (
	"encoding/json"
	"math"
	"strings"
	"testing"
	"time"

	"quantsaas/internal/quant"
)

func TestAdaptiveTopDrawdownOnlyCreatesCandidateTop(t *testing.T) {
	config := adaptiveTestConfig()
	closes := repeatedCloses(requiredAdaptiveBars(config), 100)
	closes[len(closes)-1] = 79

	output := Step(adaptiveTestInput(config, adaptiveNow(config, 520), closes, 0.70, nil), Params{
		Config:     config,
		SpawnPoint: DefaultSpawnPoint,
	})

	if got := output.RuntimeStateNext["top_state"]; got != TopStateCandidateTop {
		t.Fatalf("top_state = %v, want %s", got, TopStateCandidateTop)
	}
	if got := output.RuntimeStateNext["candidate_top"]; got != true {
		t.Fatalf("candidate_top = %v, want true", got)
	}
	if got := output.RuntimeStateNext["confirmed_top"]; got != false {
		t.Fatalf("confirmed_top = %v, want false", got)
	}
	assertAdaptiveTargetAtLeast(t, output, config.RunnerPositionMinBeforeTop)
}

func TestAdaptiveCandidateTopNewATHResetsState(t *testing.T) {
	config := adaptiveTestConfig()
	closes := repeatedCloses(requiredAdaptiveBars(config), 100)
	closes[len(closes)-1] = 79
	first := Step(adaptiveTestInput(config, adaptiveNow(config, 520), closes, 0.70, nil), Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	resetCloses := append([]float64(nil), closes...)
	resetCloses[len(resetCloses)-1] = 105
	second := Step(adaptiveTestInput(config, adaptiveNow(config, 521), resetCloses, 0.50, first.RuntimeStateNext), Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	if got := second.RuntimeStateNext["candidate_top"]; got != false {
		t.Fatalf("candidate_top after new ATH = %v, want false", got)
	}
	if got := second.RuntimeStateNext["top_state"]; got != TopStateBullAdvance {
		t.Fatalf("top_state after new ATH = %v, want %s", got, TopStateBullAdvance)
	}
	if got := second.Diagnostics["new_ath_reset"]; got != true {
		t.Fatalf("new_ath_reset = %v, want true", got)
	}
	if got := floatDiagnostic(t, second, "drawdown_from_current_ath"); math.Abs(got) > 1e-12 {
		t.Fatalf("drawdown_from_current_ath = %.8f, want 0", got)
	}
}

func TestAdaptiveCandidateTopReclaimReentersPartially(t *testing.T) {
	config := adaptiveTestConfig()
	closes := repeatedCloses(requiredAdaptiveBars(config), 80)
	closes[0] = 100
	closes[len(closes)-2] = 75
	closes[len(closes)-1] = 90
	state := map[string]any{
		"top_state":                TopStateCandidateTop,
		"candidate_top":            true,
		"top_anchor_ath":           100.0,
		"candidate_top_anchor_ath": 100.0,
		"top_drawdown_low":         70.0,
		"top_sold_weight":          0.20,
	}

	output := Step(adaptiveTestInput(config, adaptiveNow(config, 540), closes, 0.35, state), Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	if got := output.Diagnostics["reclaim_triggered"]; got != true {
		t.Fatalf("reclaim_triggered = %v, want true", got)
	}
	if got := floatDiagnostic(t, output, "target_weight"); got <= 0.35 {
		t.Fatalf("target_weight = %.8f, want partial reentry above current weight", got)
	}
	if got := output.RuntimeStateNext["candidate_top"]; got != false {
		t.Fatalf("candidate_top after reclaim = %v, want false", got)
	}
}

func TestAdaptiveLowerHighTrendBreakConfirmsTop(t *testing.T) {
	config := adaptiveTestConfig()
	config.PivotConfirmBars = 2
	closes := repeatedCloses(requiredAdaptiveBars(config)-13, 90)
	closes = append(closes, 95, 100, 96, 92, 88, 80, 86, 82, 78, 72, 68, 64, 63)
	state := map[string]any{
		"top_state":                TopStateCandidateTop,
		"candidate_top":            true,
		"top_anchor_ath":           100.0,
		"candidate_top_anchor_ath": 100.0,
		"top_drawdown_low":         70.0,
	}

	output := Step(adaptiveTestInput(config, adaptiveNow(config, 620), closes, 0.70, state), Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	if got := output.RuntimeStateNext["top_state"]; got != TopStateConfirmedDistributionTop {
		t.Fatalf("top_state = %v, want %s", got, TopStateConfirmedDistributionTop)
	}
	if got := output.RuntimeStateNext["confirmed_top"]; got != true {
		t.Fatalf("confirmed_top = %v, want true", got)
	}
	if got := int(output.Diagnostics["top_confirmation_signals"].(int)); got < config.ConfirmedTopMinSignals {
		t.Fatalf("top_confirmation_signals = %d, want >= %d", got, config.ConfirmedTopMinSignals)
	}
}

func TestAdaptiveBottomWindowNewLowFailsInsteadOfFullPosition(t *testing.T) {
	config := adaptiveTestConfig()
	closes := bottomFailureCloses(requiredAdaptiveBars(config))

	output := Step(adaptiveTestInput(config, adaptiveNow(config, 900), closes, 0.25, nil), Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	if got := output.RuntimeStateNext["bottom_state"]; got != BottomStateFailedBottom {
		t.Fatalf("bottom_state = %v, want %s", got, BottomStateFailedBottom)
	}
	if got := floatDiagnostic(t, output, "target_weight"); got > config.FailedBottomMaxPosition+1e-12 {
		t.Fatalf("target_weight = %.8f, want <= failed cap %.8f", got, config.FailedBottomMaxPosition)
	}
	if got := output.RuntimeStateNext["confirmed_bottom_count"]; got != 0 {
		t.Fatalf("confirmed_bottom_count = %v, want 0", got)
	}
}

func TestAdaptiveBottomReclaimRaisesCapOnlyAfterRecovery(t *testing.T) {
	config := adaptiveTestConfig()
	closes := bottomReclaimCloses(requiredAdaptiveBars(config))

	output := Step(adaptiveTestInput(config, adaptiveNow(config, 900), closes, 0.30, nil), Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	state := output.RuntimeStateNext["bottom_state"]
	if state != BottomStateBottomReclaim && state != BottomStateConfirmedBottom {
		t.Fatalf("bottom_state = %v, want reclaim or confirmed bottom", state)
	}
	if got := floatDiagnostic(t, output, "target_weight"); got <= 0.30 {
		t.Fatalf("target_weight = %.8f, want staged buy above current weight", got)
	}
	if got := floatDiagnostic(t, output, "position_cap"); got < config.BottomReclaimMaxPosition-1e-12 {
		t.Fatalf("position_cap = %.8f, want at least reclaim cap %.8f", got, config.BottomReclaimMaxPosition)
	}
}

func TestAdaptiveNoLookaheadIgnoresFutureATHAndRollingLow(t *testing.T) {
	config := adaptiveTestConfig()
	prefix := bottomReclaimCloses(requiredAdaptiveBars(config))
	futureA := append(append([]float64(nil), prefix...), 200, 220, 240)
	futureB := append(append([]float64(nil), prefix...), 10, 8, 6)

	inputA := adaptiveTestInput(config, adaptiveNow(config, 900), futureA[:len(prefix)], 0.30, nil)
	inputB := adaptiveTestInput(config, adaptiveNow(config, 900), futureB[:len(prefix)], 0.30, nil)
	outputA := Step(inputA, Params{Config: config, SpawnPoint: DefaultSpawnPoint})
	outputB := Step(inputB, Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	for _, key := range []string{"current_ath", "drawdown_from_current_ath", "rolling_low", "bottom_state", "target_weight"} {
		if outputA.Diagnostics[key] != outputB.Diagnostics[key] {
			t.Fatalf("%s differs after changing future-only prices: %v vs %v", key, outputA.Diagnostics[key], outputB.Diagnostics[key])
		}
	}
}

func TestAdaptiveOHLCModesUseHighATHAndLowDrawdown(t *testing.T) {
	config := adaptiveTestConfig()
	config.ATHMode = ATHModeHigh
	config.DrawdownMode = DrawdownModeHighToLow
	config = ClampConfig(config)
	closes := repeatedCloses(requiredAdaptiveBars(config), 100)
	closes[len(closes)-1] = 95
	priceBars := priceBarsFromCloses(closes)
	priceBars[len(priceBars)-1].High = 120
	priceBars[len(priceBars)-1].Low = 90

	output := Step(adaptiveTestInputWithPriceBars(config, adaptiveNow(config, 520), closes, priceBars, 0.70, nil), Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	if got := floatDiagnostic(t, output, "current_ath"); got != 120 {
		t.Fatalf("current_ath = %.8f, want high ATH 120", got)
	}
	if got := floatDiagnostic(t, output, "drawdown_from_current_ath"); math.Abs(got-0.25) > 1e-12 {
		t.Fatalf("drawdown_from_current_ath = %.8f, want high-to-low 0.25", got)
	}
}

func TestAdaptiveNoLookaheadIgnoresFutureOHLC(t *testing.T) {
	config := adaptiveTestConfig()
	config.ATHMode = ATHModeHigh
	config.DrawdownMode = DrawdownModeHighToLow
	config = ClampConfig(config)
	prefix := bottomReclaimCloses(requiredAdaptiveBars(config))
	futureA := append(append([]float64(nil), prefix...), 200, 220, 240)
	futureB := append(append([]float64(nil), prefix...), 10, 8, 6)
	barsA := priceBarsFromCloses(futureA)
	barsB := priceBarsFromCloses(futureB)
	for i := len(prefix); i < len(barsA); i++ {
		barsA[i].High = barsA[i].Close * 10
		barsB[i].Low = barsB[i].Close * 0.10
	}

	inputA := adaptiveTestInputWithPriceBars(config, adaptiveNow(config, 900), futureA[:len(prefix)], barsA[:len(prefix)], 0.30, nil)
	inputB := adaptiveTestInputWithPriceBars(config, adaptiveNow(config, 900), futureB[:len(prefix)], barsB[:len(prefix)], 0.30, nil)
	outputA := Step(inputA, Params{Config: config, SpawnPoint: DefaultSpawnPoint})
	outputB := Step(inputB, Params{Config: config, SpawnPoint: DefaultSpawnPoint})

	for _, key := range []string{"current_ath", "drawdown_from_current_ath", "rolling_low", "bottom_state", "target_weight"} {
		if outputA.Diagnostics[key] != outputB.Diagnostics[key] {
			t.Fatalf("%s differs after changing future-only OHLC: %v vs %v", key, outputA.Diagnostics[key], outputB.Diagnostics[key])
		}
	}
}

func TestCyclePivotLegacyAndOldConfigRemainCompatible(t *testing.T) {
	config := DefaultConfig()
	if config.Mode != ModeLegacy {
		t.Fatalf("default mode = %s, want %s", config.Mode, ModeLegacy)
	}

	raw := []byte(`{"cyclepivot_btc_spot_config":{"cycle_length_days":1434,"top_center_day":1060,"bottom_center_day":9}}`)
	params, err := DecodeParams(raw)
	if err != nil {
		t.Fatalf("DecodeParams failed: %v", err)
	}
	if params.Config.Mode != ModeLegacy {
		t.Fatalf("decoded mode = %s, want legacy", params.Config.Mode)
	}
	if len(params.Config.HalvingDatesMS) == 0 || params.Config.CandidateTopScoreThreshold == 0 {
		encoded, _ := json.Marshal(params.Config)
		t.Fatalf("adaptive defaults missing after old config decode: %s", encoded)
	}
}

func TestLegacyOverlayUsesLegacyTargetAsBase(t *testing.T) {
	legacyConfig := adaptiveTestConfig()
	legacyConfig.Mode = ModeLegacy
	legacyConfig.MinRebalanceDelta = 0
	legacyConfig.StateChangeCooldownBars = 0
	legacyConfig.SameDirectionTradeCooldownBars = 0
	legacyConfig = ClampConfig(legacyConfig)

	overlayConfig := legacyConfig
	overlayConfig.Mode = ModeLegacyOverlay
	overlayConfig.LegacyOverlayMode = LegacyOverlayLowTurnover
	overlayConfig = ClampConfig(overlayConfig)

	closes := repeatedCloses(requiredAdaptiveBars(overlayConfig), 100)
	input := adaptiveTestInput(overlayConfig, adaptiveNow(overlayConfig, 100), closes, 0.40, nil)
	legacy := Step(input, Params{Config: legacyConfig, SpawnPoint: DefaultSpawnPoint})
	overlay := Step(input, Params{Config: overlayConfig, SpawnPoint: DefaultSpawnPoint})

	if got := overlay.Diagnostics["legacy_overlay_base"]; got != ModeLegacy {
		t.Fatalf("legacy_overlay_base = %v, want %s", got, ModeLegacy)
	}
	legacyTarget := floatDiagnostic(t, legacy, "target_weight")
	overlayBase := floatDiagnostic(t, overlay, "legacy_target_weight")
	if math.Abs(legacyTarget-overlayBase) > 1e-12 {
		t.Fatalf("overlay base target = %.8f, want legacy target %.8f", overlayBase, legacyTarget)
	}
	if got := overlay.Diagnostics["legacy_overlay_mode"]; got != LegacyOverlayLowTurnover {
		t.Fatalf("legacy_overlay_mode = %v, want %s", got, LegacyOverlayLowTurnover)
	}
	for key := range overlay.Diagnostics {
		lower := strings.ToLower(key)
		if strings.Contains(lower, "volume") || strings.Contains(lower, "funding") || strings.Contains(lower, "sentiment") || strings.Contains(lower, "onchain") {
			t.Fatalf("overlay diagnostics must not use external/volume fields, found %s", key)
		}
	}
}

func TestLowTurnoverSellBypassOnlyBypassesReductions(t *testing.T) {
	config := adaptiveTestConfig()
	config.Mode = ModeLegacyOverlay
	config.LegacyOverlayMode = LegacyOverlayLowTurnoverSellBypass
	config = ClampConfig(config)

	sellBypass := legacyLowTurnoverBypass(config, 0.60, 0.50, adaptiveFeatures{}, RuntimeState{}, adaptiveDecision{}, true, false)
	if !sellBypass.BypassReductionFilters || !sellBypass.SellBypassTriggered {
		t.Fatalf("sell reduction bypass = %+v, want sell bypass", sellBypass)
	}
	buyBypass := legacyLowTurnoverBypass(config, 0.50, 0.60, adaptiveFeatures{}, RuntimeState{}, adaptiveDecision{}, true, false)
	if buyBypass.BypassReductionFilters || buyBypass.SellBypassTriggered {
		t.Fatalf("buy bypass = %+v, want no bypass for adds", buyBypass)
	}
}

func TestLowTurnoverRiskBypassAllowsRiskReduction(t *testing.T) {
	config := adaptiveTestConfig()
	config.Mode = ModeLegacyOverlay
	config.LegacyOverlayMode = LegacyOverlayLowTurnoverRiskBypass
	config = ClampConfig(config)
	features := adaptiveFeatures{Price: 90, SMA20W: 100, SMA50W: 110, SMA200D: 105, DrawdownFromATH: 0.35, Return90D: -0.01}
	decision := adaptiveDecision{TopConfirmationScore: 70}

	reduction := legacyLowTurnoverBypass(config, 0.60, 0.50, features, RuntimeState{}, decision, true, false)
	if !reduction.BypassReductionFilters || !reduction.RiskBypassTriggered {
		t.Fatalf("risk reduction bypass = %+v, want risk bypass", reduction)
	}
	add := legacyLowTurnoverBypass(config, 0.50, 0.60, features, RuntimeState{}, decision, true, false)
	if add.BypassReductionFilters || add.RiskBypassTriggered {
		t.Fatalf("risk add bypass = %+v, want no bypass for adds", add)
	}
}

func TestLowTurnoverDrawdownGuardCapsWithoutCuttingBelowCore(t *testing.T) {
	config := adaptiveTestConfig()
	config.Mode = ModeLegacyOverlay
	config.LegacyOverlayMode = LegacyOverlayLowTurnoverDrawdownGuard
	config.CorePosition = 0.40
	config = ClampConfig(config)

	target, _, capWeight := applyLegacyOverlayTarget(0.80, 0.70, config, RuntimeState{}, adaptiveDecision{}, adaptiveFeatures{DrawdownFromATH: 0.50})
	if math.Abs(capWeight-0.40) > 1e-12 || math.Abs(target-0.40) > 1e-12 {
		t.Fatalf("target=%.8f cap=%.8f, want both at core 0.40", target, capWeight)
	}
}

func TestAdaptiveLowTurnoverSuppressesSmallRebalance(t *testing.T) {
	baseConfig := adaptiveTestConfig()
	baseConfig.RebalanceBand = 0.02
	baseConfig.MinRebalanceDelta = 0
	baseConfig = ClampConfig(baseConfig)
	lowTurnoverConfig := baseConfig
	lowTurnoverConfig.MinRebalanceDelta = 0.05
	lowTurnoverConfig.StateChangeCooldownBars = 5
	lowTurnoverConfig.SameDirectionTradeCooldownBars = 7
	lowTurnoverConfig = ClampConfig(lowTurnoverConfig)

	closes := repeatedCloses(requiredAdaptiveBars(baseConfig), 100)
	input := adaptiveTestInput(baseConfig, adaptiveNow(baseConfig, 100), closes, 0.67, nil)
	base := Step(input, Params{Config: baseConfig, SpawnPoint: DefaultSpawnPoint})
	low := Step(input, Params{Config: lowTurnoverConfig, SpawnPoint: DefaultSpawnPoint})

	if len(base.Orders) == 0 {
		t.Fatalf("expected adaptive default to emit a small rebalance order")
	}
	if len(low.Orders) >= len(base.Orders) {
		t.Fatalf("expected low turnover orders < default, default=%d low=%d", len(base.Orders), len(low.Orders))
	}
}

func TestAdaptiveBottomOnlyCooldownSuppressesBottomRebalance(t *testing.T) {
	config := adaptiveTestConfig()
	config.BottomWatchRebalanceCooldown = 10
	config = ClampConfig(config)
	nowMS := adaptiveNow(config, 900)
	state := RuntimeState{
		BottomState:        BottomStateBottomWatch,
		LastTradeBarMS:     nowMS - 3*dayMillis,
		LastTradeDirection: "buy",
	}

	target, applied, reason := applyAdaptiveTradeCooldown(0.50, 0.40, config, &state, nowMS, false)
	if !applied || reason != "bottom_watch_rebalance_cooldown" {
		t.Fatalf("cooldown applied=%t reason=%s, want bottom_watch_rebalance_cooldown", applied, reason)
	}
	if target != 0.40 {
		t.Fatalf("target after cooldown = %.8f, want current weight", target)
	}
}

func TestAdaptiveMonthlyTradeLimitSuppressesRebalance(t *testing.T) {
	config := adaptiveTestConfig()
	config.MaxTradesPerMonth = 1
	config = ClampConfig(config)
	nowMS := adaptiveNow(config, 900)
	state := RuntimeState{
		TradeMonthKey:       timeMonthKey(nowMS),
		TradeCountThisMonth: 1,
	}

	target, applied, reason := applyAdaptiveMonthlyLimits(0.50, 0.40, config, &state, nowMS)
	if !applied || reason != "max_trades_per_month" {
		t.Fatalf("monthly limit applied=%t reason=%s, want max_trades_per_month", applied, reason)
	}
	if target != 0.40 {
		t.Fatalf("target after monthly limit = %.8f, want current weight", target)
	}
}

func adaptiveTestConfig() Config {
	config := DefaultConfig()
	config.Mode = ModeAdaptive
	config.RebalanceBand = 0.001
	config.MaxWeightStep = 1
	config.SMA50W = 220
	config.RollingLowLookbackN = 220
	config.ExtremeReturn90D = 0.40
	config.ExtremeReturn180D = 0.80
	config.ConfirmedTopMinSignals = 3
	return ClampConfig(config)
}

func adaptiveNow(config Config, daysSinceHalving int) int64 {
	return config.HalvingDatesMS[len(config.HalvingDatesMS)-1] + int64(daysSinceHalving)*dayMillis
}

func repeatedCloses(n int, price float64) []float64 {
	closes := make([]float64, n)
	for i := range closes {
		closes[i] = price
	}
	return closes
}

func bottomFailureCloses(n int) []float64 {
	closes := make([]float64, n)
	athIndex := n - 351
	for i := range closes {
		if i <= athIndex {
			closes[i] = 70 + 30*float64(i)/float64(athIndex)
			continue
		}
		progress := float64(i-athIndex) / float64(n-athIndex-1)
		closes[i] = 100 - 60*progress
	}
	return closes
}

func bottomReclaimCloses(n int) []float64 {
	closes := make([]float64, n)
	athIndex := n - 401
	for i := range closes {
		switch {
		case i <= athIndex:
			closes[i] = 70 + 30*float64(i)/float64(athIndex)
		case i < n-120:
			progress := float64(i-athIndex) / float64(n-120-athIndex)
			closes[i] = 100 - 60*progress
		case i < n-2:
			closes[i] = 42 + 8*float64(i-(n-120))/118
		case i == n-2:
			closes[i] = 48
		default:
			closes[i] = 70
		}
	}
	return closes
}

func adaptiveTestInput(config Config, nowMS int64, closes []float64, currentWeight float64, state map[string]any) quant.StrategyInput {
	return adaptiveTestInputWithPriceBars(config, nowMS, closes, nil, currentWeight, state)
}

func adaptiveTestInputWithPriceBars(config Config, nowMS int64, closes []float64, priceBars []quant.PriceBar, currentWeight float64, state map[string]any) quant.StrategyInput {
	price := closes[len(closes)-1]
	totalEquity := 1000.0
	btcValue := currentWeight * totalEquity
	timestamps := make([]int64, len(closes))
	start := nowMS - int64(len(closes)-1)*dayMillis
	for i := range timestamps {
		timestamps[i] = start + int64(i)*dayMillis
	}
	return quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: timestamps,
		PriceBars:  priceBars,
		Portfolio: quant.PortfolioSnapshot{
			USDTBalance: totalEquity - btcValue,
			FloatBTC:    btcValue / price,
		},
		RuntimeState: state,
		NowMS:        nowMS,
	}
}

func priceBarsFromCloses(closes []float64) []quant.PriceBar {
	out := make([]quant.PriceBar, len(closes))
	for i, close := range closes {
		out[i] = quant.PriceBar{
			Open:  close * 0.99,
			High:  close * 1.02,
			Low:   close * 0.98,
			Close: close,
		}
	}
	return out
}

func timeMonthKey(ms int64) string {
	return time.UnixMilli(ms).UTC().Format("2006-01")
}

func floatDiagnostic(t *testing.T, output quant.StrategyOutput, key string) float64 {
	t.Helper()
	got, ok := output.Diagnostics[key].(float64)
	if !ok {
		t.Fatalf("%s missing or not float64: %#v", key, output.Diagnostics[key])
	}
	return got
}

func assertAdaptiveTargetAtLeast(t *testing.T, output quant.StrategyOutput, want float64) {
	t.Helper()
	got := floatDiagnostic(t, output, "target_weight")
	if got+1e-12 < want {
		t.Fatalf("target_weight = %.8f, want >= %.8f", got, want)
	}
}
