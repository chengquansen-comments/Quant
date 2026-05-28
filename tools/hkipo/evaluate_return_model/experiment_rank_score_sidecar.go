package main

import (
	"errors"
	"fmt"
	"math"
	"strings"
	"time"

	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"
)

type expRankScoreSidecarReport struct {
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
	Diagnostics             expRankSidecarDiagnostics     `json:"diagnostics"`
	SelectedNegativeProfile []expSelectedNegativeProfile  `json:"selected_negative_profile,omitempty"`
	AbsoluteR39Pass         bool                          `json:"absolute_r39_pass"`
	AbsoluteR39GuardReason  string                        `json:"absolute_r39_guard_reason"`
	OverfitGuardPass        bool                          `json:"overfit_guard_pass"`
	OverfitGuardReason      string                        `json:"overfit_guard_reason"`
	R44PromotionCandidate   bool                          `json:"r44_promotion_candidate"`
	R44PromotionGuardReason string                        `json:"r44_promotion_guard_reason"`
}

type expRankSidecarDiagnostics struct {
	BatchCount                  int     `json:"batch_count"`
	RiskPenaltyCount            int     `json:"risk_penalty_count"`
	TailBonusCount              int     `json:"tail_bonus_count"`
	AdjustedRows                int     `json:"adjusted_rows"`
	ActiveBatchCount            int     `json:"active_batch_count"`
	MaxAdjustedRowsPerBatch     int     `json:"max_adjusted_rows_per_batch"`
	R41SelectedNegativeIPOCount int     `json:"r41_selected_negative_ipo_count"`
	ExpSelectedNegativeIPOCount int     `json:"exp_selected_negative_ipo_count"`
	RemovedFalsePositivesCount  int     `json:"removed_false_positives_count"`
	SacrificedWinnersCount      int     `json:"sacrificed_winners_count"`
	TopKOverlapWithR41          float64 `json:"top_k_overlap_with_r41"`
	TopKOverlapWithActual       float64 `json:"top_k_overlap_with_actual"`
}

type expSelectedNegativeProfile struct {
	DecisionMS      int64   `json:"decision_ms"`
	StockCode       string  `json:"stock_code"`
	R41Rank         int     `json:"r41_rank"`
	R41EVHKD        float64 `json:"r41_ev_hkd"`
	ActualEVHKD     float64 `json:"actual_ev_hkd"`
	RiskScore       float64 `json:"risk_score"`
	TailScore       float64 `json:"tail_score"`
	PublicMultiple  float64 `json:"public_subscription_multiple"`
	MarginMultiple  float64 `json:"margin_subscription_multiple"`
	OfferSizeHKD    float64 `json:"offer_size_hkd"`
	OfferShare      float64 `json:"same_batch_offer_size_share"`
	BatchRankPct    float64 `json:"same_batch_public_subscription_rank_pct"`
	SponsorScore    float64 `json:"sponsor_score"`
	RecentBreakRate float64 `json:"recent_ipo_break_rate"`
}

