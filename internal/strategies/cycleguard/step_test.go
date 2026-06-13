package cycleguard

import (
	"testing"
	"time"

	"quantsaas/internal/quant"
)

func TestStepBuysFloatingOnBreakout(t *testing.T) {
	closes := append(flatCloses(230, 100), 108, 110)
	params := DefaultParams()
	params.Config.EntryN = 45
	params.Config.AddN = 90
	params.Config.SoftExitN = 20
	params.Config.HardExitN = 60
	params.Config.FastEMAN = 50
	params.Config.SlowEMAN = 120
	params.Config.ConfirmBars = 1

	out := Step(quant.StrategyInput{
		Symbol:       "BTCUSDT",
		Closes:       closes,
		Timestamps:   dailyTimestamps(len(closes)),
		Portfolio:    quant.PortfolioSnapshot{USDTBalance: 1000},
		RuntimeState: map[string]any{},
	}, params)

	if len(out.Orders) != 1 {
		t.Fatalf("expected one buy order, got %#v", out.Orders)
	}
	order := out.Orders[0]
	if order.Action != "BUY" || order.Engine != "MICRO" || order.LotType != quant.SpotLotTypeFloating {
		t.Fatalf("unexpected order semantics: %#v", order)
	}
	if out.RuntimeStateNext["position_state"] == PositionFlat {
		t.Fatalf("expected active long state, got %#v", out.RuntimeStateNext)
	}
}

func TestStepClearsFloatingOnBreakdown(t *testing.T) {
	closes := append(flatCloses(230, 100), 108, 110, 88)
	price := closes[len(closes)-1]
	params := DefaultParams()
	params.Config.EntryN = 45
	params.Config.AddN = 90
	params.Config.SoftExitN = 20
	params.Config.HardExitN = 60
	params.Config.FastEMAN = 50
	params.Config.SlowEMAN = 120

	out := Step(quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: dailyTimestamps(len(closes)),
		Portfolio:  quant.PortfolioSnapshot{FloatBTC: 1},
		RuntimeState: map[string]any{
			"position_state":            PositionTrendLong,
			"highest_close_since_entry": float64(110),
			"entry_price":               float64(100),
			"last_target_weight":        float64(0.65),
		},
	}, params)

	if len(out.Orders) != 1 {
		t.Fatalf("expected one sell order, got %#v", out.Orders)
	}
	order := out.Orders[0]
	if order.Action != "SELL" || order.Engine != "MICRO" || order.LotType != quant.SpotLotTypeFloating {
		t.Fatalf("unexpected order semantics: %#v", order)
	}
	if order.QtyAsset != 1 {
		t.Fatalf("expected full clear, got %.8f", order.QtyAsset)
	}
	if order.QtyAsset*price < quant.DefaultMinOrderUSDT {
		t.Fatalf("expected actionable sell notional")
	}
	if out.RuntimeStateNext["position_state"] != PositionFlat {
		t.Fatalf("expected flat state, got %#v", out.RuntimeStateNext)
	}
}

func TestStepSkipsWhenBarsAreInsufficient(t *testing.T) {
	out := Step(quant.StrategyInput{
		Closes:       flatCloses(20, 100),
		Timestamps:   dailyTimestamps(20),
		RuntimeState: map[string]any{"decision_count": float64(7)},
	}, DefaultParams())

	if len(out.Orders) != 0 {
		t.Fatalf("expected no orders, got %#v", out.Orders)
	}
	if out.RuntimeStateNext["decision_count"] != 7 {
		t.Fatalf("expected state preservation, got %#v", out.RuntimeStateNext)
	}
}

func flatCloses(n int, value float64) []float64 {
	out := make([]float64, n)
	for i := range out {
		out[i] = value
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
