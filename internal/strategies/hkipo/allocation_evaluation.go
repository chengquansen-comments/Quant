package hkipo

import (
	"fmt"
	"math"
	"sort"
	"strings"
	"time"
)

const (
	AllocationEvaluationModelRuleOnly        = "rule_only"
	AllocationEvaluationModelBucketEmpirical = "bucket_empirical"
	AllocationEvaluationModelWeightedHistory = "weighted_ladder_history"
	AllocationEvaluationModelSelectorManaged = "selector_managed_production"
	AllocationEvaluationModelWeightedV2      = "weighted_ladder_history_v2"
	AllocationEvaluationModelWeightedV3      = "weighted_ladder_history_v3"
)

type AllocationCalibrationEvaluationReport struct {
	TotalRows                        int                                                          `json:"total_rows"`
	EvaluatedRows                    int                                                          `json:"evaluated_rows"`
	SkippedRows                      int                                                          `json:"skipped_rows"`
	Mode                             string                                                       `json:"mode,omitempty"`
	TrainStockCount                  int                                                          `json:"train_stock_count,omitempty"`
	TestStockCount                   int                                                          `json:"test_stock_count,omitempty"`
	TrainRowCount                    int                                                          `json:"train_row_count,omitempty"`
	TestRowCount                     int                                                          `json:"test_row_count,omitempty"`
	WalkForwardStartDate             string                                                       `json:"walk_forward_start_date,omitempty"`
	WalkForwardEndDate               string                                                       `json:"walk_forward_end_date,omitempty"`
	WalkForwardEnabled               bool                                                         `json:"walk_forward_enabled"`
	LeakageGuardEnabled              bool                                                         `json:"leakage_guard_enabled"`
	GroupedByStockCode               bool                                                         `json:"grouped_by_stock_code"`
	BucketSelectorEnabled            bool                                                         `json:"bucket_selector_enabled"`
	RollingDemandBucketEnabled       bool                                                         `json:"rolling_demand_bucket_enabled"`
	OneLotSubmodelEnabled            bool                                                         `json:"one_lot_submodel_enabled"`
	ProfitErrorDay1ReturnRows        int                                                          `json:"profit_error_day1_return_rows"`
	ProfitErrorFallbackRows          int                                                          `json:"profit_error_fallback_rows"`
	ProfitErrorUsesDay1Return        bool                                                         `json:"profit_error_uses_day1_return"`
	BestModel                        string                                                       `json:"best_model"`
	BestModelByProfitError           string                                                       `json:"best_model_by_profit_error,omitempty"`
	BestModelByClippedMAPE20         string                                                       `json:"best_model_by_clipped_mape_20,omitempty"`
	BestClippedMAPE                  float64                                                      `json:"best_clipped_mape"`
	BestProfitErrorHKD               float64                                                      `json:"best_profit_error_hkd"`
	BestMAE                          float64                                                      `json:"best_mae"`
	BestVsRuleImprovementPct         float64                                                      `json:"best_vs_rule_improvement_pct"`
	BestVsProdImprovementPct         float64                                                      `json:"best_vs_prod_improvement_pct"`
	BestVsRuleMAEImprovementPct      float64                                                      `json:"best_vs_rule_mae_improvement_pct,omitempty"`
	BestVsProdMAEImprovementPct      float64                                                      `json:"best_vs_prod_mae_improvement_pct,omitempty"`
	ProductionModel                  string                                                       `json:"production_model"`
	RuleOnlyMetrics                  AllocationCalibrationEvaluationMetrics                       `json:"rule_only_metrics"`
	ProductionModelMetrics           AllocationCalibrationEvaluationMetrics                       `json:"production_model_metrics"`
	ProductionVsRuleImprovementPct   float64                                                      `json:"production_vs_rule_improvement_pct,omitempty"`
	SelectorManagedProductionMetrics AllocationCalibrationEvaluationMetrics                       `json:"selector_managed_production_metrics"`
	SelectorVsRuleImprovementPct     float64                                                      `json:"selector_vs_rule_improvement_pct,omitempty"`
	SelectorSelectedRuleOnlyCount    int                                                          `json:"selector_selected_rule_only_count,omitempty"`
	SelectorSelectedHistoryCount     int                                                          `json:"selector_selected_history_count,omitempty"`
	SelectorSelectedEmpiricalCount   int                                                          `json:"selector_selected_empirical_count,omitempty"`
	SelectorSelectedV2Count          int                                                          `json:"selector_selected_v2_count,omitempty"`
	SelectorSelectedV3Count          int                                                          `json:"selector_selected_v3_count,omitempty"`
	ProductionModelStillBest         bool                                                         `json:"production_model_still_best"`
	BucketTuningRecommendations      []AllocationCalibrationBucketTuningRecommendation            `json:"bucket_tuning_recommendations,omitempty"`
	BucketTuningPromoteCandidates    []AllocationCalibrationBucketTuningRecommendation            `json:"bucket_tuning_promote_candidates,omitempty"`
	Models                           map[string]AllocationCalibrationEvaluationMetrics            `json:"models"`
	Segments                         map[string]map[string]AllocationCalibrationSegmentStats      `json:"segments,omitempty"`
	PerPeriodMetrics                 map[string]map[string]AllocationCalibrationEvaluationMetrics `json:"per_period_metrics,omitempty"`
}

type AllocationCalibrationSegmentStats struct {
	Models map[string]AllocationCalibrationEvaluationMetrics `json:"models"`
}

type AllocationCalibrationBucketTuningRecommendation struct {
	Bucket                   string  `json:"bucket"`
	Count                    int     `json:"count"`
	ProductionModel          string  `json:"production_model"`
	ProductionClippedMAPE    float64 `json:"production_clipped_mape"`
	ProductionProfitErrorHKD float64 `json:"production_profit_error_hkd"`
	ProductionMAE            float64 `json:"production_mae"`
	ProductionBias           float64 `json:"production_bias"`
	BestModel                string  `json:"best_model"`
	BestClippedMAPE          float64 `json:"best_clipped_mape"`
	BestProfitErrorHKD       float64 `json:"best_profit_error_hkd"`
	BestMAE                  float64 `json:"best_mae"`
	BestBias                 float64 `json:"best_bias"`
	ImprovementPct           float64 `json:"improvement_pct"`
	PromoteCandidate         bool    `json:"promote_candidate"`
	Recommendation           string  `json:"recommendation"`
	CalibratedCount          int     `json:"calibrated_count"`
	RuleFallbackCount        int     `json:"rule_fallback_count"`
}

