package hkipo

import (
	"strings"
	"testing"
	"time"
)

func TestBuildATailAdvantageObservationsFindsATailAndBHead(t *testing.T) {
	results := mustParseATailAdvantageFixture(t, `stock_code	stock_name	listing_date	offer_price	lot_size	public_subscription_multiple	public_offer_ratio	clawback_ratio	allocation_pool	b_position	application_lots	application_amount_hkd	actual_allocation_rate	source
09999	Fixture A	2026-01-01	50	100	1000	0.1	5	A		500	2500000	0.003	official_allotment_result
09999	Fixture A	2026-01-01	50	100	1000	0.1	5	A		1000	5000000	0.002	official_allotment_result
09999	Fixture A	2026-01-01	50	100	1000	0.1	5	B	b_head	1200	6000000	0.001	official_allotment_result
09999	Fixture A	2026-01-01	50	100	1000	0.1	5	B	b_mid	2000	10000000	0.0008	official_allotment_result
`)
	observations := BuildATailAdvantageObservations(results)
	if len(observations) != 1 {
		t.Fatalf("expected 1 observation, got %d", len(observations))
	}
	got := observations[0]
	if got.ATailLots != 1000 || got.BHeadLots != 1200 || got.BSecondLots != 2000 {
		t.Fatalf("unexpected tiers: a_tail=%d b_head=%d b_second=%d", got.ATailLots, got.BHeadLots, got.BSecondLots)
	}
	if !got.ATailBeatsBHead || !got.ATailBeatsBSecond {
		t.Fatalf("expected A-tail advantage over B-head and B-second")
	}
}

func TestATailAdvantageComparesAbsoluteAllocatedLotsNotRate(t *testing.T) {
	results := mustParseATailAdvantageFixture(t, `stock_code	stock_name	listing_date	offer_price	lot_size	public_subscription_multiple	public_offer_ratio	clawback_ratio	allocation_pool	b_position	application_lots	application_amount_hkd	actual_allocation_rate	source
09998	Fixture Rate Trap	2026-01-01	50	100	1000	0.1	5	A		200	1000000	0.001	official_allotment_result
09998	Fixture Rate Trap	2026-01-01	50	100	1000	0.1	5	B	b_head	2000	10000000	0.0007	official_allotment_result
`)
	observations := BuildATailAdvantageObservations(results)
	if len(observations) != 1 {
		t.Fatalf("expected 1 observation, got %d", len(observations))
	}
	got := observations[0]
	if got.ATailAllocationRate <= got.BHeadAllocationRate {
		t.Fatalf("fixture should have A-tail rate higher than B-head rate")
	}
	if got.ATailAllocatedLots >= got.BHeadAllocatedLots {
		t.Fatalf("fixture should have A-tail absolute allocated lots lower than B-head")
	}
	if got.ATailBeatsBHead {
		t.Fatalf("A-tail must not be marked advantageous when only rate is higher; got %+v", got)
	}
}

func TestPredictATailAdvantageUsesHistoryAndExcludesCurrentStock(t *testing.T) {
	history := []ATailAdvantageObservation{}
	for i := 0; i < 12; i++ {
		history = append(history, ATailAdvantageObservation{
			StockCode:                  string(rune('A' + i)),
			PublicSubscriptionMultiple: 1000,
			PublicFinalPct:             0.5,
			ATailAmountHKD:             4_500_000,
			BHeadAmountHKD:             6_000_000,
			ATailToBHeadAmountRatio:    0.75,
			ATailAllocationRate:        0.003,
			BHeadAllocationRate:        0.001,
			ATailAllocatedLots:         2,
			BHeadAllocatedLots:         1,
			ATailToBHeadLotsRatio:      2,
			ATailBeatsBHead:            true,
		})
	}
	current := history[0]
	current.StockCode = "CURRENT"
	prediction := PredictATailAdvantage(current, append(history, current), "b_head")
	if prediction.SampleCount != 12 {
		t.Fatalf("expected current stock to be excluded from samples, got sample_count=%d", prediction.SampleCount)
	}
	if prediction.Probability <= 0.5 {
		t.Fatalf("expected high A-tail advantage probability, got probability=%f", prediction.Probability)
	}
	if prediction.PredictedLotsRatio <= 1 {
		t.Fatalf("expected predicted lots ratio above advantage threshold, got %f", prediction.PredictedLotsRatio)
	}
	if prediction.PredictedZone != "a_tail_advantage" {
		t.Fatalf("expected A-tail advantage zone, got %q", prediction.PredictedZone)
	}
	if prediction.PredictedAdvantage {
		t.Fatalf("expected high-probability out-of-band sample to be filtered by precision band, got %+v", prediction)
	}
}

