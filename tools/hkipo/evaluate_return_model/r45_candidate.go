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

type r45CandidateReport struct {
	GeneratedAt          time.Time                     `json:"generated_at"`
	Mode                 string                        `json:"mode"`
	ModelKey             string                        `json:"model_key"`
	PromotionTarget      string                        `json:"promotion_target"`
	LeakageGuardPass     bool                          `json:"leakage_guard_pass"`
	LiveFeatureAllowlist []string                      `json:"live_feature_allowlist"`
	BaselineMetrics      map[string]returnModelMetrics `json:"baseline_metrics"`
	R40Metrics           returnModelMetrics            `json:"r40_metrics"`
	R41Metrics           returnModelMetrics            `json:"r41_metrics"`
	BestVariant          string                        `json:"best_variant"`
	BestVariantMetrics   returnModelMetrics            `json:"best_variant_metrics"`
	VariantMetrics       map[string]returnModelMetrics `json:"variant_metrics"`
	VariantDiagnostics   map[string]r45Diagnostics     `json:"variant_diagnostics"`
	AbsoluteR39Pass      bool                          `json:"absolute_r39_pass"`
	AbsoluteR39Reason    string                        `json:"absolute_r39_guard_reason"`
	R45GuardPass         bool                          `json:"r45_guard_pass"`
	R45GuardReason       string                        `json:"r45_guard_reason"`
	NextStep             string                        `json:"next_step"`
}

type r45Diagnostics struct {
	BatchCount                  int     `json:"batch_count"`
	RiskPenaltyCount            int     `json:"risk_penalty_count"`
	TailBonusCount              int     `json:"tail_bonus_count"`
	AdjustedRows                int     `json:"adjusted_rows"`
	ActiveBatchCount            int     `json:"active_batch_count"`
	MaxAdjustedRowsPerBatch     int     `json:"max_adjusted_rows_per_batch"`
	R41SelectedNegativeIPOCount int     `json:"r41_selected_negative_ipo_count"`
	R45SelectedNegativeIPOCount int     `json:"r45_selected_negative_ipo_count"`
	RemovedFalsePositivesCount  int     `json:"removed_false_positives_count"`
	SacrificedWinnersCount      int     `json:"sacrificed_winners_count"`
	TopKOverlapWithR41          float64 `json:"top_k_overlap_with_r41"`
	TopKOverlapWithActual       float64 `json:"top_k_overlap_with_actual"`
}

type r45Policy struct {
	Key               string
	Blend             float64
	EVScale           float64
	VetoEVCapHKD      float64
	VetoRiskMin       float64
	VetoTailMax       float64
	BonusEVFloorHKD   float64
	BonusTailMin      float64
	BonusRiskMax      float64
	BonusRankSlack    int
	AllowTopKPenalty  bool
	AllowTailRecovery bool
}