func runExpRankScoreSidecar(inputPath, allocationPath, mode string) (expRankScoreSidecarReport, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return expRankScoreSidecarReport{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return expRankScoreSidecarReport{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return expRankScoreSidecarReport{}, err
	}
	defer sqlDB.Close()

	genes := map[string]*store.GeneRecord{}
	for key, id := range map[string]uint{modelR39: 39, modelR31: 31, modelR29: 29} {
		gene, err := loadOptionalReturnGene(db, id)
		if err != nil {
			return expRankScoreSidecarReport{}, fmt.Errorf("load %s: %w", key, err)
		}
		genes[key] = gene
	}
	if genes[modelR39] == nil {
		return expRankScoreSidecarReport{}, errors.New("R39 gene not found")
	}
	params := map[string]hkipo.Params{}
	for key, gene := range genes {
		if gene == nil {
			continue
		}
		decoded, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return expRankScoreSidecarReport{}, fmt.Errorf("decode %s param_pack: %w", key, err)
		}
		params[key] = decoded
	}

	metrics, diagnostics, selectedNegativeProfile := evaluateExpRankScoreSidecar(events, allocationSamples, mode, params)
	report := expRankScoreSidecarReport{
		GeneratedAt:          time.Now().UTC(),
		Mode:                 mode,
		ModelKey:             modelExpRankSidecar,
		PromotionTarget:      "R44",
		LeakageGuardPass:     mode == "walk_forward",
		LiveFeatureAllowlist: r40LiveFeatureAllowlist(),
		BaselineMetrics: map[string]returnModelMetrics{
			modelR39:           metrics[modelR39],
			modelR31:           metrics[modelR31],
			modelR29:           metrics[modelR29],
			modelMarketPriorV2: metrics[modelMarketPriorV2],
		},
		R40Metrics:              metrics[modelR40],
		R41Metrics:              metrics[modelR41],
		ExperimentMetrics:       metrics[modelExpRankSidecar],
		Diagnostics:             diagnostics,
		SelectedNegativeProfile: selectedNegativeProfile,
	}
	report.AbsoluteR39Pass, report.AbsoluteR39GuardReason = absoluteR39Guard(metrics[modelR39], metrics[modelExpRankSidecar], mode == "walk_forward")
	report.OverfitGuardPass, report.OverfitGuardReason = expRankSidecarOverfitGuard(diagnostics, mode == "walk_forward")
	promotionPass, promotionReason := r44PromotionTargetGuard(metrics[modelR39], metrics[modelExpRankSidecar], mode == "walk_forward")
	report.R44PromotionCandidate = promotionPass && report.OverfitGuardPass
	report.R44PromotionGuardReason = promotionReason
	if promotionPass && !report.OverfitGuardPass {
		report.R44PromotionGuardReason = "overfit_guard_failed:" + report.OverfitGuardReason
	}
	return report, nil
}