func TestPredictATailAdvantageWithoutLotsRatioFallsBackConservatively(t *testing.T) {
	history := []ATailAdvantageObservation{}
	for i := 0; i < 12; i++ {
		history = append(history, ATailAdvantageObservation{
			StockCode:                  string(rune('A' + i)),
			PublicSubscriptionMultiple: 1000,
			PublicFinalPct:             0.5,
			ATailAmountHKD:             4_500_000,
			BHeadAmountHKD:             6_000_000,
			ATailToBHeadAmountRatio:    0.75,
			ATailBeatsBHead:            false,
		})
	}
	current := history[0]
	current.StockCode = "CURRENT"
	prediction := PredictATailAdvantage(current, append(history, current), "b_head")
	if prediction.PredictedAdvantage {
		t.Fatalf("expected conservative non-advantage prediction without lots ratio evidence, got %+v", prediction)
	}
	if !strings.Contains(prediction.Reason, "ratio_source=probability_fallback") {
		t.Fatalf("expected fallback ratio source in reason, got %q", prediction.Reason)
	}
}

func TestATailLotsRatioZone(t *testing.T) {
	tests := map[float64]string{
		0.40: "b_side_clearly_better",
		0.70: "b_side_slightly_better",
		0.90: "near_inversion",
		1.10: "a_tail_advantage",
	}
	for ratio, want := range tests {
		if got := aTailLotsRatioZone(ratio); got != want {
			t.Fatalf("ratio %.2f: got %q, want %q", ratio, got, want)
		}
	}
}

func TestATailAdvantageBestF1Threshold(t *testing.T) {
	result := aTailAdvantageBestF1Threshold([]aTailAdvantageThresholdSample{
		{probability: 0.10, lotsRatio: 1, actual: false},
		{probability: 0.12, lotsRatio: 1, actual: false},
		{probability: 0.20, lotsRatio: 1, actual: true},
		{probability: 0.22, lotsRatio: 1, actual: true},
		{probability: 0.30, lotsRatio: 1, actual: false},
	})
	if result.threshold != 0.20 {
		t.Fatalf("expected F1-optimal threshold 0.20, got %.4f", result.threshold)
	}
	if result.maxProbability != 0.28 {
		t.Fatalf("expected padded F1-optimal max probability 0.28, got %.4f", result.maxProbability)
	}
	if result.f1 <= 0 {
		t.Fatalf("expected positive F1, got %.4f", result.f1)
	}
}

func TestATailAdvantageBestF1ThresholdPrefersPrecisionConstraint(t *testing.T) {
	result := aTailAdvantageBestF1Threshold([]aTailAdvantageThresholdSample{
		{probability: 0.10, lotsRatio: 1, actual: false},
		{probability: 0.20, lotsRatio: 1, actual: true},
		{probability: 0.30, lotsRatio: 1, actual: false},
		{probability: 0.40, lotsRatio: 1, actual: true},
		{probability: 0.50, lotsRatio: 1, actual: false},
		{probability: 0.60, lotsRatio: 1, actual: false},
		{probability: 0.70, lotsRatio: 1, actual: true},
	})
	if result.precision < aTailAdvantageMinPrecision {
		t.Fatalf("expected precision >= %.2f, got %.4f", aTailAdvantageMinPrecision, result.precision)
	}
}

func TestPredictATailAdvantageForCandidateUsesValidATailAndBHead(t *testing.T) {
	history := []ATailAdvantageObservation{}
	for i := 0; i < 12; i++ {
		history = append(history, ATailAdvantageObservation{
			StockCode:                  string(rune('A' + i)),
			ListingDate:                mustATailDate(t, "2026-01-01"),
			PublicSubscriptionMultiple: 1000,
			PublicFinalPct:             0.1,
			ATailAmountHKD:             5_000_000,
			BHeadAmountHKD:             6_000_000,
			ATailToBHeadAmountRatio:    5.0 / 6.0,
			ATailToBHeadLotsRatio:      1.05,
			ATailBeatsBHead:            true,
		})
	}
	prediction, ok := PredictATailAdvantageForCandidate(CandidateSnapshot{
		StockCode:                        "09997",
		Name:                             "Candidate",
		OfferPriceHKD:                    50,
		BoardLotSize:                     100,
		PublicSubscriptionMultiple:       1000,
		PublicOfferPct:                   0.1,
		ApplicationLotTiers:              []int{500, 1000, 1200, 2000},
		AllocationCalibrationListingDate: mustATailDate(t, "2026-02-01"),
	}, history)
	if !ok {
		t.Fatalf("expected candidate A-tail prediction to be available")
	}
	if prediction.SampleCount == 0 {
		t.Fatalf("expected historical samples")
	}
}

