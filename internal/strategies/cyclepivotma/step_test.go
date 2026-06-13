package cyclepivotma

import (
	"testing"
	"time"

	"quantsaas/internal/quant"
)

func TestStepEmitsMovingAverageWeaknessDiagnostics(t *testing.T) {
	config := DefaultConfig()
	now := time.UnixMilli(config.CycleAnchorBottomMS).AddDate(0, 0, config.TopCenterDay)
	closes, timestamps := maBreakdownSeries(now.AddDate(0, 0, -1504))
	input := quant.StrategyInput{
		NowMS:      now.UnixMilli(),
		Closes:     closes,
		Timestamps: timestamps,
		Portfolio: quant.PortfolioSnapshot{
			FloatBTC: 1,
		},
	}

	output := Step(input, DefaultParams())
	if got, ok := output.Diagnostics["ma_float_weakness"].(bool); !ok || !got {
		t.Fatalf("expected ma_float_weakness diagnostic, got %#v", output.Diagnostics["ma_float_weakness"])
	}
	if got, ok := output.Diagnostics["ma_major_break"].(bool); !ok || !got {
		t.Fatalf("expected ma_major_break diagnostic, got %#v", output.Diagnostics["ma_major_break"])
	}
	if got, ok := output.Diagnostics["top_escape_signal"].(bool); !ok || !got {
		t.Fatalf("expected top_escape_signal diagnostic, got %#v", output.Diagnostics["top_escape_signal"])
	}
	if len(output.Orders) == 0 || output.Orders[0].Action != "SELL" {
		t.Fatalf("expected MA weakness to produce a sell rebalance, got %#v", output.Orders)
	}
}

func maBreakdownSeries(start time.Time) ([]float64, []int64) {
	const count = 1505
	closes := make([]float64, 0, count)
	timestamps := make([]int64, 0, count)
	for i := 0; i < count; i++ {
		price := 100.0
		if i >= 1305 {
			price = 200.0 - float64(i-1305)*0.75
		}
		closes = append(closes, price)
		timestamps = append(timestamps, start.AddDate(0, 0, i).UnixMilli())
	}
	return closes, timestamps
}