func evaluateExpRankScoreSidecar(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, mode string, params map[string]hkipo.Params) (map[string]returnModelMetrics, expRankSidecarDiagnostics, []expSelectedNegativeProfile) {
	modelKeys := []string{modelR39, modelR31, modelR29, modelMarketPriorV2, modelR40, modelR41, modelExpRankSidecar}
	aggregates := map[string]*modelAggregate{}
	for _, key := range modelKeys {
		aggregates[key] = &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	}
	allocationProvider := hkipo.StaticAllocationCalibrationProvider{Samples: allocationSamples}
	diagnostics := expRankSidecarDiagnostics{}
	profiles := make([]expSelectedNegativeProfile, 0)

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
		expEVs := make([]float64, len(batch.Events))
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
			expEVs[i] = r41Prediction.PredictedEVHKD
		}
		r41Ranks := rankIndexesDesc(r41EVs)
		penalty, bonus := applyExpRankScoreSidecar(enriched, expEVs, r41EVs, r41Ranks, k)
		diagnostics.RiskPenaltyCount += penalty
		diagnostics.TailBonusCount += bonus
		batchAdjusted := penalty + bonus
		diagnostics.AdjustedRows += batchAdjusted
		if batchAdjusted > 0 {
			diagnostics.ActiveBatchCount++
		}
		if batchAdjusted > diagnostics.MaxAdjustedRowsPerBatch {
			diagnostics.MaxAdjustedRowsPerBatch = batchAdjusted
		}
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
			actualEV := exposure * actualReturn
			fixedFee := hkipo.FixedApplicationFeeHKD(hkipo.DefaultParams())
			tradingFee := exposure * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))
			predictions := predictionsByCandidate[i]
			expPrediction := predictions[modelR41]
			expPrediction.Model = modelExpRankSidecar
			expPrediction.Source = modelExpRankSidecar
			expPrediction.PredictedEVHKD = expEVs[i]
			expPrediction.AlphaAdjustment = safeRatio(expEVs[i]-r41EVs[i], exposure)
			if math.Abs(expPrediction.AlphaAdjustment) > 0.000001 {
				expPrediction.BucketLevel = "rank_score_sidecar"
			} else {
				expPrediction.Fallback = "r41_inherited"
				expPrediction.BucketLevel = "base_only"
			}
			predictions[modelExpRankSidecar] = expPrediction
			if r41Ranks[i] <= k && actualEV < 0 && len(profiles) < 40 {
				profiles = append(profiles, expSelectedNegativeProfile{
					DecisionMS:      batch.DecisionMS,
					StockCode:       candidate.StockCode,
					R41Rank:         r41Ranks[i],
					R41EVHKD:        r41EVs[i],
					ActualEVHKD:     actualEV,
					RiskScore:       expSidecarBreakRiskScore(candidate),
					TailScore:       expSidecarTailRecoveryScore(candidate),
					PublicMultiple:  candidate.PublicSubscriptionMultiple,
					MarginMultiple:  candidate.MarginSubscriptionMultiple,
					OfferSizeHKD:    candidate.OfferSizeHKD,
					OfferShare:      candidate.SameBatchOfferSizeShare,
					BatchRankPct:    candidate.SameBatchPublicSubscriptionRankPct,
					SponsorScore:    candidate.SponsorScore,
					RecentBreakRate: candidate.RecentIPOBreakRate,
				})
			}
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
	selection := buildR42SelectedDiagnostics(aggregates[modelR41], aggregates[modelExpRankSidecar], diagnostics.AdjustedRows, diagnostics.RiskPenaltyCount)
	diagnostics.R41SelectedNegativeIPOCount = selection.R41SelectedNegativeIPOCount
	diagnostics.ExpSelectedNegativeIPOCount = selection.R42SelectedNegativeIPOCount
	diagnostics.RemovedFalsePositivesCount = selection.RemovedFalsePositivesCount
	diagnostics.SacrificedWinnersCount = selection.SacrificedWinnersCount
	diagnostics.TopKOverlapWithR41 = selection.TopKOverlapWithR41
	diagnostics.TopKOverlapWithActual = selection.TopKOverlapWithActual
	return metrics, diagnostics, profiles
}

