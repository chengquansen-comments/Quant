package backtest

import (
	"context"
	"testing"
	"time"

	"quantsaas/internal/strategies/hkipo"
)

func TestRunHKIPOBacktestSettlesSubscribedIPO(t *testing.T) {
	metrics, err := RunHKIPOBacktest(context.Background(), []HKIPOBatch{{
		DecisionMS: msDate(2024, time.January, 8),
		Events: []HKIPOEvent{{
			Candidate:            attractiveHKIPOCandidate("9999"),
			ActualAllocationRate: 0.40,
			ActualExitReturnPct:  0.25,
			ActualCostPct:        0,
		}},
	}}, 200_000, hkipo.DefaultParams())
	if err != nil {
		t.Fatalf("backtest failed: %v", err)
	}

	if metrics.SubscribeCount != 1 {
		t.Fatalf("expected one subscription, got %d", metrics.SubscribeCount)
	}
	if metrics.SkipCount != 0 {
		t.Fatalf("expected no skips, got %d", metrics.SkipCount)
	}
	if metrics.FinalCashHKD <= metrics.StartingCashHKD {
		t.Fatalf("expected profitable final cash, metrics=%+v", metrics)
	}
	if len(metrics.Trades) != 1 {
		t.Fatalf("expected one trade outcome, got %d", len(metrics.Trades))
	}
	if metrics.Trades[0].RealizedPnLHKD <= 0 {
		t.Fatalf("expected positive realized pnl, trade=%+v", metrics.Trades[0])
	}
}

func TestRunHKIPOBacktestBaselineSubscribesWeakIPO(t *testing.T) {
	metrics, err := RunHKIPOBacktest(context.Background(), []HKIPOBatch{{
		DecisionMS: msDate(2024, time.February, 12),
		Events: []HKIPOEvent{{
			Candidate:            weakHKIPOCandidate("8888"),
			ActualAllocationRate: 1,
			ActualExitReturnPct:  -0.30,
			ActualCostPct:        0.003,
		}},
	}}, 150_000, hkipo.DefaultParams())
	if err != nil {
		t.Fatalf("backtest failed: %v", err)
	}

	if metrics.SubscribeCount != 1 {
		t.Fatalf("expected baseline subscription, got %d", metrics.SubscribeCount)
	}
	if metrics.SkipCount != 0 {
		t.Fatalf("expected no skips, got %d", metrics.SkipCount)
	}
	if metrics.FinalCashHKD >= 150_000 {
		t.Fatalf("expected weak IPO loss to settle, got %.2f", metrics.FinalCashHKD)
	}
}

func TestRunHKIPOBacktestIsDeterministic(t *testing.T) {
	batches := []HKIPOBatch{
		{
			DecisionMS: msDate(2024, time.March, 1),
			Events: []HKIPOEvent{{
				Candidate:            attractiveHKIPOCandidate("9999"),
				ActualAllocationRate: 0.30,
				ActualExitReturnPct:  0.18,
				ActualCostPct:        0.001,
			}},
		},
		{
			DecisionMS: msDate(2024, time.April, 1),
			Events: []HKIPOEvent{{
				Candidate:            weakHKIPOCandidate("8888"),
				ActualAllocationRate: 1,
				ActualExitReturnPct:  -0.20,
				ActualCostPct:        0.001,
			}},
		},
	}

	first, err := RunHKIPOBacktest(context.Background(), batches, 250_000, hkipo.DefaultParams())
	if err != nil {
		t.Fatalf("first backtest failed: %v", err)
	}
	second, err := RunHKIPOBacktest(context.Background(), batches, 250_000, hkipo.DefaultParams())
	if err != nil {
		t.Fatalf("second backtest failed: %v", err)
	}

	if first.FinalCashHKD != second.FinalCashHKD ||
		first.SubscribeCount != second.SubscribeCount ||
		first.SkipCount != second.SkipCount ||
		len(first.Trades) != len(second.Trades) {
		t.Fatalf("expected deterministic metrics, first=%+v second=%+v", first, second)
	}
}

