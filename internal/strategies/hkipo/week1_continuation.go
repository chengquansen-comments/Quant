package hkipo

import "fmt"

const (
	Week1ContinuationModelVersion = "week1_continuation_model_v0_precision75"

	week1ContinuationMinProbability      = 0.80
	week1ContinuationMinDeltaPct         = 0.03
	week1ContinuationMinOfferPriceHKD    = 60.0
	week1ContinuationMaxRecentReturnPct  = 0.36
	week1ContinuationMinBreakRate        = 0.25
	week1ContinuationMaxOneLotSuccessPct = 0.01
)

type Week1ContinuationPrediction struct {
	Signal                  string  `json:"signal,omitempty"`
	Probability             float64 `json:"probability,omitempty"`
	PredictedWeek1DeltaPct  float64 `json:"predicted_week1_delta_pct,omitempty"`
	PredictedWeek1ReturnPct float64 `json:"predicted_week1_return_pct,omitempty"`
	Confidence              string  `json:"confidence,omitempty"`
	ModelVersion            string  `json:"model_version,omitempty"`
	Reason                  string  `json:"reason,omitempty"`
}

func PredictWeek1ContinuationForCandidate(candidate CandidateSnapshot, predictedDay1ReturnPct float64) (Week1ContinuationPrediction, bool) {
	reason, ok := week1ContinuationHighPrecisionReason(candidate)
	if !ok {
		return Week1ContinuationPrediction{}, false
	}
	delta := 0.04
	if delta < week1ContinuationMinDeltaPct {
		delta = week1ContinuationMinDeltaPct
	}
	return Week1ContinuationPrediction{
		Signal:                  "首周可能高于首日",
		Probability:             week1ContinuationMinProbability,
		PredictedWeek1DeltaPct:  delta,
		PredictedWeek1ReturnPct: clipReturnForWeek1(predictedDay1ReturnPct + delta),
		Confidence:              "high_precision",
		ModelVersion:            Week1ContinuationModelVersion,
		Reason:                  reason,
	}, true
}

func week1ContinuationHighPrecisionReason(candidate CandidateSnapshot) (string, bool) {
	hasRecentMarket := candidate.RecentIPOCount30D > 0
	if hasRecentMarket && candidate.OfferPriceHKD >= week1ContinuationMinOfferPriceHKD && candidate.RecentIPOAvgReturn <= week1ContinuationMaxRecentReturnPct {
		return fmt.Sprintf("recent_ipo_count_30d>0 and offer_price_hkd>=%.2f and recent_ipo_avg_return<=%.2f%%", week1ContinuationMinOfferPriceHKD, week1ContinuationMaxRecentReturnPct*100), true
	}
	if candidate.RecentIPOBreakRate >= week1ContinuationMinBreakRate && candidate.OneLotSuccessRate > 0 && candidate.OneLotSuccessRate <= week1ContinuationMaxOneLotSuccessPct {
		return fmt.Sprintf("recent_ipo_break_rate>=%.2f%% and one_lot_success_rate<=%.2f%%", week1ContinuationMinBreakRate*100, week1ContinuationMaxOneLotSuccessPct*100), true
	}
	return "", false
}

func clipReturnForWeek1(value float64) float64 {
	if value < -1.5 {
		return -1.5
	}
	if value > 4 {
		return 4
	}
	return value
}
