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
	modelCurrent         = "current_production_return_model"
	modelRule            = "heuristic_rule_baseline"
	modelMarket          = "market_bucket_baseline"
	modelMarketPriorV2   = "market_regime_prior_v2"
	modelChallenger      = "return_residual_challenger"
	modelMarketChallenge = "market_bucket_challenger"
)

var marketBucketFeatures = []string{
	"recent_ipo_return_env",
	"public_demand_bucket_rolling_quantile",
	"margin_demand_bucket_rolling_quantile",
	"offer_size_bucket",
	"ipo_market_phase",
	"allocation_mechanism",
	"is_specialist_18c",
}

var marketBucketDefinitions = []string{
	"recent_ipo_return_env=hot/neutral/cold based on recent_ipo_avg_return, recent_ipo_momentum, recent_ipo_break_rate",
	"public_demand_bucket=rolling low/mid/high/extreme using train-window p25/p60/p85, fixed thresholds only as fallback",
	"margin_demand_bucket=rolling low/mid/high/extreme using train-window p25/p60/p85, fixed thresholds only as fallback",
	"offer_size_bucket=small(<500m)/medium(500m-5b)/large(>=5b HKD)",
	"ipo_market_phase=hot/neutral/cold market state plus recent top-tail and break-rate context",
	"allocation_mechanism=mechanism_a/mechanism_b/specialist_18c/unknown from pre-listing metadata only",
}

var marketBucketFallbackRule = []string{
	"exact_bucket",
	"market_regime_demand_size",
	"market_regime_demand",
	"demand_only",
	"global_historical_median",
	"heuristic_rule_baseline",
}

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
	Model                   string
	Source                  string
	PredictedReturn         float64
	LossProbability         float64
	Neighbors               int
	WeightSum               float64
	Shrink                  float64
	Fallback                string
	BucketLevel             string
	BucketSampleCount       int
	BucketMeanReturn        float64
	BucketMedianReturn      float64
	BucketTrimmedMeanReturn float64
	BucketPositiveRate      float64
	BucketLossRate          float64
	BucketTopTailMean       float64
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
	LevelCounts     map[string]int
}

type marketBucketStats struct {
	Count        int
	Mean         float64
	Median       float64
	TrimmedMean  float64
	PositiveRate float64
	LossRate     float64
	TopTailMean  float64
}

type demandBucketThresholds struct {
	Source string  `json:"source"`
	P25    float64 `json:"p25"`
	P60    float64 `json:"p60"`
	P85    float64 `json:"p85"`
}