func TestRunHKIPOBacktestAllocatesConcurrentCashReserve(t *testing.T) {
	params := hkipo.DefaultParams()
	params.Config.MaxCashPctPerIPO = 1
	params.Config.MaxApplicationLots = 100

	metrics, err := RunHKIPOBacktest(context.Background(), []HKIPOBatch{{
		DecisionMS: msDate(2024, time.May, 8),
		Events: []HKIPOEvent{
			{
				Candidate:            attractiveHKIPOCandidate("9999"),
				ActualAllocationRate: 0.10,
				ActualExitReturnPct:  0.10,
				ActualCostPct:        0.001,
			},
			{
				Candidate:            attractiveHKIPOCandidate("9988"),
				ActualAllocationRate: 0.10,
				ActualExitReturnPct:  0.10,
				ActualCostPct:        0.001,
			},
		},
	}}, 10_000, params)
	if err != nil {
		t.Fatalf("backtest failed: %v", err)
	}

	if metrics.SubscribeCount != 2 {
		t.Fatalf("expected baseline to fund both concurrent subscriptions, got metrics=%+v", metrics)
	}
	if metrics.TotalApplicationHKD > 99_000 {
		t.Fatalf("expected total application to respect 10x cash reserve, got %.2f", metrics.TotalApplicationHKD)
	}
}

func TestRunHKIPOBacktestFundingWindowMergesAdjacentDeadlines(t *testing.T) {
	params := hkipo.DefaultParams()
	params.Config.ModelKind = hkipo.ModelKindRidgeV1
	params.Config.ApplicationPolicy = hkipo.ApplicationPolicyEVFilter
	params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	params.Config.FundingWindowMaxGapDays = 1
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.MaxCashPctPerIPO = 1
	params.Config.FixedApplicationFee = 0
	params.Config.TailRiskPenalty = 0
	params.Config.LiquidityPenaltyPct = 0
	params.Config.ReturnFeatureNames = []string{"intercept", "sponsor_score"}
	params.Config.ReturnCoefficients = []float64{0.12, 0.08}

	base := msDate(2024, time.May, 20)
	metrics, err := RunHKIPOBacktest(context.Background(), []HKIPOBatch{
		{
			DecisionMS: base,
			Events: []HKIPOEvent{{
				Candidate:            fundingWindowBacktestCandidate("left", 0.75),
				ActualAllocationRate: 0.10,
			}},
		},
		{
			DecisionMS: base + hkipoBacktestDayMS,
			Events: []HKIPOEvent{{
				Candidate:            fundingWindowBacktestCandidate("bridge", 1.00),
				ActualAllocationRate: 0.10,
			}},
		},
		{
			DecisionMS: base + 2*hkipoBacktestDayMS,
			Events: []HKIPOEvent{{
				Candidate:            fundingWindowBacktestCandidate("right", 0.75),
				ActualAllocationRate: 0.10,
			}},
		},
	}, 100_000, params)
	if err != nil {
		t.Fatalf("backtest failed: %v", err)
	}

	if metrics.SubscribeCount != 2 {
		t.Fatalf("expected funding-window backtest to subscribe two non-overlapping sides, got %+v", metrics)
	}
	selected := map[string]bool{}
	for _, trade := range metrics.Trades {
		if trade.Action == hkipo.ActionSubscribe {
			selected[trade.StockCode] = true
		}
	}
	if !selected["left"] || !selected["right"] || selected["bridge"] {
		t.Fatalf("expected left/right selected and bridge skipped, trades=%+v", metrics.Trades)
	}
	if metrics.FinalCashHKD != metrics.StartingCashHKD {
		t.Fatalf("expected zero-return funding-window settlements to release principal, got %+v", metrics)
	}
}

func TestRunHKIPOBacktestCashModeWaivesFixedFee(t *testing.T) {
	params := hkipo.DefaultParams()
	params.Config.FinancingLeverage = 1
	params.Config.MaxCashPctPerIPO = 1
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.LiquidityPenaltyPct = 0

	candidate := attractiveHKIPOCandidate("9999")
	candidate.FinancingAPR = 0
	candidate.FeePct = 0
	candidate.FXCostPct = 0

	metrics, err := RunHKIPOBacktest(context.Background(), []HKIPOBatch{{
		DecisionMS: msDate(2024, time.June, 12),
		Events: []HKIPOEvent{{
			Candidate:            candidate,
			ActualAllocationRate: 0.10,
			ActualExitReturnPct:  0,
		}},
	}}, 100_000, params)
	if err != nil {
		t.Fatalf("backtest failed: %v", err)
	}

	if metrics.SubscribeCount != 1 {
		t.Fatalf("expected one cash-only subscription, got metrics=%+v", metrics)
	}
	if metrics.TotalCostHKD != 0 {
		t.Fatalf("expected cash-only fixed fee to be waived, got total cost %.2f", metrics.TotalCostHKD)
	}
}