type AllocationCalibrationEvaluationMetrics struct {
	Count                            int     `json:"count"`
	ClippedMAPE                      float64 `json:"clipped_mape"`
	ClippedMAPE5                     float64 `json:"clipped_mape_5,omitempty"`
	ClippedMAPE10                    float64 `json:"clipped_mape_10,omitempty"`
	ClippedMAPE20                    float64 `json:"clipped_mape_20,omitempty"`
	ClippedMAPE50                    float64 `json:"clipped_mape_50,omitempty"`
	ProfitErrorHKD                   float64 `json:"profit_error_hkd"`
	AllocationProfitExposureErrorHKD float64 `json:"allocation_profit_exposure_error_hkd,omitempty"`
	ProfitErrorPnLCount              int     `json:"profit_error_pnl_count"`
	ProfitErrorFallbackCount         int     `json:"profit_error_fallback_count"`
	AmountWeightedAbsError           float64 `json:"amount_weighted_abs_error,omitempty"`
	PerStockAvgError                 float64 `json:"per_stock_avg_error,omitempty"`
	WorstDecileError                 float64 `json:"worst_decile_error,omitempty"`
	MAE                              float64 `json:"mae"`
	RMSE                             float64 `json:"rmse"`
	Bias                             float64 `json:"bias"`
	MeanActual                       float64 `json:"mean_actual"`
	MeanPredicted                    float64 `json:"mean_predicted"`
	CalibratedCount                  int     `json:"calibrated_count"`
	RuleFallbackCount                int     `json:"rule_fallback_count"`
}

type allocationEvaluationPrediction struct {
	Model         string
	Rate          float64
	Source        string
	SampleCount   int
	SelectedModel string
}

type allocationEvaluationAccumulator struct {
	count                    int
	sumClippedMAPE           float64
	sumClippedMAPE5          float64
	sumClippedMAPE10         float64
	sumClippedMAPE20         float64
	sumClippedMAPE50         float64
	sumProfitErrorHKD        float64
	sumExposureErrorHKD      float64
	profitErrorPnLCount      int
	profitErrorFallbackCount int
	sumAbs                   float64
	sumAmountWeightedAbs     float64
	sumApplicationAmount     float64
	sumSq                    float64
	sumBias                  float64
	sumActual                float64
	sumPredicted             float64
	calibratedCount          int
	ruleFallbackCount        int
	stockAbsErrors           map[string]float64
	stockCounts              map[string]int
	exposureErrors           []float64
}

type AllocationCalibrationEvaluationOptions struct {
	Mode string
}

type AllocationEvaluationReturnSample struct {
	StockCode     string    `json:"stock_code"`
	Day1ReturnPct float64   `json:"day1_return_pct"`
	ListingDate   time.Time `json:"listing_date,omitempty"`
	Source        string    `json:"source,omitempty"`
}

const (
	allocationEvaluationMAPEDenominatorFloor = allocationRateFloor
	allocationEvaluationMAPEClip             = 20.0
)

func EvaluateAllocationCalibration(results []AllocationLadderResult) AllocationCalibrationEvaluationReport {
	return EvaluateAllocationCalibrationWithReturns(results, nil)
}

func EvaluateAllocationCalibrationWithReturns(results []AllocationLadderResult, returns []AllocationEvaluationReturnSample) AllocationCalibrationEvaluationReport {
	return EvaluateAllocationCalibrationWithOptions(results, returns, AllocationCalibrationEvaluationOptions{})
}

