package hkipo

import (
	"math"
	"reflect"
	"testing"
)

func TestStepSubscribesPositiveExpectedValueIPO(t *testing.T) {
	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 200_000,
		Candidates: []CandidateSnapshot{{
			StockCode:                         "9999",
			Stage:                             StagePreSubscription,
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
		}},
		RuntimeState: map[string]any{"decision_count": 2},
	}, DefaultParams())

	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one subscription decision, got %d", len(output.Subscriptions))
	}
	intent := output.Subscriptions[0]
	if intent.Action != ActionSubscribe {
		t.Fatalf("expected subscribe action, got %s with reason %s and net pct %.6f", intent.Action, intent.Reason, intent.ExpectedNetPct)
	}
	if intent.ApplicationAmountHKD <= 0 {
		t.Fatalf("expected positive application amount")
	}
	if output.RuntimeStateNext["decision_count"] != 3 {
		t.Fatalf("expected decision count to advance, got %#v", output.RuntimeStateNext["decision_count"])
	}
}

func TestStepBaselineSubscribesNegativeExpectedValueIPO(t *testing.T) {
	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 100_000,
		Candidates: []CandidateSnapshot{{
			StockCode:                  "8888",
			Stage:                      StagePreSubscription,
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
		}},
	}, DefaultParams())

	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one subscription decision, got %d", len(output.Subscriptions))
	}
	intent := output.Subscriptions[0]
	if intent.Action != ActionSubscribe {
		t.Fatalf("expected baseline to subscribe all valid IPOs, got %s", intent.Action)
	}
	if intent.ExpectedNetPct >= 0 {
		t.Fatalf("expected negative net pct, got %.6f", intent.ExpectedNetPct)
	}
}

func TestStepReturnsNoSubscriptionsWithoutCash(t *testing.T) {
	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 0,
		Candidates: []CandidateSnapshot{{
			StockCode:     "7777",
			OfferPriceHKD: 10,
			BoardLotSize:  200,
		}},
		RuntimeState: map[string]any{"decision_count": float64(1)},
	}, DefaultParams())

	if len(output.Subscriptions) != 0 {
		t.Fatalf("expected no decisions without cash, got %d", len(output.Subscriptions))
	}
	if output.RuntimeStateNext["decision_count"] != 2 {
		t.Fatalf("expected decision count to still advance for candidate batch")
	}
}

func TestStepSplitsBaseCashReserveAcrossConcurrentIPOs(t *testing.T) {
	params := DefaultParams()
	params.Config.MaxCashPctPerIPO = 1
	params.Config.MaxApplicationLots = 100

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 10_000,
		Candidates: []CandidateSnapshot{
			attractiveCandidate("9999"),
			attractiveCandidate("9988"),
		},
	}, params)

	totalRequired := 0.0
	subscribeCount := 0
	for _, intent := range output.Subscriptions {
		if intent.Action != ActionSubscribe {
			continue
		}
		subscribeCount++
		totalRequired += CashRequiredForApplicationHKD(intent.ApplicationAmountHKD, params)
	}

	if subscribeCount != 2 {
		t.Fatalf("expected baseline to fund both concurrent subscriptions, got %d decisions: %+v", subscribeCount, output.Subscriptions)
	}
	if totalRequired > 10_000.01 {
		t.Fatalf("expected reserved cash to stay within cash budget, required %.2f", totalRequired)
	}
	if output.Subscriptions[0].ApplicationAmountHKD != output.Subscriptions[1].ApplicationAmountHKD {
		t.Fatalf("expected equal base application for concurrent IPOs, decisions=%+v", output.Subscriptions)
	}
}

func TestStepAttachesSameBatchAndIssuanceFeatureMetadata(t *testing.T) {
	params := DefaultParams()
	params.Config.MaxCashPctPerIPO = 1
	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 100_000,
		Candidates: []CandidateSnapshot{
			{
				StockCode:                  "A",
				OfferPriceHKD:              10,
				BoardLotSize:               100,
				OfferSizeHKD:               1_000_000_000,
				PublicOfferPct:             0.10,
				PublicSubscriptionMultiple: 500,
				OneLotSuccessRate:          0.01,
			},
			{
				StockCode:                  "B",
				OfferPriceHKD:              10,
				BoardLotSize:               100,
				OfferSizeHKD:               500_000_000,
				PublicOfferPct:             0.10,
				PublicSubscriptionMultiple: 50,
				OneLotSuccessRate:          0.05,
			},
		},
	}, params)

	if len(output.Subscriptions) != 2 {
		t.Fatalf("expected two decisions, got %d", len(output.Subscriptions))
	}
	for _, intent := range output.Subscriptions {
		if intent.Metadata["same_batch_ipo_count"] != float64(2) {
			t.Fatalf("expected same-batch count metadata, got %+v", intent.Metadata)
		}
		if metadataFloatForTest(intent.Metadata, "estimated_final_public_offer_pct") <= 0 {
			t.Fatalf("expected issuance final public pct metadata, got %+v", intent.Metadata)
		}
	}
}

