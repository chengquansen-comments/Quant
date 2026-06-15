package main

import (
	"context"
	"testing"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivot"
)

func TestEvaluateMultiStartSkipsUnavailableStartsAndSummarizes(t *testing.T) {
	bars := testBarsFrom(time.Date(2020, 1, 1, 0, 0, 0, 0, time.UTC), 1000)
	presets := presetsWithResearchModes(cyclepivot.ATHModeHigh, cyclepivot.DrawdownModeHighToClose)

	report, err := evaluateMultiStart(context.Background(), bars, presets)
	if err != nil {
		t.Fatalf("evaluateMultiStart failed: %v", err)
	}
	if len(report.Skipped) == 0 {
		t.Fatalf("expected unavailable starts to be skipped")
	}
	if len(report.Rows) == 0 {
		t.Fatalf("expected at least one evaluated multi-start row")
	}
	if len(report.MultiStartRankTable) == 0 {
		t.Fatalf("expected multi-start rank table")
	}
	if report.BestMultiStartCandidate == "" {
		t.Fatalf("expected best multi-start candidate to be populated")
	}
	for _, row := range report.MultiStartRankTable {
		if row.Name == "" || row.EvaluationCount == 0 {
			t.Fatalf("summary row missing fields: %+v", row)
		}
	}
}

func testBarsFrom(start time.Time, count int) []quant.Bar {
	bars := make([]quant.Bar, 0, count)
	price := 100.0
	for i := 0; i < count; i++ {
		price *= 1 + 0.001 + 0.01*float64((i%11)-5)/100
		if price <= 1 {
			price = 1
		}
		bars = append(bars, quant.Bar{
			OpenTime: start.AddDate(0, 0, i).UnixMilli(),
			Open:     price * 0.99,
			High:     price * 1.03,
			Low:      price * 0.97,
			Close:    price,
		})
	}
	return bars
}