func EvaluateAllocationCalibrationWithOptions(results []AllocationLadderResult, returns []AllocationEvaluationReturnSample, options AllocationCalibrationEvaluationOptions) AllocationCalibrationEvaluationReport {
	mode := strings.TrimSpace(options.Mode)
	if mode == "" {
		mode = "ordinary"
	}
	samples := BuildAllocationCalibrationSamplesFromLadders(results)
	provider := StaticAllocationCalibrationProvider{Samples: samples}
	tiersByStock := allocationEvaluationTiersByStock(results)
	returnsByStock := allocationEvaluationReturnsByStock(returns)

	overall := map[string]*allocationEvaluationAccumulator{}
	segments := map[string]map[string]map[string]*allocationEvaluationAccumulator{}
	perPeriod := map[string]map[string]*allocationEvaluationAccumulator{}
	stockCodes := map[string]struct{}{}
	report := AllocationCalibrationEvaluationReport{
		TotalRows:                  len(results),
		Mode:                       mode,
		WalkForwardEnabled:         mode == "walk_forward",
		LeakageGuardEnabled:        true,
		GroupedByStockCode:         true,
		BucketSelectorEnabled:      true,
		RollingDemandBucketEnabled: true,
		OneLotSubmodelEnabled:      true,
		Models:                     map[string]AllocationCalibrationEvaluationMetrics{},
		Segments:                   map[string]map[string]AllocationCalibrationSegmentStats{},
		PerPeriodMetrics:           map[string]map[string]AllocationCalibrationEvaluationMetrics{},
	}

	for _, result := range sortedAllocationLadderResults(results) {
		actual, ok := allocationEvaluationActualRate(result)
		if !ok {
			report.SkippedRows++
			continue
		}
		input, ok := allocationEvaluationInput(result, tiersByStock[result.StockCode])
		if !ok {
			report.SkippedRows++
			continue
		}
		if code := normalizeAllocationEvaluationStockCode(result.StockCode); code != "" {
			stockCodes[code] = struct{}{}
		}
		report.applyWalkForwardDate(result.ListingDate)
		day1Return, hasDay1Return := returnsByStock[normalizeAllocationEvaluationStockCode(result.StockCode)]
		historyProvider := StaticAllocationCalibrationProvider{Samples: provider.SamplesBefore(input.ListingDate)}
		predictions := []allocationEvaluationPrediction{
			allocationEvaluationRuleOnly(input),
			allocationEvaluationBucketEmpirical(input, historyProvider),
			allocationEvaluationWeightedHistory(input, historyProvider),
			allocationEvaluationSelectorManagedProduction(input, historyProvider),
			allocationEvaluationWeightedHistoryV2(input, historyProvider),
			allocationEvaluationWeightedHistoryV3(input, historyProvider),
		}
		bucket := AllocationCalibrationBucketForInput(input)
		segmentKeys := map[string]string{
			"demand":             bucket.DemandBucket,
			"application_amount": bucket.ApplicationBucket,
			"allocation_pool":    bucket.AllocationPool,
			"b_position":         emptySegment(bucket.BPosition),
			"regime":             allocationRegime(input.ListingDate, input.Mechanism, input.IsSpecialist18C),
			"b_rank_pct":         allocationEvaluationBPositionSlice(input),
			"bucket":             bucket.Key,
		}
		period := allocationEvaluationPeriod(result.ListingDate)
		for _, prediction := range predictions {
			if prediction.Model == AllocationEvaluationModelSelectorManaged {
				report.addSelectorManagedSelection(prediction.SelectedModel)
			}
			addAllocationEvaluation(overall, prediction, actual, result, day1Return, hasDay1Return)
			if _, ok := perPeriod[period]; !ok {
				perPeriod[period] = map[string]*allocationEvaluationAccumulator{}
			}
			addAllocationEvaluation(perPeriod[period], prediction, actual, result, day1Return, hasDay1Return)
			for segmentName, segmentKey := range segmentKeys {
				if _, ok := segments[segmentName]; !ok {
					segments[segmentName] = map[string]map[string]*allocationEvaluationAccumulator{}
				}
				if _, ok := segments[segmentName][segmentKey]; !ok {
					segments[segmentName][segmentKey] = map[string]*allocationEvaluationAccumulator{}
				}
				addAllocationEvaluation(segments[segmentName][segmentKey], prediction, actual, result, day1Return, hasDay1Return)
			}
		}
		if hasDay1Return {
			report.ProfitErrorDay1ReturnRows++
		} else {
			report.ProfitErrorFallbackRows++
		}
		report.EvaluatedRows++
	}

	for model, accumulator := range overall {
		report.Models[model] = accumulator.metrics()
	}
	for period, byModel := range perPeriod {
		report.PerPeriodMetrics[period] = map[string]AllocationCalibrationEvaluationMetrics{}
		for model, accumulator := range byModel {
			report.PerPeriodMetrics[period][model] = accumulator.metrics()
		}
	}
	for segmentName, segmentValues := range segments {
		report.Segments[segmentName] = map[string]AllocationCalibrationSegmentStats{}
		for segmentKey, byModel := range segmentValues {
			stats := AllocationCalibrationSegmentStats{Models: map[string]AllocationCalibrationEvaluationMetrics{}}
			for model, accumulator := range byModel {
				stats.Models[model] = accumulator.metrics()
			}
			report.Segments[segmentName][segmentKey] = stats
		}
	}
	report.applyBestModelSummary()
	report.applyBucketTuningRecommendations()
	report.ProfitErrorUsesDay1Return = report.ProfitErrorDay1ReturnRows > 0
	report.TrainStockCount = len(stockCodes)
	report.TestStockCount = len(stockCodes)
	report.TrainRowCount = report.EvaluatedRows
	report.TestRowCount = report.EvaluatedRows
	return report
}

func RenderAllocationCalibrationEvaluationMarkdown(report AllocationCalibrationEvaluationReport) string {
	var b strings.Builder
	b.WriteString("# HKIPO Allocation Calibration Evaluation\n\n")
	b.WriteString("## Overview\n\n")
	b.WriteString(fmt.Sprintf("- mode: %s\n", report.Mode))
	b.WriteString(fmt.Sprintf("- total_rows: %d\n", report.TotalRows))
	b.WriteString(fmt.Sprintf("- evaluated_rows: %d\n", report.EvaluatedRows))
	b.WriteString(fmt.Sprintf("- skipped_rows: %d\n", report.SkippedRows))
	b.WriteString(fmt.Sprintf("- walk_forward_enabled: %t\n", report.WalkForwardEnabled))
	b.WriteString(fmt.Sprintf("- leakage_guard_enabled: %t\n", report.LeakageGuardEnabled))
	b.WriteString(fmt.Sprintf("- grouped_by_stock_code: %t\n", report.GroupedByStockCode))
	b.WriteString(fmt.Sprintf("- train_stock_count: %d\n", report.TrainStockCount))
	b.WriteString(fmt.Sprintf("- test_stock_count: %d\n", report.TestStockCount))
	b.WriteString(fmt.Sprintf("- walk_forward_start_date: %s\n", report.WalkForwardStartDate))
	b.WriteString(fmt.Sprintf("- walk_forward_end_date: %s\n", report.WalkForwardEndDate))
	b.WriteString(fmt.Sprintf("- production_model: %s\n", report.ProductionModel))
	b.WriteString(fmt.Sprintf("- best_model: %s\n", report.BestModel))
	b.WriteString(fmt.Sprintf("- best_model_by_profit_error: %s\n", report.BestModelByProfitError))
	b.WriteString(fmt.Sprintf("- best_model_by_clipped_mape_20: %s\n", report.BestModelByClippedMAPE20))
	b.WriteString(fmt.Sprintf("- production_model_still_best: %t\n", report.ProductionModelStillBest))
	b.WriteString(fmt.Sprintf("- selector_vs_rule_improvement_pct: %.2f%%\n", report.SelectorVsRuleImprovementPct))
	b.WriteString(fmt.Sprintf("- selector_selected_rule_only_count: %d\n", report.SelectorSelectedRuleOnlyCount))
	b.WriteString(fmt.Sprintf("- selector_selected_history_count: %d\n", report.SelectorSelectedHistoryCount))
	b.WriteString(fmt.Sprintf("- selector_selected_empirical_count: %d\n", report.SelectorSelectedEmpiricalCount))
	b.WriteString(fmt.Sprintf("- selector_selected_v2_count: %d\n", report.SelectorSelectedV2Count))
	b.WriteString(fmt.Sprintf("- selector_selected_v3_count: %d\n", report.SelectorSelectedV3Count))
	b.WriteString(fmt.Sprintf("- primary_metric: clipped_mape\n"))
	b.WriteString(fmt.Sprintf("- secondary_metric: profit_error_hkd\n"))
	b.WriteString(fmt.Sprintf("- profit_error_definition: abs(predicted_allocation_rate - actual_allocation_rate) * application_amount_hkd * abs(actual_day1_return_pct)\n"))
	b.WriteString(fmt.Sprintf("- profit_error_hkd_alias: allocation_profit_exposure_error_hkd when day1 return is unavailable\n"))
	b.WriteString(fmt.Sprintf("- profit_error_day1_return_rows: %d\n", report.ProfitErrorDay1ReturnRows))
	b.WriteString(fmt.Sprintf("- profit_error_fallback_rows: %d\n", report.ProfitErrorFallbackRows))
	b.WriteString(fmt.Sprintf("- clipped_mape_denominator_floor: %.8f\n", allocationEvaluationMAPEDenominatorFloor))
	b.WriteString(fmt.Sprintf("- clipped_mape_row_cap: %.2f\n", allocationEvaluationMAPEClip))
	b.WriteString(fmt.Sprintf("- best_clipped_mape: %.6f\n", report.BestClippedMAPE))
	b.WriteString(fmt.Sprintf("- best_profit_error_hkd: %.2f\n", report.BestProfitErrorHKD))
	b.WriteString(fmt.Sprintf("- best_vs_rule_improvement_pct: %.2f%%\n", report.BestVsRuleImprovementPct))
	b.WriteString(fmt.Sprintf("- best_vs_prod_improvement_pct: %.2f%%\n", report.BestVsProdImprovementPct))
	b.WriteString("\n## Model Metrics\n\n")
	writeEvaluationMetricsTable(&b, report.Models)
	if len(report.BucketTuningRecommendations) > 0 {
		b.WriteString("\n## Bucket Tuning Recommendations\n\n")
		writeBucketTuningTable(&b, report.BucketTuningRecommendations)
	}
	if len(report.PerPeriodMetrics) > 0 {
		b.WriteString("\n## Walk-forward Metrics By Month\n\n")
		for _, key := range sortedPeriodKeys(report.PerPeriodMetrics) {
			b.WriteString(fmt.Sprintf("### %s\n\n", key))
			writeEvaluationMetricsTable(&b, report.PerPeriodMetrics[key])
		}
	}
	for _, segmentName := range []string{"regime", "demand", "application_amount", "allocation_pool", "b_position", "b_rank_pct", "bucket"} {
		values := report.Segments[segmentName]
		if len(values) == 0 {
			continue
		}
		b.WriteString(fmt.Sprintf("\n## By %s\n\n", segmentName))
		for _, key := range sortedSegmentKeys(values) {
			b.WriteString(fmt.Sprintf("### %s\n\n", key))
			writeEvaluationMetricsTable(&b, values[key].Models)
		}
	}
	return b.String()
}