func TestStepPreservesPrecomputedSameBatchContext(t *testing.T) {
	params := DefaultParams()
	params.Config.MaxCashPctPerIPO = 1
	enriched := EnrichBatchCandidateFeatures([]CandidateSnapshot{
		{
			StockCode:                  "A",
			OfferPriceHKD:              10,
			BoardLotSize:               100,
			OfferSizeHKD:               1_000_000_000,
			PublicOfferPct:             0.10,
			PublicSubscriptionMultiple: 500,
			OneLotSuccessRate:          0.01,
		},
		{
			StockCode:                  "B",
			OfferPriceHKD:              10,
			BoardLotSize:               100,
			OfferSizeHKD:               500_000_000,
			PublicOfferPct:             0.10,
			PublicSubscriptionMultiple: 50,
			OneLotSuccessRate:          0.05,
		},
	})

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 100_000,
		Candidates:       []CandidateSnapshot{enriched[0]},
	}, params)

	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one decision, got %d", len(output.Subscriptions))
	}
	intent := output.Subscriptions[0]
	if intent.Metadata["same_batch_ipo_count"] != float64(2) {
		t.Fatalf("expected precomputed same-batch context to be preserved, got %+v", intent.Metadata)
	}
	if got := metadataFloatForTest(intent.Metadata, "same_batch_public_subscription_relative"); got != 1 {
		t.Fatalf("expected original batch-relative demand to be preserved, got %.4f metadata=%+v", got, intent.Metadata)
	}
}

func TestStepRecomputesPartialPrecomputedSameBatchContext(t *testing.T) {
	params := DefaultParams()
	params.Config.MaxCashPctPerIPO = 1
	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 100_000,
		Candidates: []CandidateSnapshot{
			{
				StockCode:                          "A",
				OfferPriceHKD:                      10,
				BoardLotSize:                       100,
				OfferSizeHKD:                       1_000_000_000,
				PublicOfferPct:                     0.10,
				PublicSubscriptionMultiple:         500,
				OneLotSuccessRate:                  0.01,
				SameBatchIPOCount:                  5,
				SameBatchPublicSubscriptionRankPct: 0.90,
			},
			{
				StockCode:                  "B",
				OfferPriceHKD:              10,
				BoardLotSize:               100,
				OfferSizeHKD:               500_000_000,
				PublicOfferPct:             0.10,
				PublicSubscriptionMultiple: 50,
				OneLotSuccessRate:          0.05,
			},
		},
	}, params)

	if len(output.Subscriptions) != 2 {
		t.Fatalf("expected two decisions, got %d", len(output.Subscriptions))
	}
	for _, intent := range output.Subscriptions {
		if intent.Metadata["same_batch_ipo_count"] != float64(2) {
			t.Fatalf("expected partial precomputed context to be recomputed, got %+v", intent.Metadata)
		}
	}
}

func TestStepDefaultDoesNotCapApplicationByLotCount(t *testing.T) {
	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 1_000_000,
		Candidates: []CandidateSnapshot{{
			StockCode:                  "9999",
			OfferPriceHKD:              20,
			BoardLotSize:               100,
			DaysLocked:                 6,
			PublicOfferPct:             0.10,
			PublicSubscriptionMultiple: 5,
			OneLotSuccessRate:          0.80,
			RecentIPOAvgReturn:         0.40,
			RecentIPOWinRate:           0.80,
			RecentIPOBreakRate:         0.05,
			SponsorScore:               0.90,
			UnderwriterScore:           0.90,
		}},
	}, DefaultParams())

	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one subscription decision, got %d", len(output.Subscriptions))
	}
	intent := output.Subscriptions[0]
	if intent.Action != ActionSubscribe {
		t.Fatalf("expected subscribe action, got %+v", intent)
	}
	if intent.ApplicationAmountHKD <= 1_000_000 {
		t.Fatalf("expected default params to exceed old 1m single-IPO cap, got %.2f", intent.ApplicationAmountHKD)
	}
	if required := CashRequiredForIntentHKD(intent, DefaultParams()); required > 1_000_000.01 {
		t.Fatalf("expected application to respect only total cash leverage, required %.2f", required)
	}
}

func TestStepChoosesCashExecutionWhenFinancingFeeDominates(t *testing.T) {
	params := DefaultParams()
	params.Config.MaxCashPctPerIPO = 1
	params.Config.LiquidityPenaltyPct = 0
	params.Config.TailRiskPenalty = 0

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 4_000,
		Candidates: []CandidateSnapshot{{
			StockCode:           "0901",
			OfferPriceHKD:       32.8,
			BoardLotSize:        100,
			DaysLocked:          7,
			ApplicationLotTiers: []int{1, 10},
			OneLotSuccessRate:   0.10,
			FinancingAPR:        0,
			FeePct:              0,
			FXCostPct:           0,
		}},
	}, params)

	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one subscription decision, got %d", len(output.Subscriptions))
	}
	intent := output.Subscriptions[0]
	if intent.ExecutionMode != ExecutionModeCash {
		t.Fatalf("expected cash execution to avoid financing fixed fee, got %+v", intent)
	}
	if intent.ApplicationAmountHKD != 3_280 {
		t.Fatalf("expected one cash lot, got %.2f", intent.ApplicationAmountHKD)
	}
	if intent.CashRequiredHKD != intent.ApplicationAmountHKD {
		t.Fatalf("expected cash required to equal application amount, got %+v", intent)
	}
}

func TestStepChoosesFinancingExecutionWhenCapitalROIIsHigher(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.TailRiskPenalty = 0
	params.Config.LiquidityPenaltyPct = 0
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[0] = 0.20

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 20_000,
		Candidates: []CandidateSnapshot{{
			StockCode:           "3310",
			OfferPriceHKD:       20,
			BoardLotSize:        100,
			DaysLocked:          7,
			ApplicationLotTiers: []int{1, 10, 90},
			OneLotSuccessRate:   1,
			FinancingAPR:        0,
			FeePct:              0,
			FXCostPct:           0,
		}},
	}, params)

	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one subscription decision, got %d", len(output.Subscriptions))
	}
	intent := output.Subscriptions[0]
	if intent.ExecutionMode != ExecutionModeFinancing {
		t.Fatalf("expected financing execution for positive capital ROI, got %+v", intent)
	}
	if intent.ApplicationAmountHKD != 180_000 {
		t.Fatalf("expected financing to reach 90-lot tier, got %.2f", intent.ApplicationAmountHKD)
	}
	if intent.ExpectedCashROI <= intent.ExpectedNetPct {
		t.Fatalf("expected financing cash ROI to exceed application net pct, got %+v", intent)
	}
}

