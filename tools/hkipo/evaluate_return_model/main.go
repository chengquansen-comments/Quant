package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"

	"quantsaas/internal/strategies/hkipo"
)

const (
	modelCurrent    = "current_production_return_model"
	modelRule       = "simple_rule_baseline"
	modelMarket     = "market_bucket_baseline"
	modelChallenger = "return_residual_challenger"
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

type batch struct {
	DecisionMS int64
	AsOfMS     int64
	Events     []returnEvent
}

type modelPrediction struct {
	Model           string
	Source          string
	PredictedReturn float64
	LossProbability float64
	Neighbors       int
	WeightSum       float64
	Shrink          float64
	Fallback        string
}

type modelRow struct {
	DecisionMS       int64
	ListingMS        int64
	StockCode        string
	PredictedReturn  float64
	ActualReturn     float64
	PredictedEVHKD   float64
	ActualEVHKD      float64
	PredictedNetHKD  float64
	ActualNetHKD     float64
	ProfitableActual bool
	LossActual       bool
}

type modelBatch struct {
	DecisionMS   int64
	StockCodes   []string
	PredictedEVs []float64
	ActualEVs    []float64
}

type modelAggregate struct {
	Rows            []modelRow
	Batches         []modelBatch
	ActiveCount     int
	FallbackCount   int
	AvgNeighbors    float64
	AvgShrink       float64
	FallbackReasons map[string]int
}

type returnModelMetrics struct {
	Count                     int            `json:"count"`
	ReturnMAE                 float64        `json:"return_mae"`
	ReturnRMSE                float64        `json:"return_rmse"`
	DirectionAccuracy         float64        `json:"direction_accuracy"`
	PositivePrecision         float64        `json:"positive_precision"`
	NegativePrecision         float64        `json:"negative_precision"`
	TailLossCapture           float64        `json:"tail_loss_capture"`
	TopQuantileReturnError    float64        `json:"top_quantile_return_error"`
	EVRankCorrelation         float64        `json:"ev_rank_correlation"`
	PredictedEVErrorHKD       float64        `json:"predicted_ev_error_hkd"`
	ExpectedNetProfitErrorHKD float64        `json:"expected_net_profit_error_hkd"`
	TopKEVHitRate             float64        `json:"top_k_ev_hit_rate"`
	ProfitableIPORecall       float64        `json:"profitable_ipo_recall"`
	LossIPOAvoidanceRate      float64        `json:"loss_ipo_avoidance_rate"`
	MeanPredictedReturn       float64        `json:"mean_predicted_return"`
	MeanActualReturn          float64        `json:"mean_actual_return"`
	ActiveCount               int            `json:"active_count,omitempty"`
	FallbackCount             int            `json:"fallback_count,omitempty"`
	AvgNeighbors              float64        `json:"avg_neighbors,omitempty"`
	AvgShrink                 float64        `json:"avg_shrink,omitempty"`
	FallbackReasons           map[string]int `json:"fallback_reasons,omitempty"`
}

type returnModelReport struct {
	Mode                              string             `json:"mode"`
	SampleCount                       int                `json:"sample_count"`
	TrainMinSamples                   int                `json:"train_min_samples"`
	WalkForwardEnabled                bool               `json:"walk_forward_enabled"`
	LeakageGuardPass                  bool               `json:"leakage_guard_pass"`
	ReturnPredictionEntrypoint        string             `json:"return_prediction_entrypoint"`
	ReturnPredictionFeatures          []string           `json:"return_prediction_features"`
	ReturnPredictionSource            string             `json:"return_prediction_source"`
	ReturnPredictionLeakageRisk       string             `json:"return_prediction_leakage_risk"`
	ReturnPredictionLiveSafe          bool               `json:"return_prediction_live_safe"`
	CurrentModelMetrics               returnModelMetrics `json:"current_model_metrics"`
	RuleBaselineMetrics               returnModelMetrics `json:"rule_baseline_metrics"`
	MarketBucketBaselineMetrics       returnModelMetrics `json:"market_bucket_baseline_metrics"`
	ReturnResidualChallengerMetrics   returnModelMetrics `json:"return_residual_challenger_metrics"`
	ChallengerVsCurrentImprovementPct float64            `json:"challenger_vs_current_improvement_pct"`
	ChallengerVsRuleImprovementPct    float64            `json:"challenger_vs_rule_improvement_pct"`
	PromotionCandidate                bool               `json:"promotion_candidate"`
	PromotionReason                   string             `json:"promotion_reason"`
}

func main() {
	inputPath := flag.String("input", "data/hkipo_recent_events.json", "event JSON path")
	allocationPath := flag.String("allocation", "data/hkipo/allocation_ladder_results.tsv", "allocation ladder TSV path")
	mdPath := flag.String("md", "data/hkipo/return_model_evaluation_report.md", "markdown report output path")
	jsonPath := flag.String("json", "data/hkipo/return_model_evaluation_summary.json", "json summary output path")
	mode := flag.String("mode", "ordinary", "evaluation mode: ordinary or walk_forward")
	flag.Parse()

	report, err := run(*inputPath, *allocationPath, *mode)
	if err != nil {
		fmt.Fprintf(os.Stderr, "evaluate return model: %v\n", err)
		os.Exit(1)
	}
	if err := writeFile(*mdPath, []byte(renderMarkdown(report))); err != nil {
		fmt.Fprintf(os.Stderr, "evaluate return model: %v\n", err)
		os.Exit(1)
	}
	jsonBytes, err := json.MarshalIndent(report, "", "  ")
	if err != nil {
		fmt.Fprintf(os.Stderr, "evaluate return model: %v\n", err)
		os.Exit(1)
	}
	jsonBytes = append(jsonBytes, '\n')
	if err := writeFile(*jsonPath, jsonBytes); err != nil {
		fmt.Fprintf(os.Stderr, "evaluate return model: %v\n", err)
		os.Exit(1)
	}

	fmt.Printf("mode=%s sample_count=%d leakage_guard_pass=%t promotion_candidate=%t promotion_reason=%s\n",
		report.Mode, report.SampleCount, report.LeakageGuardPass, report.PromotionCandidate, report.PromotionReason)
	printMetrics("current", report.CurrentModelMetrics)
	printMetrics("rule_baseline", report.RuleBaselineMetrics)
	printMetrics("market_bucket", report.MarketBucketBaselineMetrics)
	printMetrics("challenger", report.ReturnResidualChallengerMetrics)
	fmt.Printf("wrote %s\n", *mdPath)
	fmt.Printf("wrote %s\n", *jsonPath)
}

func run(inputPath, allocationPath, mode string) (returnModelReport, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return returnModelReport{}, err
	}
	if len(events) < 20 {
		return returnModelReport{}, fmt.Errorf("at least 20 events are required")
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return returnModelReport{}, err
	}
	report := evaluate(events, allocationSamples, mode)
	return report, nil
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
		event.Candidate.StockCode = normalizeCode(event.Candidate.StockCode)
		event.Candidate.Sponsors = event.Sponsors
		out = append(out, event)
	}
	sort.SliceStable(out, func(i, j int) bool {
		if eventAsOfMS(out[i]) == eventAsOfMS(out[j]) {
			if out[i].DecisionMS == out[j].DecisionMS {
				return out[i].Candidate.StockCode < out[j].Candidate.StockCode
			}
			return out[i].DecisionMS < out[j].DecisionMS
		}
		return eventAsOfMS(out[i]) < eventAsOfMS(out[j])
	})
	return out, nil
}