func runR45Candidate(inputPath, allocationPath, mode string) (r45CandidateReport, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return r45CandidateReport{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return r45CandidateReport{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return r45CandidateReport{}, err
	}
	defer sqlDB.Close()

	genes := map[string]*store.GeneRecord{}
	for key, id := range map[string]uint{modelR39: 39, modelR31: 31, modelR29: 29} {
		gene, err := loadOptionalReturnGene(db, id)
		if err != nil {
			return r45CandidateReport{}, fmt.Errorf("load %s: %w", key, err)
		}
		genes[key] = gene
	}
	if genes[modelR39] == nil {
		return r45CandidateReport{}, errors.New("R39 gene not found")
	}
	params := map[string]hkipo.Params{}
	for key, gene := range genes {
		if gene == nil {
			continue
		}
		decoded, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return r45CandidateReport{}, fmt.Errorf("decode %s param_pack: %w", key, err)
		}
		params[key] = decoded
	}

	policies := defaultR45Policies()
	metrics, diagnostics := evaluateR45Candidate(events, allocationSamples, mode, params, policies)
	bestVariant := selectBestR45Variant(metrics, diagnostics, policies)
	bestMetrics := metrics[bestVariant]
	absolutePass, absoluteReason := absoluteR39Guard(metrics[modelR39], bestMetrics, mode == "walk_forward")
	guardPass, guardReason := r45CandidateGuard(metrics[modelR39], metrics[modelR41], bestMetrics, diagnostics[bestVariant], mode == "walk_forward")
	return r45CandidateReport{
		GeneratedAt:          time.Now().UTC(),
		Mode:                 mode,
		ModelKey:             modelR45,
		PromotionTarget:      "R45",
		LeakageGuardPass:     mode == "walk_forward",
		LiveFeatureAllowlist: r40LiveFeatureAllowlist(),
		BaselineMetrics: map[string]returnModelMetrics{
			modelR39:           metrics[modelR39],
			modelR31:           metrics[modelR31],
			modelR29:           metrics[modelR29],
			modelMarketPriorV2: metrics[modelMarketPriorV2],
		},
		R40Metrics:         metrics[modelR40],
		R41Metrics:         metrics[modelR41],
		BestVariant:        bestVariant,
		BestVariantMetrics: bestMetrics,
		VariantMetrics:     filterR45VariantMetrics(metrics, policies),
		VariantDiagnostics: diagnostics,
		AbsoluteR39Pass:    absolutePass,
		AbsoluteR39Reason:  absoluteReason,
		R45GuardPass:       guardPass,
		R45GuardReason:     guardReason,
		NextStep:           "Treat R45 as a research-only EV calibration candidate. The current best variant preserves R41 ranking and TopK selection, so it improves expected-net-profit calibration rather than live selection behavior. If this remains stable in a segmented review, add a frozen param_pack/score-calibration variant; do not promote or publish automatically.",
	}, nil
}

func defaultR45Policies() []r45Policy {
	return []r45Policy{
		{
			Key:     "r45_ev_scale_99",
			EVScale: 0.99,
		},
		{
			Key:     "r45_ev_scale_98",
			EVScale: 0.98,
		},
		{
			Key:     "r45_ev_scale_97",
			EVScale: 0.97,
		},
		{
			Key:     "r45_ev_scale_95",
			EVScale: 0.95,
		},
		{
			Key:   "r45_blend_995",
			Blend: 0.995,
		},
		{
			Key:   "r45_blend_99",
			Blend: 0.99,
		},
		{
			Key:   "r45_blend_95",
			Blend: 0.95,
		},
		{
			Key:              "r45_blend_90",
			Blend:            0.90,
			VetoEVCapHKD:     90,
			VetoRiskMin:      0.78,
			VetoTailMax:      0.22,
			AllowTopKPenalty: true,
		},
		{
			Key:               "r45_guarded_blend_95",
			Blend:             0.95,
			VetoEVCapHKD:      110,
			VetoRiskMin:       0.72,
			VetoTailMax:       0.26,
			BonusEVFloorHKD:   220,
			BonusTailMin:      0.66,
			BonusRiskMax:      0.42,
			BonusRankSlack:    2,
			AllowTopKPenalty:  true,
			AllowTailRecovery: true,
		},
		{
			Key:               "r45_guarded_blend_97",
			Blend:             0.97,
			VetoEVCapHKD:      125,
			VetoRiskMin:       0.74,
			VetoTailMax:       0.28,
			BonusEVFloorHKD:   240,
			BonusTailMin:      0.66,
			BonusRiskMax:      0.42,
			BonusRankSlack:    2,
			AllowTopKPenalty:  true,
			AllowTailRecovery: true,
		},
	}
}