func TestStepSnapsApplicationToPublishedLotTier(t *testing.T) {
	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 10_000,
		Candidates: []CandidateSnapshot{{
			StockCode:                  "9999",
			OfferPriceHKD:              20,
			BoardLotSize:               100,
			DaysLocked:                 6,
			ApplicationLotTiers:        []int{50, 20, 10, 5, 1},
			OneLotSuccessRate:          0.1,
			RecentIPOAvgReturn:         0.2,
			RecentIPOWinRate:           0.7,
			RecentIPOBreakRate:         0.1,
			PublicOfferPct:             0.1,
			RevenueGrowth:              0.5,
			SponsorScore:               0.8,
			UnderwriterScore:           0.8,
			PublicSubscriptionMultiple: 50,
		}},
	}, DefaultParams())

	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one subscription decision, got %d", len(output.Subscriptions))
	}
	intent := output.Subscriptions[0]
	if intent.ApplicationAmountHKD != 10_000 {
		t.Fatalf("expected mixed execution to snap to the largest cash-feasible tier, got %.2f", intent.ApplicationAmountHKD)
	}
	if intent.Metadata["application_lots"] != 5 {
		t.Fatalf("expected metadata to expose selected lots, got %+v", intent.Metadata)
	}
	if intent.Metadata["has_lot_tiers"] != true {
		t.Fatalf("expected tier metadata, got %+v", intent.Metadata)
	}
}

func TestStepKeepsFinancedApplicationWithinCashLeverageAndPublishedTier(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.ExecutionMode = ExecutionModeFinancing
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.MaxCashPctPerIPO = 1
	params.Config.FinancingLeverage = 10
	params.Config.FixedApplicationFee = 0
	params.Config.TailRiskPenalty = 0
	params.Config.LiquidityPenaltyPct = 0
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[0] = 0.20

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 1_000_000,
		Candidates: []CandidateSnapshot{{
			StockCode:                  "cap10x",
			OfferPriceHKD:              10,
			BoardLotSize:               1000,
			DaysLocked:                 6,
			ApplicationLotTiers:        []int{100, 500, 1000, 1500},
			ApplicationLotTiersSource:  ApplicationLotTiersSourceOfficialAllotment,
			PublicSubscriptionMultiple: 500,
			RecentIPOAvgReturn:         0.20,
			OneLotSuccessRate:          1,
		}},
	}, params)

	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one subscription decision, got %d", len(output.Subscriptions))
	}
	intent := output.Subscriptions[0]
	if intent.ApplicationAmountHKD > 10_000_000 {
		t.Fatalf("application amount must not exceed 10x financed notional, got %.2f", intent.ApplicationAmountHKD)
	}
	if intent.ApplicationAmountHKD != 10_000_000 {
		t.Fatalf("expected optimizer to choose the largest legal published tier within cap, got %.2f", intent.ApplicationAmountHKD)
	}
	if intent.Metadata["application_lots"] != 1000 {
		t.Fatalf("expected selected lots to match published tier, got %+v", intent.Metadata)
	}
}

func TestHAPremiumConstrainsAListedReturnPrediction(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[0] = 0.60
	candidate := CandidateSnapshot{
		StockCode:     "6618",
		OfferPriceHKD: 20,
		BoardLotSize:  100,
		DaysLocked:    7,
	}

	plain := PredictReturnFromCandidateFeatures(candidate, params)
	if plain.ExpectedReturnPct != 0.60 {
		t.Fatalf("expected unconstrained ridge return, got %.4f", plain.ExpectedReturnPct)
	}

	candidate.AShareListed = true
	candidate.AShareCode = "688618"
	candidate.HAPremiumPct = 0.30
	constrained := PredictReturnFromCandidateFeatures(candidate, params)
	if constrained.ExpectedReturnPct > 0.1100001 {
		t.Fatalf("expected H/A premium cap near 11%%, got %.4f", constrained.ExpectedReturnPct)
	}
}

func TestRidgeModelAllocatesCashByExpectedReturn(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.TailRiskPenalty = 0
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[mustFeatureIndex(t, ridgeV1ReturnFeatureNames, "sponsor_score")] = 1
	lowCandidate := rankedAllocationCandidate("low", 50)
	lowCandidate.SponsorScore = 0.10
	highCandidate := rankedAllocationCandidate("high", 50)
	highCandidate.SponsorScore = 1.00

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 120_000,
		Candidates: []CandidateSnapshot{
			lowCandidate,
			highCandidate,
		},
	}, params)

	if len(output.Subscriptions) != 2 {
		t.Fatalf("expected two decisions, got %d", len(output.Subscriptions))
	}
	low := output.Subscriptions[0]
	high := output.Subscriptions[1]
	if high.Action != ActionSubscribe {
		t.Fatalf("expected high-return IPO to subscribe, got %+v", high)
	}
	if low.Action == ActionSubscribe && high.ApplicationAmountHKD <= low.ApplicationAmountHKD {
		t.Fatalf("expected ML allocation to favor higher return, low=%+v high=%+v", low, high)
	}
	if high.Metadata["allocation_mode"] != "knapsack_optimizer" {
		t.Fatalf("expected ML optimizer allocation metadata, got %+v", high.Metadata)
	}
}

