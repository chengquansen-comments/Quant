package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"math"
	"os"
	"sort"
	"strings"
	"time"

	"quantsaas/internal/strategies/hkipo"
)

const (
	modelAlwaysFalse  = "always_day1_peak_baseline"
	modelMarketPrior  = "week1_market_prior"
	modelContinuation = "week1_continuation_model_v0"
)

var (
	continuationSignalMinProbability = 0.80
	continuationSignalMinDelta       = 0.03
	highPrecisionMinOfferPriceHKD    = 60.0
	highPrecisionMaxRecentReturn     = 0.36
)

type eventFile struct {
	Events []returnEvent `json:"events"`
}

type returnEvent struct {
	DecisionMS           int64                   `json:"decision_ms"`
	ListingMS            int64                   `json:"listing_ms"`
	DataAsOfMS           int64                   `json:"data_as_of_ms"`
	Source               string                  `json:"source"`
	Sponsors             string                  `json:"sponsors"`
	Candidate            hkipo.CandidateSnapshot `json:"candidate"`
	ActualExitReturnPct  float64                 `json:"actual_exit_return_pct"`
	ActualWeek1ReturnPct float64                 `json:"actual_week1_return_pct"`
}

type week1Sample struct {
	DecisionMS      int64
	ListingMS       int64
	StockCode       string
	Candidate       hkipo.CandidateSnapshot
	Day1ReturnPct   float64
	Week1ReturnPct  float64
	Week1DeltaPct   float64
	Continuation    bool
	PredictedDay1   float64
	MarketState     string
	PublicBucket    string
	MarginBucket    string
	OfferSizeBucket string
}

type bucketStats struct {
	Count            int     `json:"count"`
	ContinuationRate float64 `json:"continuation_rate"`
	MeanDelta        float64 `json:"mean_delta"`
	MedianDelta      float64 `json:"median_delta"`
	TrimmedMeanDelta float64 `json:"trimmed_mean_delta"`
	MeanWeek1Return  float64 `json:"mean_week1_return"`
}

type prediction struct {
	Model             string  `json:"model"`
	Probability       float64 `json:"probability"`
	PredictedDeltaPct float64 `json:"predicted_week1_delta_pct"`
	PredictedWeek1Pct float64 `json:"predicted_week1_return_pct"`
	Signal            string  `json:"signal"`
	Confidence        string  `json:"confidence"`
	BucketLevel       string  `json:"bucket_level"`
	SampleCount       int     `json:"sample_count"`
	PeerCount         int     `json:"peer_count,omitempty"`
	Shrink            float64 `json:"shrink,omitempty"`
	Fallback          string  `json:"fallback,omitempty"`
	Reason            string  `json:"reason"`
}

type scoredRow struct {
	StockCode          string
	ListingMS          int64
	ActualDay1Pct      float64
	ActualWeek1Pct     float64
	ActualDeltaPct     float64
	ActualContinuation bool
	Prediction         prediction
}

type modelAggregate struct {
	Rows            []scoredRow
	ActiveCount     int
	FallbackCount   int
	PeerCountSum    int
	ShrinkSum       float64
	FallbackReasons map[string]int
	LevelCounts     map[string]int
}

type modelMetrics struct {
	Count                        int            `json:"count"`
	ContinuationRate             float64        `json:"actual_continuation_rate"`
	PredictedContinuationRate    float64        `json:"predicted_continuation_rate"`
	Precision                    float64        `json:"precision"`
	Recall                       float64        `json:"recall"`
	F1                           float64        `json:"f1"`
	Accuracy                     float64        `json:"accuracy"`
	NegativePrecision            float64        `json:"negative_precision"`
	DeltaMAE                     float64        `json:"week1_delta_mae"`
	Week1ReturnMAE               float64        `json:"week1_return_mae"`
	TopDecileContinuationCapture float64        `json:"top_decile_continuation_capture"`
	Day1PeakAvoidanceRate        float64        `json:"day1_peak_avoidance_rate"`
	MeanPredictedProbability     float64        `json:"mean_predicted_probability"`
	MeanPredictedDeltaPct        float64        `json:"mean_predicted_delta_pct"`
	MeanActualDeltaPct           float64        `json:"mean_actual_delta_pct"`
	ActiveCount                  int            `json:"active_count,omitempty"`
	FallbackCount                int            `json:"fallback_count,omitempty"`
	AvgPeerCount                 float64        `json:"avg_peer_count,omitempty"`
	AvgShrink                    float64        `json:"avg_shrink,omitempty"`
	FallbackReasons              map[string]int `json:"fallback_reasons,omitempty"`
}