type marketBucketLevelStat struct {
	Level             string  `json:"level"`
	SampleCount       int     `json:"sample_count"`
	ReturnMean        float64 `json:"bucket_return_mean"`
	ReturnMedian      float64 `json:"bucket_return_median"`
	ReturnTrimmedMean float64 `json:"bucket_return_trimmed_mean"`
	PositiveRate      float64 `json:"positive_rate"`
	LossRate          float64 `json:"loss_rate"`
	TopTailMean       float64 `json:"top_tail_mean"`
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
	Mode                                    string                  `json:"mode"`
	SampleCount                             int                     `json:"sample_count"`
	TrainMinSamples                         int                     `json:"train_min_samples"`
	WalkForwardEnabled                      bool                    `json:"walk_forward_enabled"`
	LeakageGuardPass                        bool                    `json:"leakage_guard_pass"`
	ReturnPredictionEntrypoint              string                  `json:"return_prediction_entrypoint"`
	ReturnPredictionFeatures                []string                `json:"return_prediction_features"`
	ReturnPredictionSource                  string                  `json:"return_prediction_source"`
	ReturnPredictionLeakageRisk             string                  `json:"return_prediction_leakage_risk"`
	ReturnPredictionLiveSafe                bool                    `json:"return_prediction_live_safe"`
	MarketBucketFeatures                    []string                `json:"market_bucket_features,omitempty"`
	BucketDefinition                        []string                `json:"bucket_definition,omitempty"`
	BucketFallbackRule                      []string                `json:"bucket_fallback_rule,omitempty"`
	MarketBucketLeakageGuard                string                  `json:"leakage_guard,omitempty"`
	MarketBucketLevelStats                  []marketBucketLevelStat `json:"market_bucket_level_stats,omitempty"`
	CurrentModelMetrics                     returnModelMetrics      `json:"current_model_metrics"`
	RuleBaselineMetrics                     returnModelMetrics      `json:"rule_baseline_metrics"`
	MarketBucketBaselineMetrics             returnModelMetrics      `json:"market_bucket_baseline_metrics"`
	MarketRegimePriorV2Metrics              returnModelMetrics      `json:"market_regime_prior_v2_metrics"`
	ReturnResidualChallengerMetrics         returnModelMetrics      `json:"return_residual_challenger_metrics"`
	MarketBucketChallengerMetrics           returnModelMetrics      `json:"market_bucket_challenger_metrics"`
	ChallengerVsCurrentImprovementPct       float64                 `json:"challenger_vs_current_improvement_pct"`
	ChallengerVsRuleImprovementPct          float64                 `json:"challenger_vs_rule_improvement_pct"`
	MarketBucketVsCurrentImprovementPct     float64                 `json:"market_bucket_vs_current_improvement_pct,omitempty"`
	MarketBucketVsBaselineImprovementPct    float64                 `json:"market_bucket_vs_baseline_improvement_pct,omitempty"`
	MarketBucketEVRankLift                  float64                 `json:"market_bucket_ev_rank_lift,omitempty"`
	MarketBucketTopKLift                    float64                 `json:"market_bucket_top_k_lift,omitempty"`
	MarketBucketLossAvoidanceLift           float64                 `json:"market_bucket_loss_avoidance_lift,omitempty"`
	MarketBucketPromotionCandidate          bool                    `json:"market_bucket_promotion_candidate"`
	MarketBucketPromotionReason             string                  `json:"market_bucket_promotion_reason,omitempty"`
	MarketBucketFallbackDistribution        map[string]int          `json:"market_bucket_fallback_distribution,omitempty"`
	MarketRegimePriorV2VsBaselinePass       bool                    `json:"market_regime_prior_v2_vs_baseline_pass"`
	MarketRegimePriorV2GuardReason          string                  `json:"market_regime_prior_v2_guard_reason,omitempty"`
	MarketRegimePriorV2FallbackDistribution map[string]int          `json:"market_regime_prior_v2_fallback_distribution,omitempty"`
	PromotionCandidate                      bool                    `json:"promotion_candidate"`
	PromotionReason                         string                  `json:"promotion_reason"`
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
	printMetrics("market_regime_prior_v2", report.MarketRegimePriorV2Metrics)
	printMetrics("challenger", report.ReturnResidualChallengerMetrics)
	printMetrics("market_bucket_challenger", report.MarketBucketChallengerMetrics)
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
		modelCurrent:         {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelRule:            {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelMarket:          {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelMarketPriorV2:   {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelChallenger:      {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelMarketChallenge: {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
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
		marketPriorV2Batch := makeModelBatch(batch.DecisionMS)
		challengerBatch := makeModelBatch(batch.DecisionMS)
		marketChallengerBatch := makeModelBatch(batch.DecisionMS)
		for i, event := range batch.Events {
			candidate := enriched[i]
			actualReturn := event.ActualExitReturnPct
			currentPrediction := hkipo.PredictReturnFromCandidateFeatures(candidate, currentParams)
			rulePrediction := hkipo.PredictReturnFromCandidateFeatures(candidate, hkipo.DefaultParams())
			marketPrediction := predictMarketBucketBaseline(candidate, trainSamples)
			marketPriorV2Prediction := predictMarketRegimePriorV2(candidate, rulePrediction.ExpectedReturnPct, trainSamples, marketPrediction)
			challengerPrediction := predictResidualChallenger(candidate, rulePrediction.ExpectedReturnPct, trainSamples, batch.AsOfMS)
			marketChallengerPrediction := predictMarketBucketChallenger(candidate, rulePrediction.ExpectedReturnPct, trainSamples, batch.AsOfMS)

			updateAggregateMeta(aggregate[modelCurrent], modelPrediction{Model: modelCurrent, Source: currentPrediction.Source, Fallback: currentFallback})
			updateAggregateMeta(aggregate[modelRule], modelPrediction{Model: modelRule, Source: rulePrediction.Source})
			updateAggregateMeta(aggregate[modelMarket], marketPrediction)
			updateAggregateMeta(aggregate[modelMarketPriorV2], marketPriorV2Prediction)
			updateAggregateMeta(aggregate[modelChallenger], challengerPrediction)
			updateAggregateMeta(aggregate[modelMarketChallenge], marketChallengerPrediction)

			exposure := allocationExposureHKD(candidate)
			fixedFee := hkipo.FixedApplicationFeeHKD(hkipo.DefaultParams())
			tradingFee := exposure * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))

			currentRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, currentPrediction.ExpectedReturnPct, actualReturn, exposure, fixedFee, tradingFee)
			ruleRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, rulePrediction.ExpectedReturnPct, actualReturn, exposure, fixedFee, tradingFee)
			marketRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, marketPrediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
			marketPriorV2Row := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, marketPriorV2Prediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
			challengerRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, challengerPrediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
			marketChallengerRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, marketChallengerPrediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)

			aggregate[modelCurrent].Rows = append(aggregate[modelCurrent].Rows, currentRow)
			aggregate[modelRule].Rows = append(aggregate[modelRule].Rows, ruleRow)
			aggregate[modelMarket].Rows = append(aggregate[modelMarket].Rows, marketRow)
			aggregate[modelMarketPriorV2].Rows = append(aggregate[modelMarketPriorV2].Rows, marketPriorV2Row)
			aggregate[modelChallenger].Rows = append(aggregate[modelChallenger].Rows, challengerRow)
			aggregate[modelMarketChallenge].Rows = append(aggregate[modelMarketChallenge].Rows, marketChallengerRow)

			currentBatch.StockCodes = append(currentBatch.StockCodes, candidate.StockCode)
			currentBatch.PredictedEVs = append(currentBatch.PredictedEVs, currentRow.PredictedEVHKD)
			currentBatch.ActualEVs = append(currentBatch.ActualEVs, currentRow.ActualEVHKD)
			ruleBatch.StockCodes = append(ruleBatch.StockCodes, candidate.StockCode)
			ruleBatch.PredictedEVs = append(ruleBatch.PredictedEVs, ruleRow.PredictedEVHKD)
			ruleBatch.ActualEVs = append(ruleBatch.ActualEVs, ruleRow.ActualEVHKD)
			marketBatch.StockCodes = append(marketBatch.StockCodes, candidate.StockCode)
			marketBatch.PredictedEVs = append(marketBatch.PredictedEVs, marketRow.PredictedEVHKD)
			marketBatch.ActualEVs = append(marketBatch.ActualEVs, marketRow.ActualEVHKD)
			marketPriorV2Batch.StockCodes = append(marketPriorV2Batch.StockCodes, candidate.StockCode)
			marketPriorV2Batch.PredictedEVs = append(marketPriorV2Batch.PredictedEVs, marketPriorV2Row.PredictedEVHKD)
			marketPriorV2Batch.ActualEVs = append(marketPriorV2Batch.ActualEVs, marketPriorV2Row.ActualEVHKD)
			challengerBatch.StockCodes = append(challengerBatch.StockCodes, candidate.StockCode)
			challengerBatch.PredictedEVs = append(challengerBatch.PredictedEVs, challengerRow.PredictedEVHKD)
			challengerBatch.ActualEVs = append(challengerBatch.ActualEVs, challengerRow.ActualEVHKD)
			marketChallengerBatch.StockCodes = append(marketChallengerBatch.StockCodes, candidate.StockCode)
			marketChallengerBatch.PredictedEVs = append(marketChallengerBatch.PredictedEVs, marketChallengerRow.PredictedEVHKD)
			marketChallengerBatch.ActualEVs = append(marketChallengerBatch.ActualEVs, marketChallengerRow.ActualEVHKD)
		}
		aggregate[modelCurrent].Batches = append(aggregate[modelCurrent].Batches, currentBatch)
		aggregate[modelRule].Batches = append(aggregate[modelRule].Batches, ruleBatch)
		aggregate[modelMarket].Batches = append(aggregate[modelMarket].Batches, marketBatch)
		aggregate[modelMarketPriorV2].Batches = append(aggregate[modelMarketPriorV2].Batches, marketPriorV2Batch)
		aggregate[modelChallenger].Batches = append(aggregate[modelChallenger].Batches, challengerBatch)
		aggregate[modelMarketChallenge].Batches = append(aggregate[modelMarketChallenge].Batches, marketChallengerBatch)
	}

	currentMetrics := computeMetrics(aggregate[modelCurrent])
	ruleMetrics := computeMetrics(aggregate[modelRule])
	marketMetrics := computeMetrics(aggregate[modelMarket])
	marketPriorV2Metrics := computeMetrics(aggregate[modelMarketPriorV2])
	challengerMetrics := computeMetrics(aggregate[modelChallenger])
	marketChallengerMetrics := computeMetrics(aggregate[modelMarketChallenge])
	promotionCandidate, promotionReason := marketBucketPromotionDecision(currentMetrics, marketMetrics, marketChallengerMetrics, mode == "walk_forward")
	priorV2Pass, priorV2Reason := marketRegimePriorV2Guard(marketMetrics, marketPriorV2Metrics, mode == "walk_forward")

	return returnModelReport{
		Mode:                                    mode,
		SampleCount:                             len(events),
		TrainMinSamples:                         trainMinSamples,
		WalkForwardEnabled:                      mode == "walk_forward",
		LeakageGuardPass:                        mode == "walk_forward",
		ReturnPredictionEntrypoint:              introspection.EntryPoint,
		ReturnPredictionFeatures:                introspection.FeatureNames,
		ReturnPredictionSource:                  introspection.Source,
		ReturnPredictionLeakageRisk:             introspection.LeakageRisk,
		ReturnPredictionLiveSafe:                introspection.LiveSafe,
		MarketBucketFeatures:                    append([]string(nil), marketBucketFeatures...),
		BucketDefinition:                        append([]string(nil), marketBucketDefinitions...),
		BucketFallbackRule:                      append([]string(nil), marketBucketFallbackRule...),
		MarketBucketLeakageGuard:                "history-only bucket stats; stock_code excluded from training; same-batch features built at decision batch; walk-forward uses earlier listing_date batches only",
		MarketBucketLevelStats:                  buildMarketBucketLevelStats(trainSamplesFromAll(events)),
		CurrentModelMetrics:                     currentMetrics,
		RuleBaselineMetrics:                     ruleMetrics,
		MarketBucketBaselineMetrics:             marketMetrics,
		MarketRegimePriorV2Metrics:              marketPriorV2Metrics,
		ReturnResidualChallengerMetrics:         challengerMetrics,
		MarketBucketChallengerMetrics:           marketChallengerMetrics,
		ChallengerVsCurrentImprovementPct:       improvementPct(currentMetrics.ReturnMAE, challengerMetrics.ReturnMAE),
		ChallengerVsRuleImprovementPct:          improvementPct(ruleMetrics.ReturnMAE, challengerMetrics.ReturnMAE),
		MarketBucketVsCurrentImprovementPct:     improvementPct(currentMetrics.ReturnMAE, marketChallengerMetrics.ReturnMAE),
		MarketBucketVsBaselineImprovementPct:    improvementPct(marketMetrics.ReturnMAE, marketChallengerMetrics.ReturnMAE),
		MarketBucketEVRankLift:                  improvementPctSafe(currentMetrics.EVRankCorrelation, marketChallengerMetrics.EVRankCorrelation),
		MarketBucketTopKLift:                    improvementPctSafe(currentMetrics.TopKEVHitRate, marketChallengerMetrics.TopKEVHitRate),
		MarketBucketLossAvoidanceLift:           improvementPctSafe(currentMetrics.LossIPOAvoidanceRate, marketChallengerMetrics.LossIPOAvoidanceRate),
		MarketBucketPromotionCandidate:          promotionCandidate,
		MarketBucketPromotionReason:             promotionReason,
		MarketBucketFallbackDistribution:        aggregate[modelMarketChallenge].FallbackReasons,
		MarketRegimePriorV2VsBaselinePass:       priorV2Pass,
		MarketRegimePriorV2GuardReason:          priorV2Reason,
		MarketRegimePriorV2FallbackDistribution: aggregate[modelMarketPriorV2].FallbackReasons,
		PromotionCandidate:                      promotionCandidate,
		PromotionReason:                         promotionReason,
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

func trainSamplesFromAll(events []returnEvent) []hkipo.CalibrationSample {
	return hkipo.EnrichCalibrationSamplesByDecision(toCalibrationSamples(events))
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
	returns := marketBucketReturns(samples, candidate, marketBucketLevelBaselineExact)
	stats := summarizeReturns(returns)
	if stats.Count == 0 {
		global := summarizeReturns(sampleReturns(samples))
		if global.Count == 0 {
			return modelPrediction{
				Model:           modelMarket,
				Source:          "heuristic_rule_baseline",
				PredictedReturn: 0,
				Fallback:        "heuristic_rule_baseline",
				BucketLevel:     "heuristic_rule_baseline",
			}
		}
		return modelPrediction{
			Model:                   modelMarket,
			Source:                  "global_historical_mean",
			PredictedReturn:         clipReturn(global.Mean),
			Fallback:                "global_historical_mean",
			BucketLevel:             "global_historical_mean",
			BucketSampleCount:       global.Count,
			BucketMeanReturn:        global.Mean,
			BucketMedianReturn:      global.Median,
			BucketTrimmedMeanReturn: global.TrimmedMean,
		}
	}
	return modelPrediction{
		Model:                   modelMarket,
		Source:                  "market_bucket_mean",
		PredictedReturn:         clipReturn(stats.Mean),
		BucketLevel:             "exact_bucket",
		BucketSampleCount:       stats.Count,
		BucketMeanReturn:        stats.Mean,
		BucketMedianReturn:      stats.Median,
		BucketTrimmedMeanReturn: stats.TrimmedMean,
	}
}

const (
	marketPriorV2LevelExact      = "prior_v2_exact_bucket"
	marketPriorV2LevelStateSize  = "prior_v2_market_state_demand_size"
	marketPriorV2LevelState      = "prior_v2_market_state_demand"
	marketPriorV2LevelDemandOnly = "prior_v2_demand_only"
	marketPriorV2LevelGlobal     = "prior_v2_global_historical_median"
)

func predictMarketRegimePriorV2(candidate hkipo.CandidateSnapshot, ruleBaseline float64, samples []hkipo.CalibrationSample, baseline modelPrediction) modelPrediction {
	if baseline.PredictedReturn != 0 || baseline.Fallback == "" {
		thresholds := rollingDemandBucketThresholds(samples)
		stats := summarizeReturns(marketRegimePriorV2Returns(samples, candidate, thresholds, marketPriorV2LevelExact))
		if stats.Count == 0 {
			stats = summarizeReturns(marketRegimePriorV2Returns(samples, candidate, thresholds, marketPriorV2LevelState))
		}
		return modelPrediction{
			Model:                   modelMarketPriorV2,
			Source:                  "market_regime_prior_v2_guarded_baseline",
			PredictedReturn:         baseline.PredictedReturn,
			BucketLevel:             "prior_v2_guarded_market_bucket_baseline",
			BucketSampleCount:       maxInt(0, stats.Count),
			BucketMeanReturn:        stats.Mean,
			BucketMedianReturn:      stats.Median,
			BucketTrimmedMeanReturn: stats.TrimmedMean,
			BucketPositiveRate:      stats.PositiveRate,
			BucketLossRate:          stats.LossRate,
			BucketTopTailMean:       stats.TopTailMean,
		}
	}
	globalStats := summarizeReturns(sampleReturns(samples))
	if globalStats.Count == 0 {
		return modelPrediction{
			Model:           modelMarketPriorV2,
			Source:          "heuristic_rule_baseline",
			PredictedReturn: clipReturn(ruleBaseline),
			Fallback:        "heuristic_rule_baseline",
			BucketLevel:     "heuristic_rule_baseline",
		}
	}
	thresholds := rollingDemandBucketThresholds(samples)
	levels := []struct {
		Name       string
		MinSamples int
	}{
		{Name: marketPriorV2LevelExact, MinSamples: 3},
		{Name: marketPriorV2LevelStateSize, MinSamples: 4},
		{Name: marketPriorV2LevelState, MinSamples: 5},
		{Name: marketPriorV2LevelDemandOnly, MinSamples: 6},
	}
	for _, level := range levels {
		stats := summarizeReturns(marketRegimePriorV2Returns(samples, candidate, thresholds, level.Name))
		if stats.Count < level.MinSamples {
			continue
		}
		return marketRegimePriorV2Prediction(candidate, stats, level.Name, "")
	}
	if globalStats.Count >= 3 {
		return marketRegimePriorV2Prediction(candidate, globalStats, marketPriorV2LevelGlobal, marketPriorV2LevelGlobal)
	}
	return modelPrediction{
		Model:                   modelMarketPriorV2,
		Source:                  "heuristic_rule_baseline",
		PredictedReturn:         clipReturn(ruleBaseline),
		Fallback:                "heuristic_rule_baseline",
		BucketLevel:             "heuristic_rule_baseline",
		BucketSampleCount:       globalStats.Count,
		BucketMeanReturn:        globalStats.Mean,
		BucketMedianReturn:      globalStats.Median,
		BucketTrimmedMeanReturn: globalStats.TrimmedMean,
		BucketPositiveRate:      globalStats.PositiveRate,
		BucketLossRate:          globalStats.LossRate,
		BucketTopTailMean:       globalStats.TopTailMean,
	}
}

func marketRegimePriorV2Prediction(candidate hkipo.CandidateSnapshot, stats marketBucketStats, level, fallback string) modelPrediction {
	return modelPrediction{
		Model:                   modelMarketPriorV2,
		Source:                  "market_regime_prior_v2",
		PredictedReturn:         clipReturn(marketRegimePriorV2Center(candidate, stats)),
		Fallback:                fallback,
		BucketLevel:             level,
		BucketSampleCount:       stats.Count,
		BucketMeanReturn:        stats.Mean,
		BucketMedianReturn:      stats.Median,
		BucketTrimmedMeanReturn: stats.TrimmedMean,
		BucketPositiveRate:      stats.PositiveRate,
		BucketLossRate:          stats.LossRate,
		BucketTopTailMean:       stats.TopTailMean,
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

const (
	marketBucketLevelBaselineExact = "baseline_exact_bucket"
	marketBucketLevelExact         = "exact_bucket"
	marketBucketLevelDemandSize    = "market_regime_demand_size"
	marketBucketLevelDemand        = "market_regime_demand"
	marketBucketLevelDemandOnly    = "demand_only"
	marketBucketLevelGlobal        = "global_historical_median"
)

func predictMarketBucketChallenger(candidate hkipo.CandidateSnapshot, ruleBaseline float64, samples []hkipo.CalibrationSample, _ int64) modelPrediction {
	globalStats := summarizeReturns(sampleReturns(samples))
	if globalStats.Count == 0 {
		return modelPrediction{
			Model:           modelMarketChallenge,
			Source:          "heuristic_rule_baseline",
			PredictedReturn: clipReturn(ruleBaseline),
			Fallback:        "heuristic_rule_baseline",
			BucketLevel:     "heuristic_rule_baseline",
		}
	}
	predicted := globalStats.Median
	selectedLevel := marketBucketLevelGlobal
	selectedStats := globalStats

	levels := []struct {
		Name       string
		MinSamples int
		Alpha      float64
	}{
		{Name: marketBucketLevelDemandOnly, MinSamples: 5, Alpha: 0.55},
		{Name: marketBucketLevelDemand, MinSamples: 5, Alpha: 0.60},
		{Name: marketBucketLevelDemandSize, MinSamples: 5, Alpha: 0.65},
		{Name: marketBucketLevelExact, MinSamples: 10, Alpha: 0.70},
	}
	for _, level := range levels {
		stats := summarizeReturns(marketBucketReturns(samples, candidate, level.Name))
		if stats.Count == 0 {
			continue
		}
		center := robustBucketCenter(candidate, stats)
		weight := math.Min(1, float64(stats.Count)/float64(level.MinSamples)) * level.Alpha
		predicted = predicted*(1-weight) + center*weight
		selectedLevel = level.Name
		selectedStats = stats
	}

	if marketState(candidate) == "cold" {
		if predicted > globalStats.Median {
			predicted = globalStats.Median + 0.90*(predicted-globalStats.Median)
		}
		if candidate.RecentIPOBreakRate >= 0.45 {
			predicted -= 0.04 * math.Min(1, candidate.RecentIPOBreakRate/0.60)
		}
	}
	if marketState(candidate) == "hot" && demandBucket(candidate.PublicSubscriptionMultiple) == "extreme" && predicted > globalStats.Median {
		predicted = globalStats.Median + 1.05*(predicted-globalStats.Median)
	}
	if selectedStats.Count < 3 {
		return modelPrediction{
			Model:                   modelMarketChallenge,
			Source:                  "heuristic_rule_baseline",
			PredictedReturn:         clipReturn(ruleBaseline),
			Fallback:                "heuristic_rule_baseline",
			BucketLevel:             "heuristic_rule_baseline",
			BucketSampleCount:       selectedStats.Count,
			BucketMeanReturn:        selectedStats.Mean,
			BucketMedianReturn:      selectedStats.Median,
			BucketTrimmedMeanReturn: selectedStats.TrimmedMean,
		}
	}
	return modelPrediction{
		Model:                   modelMarketChallenge,
		Source:                  "market_bucket_challenger",
		PredictedReturn:         clipReturn(predicted),
		Shrink:                  math.Min(1, float64(selectedStats.Count)/10),
		BucketLevel:             selectedLevel,
		BucketSampleCount:       selectedStats.Count,
		BucketMeanReturn:        selectedStats.Mean,
		BucketMedianReturn:      selectedStats.Median,
		BucketTrimmedMeanReturn: selectedStats.TrimmedMean,
	}
}

func marketBucketReturns(samples []hkipo.CalibrationSample, candidate hkipo.CandidateSnapshot, level string) []float64 {
	out := make([]float64, 0, len(samples))
	for _, sample := range samples {
		if matchMarketBucketLevel(sample.Candidate, candidate, level) {
			out = append(out, sample.Day1ReturnPct)
		}
	}
	return out
}

func marketRegimePriorV2Returns(samples []hkipo.CalibrationSample, candidate hkipo.CandidateSnapshot, thresholds demandBucketThresholds, level string) []float64 {
	out := make([]float64, 0, len(samples))
	for _, sample := range samples {
		if matchMarketRegimePriorV2Level(sample.Candidate, candidate, thresholds, level) {
			out = append(out, sample.Day1ReturnPct)
		}
	}
	return out
}

func matchMarketRegimePriorV2Level(sample, target hkipo.CandidateSnapshot, thresholds demandBucketThresholds, level string) bool {
	switch level {
	case marketPriorV2LevelExact:
		return marketRegimePriorV2ExactKey(sample, thresholds) == marketRegimePriorV2ExactKey(target, thresholds)
	case marketPriorV2LevelStateSize:
		return marketRegimePriorV2StateSizeKey(sample, thresholds) == marketRegimePriorV2StateSizeKey(target, thresholds)
	case marketPriorV2LevelState:
		return marketRegimePriorV2StateDemandKey(sample, thresholds) == marketRegimePriorV2StateDemandKey(target, thresholds)
	case marketPriorV2LevelDemandOnly:
		return rollingDemandBucket(sample.PublicSubscriptionMultiple, thresholds) == rollingDemandBucket(target.PublicSubscriptionMultiple, thresholds)
	default:
		return false
	}
}

func matchMarketBucketLevel(sample, target hkipo.CandidateSnapshot, level string) bool {
	switch level {
	case marketBucketLevelBaselineExact:
		return marketBucketBaseKey(sample) == marketBucketBaseKey(target)
	case marketBucketLevelExact:
		return marketBucketExactKey(sample) == marketBucketExactKey(target)
	case marketBucketLevelDemandSize:
		return marketBucketDemandSizeKey(sample) == marketBucketDemandSizeKey(target)
	case marketBucketLevelDemand:
		return marketBucketDemandKey(sample) == marketBucketDemandKey(target)
	case marketBucketLevelDemandOnly:
		return demandBucket(sample.PublicSubscriptionMultiple) == demandBucket(target.PublicSubscriptionMultiple)
	default:
		return false
	}
}

func marketBucketBaseKey(candidate hkipo.CandidateSnapshot) string {
	return demandBucket(candidate.PublicSubscriptionMultiple) + ":" + marketState(candidate)
}

func marketRegimePriorV2ExactKey(candidate hkipo.CandidateSnapshot, thresholds demandBucketThresholds) string {
	return strings.Join([]string{
		marketState(candidate),
		rollingDemandBucket(candidate.PublicSubscriptionMultiple, thresholds),
		rollingDemandBucket(candidate.MarginSubscriptionMultiple, thresholds),
		offerSizeBucket(candidate.OfferSizeHKD),
		ipoMarketPhase(candidate),
		mechanismBucket(candidate),
	}, ":")
}

func marketRegimePriorV2StateSizeKey(candidate hkipo.CandidateSnapshot, thresholds demandBucketThresholds) string {
	return strings.Join([]string{
		marketState(candidate),
		rollingDemandBucket(candidate.PublicSubscriptionMultiple, thresholds),
		offerSizeBucket(candidate.OfferSizeHKD),
		mechanismBucket(candidate),
	}, ":")
}

func marketRegimePriorV2StateDemandKey(candidate hkipo.CandidateSnapshot, thresholds demandBucketThresholds) string {
	return strings.Join([]string{
		marketState(candidate),
		rollingDemandBucket(candidate.PublicSubscriptionMultiple, thresholds),
	}, ":")
}

func marketBucketExactKey(candidate hkipo.CandidateSnapshot) string {
	return strings.Join([]string{
		marketState(candidate),
		demandBucket(candidate.PublicSubscriptionMultiple),
		demandBucket(candidate.MarginSubscriptionMultiple),
		offerSizeBucket(candidate.OfferSizeHKD),
		listingQuarterRegime(candidate.AllocationCalibrationListingDate),
		mechanismBucket(candidate),
	}, ":")
}

func marketBucketDemandSizeKey(candidate hkipo.CandidateSnapshot) string {
	return strings.Join([]string{
		marketState(candidate),
		demandBucket(candidate.PublicSubscriptionMultiple),
		offerSizeBucket(candidate.OfferSizeHKD),
		mechanismBucket(candidate),
	}, ":")
}

func marketBucketDemandKey(candidate hkipo.CandidateSnapshot) string {
	return strings.Join([]string{
		marketState(candidate),
		demandBucket(candidate.PublicSubscriptionMultiple),
	}, ":")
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

func listingQuarterRegime(t time.Time) string {
	if t.IsZero() {
		return "unknown"
	}
	month := int(t.Month())
	quarter := (month-1)/3 + 1
	return fmt.Sprintf("%04dQ%d", t.Year(), quarter)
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

func sampleReturns(samples []hkipo.CalibrationSample) []float64 {
	out := make([]float64, 0, len(samples))
	for _, sample := range samples {
		out = append(out, sample.Day1ReturnPct)
	}
	return out
}

func summarizeReturns(values []float64) marketBucketStats {
	if len(values) == 0 {
		return marketBucketStats{}
	}
	sorted := append([]float64(nil), values...)
	sort.Float64s(sorted)
	sum := 0.0
	positiveCount := 0
	lossCount := 0
	for _, value := range sorted {
		sum += value
		if value >= 0 {
			positiveCount++
		} else {
			lossCount++
		}
	}
	topStart := int(math.Floor(float64(len(sorted)) * 0.80))
	if topStart >= len(sorted) {
		topStart = len(sorted) - 1
	}
	topSum := 0.0
	for _, value := range sorted[topStart:] {
		topSum += value
	}
	return marketBucketStats{
		Count:        len(sorted),
		Mean:         sum / float64(len(sorted)),
		Median:       quantile(sorted, 0.50),
		TrimmedMean:  trimmedMean(sorted, 0.10),
		PositiveRate: float64(positiveCount) / float64(len(sorted)),
		LossRate:     float64(lossCount) / float64(len(sorted)),
		TopTailMean:  topSum / float64(len(sorted)-topStart),
	}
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

func robustBucketCenter(candidate hkipo.CandidateSnapshot, stats marketBucketStats) float64 {
	demand := demandBucket(candidate.PublicSubscriptionMultiple)
	state := marketState(candidate)
	switch {
	case state == "hot" && (demand == "high" || demand == "extreme"):
		return 0.35*stats.Median + 0.65*stats.TrimmedMean
	case state == "cold":
		return 0.75*stats.Median + 0.25*stats.TrimmedMean
	default:
		return 0.55*stats.Median + 0.45*stats.TrimmedMean
	}
}

func buildMarketBucketLevelStats(samples []hkipo.CalibrationSample) []marketBucketLevelStat {
	byLevel := map[string][]float64{}
	for _, sample := range samples {
		key := marketBucketExactKey(sample.Candidate)
		byLevel[key] = append(byLevel[key], sample.Day1ReturnPct)
	}
	levels := make([]marketBucketLevelStat, 0, len(byLevel))
	for level, values := range byLevel {
		stats := summarizeReturns(values)
		levels = append(levels, marketBucketLevelStat{
			Level:             level,
			SampleCount:       stats.Count,
			ReturnMean:        stats.Mean,
			ReturnMedian:      stats.Median,
			ReturnTrimmedMean: stats.TrimmedMean,
			PositiveRate:      stats.PositiveRate,
			LossRate:          stats.LossRate,
			TopTailMean:       stats.TopTailMean,
		})
	}
	sort.SliceStable(levels, func(i, j int) bool {
		if levels[i].SampleCount == levels[j].SampleCount {
			return levels[i].Level < levels[j].Level
		}
		return levels[i].SampleCount > levels[j].SampleCount
	})
	return levels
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
	switch prediction.Model {
	case modelChallenger:
		if prediction.Fallback == "" {
			agg.ActiveCount++
			agg.AvgNeighbors += float64(prediction.Neighbors)
			agg.AvgShrink += prediction.Shrink
		} else {
			agg.FallbackCount++
			agg.FallbackReasons[prediction.Fallback]++
		}
		return
	case modelMarket, modelMarketPriorV2, modelMarketChallenge:
		if prediction.BucketLevel != "" {
			agg.LevelCounts[prediction.BucketLevel]++
		}
		if prediction.Fallback == "" {
			agg.ActiveCount++
			agg.AvgShrink += prediction.Shrink
			return
		}
		agg.FallbackCount++
		agg.FallbackReasons[prediction.Fallback]++
		return
	case modelCurrent:
		if prediction.Fallback != "" {
			agg.FallbackCount++
			agg.FallbackReasons[prediction.Fallback]++
		}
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

func marketBucketPromotionDecision(current, baseline, challenger returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if improvementPct(current.ReturnMAE, challenger.ReturnMAE) < 5 {
		reasons = append(reasons, "mae_not_5pct_better_than_current")
	}
	if challenger.DirectionAccuracy+0.02 < current.DirectionAccuracy {
		reasons = append(reasons, "direction_accuracy_more_than_2ppt_below_current")
	}
	if improvementPctSafe(current.EVRankCorrelation, challenger.EVRankCorrelation) < 20 {
		reasons = append(reasons, "ev_rank_correlation_lift_below_20pct")
	}
	if challenger.TopKEVHitRate < current.TopKEVHitRate {
		reasons = append(reasons, "top_k_ev_hit_rate_below_current")
	}
	if challenger.LossIPOAvoidanceRate < current.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_ipo_avoidance_rate_below_current")
	}
	if challenger.ReturnMAE >= baseline.ReturnMAE {
		reasons = append(reasons, "market_bucket_challenger_not_better_than_baseline")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, fmt.Sprintf(
		"mae_vs_current=%.2f%% ev_rank_lift=%.2f%% top_k_lift=%.2f%% loss_avoidance_lift=%.2f%%",
		improvementPct(current.ReturnMAE, challenger.ReturnMAE),
		improvementPctSafe(current.EVRankCorrelation, challenger.EVRankCorrelation),
		improvementPctSafe(current.TopKEVHitRate, challenger.TopKEVHitRate),
		improvementPctSafe(current.LossIPOAvoidanceRate, challenger.LossIPOAvoidanceRate),
	)
}

func marketRegimePriorV2Guard(baseline, priorV2 returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if priorV2.TopKEVHitRate+1e-9 < baseline.TopKEVHitRate {
		reasons = append(reasons, "top_k_ev_hit_rate_below_market_bucket_baseline")
	}
	if priorV2.EVRankCorrelation+1e-9 < baseline.EVRankCorrelation {
		reasons = append(reasons, "ev_rank_correlation_below_market_bucket_baseline")
	}
	if priorV2.LossIPOAvoidanceRate+1e-9 < baseline.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_ipo_avoidance_rate_below_market_bucket_baseline")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, fmt.Sprintf(
		"prior_v2_guard_pass top_k_delta=%.4f ev_rank_delta=%.4f loss_avoid_delta=%.4f",
		priorV2.TopKEVHitRate-baseline.TopKEVHitRate,
		priorV2.EVRankCorrelation-baseline.EVRankCorrelation,
		priorV2.LossIPOAvoidanceRate-baseline.LossIPOAvoidanceRate,
	)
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

func rollingDemandBucketThresholds(samples []hkipo.CalibrationSample) demandBucketThresholds {
	values := make([]float64, 0, len(samples))
	for _, sample := range samples {
		if sample.Candidate.PublicSubscriptionMultiple > 0 {
			values = append(values, sample.Candidate.PublicSubscriptionMultiple)
		}
	}
	if len(values) < 20 {
		return demandBucketThresholds{Source: "fixed_threshold_fallback", P25: 140, P60: 750, P85: 2800}
	}
	sort.Float64s(values)
	return demandBucketThresholds{
		Source: "rolling_train_quantile",
		P25:    quantile(values, 0.25),
		P60:    quantile(values, 0.60),
		P85:    quantile(values, 0.85),
	}
}

func rollingDemandBucket(multiple float64, thresholds demandBucketThresholds) string {
	if multiple <= 0 {
		return "unknown"
	}
	switch {
	case multiple > thresholds.P85:
		return "extreme"
	case multiple > thresholds.P60:
		return "high"
	case multiple > thresholds.P25:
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

func ipoMarketPhase(candidate hkipo.CandidateSnapshot) string {
	state := marketState(candidate)
	switch {
	case state == "hot" && candidate.RecentIPOAvgReturn >= 0.35:
		return "hot_top_tail"
	case state == "cold" && candidate.RecentIPOBreakRate >= 0.45:
		return "cold_break_cluster"
	default:
		return state
	}
}

func marketRegimePriorV2Center(candidate hkipo.CandidateSnapshot, stats marketBucketStats) float64 {
	center := robustBucketCenter(candidate, stats)
	state := marketState(candidate)
	switch {
	case state == "cold":
		center -= 0.04 * stats.LossRate
	case state == "hot" && stats.TopTailMean > center:
		center = 0.90*center + 0.10*stats.TopTailMean
	}
	return center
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

func improvementPctSafe(base, candidate float64) float64 {
	if base == 0 {
		if candidate > 0 {
			return 100
		}
		if candidate < 0 {
			return -100
		}
		return 0
	}
	return (candidate - base) / math.Abs(base) * 100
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
	b.WriteString(fmt.Sprintf("- promotion_candidate: %t\n", report.MarketBucketPromotionCandidate))
	b.WriteString(fmt.Sprintf("- promotion_reason: %s\n\n", report.MarketBucketPromotionReason))

	b.WriteString("## 当前涨幅预测入口\n\n")
	b.WriteString(fmt.Sprintf("- return_prediction_entrypoint: %s\n", report.ReturnPredictionEntrypoint))
	b.WriteString(fmt.Sprintf("- return_prediction_source: %s\n", report.ReturnPredictionSource))
	b.WriteString(fmt.Sprintf("- return_prediction_features: %s\n", strings.Join(report.ReturnPredictionFeatures, ", ")))
	b.WriteString(fmt.Sprintf("- return_prediction_leakage_risk: %s\n", report.ReturnPredictionLeakageRisk))
	b.WriteString(fmt.Sprintf("- return_prediction_live_safe: %t\n\n", report.ReturnPredictionLiveSafe))

	b.WriteString("## Market Bucket Walk-forward Safety\n\n")
	b.WriteString(fmt.Sprintf("- market_bucket_features: %s\n", strings.Join(report.MarketBucketFeatures, ", ")))
	for _, rule := range report.BucketDefinition {
		b.WriteString(fmt.Sprintf("- bucket_definition: %s\n", rule))
	}
	for _, fallback := range report.BucketFallbackRule {
		b.WriteString(fmt.Sprintf("- bucket_fallback_rule: %s\n", fallback))
	}
	b.WriteString(fmt.Sprintf("- leakage_guard: %s\n\n", report.MarketBucketLeakageGuard))

	b.WriteString("## Baseline Comparison\n\n")
	b.WriteString(renderMetricsTable(report))

	b.WriteString("\n## Market Bucket Challenger\n\n")
	b.WriteString("- model: walk-forward-safe hierarchical market bucket center\n")
	b.WriteString("- robust_center: median + trimmed mean blend by demand/market state\n")
	b.WriteString(fmt.Sprintf("- challenger_vs_current_improvement_pct: %.2f%%\n", report.MarketBucketVsCurrentImprovementPct))
	b.WriteString(fmt.Sprintf("- challenger_vs_baseline_improvement_pct: %.2f%%\n", report.MarketBucketVsBaselineImprovementPct))
	b.WriteString(fmt.Sprintf("- challenger_active_count: %d\n", report.MarketBucketChallengerMetrics.ActiveCount))
	b.WriteString(fmt.Sprintf("- challenger_fallback_count: %d\n", report.MarketBucketChallengerMetrics.FallbackCount))
	for _, level := range sortedMapKeys(report.MarketBucketFallbackDistribution) {
		count := report.MarketBucketFallbackDistribution[level]
		b.WriteString(fmt.Sprintf("- challenger_fallback[%s]: %d\n", level, count))
	}
	b.WriteString("\n")

	b.WriteString("## Market Regime Prior V2\n\n")
	b.WriteString("- model: rolling quantile demand buckets + robust center + diagnostics fallback\n")
	b.WriteString(fmt.Sprintf("- guard_pass_vs_market_bucket_baseline: %t\n", report.MarketRegimePriorV2VsBaselinePass))
	b.WriteString(fmt.Sprintf("- guard_reason: %s\n", report.MarketRegimePriorV2GuardReason))
	b.WriteString(fmt.Sprintf("- active_count: %d\n", report.MarketRegimePriorV2Metrics.ActiveCount))
	b.WriteString(fmt.Sprintf("- fallback_count: %d\n", report.MarketRegimePriorV2Metrics.FallbackCount))
	for _, level := range sortedMapKeys(report.MarketRegimePriorV2FallbackDistribution) {
		count := report.MarketRegimePriorV2FallbackDistribution[level]
		b.WriteString(fmt.Sprintf("- prior_v2_fallback[%s]: %d\n", level, count))
	}
	b.WriteString("\n")

	b.WriteString("## EV Ranking Diagnostics\n\n")
	b.WriteString(fmt.Sprintf("- current_ev_rank_correlation: %.4f\n", report.CurrentModelMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- residual_ev_rank_correlation: %.4f\n", report.ReturnResidualChallengerMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- market_bucket_baseline_ev_rank_correlation: %.4f\n", report.MarketBucketBaselineMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- market_regime_prior_v2_ev_rank_correlation: %.4f\n", report.MarketRegimePriorV2Metrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- market_bucket_challenger_ev_rank_correlation: %.4f\n", report.MarketBucketChallengerMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- market_bucket_top_k_lift: %.2f%%\n", report.MarketBucketTopKLift))
	b.WriteString(fmt.Sprintf("- market_bucket_loss_avoidance_lift: %.2f%%\n\n", report.MarketBucketLossAvoidanceLift))

	b.WriteString("## Promotion Decision\n\n")
	b.WriteString(fmt.Sprintf("- market_bucket_promotion_candidate: %t\n", report.MarketBucketPromotionCandidate))
	b.WriteString(fmt.Sprintf("- market_bucket_promotion_reason: %s\n", report.MarketBucketPromotionReason))
	if len(report.MarketBucketLevelStats) > 0 {
		b.WriteString("- top_bucket_samples:\n")
		for i, level := range report.MarketBucketLevelStats {
			if i >= 5 {
				break
			}
			b.WriteString(fmt.Sprintf("  - %s sample_count=%d median=%.4f trimmed_mean=%.4f\n", level.Level, level.SampleCount, level.ReturnMedian, level.ReturnTrimmedMean))
		}
	}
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
		{modelMarketPriorV2, report.MarketRegimePriorV2Metrics},
		{modelChallenger, report.ReturnResidualChallengerMetrics},
		{modelMarketChallenge, report.MarketBucketChallengerMetrics},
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

func sortedMapKeys(values map[string]int) []string {
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}