func TestRidgeModelOptimizesPublishedLotTiersWithinCashBudget(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.ExecutionMode = ExecutionModeFinancing
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.TailRiskPenalty = 0
	params.Config.LiquidityPenaltyPct = 0
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[0] = 0.12
	params.Config.ReturnCoefficients[mustFeatureIndex(t, ridgeV1ReturnFeatureNames, "sponsor_score")] = 0.08

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 100_000,
		Candidates: []CandidateSnapshot{
			optimizerTierCandidate("steady", 0.60, []int{100, 300, 500, 700}),
			optimizerTierCandidate("strong", 1.00, []int{100, 300, 500, 700}),
		},
	}, params)

	if len(output.Subscriptions) != 2 {
		t.Fatalf("expected two decisions, got %d", len(output.Subscriptions))
	}
	totalCash := 0.0
	selected := 0
	for _, intent := range output.Subscriptions {
		if intent.Action != ActionSubscribe {
			continue
		}
		selected++
		totalCash += intent.CashRequiredHKD
		lots, ok := intent.Metadata["application_lots"].(int)
		if !ok {
			t.Fatalf("expected application lot metadata, got %+v", intent.Metadata)
		}
		switch lots {
		case 100, 300, 500, 700:
		default:
			t.Fatalf("expected optimizer to choose a published tier, got lots=%d intent=%+v", lots, intent)
		}
		if intent.Metadata["allocation_mode"] != "knapsack_optimizer" {
			t.Fatalf("expected optimizer metadata, got %+v", intent.Metadata)
		}
	}
	if selected == 0 {
		t.Fatalf("expected at least one optimized subscription, got %+v", output.Subscriptions)
	}
	if totalCash > 100_000.01 {
		t.Fatalf("expected optimizer to respect shared cash budget, required %.2f decisions=%+v", totalCash, output.Subscriptions)
	}
}

func TestFundingWindowOptimizerTreatsThreeAdjacentDeadlinesAsOneBlock(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.ExecutionMode = ExecutionModeFinancing
	params.Config.FundingWindowMaxGapDays = 1
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.MaxCashPctPerIPO = 1
	params.Config.FixedApplicationFee = 0
	params.Config.TailRiskPenalty = 0
	params.Config.LiquidityPenaltyPct = 0
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[0] = 0.12
	params.Config.ReturnCoefficients[mustFeatureIndex(t, ridgeV1ReturnFeatureNames, "sponsor_score")] = 0.08

	baseMS := int64(1_700_000_000_000)
	left := fundingWindowCandidate("left", 0.75, baseMS)
	bridge := fundingWindowCandidate("bridge", 1.00, baseMS+millisecondsPerDay)
	right := fundingWindowCandidate("right", 0.75, baseMS+2*millisecondsPerDay)

	output := Step(Input{
		NowMS:            baseMS,
		AvailableCashHKD: 100_000,
		Candidates:       []CandidateSnapshot{left, bridge, right},
	}, params)

	selected := map[string]SubscriptionIntent{}
	for _, intent := range output.Subscriptions {
		if intent.Action == ActionSubscribe {
			selected[intent.StockCode] = intent
		}
	}
	if _, ok := selected["left"]; !ok {
		t.Fatalf("expected left deadline to be selected, got %+v", output.Subscriptions)
	}
	if _, ok := selected["right"]; !ok {
		t.Fatalf("expected right deadline to be selected, got %+v", output.Subscriptions)
	}
	if _, ok := selected["bridge"]; ok {
		t.Fatalf("expected bridge deadline to be skipped because it conflicts with both sides, got %+v", output.Subscriptions)
	}
	for _, code := range []string{"left", "right"} {
		if selected[code].Metadata["allocation_mode"] != "funding_window_optimizer" {
			t.Fatalf("expected funding-window optimizer metadata for %s, got %+v", code, selected[code].Metadata)
		}
	}
}

func TestOptimizerUsesCoarseCashUnits(t *testing.T) {
	if got := optimizerBudgetUnits(1_000_000); got != 1000 {
		t.Fatalf("expected 1m HKD budget to use 1000 optimizer units, got %d", got)
	}
	if got := optimizerCostUnits(99_001); got != 100 {
		t.Fatalf("expected cash requirement to round up to the next 1000 HKD unit, got %d", got)
	}
}

func TestOneLotSuccessRateDoesNotScaleToLargeApplications(t *testing.T) {
	candidate := CandidateSnapshot{
		StockCode:                  "9999",
		OfferPriceHKD:              20,
		BoardLotSize:               100,
		PublicOfferPct:             0.10,
		PublicSubscriptionMultiple: 100,
		OneLotSuccessRate:          0.45,
	}

	oneLotRate := estimateAllocationRate(candidate, boardLotAmount(candidate))
	largeRate := estimateAllocationRate(candidate, boardLotAmount(candidate)*1000)

	if oneLotRate < 0.44 || oneLotRate > 0.46 {
		t.Fatalf("expected one-lot application to use one-lot success rate, got %.6f", oneLotRate)
	}
	if largeRate >= 0.01 {
		t.Fatalf("expected one-lot success rate to be diluted for large applications, got %.6f", largeRate)
	}
}