func TestPredictATailAdvantageForCandidateRequiresListingDate(t *testing.T) {
	_, ok := PredictATailAdvantageForCandidate(CandidateSnapshot{
		StockCode:                  "09995",
		OfferPriceHKD:              50,
		BoardLotSize:               100,
		PublicSubscriptionMultiple: 1000,
		PublicOfferPct:             0.1,
		ApplicationLotTiers:        []int{500, 1000, 1200, 2000},
	}, []ATailAdvantageObservation{
		{StockCode: "OLD", ListingDate: mustATailDate(t, "2026-01-01")},
	})
	if ok {
		t.Fatalf("expected no A-tail prediction when candidate listing date is missing")
	}
}

func TestPredictATailAdvantageForCandidateRequiresAAndBHeadTiers(t *testing.T) {
	_, ok := PredictATailAdvantageForCandidate(CandidateSnapshot{
		StockCode:           "09996",
		OfferPriceHKD:       50,
		BoardLotSize:        100,
		ApplicationLotTiers: []int{100, 200, 300},
	}, nil)
	if ok {
		t.Fatalf("expected no prediction without B-head tier")
	}
}

func TestEvaluateATailAdvantageWalkForwardStartsWithGlobalFallback(t *testing.T) {
	results := mustParseATailAdvantageFixture(t, `stock_code	stock_name	listing_date	offer_price	lot_size	public_subscription_multiple	public_offer_ratio	clawback_ratio	allocation_pool	b_position	application_lots	application_amount_hkd	actual_allocation_rate	source
01000	Old	2026-01-01	50	100	1000	0.1	5	A		1000	5000000	0.002	official_allotment_result
01000	Old	2026-01-01	50	100	1000	0.1	5	B	b_head	1200	6000000	0.001	official_allotment_result
02000	New	2026-02-01	50	100	1000	0.1	5	A		1000	5000000	0.002	official_allotment_result
02000	New	2026-02-01	50	100	1000	0.1	5	B	b_head	1200	6000000	0.001	official_allotment_result
`)
	report := EvaluateATailAdvantage(results, ATailAdvantageEvaluationOptions{Mode: "walk_forward"})
	if !report.WalkForwardEnabled || !report.LeakageGuardEnabled {
		t.Fatalf("expected walk-forward leakage guard")
	}
	if report.ObservationCount != 2 {
		t.Fatalf("expected 2 observations, got %d", report.ObservationCount)
	}
	if report.BHeadMetrics.Count != 2 {
		t.Fatalf("expected 2 b-head evaluations, got %d", report.BHeadMetrics.Count)
	}
	if report.BHeadFallbackCounts["global"] == 0 {
		t.Fatalf("expected global fallback for sparse early walk-forward sample")
	}
}

func TestATailAdvantageWalkForwardExcludesMissingDates(t *testing.T) {
	target := ATailAdvantageObservation{
		StockCode:   "TARGET",
		ListingDate: mustATailDate(t, "2026-02-01"),
	}
	history := aTailAdvantageHistoryBefore([]ATailAdvantageObservation{
		{StockCode: "OLD", ListingDate: mustATailDate(t, "2026-01-01")},
		{StockCode: "MISSING"},
		{StockCode: "FUTURE", ListingDate: mustATailDate(t, "2026-03-01")},
	}, target)
	if len(history) != 1 || history[0].StockCode != "OLD" {
		t.Fatalf("expected only dated earlier history, got %+v", history)
	}
	if got := aTailAdvantageHistoryBefore(history, ATailAdvantageObservation{StockCode: "NO_DATE"}); len(got) != 0 {
		t.Fatalf("expected target without listing date to have no walk-forward history, got %+v", got)
	}
}

func mustParseATailAdvantageFixture(t *testing.T, raw string) []AllocationLadderResult {
	t.Helper()
	results, report, err := ParseAllocationLadderResultsTSV(strings.NewReader(raw))
	if err != nil {
		t.Fatalf("parse fixture: %v", err)
	}
	if report.SkippedRows != 0 {
		t.Fatalf("unexpected skipped rows: %+v", report.SkipReasons)
	}
	return results
}

func mustATailDate(t *testing.T, raw string) time.Time {
	t.Helper()
	date, err := time.Parse("2006-01-02", raw)
	if err != nil {
		t.Fatalf("parse date %q: %v", raw, err)
	}
	return date
}
