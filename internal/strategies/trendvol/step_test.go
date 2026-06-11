package trendvol

import (
	"testing"

	"quantsaas/internal/quant"
)

func TestStepBuysFloatingInUptrend(t *testing.T) {
	closes := geometricCloses(180, 100, 0.006)
	out := Step(quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: dailyTimestamps(len(closes)),
		Portfolio: quant.PortfolioSnapshot{
			USDTBalance: 1000,
		},
		RuntimeState: map[string]any{},
	}, DefaultParams())

	if len(out.Orders) != 1 {
		t.Fatalf("expected one buy order, got %#v", out.Orders)
	}
	order := out.Orders[0]
	if order.Action != "BUY" || order.Engine != "MICRO" || order.LotType != quant.SpotLotTypeFloating {
		t.Fatalf("unexpected order semantics: %#v", order)
	}
	if order.AmountUSDT < quant.DefaultMinOrderUSDT {
		t.Fatalf("expected actionable buy amount, got %.2f", order.AmountUSDT)
	}
	if out.RuntimeStateNext["decision_count"] != 1 {
		t.Fatalf("expected decision_count=1, got %#v", out.RuntimeStateNext["decision_count"])
	}
}

func TestStepSellsFloatingInDowntrend(t *testing.T) {
	closes := geometricCloses(180, 200, -0.004)
	price := closes[len(closes)-1]
	out := Step(quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: dailyTimestamps(len(closes)),
		Portfolio: quant.PortfolioSnapshot{
			FloatBTC: 1,
		},
		RuntimeState: map[string]any{},
	}, DefaultParams())

	if len(out.Orders) != 1 {
		t.Fatalf("expected one sell order, got %#v", out.Orders)
	}
	order := out.Orders[0]
	if order.Action != "SELL" || order.Engine != "MICRO" || order.LotType != quant.SpotLotTypeFloating {
		t.Fatalf("unexpected order semantics: %#v", order)
	}
	if order.QtyAsset <= 0 {
		t.Fatalf("expected positive sell quantity")
	}
	if order.QtyAsset > 1 {
		t.Fatalf("must not sell more than float balance, got %.8f", order.QtyAsset)
	}
	if order.QtyAsset*price < quant.DefaultMinOrderUSDT {
		t.Fatalf("expected actionable sell notional, got %.2f", order.QtyAsset*price)
	}
}

func TestStepSkipsWhenBarsAreInsufficient(t *testing.T) {
	out := Step(quant.StrategyInput{
		Closes:       geometricCloses(20, 100, 0.01),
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

func geometricCloses(n int, start, step float64) []float64 {
	out := make([]float64, n)
	v := start
	for i := range out {
		out[i] = v
		v *= 1 + step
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