func TestRunHKIPOBacktestFallbackCostExcludesModelPenalties(t *testing.T) {
	params := hkipo.DefaultParams()
	params.Config.MaxCashPctPerIPO = 1
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.ApplicationPolicy = hkipo.ApplicationPolicyAll
	params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	params.Config.LiquidityPenaltyPct = 0.50
	params.Config.TailRiskPenalty = 0.90

	candidate := attractiveHKIPOCandidate("9999")
	candidate.FeePct = 0
	candidate.FXCostPct = 0

	metrics, err := RunHKIPOBacktest(context.Background(), []HKIPOBatch{{
		DecisionMS: msDate(2024, time.June, 20),
		Events: []HKIPOEvent{{
			Candidate:            candidate,
			ActualAllocationRate: 0.10,
			ActualExitReturnPct:  0,
		}},
	}}, 100_000, params)
	if err != nil {
		t.Fatalf("backtest failed: %v", err)
	}

	if metrics.SubscribeCount != 1 {
		t.Fatalf("expected one subscription, got metrics=%+v", metrics)
	}
	if metrics.TotalCostHKD != params.Config.FixedApplicationFee {
		t.Fatalf("expected fallback settlement cost to exclude liquidity/tail penalties, got %.2f", metrics.TotalCostHKD)
	}
}

func TestRunHKIPOBacktestUsesOfficialLadderAllocationRateForSettlement(t *testing.T) {
	params := hkipo.DefaultParams()
	params.Config.MaxCashPctPerIPO = 1
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.ApplicationPolicy = hkipo.ApplicationPolicyAll
	params.Config.ExecutionMode = hkipo.ExecutionModeFinancing

	candidate := attractiveHKIPOCandidate("9999")
	candidate.ApplicationLotTiers = []int{10}
	candidate.FeePct = 0
	candidate.FXCostPct = 0

	metrics, err := RunHKIPOBacktest(context.Background(), []HKIPOBatch{{
		DecisionMS: msDate(2024, time.June, 21),
		Events: []HKIPOEvent{{
			Candidate:                   candidate,
			ActualAllocationRatesByLots: map[int]float64{10: 0.50},
			ActualExitReturnPct:         0.10,
		}},
	}}, 100_000, params)
	if err != nil {
		t.Fatalf("backtest failed: %v", err)
	}

	if len(metrics.Trades) != 1 {
		t.Fatalf("expected one trade, got %+v", metrics)
	}
	trade := metrics.Trades[0]
	if trade.ActualAllocationSource != "official_allotment_ladder" {
		t.Fatalf("expected official settlement allocation source, got %+v", trade)
	}
	if trade.ActualAllocationRate != 0.50 || trade.AllocatedHKD != 10_000 {
		t.Fatalf("expected chosen 10-lot official allocation for settlement, got %+v", trade)
	}
}

func TestRunHKIPOBacktestUsesModelAllocationRateWhenActualAllocationIsMissing(t *testing.T) {
	params := hkipo.DefaultParams()
	params.Config.MaxCashPctPerIPO = 1
	params.Config.ApplicationPolicy = hkipo.ApplicationPolicyAll
	params.Config.ExecutionMode = hkipo.ExecutionModeFinancing

	candidate := attractiveHKIPOCandidate("9999")
	candidate.FeePct = 0
	candidate.FXCostPct = 0

	metrics, err := RunHKIPOBacktest(context.Background(), []HKIPOBatch{{
		DecisionMS: msDate(2024, time.June, 22),
		Events: []HKIPOEvent{{
			Candidate:           candidate,
			ActualExitReturnPct: 1.00,
		}},
	}}, 100_000, params)
	if err != nil {
		t.Fatalf("backtest failed: %v", err)
	}

	if metrics.SubscribeCount != 1 || metrics.SettledCount != 0 || metrics.MissingActualCount != 1 {
		t.Fatalf("expected subscribed trade with estimated allocation fallback, got %+v", metrics)
	}
	if metrics.NetProfitHKD <= 0 || metrics.TotalAllocatedHKD <= 0 {
		t.Fatalf("missing actual allocation should be supplemented by model allocation for PnL, got %+v", metrics)
	}
	trade := metrics.Trades[0]
	if !trade.Settled || trade.ActualAllocationSource != "model_estimated_allocation_rate" {
		t.Fatalf("expected model allocation fallback source, got %+v", trade)
	}
	if trade.ActualAllocationRate <= 0 || trade.AllocatedHKD <= 0 || trade.RealizedPnLHKD <= 0 {
		t.Fatalf("missing actual allocation must use model rate to supplement settlement, got %+v", trade)
	}
}