func evaluateR44Runtime(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, mode string, params map[string]hkipo.Params) (returnModelMetrics, expRankSidecarDiagnostics) {
	r41Aggregate := &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	r44Aggregate := &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	allocationProvider := hkipo.StaticAllocationCalibrationProvider{Samples: allocationSamples}
	diagnostics := expRankSidecarDiagnostics{}
	baseParams, ok := params[modelR39]
	if !ok {
		return returnModelMetrics{}, diagnostics
	}
	r44Params := baseParams
	r44Params.Config.ReturnModelVersion = hkipo.ReturnModelVersionR44
	r44Params.Config.ApplicationPolicy = hkipo.ApplicationPolicyEVFilter
	r44Params.Config.ReturnEnabledModules = uniqueStrings(append(r44Params.Config.ReturnEnabledModules, "market_regime_prior_v2_production", "r41_sparse_gate", "r44_rank_score_sidecar"))
	r44Params.Config.ReturnDisabledModules = uniqueStrings(append(r44Params.Config.ReturnDisabledModules, "alpha_overlay", "batch_rank", "break_tail", "global_break_penalty"))
	r44Params.Config.ReturnFallbackChain = []string{"r44_rank_score_sidecar", "market_regime_alpha_production", "market_regime_prior_v2", "ridge_v1_affine_calibrated", "heuristic_rule_baseline"}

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

		r41EVs := make([]float64, len(batch.Events))
		r44EVs := make([]float64, len(batch.Events))
		baseEVs := make([]float64, len(batch.Events))
		baseReturns := make([]float64, len(batch.Events))
		predictedReturns := make([]float64, len(batch.Events))
		exposures := make([]float64, len(batch.Events))
		for i, candidate := range enriched {
			prediction := hkipo.PredictReturnFromCandidateFeatures(candidate, r44Params)
			exposures[i] = allocationExposureHKD(candidate)
			baseReturns[i] = prediction.ExpectedReturnPct
			baseEVs[i] = exposures[i] * prediction.ExpectedReturnPct
		}
		baseRanks := rankIndexesDesc(baseEVs)
		k := int(math.Ceil(float64(len(batch.Events)) * 0.30))
		if k < 1 {
			k = 1
		}
		for i, candidate := range enriched {
			predictedReturn, scoreReturn := hkipo.R44RuntimeScoreForCandidate(candidate, enriched, baseReturns[i], baseRanks[i], k)
			predictedReturns[i] = predictedReturn
			r41EVs[i] = exposures[i] * scoreReturn
			r44EVs[i] = r41EVs[i]
		}
		ranks := rankIndexesDesc(r41EVs)
		r41Batch := makeModelBatch(batch.DecisionMS)
		r44Batch := makeModelBatch(batch.DecisionMS)
		batchAdjusted := 0
		for i, event := range batch.Events {
			candidate := enriched[i]
			actualReturn := event.ActualExitReturnPct
			actualEV := exposures[i] * actualReturn
			if hkipo.R44RuntimeVetoForCandidate(candidate, r41EVs[i], ranks[i], k) {
				r44EVs[i] = -0.01
				diagnostics.RiskPenaltyCount++
				diagnostics.AdjustedRows++
				batchAdjusted++
			}
			fixedFee := hkipo.FixedApplicationFeeHKD(r44Params)
			tradingFee := exposures[i] * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))
			r41Row := makeModelRowWithPredictedEV(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, predictedReturns[i], actualReturn, r41EVs[i], actualEV, fixedFee, tradingFee)
			r44Row := makeModelRowWithPredictedEV(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, predictedReturns[i], actualReturn, r44EVs[i], actualEV, fixedFee, tradingFee)
			r41Aggregate.Rows = append(r41Aggregate.Rows, r41Row)
			r44Aggregate.Rows = append(r44Aggregate.Rows, r44Row)
			r41Batch.StockCodes = append(r41Batch.StockCodes, candidate.StockCode)
			r41Batch.PredictedEVs = append(r41Batch.PredictedEVs, r41Row.PredictedEVHKD)
			r41Batch.ActualEVs = append(r41Batch.ActualEVs, r41Row.ActualEVHKD)
			r44Batch.StockCodes = append(r44Batch.StockCodes, candidate.StockCode)
			r44Batch.PredictedEVs = append(r44Batch.PredictedEVs, r44Row.PredictedEVHKD)
			r44Batch.ActualEVs = append(r44Batch.ActualEVs, r44Row.ActualEVHKD)
		}
		if batchAdjusted > 0 {
			diagnostics.ActiveBatchCount++
		}
		if batchAdjusted > diagnostics.MaxAdjustedRowsPerBatch {
			diagnostics.MaxAdjustedRowsPerBatch = batchAdjusted
		}
		if len(r41Batch.StockCodes) > 0 {
			r41Aggregate.Batches = append(r41Aggregate.Batches, r41Batch)
		}
		if len(r44Batch.StockCodes) > 0 {
			r44Aggregate.Batches = append(r44Aggregate.Batches, r44Batch)
		}
		if len(batch.Events) >= 2 {
			diagnostics.BatchCount++
		}
	}
	selection := buildR42SelectedDiagnostics(r41Aggregate, r44Aggregate, diagnostics.AdjustedRows, diagnostics.RiskPenaltyCount)
	diagnostics.R41SelectedNegativeIPOCount = selection.R41SelectedNegativeIPOCount
	diagnostics.ExpSelectedNegativeIPOCount = selection.R42SelectedNegativeIPOCount
	diagnostics.RemovedFalsePositivesCount = selection.RemovedFalsePositivesCount
	diagnostics.SacrificedWinnersCount = selection.SacrificedWinnersCount
	diagnostics.TopKOverlapWithR41 = selection.TopKOverlapWithR41
	diagnostics.TopKOverlapWithActual = selection.TopKOverlapWithActual
	return computeMetrics(r44Aggregate), diagnostics
}

