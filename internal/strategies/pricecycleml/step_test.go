package pricecycleml

import (
	"math"
	"testing"

	"quantsaas/internal/quant"
)

func TestStepFallsBackToRuleOnlyWithoutModelScores(t *testing.T) {
	bars := testPriceBars(430)
	out := Step(testStrategyInput(bars, nil), DefaultParams())

	if out.Diagnostics == nil {
		t.Fatal("expected diagnostics")
	}
	if got := diagnosticFloat(t, out.Diagnostics, "ensemble_rule_weight"); math.Abs(got-1) > 1e-9 {
		t.Fatalf("expected rule weight 1 without model scores, got %.6f", got)
	}
	if got := diagnosticFloat(t, out.Diagnostics, "ensemble_tcn_weight"); got != 0 {
		t.Fatalf("expected tcn weight 0 without model scores, got %.6f", got)
	}
	if got := diagnosticFloat(t, out.Diagnostics, "ensemble_patchtst_weight"); got != 0 {
		t.Fatalf("expected patchtst weight 0 without model scores, got %.6f", got)
	}
	if got := diagnosticBool(t, out.Diagnostics, "tcn_available"); got {
		t.Fatal("expected tcn layer to be unavailable")
	}
	if got := diagnosticBool(t, out.Diagnostics, "patch_available"); got {
		t.Fatal("expected patchtst layer to be unavailable")
	}
	for _, order := range out.Orders {
		if order.LotType != quant.SpotLotTypeFloating {
			t.Fatalf("pricecycleml must only trade floating BTC, got lot type %q", order.LotType)
		}
	}
	if len(out.LotTransitions) > 0 {
		t.Fatalf("pricecycleml must not move dead/cold lots, got %d transitions", len(out.LotTransitions))
	}
}

func TestStepUsesAvailableRuntimeModelScores(t *testing.T) {
	bars := testPriceBars(430)
	runtime := map[string]any{
		"tcn_scores": map[string]any{
			"buy_score":           92.0,
			"sell_score":          5.0,
			"trend_score":         82.0,
			"drawdown_risk_score": 8.0,
			"confidence":          1.0,
			"available":           true,
		},
	}
	out := Step(testStrategyInput(bars, runtime), DefaultParams())

	if got := diagnosticBool(t, out.Diagnostics, "tcn_available"); !got {
		t.Fatal("expected tcn layer to be available")
	}
	if got := diagnosticFloat(t, out.Diagnostics, "ensemble_tcn_weight"); got <= 0 {
		t.Fatalf("expected tcn layer to receive positive weight, got %.6f", got)
	}
	if got := diagnosticFloat(t, out.Diagnostics, "ensemble_rule_weight"); got >= 1 {
		t.Fatalf("expected rule layer to share weight when tcn scores are available, got %.6f", got)
	}
	if got := diagnosticBool(t, out.Diagnostics, "patch_available"); got {
		t.Fatal("patchtst layer should remain unavailable")
	}
}

func testStrategyInput(bars []quant.PriceBar, runtime map[string]any) quant.StrategyInput {
	if runtime == nil {
		runtime = map[string]any{}
	}
	return quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     testCloses(bars),
		Timestamps: testTimestamps(bars),
		PriceBars:  bars,
		Portfolio: quant.PortfolioSnapshot{
			USDTBalance:   10_000,
			DeadBTC:       0.05,
			FloatBTC:      0.10,
			ColdSealedBTC: 0.02,
		},
		RuntimeState: runtime,
		NowMS:        bars[len(bars)-1].OpenTime,
	}
}

func diagnosticFloat(t *testing.T, diagnostics map[string]any, key string) float64 {
	t.Helper()
	value, ok := diagnostics[key]
	if !ok {
		t.Fatalf("missing diagnostic %q", key)
	}
	got, ok := value.(float64)
	if !ok {
		t.Fatalf("diagnostic %q has type %T", key, value)
	}
	return got
}

func diagnosticBool(t *testing.T, diagnostics map[string]any, key string) bool {
	t.Helper()
	value, ok := diagnostics[key]
	if !ok {
		t.Fatalf("missing diagnostic %q", key)
	}
	got, ok := value.(bool)
	if !ok {
		t.Fatalf("diagnostic %q has type %T", key, value)
	}
	return got
}
