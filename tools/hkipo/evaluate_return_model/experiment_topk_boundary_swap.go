package main

import (
	"errors"
	"fmt"
	"math"
	"sort"
	"strings"
	"time"

	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"
)

type expTopKBoundarySwapReport struct {
	GeneratedAt             time.Time                     `json:"generated_at"`
	Mode                    string                        `json:"mode"`
	ModelKey                string                        `json:"model_key"`
	PromotionTarget         string                        `json:"promotion_target"`
	LeakageGuardPass        bool                          `json:"leakage_guard_pass"`
	LiveFeatureAllowlist    []string                      `json:"live_feature_allowlist"`
	BaselineMetrics         map[string]returnModelMetrics `json:"baseline_metrics"`
	R40Metrics              returnModelMetrics            `json:"r40_metrics"`
	R41Metrics              returnModelMetrics            `json:"r41_metrics"`
	ExperimentMetrics       returnModelMetrics            `json:"experiment_metrics"`
	Diagnostics             expTopKSwapDiagnostics        `json:"diagnostics"`
	AbsoluteR39Pass         bool                          `json:"absolute_r39_pass"`
	AbsoluteR39GuardReason  string                        `json:"absolute_r39_guard_reason"`
	R44PromotionCandidate   bool                          `json:"r44_promotion_candidate"`
	R44PromotionGuardReason string                        `json:"r44_promotion_guard_reason"`
}

type expTopKSwapDiagnostics struct {
	BatchCount                  int     `json:"batch_count"`
	SwapCount                   int     `json:"swap_count"`
	AdjustedRows                int     `json:"adjusted_rows"`
	R41SelectedNegativeIPOCount int     `json:"r41_selected_negative_ipo_count"`
	ExpSelectedNegativeIPOCount int     `json:"exp_selected_negative_ipo_count"`
	RemovedFalsePositivesCount  int     `json:"removed_false_positives_count"`
	SacrificedWinnersCount      int     `json:"sacrificed_winners_count"`
	TopKOverlapWithR41          float64 `json:"top_k_overlap_with_r41"`
	TopKOverlapWithActual       float64 `json:"top_k_overlap_with_actual"`
}

type expSwapCandidate struct {
	Index        int
	RiskScore    float64
	TailScore    float64
	OriginalRank int
}

func runExpTopKBoundarySwap(inputPath, allocationPath, mode string) (expTopKBoundarySwapReport, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return expTopKBoundarySwapReport{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return expTopKBoundarySwapReport{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return expTopKBoundarySwapReport{}, err
	}
	defer sqlDB.Close()

	genes := map[string]*store.GeneRecord{}
	for key, id := range map[string]uint{modelR39: 39, modelR31: 31, modelR29: 29} {
		gene, err := loadOptionalReturnGene(db, id)
		if err != nil {
			return expTopKBoundarySwapReport{}, fmt.Errorf("load %s: %w", key, err)
		}
		genes[key] = gene
	}
	if genes[modelR39] == nil {
		return expTopKBoundarySwapReport{}, errors.New("R39 gene not found")
	}
	params := map[string]hkipo.Params{}
	for key, gene := range genes {
		if gene == nil {
			continue
		}
		decoded, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return expTopKBoundarySwapReport{}, fmt.Errorf("decode %s param_pack: %w", key, err)
		}
		params[key] = decoded
	}

	metrics, diagnostics := evaluateExpTopKBoundarySwap(events, allocationSamples, mode, params)
	report := expTopKBoundarySwapReport{
		GeneratedAt:          time.Now().UTC(),
		Mode:                 mode,
		ModelKey:             modelExpTopKSwap,
		PromotionTarget:      "R44",
		LeakageGuardPass:     mode == "walk_forward",
		LiveFeatureAllowlist: r40LiveFeatureAllowlist(),
		BaselineMetrics: map[string]returnModelMetrics{
			modelR39:           metrics[modelR39],
			modelR31:           metrics[modelR31],
			modelR29:           metrics[modelR29],
			modelMarketPriorV2: metrics[modelMarketPriorV2],
		},
		R40Metrics:        metrics[modelR40],
		R41Metrics:        metrics[modelR41],
		ExperimentMetrics: metrics[modelExpTopKSwap],
		Diagnostics:       diagnostics,
	}
	report.AbsoluteR39Pass, report.AbsoluteR39GuardReason = absoluteR39Guard(metrics[modelR39], metrics[modelExpTopKSwap], mode == "walk_forward")
	report.R44PromotionCandidate, report.R44PromotionGuardReason = r44PromotionTargetGuard(metrics[modelR39], metrics[modelExpTopKSwap], mode == "walk_forward")
	return report, nil
}

