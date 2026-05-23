package hkipo

import (
	"fmt"
	"math"
	"sort"
	"strings"
)

const (
	AllocationEvaluationModelRuleOnly        = "rule_only"
	AllocationEvaluationModelBucketEmpirical = "bucket_empirical"
	AllocationEvaluationModelWeightedHistory = "weighted_ladder_history"
	AllocationEvaluationModelWeightedV2      = "weighted_ladder_history_v2"
)

type AllocationCalibrationEvaluationReport struct {
	TotalRows                     int                                                     `json:"total_rows"`
	EvaluatedRows                 int                                                     `json:"evaluated_rows"`
	SkippedRows                   int                                                     `json:"skipped_rows"`
	BestModel                     string                                                  `json:"best_model"`
	BestMAE                       float64                                                 `json:"best_mae"`
	BestVsRuleMAEImprovementPct   float64                                                 `json:"best_vs_rule_mae_improvement_pct"`
	BestVsProdMAEImprovementPct   float64                                                 `json:"best_vs_prod_mae_improvement_pct"`
	ProductionModel               string                                                  `json:"production_model"`
	ProductionModelStillBest      bool                                                    `json:"production_model_still_best"`
	BucketTuningRecommendations   []AllocationCalibrationBucketTuningRecommendation       `json:"bucket_tuning_recommendations,omitempty"`
	BucketTuningPromoteCandidates []AllocationCalibrationBucketTuningRecommendation       `json:"bucket_tuning_promote_candidates,omitempty"`
	Models                        map[string]AllocationCalibrationEvaluationMetrics       `json:"models"`
	Segments                      map[string]map[string]AllocationCalibrationSegmentStats `json:"segments,omitempty"`
}

type AllocationCalibrationSegmentStats struct {
	Models map[string]AllocationCalibrationEvaluationMetrics `json:"models"`
}

type AllocationCalibrationBucketTuningRecommendation struct {
	Bucket            string  `json:"bucket"`
	Count             int     `json:"count"`
	ProductionModel   string  `json:"production_model"`
	ProductionMAE     float64 `json:"production_mae"`
	ProductionBias    float64 `json:"production_bias"`
	BestModel         string  `json:"best_model"`
	BestMAE           float64 `json:"best_mae"`
	BestBias          float64 `json:"best_bias"`
	ImprovementPct    float64 `json:"improvement_pct"`
	PromoteCandidate  bool    `json:"promote_candidate"`
	Recommendation    string  `json:"recommendation"`
	CalibratedCount   int     `json:"calibrated_count"`
	RuleFallbackCount int     `json:"rule_fallback_count"`
}

type AllocationCalibrationEvaluationMetrics struct {
	Count             int     `json:"count"`
	MAE               float64 `json:"mae"`
	RMSE              float64 `json:"rmse"`
	Bias              float64 `json:"bias"`
	MeanActual        float64 `json:"mean_actual"`
	MeanPredicted     float64 `json:"mean_predicted"`
	CalibratedCount   int     `json:"calibrated_count"`
	RuleFallbackCount int     `json:"rule_fallback_count"`
}

type allocationEvaluationPrediction struct {
	Model       string
	Rate        float64
	Source      string
	SampleCount int
}

type allocationEvaluationAccumulator struct {
	count             int
	sumAbs            float64
	sumSq             float64
	sumBias           float64
	sumActual         float64
	sumPredicted      float64
	calibratedCount   int
	ruleFallbackCount int
}

