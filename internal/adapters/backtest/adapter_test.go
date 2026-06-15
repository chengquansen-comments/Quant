package backtest

import (
	"context"
	"reflect"
	"testing"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/donchian"
	"quantsaas/internal/strategies/sigbalance"
	"quantsaas/internal/strategies/trendvol"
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
	if len(metrics.EquityTimestamps) != len(metrics.EquityCurve) {
		t.Fatalf("expected timestamp length %d to match strategy curve length %d", len(metrics.EquityTimestamps), len(metrics.EquityCurve))
	}
	if len(metrics.BTCPriceCurve) != len(metrics.EquityCurve) {
		t.Fatalf("expected BTC curve length %d to match strategy curve length %d", len(metrics.BTCPriceCurve), len(metrics.EquityCurve))
	}
	if metrics.BTCPriceCurve[0] != metrics.EquityCurve[0] {
		t.Fatalf("expected BTC curve to start at strategy curve %.4f, got %.4f", metrics.EquityCurve[0], metrics.BTCPriceCurve[0])
	}
	if len(metrics.TotalBudgetCurve) != len(metrics.EquityCurve) {
		t.Fatalf("expected total budget curve length %d to match strategy curve length %d", len(metrics.TotalBudgetCurve), len(metrics.EquityCurve))
	}
	if len(metrics.BTCAllInCurve) != len(metrics.EquityCurve) {
		t.Fatalf("expected BTC all-in curve length %d to match strategy curve length %d", len(metrics.BTCAllInCurve), len(metrics.EquityCurve))
	}
	if metrics.TotalBudgetCurve[0] <= metrics.EquityCurve[0] {
		t.Fatalf("expected total budget curve to include future cash, total=%.4f equity=%.4f", metrics.TotalBudgetCurve[0], metrics.EquityCurve[0])
	}
	if metrics.BTCAllInCurve[0] != metrics.TotalBudgetCurve[0] {
		t.Fatalf("expected BTC all-in curve to start at total budget %.4f, got %.4f", metrics.TotalBudgetCurve[0], metrics.BTCAllInCurve[0])
	}
	if metrics.EquityTimestamps[0] != evalStartMS {
		t.Fatalf("expected first timestamp %d, got %d", evalStartMS, metrics.EquityTimestamps[0])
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

func TestRunSigbalanceBacktestUsesWarmupBeforeEvalStart(t *testing.T) {
	bars := syntheticBars(520)
	params := sigbalance.DefaultParams()
	params.SpawnPoint.Policy.InitialCapitalUSDT = 1500
	params.SpawnPoint.Policy.MonthlyInjectUSDT = 150

	evalStartMS := bars[300].OpenTime
	metrics, err := RunSigbalanceBacktest(context.Background(), bars, evalStartMS, params, 0.000001, 0.000001)
	if err != nil {
		t.Fatalf("backtest run failed: %v", err)
	}

	if len(metrics.EquityTimestamps) == 0 || metrics.EquityTimestamps[0] != evalStartMS {
		t.Fatalf("expected equity curve to start at eval start %d, got %+v", evalStartMS, metrics.EquityTimestamps[:minInt(len(metrics.EquityTimestamps), 3)])
	}
	if len(metrics.CapitalFlows) == 0 || metrics.CapitalFlows[0].TimestampMS != evalStartMS {
		t.Fatalf("expected initial capital flow at eval start %d, got %+v", evalStartMS, metrics.CapitalFlows)
	}
	if len(metrics.RebalanceEvents) == 0 || metrics.RebalanceEvents[0].TimestampMS != evalStartMS {
		t.Fatalf("expected warmup to allow first rebalance at eval start %d, got %+v", evalStartMS, metrics.RebalanceEvents)
	}
}

func TestRunTrendvolBacktestPopulatesMetrics(t *testing.T) {
	bars := syntheticBars(420)
	params := trendvol.DefaultParams()
	params.SpawnPoint.Policy.InitialCapitalUSDT = 1500
	params.SpawnPoint.Policy.MonthlyInjectUSDT = 150

	evalStartMS := bars[90].OpenTime
	metrics, err := RunTrendvolBacktest(context.Background(), bars, evalStartMS, params, 0.000001, 0.000001)
	if err != nil {
		t.Fatalf("backtest run failed: %v", err)
	}

	if metrics.FinalEquity <= 0 {
		t.Fatalf("expected final equity to be populated, got %.4f", metrics.FinalEquity)
	}
	if len(metrics.EquityCurve) == 0 || len(metrics.DCABaseline.EquityCurve) != len(metrics.EquityCurve) {
		t.Fatalf("expected strategy and DCA curves to be populated, strategy=%d dca=%d", len(metrics.EquityCurve), len(metrics.DCABaseline.EquityCurve))
	}
	if len(metrics.EquityTimestamps) != len(metrics.EquityCurve) {
		t.Fatalf("expected timestamp length %d to match strategy curve length %d", len(metrics.EquityTimestamps), len(metrics.EquityCurve))
	}
	if len(metrics.BTCPriceCurve) != len(metrics.EquityCurve) {
		t.Fatalf("expected BTC curve length %d to match strategy curve length %d", len(metrics.BTCPriceCurve), len(metrics.EquityCurve))
	}
	if len(metrics.TotalBudgetCurve) != len(metrics.EquityCurve) || len(metrics.BTCAllInCurve) != len(metrics.EquityCurve) {
		t.Fatalf("expected total budget curves to match strategy curve length, total=%d btcAllIn=%d strategy=%d", len(metrics.TotalBudgetCurve), len(metrics.BTCAllInCurve), len(metrics.EquityCurve))
	}
	if metrics.DecisionCount != len(metrics.EquityCurve) {
		t.Fatalf("expected one decision per evaluation bar, decisions=%d curve=%d", metrics.DecisionCount, len(metrics.EquityCurve))
	}
	if metrics.MonthCount == 0 || len(metrics.MonthlyReturns) != metrics.MonthCount {
		t.Fatalf("expected monthly returns to be populated, count=%d len=%d", metrics.MonthCount, len(metrics.MonthlyReturns))
	}
	if len(metrics.RebalanceEvents) == 0 {
		t.Fatalf("expected rebalance events to explain strategy adjustments")
	}
	firstEvent := metrics.RebalanceEvents[0]
	if firstEvent.TimestampMS <= 0 || firstEvent.Price <= 0 || len(firstEvent.Orders) == 0 {
		t.Fatalf("expected rebalance event with timestamp, price and orders, got %+v", firstEvent)
	}
	if firstEvent.Diagnostics["target_weight"] == nil {
		t.Fatalf("expected rebalance diagnostics to include target weight, got %+v", firstEvent.Diagnostics)
	}
}

func TestRunSpotBacktestExecutionLagExecutesNextBar(t *testing.T) {
	bars := syntheticBars(12)
	evalStartMS := bars[3].OpenTime
	spawn := quant.SpawnPoint{
		Policy: quant.CapitalPolicy{InitialCapitalUSDT: 1000},
		Risk:   quant.RiskBounds{MinOrderUSDT: 1},
	}
	step := func(input quant.StrategyInput) quant.StrategyOutput {
		if input.NowMS != evalStartMS {
			return quant.StrategyOutput{RuntimeStateNext: input.RuntimeState}
		}
		return quant.StrategyOutput{
			Orders: []quant.TradeIntent{{
				Engine:     "MICRO",
				Action:     "BUY",
				LotType:    quant.SpotLotTypeFloating,
				AmountUSDT: 100,
				Reason:     "test_signal",
			}},
			RuntimeStateNext: input.RuntimeState,
			Diagnostics: map[string]any{
				"action":          "test_signal",
				"target_position": 0.10,
			},
		}
	}

	metrics, err := runSpotBacktestPrepared(context.Background(), preparedFromBars(bars, evalStartMS), spawn, step, 0.000001, 0.000001, backtestOptions{
		captureRebalanceEvents: true,
		executionLagBars:       1,
	})
	if err != nil {
		t.Fatalf("backtest run failed: %v", err)
	}

	if len(metrics.RebalanceEvents) != 1 {
		t.Fatalf("expected one delayed rebalance event, got %+v", metrics.RebalanceEvents)
	}
	event := metrics.RebalanceEvents[0]
	if event.TimestampMS != bars[4].OpenTime {
		t.Fatalf("rebalance timestamp = %d, want next bar %d", event.TimestampMS, bars[4].OpenTime)
	}
	if event.Diagnostics["signal_timestamp_ms"] != evalStartMS {
		t.Fatalf("signal timestamp = %v, want %d", event.Diagnostics["signal_timestamp_ms"], evalStartMS)
	}
	if len(metrics.PositionCurve) < 2 || metrics.PositionCurve[0] != 0 || metrics.PositionCurve[1] <= 0 {
		t.Fatalf("expected first eval bar uninvested and next bar invested, position_curve=%+v", metrics.PositionCurve[:minInt(len(metrics.PositionCurve), 3)])
	}
}

func TestRunDonchianBacktestPopulatesMetrics(t *testing.T) {
	bars := syntheticBars(420)
	params := donchian.DefaultParams()
	params.SpawnPoint.Policy.InitialCapitalUSDT = 1500
	params.SpawnPoint.Policy.MonthlyInjectUSDT = 150

	evalStartMS := bars[90].OpenTime
	metrics, err := RunDonchianBacktest(context.Background(), bars, evalStartMS, params, 0.000001, 0.000001)
	if err != nil {
		t.Fatalf("backtest run failed: %v", err)
	}

	if metrics.FinalEquity <= 0 {
		t.Fatalf("expected final equity to be populated, got %.4f", metrics.FinalEquity)
	}
	if len(metrics.EquityCurve) == 0 || len(metrics.DCABaseline.EquityCurve) != len(metrics.EquityCurve) {
		t.Fatalf("expected strategy and DCA curves to be populated, strategy=%d dca=%d", len(metrics.EquityCurve), len(metrics.DCABaseline.EquityCurve))
	}
	if len(metrics.EquityTimestamps) != len(metrics.EquityCurve) {
		t.Fatalf("expected timestamp length %d to match strategy curve length %d", len(metrics.EquityTimestamps), len(metrics.EquityCurve))
	}
	if metrics.DecisionCount != len(metrics.EquityCurve) {
		t.Fatalf("expected one decision per evaluation bar, decisions=%d curve=%d", metrics.DecisionCount, len(metrics.EquityCurve))
	}
	if metrics.MonthCount == 0 || len(metrics.MonthlyReturns) != metrics.MonthCount {
		t.Fatalf("expected monthly returns to be populated, count=%d len=%d", metrics.MonthCount, len(metrics.MonthlyReturns))
	}
	if len(metrics.CapitalFlows) < 2 {
		t.Fatalf("expected initial and incremental capital flows, got %+v", metrics.CapitalFlows)
	}
	if metrics.CapitalFlows[0].Kind != "initial" || metrics.CapitalFlows[0].Amount != params.SpawnPoint.Policy.InitialCapitalUSDT {
		t.Fatalf("expected initial capital flow, got %+v", metrics.CapitalFlows[0])
	}
	lastFlow := metrics.CapitalFlows[len(metrics.CapitalFlows)-1]
	if lastFlow.Kind != "monthly_inject" || lastFlow.TotalInjected != metrics.TotalInjected {
		t.Fatalf("expected last flow to carry cumulative injected capital %.2f, got %+v", metrics.TotalInjected, lastFlow)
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

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}