func evaluateR45Candidate(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, mode string, params map[string]hkipo.Params, policies []r45Policy) (map[string]returnModelMetrics, map[string]r45Diagnostics) {
	modelKeys := []string{modelR39, modelR31, modelR29, modelMarketPriorV2, modelR40, modelR41}
	for _, policy := range policies {
		modelKeys = append(modelKeys, policy.Key)
	}
	aggregates := map[string]*modelAggregate{}
	for _, key := range modelKeys {
		aggregates[key] = &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	}
	allocationProvider := hkipo.StaticAllocationCalibrationProvider{Samples: allocationSamples}
	diagnostics := map[string]r45Diagnostics{}
	for _, policy := range policies {
		diagnostics[policy.Key] = r45Diagnostics{}
	}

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
		baseReturns := make([]float64, len(batch.Events))
		exposures := make([]float64, len(batch.Events))
		r39EVs := make([]float64, len(batch.Events))
		r41EVs := make([]float64, len(batch.Events))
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
			baseReturns[i] = r40BaseReturn(predictions)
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
			baseReturn := baseReturns[i]
			r40Prediction := predictR40(candidate, baseReturn, exposures[i], trainSamples, enriched)
			predictions[modelR40] = r40Prediction
			r41Prediction := predictR41(candidate, baseReturn, exposures[i], r40Prediction, trainSamples, enriched, r39Ranks[i], k)
			predictions[modelR41] = r41Prediction
			r41EVs[i] = r41Prediction.PredictedEVHKD
		}
		r41Ranks := rankIndexesDesc(r41EVs)

		variantEVs := map[string][]float64{}
		for _, policy := range policies {
			expEVs, penalty, bonus := applyR45Policy(policy, enriched, baseReturns, exposures, r41EVs, r41Ranks, k)
			variantEVs[policy.Key] = expEVs
			d := diagnostics[policy.Key]
			d.RiskPenaltyCount += penalty
			d.TailBonusCount += bonus
			batchAdjusted := penalty + bonus
			d.AdjustedRows += batchAdjusted
			if batchAdjusted > 0 {
				d.ActiveBatchCount++
			}
			if batchAdjusted > d.MaxAdjustedRowsPerBatch {
				d.MaxAdjustedRowsPerBatch = batchAdjusted
			}
			if len(batch.Events) >= 2 {
				d.BatchCount++
			}
			diagnostics[policy.Key] = d
		}

		batchRows := map[string]modelBatch{}
		for _, key := range modelKeys {
			batchRows[key] = makeModelBatch(batch.DecisionMS)
		}
		for i, event := range batch.Events {
			candidate := enriched[i]
			actualReturn := event.ActualExitReturnPct
			actualEV := exposures[i] * actualReturn
			fixedFee := hkipo.FixedApplicationFeeHKD(hkipo.DefaultParams())
			tradingFee := exposures[i] * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))
			predictions := predictionsByCandidate[i]
			for _, policy := range policies {
				variantPrediction := predictions[modelR41]
				variantPrediction.Model = policy.Key
				variantPrediction.Source = policy.Key
				variantPrediction.PredictedEVHKD = variantEVs[policy.Key][i]
				variantPrediction.AlphaAdjustment = safeRatio(variantPrediction.PredictedEVHKD-r41EVs[i], exposures[i])
				if math.Abs(variantPrediction.AlphaAdjustment) > 0.000001 {
					variantPrediction.BucketLevel = policy.Key
				} else {
					variantPrediction.Fallback = "r41_inherited"
					variantPrediction.BucketLevel = "base_only"
				}
				predictions[policy.Key] = variantPrediction
			}
			for _, key := range modelKeys {
				prediction, ok := predictions[key]
				if !ok {
					continue
				}
				row := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, prediction.PredictedReturn, actualReturn, exposures[i], fixedFee, tradingFee)
				if prediction.PredictedEVHKD != 0 {
					row = makeModelRowWithPredictedEV(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, prediction.PredictedReturn, actualReturn, prediction.PredictedEVHKD, actualEV, fixedFee, tradingFee)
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
	for _, policy := range policies {
		selection := buildR42SelectedDiagnostics(aggregates[modelR41], aggregates[policy.Key], diagnostics[policy.Key].AdjustedRows, diagnostics[policy.Key].RiskPenaltyCount)
		d := diagnostics[policy.Key]
		d.R41SelectedNegativeIPOCount = selection.R41SelectedNegativeIPOCount
		d.R45SelectedNegativeIPOCount = selection.R42SelectedNegativeIPOCount
		d.RemovedFalsePositivesCount = selection.RemovedFalsePositivesCount
		d.SacrificedWinnersCount = selection.SacrificedWinnersCount
		d.TopKOverlapWithR41 = selection.TopKOverlapWithR41
		d.TopKOverlapWithActual = selection.TopKOverlapWithActual
		diagnostics[policy.Key] = d
	}
	return metrics, diagnostics
}