func TestRidgeModelImputesPendingDemandDefaults(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyAll
	params.Config.MaxLossProbability = 1
	params.Config.MinExpectedNetPct = -1
	params.Config.TailRiskPenalty = 0
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[1] = 1
	params.Config.FeatureDefaults = map[string]float64{
		featureDefaultPublicSubscriptionMultiple:        250,
		featureDefaultMarginSubscriptionMultiple:        250,
		featureDefaultInternationalSubscriptionMultiple: 10,
		featureDefaultOneLotSuccessRate:                 0.05,
	}

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 100_000,
		Candidates: []CandidateSnapshot{{
			StockCode:      "7777",
			Stage:          StagePreSubscription,
			OfferPriceHKD:  20,
			BoardLotSize:   100,
			DaysLocked:     6,
			PublicOfferPct: 0.10,
		}},
	}, params)

	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one decision, got %d", len(output.Subscriptions))
	}
	intent := output.Subscriptions[0]
	if intent.ExpectedReturnPct < 0.99 {
		t.Fatalf("expected pending IPO to use neutral public subscription default, got %.4f", intent.ExpectedReturnPct)
	}
	if intent.AllocationRate >= 0.10 {
		t.Fatalf("expected allocation estimate to use imputed subscription demand, got %.6f", intent.AllocationRate)
	}
}

func TestSubscriptionModelDefaultFeedsReturnModel(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.ReturnFeatureNames = []string{"public_subscription_log"}
	params.Config.ReturnCoefficients = []float64{0.24}
	params.Config.SubscriptionDefaultMultiple = 123

	candidate := CandidateSnapshot{
		StockCode:     "9999",
		Stage:         StagePreSubscription,
		OfferPriceHKD: 10,
		BoardLotSize:  100,
		DaysLocked:    7,
	}
	fromDefault := scoreCandidate(candidate, 1_000_000, params.Config)
	candidate.PublicSubscriptionMultiple = 123
	fromExplicit := scoreCandidate(candidate, 1_000_000, params.Config)
	if math.Abs(fromDefault.ExpectedReturnPct-fromExplicit.ExpectedReturnPct) > 1e-12 {
		t.Fatalf("expected subscription default to feed return model, default=%f explicit=%f", fromDefault.ExpectedReturnPct, fromExplicit.ExpectedReturnPct)
	}
}

func TestFixedApplicationFeeIsWaivedWithoutFinancing(t *testing.T) {
	params := DefaultParams()
	params.Config.FinancingLeverage = 1

	if fee := FixedApplicationFeeHKD(params); fee != 0 {
		t.Fatalf("expected cash-only application fee to be waived, got %.2f", fee)
	}
}

func TestExpectedNetChargesOnlyFixedFinancingFeeAndAllocatedTradingFees(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyAll
	params.Config.ExecutionMode = ExecutionModeFinancing
	params.Config.TailRiskPenalty = 0
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[0] = 0.50

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 100_000,
		Candidates: []CandidateSnapshot{{
			StockCode:                  "7777",
			Stage:                      StagePreSubscription,
			OfferPriceHKD:              10,
			BoardLotSize:               100,
			DaysLocked:                 6,
			PublicOfferPct:             0.10,
			PublicSubscriptionMultiple: 100,
			FinancingAPR:               0.04,
			FeePct:                     0.003,
		}},
	}, params)

	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one decision, got %d", len(output.Subscriptions))
	}
	intent := output.Subscriptions[0]
	if intent.ExpectedGrossHKD <= 0 || intent.AllocationCostHKD <= 0 {
		t.Fatalf("expected gross and split costs, got %+v", intent)
	}
	if intent.FinancingCostHKD != 0 {
		t.Fatalf("expected no financing interest cost, got %+v", intent)
	}
	if intent.FixedFeeHKD != params.Config.FixedApplicationFee {
		t.Fatalf("expected only fixed financing application fee, got %+v", intent)
	}
	if intent.AllocationCostHKD >= intent.ApplicationAmountHKD*0.003 {
		t.Fatalf("expected fee_pct to apply to expected allocation, got allocation cost %.2f on application %.2f", intent.AllocationCostHKD, intent.ApplicationAmountHKD)
	}
	if intent.ExpectedNetHKD <= 0 {
		t.Fatalf("expected positive net after allocation-based fees, got %+v", intent)
	}
}

func TestRidgeModelCanSkipNegativeExpectedValueIPO(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[0] = -0.20
	params.Config.LossFeatureNames = copyStrings(ridgeV1LossFeatureNames)
	params.Config.LossCoefficients = make([]float64, len(ridgeV1LossFeatureNames))
	params.Config.LossCoefficients[0] = 2.0

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 100_000,
		Candidates: []CandidateSnapshot{{
			StockCode:     "7777",
			OfferPriceHKD: 20,
			BoardLotSize:  100,
			DaysLocked:    6,
		}},
	}, params)

	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one decision, got %d", len(output.Subscriptions))
	}
	intent := output.Subscriptions[0]
	if intent.Action != ActionSkip {
		t.Fatalf("expected ridge EV policy to skip weak IPO, got %+v", intent)
	}
	if intent.ExpectedReturnPct >= 0 {
		t.Fatalf("expected negative ridge return forecast, got %.4f", intent.ExpectedReturnPct)
	}
}