func (report *AllocationCalibrationEvaluationReport) applyBucketTuningRecommendations() {
	const (
		minBucketTuningRows          = 20
		minBucketTuningImprovementPC = 3.0
	)
	buckets := report.Segments["bucket"]
	if len(buckets) == 0 || report.ProductionModel == "" {
		return
	}
	recommendations := []AllocationCalibrationBucketTuningRecommendation{}
	promoteCandidates := []AllocationCalibrationBucketTuningRecommendation{}
	for bucket, stats := range buckets {
		prod, ok := stats.Models[report.ProductionModel]
		if !ok || prod.Count < minBucketTuningRows || prod.ClippedMAPE <= 0 {
			continue
		}
		bestModel := ""
		best := AllocationCalibrationEvaluationMetrics{}
		for model, metrics := range stats.Models {
			if metrics.Count != prod.Count || metrics.Count < minBucketTuningRows {
				continue
			}
			if bestModel == "" || evaluationMetricsBetter(metrics, best) {
				bestModel = model
				best = metrics
			}
		}
		if bestModel == "" {
			continue
		}
		improvementPct := (prod.ClippedMAPE - best.ClippedMAPE) / prod.ClippedMAPE * 100
		promote := bestModel != report.ProductionModel && improvementPct >= minBucketTuningImprovementPC
		recommendation := "keep_production_model"
		if promote {
			recommendation = "evaluate_bucket_override"
		}
		item := AllocationCalibrationBucketTuningRecommendation{
			Bucket:                   bucket,
			Count:                    prod.Count,
			ProductionModel:          report.ProductionModel,
			ProductionClippedMAPE:    prod.ClippedMAPE,
			ProductionProfitErrorHKD: prod.ProfitErrorHKD,
			ProductionMAE:            prod.MAE,
			ProductionBias:           prod.Bias,
			BestModel:                bestModel,
			BestClippedMAPE:          best.ClippedMAPE,
			BestProfitErrorHKD:       best.ProfitErrorHKD,
			BestMAE:                  best.MAE,
			BestBias:                 best.Bias,
			ImprovementPct:           improvementPct,
			PromoteCandidate:         promote,
			Recommendation:           recommendation,
			CalibratedCount:          best.CalibratedCount,
			RuleFallbackCount:        best.RuleFallbackCount,
		}
		recommendations = append(recommendations, item)
		if promote {
			promoteCandidates = append(promoteCandidates, item)
		}
	}
	sort.SliceStable(recommendations, func(i, j int) bool {
		if recommendations[i].PromoteCandidate != recommendations[j].PromoteCandidate {
			return recommendations[i].PromoteCandidate
		}
		return recommendations[i].ImprovementPct > recommendations[j].ImprovementPct
	})
	sort.SliceStable(promoteCandidates, func(i, j int) bool {
		return promoteCandidates[i].ImprovementPct > promoteCandidates[j].ImprovementPct
	})
	report.BucketTuningRecommendations = recommendations
	report.BucketTuningPromoteCandidates = promoteCandidates
}

func (report *AllocationCalibrationEvaluationReport) addSelectorManagedSelection(selectedModel string) {
	switch selectedModel {
	case AllocationEvaluationModelBucketEmpirical:
		report.SelectorSelectedEmpiricalCount++
	case AllocationEvaluationModelWeightedHistory:
		report.SelectorSelectedHistoryCount++
	case AllocationEvaluationModelWeightedV2:
		report.SelectorSelectedV2Count++
	case AllocationEvaluationModelWeightedV3:
		report.SelectorSelectedV3Count++
	default:
		report.SelectorSelectedRuleOnlyCount++
	}
}