func applyR45Policy(policy r45Policy, candidates []hkipo.CandidateSnapshot, baseReturns, exposures, r41EVs []float64, r41Ranks map[int]int, k int) ([]float64, int, int) {
	expEVs := make([]float64, len(r41EVs))
	penaltyCount := 0
	bonusCount := 0
	blend := policy.Blend
	if blend <= 0 {
		blend = 1
	}
	if blend > 1 {
		blend = 1
	}
	for i, candidate := range candidates {
		baseEV := exposures[i] * baseReturns[i]
		expEVs[i] = baseEV + (r41EVs[i]-baseEV)*blend
		if policy.EVScale > 0 {
			expEVs[i] *= policy.EVScale
		}
		rank := r41Ranks[i]
		risk := expSidecarBreakRiskScore(candidate)
		tail := expSidecarTailRecoveryScore(candidate)
		if policy.AllowTopKPenalty &&
			rank <= k &&
			expEVs[i] > 0 &&
			expEVs[i] <= policy.VetoEVCapHKD &&
			risk >= policy.VetoRiskMin &&
			tail <= policy.VetoTailMax {
			expEVs[i] = -0.01
			penaltyCount++
			continue
		}
		if policy.AllowTailRecovery &&
			rank >= k+1 &&
			rank <= k+maxInt(1, policy.BonusRankSlack) &&
			expEVs[i] < policy.BonusEVFloorHKD &&
			tail >= policy.BonusTailMin &&
			risk <= policy.BonusRiskMax {
			expEVs[i] = math.Max(expEVs[i], policy.BonusEVFloorHKD)
			bonusCount++
		}
	}
	return expEVs, penaltyCount, bonusCount
}

func selectBestR45Variant(metrics map[string]returnModelMetrics, diagnostics map[string]r45Diagnostics, policies []r45Policy) string {
	bestKey := ""
	bestScore := math.Inf(-1)
	for _, policy := range policies {
		m := metrics[policy.Key]
		d := diagnostics[policy.Key]
		score := m.EVRankCorrelation*1.60 +
			m.TopKEVHitRate*1.30 +
			m.LossIPOAvoidanceRate*0.75 +
			m.DirectionAccuracy*0.40 +
			m.PairwiseAccuracy*0.30 -
			m.ReturnMAE -
			m.ExpectedNetProfitErrorHKD/1000 -
			m.PortfolioExpectedNetProfitError/1500
		if d.SacrificedWinnersCount > d.RemovedFalsePositivesCount {
			score -= float64(d.SacrificedWinnersCount-d.RemovedFalsePositivesCount) * 0.05
		}
		if bestKey == "" || score > bestScore {
			bestKey = policy.Key
			bestScore = score
		}
	}
	return bestKey
}

func filterR45VariantMetrics(metrics map[string]returnModelMetrics, policies []r45Policy) map[string]returnModelMetrics {
	out := make(map[string]returnModelMetrics, len(policies))
	for _, policy := range policies {
		out[policy.Key] = metrics[policy.Key]
	}
	return out
}