func TestLadderEvaluationsUseFinancingRulesAndValidTiers(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.ExecutionMode = ExecutionModeFinancing
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.TailRiskPenalty = 0
	params.Config.LiquidityPenaltyPct = 0
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[0] = 0.20

	candidate := CandidateSnapshot{
		StockCode:                  "2723",
		Stage:                      StagePreSubscription,
		OfferPriceHKD:              5.55,
		BoardLotSize:               100,
		DaysLocked:                 6,
		ApplicationLotTiers:        []int{100, 300, 600},
		PublicOfferPct:             0.10,
		PublicSubscriptionMultiple: 700,
		OneLotSuccessRate:          0.05,
		FeePct:                     0.001,
	}
	evaluations := BuildLadderEvaluations(candidate, params, 40_000, 300, true)
	if len(evaluations) == 0 {
		t.Fatalf("expected ladder evaluations")
	}
	validLots := map[int]bool{100: true, 300: true, 600: true}
	selectedCount := 0
	for _, evaluation := range evaluations {
		expectedApplication := float64(evaluation.Lots) * float64(candidate.BoardLotSize) * candidate.OfferPriceHKD
		if !validLots[evaluation.Lots] {
			t.Fatalf("expected published tier, got %+v", evaluation)
		}
		if math.Abs(evaluation.ApplicationAmountHKD-expectedApplication) > 0.01 {
			t.Fatalf("expected legal application amount %.2f, got %+v", expectedApplication, evaluation)
		}
		if math.Abs(evaluation.CashRequiredHKD-(evaluation.ApplicationAmountHKD/10+100)) > 0.01 {
			t.Fatalf("expected financing cash rule, got %+v", evaluation)
		}
		if evaluation.FinancingCostHKD != 0 {
			t.Fatalf("expected zero financing cost, got %+v", evaluation)
		}
		if evaluation.FixedFeeHKD != 100 {
			t.Fatalf("expected fixed fee 100, got %+v", evaluation)
		}
		if evaluation.SelectedByOptimizer {
			selectedCount++
		}
	}
	if selectedCount != 1 {
		t.Fatalf("expected exactly one selected optimizer ladder, got %d in %+v", selectedCount, evaluations)
	}
}

func TestStepCanSkipLadderEvaluationsForBacktest(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[0] = 0.12
	params.Config.DisableLadderEvaluations = true

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 100_000,
		Candidates: []CandidateSnapshot{
			optimizerTierCandidate("strong", 1.00, []int{100, 300, 500, 700}),
		},
	}, params)
	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one decision, got %d", len(output.Subscriptions))
	}
	if len(output.Subscriptions[0].LadderEvaluations) != 0 {
		t.Fatalf("expected ladder evaluations to be skipped, got %+v", output.Subscriptions[0].LadderEvaluations)
	}
}

func TestLadderEvaluationsKeepPublishedTiersUpToTopHead(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.ExecutionMode = ExecutionModeFinancing
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.TailRiskPenalty = 0
	params.Config.LiquidityPenaltyPct = 0
	params.Config.MaxApplicationLots = 100
	params.Config.MaxApplicationHKD = 100_000
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[0] = 0.20

	candidate := CandidateSnapshot{
		StockCode:                  "tophead",
		Stage:                      StagePreSubscription,
		OfferPriceHKD:              10,
		BoardLotSize:               100,
		DaysLocked:                 6,
		OfferSizeHKD:               20_000_000,
		PublicOfferPct:             0.10,
		ApplicationLotTiers:        []int{1, 10, 100, 500, 1000, 1500},
		ApplicationLotTiersSource:  ApplicationLotTiersSourceHKEXProspectus,
		PublicSubscriptionMultiple: 500,
		RecentIPOAvgReturn:         0.20,
	}
	evaluations := BuildLadderEvaluations(candidate, params, 20_000, 10, true)
	got := make([]int, 0, len(evaluations))
	selectedCount := 0
	for _, evaluation := range evaluations {
		got = append(got, evaluation.Lots)
		if evaluation.SelectedByOptimizer {
			selectedCount++
		}
	}
	expected := []int{1, 10, 100, 500, 1000}
	if !reflect.DeepEqual(got, expected) {
		t.Fatalf("expected display ladder tiers up to top-head %+v, got %+v", expected, got)
	}
	if selectedCount != 1 {
		t.Fatalf("expected optimizer selection to remain singular, got %d in %+v", selectedCount, evaluations)
	}
}

func TestOptimizerLadderSkipReasonsAndBudget(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.ExecutionMode = ExecutionModeFinancing
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.TailRiskPenalty = 0
	params.Config.LiquidityPenaltyPct = 0
	params.Config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	params.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	params.Config.ReturnCoefficients[0] = 0.12
	params.Config.ReturnCoefficients[mustFeatureIndex(t, ridgeV1ReturnFeatureNames, "sponsor_score")] = 0.08

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 100_000,
		Candidates: []CandidateSnapshot{
			optimizerTierCandidate("strong", 1.00, []int{100, 800}),
			optimizerTierCandidate("mid", 0.80, []int{800}),
			optimizerTierCandidate("small", 0.65, []int{100}),
			negativeOptimizerTierCandidate("weak", []int{100}),
		},
	}, params)

	totalCash := 0.0
	foundOptimizerNotSelected := false
	foundNegativeEV := hasNegativeEVLadderReason(params)
	for _, intent := range output.Subscriptions {
		selectedLadders := 0
		for _, evaluation := range intent.LadderEvaluations {
			if evaluation.SelectedByOptimizer {
				selectedLadders++
			}
			if evaluation.ExpectedNetProfitHKD > 0 && !evaluation.SelectedByOptimizer && evaluation.SkipReason == "optimizer_not_selected" {
				foundOptimizerNotSelected = true
			}
		}
		if selectedLadders > 1 {
			t.Fatalf("expected at most one selected ladder per stock, got %+v", intent)
		}
		if intent.Action == ActionSubscribe {
			totalCash += intent.CashRequiredHKD
		}
	}
	if totalCash > 100_000.01 {
		t.Fatalf("expected optimizer budget respected, got %.2f in %+v", totalCash, output.Subscriptions)
	}
	if !foundOptimizerNotSelected {
		t.Fatalf("expected positive EV not selected ladder reason, got %+v", output.Subscriptions)
	}
	if !foundNegativeEV {
		t.Fatalf("expected negative EV ladder reason, got %+v", output.Subscriptions)
	}
}