func allocationEvaluationRuleOnly(input AllocationInput) allocationEvaluationPrediction {
	input.CalibrationSamples = nil
	input.CalibrationProvider = nil
	result := EstimateAllocation(input)
	return allocationEvaluationPrediction{
		Model:  AllocationEvaluationModelRuleOnly,
		Rate:   result.ExpectedAllocationRate,
		Source: AllocationSourceRuleFallback,
	}
}

func allocationEvaluationBucketEmpirical(input AllocationInput, provider StaticAllocationCalibrationProvider) allocationEvaluationPrediction {
	rule := allocationEvaluationRuleOnly(input)
	bucket := AllocationCalibrationBucketForInput(input)
	var sum float64
	var count int
	for _, sample := range provider.Samples {
		if !sampleMatchesAllocationBucket(sample, bucket) {
			continue
		}
		rate, ok := sampleAllocationRate(sample)
		if !ok {
			continue
		}
		if isLadderHistorySample(sample) {
			sum += rate
			count++
			continue
		}
		if isOneLotAnchorSample(sample) && input.AppliedLots <= 1 && bucket.ApplicationBucket == AllocationAmountSmall {
			sum += rate
			count++
		}
	}
	if count == 0 {
		return allocationEvaluationPrediction{
			Model:  AllocationEvaluationModelBucketEmpirical,
			Rate:   rule.Rate,
			Source: AllocationSourceRuleFallback,
		}
	}
	return allocationEvaluationPrediction{
		Model:       AllocationEvaluationModelBucketEmpirical,
		Rate:        sum / float64(count),
		Source:      AllocationSourceCalibratedLadder,
		SampleCount: count,
	}
}

func allocationEvaluationWeightedHistory(input AllocationInput, provider StaticAllocationCalibrationProvider) allocationEvaluationPrediction {
	return allocationEvaluationWeightedHistoryCustom(input, provider, AllocationEvaluationModelWeightedHistory, allocationShrinkageWeight)
}

func allocationEvaluationSelectorManagedProduction(input AllocationInput, provider StaticAllocationCalibrationProvider) allocationEvaluationPrediction {
	input.CalibrationSamples = nil
	input.CalibrationProvider = provider
	estimate := estimateAllocationRateComponents(input)
	selectedModel := estimate.Calibration.SelectedModel
	if selectedModel == "" {
		selectedModel = AllocationEvaluationModelRuleOnly
	}
	return allocationEvaluationPrediction{
		Model:         AllocationEvaluationModelSelectorManaged,
		Rate:          estimate.FinalRate,
		Source:        estimate.Calibration.Source,
		SampleCount:   estimate.Calibration.SampleCount,
		SelectedModel: selectedModel,
	}
}

func (report *AllocationCalibrationEvaluationReport) applyBestModelSummary() {
	report.ProductionModel = AllocationEvaluationModelWeightedHistory
	bestModel := ""
	bestMetrics := AllocationCalibrationEvaluationMetrics{}
	bestProfitModel := ""
	bestProfitMetrics := AllocationCalibrationEvaluationMetrics{}
	for model, metrics := range report.Models {
		if metrics.Count == 0 {
			continue
		}
		if bestModel == "" || evaluationMetricsBetter(metrics, bestMetrics) {
			bestModel = model
			bestMetrics = metrics
		}
		if bestProfitModel == "" || metrics.ProfitErrorHKD < bestProfitMetrics.ProfitErrorHKD {
			bestProfitModel = model
			bestProfitMetrics = metrics
		}
	}
	report.BestModel = bestModel
	report.BestModelByProfitError = bestProfitModel
	report.BestModelByClippedMAPE20 = bestModel
	report.BestClippedMAPE = bestMetrics.ClippedMAPE
	report.BestProfitErrorHKD = bestMetrics.ProfitErrorHKD
	report.BestMAE = bestMetrics.MAE
	report.ProductionModelStillBest = bestModel == report.ProductionModel
	report.RuleOnlyMetrics = report.Models[AllocationEvaluationModelRuleOnly]
	report.SelectorManagedProductionMetrics = report.Models[AllocationEvaluationModelSelectorManaged]
	if report.SelectorManagedProductionMetrics.Count > 0 {
		report.ProductionModelMetrics = report.SelectorManagedProductionMetrics
	} else {
		report.ProductionModelMetrics = report.Models[report.ProductionModel]
	}
	if rule := report.Models[AllocationEvaluationModelRuleOnly]; rule.ClippedMAPE > 0 && bestMetrics.ClippedMAPE > 0 {
		report.BestVsRuleImprovementPct = (rule.ClippedMAPE - bestMetrics.ClippedMAPE) / rule.ClippedMAPE * 100
	}
	if prod := report.Models[report.ProductionModel]; prod.ClippedMAPE > 0 && bestMetrics.ClippedMAPE > 0 {
		report.BestVsProdImprovementPct = (prod.ClippedMAPE - bestMetrics.ClippedMAPE) / prod.ClippedMAPE * 100
	}
	if rule := report.Models[AllocationEvaluationModelRuleOnly]; rule.MAE > 0 && bestMetrics.MAE > 0 {
		report.BestVsRuleMAEImprovementPct = (rule.MAE - bestMetrics.MAE) / rule.MAE * 100
	}
	if prod := report.Models[report.ProductionModel]; prod.MAE > 0 && bestMetrics.MAE > 0 {
		report.BestVsProdMAEImprovementPct = (prod.MAE - bestMetrics.MAE) / prod.MAE * 100
	}
	if rule := report.Models[AllocationEvaluationModelRuleOnly]; rule.ProfitErrorHKD > 0 && report.ProductionModelMetrics.ProfitErrorHKD > 0 {
		report.ProductionVsRuleImprovementPct = (rule.ProfitErrorHKD - report.ProductionModelMetrics.ProfitErrorHKD) / rule.ProfitErrorHKD * 100
	}
	if rule := report.Models[AllocationEvaluationModelRuleOnly]; rule.ProfitErrorHKD > 0 && report.SelectorManagedProductionMetrics.ProfitErrorHKD > 0 {
		report.SelectorVsRuleImprovementPct = (rule.ProfitErrorHKD - report.SelectorManagedProductionMetrics.ProfitErrorHKD) / rule.ProfitErrorHKD * 100
	}
}

