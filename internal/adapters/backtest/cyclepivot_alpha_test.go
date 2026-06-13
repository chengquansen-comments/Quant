package backtest

import (
	"context"
	"testing"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivot"
	"quantsaas/internal/strategies/cyclepivotalpha"
)

func TestCyclePivotAlphaOutperformsOriginalROIInBottomReversal(t *testing.T) {
	bars := bottomReversalCyclePivotBars(520)
	evalStartMS := bars[220].OpenTime

	original, err := RunCyclePivotBacktest(context.Background(), bars, evalStartMS, cyclepivot.DefaultParams(), 0.000001, 0.000001)
	if err != nil {
		t.Fatalf("RunCyclePivotBacktest: %v", err)
	}
	alpha, err := RunCyclePivotAlphaBacktest(context.Background(), bars, evalStartMS, cyclepivotalpha.DefaultParams(), 0.000001, 0.000001)
	if err != nil {
		t.Fatalf("RunCyclePivotAlphaBacktest: %v", err)
	}

	if alpha.ROI <= original.ROI {
		t.Fatalf("expected alpha ROI to beat original in bottom reversal, alpha=%.6f original=%.6f", alpha.ROI, original.ROI)
	}
}

func bottomReversalCyclePivotBars(count int) []quant.Bar {
	start := time.Date(2015, time.January, 14, 0, 0, 0, 0, time.UTC)
	price := 100.0
	bars := make([]quant.Bar, 0, count)
	for i := 0; i < count; i++ {
		switch {
		case i < 190:
			price *= 0.997
		case i < 235:
			price *= 1.009
		default:
			price *= 1.002
		}
		openTime := start.AddDate(0, 0, i).UnixMilli()
		bars = append(bars, quant.Bar{
			OpenTime: openTime,
			Open:     price,
			High:     price * 1.01,
			Low:      price * 0.99,
			Close:    price,
			Volume:   100,
		})
	}
	return bars
}