type report struct {
	Mode                           string                  `json:"mode"`
	SampleCount                    int                     `json:"sample_count"`
	EvaluatedCount                 int                     `json:"evaluated_count"`
	WalkForwardEnabled             bool                    `json:"walk_forward_enabled"`
	LeakageGuardPass               bool                    `json:"leakage_guard_pass"`
	ModelName                      string                  `json:"model_name"`
	TargetDefinition               string                  `json:"target_definition"`
	FeatureFamilies                []string                `json:"feature_families"`
	FallbackChain                  []string                `json:"fallback_chain"`
	SignalMinProbability           float64                 `json:"signal_min_probability"`
	SignalMinDelta                 float64                 `json:"signal_min_delta"`
	HighPrecisionMinOfferPriceHKD  float64                 `json:"high_precision_min_offer_price_hkd"`
	HighPrecisionMaxRecentReturn   float64                 `json:"high_precision_max_recent_return"`
	AlwaysFalseMetrics             modelMetrics            `json:"always_day1_peak_baseline_metrics"`
	MarketPriorMetrics             modelMetrics            `json:"week1_market_prior_metrics"`
	ContinuationModelMetrics       modelMetrics            `json:"week1_continuation_model_v0_metrics"`
	ContinuationVsPriorDelta       map[string]float64      `json:"continuation_vs_prior_delta"`
	ContinuationVsAlwaysFalseDelta map[string]float64      `json:"continuation_vs_always_false_delta"`
	PromotionCandidate             bool                    `json:"promotion_candidate"`
	PromotionReason                string                  `json:"promotion_reason"`
	RecommendedNextAction          string                  `json:"recommended_next_action"`
	BucketCoverage                 []bucketCoverageSummary `json:"bucket_coverage"`
}

type bucketCoverageSummary struct {
	Bucket string `json:"bucket"`
	Count  int    `json:"count"`
}

func main() {
	inputPath := flag.String("input", "data/hkipo_recent_events.json", "HK IPO event JSON path")
	mdPath := flag.String("md", "data/hkipo/week1_continuation_model_report.md", "markdown report output path")
	jsonPath := flag.String("json", "data/hkipo/week1_continuation_model_summary.json", "json summary output path")
	mode := flag.String("mode", "ordinary", "evaluation mode: ordinary or walk_forward")
	minProbability := flag.Float64("min-probability", continuationSignalMinProbability, "minimum probability for continuation_likely signal")
	minDelta := flag.Float64("min-delta", continuationSignalMinDelta, "minimum predicted week1-day1 delta for continuation_likely signal")
	highPrecisionMinPrice := flag.Float64("high-precision-min-price", highPrecisionMinOfferPriceHKD, "minimum offer price for high precision continuation overlay")
	highPrecisionMaxRecent := flag.Float64("high-precision-max-recent-return", highPrecisionMaxRecentReturn, "maximum recent IPO average return for high precision continuation overlay")
	flag.Parse()
	continuationSignalMinProbability = *minProbability
	continuationSignalMinDelta = *minDelta
	highPrecisionMinOfferPriceHKD = *highPrecisionMinPrice
	highPrecisionMaxRecentReturn = *highPrecisionMaxRecent

	events, err := loadEvents(*inputPath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "evaluate week1 continuation model: %v\n", err)
		os.Exit(1)
	}
	report := evaluate(events, *mode)
	if err := writeFile(*mdPath, []byte(renderMarkdown(report))); err != nil {
		fmt.Fprintf(os.Stderr, "evaluate week1 continuation model: %v\n", err)
		os.Exit(1)
	}
	jsonBytes, err := json.MarshalIndent(report, "", "  ")
	if err != nil {
		fmt.Fprintf(os.Stderr, "evaluate week1 continuation model: %v\n", err)
		os.Exit(1)
	}
	jsonBytes = append(jsonBytes, '\n')
	if err := writeFile(*jsonPath, jsonBytes); err != nil {
		fmt.Fprintf(os.Stderr, "evaluate week1 continuation model: %v\n", err)
		os.Exit(1)
	}
	fmt.Printf("mode=%s sample_count=%d evaluated_count=%d leakage_guard_pass=%t promotion_candidate=%t promotion_reason=%s\n",
		report.Mode, report.SampleCount, report.EvaluatedCount, report.LeakageGuardPass, report.PromotionCandidate, report.PromotionReason)
	printMetrics(modelAlwaysFalse, report.AlwaysFalseMetrics)
	printMetrics(modelMarketPrior, report.MarketPriorMetrics)
	printMetrics(modelContinuation, report.ContinuationModelMetrics)
	fmt.Printf("wrote %s\n", *mdPath)
	fmt.Printf("wrote %s\n", *jsonPath)
}

func loadEvents(path string) ([]returnEvent, error) {
	file, err := os.Open(path)
	if err != nil {
		return nil, fmt.Errorf("open events file %q: %w", path, err)
	}
	defer file.Close()
	var payload eventFile
	if err := json.NewDecoder(file).Decode(&payload); err != nil {
		return nil, fmt.Errorf("decode events file: %w", err)
	}
	out := make([]returnEvent, 0, len(payload.Events))
	for _, event := range payload.Events {
		if strings.TrimSpace(event.Candidate.StockCode) == "" {
			continue
		}
		if event.ActualExitReturnPct == 0 && event.ActualWeek1ReturnPct == 0 {
			continue
		}
		event.Candidate.StockCode = normalizeCode(event.Candidate.StockCode)
		event.Candidate.Sponsors = event.Sponsors
		out = append(out, event)
	}
	sort.SliceStable(out, func(i, j int) bool {
		if eventAsOfMS(out[i]) == eventAsOfMS(out[j]) {
			return out[i].Candidate.StockCode < out[j].Candidate.StockCode
		}
		return eventAsOfMS(out[i]) < eventAsOfMS(out[j])
	})
	return out, nil
}