func EvaluateAllocationCalibration(results []AllocationLadderResult) AllocationCalibrationEvaluationReport {
	samples := BuildAllocationCalibrationSamplesFromLadders(results)
	provider := StaticAllocationCalibrationProvider{Samples: samples}
	tiersByStock := allocationEvaluationTiersByStock(results)

	overall := map[string]*allocationEvaluationAccumulator{}
	segments := map[string]map[string]map[string]*allocationEvaluationAccumulator{}
	report := AllocationCalibrationEvaluationReport{
		TotalRows: len(results),
		Models:    map[string]AllocationCalibrationEvaluationMetrics{},
		Segments:  map[string]map[string]AllocationCalibrationSegmentStats{},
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
		predictions := []allocationEvaluationPrediction{
			allocationEvaluationRuleOnly(input),
			allocationEvaluationBucketEmpirical(input, provider),
			allocationEvaluationWeightedHistory(input, provider),
			allocationEvaluationWeightedHistoryV2(input, provider),
		}
		bucket := AllocationCalibrationBucketForInput(input)
		segmentKeys := map[string]string{
			"demand":             bucket.DemandBucket,
			"application_amount": bucket.ApplicationBucket,
			"allocation_pool":    bucket.AllocationPool,
			"b_position":         emptySegment(bucket.BPosition),
			"bucket":             bucket.Key,
		}
		for _, prediction := range predictions {
			addAllocationEvaluation(overall, prediction, actual)
			for segmentName, segmentKey := range segmentKeys {
				if _, ok := segments[segmentName]; !ok {
					segments[segmentName] = map[string]map[string]*allocationEvaluationAccumulator{}
				}
				if _, ok := segments[segmentName][segmentKey]; !ok {
					segments[segmentName][segmentKey] = map[string]*allocationEvaluationAccumulator{}
				}
				addAllocationEvaluation(segments[segmentName][segmentKey], prediction, actual)
			}
		}
		report.EvaluatedRows++
	}

	for model, accumulator := range overall {
		report.Models[model] = accumulator.metrics()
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
	return report
}

func RenderAllocationCalibrationEvaluationMarkdown(report AllocationCalibrationEvaluationReport) string {
	var b strings.Builder
	b.WriteString("# HKIPO Allocation Calibration Evaluation\n\n")
	b.WriteString("## Overview\n\n")
	b.WriteString(fmt.Sprintf("- total_rows: %d\n", report.TotalRows))
	b.WriteString(fmt.Sprintf("- evaluated_rows: %d\n", report.EvaluatedRows))
	b.WriteString(fmt.Sprintf("- skipped_rows: %d\n", report.SkippedRows))
	b.WriteString(fmt.Sprintf("- production_model: %s\n", report.ProductionModel))
	b.WriteString(fmt.Sprintf("- best_model: %s\n", report.BestModel))
	b.WriteString(fmt.Sprintf("- production_model_still_best: %t\n", report.ProductionModelStillBest))
	b.WriteString(fmt.Sprintf("- best_vs_rule_mae_improvement_pct: %.2f%%\n", report.BestVsRuleMAEImprovementPct))
	b.WriteString(fmt.Sprintf("- best_vs_prod_mae_improvement_pct: %.2f%%\n", report.BestVsProdMAEImprovementPct))
	b.WriteString("\n## Model Metrics\n\n")
	writeEvaluationMetricsTable(&b, report.Models)
	if len(report.BucketTuningRecommendations) > 0 {
		b.WriteString("\n## Bucket Tuning Recommendations\n\n")
		writeBucketTuningTable(&b, report.BucketTuningRecommendations)
	}
	for _, segmentName := range []string{"demand", "application_amount", "allocation_pool", "b_position"} {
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
		if !ok || prod.Count < minBucketTuningRows || prod.MAE <= 0 {
			continue
		}
		bestModel := ""
		best := AllocationCalibrationEvaluationMetrics{}
		for model, metrics := range stats.Models {
			if metrics.Count != prod.Count || metrics.Count < minBucketTuningRows {
				continue
			}
			if bestModel == "" || metrics.MAE < best.MAE {
				bestModel = model
				best = metrics
			}
		}
		if bestModel == "" {
			continue
		}
		improvementPct := (prod.MAE - best.MAE) / prod.MAE * 100
		promote := bestModel != report.ProductionModel && improvementPct >= minBucketTuningImprovementPC
		recommendation := "keep_production_model"
		if promote {
			recommendation = "evaluate_bucket_override"
		}
		item := AllocationCalibrationBucketTuningRecommendation{
			Bucket:            bucket,
			Count:             prod.Count,
			ProductionModel:   report.ProductionModel,
			ProductionMAE:     prod.MAE,
			ProductionBias:    prod.Bias,
			BestModel:         bestModel,
			BestMAE:           best.MAE,
			BestBias:          best.Bias,
			ImprovementPct:    improvementPct,
			PromoteCandidate:  promote,
			Recommendation:    recommendation,
			CalibratedCount:   best.CalibratedCount,
			RuleFallbackCount: best.RuleFallbackCount,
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
	for _, sample := range provider.SamplesBefore(input.ListingDate) {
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
	input.CalibrationSamples = nil
	input.CalibrationProvider = provider
	result := EstimateAllocation(input)
	return allocationEvaluationPrediction{
		Model:       AllocationEvaluationModelWeightedHistory,
		Rate:        result.ExpectedAllocationRate,
		Source:      result.AllocationSource,
		SampleCount: result.CalibrationSampleCount,
	}
}

func (report *AllocationCalibrationEvaluationReport) applyBestModelSummary() {
	report.ProductionModel = AllocationEvaluationModelWeightedHistory
	bestModel := ""
	bestMAE := 0.0
	for model, metrics := range report.Models {
		if metrics.Count == 0 {
			continue
		}
		if bestModel == "" || metrics.MAE < bestMAE {
			bestModel = model
			bestMAE = metrics.MAE
		}
	}
	report.BestModel = bestModel
	report.BestMAE = bestMAE
	report.ProductionModelStillBest = bestModel == report.ProductionModel
	if rule := report.Models[AllocationEvaluationModelRuleOnly]; rule.MAE > 0 && bestMAE > 0 {
		report.BestVsRuleMAEImprovementPct = (rule.MAE - bestMAE) / rule.MAE * 100
	}
	if prod := report.Models[report.ProductionModel]; prod.MAE > 0 && bestMAE > 0 {
		report.BestVsProdMAEImprovementPct = (prod.MAE - bestMAE) / prod.MAE * 100
	}
}

func allocationEvaluationWeightedHistoryV2(input AllocationInput, provider StaticAllocationCalibrationProvider) allocationEvaluationPrediction {
	return allocationEvaluationWeightedHistoryCustom(input, provider, AllocationEvaluationModelWeightedV2, allocationShrinkageWeightV2)
}

func allocationEvaluationWeightedHistoryCustom(input AllocationInput, provider StaticAllocationCalibrationProvider, model string, shrinkage func(int) float64) allocationEvaluationPrediction {
	rule := allocationEvaluationRuleOnly(input)
	bucket := AllocationCalibrationBucketForInput(input)
	var ladderWeightedSum float64
	var ladderWeightSum float64
	var ladderCount int
	var oneLotSum float64
	var oneLotCount int
	for _, sample := range provider.SamplesBefore(input.ListingDate) {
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

func addAllocationEvaluation(values map[string]*allocationEvaluationAccumulator, prediction allocationEvaluationPrediction, actual float64) {
	if _, ok := values[prediction.Model]; !ok {
		values[prediction.Model] = &allocationEvaluationAccumulator{}
	}
	values[prediction.Model].add(prediction, actual)
}

func (a *allocationEvaluationAccumulator) add(prediction allocationEvaluationPrediction, actual float64) {
	err := prediction.Rate - actual
	a.count++
	a.sumAbs += math.Abs(err)
	a.sumSq += err * err
	a.sumBias += err
	a.sumActual += actual
	a.sumPredicted += prediction.Rate
	if prediction.Source == AllocationSourceRuleFallback || prediction.Source == "" {
		a.ruleFallbackCount++
	} else {
		a.calibratedCount++
	}
}

func (a *allocationEvaluationAccumulator) metrics() AllocationCalibrationEvaluationMetrics {
	if a == nil || a.count == 0 {
		return AllocationCalibrationEvaluationMetrics{}
	}
	count := float64(a.count)
	return AllocationCalibrationEvaluationMetrics{
		Count:             a.count,
		MAE:               a.sumAbs / count,
		RMSE:              math.Sqrt(a.sumSq / count),
		Bias:              a.sumBias / count,
		MeanActual:        a.sumActual / count,
		MeanPredicted:     a.sumPredicted / count,
		CalibratedCount:   a.calibratedCount,
		RuleFallbackCount: a.ruleFallbackCount,
	}
}

func writeEvaluationMetricsTable(b *strings.Builder, values map[string]AllocationCalibrationEvaluationMetrics) {
	b.WriteString("| model | count | mae | rmse | bias | mean_actual | mean_predicted | calibrated | fallback |\n")
	b.WriteString("|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, model := range sortedEvaluationModels(values) {
		metrics := values[model]
		b.WriteString(fmt.Sprintf(
			"| %s | %d | %.8f | %.8f | %.8f | %.8f | %.8f | %d | %d |\n",
			model,
			metrics.Count,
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
	b.WriteString("| bucket | count | production_model | production_mae | best_model | best_mae | improvement | promote | recommendation |\n")
	b.WriteString("|---|---:|---|---:|---|---:|---:|---|---|\n")
	for _, value := range values {
		b.WriteString(fmt.Sprintf(
			"| %s | %d | %s | %.8f | %s | %.8f | %.2f%% | %t | %s |\n",
			value.Bucket,
			value.Count,
			value.ProductionModel,
			value.ProductionMAE,
			value.BestModel,
			value.BestMAE,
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
		AllocationEvaluationModelWeightedV2,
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

func emptySegment(value string) string {
	if strings.TrimSpace(value) == "" {
		return "none"
	}
	return value
}