func TestR48ReturnModelUsesFrozenSegmentScaleRuntime(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindMarketRegimeAlphaReturn
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter
	params.Config.ReturnModelVersion = ReturnModelVersionR48
	params.Config.ReturnEnabledModules = []string{"r48_segment_scale_runtime", "r40_runtime_rank_base", "market_regime_prior_v2_production"}
	params.Config.ReturnDisabledModules = []string{"alpha_overlay", "batch_rank", "break_tail", "global_break_penalty"}
	params.Config.ReturnFallbackChain = []string{"r48_segment_scale_runtime", "r40_topk_boundary_demand_batch_tail_alpha", "market_regime_alpha_production", "market_regime_prior_v2", "ridge_v1_affine_calibrated", "heuristic_rule_baseline"}
	params.Config.MinExpectedNetPct = -1
	params.Config.MaxLossProbability = 1
	params.Config.MaxCashPctPerIPO = 1
	params.Config.TailRiskPenalty = 0
	params.Config.LiquidityPenaltyPct = 0

	output := Step(Input{
		NowMS:            1_700_000_000_000,
		AvailableCashHKD: 150_000,
		Candidates: []CandidateSnapshot{
			{
				StockCode:                          "r48-mid",
				Stage:                              StagePreSubscription,
				OfferPriceHKD:                      10,
				BoardLotSize:                       100,
				DaysLocked:                         6,
				PublicOfferPct:                     0.10,
				PublicSubscriptionMultiple:         300,
				MarginSubscriptionMultiple:         500,
				OfferSizeHKD:                       800_000_000,
				SponsorScore:                       0.85,
				RecentIPOAvgReturn:                 0.40,
				RecentIPOWinRate:                   0.80,
				RecentIPOBreakRate:                 0.05,
				RecentIPOMomentum:                  0.12,
				SameBatchIPOCount:                  2,
				SameBatchPublicSubscriptionRankPct: 0.70,
				SameBatchOfferSizeShare:            0.45,
			},
			{
				StockCode:                          "r48-low",
				Stage:                              StagePreSubscription,
				OfferPriceHKD:                      10,
				BoardLotSize:                       100,
				DaysLocked:                         6,
				PublicOfferPct:                     0.10,
				PublicSubscriptionMultiple:         80,
				MarginSubscriptionMultiple:         80,
				OfferSizeHKD:                       600_000_000,
				SponsorScore:                       0.65,
				RecentIPOAvgReturn:                 0.12,
				RecentIPOWinRate:                   0.65,
				RecentIPOBreakRate:                 0.15,
				SameBatchIPOCount:                  2,
				SameBatchPublicSubscriptionRankPct: 0.20,
				SameBatchOfferSizeShare:            0.55,
			},
		},
	}, params)

	if len(output.Subscriptions) != 2 {
		t.Fatalf("expected two R48 decisions, got %d", len(output.Subscriptions))
	}
	var foundR48 bool
	for _, intent := range output.Subscriptions {
		if intent.Metadata["return_actual_model"] != "r48_segment_scale_runtime" {
			continue
		}
		foundR48 = true
		if intent.Metadata["return_model_version"] != ReturnModelVersionR48 {
			t.Fatalf("expected R48 model version metadata, got %+v", intent.Metadata)
		}
		if metadataFloatForTest(intent.Metadata, "return_r48_scale") <= 0 {
			t.Fatalf("expected positive R48 scale metadata, got %+v", intent.Metadata)
		}
		if intent.Metadata["return_r48_scale_source"] == "" {
			t.Fatalf("expected R48 scale source metadata, got %+v", intent.Metadata)
		}
		if intent.Metadata["return_leakage_guard_pass"] != true {
			t.Fatalf("expected live-safe leakage guard metadata, got %+v", intent.Metadata)
		}
	}
	if !foundR48 {
		t.Fatalf("expected at least one R48 runtime decision, got %+v", output.Subscriptions)
	}

	entrypoint := InspectReturnPredictionModel(params)
	if entrypoint.Source != "r48_segment_scale_runtime" || !entrypoint.LiveSafe {
		t.Fatalf("expected live-safe R48 prediction entrypoint, got %+v", entrypoint)
	}
}