func evaluate(events []returnEvent, mode string) report {
	if strings.TrimSpace(mode) == "" {
		mode = "ordinary"
	}
	samples := buildSamples(events)
	aggregates := map[string]*modelAggregate{
		modelAlwaysFalse:  {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelMarketPrior:  {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelContinuation: {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
	}
	for _, sample := range samples {
		train := trainingSamplesForTarget(samples, sample, mode)
		always := prediction{
			Model:             modelAlwaysFalse,
			Probability:       0,
			PredictedDeltaPct: -0.01,
			PredictedWeek1Pct: sample.PredictedDay1 - 0.01,
			Signal:            "day1_peak_likely",
			Confidence:        "baseline",
			BucketLevel:       "always_false",
			Fallback:          "always_false",
			Reason:            "baseline assumes first day is peak",
		}
		prior := predictMarketPrior(sample, train)
		continuation := predictContinuation(sample, train, prior)
		addPrediction(aggregates[modelAlwaysFalse], sample, always)
		addPrediction(aggregates[modelMarketPrior], sample, prior)
		addPrediction(aggregates[modelContinuation], sample, continuation)
	}
	alwaysMetrics := computeMetrics(aggregates[modelAlwaysFalse])
	priorMetrics := computeMetrics(aggregates[modelMarketPrior])
	continuationMetrics := computeMetrics(aggregates[modelContinuation])
	promotion, reason := promotionDecision(priorMetrics, continuationMetrics, mode == "walk_forward")
	return report{
		Mode:               mode,
		SampleCount:        len(events),
		EvaluatedCount:     len(aggregates[modelContinuation].Rows),
		WalkForwardEnabled: mode == "walk_forward",
		LeakageGuardPass:   mode == "walk_forward",
		ModelName:          modelContinuation,
		TargetDefinition:   "week1_outperform_day1 = actual_week1_return_pct > actual_day1_return_pct; week1_delta = actual_week1_return_pct - actual_day1_return_pct",
		FeatureFamilies: []string{
			"market_state: recent IPO return, momentum, break-rate",
			"demand_structure: public/margin subscription buckets and divergence",
			"predicted_day1_return_bucket: live-safe heuristic return prediction bucket",
			"issuance_structure: offer size, mechanism, 18C flag",
			"peer_alpha: historical week1_delta from similar earlier IPOs only",
			"high_precision_overlay: offer_price and recent IPO environment rule tuned for precision-first continuation hints",
		},
		FallbackChain:                  []string{"exact_bucket", "market_state+demand+day1_bucket", "demand+offer_size", "demand+day1_bucket", "global_historical_prior", "day1_peak_baseline"},
		SignalMinProbability:           continuationSignalMinProbability,
		SignalMinDelta:                 continuationSignalMinDelta,
		HighPrecisionMinOfferPriceHKD:  highPrecisionMinOfferPriceHKD,
		HighPrecisionMaxRecentReturn:   highPrecisionMaxRecentReturn,
		AlwaysFalseMetrics:             alwaysMetrics,
		MarketPriorMetrics:             priorMetrics,
		ContinuationModelMetrics:       continuationMetrics,
		ContinuationVsPriorDelta:       metricDelta(priorMetrics, continuationMetrics),
		ContinuationVsAlwaysFalseDelta: metricDelta(alwaysMetrics, continuationMetrics),
		PromotionCandidate:             promotion,
		PromotionReason:                reason,
		RecommendedNextAction:          recommendedNextAction(promotion, priorMetrics, continuationMetrics),
		BucketCoverage:                 bucketCoverage(samples),
	}
}

func buildSamples(events []returnEvent) []week1Sample {
	calibrationSamples := hkipo.EnrichCalibrationSamplesByDecision(toCalibrationSamples(events))
	byCode := make(map[string]hkipo.CandidateSnapshot, len(calibrationSamples))
	for _, sample := range calibrationSamples {
		byCode[normalizeCode(sample.Candidate.StockCode)] = sample.Candidate
	}
	out := make([]week1Sample, 0, len(events))
	for _, event := range events {
		candidate := event.Candidate
		if enriched, ok := byCode[normalizeCode(candidate.StockCode)]; ok {
			candidate = enriched
		}
		if event.ListingMS > 0 {
			candidate.AllocationCalibrationListingDate = time.UnixMilli(event.ListingMS).UTC()
		}
		predictedDay1 := hkipo.PredictReturnFromCandidateFeatures(candidate, hkipo.DefaultParams()).ExpectedReturnPct
		publicBucket := demandBucket(candidate.PublicSubscriptionMultiple)
		marginBucket := demandBucket(candidate.MarginSubscriptionMultiple)
		out = append(out, week1Sample{
			DecisionMS:      event.DecisionMS,
			ListingMS:       eventAsOfMS(event),
			StockCode:       normalizeCode(candidate.StockCode),
			Candidate:       candidate,
			Day1ReturnPct:   event.ActualExitReturnPct,
			Week1ReturnPct:  event.ActualWeek1ReturnPct,
			Week1DeltaPct:   event.ActualWeek1ReturnPct - event.ActualExitReturnPct,
			Continuation:    event.ActualWeek1ReturnPct > event.ActualExitReturnPct,
			PredictedDay1:   clipReturn(predictedDay1),
			MarketState:     marketState(candidate),
			PublicBucket:    publicBucket,
			MarginBucket:    marginBucket,
			OfferSizeBucket: offerSizeBucket(candidate.OfferSizeHKD),
		})
	}
	sort.SliceStable(out, func(i, j int) bool {
		if out[i].ListingMS == out[j].ListingMS {
			return out[i].StockCode < out[j].StockCode
		}
		return out[i].ListingMS < out[j].ListingMS
	})
	return out
}

func toCalibrationSamples(events []returnEvent) []hkipo.CalibrationSample {
	out := make([]hkipo.CalibrationSample, 0, len(events))
	for _, event := range events {
		candidate := event.Candidate
		candidate.Sponsors = event.Sponsors
		out = append(out, hkipo.CalibrationSample{
			DecisionMS:     event.DecisionMS,
			Candidate:      candidate,
			Day1ReturnPct:  event.ActualExitReturnPct,
			Week1ReturnPct: event.ActualWeek1ReturnPct,
		})
	}
	return out
}

func trainingSamplesForTarget(samples []week1Sample, target week1Sample, mode string) []week1Sample {
	out := make([]week1Sample, 0, len(samples))
	for _, sample := range samples {
		if normalizeCode(sample.StockCode) == normalizeCode(target.StockCode) {
			continue
		}
		if mode == "walk_forward" && target.ListingMS > 0 && sample.ListingMS >= target.ListingMS {
			continue
		}
		out = append(out, sample)
	}
	return out
}

func predictMarketPrior(target week1Sample, train []week1Sample) prediction {
	levels := []struct {
		Name       string
		MinSamples int
	}{
		{Name: "exact_bucket", MinSamples: 5},
		{Name: "market_state_demand_day1", MinSamples: 8},
		{Name: "demand_size", MinSamples: 8},
		{Name: "demand_day1", MinSamples: 10},
		{Name: "global_historical_prior", MinSamples: 15},
	}
	for _, level := range levels {
		stats := summarizeWeek1(filterByLevel(train, target, level.Name))
		if stats.Count < level.MinSamples {
			continue
		}
		return predictionFromStats(modelMarketPrior, target, stats, level.Name, "")
	}
	stats := summarizeWeek1(train)
	if stats.Count > 0 {
		return predictionFromStats(modelMarketPrior, target, stats, "global_historical_prior", "global_historical_prior")
	}
	return prediction{
		Model:             modelMarketPrior,
		Probability:       0,
		PredictedDeltaPct: -0.01,
		PredictedWeek1Pct: clipReturn(target.PredictedDay1 - 0.01),
		Signal:            "day1_peak_likely",
		Confidence:        "low",
		BucketLevel:       "day1_peak_baseline",
		Fallback:          "no_history",
		Reason:            "no historical week1 samples; fallback day1 peak baseline",
	}
}

func predictContinuation(target week1Sample, train []week1Sample, prior prediction) prediction {
	const minPeers = 20
	const targetPeers = 80.0
	var weightedDeltaSum float64
	var weightedContinuationSum float64
	var weightSum float64
	var peers int
	for _, sample := range train {
		weight := peerWeight(target, sample)
		if weight <= 0 {
			continue
		}
		weightedDeltaSum += sample.Week1DeltaPct * weight
		if sample.Continuation {
			weightedContinuationSum += weight
		}
		weightSum += weight
		peers++
	}
	if peers < minPeers || weightSum <= 0 {
		prior.Model = modelContinuation
		prior.Fallback = "insufficient_peers"
		prior.PeerCount = peers
		prior.Reason = prior.Reason + "; continuation peer overlay disabled: insufficient_peers"
		return prior
	}
	shrink := math.Min(1, float64(peers)/targetPeers)
	peerDelta := weightedDeltaSum / weightSum
	peerProb := weightedContinuationSum / weightSum
	predictedDelta := prior.PredictedDeltaPct*(1-0.55*shrink) + peerDelta*(0.55*shrink)
	probability := prior.Probability*(1-0.45*shrink) + peerProb*(0.45*shrink)
	predictedDelta = clamp(predictedDelta, -0.60, 0.80)
	probability = clamp(probability, 0.01, 0.99)
	if prior.Signal == "continuation_likely" && (probability < prior.Probability || predictedDelta < prior.PredictedDeltaPct) {
		probability = prior.Probability
		predictedDelta = prior.PredictedDeltaPct
	}
	if prior.Signal == "day1_peak_likely" && probability < 0.65 {
		probability = math.Min(probability, prior.Probability)
		predictedDelta = math.Min(predictedDelta, prior.PredictedDeltaPct)
	}
	if ok, reason := highPrecisionContinuationRule(target); ok {
		probability = math.Max(probability, 0.82)
		predictedDelta = math.Max(predictedDelta, 0.04)
		prior.BucketLevel = "high_precision_overlay"
		prior.Reason = prior.Reason + "; " + reason
	}
	out := prediction{
		Model:             modelContinuation,
		Probability:       probability,
		PredictedDeltaPct: predictedDelta,
		PredictedWeek1Pct: clipReturn(target.PredictedDay1 + predictedDelta),
		Signal:            signalFor(probability, predictedDelta),
		Confidence:        confidenceFor(peers, probability),
		BucketLevel:       prior.BucketLevel + "+peer_alpha",
		SampleCount:       prior.SampleCount,
		PeerCount:         peers,
		Shrink:            shrink,
		Reason: fmt.Sprintf("prior_level=%s prior_prob=%.4f peer_prob=%.4f peer_delta=%.4f shrink=%.4f",
			prior.BucketLevel, prior.Probability, peerProb, peerDelta, shrink),
	}
	return out
}

func filterByLevel(samples []week1Sample, target week1Sample, level string) []week1Sample {
	out := make([]week1Sample, 0, len(samples))
	for _, sample := range samples {
		switch level {
		case "exact_bucket":
			if week1ExactKey(sample) == week1ExactKey(target) {
				out = append(out, sample)
			}
		case "market_state_demand_day1":
			if sample.MarketState == target.MarketState &&
				sample.PublicBucket == target.PublicBucket &&
				day1ReturnBucket(sample.PredictedDay1) == day1ReturnBucket(target.PredictedDay1) {
				out = append(out, sample)
			}
		case "demand_day1":
			if sample.PublicBucket == target.PublicBucket &&
				day1ReturnBucket(sample.PredictedDay1) == day1ReturnBucket(target.PredictedDay1) {
				out = append(out, sample)
			}
		case "demand_size":
			if sample.PublicBucket == target.PublicBucket &&
				sample.OfferSizeBucket == target.OfferSizeBucket {
				out = append(out, sample)
			}
		case "global_historical_prior":
			out = append(out, sample)
		}
	}
	return out
}

func predictionFromStats(model string, target week1Sample, stats bucketStats, level, fallback string) prediction {
	delta := 0.65*stats.MedianDelta + 0.35*stats.TrimmedMeanDelta
	probability := clamp(stats.ContinuationRate, 0.01, 0.99)
	return prediction{
		Model:             model,
		Probability:       probability,
		PredictedDeltaPct: delta,
		PredictedWeek1Pct: clipReturn(target.PredictedDay1 + delta),
		Signal:            signalFor(probability, delta),
		Confidence:        confidenceFor(stats.Count, probability),
		BucketLevel:       level,
		SampleCount:       stats.Count,
		Fallback:          fallback,
		Reason: fmt.Sprintf("bucket=%s sample_count=%d continuation_rate=%.4f median_delta=%.4f trimmed_mean_delta=%.4f",
			level, stats.Count, stats.ContinuationRate, stats.MedianDelta, stats.TrimmedMeanDelta),
	}
}

func summarizeWeek1(samples []week1Sample) bucketStats {
	if len(samples) == 0 {
		return bucketStats{}
	}
	deltas := make([]float64, 0, len(samples))
	var continuationCount int
	var deltaSum, week1Sum float64
	for _, sample := range samples {
		deltas = append(deltas, sample.Week1DeltaPct)
		deltaSum += sample.Week1DeltaPct
		week1Sum += sample.Week1ReturnPct
		if sample.Continuation {
			continuationCount++
		}
	}
	sort.Float64s(deltas)
	return bucketStats{
		Count:            len(samples),
		ContinuationRate: float64(continuationCount) / float64(len(samples)),
		MeanDelta:        deltaSum / float64(len(samples)),
		MedianDelta:      quantile(deltas, 0.50),
		TrimmedMeanDelta: trimmedMean(deltas, 0.10),
		MeanWeek1Return:  week1Sum / float64(len(samples)),
	}
}

func peerWeight(target, sample week1Sample) float64 {
	weight := 1.0
	if target.MarketState != sample.MarketState {
		weight *= 0.50
	}
	if target.PublicBucket != sample.PublicBucket {
		weight *= 0.55
	}
	if target.MarginBucket != sample.MarginBucket {
		weight *= 0.75
	}
	if target.OfferSizeBucket != sample.OfferSizeBucket {
		weight *= 0.75
	}
	if day1ReturnBucket(target.PredictedDay1) != day1ReturnBucket(sample.PredictedDay1) {
		weight *= 0.65
	}
	if mechanismBucket(target.Candidate) != mechanismBucket(sample.Candidate) {
		weight *= 0.80
	}
	publicDistance := math.Abs(safeLog1p(target.Candidate.PublicSubscriptionMultiple) - safeLog1p(sample.Candidate.PublicSubscriptionMultiple))
	marginDistance := math.Abs(safeLog1p(target.Candidate.MarginSubscriptionMultiple) - safeLog1p(sample.Candidate.MarginSubscriptionMultiple))
	day1Distance := math.Abs(target.PredictedDay1 - sample.PredictedDay1)
	weight *= 1 / (1 + publicDistance)
	weight *= 1 / (1 + marginDistance*0.75)
	weight *= 1 / (1 + day1Distance*3)
	if target.ListingMS > 0 && sample.ListingMS > 0 && target.ListingMS > sample.ListingMS {
		months := float64(target.ListingMS-sample.ListingMS) / (1000 * 60 * 60 * 24 * 30.4375)
		weight *= 1 / (1 + months/12)
	}
	return weight
}

func addPrediction(agg *modelAggregate, sample week1Sample, pred prediction) {
	agg.Rows = append(agg.Rows, scoredRow{
		StockCode:          sample.StockCode,
		ListingMS:          sample.ListingMS,
		ActualDay1Pct:      sample.Day1ReturnPct,
		ActualWeek1Pct:     sample.Week1ReturnPct,
		ActualDeltaPct:     sample.Week1DeltaPct,
		ActualContinuation: sample.Continuation,
		Prediction:         pred,
	})
	if pred.BucketLevel != "" {
		agg.LevelCounts[pred.BucketLevel]++
	}
	if pred.Fallback != "" {
		agg.FallbackCount++
		agg.FallbackReasons[pred.Fallback]++
	} else {
		agg.ActiveCount++
	}
	agg.PeerCountSum += pred.PeerCount
	agg.ShrinkSum += pred.Shrink
}

func computeMetrics(agg *modelAggregate) modelMetrics {
	rows := agg.Rows
	if len(rows) == 0 {
		return modelMetrics{}
	}
	actualDeltas := make([]float64, len(rows))
	for i, row := range rows {
		actualDeltas[i] = row.ActualDeltaPct
	}
	topThreshold := quantile(actualDeltas, 0.90)
	var actualPositive, predictedPositive, truePositive int
	var actualNegative, predictedNegative, trueNegative int
	var correct int
	var deltaAbsSum, week1AbsSum float64
	var probabilitySum, predDeltaSum, actualDeltaSum float64
	var topActual, topCaptured int
	var day1PeakCount, avoidedDay1Peak int
	for _, row := range rows {
		predPositive := row.Prediction.Signal == "continuation_likely"
		if row.ActualContinuation {
			actualPositive++
		} else {
			actualNegative++
			day1PeakCount++
		}
		if predPositive {
			predictedPositive++
			if row.ActualContinuation {
				truePositive++
			}
		} else {
			predictedNegative++
			if !row.ActualContinuation {
				trueNegative++
				avoidedDay1Peak++
			}
		}
		if predPositive == row.ActualContinuation {
			correct++
		}
		deltaAbsSum += math.Abs(row.Prediction.PredictedDeltaPct - row.ActualDeltaPct)
		week1AbsSum += math.Abs(row.Prediction.PredictedWeek1Pct - row.ActualWeek1Pct)
		probabilitySum += row.Prediction.Probability
		predDeltaSum += row.Prediction.PredictedDeltaPct
		actualDeltaSum += row.ActualDeltaPct
		if row.ActualDeltaPct >= topThreshold {
			topActual++
			if predPositive {
				topCaptured++
			}
		}
	}
	precision := safeRatio(float64(truePositive), float64(predictedPositive))
	recall := safeRatio(float64(truePositive), float64(actualPositive))
	return modelMetrics{
		Count:                        len(rows),
		ContinuationRate:             safeRatio(float64(actualPositive), float64(len(rows))),
		PredictedContinuationRate:    safeRatio(float64(predictedPositive), float64(len(rows))),
		Precision:                    precision,
		Recall:                       recall,
		F1:                           safeRatio(2*precision*recall, precision+recall),
		Accuracy:                     safeRatio(float64(correct), float64(len(rows))),
		NegativePrecision:            safeRatio(float64(trueNegative), float64(predictedNegative)),
		DeltaMAE:                     deltaAbsSum / float64(len(rows)),
		Week1ReturnMAE:               week1AbsSum / float64(len(rows)),
		TopDecileContinuationCapture: safeRatio(float64(topCaptured), float64(topActual)),
		Day1PeakAvoidanceRate:        safeRatio(float64(avoidedDay1Peak), float64(day1PeakCount)),
		MeanPredictedProbability:     probabilitySum / float64(len(rows)),
		MeanPredictedDeltaPct:        predDeltaSum / float64(len(rows)),
		MeanActualDeltaPct:           actualDeltaSum / float64(len(rows)),
		ActiveCount:                  agg.ActiveCount,
		FallbackCount:                agg.FallbackCount,
		AvgPeerCount:                 safeRatio(float64(agg.PeerCountSum), float64(maxInt(1, len(rows)))),
		AvgShrink:                    safeRatio(agg.ShrinkSum, float64(maxInt(1, len(rows)))),
		FallbackReasons:              agg.FallbackReasons,
	}
}

func promotionDecision(prior, challenger modelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if challenger.Precision < 0.75 {
		reasons = append(reasons, "precision_below_75pct")
	}
	if challenger.Recall < 0.05 {
		reasons = append(reasons, "recall_below_5pct")
	}
	if challenger.TopDecileContinuationCapture+1e-9 < prior.TopDecileContinuationCapture {
		reasons = append(reasons, "top_decile_capture_below_market_prior")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "high_precision_continuation_guard_pass"
}

func recommendedNextAction(promotion bool, prior, challenger modelMetrics) string {
	if promotion {
		return "promote_week1_continuation_signal_to_live_research_page"
	}
	if challenger.F1 > prior.F1 || challenger.TopDecileContinuationCapture > prior.TopDecileContinuationCapture {
		return "keep_as_research_signal_and_tune_thresholds"
	}
	return "keep_market_prior_and_collect_more_week1_samples"
}

func metricDelta(base, next modelMetrics) map[string]float64 {
	return map[string]float64{
		"precision_delta":                next.Precision - base.Precision,
		"recall_delta":                   next.Recall - base.Recall,
		"f1_delta":                       next.F1 - base.F1,
		"delta_mae_delta":                next.DeltaMAE - base.DeltaMAE,
		"week1_return_mae_delta":         next.Week1ReturnMAE - base.Week1ReturnMAE,
		"top_decile_capture_delta":       next.TopDecileContinuationCapture - base.TopDecileContinuationCapture,
		"day1_peak_avoidance_rate_delta": next.Day1PeakAvoidanceRate - base.Day1PeakAvoidanceRate,
	}
}

func bucketCoverage(samples []week1Sample) []bucketCoverageSummary {
	counts := map[string]int{}
	for _, sample := range samples {
		counts[week1ExactKey(sample)]++
	}
	out := make([]bucketCoverageSummary, 0, len(counts))
	for bucket, count := range counts {
		out = append(out, bucketCoverageSummary{Bucket: bucket, Count: count})
	}
	sort.SliceStable(out, func(i, j int) bool {
		if out[i].Count == out[j].Count {
			return out[i].Bucket < out[j].Bucket
		}
		return out[i].Count > out[j].Count
	})
	if len(out) > 20 {
		out = out[:20]
	}
	return out
}

func week1ExactKey(sample week1Sample) string {
	return strings.Join([]string{
		sample.MarketState,
		sample.PublicBucket,
		sample.MarginBucket,
		day1ReturnBucket(sample.PredictedDay1),
		sample.OfferSizeBucket,
		mechanismBucket(sample.Candidate),
	}, ":")
}

func signalFor(probability, delta float64) string {
	switch {
	case probability >= continuationSignalMinProbability && delta > continuationSignalMinDelta:
		return "continuation_likely"
	case probability <= 0.35 || delta < -0.03:
		return "day1_peak_likely"
	default:
		return "uncertain"
	}
}

func highPrecisionContinuationRule(sample week1Sample) (bool, string) {
	if sample.Candidate.OfferPriceHKD >= highPrecisionMinOfferPriceHKD && sample.Candidate.RecentIPOAvgReturn <= highPrecisionMaxRecentReturn {
		return true, fmt.Sprintf("high_precision_overlay=offer_price_hkd>=%.2f and recent_ipo_avg_return<=%.2f%%", highPrecisionMinOfferPriceHKD, highPrecisionMaxRecentReturn*100)
	}
	if sample.Candidate.RecentIPOBreakRate >= 0.25 && sample.Candidate.OneLotSuccessRate <= 0.01 {
		return true, "high_precision_overlay=recent_ipo_break_rate>=25% and one_lot_success_rate<=1%"
	}
	return false, ""
}

func confidenceFor(sampleCount int, probability float64) string {
	if sampleCount >= 80 && (probability >= 0.65 || probability <= 0.25) {
		return "high"
	}
	if sampleCount >= 30 {
		return "medium"
	}
	return "low"
}

func day1ReturnBucket(v float64) string {
	switch {
	case v >= 0.50:
		return "very_high_day1"
	case v >= 0.20:
		return "high_day1"
	case v >= 0.05:
		return "modest_positive_day1"
	case v >= -0.05:
		return "flat_day1"
	default:
		return "negative_day1"
	}
}

func demandBucket(multiple float64) string {
	switch {
	case multiple >= 2800:
		return "extreme"
	case multiple >= 750:
		return "high"
	case multiple >= 140:
		return "mid"
	case multiple > 0:
		return "low"
	default:
		return "unknown"
	}
}

func marketState(candidate hkipo.CandidateSnapshot) string {
	if candidate.RecentIPOAvgReturn >= 0.20 || candidate.RecentIPOMomentum >= 0.10 {
		return "hot"
	}
	if candidate.RecentIPOAvgReturn <= -0.05 || candidate.RecentIPOBreakRate >= 0.45 || candidate.RecentIPOMomentum <= -0.05 {
		return "cold"
	}
	return "neutral"
}

func offerSizeBucket(offerSizeHKD float64) string {
	switch {
	case offerSizeHKD >= 5_000_000_000:
		return "large"
	case offerSizeHKD >= 500_000_000:
		return "medium"
	default:
		return "small"
	}
}

func mechanismBucket(candidate hkipo.CandidateSnapshot) string {
	if candidate.IsSpecialist18C {
		return "specialist_18c"
	}
	switch strings.ToLower(strings.TrimSpace(candidate.AllocationMechanism)) {
	case "mechanism_b":
		return "mechanism_b"
	case "mechanism_a":
		return "mechanism_a"
	default:
		return "unknown"
	}
}

func eventAsOfMS(event returnEvent) int64 {
	if event.ListingMS > 0 {
		return event.ListingMS
	}
	if event.DecisionMS > 0 {
		return event.DecisionMS
	}
	return event.DataAsOfMS
}

func safeLog1p(v float64) float64 {
	if v <= 0 {
		return 0
	}
	return math.Log1p(v)
}

func clipReturn(v float64) float64 {
	return clamp(v, -1.5, 4.0)
}

func clamp(v, lo, hi float64) float64 {
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}

func quantile(values []float64, q float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sorted := append([]float64(nil), values...)
	sort.Float64s(sorted)
	if len(sorted) == 1 {
		return sorted[0]
	}
	q = math.Max(0, math.Min(1, q))
	pos := q * float64(len(sorted)-1)
	lo := int(math.Floor(pos))
	hi := int(math.Ceil(pos))
	if lo == hi {
		return sorted[lo]
	}
	weight := pos - float64(lo)
	return sorted[lo]*(1-weight) + sorted[hi]*weight
}

func trimmedMean(sorted []float64, trimPct float64) float64 {
	if len(sorted) == 0 {
		return 0
	}
	trim := int(math.Floor(float64(len(sorted)) * trimPct))
	if trim*2 >= len(sorted) {
		trim = 0
	}
	values := sorted[trim : len(sorted)-trim]
	sum := 0.0
	for _, value := range values {
		sum += value
	}
	return sum / float64(len(values))
}

func safeRatio(num, denom float64) float64 {
	if denom == 0 {
		return 0
	}
	return num / denom
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}

func normalizeCode(code string) string {
	code = strings.TrimSpace(code)
	code = strings.TrimPrefix(code, "HK")
	for len(code) < 5 && code != "" {
		code = "0" + code
	}
	return code
}

func writeFile(path string, data []byte) error {
	if err := os.MkdirAll(filepathDir(path), 0o755); err != nil {
		return err
	}
	return os.WriteFile(path, data, 0o644)
}

func filepathDir(path string) string {
	idx := strings.LastIndex(path, string(os.PathSeparator))
	if idx < 0 {
		return "."
	}
	return path[:idx]
}

func printMetrics(name string, metrics modelMetrics) {
	fmt.Printf("%s count=%d precision=%.4f recall=%.4f f1=%.4f accuracy=%.4f delta_mae=%.4f top_decile_capture=%.4f day1_peak_avoidance=%.4f\n",
		name, metrics.Count, metrics.Precision, metrics.Recall, metrics.F1, metrics.Accuracy, metrics.DeltaMAE, metrics.TopDecileContinuationCapture, metrics.Day1PeakAvoidanceRate)
}

func renderMarkdown(report report) string {
	var b strings.Builder
	b.WriteString("# HKIPO Week1 Continuation Model Evaluation\n\n")
	b.WriteString("## Executive Summary\n\n")
	b.WriteString(fmt.Sprintf("- mode: %s\n", report.Mode))
	b.WriteString(fmt.Sprintf("- evaluated_count: %d\n", report.EvaluatedCount))
	b.WriteString(fmt.Sprintf("- leakage_guard_pass: %t\n", report.LeakageGuardPass))
	b.WriteString(fmt.Sprintf("- promotion_candidate: %t\n", report.PromotionCandidate))
	b.WriteString(fmt.Sprintf("- promotion_reason: %s\n", report.PromotionReason))
	b.WriteString(fmt.Sprintf("- recommended_next_action: %s\n\n", report.RecommendedNextAction))
	b.WriteString("## Tuned Signal Thresholds\n\n")
	b.WriteString(fmt.Sprintf("- signal_min_probability: %.4f\n", report.SignalMinProbability))
	b.WriteString(fmt.Sprintf("- signal_min_delta: %.4f\n", report.SignalMinDelta))
	b.WriteString(fmt.Sprintf("- high_precision_min_offer_price_hkd: %.2f\n", report.HighPrecisionMinOfferPriceHKD))
	b.WriteString(fmt.Sprintf("- high_precision_max_recent_return: %.4f\n\n", report.HighPrecisionMaxRecentReturn))
	b.WriteString("## Target\n\n")
	b.WriteString(fmt.Sprintf("- %s\n\n", report.TargetDefinition))
	b.WriteString("## Feature Families\n\n")
	for _, feature := range report.FeatureFamilies {
		b.WriteString(fmt.Sprintf("- %s\n", feature))
	}
	b.WriteString("\n## Fallback Chain\n\n")
	for _, item := range report.FallbackChain {
		b.WriteString(fmt.Sprintf("- %s\n", item))
	}
	b.WriteString("\n## Metrics\n\n")
	b.WriteString("| model | precision | recall | f1 | accuracy | delta_mae | week1_mae | top_decile_capture | day1_peak_avoidance |\n")
	b.WriteString("|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	writeMetricRow(&b, modelAlwaysFalse, report.AlwaysFalseMetrics)
	writeMetricRow(&b, modelMarketPrior, report.MarketPriorMetrics)
	writeMetricRow(&b, modelContinuation, report.ContinuationModelMetrics)
	b.WriteString("\n## Model Diagnostics\n\n")
	b.WriteString(fmt.Sprintf("- active_count: %d\n", report.ContinuationModelMetrics.ActiveCount))
	b.WriteString(fmt.Sprintf("- fallback_count: %d\n", report.ContinuationModelMetrics.FallbackCount))
	b.WriteString(fmt.Sprintf("- avg_peer_count: %.2f\n", report.ContinuationModelMetrics.AvgPeerCount))
	b.WriteString(fmt.Sprintf("- avg_shrink: %.4f\n", report.ContinuationModelMetrics.AvgShrink))
	b.WriteString(fmt.Sprintf("- fallback_reasons: %v\n\n", report.ContinuationModelMetrics.FallbackReasons))
	b.WriteString("## Top Bucket Coverage\n\n")
	b.WriteString("| bucket | count |\n")
	b.WriteString("|---|---:|\n")
	for _, item := range report.BucketCoverage {
		b.WriteString(fmt.Sprintf("| %s | %d |\n", item.Bucket, item.Count))
	}
	b.WriteString("\n## Leakage Guard\n\n")
	if report.WalkForwardEnabled {
		b.WriteString("- walk_forward mode uses only earlier listing_date samples and excludes the same stock_code.\n")
	} else {
		b.WriteString("- ordinary mode is diagnostic only; promotion decisions should use walk_forward mode.\n")
	}
	return b.String()
}

func writeMetricRow(b *strings.Builder, name string, metrics modelMetrics) {
	b.WriteString(fmt.Sprintf("| %s | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f |\n",
		name,
		metrics.Precision,
		metrics.Recall,
		metrics.F1,
		metrics.Accuracy,
		metrics.DeltaMAE,
		metrics.Week1ReturnMAE,
		metrics.TopDecileContinuationCapture,
		metrics.Day1PeakAvoidanceRate,
	))
}