func loadAllocationSamples(path string) ([]hkipo.AllocationCalibrationSample, error) {
	file, err := os.Open(path)
	if err != nil {
		if os.IsNotExist(err) {
			return nil, nil
		}
		return nil, fmt.Errorf("open allocation TSV %q: %w", path, err)
	}
	defer file.Close()
	results, _, err := hkipo.ParseAllocationLadderResultsTSV(file)
	if err != nil {
		return nil, fmt.Errorf("parse allocation TSV: %w", err)
	}
	return hkipo.BuildAllocationCalibrationSamplesFromLadders(results), nil
}

func evaluate(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, mode string) returnModelReport {
	if strings.TrimSpace(mode) == "" {
		mode = "ordinary"
	}
	batches := groupBatches(events)
	aggregate := map[string]*modelAggregate{
		modelCurrent:    {FallbackReasons: map[string]int{}},
		modelRule:       {FallbackReasons: map[string]int{}},
		modelMarket:     {FallbackReasons: map[string]int{}},
		modelChallenger: {FallbackReasons: map[string]int{}},
	}
	overallCalibrated, _ := hkipo.Calibrate(toCalibrationSamples(events), hkipo.CalibrationOptions{})
	introspection := hkipo.InspectReturnPredictionModel(hkipo.Params{Config: overallCalibrated.Params.Config})
	allocationProvider := hkipo.StaticAllocationCalibrationProvider{Samples: allocationSamples}
	trainMinSamples := 20

	for _, batch := range batches {
		trainEvents := trainingEventsForBatch(events, batch, mode)
		trainSamples := hkipo.EnrichCalibrationSamplesByDecision(toCalibrationSamples(trainEvents))
		currentParams, currentFallback := trainCurrentParams(trainSamples)
		rawBatchCandidates := make([]hkipo.CandidateSnapshot, len(batch.Events))
		for i, event := range batch.Events {
			candidate := event.Candidate
			candidate.AllocationCalibrationListingDate = msToTime(eventAsOfMS(event))
			candidate.AllocationCalibrationSamples = allocationProvider.SamplesBefore(candidate.AllocationCalibrationListingDate)
			rawBatchCandidates[i] = candidate
		}
		enriched := hkipo.EnrichCandidatesWithSponsorHistory(rawBatchCandidates, trainSamples)
		enriched = hkipo.EnrichBatchCandidateFeatures(enriched)
		for i := range enriched {
			enriched[i].AllocationCalibrationListingDate = rawBatchCandidates[i].AllocationCalibrationListingDate
			enriched[i].AllocationCalibrationSamples = allocationProvider.SamplesBefore(enriched[i].AllocationCalibrationListingDate)
		}

		currentBatch := makeModelBatch(batch.DecisionMS)
		ruleBatch := makeModelBatch(batch.DecisionMS)
		marketBatch := makeModelBatch(batch.DecisionMS)
		challengerBatch := makeModelBatch(batch.DecisionMS)
		for i, event := range batch.Events {
			candidate := enriched[i]
			actualReturn := event.ActualExitReturnPct
			currentPrediction := hkipo.PredictReturnFromCandidateFeatures(candidate, currentParams)
			rulePrediction := hkipo.PredictReturnFromCandidateFeatures(candidate, hkipo.DefaultParams())
			marketPrediction := predictMarketBucketBaseline(candidate, trainSamples)
			challengerPrediction := predictResidualChallenger(candidate, rulePrediction.ExpectedReturnPct, trainSamples, batch.AsOfMS)

			if currentFallback != "" {
				aggregate[modelCurrent].FallbackReasons[currentFallback]++
			}
			updateAggregateMeta(aggregate[modelCurrent], modelPrediction{Model: modelCurrent, Source: currentPrediction.Source, Fallback: currentFallback})
			updateAggregateMeta(aggregate[modelRule], modelPrediction{Model: modelRule, Source: rulePrediction.Source})
			updateAggregateMeta(aggregate[modelMarket], marketPrediction)
			updateAggregateMeta(aggregate[modelChallenger], challengerPrediction)

			exposure := allocationExposureHKD(candidate)
			fixedFee := hkipo.FixedApplicationFeeHKD(hkipo.DefaultParams())
			tradingFee := exposure * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))

			currentRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, currentPrediction.ExpectedReturnPct, actualReturn, exposure, fixedFee, tradingFee)
			ruleRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, rulePrediction.ExpectedReturnPct, actualReturn, exposure, fixedFee, tradingFee)
			marketRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, marketPrediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
			challengerRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, challengerPrediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)

			aggregate[modelCurrent].Rows = append(aggregate[modelCurrent].Rows, currentRow)
			aggregate[modelRule].Rows = append(aggregate[modelRule].Rows, ruleRow)
			aggregate[modelMarket].Rows = append(aggregate[modelMarket].Rows, marketRow)
			aggregate[modelChallenger].Rows = append(aggregate[modelChallenger].Rows, challengerRow)

			currentBatch.StockCodes = append(currentBatch.StockCodes, candidate.StockCode)
			currentBatch.PredictedEVs = append(currentBatch.PredictedEVs, currentRow.PredictedEVHKD)
			currentBatch.ActualEVs = append(currentBatch.ActualEVs, currentRow.ActualEVHKD)
			ruleBatch.StockCodes = append(ruleBatch.StockCodes, candidate.StockCode)
			ruleBatch.PredictedEVs = append(ruleBatch.PredictedEVs, ruleRow.PredictedEVHKD)
			ruleBatch.ActualEVs = append(ruleBatch.ActualEVs, ruleRow.ActualEVHKD)
			marketBatch.StockCodes = append(marketBatch.StockCodes, candidate.StockCode)
			marketBatch.PredictedEVs = append(marketBatch.PredictedEVs, marketRow.PredictedEVHKD)
			marketBatch.ActualEVs = append(marketBatch.ActualEVs, marketRow.ActualEVHKD)
			challengerBatch.StockCodes = append(challengerBatch.StockCodes, candidate.StockCode)
			challengerBatch.PredictedEVs = append(challengerBatch.PredictedEVs, challengerRow.PredictedEVHKD)
			challengerBatch.ActualEVs = append(challengerBatch.ActualEVs, challengerRow.ActualEVHKD)
		}
		aggregate[modelCurrent].Batches = append(aggregate[modelCurrent].Batches, currentBatch)
		aggregate[modelRule].Batches = append(aggregate[modelRule].Batches, ruleBatch)
		aggregate[modelMarket].Batches = append(aggregate[modelMarket].Batches, marketBatch)
		aggregate[modelChallenger].Batches = append(aggregate[modelChallenger].Batches, challengerBatch)
	}

	currentMetrics := computeMetrics(aggregate[modelCurrent])
	ruleMetrics := computeMetrics(aggregate[modelRule])
	marketMetrics := computeMetrics(aggregate[modelMarket])
	challengerMetrics := computeMetrics(aggregate[modelChallenger])
	promotionCandidate, promotionReason := promotionDecision(currentMetrics, ruleMetrics, challengerMetrics, mode == "walk_forward")

	return returnModelReport{
		Mode:                              mode,
		SampleCount:                       len(events),
		TrainMinSamples:                   trainMinSamples,
		WalkForwardEnabled:                mode == "walk_forward",
		LeakageGuardPass:                  mode == "walk_forward",
		ReturnPredictionEntrypoint:        introspection.EntryPoint,
		ReturnPredictionFeatures:          introspection.FeatureNames,
		ReturnPredictionSource:            introspection.Source,
		ReturnPredictionLeakageRisk:       introspection.LeakageRisk,
		ReturnPredictionLiveSafe:          introspection.LiveSafe,
		CurrentModelMetrics:               currentMetrics,
		RuleBaselineMetrics:               ruleMetrics,
		MarketBucketBaselineMetrics:       marketMetrics,
		ReturnResidualChallengerMetrics:   challengerMetrics,
		ChallengerVsCurrentImprovementPct: improvementPct(currentMetrics.ReturnMAE, challengerMetrics.ReturnMAE),
		ChallengerVsRuleImprovementPct:    improvementPct(ruleMetrics.ReturnMAE, challengerMetrics.ReturnMAE),
		PromotionCandidate:                promotionCandidate,
		PromotionReason:                   promotionReason,
	}
}