func evaluateExpTopKBoundarySwap(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, mode string, params map[string]hkipo.Params) (map[string]returnModelMetrics, expTopKSwapDiagnostics) {
	modelKeys := []string{modelR39, modelR31, modelR29, modelMarketPriorV2, modelR40, modelR41, modelExpTopKSwap}
	aggregates := map[string]*modelAggregate{}
	for _, key := range modelKeys {
		aggregates[key] = &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	}
	allocationProvider := hkipo.StaticAllocationCalibrationProvider{Samples: allocationSamples}
	diagnostics := expTopKSwapDiagnostics{}

	for _, batch := range groupBatches(events) {
		trainEvents := trainingEventsForBatch(events, batch, mode)
		trainSamples := hkipo.EnrichCalibrationSamplesByDecision(toCalibrationSamples(trainEvents))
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

		predictionsByCandidate := make([]map[string]modelPrediction, len(batch.Events))
		r39EVs := make([]float64, len(batch.Events))
		r41EVs := make([]float64, len(batch.Events))
		exposures := make([]float64, len(batch.Events))
		for i := range batch.Events {
			candidate := enriched[i]
			exposure := allocationExposureHKD(candidate)
			exposures[i] = exposure
			rulePrediction := hkipo.PredictReturnFromCandidateFeatures(candidate, hkipo.DefaultParams())
			marketPrediction := predictMarketBucketBaseline(candidate, trainSamples)
			priorPrediction := predictMarketRegimePriorV2(candidate, rulePrediction.ExpectedReturnPct, trainSamples, marketPrediction)
			predictions := map[string]modelPrediction{modelMarketPriorV2: priorPrediction}
			for _, key := range []string{modelR39, modelR31, modelR29} {
				modelParams, ok := params[key]
				if !ok {
					continue
				}
				prediction := hkipo.PredictReturnFromCandidateFeatures(candidate, modelParams)
				predictions[key] = modelPrediction{
					Model:           key,
					Source:          prediction.Source,
					PredictedReturn: prediction.ExpectedReturnPct,
					LossProbability: prediction.LossProbability,
				}
			}
			if r39Prediction, ok := predictions[modelR39]; ok {
				r39EVs[i] = exposure * r39Prediction.PredictedReturn
			}
			predictionsByCandidate[i] = predictions
		}
		r39Ranks := rankIndexesDesc(r39EVs)
		k := int(math.Ceil(float64(len(batch.Events)) * 0.30))
		if k < 1 {
			k = 1
		}
		for i := range batch.Events {
			candidate := enriched[i]
			predictions := predictionsByCandidate[i]
			baseReturn := r40BaseReturn(predictions)
			r40Prediction := predictR40(candidate, baseReturn, exposures[i], trainSamples, enriched)
			predictions[modelR40] = r40Prediction
			r41Prediction := predictR41(candidate, baseReturn, exposures[i], r40Prediction, trainSamples, enriched, r39Ranks[i], k)
			predictions[modelR41] = r41Prediction
			r41EVs[i] = r41Prediction.PredictedEVHKD
		}

		expEVs := append([]float64(nil), r41EVs...)
		r41Ranks := rankIndexesDesc(r41EVs)
		swaps, adjusted := applyExpTopKBoundarySwaps(enriched, expEVs, r41EVs, r41Ranks, k)
		diagnostics.SwapCount += swaps
		diagnostics.AdjustedRows += adjusted
		if len(batch.Events) >= 2 {
			diagnostics.BatchCount++
		}

		batchRows := map[string]modelBatch{}
		for _, key := range modelKeys {
			batchRows[key] = makeModelBatch(batch.DecisionMS)
		}
		for i, event := range batch.Events {
			candidate := enriched[i]
			actualReturn := event.ActualExitReturnPct
			exposure := exposures[i]
			fixedFee := hkipo.FixedApplicationFeeHKD(hkipo.DefaultParams())
			tradingFee := exposure * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))
			predictions := predictionsByCandidate[i]
			expPrediction := predictions[modelR41]
			expPrediction.Model = modelExpTopKSwap
			expPrediction.Source = modelExpTopKSwap
			expPrediction.PredictedEVHKD = expEVs[i]
			expPrediction.AlphaAdjustment = safeRatio(expEVs[i]-r41EVs[i], exposure)
			if math.Abs(expPrediction.AlphaAdjustment) > 0.000001 {
				expPrediction.BucketLevel = "topk_boundary_swap"
			} else {
				expPrediction.Fallback = "r41_inherited"
				expPrediction.BucketLevel = "base_only"
			}
			predictions[modelExpTopKSwap] = expPrediction

			for _, key := range modelKeys {
				prediction, ok := predictions[key]
				if !ok {
					continue
				}
				row := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, prediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
				if prediction.PredictedEVHKD != 0 {
					row = makeModelRowWithPredictedEV(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, prediction.PredictedReturn, actualReturn, prediction.PredictedEVHKD, exposure*actualReturn, fixedFee, tradingFee)
				}
				updateAggregateMeta(aggregates[key], prediction)
				aggregates[key].Rows = append(aggregates[key].Rows, row)
				currentBatch := batchRows[key]
				currentBatch.StockCodes = append(currentBatch.StockCodes, candidate.StockCode)
				currentBatch.PredictedEVs = append(currentBatch.PredictedEVs, row.PredictedEVHKD)
				currentBatch.ActualEVs = append(currentBatch.ActualEVs, row.ActualEVHKD)
				batchRows[key] = currentBatch
			}
		}
		for _, key := range modelKeys {
			if len(batchRows[key].StockCodes) > 0 {
				aggregates[key].Batches = append(aggregates[key].Batches, batchRows[key])
			}
		}
	}

	metrics := map[string]returnModelMetrics{}
	for _, key := range modelKeys {
		metrics[key] = computeMetrics(aggregates[key])
	}
	selection := buildR42SelectedDiagnostics(aggregates[modelR41], aggregates[modelExpTopKSwap], diagnostics.AdjustedRows, diagnostics.SwapCount)
	diagnostics.R41SelectedNegativeIPOCount = selection.R41SelectedNegativeIPOCount
	diagnostics.ExpSelectedNegativeIPOCount = selection.R42SelectedNegativeIPOCount
	diagnostics.RemovedFalsePositivesCount = selection.RemovedFalsePositivesCount
	diagnostics.SacrificedWinnersCount = selection.SacrificedWinnersCount
	diagnostics.TopKOverlapWithR41 = selection.TopKOverlapWithR41
	diagnostics.TopKOverlapWithActual = selection.TopKOverlapWithActual
	return metrics, diagnostics
}

