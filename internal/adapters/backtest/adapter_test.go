package backtest

import (
	"context"
	"reflect"
	"testing"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/sigbalance"
)

func TestRunSigbalanceBacktestDeterministic(t *testing.T) {
	bars := syntheticBars(420)
	params := sigbalance.DefaultParams()
	params.SpawnPoint.Policy.InitialCapitalUSDT = 1500
	params.SpawnPoint.Policy.MonthlyInjectUSDT = 150
	params.SpawnPoint.Policy.ColdSealedBTC = 0.125

	evalStartMS := bars[90].OpenTime

	first, err := RunSigbalanceBacktest(context.Background(), bars, evalStartMS, params, 0.000001, 0.000001)
	if err != nil {
		t.Fatalf("first backtest run failed: %v", err)
	}

	second, err := RunSigbalanceBacktest(context.Background(), bars, evalStartMS, params, 0.000001, 0.000001)
	if err != nil {
		t.Fatalf("second backtest run failed: %v", err)
	}

	if !reflect.DeepEqual(first, second) {
		t.Fatalf("expected deterministic backtest results, first=%+v second=%+v", first, second)
	}
}

func TestRunSigbalanceBacktestMonthlyMetrics(t *testing.T) {
	bars := syntheticBars(420)
	params := sigbalance.DefaultParams()
	params.SpawnPoint.Policy.InitialCapitalUSDT = 1500
	params.SpawnPoint.Policy.MonthlyInjectUSDT = 150

	evalStartMS := bars[90].OpenTime
	metrics, err := RunSigbalanceBacktest(context.Background(), bars, evalStartMS, params, 0.000001, 0.000001)
	if err != nil {
		t.Fatalf("backtest run failed: %v", err)
	}

	if metrics.MonthlyTargetROI != monthlyTargetROI {
		t.Fatalf("expected monthly target %.2f, got %.2f", monthlyTargetROI, metrics.MonthlyTargetROI)
	}
	if metrics.DCABaseline.FinalEquity <= 0 {
		t.Fatalf("expected DCA baseline to be populated, got %+v", metrics.DCABaseline)
	}
	if len(metrics.DCABaseline.EquityCurve) != len(metrics.EquityCurve) {
		t.Fatalf("expected DCA curve length %d to match strategy curve length %d", len(metrics.DCABaseline.EquityCurve), len(metrics.EquityCurve))
	}
	if metrics.MonthCount == 0 || len(metrics.MonthlyReturns) != metrics.MonthCount {
		t.Fatalf("expected monthly returns to be populated, count=%d len=%d", metrics.MonthCount, len(metrics.MonthlyReturns))
	}
	if metrics.MonthlyTargetHitRate < 0 || metrics.MonthlyTargetHitRate > 1 {
		t.Fatalf("expected hit rate in [0,1], got %.4f", metrics.MonthlyTargetHitRate)
	}
	if metrics.BestMonthlyROI < metrics.WorstMonthlyROI {
		t.Fatalf("expected best monthly ROI >= worst monthly ROI, best=%.4f worst=%.4f", metrics.BestMonthlyROI, metrics.WorstMonthlyROI)
	}

	hasInjectionMonth := false
	for _, item := range metrics.MonthlyReturns {
		if item.CashFlow > 0 {
			hasInjectionMonth = true
			break
		}
	}
	if !hasInjectionMonth {
		t.Fatalf("expected at least one monthly return to include injected cash")
	}
}

func syntheticBars(count int) []quant.Bar {
	start := time.Date(2020, 1, 1, 0, 0, 0, 0, time.UTC)
	bars := make([]quant.Bar, 0, count)

	price := 100.0
	for i := 0; i < count; i++ {
		cycle := float64((i % 17) - 8)
		drift := 0.35
		price += drift + cycle*0.08
		if price < 20 {
			price = 20
		}

		openTime := start.AddDate(0, 0, i).UnixMilli()
		bars = append(bars, quant.Bar{
			OpenTime: openTime,
			Open:     price - 0.9,
			High:     price + 1.8,
			Low:      price - 1.6,
			Close:    price,
			Volume:   1000 + float64(i%23)*15,
		})
	}

	return bars
}
