package hkipo

import "testing"

func TestPredictWeek1ContinuationForCandidateHighPriceRecentMarket(t *testing.T) {
	prediction, ok := PredictWeek1ContinuationForCandidate(CandidateSnapshot{
		StockCode:          "09999",
		OfferPriceHKD:      60,
		RecentIPOAvgReturn: 0.30,
		RecentIPOCount30D:  6,
	}, 0.20)
	if !ok {
		t.Fatal("expected high price/recent market continuation signal")
	}
	if prediction.Probability < 0.75 {
		t.Fatalf("expected precision-first probability, got %.4f", prediction.Probability)
	}
	if prediction.PredictedWeek1ReturnPct <= 0.20 {
		t.Fatalf("expected week1 return above day1, got %.4f", prediction.PredictedWeek1ReturnPct)
	}
}

func TestPredictWeek1ContinuationForCandidateRequiresRecentMarketForHighPriceRule(t *testing.T) {
	_, ok := PredictWeek1ContinuationForCandidate(CandidateSnapshot{
		StockCode:     "06666",
		OfferPriceHKD: 60,
	}, 0.20)
	if ok {
		t.Fatal("missing recent market sample count should not trigger high-price continuation rule")
	}
}

func TestPredictWeek1ContinuationForCandidateBreakRateOneLot(t *testing.T) {
	prediction, ok := PredictWeek1ContinuationForCandidate(CandidateSnapshot{
		StockCode:          "08888",
		OfferPriceHKD:      10,
		RecentIPOBreakRate: 0.25,
		OneLotSuccessRate:  0.01,
		RecentIPOAvgReturn: 0.80,
	}, 0.05)
	if !ok {
		t.Fatal("expected break-rate/one-lot continuation signal")
	}
	if prediction.ModelVersion != Week1ContinuationModelVersion {
		t.Fatalf("unexpected model version %q", prediction.ModelVersion)
	}
}

func TestPredictWeek1ContinuationForCandidateDoesNotUseMissingOneLot(t *testing.T) {
	_, ok := PredictWeek1ContinuationForCandidate(CandidateSnapshot{
		StockCode:          "07777",
		OfferPriceHKD:      10,
		RecentIPOBreakRate: 0.30,
	}, 0.05)
	if ok {
		t.Fatal("missing one-lot success rate should not trigger low one-lot continuation rule")
	}
}