func evaluationMetricsBetter(candidate, current AllocationCalibrationEvaluationMetrics) bool {
	if candidate.ClippedMAPE != current.ClippedMAPE {
		return candidate.ClippedMAPE < current.ClippedMAPE
	}
	if candidate.ProfitErrorHKD != current.ProfitErrorHKD {
		return candidate.ProfitErrorHKD < current.ProfitErrorHKD
	}
	return candidate.MAE < current.MAE
}

func allocationEvaluationWeightedHistoryV2(input AllocationInput, provider StaticAllocationCalibrationProvider) allocationEvaluationPrediction {
	return allocationEvaluationWeightedHistoryCustom(input, provider, AllocationEvaluationModelWeightedV2, allocationShrinkageWeightV2)
}

func allocationEvaluationWeightedHistoryV3(input AllocationInput, provider StaticAllocationCalibrationProvider) allocationEvaluationPrediction {
	return allocationEvaluationWeightedHistoryCustom(input, provider, AllocationEvaluationModelWeightedV3, allocationShrinkageWeightV3)
}

func allocationEvaluationWeightedHistoryCustom(input AllocationInput, provider StaticAllocationCalibrationProvider, model string, shrinkage func(int) float64) allocationEvaluationPrediction {
	rule := allocationEvaluationRuleOnly(input)
	bucket := AllocationCalibrationBucketForInput(input)
	var ladderWeightedSum float64
	var ladderWeightSum float64
	var ladderCount int
	var oneLotSum float64
	var oneLotCount int
	for _, sample := range provider.Samples {
		if !sampleMatchesAllocationBucket(sample, bucket) {
			continue
		}
		rate, ok := sampleAllocationRate(sample)
		if !ok {
			continue
		}
		if isLadderHistorySample(sample) {
			weight := allocationCalibrationSampleWeight(input, sample)
			ladderWeightedSum += rate * weight
			ladderWeightSum += weight
			ladderCount++
			continue
		}
		if !isOneLotAnchorSample(sample) || input.AppliedLots > 1 || bucket.ApplicationBucket != AllocationAmountSmall {
			continue
		}
		oneLotSum += rate
		oneLotCount++
	}
	count := ladderCount
	empiricalRate := 0.0
	source := AllocationSourceCalibratedLadder
	if count > 0 && ladderWeightSum > 0 {
		empiricalRate = ladderWeightedSum / ladderWeightSum
	} else if count == 0 && oneLotCount > 0 {
		count = oneLotCount
		empiricalRate = oneLotSum / float64(oneLotCount)
		source = AllocationSourceCalibratedOneLotAnchor
	}
	if count == 0 {
		return allocationEvaluationPrediction{
			Model:  model,
			Rate:   rule.Rate,
			Source: AllocationSourceRuleFallback,
		}
	}
	weight := shrinkage(count)
	return allocationEvaluationPrediction{
		Model:       model,
		Rate:        clipAllocationEvaluationRate(empiricalRate*weight + rule.Rate*(1-weight)),
		Source:      source,
		SampleCount: count,
	}
}

func allocationEvaluationInput(result AllocationLadderResult, tiers []int) (AllocationInput, bool) {
	if result.OfferPrice <= 0 || result.LotSize <= 0 || result.ApplicationLots <= 0 || result.ApplicationAmountHKD <= 0 {
		return AllocationInput{}, false
	}
	return AllocationInput{
		StockCode:                  result.StockCode,
		OfferPriceHKD:              result.OfferPrice,
		LotSize:                    result.LotSize,
		AppliedLots:                result.ApplicationLots,
		AppliedAmountHKD:           result.ApplicationAmountHKD,
		ApplicationLotTiers:        tiers,
		ApplicationLotTiersSource:  ApplicationLotTiersSourceHKEXProspectus,
		PublicSubscriptionMultiple: result.PublicSubscriptionMultiple,
		MarginSubscriptionMultiple: result.MarginSubscriptionMultiple,
		PublicOfferRatio:           result.PublicOfferRatio,
		ClawbackRatio:              result.ClawbackRatio,
		HasRealLadder:              len(tiers) > 0,
		ListingDate:                result.ListingDate,
	}, true
}

func allocationShrinkageWeightV2(sampleCount int) float64 {
	switch {
	case sampleCount <= 0:
		return 0
	case sampleCount <= 2:
		return 0.35
	case sampleCount <= 5:
		return 0.60
	case sampleCount <= 10:
		return 0.80
	default:
		return 0.92
	}
}

func allocationShrinkageWeightV3(sampleCount int) float64 {
	switch {
	case sampleCount <= 0:
		return 0
	case sampleCount <= 2:
		return 0.15
	case sampleCount <= 5:
		return 0.30
	case sampleCount <= 10:
		return 0.50
	default:
		return 0.65
	}
}

func clipAllocationEvaluationRate(value float64) float64 {
	switch {
	case value < allocationRateFloor:
		return allocationRateFloor
	case value > 1:
		return 1
	default:
		return value
	}
}

func allocationEvaluationActualRate(result AllocationLadderResult) (float64, bool) {
	switch {
	case result.ActualAllocationRate > 0:
		return result.ActualAllocationRate, true
	case result.ActualAllocatedAmountHKD > 0 && result.ApplicationAmountHKD > 0:
		return result.ActualAllocatedAmountHKD / result.ApplicationAmountHKD, true
	case result.ActualAllocatedLots > 0 && result.ApplicationLots > 0:
		return result.ActualAllocatedLots / float64(result.ApplicationLots), true
	default:
		return 0, false
	}
}

func allocationEvaluationTiersByStock(results []AllocationLadderResult) map[string][]int {
	seen := map[string]map[int]struct{}{}
	for _, result := range results {
		if result.StockCode == "" || result.ApplicationLots <= 0 {
			continue
		}
		if _, ok := seen[result.StockCode]; !ok {
			seen[result.StockCode] = map[int]struct{}{}
		}
		seen[result.StockCode][result.ApplicationLots] = struct{}{}
	}
	out := map[string][]int{}
	for stockCode, tiers := range seen {
		for lots := range tiers {
			out[stockCode] = append(out[stockCode], lots)
		}
		sort.Ints(out[stockCode])
	}
	return out
}