func attractiveCandidate(code string) CandidateSnapshot {
	return CandidateSnapshot{
		StockCode:                         code,
		Stage:                             StagePreSubscription,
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

func rankedAllocationCandidate(code string, publicMultiple float64) CandidateSnapshot {
	return CandidateSnapshot{
		StockCode:                  code,
		Stage:                      StagePreSubscription,
		OfferPriceHKD:              10,
		BoardLotSize:               100,
		DaysLocked:                 6,
		PublicOfferPct:             0.10,
		PublicSubscriptionMultiple: publicMultiple,
		OneLotSuccessRate:          0.10,
	}
}

func optimizerTierCandidate(code string, sponsorScore float64, tiers []int) CandidateSnapshot {
	return CandidateSnapshot{
		StockCode:                  code,
		Stage:                      StagePreSubscription,
		OfferPriceHKD:              10,
		BoardLotSize:               100,
		DaysLocked:                 6,
		ApplicationLotTiers:        tiers,
		PublicOfferPct:             0.10,
		PublicSubscriptionMultiple: 1,
		SponsorScore:               sponsorScore,
		RecentIPOAvgReturn:         0.20,
		RecentIPOWinRate:           0.75,
		RecentIPOBreakRate:         0.10,
	}
}

func fundingWindowCandidate(code string, sponsorScore float64, decisionMS int64) CandidateSnapshot {
	candidate := optimizerTierCandidate(code, sponsorScore, []int{700})
	candidate.DecisionMS = decisionMS
	candidate.DaysLocked = 1
	candidate.FeePct = 0
	candidate.FXCostPct = 0
	return candidate
}

func TestNormalizeApplicationLotTiersRemovesSyntheticHalfThousandBSteps(t *testing.T) {
	tiers := NormalizeApplicationLotTiersWithSource([]int{4000, 3500, 3000, 2500, 2000, 1500, 1000, 500, 1000, 0, -1}, ApplicationLotTiersSourceDerivedPublicOfferCap)
	expected := []int{500, 1000, 2000, 3000, 4000}
	if !reflect.DeepEqual(tiers, expected) {
		t.Fatalf("expected normalized tiers %+v, got %+v", expected, tiers)
	}

	official := NormalizeApplicationLotTiersWithSource([]int{4000, 3500, 3000, 2500, 2000, 1500, 1000}, ApplicationLotTiersSourceHKEXProspectus)
	officialExpected := []int{1000, 1500, 2000, 2500, 3000, 3500, 4000}
	if !reflect.DeepEqual(official, officialExpected) {
		t.Fatalf("expected HKEX prospectus tiers to preserve published half-thousand steps %+v, got %+v", officialExpected, official)
	}

	allotment := NormalizeApplicationLotTiersWithSource([]int{4000, 3500, 3000, 2500, 2000, 1500, 1000}, ApplicationLotTiersSourceOfficialAllotment)
	if !reflect.DeepEqual(allotment, officialExpected) {
		t.Fatalf("expected official allotment tiers to preserve published half-thousand steps %+v, got %+v", officialExpected, allotment)
	}

	params := DefaultParams()
	params.Config.MinApplicationLots = 1
	derivedCandidate := optimizerTierCandidate("tier", 0.80, []int{1000, 1500, 2000, 2500, 3000, 3500, 4000})
	derivedCandidate.ApplicationLotTiersSource = ApplicationLotTiersSourceDerivedPublicOfferCap
	options := optimizerLotOptions(derivedCandidate, 900_000, params.Config)
	for _, synthetic := range []int{1500, 2500, 3500} {
		if containsInt(options, synthetic) {
			t.Fatalf("optimizer options must skip synthetic half-thousand B tier %d, got %+v", synthetic, options)
		}
	}

	officialCandidate := optimizerTierCandidate("tier", 0.80, []int{1000, 1500, 2000, 2500, 3000, 3500, 4000})
	officialCandidate.ApplicationLotTiersSource = ApplicationLotTiersSourceHKEXProspectus
	officialOptions := optimizerLotOptions(officialCandidate, 900_000, params.Config)
	for _, published := range []int{1500, 2500, 3500} {
		if !containsInt(officialOptions, published) {
			t.Fatalf("optimizer options must keep published HKEX tier %d, got %+v", published, officialOptions)
		}
	}
}

func TestMaxApplicationLotsRespectsTopHeadCap(t *testing.T) {
	params := DefaultParams()
	params.Config.MinApplicationLots = 1
	candidate := CandidateSnapshot{
		StockCode:      "top",
		OfferPriceHKD:  50,
		BoardLotSize:   100,
		OfferSizeHKD:   1_000_000_000,
		PublicOfferPct: 0.10,
	}
	maxLots := maxApplicationLotsForCash(candidate, 1_000_000_000, params.Config)
	if maxLots != 10_000 {
		t.Fatalf("expected top-head cap to limit max lots to 10,000, got %d", maxLots)
	}
	applicationAmount := applicationAmountFromCashReserveHKD(candidate, 1_000_000_000, params.Config)
	if applicationAmount != 50_000_000 {
		t.Fatalf("expected top-head amount to limit generated application to 50m, got %.2f", applicationAmount)
	}
}

func negativeOptimizerTierCandidate(code string, tiers []int) CandidateSnapshot {
	candidate := optimizerTierCandidate(code, 0.10, tiers)
	candidate.RecentIPOAvgReturn = -0.30
	candidate.RecentIPOWinRate = 0.20
	candidate.RecentIPOBreakRate = 0.80
	return candidate
}

func hasNegativeEVLadderReason(params Params) bool {
	negativeParams := params
	negativeParams.Config.ReturnCoefficients = make([]float64, len(ridgeV1ReturnFeatureNames))
	negativeParams.Config.ReturnCoefficients[0] = -0.20
	evaluations := BuildLadderEvaluations(optimizerTierCandidate("loss", 0.10, []int{100}), negativeParams, 20_000, 0, false)
	for _, evaluation := range evaluations {
		if evaluation.ExpectedNetProfitHKD <= 0 && evaluation.SkipReason == "negative_ev" {
			return true
		}
	}
	return false
}

func containsInt(values []int, target int) bool {
	for _, value := range values {
		if value == target {
			return true
		}
	}
	return false
}

func mustFeatureIndex(t *testing.T, names []string, target string) int {
	t.Helper()
	for i, name := range names {
		if name == target {
			return i
		}
	}
	t.Fatalf("feature %q not found in %+v", target, names)
	return 0
}

func metadataFloatForTest(metadata map[string]any, key string) float64 {
	value, ok := metadata[key]
	if !ok {
		return 0
	}
	switch typed := value.(type) {
	case float64:
		return typed
	case int:
		return float64(typed)
	default:
		return 0
	}
}