func applyExpRankScoreSidecar(candidates []hkipo.CandidateSnapshot, expEVs, r41EVs []float64, r41Ranks map[int]int, k int) (int, int) {
	penaltyCount := 0
	bonusCount := 0
	for i, candidate := range candidates {
		rank := r41Ranks[i]
		risk := expSidecarBreakRiskScore(candidate)
		tail := expSidecarTailRecoveryScore(candidate)
		if rank <= k && r41EVs[i] > 0 && r41EVs[i] <= 150 && risk >= 0.50 && tail < 0.72 {
			expEVs[i] = -0.01
			penaltyCount++
			continue
		}
		if rank >= k+1 && rank <= k+3 && r41EVs[i] < 350 && tail >= 0.72 && risk <= 0.45 {
			expEVs[i] = math.Max(expEVs[i], 350)
			bonusCount++
		}
	}
	return penaltyCount, bonusCount
}

func expSidecarBreakRiskScore(candidate hkipo.CandidateSnapshot) float64 {
	risk := r40BreakProbabilityPenalty(candidate) * 1.6
	divergence := math.Abs(safeLog1p(candidate.PublicSubscriptionMultiple) - safeLog1p(candidate.MarginSubscriptionMultiple))
	if divergence >= 2.2 {
		risk += 0.16
	}
	if candidate.PublicSubscriptionMultiple >= 900 && candidate.MarginSubscriptionMultiple < 80 {
		risk += 0.18
	}
	if candidate.MarginSubscriptionMultiple <= 0 && candidate.PublicSubscriptionMultiple >= 250 {
		risk += 0.24
	}
	if candidate.MarginSubscriptionMultiple <= 0 && candidate.PublicSubscriptionMultiple >= 700 {
		risk += 0.12
	}
	if offerSizeBucket(candidate.OfferSizeHKD) == "large" {
		risk += 0.12
	}
	if candidate.SameBatchOfferSizeShare >= 0.45 && candidate.SameBatchPublicSubscriptionRankPct < 0.65 {
		risk += 0.16
	}
	if candidate.SponsorScore > 0 && candidate.SponsorScore < 0.38 {
		risk += 0.10
	}
	if r40TailProbabilityBonus(candidate) >= 0.10 {
		risk -= 0.20
	}
	return clipRange(risk, 0, 1)
}

func expSidecarTailRecoveryScore(candidate hkipo.CandidateSnapshot) float64 {
	score := r40TailProbabilityBonus(candidate) * 2.8
	if candidate.SameBatchPublicSubscriptionRankPct >= 0.75 {
		score += 0.18
	}
	if candidate.PublicSubscriptionMultiple >= 1000 && candidate.MarginSubscriptionMultiple >= 120 {
		score += 0.18
	}
	if offerSizeBucket(candidate.OfferSizeHKD) == "small" {
		score += 0.10
	}
	if candidate.SponsorScore >= 0.65 {
		score += 0.08
	}
	if expSidecarBreakRiskScore(candidate) >= 0.55 {
		score -= 0.18
	}
	return clipRange(score, 0, 1)
}

