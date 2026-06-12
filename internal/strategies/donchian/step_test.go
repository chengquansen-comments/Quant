package donchian

import (
	"testing"

	"quantsaas/internal/quant"
)

func TestStepBuysFloatingOnConfirmedBreakout(t *testing.T) {
	closes := append(flatCloses(60, 100), 106)
	params := DefaultParams()
	params.Config.EntryN = 30
	params.Config.ExitN = 12
	params.Config.VolN = 12

	out := Step(quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: dailyTimestamps(len(closes)),
		Portfolio: quant.PortfolioSnapshot{
			USDTBalance: 1000,
		},
		RuntimeState: map[string]any{},
	}, params)

	if len(out.Orders) != 1 {
		t.Fatalf("expected one buy order, got %#v", out.Orders)
	}
	order := out.Orders[0]
	if order.Action != "BUY" || order.Engine != "MICRO" || order.LotType != quant.SpotLotTypeFloating {
		t.Fatalf("unexpected order semantics: %#v", order)
	}
	if active, ok := out.RuntimeStateNext["active_breakout"].(bool); !ok || !active {
		t.Fatalf("expected runtime to mark active breakout, got %#v", out.RuntimeStateNext)
	}
}

func TestStepSellsFloatingOnChannelExit(t *testing.T) {
	closes := append(flatCloses(60, 100), 106)
	closes = append(closes, 96)
	price := closes[len(closes)-1]
	params := DefaultParams()
	params.Config.EntryN = 30
	params.Config.ExitN = 12
	params.Config.VolN = 12

	out := Step(quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: dailyTimestamps(len(closes)),
		Portfolio: quant.PortfolioSnapshot{
			FloatBTC: 1,
		},
		RuntimeState: map[string]any{
			"active_breakout":    true,
			"last_target_weight": 0.5,
			"decision_count":     float64(3),
		},
	}, params)

	if len(out.Orders) != 1 {
		t.Fatalf("expected one sell order, got %#v", out.Orders)
	}
	order := out.Orders[0]
	if order.Action != "SELL" || order.Engine != "MICRO" || order.LotType != quant.SpotLotTypeFloating {
		t.Fatalf("unexpected order semantics: %#v", order)
	}
	if order.QtyAsset <= 0 || order.QtyAsset > 1 {
		t.Fatalf("expected bounded sell quantity, got %.8f", order.QtyAsset)
	}
	if order.QtyAsset*price < quant.DefaultMinOrderUSDT {
		t.Fatalf("expected actionable sell notional, got %.2f", order.QtyAsset*price)
	}
	if active, ok := out.RuntimeStateNext["active_breakout"].(bool); !ok || active {
		t.Fatalf("expected runtime to leave breakout state, got %#v", out.RuntimeStateNext)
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
		t.Fatalf("expected runtime state to be preserved, got %#v", out.RuntimeStateNext)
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
	out := make([]int64, n)
	for i := range out {
		out[i] = int64(i+1) * 86_400_000
	}
	return out
}