func allocationEvaluationReturnsByStock(returns []AllocationEvaluationReturnSample) map[string]float64 {
	out := make(map[string]float64, len(returns))
	for _, sample := range returns {
		code := normalizeAllocationEvaluationStockCode(sample.StockCode)
		if code == "" {
			continue
		}
		out[code] = sample.Day1ReturnPct
	}
	return out
}

func normalizeAllocationEvaluationStockCode(code string) string {
	return strings.ToUpper(strings.TrimSpace(code))
}

func sortedAllocationLadderResults(results []AllocationLadderResult) []AllocationLadderResult {
	out := make([]AllocationLadderResult, len(results))
	copy(out, results)
	sort.SliceStable(out, func(i, j int) bool {
		if !out[i].ListingDate.Equal(out[j].ListingDate) {
			return out[i].ListingDate.Before(out[j].ListingDate)
		}
		if out[i].StockCode != out[j].StockCode {
			return out[i].StockCode < out[j].StockCode
		}
		return out[i].ApplicationAmountHKD < out[j].ApplicationAmountHKD
	})
	return out
}

func addAllocationEvaluation(values map[string]*allocationEvaluationAccumulator, prediction allocationEvaluationPrediction, actual float64, result AllocationLadderResult, day1Return float64, hasDay1Return bool) {
	if _, ok := values[prediction.Model]; !ok {
		values[prediction.Model] = &allocationEvaluationAccumulator{}
	}
	values[prediction.Model].add(prediction, actual, result, day1Return, hasDay1Return)
}

func (a *allocationEvaluationAccumulator) add(prediction allocationEvaluationPrediction, actual float64, result AllocationLadderResult, day1Return float64, hasDay1Return bool) {
	err := prediction.Rate - actual
	absErr := math.Abs(err)
	applicationAmount := result.ApplicationAmountHKD
	if applicationAmount <= 0 && result.ApplicationLots > 0 && result.LotSize > 0 && result.OfferPrice > 0 {
		applicationAmount = float64(result.ApplicationLots*result.LotSize) * result.OfferPrice
	}
	exposureError := absErr * applicationAmount
	a.count++
	a.sumClippedMAPE += clippedAllocationMAPE(prediction.Rate, actual)
	a.sumClippedMAPE5 += clippedAllocationMAPEWithCap(prediction.Rate, actual, 5)
	a.sumClippedMAPE10 += clippedAllocationMAPEWithCap(prediction.Rate, actual, 10)
	a.sumClippedMAPE20 += clippedAllocationMAPEWithCap(prediction.Rate, actual, 20)
	a.sumClippedMAPE50 += clippedAllocationMAPEWithCap(prediction.Rate, actual, 50)
	a.sumProfitErrorHKD += allocationProfitErrorHKD(prediction.Rate, actual, result, day1Return, hasDay1Return)
	a.sumExposureErrorHKD += exposureError
	if hasDay1Return {
		a.profitErrorPnLCount++
	} else {
		a.profitErrorFallbackCount++
	}
	a.sumAbs += absErr
	a.sumAmountWeightedAbs += exposureError
	a.sumApplicationAmount += applicationAmount
	a.sumSq += err * err
	a.sumBias += err
	a.sumActual += actual
	a.sumPredicted += prediction.Rate
	if prediction.Source == AllocationSourceRuleFallback || prediction.Source == "" {
		a.ruleFallbackCount++
	} else {
		a.calibratedCount++
	}
	if a.stockAbsErrors == nil {
		a.stockAbsErrors = map[string]float64{}
		a.stockCounts = map[string]int{}
	}
	code := normalizeAllocationEvaluationStockCode(result.StockCode)
	if code == "" {
		code = "unknown"
	}
	a.stockAbsErrors[code] += absErr
	a.stockCounts[code]++
	a.exposureErrors = append(a.exposureErrors, exposureError)
}

func (a *allocationEvaluationAccumulator) metrics() AllocationCalibrationEvaluationMetrics {
	if a == nil || a.count == 0 {
		return AllocationCalibrationEvaluationMetrics{}
	}
	count := float64(a.count)
	return AllocationCalibrationEvaluationMetrics{
		Count:                            a.count,
		ClippedMAPE:                      a.sumClippedMAPE / count,
		ClippedMAPE5:                     a.sumClippedMAPE5 / count,
		ClippedMAPE10:                    a.sumClippedMAPE10 / count,
		ClippedMAPE20:                    a.sumClippedMAPE20 / count,
		ClippedMAPE50:                    a.sumClippedMAPE50 / count,
		ProfitErrorHKD:                   a.sumProfitErrorHKD / count,
		AllocationProfitExposureErrorHKD: a.sumExposureErrorHKD / count,
		ProfitErrorPnLCount:              a.profitErrorPnLCount,
		ProfitErrorFallbackCount:         a.profitErrorFallbackCount,
		AmountWeightedAbsError:           safeDivide(a.sumAmountWeightedAbs, a.sumApplicationAmount),
		PerStockAvgError:                 a.perStockAvgError(),
		WorstDecileError:                 a.worstDecileError(),
		MAE:                              a.sumAbs / count,
		RMSE:                             math.Sqrt(a.sumSq / count),
		Bias:                             a.sumBias / count,
		MeanActual:                       a.sumActual / count,
		MeanPredicted:                    a.sumPredicted / count,
		CalibratedCount:                  a.calibratedCount,
		RuleFallbackCount:                a.ruleFallbackCount,
	}
}

func clippedAllocationMAPE(predicted, actual float64) float64 {
	return clippedAllocationMAPEWithCap(predicted, actual, allocationEvaluationMAPEClip)
}

func clippedAllocationMAPEWithCap(predicted, actual, capValue float64) float64 {
	denominator := math.Max(math.Abs(actual), allocationEvaluationMAPEDenominatorFloor)
	value := math.Abs(predicted-actual) / denominator
	if value > capValue {
		return capValue
	}
	return value
}

func allocationProfitErrorHKD(predicted, actual float64, result AllocationLadderResult, day1Return float64, hasDay1Return bool) float64 {
	applicationAmount := result.ApplicationAmountHKD
	if applicationAmount <= 0 && result.ApplicationLots > 0 && result.LotSize > 0 && result.OfferPrice > 0 {
		applicationAmount = float64(result.ApplicationLots*result.LotSize) * result.OfferPrice
	}
	if applicationAmount <= 0 {
		return 0
	}
	allocationErrorHKD := math.Abs(predicted-actual) * applicationAmount
	if !hasDay1Return {
		return allocationErrorHKD
	}
	return allocationErrorHKD * math.Abs(day1Return)
}