func expRankSidecarOverfitGuard(diagnostics expRankSidecarDiagnostics, leakageGuardPass bool) (bool, string) {
	if !leakageGuardPass {
		return false, "leakage_guard_failed"
	}
	if diagnostics.AdjustedRows < 8 {
		return false, "too_few_adjusted_rows"
	}
	if diagnostics.AdjustedRows > 45 {
		return false, "too_many_adjusted_rows"
	}
	if diagnostics.ActiveBatchCount < 8 {
		return false, "adjustments_not_batch_diversified"
	}
	if diagnostics.MaxAdjustedRowsPerBatch > 6 {
		return false, "adjustments_too_concentrated_in_one_batch"
	}
	if diagnostics.RemovedFalsePositivesCount < 2 {
		return false, "removed_false_positives_too_few"
	}
	if diagnostics.RemovedFalsePositivesCount < diagnostics.SacrificedWinnersCount {
		return false, "sacrificed_winners_exceed_removed_false_positives"
	}
	if diagnostics.TopKOverlapWithR41 < 0.75 {
		return false, "top_k_overlap_with_base_too_low"
	}
	return true, "overfit_guard_pass"
}

func renderExpRankScoreSidecarMarkdown(report expRankScoreSidecarReport) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Experiment: Rank Score Sidecar\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- promotion_target: `%s`\n", report.PromotionTarget)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- absolute_r39_pass: `%t`\n", report.AbsoluteR39Pass)
	fmt.Fprintf(&b, "- absolute_r39_guard_reason: `%s`\n", report.AbsoluteR39GuardReason)
	fmt.Fprintf(&b, "- overfit_guard_pass: `%t`\n", report.OverfitGuardPass)
	fmt.Fprintf(&b, "- overfit_guard_reason: `%s`\n", report.OverfitGuardReason)
	fmt.Fprintf(&b, "- r44_promotion_candidate: `%t`\n", report.R44PromotionCandidate)
	fmt.Fprintf(&b, "- r44_promotion_guard_reason: `%s`\n\n", report.R44PromotionGuardReason)
	fmt.Fprintf(&b, "## Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|\n")
	writeR40MetricRow(&b, modelR39, report.BaselineMetrics[modelR39])
	writeR40MetricRow(&b, modelMarketPriorV2, report.BaselineMetrics[modelMarketPriorV2])
	writeR40MetricRow(&b, modelR40, report.R40Metrics)
	writeR40MetricRow(&b, modelR41, report.R41Metrics)
	writeR40MetricRow(&b, modelExpRankSidecar, report.ExperimentMetrics)
	d := report.Diagnostics
	fmt.Fprintf(&b, "\n## Diagnostics\n\n")
	fmt.Fprintf(&b, "- batch_count: `%d`\n", d.BatchCount)
	fmt.Fprintf(&b, "- risk_penalty_count: `%d`\n", d.RiskPenaltyCount)
	fmt.Fprintf(&b, "- tail_bonus_count: `%d`\n", d.TailBonusCount)
	fmt.Fprintf(&b, "- adjusted_rows: `%d`\n", d.AdjustedRows)
	fmt.Fprintf(&b, "- active_batch_count: `%d`\n", d.ActiveBatchCount)
	fmt.Fprintf(&b, "- max_adjusted_rows_per_batch: `%d`\n", d.MaxAdjustedRowsPerBatch)
	fmt.Fprintf(&b, "- r41_selected_negative_ipo_count: `%d`\n", d.R41SelectedNegativeIPOCount)
	fmt.Fprintf(&b, "- exp_selected_negative_ipo_count: `%d`\n", d.ExpSelectedNegativeIPOCount)
	fmt.Fprintf(&b, "- removed_false_positives_count: `%d`\n", d.RemovedFalsePositivesCount)
	fmt.Fprintf(&b, "- sacrificed_winners_count: `%d`\n", d.SacrificedWinnersCount)
	fmt.Fprintf(&b, "- top_k_overlap_with_r41: `%.4f`\n", d.TopKOverlapWithR41)
	fmt.Fprintf(&b, "- top_k_overlap_with_actual: `%.4f`\n", d.TopKOverlapWithActual)
	return b.String()
}