func applyExpTopKBoundarySwaps(candidates []hkipo.CandidateSnapshot, expEVs, r41EVs []float64, r41Ranks map[int]int, k int) (int, int) {
	selected := make([]expSwapCandidate, 0)
	replacements := make([]expSwapCandidate, 0)
	adjusted := 0
	for i, candidate := range candidates {
		rank := r41Ranks[i]
		risk := expBoundaryRiskScore(candidate)
		tail := expBoundaryTailScore(candidate)
		if rank <= k+3 && r41EVs[i] > 0 && r41EVs[i] <= 50 && risk >= 0.50 && tail < 0.70 {
			expEVs[i] = -0.01
			adjusted++
			continue
		}
		switch {
		case rank >= maxInt(1, k-1) && rank <= k && risk >= 0.62 && tail < 0.55:
			selected = append(selected, expSwapCandidate{Index: i, RiskScore: risk, TailScore: tail, OriginalRank: rank})
		case rank >= k+1 && rank <= k+3 && tail >= 0.45 && risk <= 0.55:
			replacements = append(replacements, expSwapCandidate{Index: i, RiskScore: risk, TailScore: tail, OriginalRank: rank})
		}
	}
	sort.SliceStable(selected, func(i, j int) bool {
		if selected[i].RiskScore == selected[j].RiskScore {
			return selected[i].OriginalRank > selected[j].OriginalRank
		}
		return selected[i].RiskScore > selected[j].RiskScore
	})
	sort.SliceStable(replacements, func(i, j int) bool {
		if replacements[i].TailScore == replacements[j].TailScore {
			return replacements[i].OriginalRank < replacements[j].OriginalRank
		}
		return replacements[i].TailScore > replacements[j].TailScore
	})
	swapCount := minInt(len(selected), len(replacements))
	if swapCount > 1 {
		swapCount = 1
	}
	for i := 0; i < swapCount; i++ {
		outIdx := selected[i].Index
		inIdx := replacements[i].Index
		if replacements[i].RiskScore >= selected[i].RiskScore && replacements[i].TailScore <= selected[i].TailScore {
			continue
		}
		highEV := math.Max(r41EVs[outIdx], r41EVs[inIdx])
		lowEV := math.Min(r41EVs[outIdx], r41EVs[inIdx])
		epsilon := math.Max(1, math.Abs(highEV-lowEV)*0.05)
		expEVs[inIdx] = highEV + epsilon
		expEVs[outIdx] = lowEV - epsilon
		adjusted += 2
	}
	return swapCount, adjusted
}