func r45CandidateGuard(r39, r41, r45 returnModelMetrics, diagnostics r45Diagnostics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if r45.ReturnMAE > r39.ReturnMAE {
		reasons = append(reasons, "mae_worse_than_r39")
	}
	if r45.DirectionAccuracy+1e-9 < r39.DirectionAccuracy {
		reasons = append(reasons, "direction_accuracy_below_r39")
	}
	if r45.EVRankCorrelation+1e-9 < r41.EVRankCorrelation*0.98 {
		reasons = append(reasons, "ev_rank_not_preserved_vs_r41")
	}
	if r45.TopKEVHitRate+1e-9 < r41.TopKEVHitRate*0.98 {
		reasons = append(reasons, "top_k_not_preserved_vs_r41")
	}
	if r45.LossIPOAvoidanceRate+1e-9 < r39.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_avoidance_below_r39")
	}
	if r45.ExpectedNetProfitErrorHKD > r39.ExpectedNetProfitErrorHKD {
		reasons = append(reasons, "net_error_hkd_worse_than_r39")
	}
	if diagnostics.AdjustedRows > 35 {
		reasons = append(reasons, "adjusted_rows_above_35")
	}
	if diagnostics.SacrificedWinnersCount > diagnostics.RemovedFalsePositivesCount {
		reasons = append(reasons, "sacrificed_winners_exceed_removed_false_positives")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r45_candidate_guard_pass"
}

func renderR45CandidateMarkdown(report r45CandidateReport) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Model R45 Rank-Preserving EV Calibration\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- best_variant: `%s`\n", report.BestVariant)
	fmt.Fprintf(&b, "- absolute_r39_pass: `%t`\n", report.AbsoluteR39Pass)
	fmt.Fprintf(&b, "- absolute_r39_guard_reason: `%s`\n", report.AbsoluteR39Reason)
	fmt.Fprintf(&b, "- r45_guard_pass: `%t`\n", report.R45GuardPass)
	fmt.Fprintf(&b, "- r45_guard_reason: `%s`\n\n", report.R45GuardReason)
	fmt.Fprintf(&b, "## Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|\n")
	writeR40MetricRow(&b, modelR39, report.BaselineMetrics[modelR39])
	writeR40MetricRow(&b, modelMarketPriorV2, report.BaselineMetrics[modelMarketPriorV2])
	writeR40MetricRow(&b, modelR40, report.R40Metrics)
	writeR40MetricRow(&b, modelR41, report.R41Metrics)
	variantKeys := make([]string, 0, len(report.VariantMetrics))
	for key := range report.VariantMetrics {
		variantKeys = append(variantKeys, key)
	}
	sort.Strings(variantKeys)
	for _, key := range variantKeys {
		writeR40MetricRow(&b, key, report.VariantMetrics[key])
	}
	fmt.Fprintf(&b, "\n## Variant Diagnostics\n\n")
	for _, key := range variantKeys {
		d := report.VariantDiagnostics[key]
		fmt.Fprintf(&b, "### %s\n\n", key)
		fmt.Fprintf(&b, "- adjusted_rows: `%d`\n", d.AdjustedRows)
		fmt.Fprintf(&b, "- active_batch_count: `%d`\n", d.ActiveBatchCount)
		fmt.Fprintf(&b, "- risk_penalty_count: `%d`\n", d.RiskPenaltyCount)
		fmt.Fprintf(&b, "- tail_bonus_count: `%d`\n", d.TailBonusCount)
		fmt.Fprintf(&b, "- removed_false_positives_count: `%d`\n", d.RemovedFalsePositivesCount)
		fmt.Fprintf(&b, "- sacrificed_winners_count: `%d`\n", d.SacrificedWinnersCount)
		fmt.Fprintf(&b, "- top_k_overlap_with_r41: `%.4f`\n", d.TopKOverlapWithR41)
		fmt.Fprintf(&b, "- top_k_overlap_with_actual: `%.4f`\n\n", d.TopKOverlapWithActual)
	}
	fmt.Fprintf(&b, "## Next Step\n\n%s\n", report.NextStep)
	return b.String()
}