func (a *allocationEvaluationAccumulator) perStockAvgError() float64 {
	if a == nil || len(a.stockCounts) == 0 {
		return 0
	}
	var sum float64
	var count int
	for stockCode, rowCount := range a.stockCounts {
		if rowCount <= 0 {
			continue
		}
		sum += a.stockAbsErrors[stockCode] / float64(rowCount)
		count++
	}
	return safeDivide(sum, float64(count))
}

func (a *allocationEvaluationAccumulator) worstDecileError() float64 {
	if a == nil || len(a.exposureErrors) == 0 {
		return 0
	}
	values := make([]float64, len(a.exposureErrors))
	copy(values, a.exposureErrors)
	sort.Float64s(values)
	start := int(math.Floor(float64(len(values)) * 0.90))
	if start >= len(values) {
		start = len(values) - 1
	}
	var sum float64
	for _, value := range values[start:] {
		sum += value
	}
	return safeDivide(sum, float64(len(values)-start))
}

func safeDivide(numerator, denominator float64) float64 {
	if denominator == 0 {
		return 0
	}
	return numerator / denominator
}

func (report *AllocationCalibrationEvaluationReport) applyWalkForwardDate(listingDate time.Time) {
	if listingDate.IsZero() {
		return
	}
	date := listingDate.Format("2006-01-02")
	if report.WalkForwardStartDate == "" || date < report.WalkForwardStartDate {
		report.WalkForwardStartDate = date
	}
	if report.WalkForwardEndDate == "" || date > report.WalkForwardEndDate {
		report.WalkForwardEndDate = date
	}
}

func allocationEvaluationPeriod(listingDate time.Time) string {
	if listingDate.IsZero() {
		return "unknown"
	}
	return listingDate.Format("2006-01")
}

func allocationEvaluationBPositionSlice(input AllocationInput) string {
	group := allocationApplicationGroup(input.AppliedAmountHKD)
	if group != allocationApplicationGroupB {
		return "none"
	}
	effectiveHead := effectiveBHeadLots(input.ApplicationLotTiers, input.ApplicationLotTiersSource, input.OfferPriceHKD, input.LotSize)
	ratio, _, rankPct, _ := allocationBContinuousPosition(input, effectiveHead, group)
	switch {
	case effectiveHead <= 0:
		return "missing_effective_b_head"
	case ratio <= 1:
		return "b_head"
	case rankPct >= 0.67:
		return "b_top"
	default:
		return "b_mid"
	}
}

func writeEvaluationMetricsTable(b *strings.Builder, values map[string]AllocationCalibrationEvaluationMetrics) {
	b.WriteString("| model | count | clipped_mape@20 | clipped_mape@5 | clipped_mape@10 | clipped_mape@50 | profit_error_hkd | exposure_error_hkd | amount_weighted_abs_error | per_stock_avg_error | worst_decile_error | pnl_error_rows | exposure_fallback_rows | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |\n")
	b.WriteString("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, model := range sortedEvaluationModels(values) {
		metrics := values[model]
		b.WriteString(fmt.Sprintf(
			"| %s | %d | %.6f | %.6f | %.6f | %.6f | %.2f | %.2f | %.8f | %.8f | %.2f | %d | %d | %.8f | %.8f | %.8f | %.8f | %.8f | %d | %d |\n",
			model,
			metrics.Count,
			metrics.ClippedMAPE,
			metrics.ClippedMAPE5,
			metrics.ClippedMAPE10,
			metrics.ClippedMAPE50,
			metrics.ProfitErrorHKD,
			metrics.AllocationProfitExposureErrorHKD,
			metrics.AmountWeightedAbsError,
			metrics.PerStockAvgError,
			metrics.WorstDecileError,
			metrics.ProfitErrorPnLCount,
			metrics.ProfitErrorFallbackCount,
			metrics.MAE,
			metrics.RMSE,
			metrics.Bias,
			metrics.MeanActual,
			metrics.MeanPredicted,
			metrics.CalibratedCount,
			metrics.RuleFallbackCount,
		))
	}
}

func writeBucketTuningTable(b *strings.Builder, values []AllocationCalibrationBucketTuningRecommendation) {
	b.WriteString("| bucket | count | production_model | production_clipped_mape | best_model | best_clipped_mape | best_profit_error_hkd | improvement | promote | recommendation |\n")
	b.WriteString("|---|---:|---|---:|---|---:|---:|---:|---|---|\n")
	for _, value := range values {
		b.WriteString(fmt.Sprintf(
			"| %s | %d | %s | %.6f | %s | %.6f | %.2f | %.2f%% | %t | %s |\n",
			value.Bucket,
			value.Count,
			value.ProductionModel,
			value.ProductionClippedMAPE,
			value.BestModel,
			value.BestClippedMAPE,
			value.BestProfitErrorHKD,
			value.ImprovementPct,
			value.PromoteCandidate,
			value.Recommendation,
		))
	}
}

func sortedEvaluationModels(values map[string]AllocationCalibrationEvaluationMetrics) []string {
	preferred := []string{
		AllocationEvaluationModelRuleOnly,
		AllocationEvaluationModelBucketEmpirical,
		AllocationEvaluationModelWeightedHistory,
		AllocationEvaluationModelSelectorManaged,
		AllocationEvaluationModelWeightedV2,
		AllocationEvaluationModelWeightedV3,
	}
	seen := map[string]struct{}{}
	out := []string{}
	for _, model := range preferred {
		if _, ok := values[model]; ok {
			out = append(out, model)
			seen[model] = struct{}{}
		}
	}
	for model := range values {
		if _, ok := seen[model]; !ok {
			out = append(out, model)
		}
	}
	sort.Strings(out[len(seen):])
	return out
}

func sortedSegmentKeys(values map[string]AllocationCalibrationSegmentStats) []string {
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}

func sortedPeriodKeys(values map[string]map[string]AllocationCalibrationEvaluationMetrics) []string {
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}

func emptySegment(value string) string {
	if strings.TrimSpace(value) == "" {
		return "none"
	}
	return value
}