func expBoundaryRiskScore(candidate hkipo.CandidateSnapshot) float64 {
	breakPenalty := r40BreakProbabilityPenalty(candidate)
	batchAlpha := r40SameBatchCapitalAlpha(candidate, []hkipo.CandidateSnapshot{candidate})
	risk := breakPenalty * 2.0
	if offerSizeBucket(candidate.OfferSizeHKD) == "large" {
		risk += 0.16
	}
	if candidate.SameBatchOfferSizeShare >= 0.45 && candidate.SameBatchPublicSubscriptionRankPct < 0.70 {
		risk += 0.18
	}
	if math.Abs(safeLog1p(candidate.PublicSubscriptionMultiple)-safeLog1p(candidate.MarginSubscriptionMultiple)) >= 2.0 {
		risk += 0.16
	}
	if candidate.PublicSubscriptionMultiple >= 800 && candidate.MarginSubscriptionMultiple < 80 {
		risk += 0.14
	}
	if candidate.SponsorScore > 0 && candidate.SponsorScore < 0.40 {
		risk += 0.10
	}
	if batchAlpha < -0.05 {
		risk += 0.10
	}
	if r40TailProbabilityBonus(candidate) >= 0.10 {
		risk -= 0.20
	}
	return clipRange(risk, 0, 1)
}

func expBoundaryTailScore(candidate hkipo.CandidateSnapshot) float64 {
	score := r40TailProbabilityBonus(candidate) * 3.0
	if candidate.SameBatchPublicSubscriptionRankPct >= 0.70 {
		score += 0.16
	}
	if candidate.PublicSubscriptionMultiple >= 800 && candidate.MarginSubscriptionMultiple >= 100 {
		score += 0.18
	}
	if offerSizeBucket(candidate.OfferSizeHKD) == "small" {
		score += 0.10
	}
	if candidate.SponsorScore >= 0.65 {
		score += 0.08
	}
	if expBoundaryRiskScore(candidate) >= 0.65 {
		score -= 0.18
	}
	return clipRange(score, 0, 1)
}