func TestRunHKIPOBacktestMixedCashExecutionWaivesFixedFee(t *testing.T) {
	params := hkipo.DefaultParams()
	params.Config.MaxCashPctPerIPO = 1
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.LiquidityPenaltyPct = 0

	candidate := hkipo.CandidateSnapshot{
		StockCode:           "0901",
		Stage:               hkipo.StagePreSubscription,
		OfferPriceHKD:       32.8,
		BoardLotSize:        100,
		DaysLocked:          7,
		ApplicationLotTiers: []int{1, 10},
		OneLotSuccessRate:   0.10,
		FinancingAPR:        0,
		FeePct:              0,
		FXCostPct:           0,
	}

	metrics, err := RunHKIPOBacktest(context.Background(), []HKIPOBatch{{
		DecisionMS: msDate(2024, time.July, 12),
		Events: []HKIPOEvent{{
			Candidate:            candidate,
			ActualAllocationRate: 0.10,
			ActualExitReturnPct:  0,
		}},
	}}, 4_000, params)
	if err != nil {
		t.Fatalf("backtest failed: %v", err)
	}

	if metrics.SubscribeCount != 1 {
		t.Fatalf("expected one mixed-mode subscription, got metrics=%+v", metrics)
	}
	trade := metrics.Trades[0]
	if trade.ExecutionMode != hkipo.ExecutionModeCash {
		t.Fatalf("expected cash execution in backtest, got %+v", trade)
	}
	if metrics.TotalCostHKD != 0 {
		t.Fatalf("expected cash execution to waive financing fixed fee, got total cost %.2f", metrics.TotalCostHKD)
	}
}

func attractiveHKIPOCandidate(code string) hkipo.CandidateSnapshot {
	return hkipo.CandidateSnapshot{
		StockCode:                         code,
		Stage:                             hkipo.StagePreSubscription,
		OfferPriceHKD:                     20,
		BoardLotSize:                      100,
		DaysLocked:                        6,
		PublicOfferPct:                    0.10,
		RevenueGrowth:                     0.65,
		GrossMargin:                       0.58,
		NetMargin:                         0.22,
		OperatingCashFlowMargin:           0.20,
		SponsorScore:                      0.85,
		UnderwriterScore:                  0.80,
		CornerstonePct:                    0.35,
		HSI20DLogReturn:                   0.04,
		HSTECH20DLogReturn:                0.10,
		Sector20DLogReturn:                0.12,
		MarketVolatility21D:               0.015,
		RecentIPOAvgReturn:                0.16,
		RecentIPOWinRate:                  0.75,
		RecentIPOBreakRate:                0.12,
		MarginSubscriptionMultiple:        80,
		PublicSubscriptionMultiple:        120,
		InternationalSubscriptionMultiple: 12,
		OneLotSuccessRate:                 0.35,
		FinancingAPR:                      0.04,
		FeePct:                            0.0005,
	}
}

func weakHKIPOCandidate(code string) hkipo.CandidateSnapshot {
	return hkipo.CandidateSnapshot{
		StockCode:                  code,
		Stage:                      hkipo.StagePreSubscription,
		OfferPriceHKD:              50,
		BoardLotSize:               100,
		DaysLocked:                 7,
		PriceToSales:               40,
		RevenueGrowth:              -0.10,
		GrossMargin:                0.12,
		NetMargin:                  -0.15,
		SponsorScore:               0.25,
		UnderwriterScore:           0.30,
		HSI20DLogReturn:            -0.08,
		HSTECH20DLogReturn:         -0.12,
		Sector20DLogReturn:         -0.15,
		MarketVolatility21D:        0.06,
		RecentIPOAvgReturn:         -0.10,
		RecentIPOWinRate:           0.25,
		RecentIPOBreakRate:         0.70,
		PublicSubscriptionMultiple: 3,
		OneLotSuccessRate:          0.80,
		FinancingAPR:               0.12,
		FeePct:                     0.001,
	}
}

func fundingWindowBacktestCandidate(code string, sponsorScore float64) hkipo.CandidateSnapshot {
	return hkipo.CandidateSnapshot{
		StockCode:                  code,
		Stage:                      hkipo.StagePreSubscription,
		OfferPriceHKD:              10,
		BoardLotSize:               100,
		DaysLocked:                 1,
		ApplicationLotTiers:        []int{700},
		PublicOfferPct:             0.10,
		PublicSubscriptionMultiple: 1,
		SponsorScore:               sponsorScore,
		RecentIPOAvgReturn:         0.20,
		RecentIPOWinRate:           0.75,
		RecentIPOBreakRate:         0.10,
	}
}

func msDate(year int, month time.Month, day int) int64 {
	return time.Date(year, month, day, 0, 0, 0, 0, time.UTC).UnixMilli()
}