func trainCurrentParams(samples []hkipo.CalibrationSample) (hkipo.Params, string) {
	if len(samples) < 20 {
		return hkipo.DefaultParams(), "insufficient_history"
	}
	result, err := hkipo.Calibrate(samples, hkipo.CalibrationOptions{})
	if err != nil {
		return hkipo.DefaultParams(), "calibration_failed"
	}
	return hkipo.Params{Config: result.Params.Config}, ""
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

func groupBatches(events []returnEvent) []batch {
	byDecision := map[int64][]returnEvent{}
	order := make([]int64, 0)
	for _, event := range events {
		if _, ok := byDecision[event.DecisionMS]; !ok {
			order = append(order, event.DecisionMS)
		}
		byDecision[event.DecisionMS] = append(byDecision[event.DecisionMS], event)
	}
	sort.Slice(order, func(i, j int) bool { return order[i] < order[j] })
	out := make([]batch, 0, len(order))
	for _, decisionMS := range order {
		group := byDecision[decisionMS]
		asOf := eventAsOfMS(group[0])
		for _, event := range group[1:] {
			if current := eventAsOfMS(event); current < asOf {
				asOf = current
			}
		}
		sort.SliceStable(group, func(i, j int) bool { return group[i].Candidate.StockCode < group[j].Candidate.StockCode })
		out = append(out, batch{DecisionMS: decisionMS, AsOfMS: asOf, Events: group})
	}
	return out
}

func trainingEventsForBatch(events []returnEvent, target batch, mode string) []returnEvent {
	batchCodes := map[string]struct{}{}
	for _, event := range target.Events {
		batchCodes[normalizeCode(event.Candidate.StockCode)] = struct{}{}
	}
	out := make([]returnEvent, 0, len(events))
	for _, event := range events {
		if _, ok := batchCodes[normalizeCode(event.Candidate.StockCode)]; ok {
			continue
		}
		if mode == "walk_forward" && eventAsOfMS(event) >= target.AsOfMS {
			continue
		}
		out = append(out, event)
	}
	return out
}

func predictMarketBucketBaseline(candidate hkipo.CandidateSnapshot, samples []hkipo.CalibrationSample) modelPrediction {
	targetKey := marketBucketKey(candidate)
	var sum, global float64
	var count, globalCount int
	for _, sample := range samples {
		global += sample.Day1ReturnPct
		globalCount++
		if marketBucketKey(sample.Candidate) == targetKey {
			sum += sample.Day1ReturnPct
			count++
		}
	}
	if count == 0 {
		fallback := 0.0
		if globalCount > 0 {
			fallback = global / float64(globalCount)
		}
		return modelPrediction{
			Model:           modelMarket,
			Source:          "global_mean_fallback",
			PredictedReturn: clipReturn(fallback),
			Fallback:        "market_bucket_missing",
		}
	}
	return modelPrediction{
		Model:           modelMarket,
		Source:          "market_bucket_mean",
		PredictedReturn: clipReturn(sum / float64(count)),
	}
}

func predictResidualChallenger(candidate hkipo.CandidateSnapshot, ruleBaseline float64, samples []hkipo.CalibrationSample, asOfMS int64) modelPrediction {
	targetDemand := demandBucket(candidate.PublicSubscriptionMultiple)
	targetMarket := marketState(candidate)
	targetLogDemand := safeLog1p(math.Max(candidate.PublicSubscriptionMultiple, candidate.MarginSubscriptionMultiple))
	targetOfferRatio := offerRatio(candidate)
	targetOfferSize := safeLog1p(candidate.OfferSizeHKD / 1_000_000)
	targetRecentReturn := candidate.RecentIPOAvgReturn

	var weightedResidualSum float64
	var weightSum float64
	var neighbors int
	for _, sample := range samples {
		if normalizeCode(sample.Candidate.StockCode) == normalizeCode(candidate.StockCode) {
			continue
		}
		sampleRule := hkipo.PredictReturnFromCandidateFeatures(sample.Candidate, hkipo.DefaultParams()).ExpectedReturnPct
		residual := sample.Day1ReturnPct - sampleRule
		weight := 1.0
		if demandBucket(sample.Candidate.PublicSubscriptionMultiple) != targetDemand {
			weight *= 0.45
		}
		if marketState(sample.Candidate) != targetMarket {
			weight *= 0.55
		}
		sampleLogDemand := safeLog1p(math.Max(sample.Candidate.PublicSubscriptionMultiple, sample.Candidate.MarginSubscriptionMultiple))
		weight *= 1 / (1 + math.Abs(sampleLogDemand-targetLogDemand))
		weight *= 1 / (1 + math.Abs(offerRatio(sample.Candidate)-targetOfferRatio)*4)
		weight *= 1 / (1 + math.Abs(safeLog1p(sample.Candidate.OfferSizeHKD/1_000_000)-targetOfferSize))
		weight *= 1 / (1 + math.Abs(sample.Candidate.RecentIPOAvgReturn-targetRecentReturn)*3)
		if candidate.SponsorScore > 0 || sample.Candidate.SponsorScore > 0 {
			weight *= 1 / (1 + math.Abs(sample.Candidate.SponsorScore-candidate.SponsorScore)*2)
		}
		if asOfMS > 0 && sample.DecisionMS > 0 && asOfMS > sample.DecisionMS {
			months := float64(asOfMS-sample.DecisionMS) / (1000 * 60 * 60 * 24 * 30.4375)
			weight *= 1 / (1 + months/12)
		}
		if weight <= 0 {
			continue
		}
		weightedResidualSum += residual * weight
		weightSum += weight
		neighbors++
	}
	if neighbors < 20 || weightSum <= 0 {
		return modelPrediction{
			Model:           modelChallenger,
			Source:          "rule_baseline_fallback",
			PredictedReturn: clipReturn(ruleBaseline),
			Neighbors:       neighbors,
			WeightSum:       weightSum,
			Fallback:        "insufficient_neighbors",
		}
	}
	avgResidual := weightedResidualSum / weightSum
	shrink := math.Min(1, weightSum/40)
	predicted := clipReturn(ruleBaseline + avgResidual*shrink)
	return modelPrediction{
		Model:           modelChallenger,
		Source:          "residual_surface_challenger",
		PredictedReturn: predicted,
		Neighbors:       neighbors,
		WeightSum:       weightSum,
		Shrink:          shrink,
	}
}

func allocationExposureHKD(candidate hkipo.CandidateSnapshot) float64 {
	applicationAmount := candidate.OfferPriceHKD * float64(candidate.BoardLotSize)
	if applicationAmount <= 0 {
		return 0
	}
	allocation := hkipo.EstimateAllocationForCandidate(candidate, applicationAmount)
	return allocation.ExpectedAllocatedAmountHKD
}

func makeModelRow(decisionMS, listingMS int64, stockCode string, predictedReturn, actualReturn, exposure, fixedFee, tradingFee float64) modelRow {
	predEV := exposure * predictedReturn
	actualEV := exposure * actualReturn
	predNet := predEV - fixedFee - tradingFee
	actualNet := actualEV - fixedFee - tradingFee
	return modelRow{
		DecisionMS:       decisionMS,
		ListingMS:        listingMS,
		StockCode:        stockCode,
		PredictedReturn:  predictedReturn,
		ActualReturn:     actualReturn,
		PredictedEVHKD:   predEV,
		ActualEVHKD:      actualEV,
		PredictedNetHKD:  predNet,
		ActualNetHKD:     actualNet,
		ProfitableActual: actualEV > 0,
		LossActual:       actualEV < 0,
	}
}

func updateAggregateMeta(agg *modelAggregate, prediction modelPrediction) {
	if prediction.Model == modelChallenger {
		if prediction.Fallback == "" {
			agg.ActiveCount++
			agg.AvgNeighbors += float64(prediction.Neighbors)
			agg.AvgShrink += prediction.Shrink
		} else {
			agg.FallbackCount++
			agg.FallbackReasons[prediction.Fallback]++
		}
		return
	}
	if prediction.Model == modelCurrent && prediction.Fallback != "" {
		agg.FallbackCount++
		agg.FallbackReasons[prediction.Fallback]++
	}
}

func computeMetrics(agg *modelAggregate) returnModelMetrics {
	rows := agg.Rows
	if len(rows) == 0 {
		return returnModelMetrics{}
	}
	actuals := make([]float64, len(rows))
	for i, row := range rows {
		actuals[i] = row.ActualReturn
	}
	tailThreshold := quantile(actuals, 0.10)
	topThreshold := quantile(actuals, 0.90)

	var absSum, sqSum, predSum, actSum float64
	var directionOK, predPos, truePos, predNeg, trueNeg int
	var tailCount, tailCaptured, topCount int
	var topAbsSum float64
	var evErrSum, netErrSum float64
	var profitableCount, profitableRecall int
	var lossCount, lossAvoid int
	for _, row := range rows {
		err := row.PredictedReturn - row.ActualReturn
		absSum += math.Abs(err)
		sqSum += err * err
		predSum += row.PredictedReturn
		actSum += row.ActualReturn
		evErrSum += math.Abs(row.PredictedEVHKD - row.ActualEVHKD)
		netErrSum += math.Abs(row.PredictedNetHKD - row.ActualNetHKD)
		if (row.PredictedReturn >= 0) == (row.ActualReturn >= 0) {
			directionOK++
		}
		if row.PredictedReturn >= 0 {
			predPos++
			if row.ActualReturn >= 0 {
				truePos++
			}
		}
		if row.PredictedReturn < 0 {
			predNeg++
			if row.ActualReturn < 0 {
				trueNeg++
			}
		}
		if row.ActualReturn <= tailThreshold {
			tailCount++
			if row.PredictedReturn < 0 {
				tailCaptured++
			}
		}
		if row.ActualReturn >= topThreshold {
			topCount++
			topAbsSum += math.Abs(err)
		}
		if row.ProfitableActual {
			profitableCount++
			if row.PredictedEVHKD > 0 {
				profitableRecall++
			}
		}
		if row.LossActual {
			lossCount++
			if row.PredictedEVHKD <= 0 {
				lossAvoid++
			}
		}
	}

	return returnModelMetrics{
		Count:                     len(rows),
		ReturnMAE:                 absSum / float64(len(rows)),
		ReturnRMSE:                math.Sqrt(sqSum / float64(len(rows))),
		DirectionAccuracy:         float64(directionOK) / float64(len(rows)),
		PositivePrecision:         safeRatio(float64(truePos), float64(predPos)),
		NegativePrecision:         safeRatio(float64(trueNeg), float64(predNeg)),
		TailLossCapture:           safeRatio(float64(tailCaptured), float64(tailCount)),
		TopQuantileReturnError:    safeRatio(topAbsSum, float64(topCount)),
		EVRankCorrelation:         averageSpearman(agg.Batches),
		PredictedEVErrorHKD:       evErrSum / float64(len(rows)),
		ExpectedNetProfitErrorHKD: netErrSum / float64(len(rows)),
		TopKEVHitRate:             averageTopKHitRate(agg.Batches),
		ProfitableIPORecall:       safeRatio(float64(profitableRecall), float64(profitableCount)),
		LossIPOAvoidanceRate:      safeRatio(float64(lossAvoid), float64(lossCount)),
		MeanPredictedReturn:       predSum / float64(len(rows)),
		MeanActualReturn:          actSum / float64(len(rows)),
		ActiveCount:               agg.ActiveCount,
		FallbackCount:             agg.FallbackCount,
		AvgNeighbors:              safeRatio(agg.AvgNeighbors, float64(maxInt(1, agg.ActiveCount))),
		AvgShrink:                 safeRatio(agg.AvgShrink, float64(maxInt(1, agg.ActiveCount))),
		FallbackReasons:           agg.FallbackReasons,
	}
}

func promotionDecision(current, rule, challenger returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if challenger.ReturnMAE > current.ReturnMAE*0.95 {
		reasons = append(reasons, "mae_not_5pct_better_than_current")
	}
	if challenger.DirectionAccuracy < current.DirectionAccuracy {
		reasons = append(reasons, "direction_accuracy_below_current")
	}
	if challenger.EVRankCorrelation <= current.EVRankCorrelation {
		reasons = append(reasons, "ev_rank_correlation_not_better_than_current")
	}
	if challenger.TopKEVHitRate <= current.TopKEVHitRate {
		reasons = append(reasons, "top_k_ev_hit_rate_not_better_than_current")
	}
	if challenger.LossIPOAvoidanceRate < current.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_ipo_avoidance_rate_worse_than_current")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, fmt.Sprintf("challenger_mae_vs_current=%.2f%% challenger_mae_vs_rule=%.2f%%", improvementPct(current.ReturnMAE, challenger.ReturnMAE), improvementPct(rule.ReturnMAE, challenger.ReturnMAE))
}

func averageTopKHitRate(batches []modelBatch) float64 {
	var sum float64
	var count int
	for _, batch := range batches {
		n := len(batch.StockCodes)
		if n < 2 {
			continue
		}
		k := int(math.Ceil(float64(n) * 0.30))
		if k < 1 {
			k = 1
		}
		predTop := topKIndexes(batch.PredictedEVs, k)
		actTop := topKIndexes(batch.ActualEVs, k)
		hit := 0
		for index := range predTop {
			if actTop[index] {
				hit++
			}
		}
		sum += float64(hit) / float64(k)
		count++
	}
	return safeRatio(sum, float64(count))
}

func averageSpearman(batches []modelBatch) float64 {
	var sum float64
	var count int
	for _, batch := range batches {
		if len(batch.StockCodes) < 2 {
			continue
		}
		sum += spearman(batch.PredictedEVs, batch.ActualEVs)
		count++
	}
	return safeRatio(sum, float64(count))
}

func topKIndexes(values []float64, k int) map[int]bool {
	indexes := make([]int, len(values))
	for i := range values {
		indexes[i] = i
	}
	sort.SliceStable(indexes, func(i, j int) bool { return values[indexes[i]] > values[indexes[j]] })
	out := make(map[int]bool, k)
	for i := 0; i < len(indexes) && i < k; i++ {
		out[indexes[i]] = true
	}
	return out
}

func spearman(a, b []float64) float64 {
	if len(a) != len(b) || len(a) < 2 {
		return 0
	}
	ra := ranks(a)
	rb := ranks(b)
	var meanA, meanB float64
	for i := range ra {
		meanA += ra[i]
		meanB += rb[i]
	}
	meanA /= float64(len(ra))
	meanB /= float64(len(rb))
	var cov, varA, varB float64
	for i := range ra {
		da := ra[i] - meanA
		db := rb[i] - meanB
		cov += da * db
		varA += da * da
		varB += db * db
	}
	if varA == 0 || varB == 0 {
		return 0
	}
	return cov / math.Sqrt(varA*varB)
}

func ranks(values []float64) []float64 {
	type pair struct {
		index int
		value float64
	}
	pairs := make([]pair, len(values))
	for i, value := range values {
		pairs[i] = pair{index: i, value: value}
	}
	sort.SliceStable(pairs, func(i, j int) bool { return pairs[i].value < pairs[j].value })
	out := make([]float64, len(values))
	for rank, pair := range pairs {
		out[pair.index] = float64(rank + 1)
	}
	return out
}

func marketBucketKey(candidate hkipo.CandidateSnapshot) string {
	return demandBucket(candidate.PublicSubscriptionMultiple) + ":" + marketState(candidate)
}

func demandBucket(multiple float64) string {
	switch {
	case multiple >= 2800:
		return "extreme"
	case multiple >= 750:
		return "high"
	case multiple >= 140:
		return "mid"
	default:
		return "low"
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

func eventAsOfMS(event returnEvent) int64 {
	if event.ListingMS > 0 {
		return event.ListingMS
	}
	if event.DecisionMS > 0 {
		return event.DecisionMS
	}
	return event.DataAsOfMS
}

func msToTime(ms int64) time.Time {
	if ms <= 0 {
		return time.Time{}
	}
	return time.UnixMilli(ms).UTC()
}

func offerRatio(candidate hkipo.CandidateSnapshot) float64 {
	if candidate.OfferToMarketCapPct > 0 {
		return candidate.OfferToMarketCapPct
	}
	if candidate.OfferSizeHKD > 0 && candidate.MarketCapHKD > 0 {
		return candidate.OfferSizeHKD / candidate.MarketCapHKD
	}
	return 0
}

func safeLog1p(v float64) float64 {
	if v <= 0 {
		return 0
	}
	return math.Log1p(v)
}

func clipReturn(v float64) float64 {
	if v < -1.5 {
		return -1.5
	}
	if v > 4.0 {
		return 4.0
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

func makeModelBatch(decisionMS int64) modelBatch {
	return modelBatch{DecisionMS: decisionMS}
}

func improvementPct(base, candidate float64) float64 {
	if base <= 0 {
		return 0
	}
	return (base - candidate) / base * 100
}

func safeRatio(num, den float64) float64 {
	if den == 0 {
		return 0
	}
	return num / den
}

func normalizeCode(code string) string {
	return strings.ToUpper(strings.TrimSpace(code))
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}

func renderMarkdown(report returnModelReport) string {
	var b strings.Builder
	b.WriteString("# HKIPO Return Model Evaluation\n\n")
	b.WriteString(fmt.Sprintf("- mode: %s\n", report.Mode))
	b.WriteString(fmt.Sprintf("- sample_count: %d\n", report.SampleCount))
	b.WriteString(fmt.Sprintf("- leakage_guard_pass: %t\n", report.LeakageGuardPass))
	b.WriteString(fmt.Sprintf("- promotion_candidate: %t\n", report.PromotionCandidate))
	b.WriteString(fmt.Sprintf("- promotion_reason: %s\n\n", report.PromotionReason))

	b.WriteString("## 当前涨幅预测入口\n\n")
	b.WriteString(fmt.Sprintf("- return_prediction_entrypoint: %s\n", report.ReturnPredictionEntrypoint))
	b.WriteString(fmt.Sprintf("- return_prediction_source: %s\n", report.ReturnPredictionSource))
	b.WriteString(fmt.Sprintf("- return_prediction_features: %s\n", strings.Join(report.ReturnPredictionFeatures, ", ")))
	b.WriteString(fmt.Sprintf("- return_prediction_leakage_risk: %s\n", report.ReturnPredictionLeakageRisk))
	b.WriteString(fmt.Sprintf("- return_prediction_live_safe: %t\n\n", report.ReturnPredictionLiveSafe))

	b.WriteString("## Baseline Comparison\n\n")
	b.WriteString(renderMetricsTable(report))
	b.WriteString("\n## Walk-Forward Metrics\n\n")
	b.WriteString(fmt.Sprintf("- challenger_vs_current_improvement_pct: %.2f%%\n", report.ChallengerVsCurrentImprovementPct))
	b.WriteString(fmt.Sprintf("- challenger_vs_rule_improvement_pct: %.2f%%\n", report.ChallengerVsRuleImprovementPct))
	b.WriteString(fmt.Sprintf("- challenger_direction_accuracy: %.4f\n", report.ReturnResidualChallengerMetrics.DirectionAccuracy))
	b.WriteString(fmt.Sprintf("- challenger_ev_rank_correlation: %.4f\n", report.ReturnResidualChallengerMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- challenger_top_k_ev_hit_rate: %.4f\n", report.ReturnResidualChallengerMetrics.TopKEVHitRate))
	b.WriteString(fmt.Sprintf("- challenger_loss_ipo_avoidance_rate: %.4f\n\n", report.ReturnResidualChallengerMetrics.LossIPOAvoidanceRate))

	b.WriteString("## EV Ranking Diagnostics\n\n")
	b.WriteString(fmt.Sprintf("- current_ev_rank_correlation: %.4f\n", report.CurrentModelMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- rule_ev_rank_correlation: %.4f\n", report.RuleBaselineMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- market_bucket_ev_rank_correlation: %.4f\n", report.MarketBucketBaselineMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- challenger_ev_rank_correlation: %.4f\n\n", report.ReturnResidualChallengerMetrics.EVRankCorrelation))

	b.WriteString("## Return Residual Challenger\n\n")
	b.WriteString("- model: rule baseline prior + weighted historical residual\n")
	b.WriteString("- fallback: insufficient_neighbors => rule_baseline\n")
	b.WriteString(fmt.Sprintf("- active_count: %d\n", report.ReturnResidualChallengerMetrics.ActiveCount))
	b.WriteString(fmt.Sprintf("- fallback_count: %d\n", report.ReturnResidualChallengerMetrics.FallbackCount))
	b.WriteString(fmt.Sprintf("- avg_neighbors: %.2f\n", report.ReturnResidualChallengerMetrics.AvgNeighbors))
	b.WriteString(fmt.Sprintf("- avg_shrink: %.4f\n", report.ReturnResidualChallengerMetrics.AvgShrink))
	return b.String()
}

func renderMetricsTable(report returnModelReport) string {
	rows := []struct {
		Name    string
		Metrics returnModelMetrics
	}{
		{modelCurrent, report.CurrentModelMetrics},
		{modelRule, report.RuleBaselineMetrics},
		{modelMarket, report.MarketBucketBaselineMetrics},
		{modelChallenger, report.ReturnResidualChallengerMetrics},
	}
	var b strings.Builder
	b.WriteString("| model | mae | rmse | direction | positive_precision | negative_precision | tail_loss_capture | ev_rank_corr | top_k_ev_hit_rate | loss_avoid |\n")
	b.WriteString("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n")
	for _, row := range rows {
		b.WriteString(fmt.Sprintf("| %s | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f |\n",
			row.Name,
			row.Metrics.ReturnMAE,
			row.Metrics.ReturnRMSE,
			row.Metrics.DirectionAccuracy,
			row.Metrics.PositivePrecision,
			row.Metrics.NegativePrecision,
			row.Metrics.TailLossCapture,
			row.Metrics.EVRankCorrelation,
			row.Metrics.TopKEVHitRate,
			row.Metrics.LossIPOAvoidanceRate,
		))
	}
	return b.String()
}

func printMetrics(name string, metrics returnModelMetrics) {
	fmt.Printf("%s return_mae=%.6f return_rmse=%.6f direction_accuracy=%.4f ev_rank_correlation=%.4f top_k_ev_hit_rate=%.4f loss_ipo_avoidance_rate=%.4f\n",
		name,
		metrics.ReturnMAE,
		metrics.ReturnRMSE,
		metrics.DirectionAccuracy,
		metrics.EVRankCorrelation,
		metrics.TopKEVHitRate,
		metrics.LossIPOAvoidanceRate,
	)
}

func writeFile(path string, contents []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return fmt.Errorf("create output dir for %q: %w", path, err)
	}
	if err := os.WriteFile(path, contents, 0o644); err != nil {
		return fmt.Errorf("write %q: %w", path, err)
	}
	return nil
}