func absoluteR39Guard(base, candidate returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if candidate.ReturnMAE > base.ReturnMAE {
		reasons = append(reasons, "mae_worse_than_r39")
	}
	if candidate.DirectionAccuracy+1e-9 < base.DirectionAccuracy {
		reasons = append(reasons, "direction_accuracy_below_r39")
	}
	if candidate.EVRankCorrelation+1e-9 < base.EVRankCorrelation*1.20 {
		reasons = append(reasons, "ev_rank_lift_below_20pct_vs_r39")
	}
	if candidate.TopKEVHitRate+1e-9 < base.TopKEVHitRate*1.05 {
		reasons = append(reasons, "top_k_lift_below_5pct_vs_r39")
	}
	if candidate.LossIPOAvoidanceRate+1e-9 < base.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_avoidance_below_r39")
	}
	if candidate.ExpectedNetProfitErrorHKD > base.ExpectedNetProfitErrorHKD {
		reasons = append(reasons, "net_error_hkd_worse_than_r39")
	}
	if candidate.SameBatchBestPickRate+1e-9 < base.SameBatchBestPickRate {
		reasons = append(reasons, "same_batch_best_pick_below_r39")
	}
	if candidate.PairwiseAccuracy+1e-9 < base.PairwiseAccuracy {
		reasons = append(reasons, "pairwise_accuracy_below_r39")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "absolute_r39_guard_pass"
}

func r44PromotionTargetGuard(base, candidate returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if candidate.ReturnMAE > base.ReturnMAE {
		reasons = append(reasons, "mae_worse_than_r39")
	}
	if candidate.DirectionAccuracy+1e-9 < base.DirectionAccuracy {
		reasons = append(reasons, "direction_accuracy_below_r39")
	}
	if candidate.EVRankCorrelation < 0.45 {
		reasons = append(reasons, "ev_rank_below_0_45")
	}
	if candidate.TopKEVHitRate < 0.6562 {
		reasons = append(reasons, "top_k_below_0_6562")
	}
	if candidate.LossIPOAvoidanceRate < 0.50 {
		reasons = append(reasons, "loss_avoidance_below_0_50")
	}
	if candidate.ExpectedNetProfitErrorHKD > base.ExpectedNetProfitErrorHKD {
		reasons = append(reasons, "net_error_hkd_worse_than_r39")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r44_promotion_target_guard_pass"
}

func renderExpTopKBoundarySwapMarkdown(report expTopKBoundarySwapReport) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Experiment: Top-K Boundary Swap\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- promotion_target: `%s`\n", report.PromotionTarget)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- absolute_r39_pass: `%t`\n", report.AbsoluteR39Pass)
	fmt.Fprintf(&b, "- absolute_r39_guard_reason: `%s`\n", report.AbsoluteR39GuardReason)
	fmt.Fprintf(&b, "- r44_promotion_candidate: `%t`\n", report.R44PromotionCandidate)
	fmt.Fprintf(&b, "- r44_promotion_guard_reason: `%s`\n\n", report.R44PromotionGuardReason)
	fmt.Fprintf(&b, "## Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|\n")
	writeR40MetricRow(&b, modelR39, report.BaselineMetrics[modelR39])
	writeR40MetricRow(&b, modelMarketPriorV2, report.BaselineMetrics[modelMarketPriorV2])
	writeR40MetricRow(&b, modelR40, report.R40Metrics)
	writeR40MetricRow(&b, modelR41, report.R41Metrics)
	writeR40MetricRow(&b, modelExpTopKSwap, report.ExperimentMetrics)
	d := report.Diagnostics
	fmt.Fprintf(&b, "\n## Boundary Swap Diagnostics\n\n")
	fmt.Fprintf(&b, "- batch_count: `%d`\n", d.BatchCount)
	fmt.Fprintf(&b, "- swap_count: `%d`\n", d.SwapCount)
	fmt.Fprintf(&b, "- adjusted_rows: `%d`\n", d.AdjustedRows)
	fmt.Fprintf(&b, "- r41_selected_negative_ipo_count: `%d`\n", d.R41SelectedNegativeIPOCount)
	fmt.Fprintf(&b, "- exp_selected_negative_ipo_count: `%d`\n", d.ExpSelectedNegativeIPOCount)
	fmt.Fprintf(&b, "- removed_false_positives_count: `%d`\n", d.RemovedFalsePositivesCount)
	fmt.Fprintf(&b, "- sacrificed_winners_count: `%d`\n", d.SacrificedWinnersCount)
	fmt.Fprintf(&b, "- top_k_overlap_with_r41: `%.4f`\n", d.TopKOverlapWithR41)
	fmt.Fprintf(&b, "- top_k_overlap_with_actual: `%.4f`\n", d.TopKOverlapWithActual)
	return b.String()
}
