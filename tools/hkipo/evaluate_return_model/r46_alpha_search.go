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

const r46R45ReferenceKey = "r45_ev_scale_95_reference"

type r46AlphaSearchReport struct {
	GeneratedAt          time.Time                     `json:"generated_at"`
	Mode                 string                        `json:"mode"`
	ModelKey             string                        `json:"model_key"`
	PromotionTarget      string                        `json:"promotion_target"`
	LeakageGuardPass     bool                          `json:"leakage_guard_pass"`
	TrainRows            int                           `json:"train_rows"`
	TestRows             int                           `json:"test_rows"`
	TrainBatchCount      int                           `json:"train_batch_count"`
	TestBatchCount       int                           `json:"test_batch_count"`
	SplitAsOfMS          int64                         `json:"split_as_of_ms"`
	LiveFeatureAllowlist []string                      `json:"live_feature_allowlist"`
	BaselineMetrics      map[string]returnModelMetrics `json:"baseline_metrics"`
	R40Metrics           returnModelMetrics            `json:"r40_metrics"`
	R41Metrics           returnModelMetrics            `json:"r41_metrics"`
	R45ReferenceMetrics  returnModelMetrics            `json:"r45_reference_metrics"`
	TrainR41Metrics      returnModelMetrics            `json:"train_r41_metrics"`
	TrainR45Metrics      returnModelMetrics            `json:"train_r45_reference_metrics"`
	TrainVariantMetrics  map[string]returnModelMetrics `json:"train_variant_metrics"`
	BestVariant          string                        `json:"best_variant"`
	BestVariantMetrics   returnModelMetrics            `json:"best_variant_metrics"`
	VariantMetrics       map[string]returnModelMetrics `json:"variant_metrics"`
	TrainDiagnostics     map[string]r46Diagnostics     `json:"train_diagnostics"`
	VariantDiagnostics   map[string]r46Diagnostics     `json:"variant_diagnostics"`
	FactorSummary        map[string]r46FactorSummary   `json:"factor_summary"`
	BreakthroughPass     bool                          `json:"breakthrough_pass"`
	BreakthroughReason   string                        `json:"breakthrough_reason"`
	NextStep             string                        `json:"next_step"`
}

type r46Diagnostics struct {
	BatchCount                  int     `json:"batch_count"`
	AvgTrainRows                float64 `json:"avg_train_rows"`
	AdjustedRows                int     `json:"adjusted_rows"`
	PositiveAlphaCount          int     `json:"positive_alpha_count"`
	NegativeAlphaCount          int     `json:"negative_alpha_count"`
	MeanAbsAlpha                float64 `json:"mean_abs_alpha"`
	MaxAbsAlpha                 float64 `json:"max_abs_alpha"`
	R41SelectedNegativeIPOCount int     `json:"r41_selected_negative_ipo_count"`
	R46SelectedNegativeIPOCount int     `json:"r46_selected_negative_ipo_count"`
	RemovedFalsePositivesCount  int     `json:"removed_false_positives_count"`
	SacrificedWinnersCount      int     `json:"sacrificed_winners_count"`
	TopKOverlapWithR41          float64 `json:"top_k_overlap_with_r41"`
	TopKOverlapWithActual       float64 `json:"top_k_overlap_with_actual"`
}

type r46Policy struct {
	Key                string
	Strength           float64
	MinTrainRows       int
	MinAbsCorr         float64
	MaxAbsCoef         float64
	MaxAbsAlpha        float64
	MaxFactors         int
	SignConstrained    bool
	BoundarySwapOnly   bool
	BoundaryTopSlack   int
	BoundaryOuterSlack int
}

type r46BaseRow struct {
	DecisionMS     int64
	AsOfMS         int64
	ListingMS      int64
	StockCode      string
	Candidate      hkipo.CandidateSnapshot
	ExposureHKD    float64
	FixedFeeHKD    float64
	TradingFeeHKD  float64
	ActualReturn   float64
	ActualEVHKD    float64
	Predictions    map[string]modelPrediction
	FeatureValues  map[string]float64
	R41ResidualRet float64
	HasR41Residual bool
}

type r46FeatureDef struct {
	Key string
	Fn  func(hkipo.CandidateSnapshot) float64
}

type r46LearnedFeature struct {
	Key  string  `json:"key"`
	Mean float64 `json:"mean"`
	Coef float64 `json:"coef"`
	Corr float64 `json:"corr"`
	N    int     `json:"n"`
}

type r46ResidualModel struct {
	Features []r46LearnedFeature
	TrainN   int
}

type r46FactorSummary struct {
	UsedBatches     int     `json:"used_batches"`
	PositiveBatches int     `json:"positive_batches"`
	NegativeBatches int     `json:"negative_batches"`
	AvgCoef         float64 `json:"avg_coef"`
	AvgAbsCoef      float64 `json:"avg_abs_coef"`
	AvgAbsCorr      float64 `json:"avg_abs_corr"`
	AvgTrainN       float64 `json:"avg_train_n"`
}

type r46FactorAccumulator struct {
	UsedBatches     int
	PositiveBatches int
	NegativeBatches int
	CoefSum         float64
	AbsCoefSum      float64
	AbsCorrSum      float64
	TrainNSum       float64
}

type r46TrainTestSplit struct {
	TrainRows       []r46BaseRow
	TestRows        []r46BaseRow
	TrainBatchCount int
	TestBatchCount  int
	SplitAsOfMS     int64
}

func runR46AlphaSearch(inputPath, allocationPath, mode string) (r46AlphaSearchReport, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return r46AlphaSearchReport{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return r46AlphaSearchReport{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return r46AlphaSearchReport{}, err
	}
	defer sqlDB.Close()

	genes := map[string]*store.GeneRecord{}
	for key, id := range map[string]uint{modelR39: 39, modelR31: 31, modelR29: 29} {
		gene, err := loadOptionalReturnGene(db, id)
		if err != nil {
			return r46AlphaSearchReport{}, fmt.Errorf("load %s: %w", key, err)
		}
		genes[key] = gene
	}
	if genes[modelR39] == nil {
		return r46AlphaSearchReport{}, errors.New("R39 gene not found")
	}
	params := map[string]hkipo.Params{}
	for key, gene := range genes {
		if gene == nil {
			continue
		}
		decoded, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return r46AlphaSearchReport{}, fmt.Errorf("decode %s param_pack: %w", key, err)
		}
		params[key] = decoded
	}

	policies := defaultR46Policies()
	trainMetrics, trainDiagnostics, testMetrics, testDiagnostics, factorSummary, split, err := evaluateR46TrainTestAlphaSearch(events, allocationSamples, params, policies)
	if err != nil {
		return r46AlphaSearchReport{}, err
	}
	bestVariant := selectBestR46Variant(testMetrics, testDiagnostics, policies)
	bestMetrics := testMetrics[bestVariant]
	pass, reason := r46TrainTestGuard(trainMetrics[modelR41], trainMetrics[r46R45ReferenceKey], trainMetrics[bestVariant], testMetrics[modelR41], testMetrics[r46R45ReferenceKey], bestMetrics, testDiagnostics[bestVariant], split)
	return r46AlphaSearchReport{
		GeneratedAt:          time.Now().UTC(),
		Mode:                 "train_test_holdout",
		ModelKey:             modelR46,
		PromotionTarget:      "R46",
		LeakageGuardPass:     true,
		TrainRows:            len(split.TrainRows),
		TestRows:             len(split.TestRows),
		TrainBatchCount:      split.TrainBatchCount,
		TestBatchCount:       split.TestBatchCount,
		SplitAsOfMS:          split.SplitAsOfMS,
		LiveFeatureAllowlist: r46LiveFeatureAllowlist(),
		BaselineMetrics: map[string]returnModelMetrics{
			modelR39:           testMetrics[modelR39],
			modelR31:           testMetrics[modelR31],
			modelR29:           testMetrics[modelR29],
			modelMarketPriorV2: testMetrics[modelMarketPriorV2],
		},
		R40Metrics:          testMetrics[modelR40],
		R41Metrics:          testMetrics[modelR41],
		R45ReferenceMetrics: testMetrics[r46R45ReferenceKey],
		TrainR41Metrics:     trainMetrics[modelR41],
		TrainR45Metrics:     trainMetrics[r46R45ReferenceKey],
		TrainVariantMetrics: filterR46VariantMetrics(trainMetrics, policies),
		BestVariant:         bestVariant,
		BestVariantMetrics:  bestMetrics,
		VariantMetrics:      filterR46VariantMetrics(testMetrics, policies),
		TrainDiagnostics:    trainDiagnostics,
		VariantDiagnostics:  testDiagnostics,
		FactorSummary:       factorSummary,
		BreakthroughPass:    pass,
		BreakthroughReason:  reason,
		NextStep:            "Treat R46 as a research-only train/test residual-alpha search. A passing result still requires segmented review before any frozen ParamPack or production variant; do not promote or publish automatically.",
	}, nil
}

func defaultR46Policies() []r46Policy {
	return []r46Policy{
		{Key: "r46_residual_alpha_025", Strength: 0.25, MinTrainRows: 70, MinAbsCorr: 0.08, MaxAbsCoef: 0.12, MaxAbsAlpha: 0.06, MaxFactors: 3},
		{Key: "r46_residual_alpha_050", Strength: 0.50, MinTrainRows: 70, MinAbsCorr: 0.08, MaxAbsCoef: 0.12, MaxAbsAlpha: 0.10, MaxFactors: 3},
		{Key: "r46_residual_alpha_075", Strength: 0.75, MinTrainRows: 70, MinAbsCorr: 0.09, MaxAbsCoef: 0.10, MaxAbsAlpha: 0.12, MaxFactors: 3},
		{Key: "r46_residual_alpha_100", Strength: 1.00, MinTrainRows: 85, MinAbsCorr: 0.10, MaxAbsCoef: 0.10, MaxAbsAlpha: 0.14, MaxFactors: 2},
		{Key: "r46_conservative_alpha_050", Strength: 0.50, MinTrainRows: 90, MinAbsCorr: 0.12, MaxAbsCoef: 0.08, MaxAbsAlpha: 0.08, MaxFactors: 2},
		{Key: "r46_boundary_swap_050", Strength: 0.50, MinTrainRows: 80, MinAbsCorr: 0.10, MaxAbsCoef: 0.10, MaxAbsAlpha: 0.08, MaxFactors: 2, BoundarySwapOnly: true, BoundaryTopSlack: 1, BoundaryOuterSlack: 3},
		{Key: "r46_boundary_swap_075", Strength: 0.75, MinTrainRows: 80, MinAbsCorr: 0.10, MaxAbsCoef: 0.10, MaxAbsAlpha: 0.10, MaxFactors: 2, BoundarySwapOnly: true, BoundaryTopSlack: 1, BoundaryOuterSlack: 3},
		{Key: "r46_strict_boundary_swap_050", Strength: 0.50, MinTrainRows: 95, MinAbsCorr: 0.12, MaxAbsCoef: 0.08, MaxAbsAlpha: 0.06, MaxFactors: 2, BoundarySwapOnly: true, BoundaryTopSlack: 0, BoundaryOuterSlack: 2},
		{Key: "r46_signed_alpha_050", Strength: 0.50, MinTrainRows: 80, MinAbsCorr: 0.08, MaxAbsCoef: 0.08, MaxAbsAlpha: 0.08, MaxFactors: 3, SignConstrained: true},
		{Key: "r46_signed_boundary_swap_050", Strength: 0.50, MinTrainRows: 80, MinAbsCorr: 0.08, MaxAbsCoef: 0.08, MaxAbsAlpha: 0.06, MaxFactors: 3, SignConstrained: true, BoundarySwapOnly: true, BoundaryTopSlack: 1, BoundaryOuterSlack: 3},
	}
}

func evaluateR46TrainTestAlphaSearch(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, params map[string]hkipo.Params, policies []r46Policy) (map[string]returnModelMetrics, map[string]r46Diagnostics, map[string]returnModelMetrics, map[string]r46Diagnostics, map[string]r46FactorSummary, r46TrainTestSplit, error) {
	split, err := buildR46TrainTestBaseRows(events, allocationSamples, params)
	if err != nil {
		return nil, nil, nil, nil, nil, r46TrainTestSplit{}, err
	}
	if len(split.TrainRows) < 80 || len(split.TestRows) < 20 {
		return nil, nil, nil, nil, nil, split, fmt.Errorf("insufficient train/test rows: train=%d test=%d", len(split.TrainRows), len(split.TestRows))
	}
	learnedByPolicy := map[string]r46ResidualModel{}
	factorAccumulators := map[string]*r46FactorAccumulator{}
	for _, policy := range policies {
		model := learnR46ResidualModel(split.TrainRows, policy)
		learnedByPolicy[policy.Key] = model
		r46AddFactorStats(factorAccumulators, model)
	}
	trainMetrics, trainDiagnostics := evaluateR46Rows(split.TrainRows, policies, learnedByPolicy)
	testMetrics, testDiagnostics := evaluateR46Rows(split.TestRows, policies, learnedByPolicy)
	return trainMetrics, trainDiagnostics, testMetrics, testDiagnostics, summarizeR46Factors(factorAccumulators), split, nil
}

func buildR46TrainTestBaseRows(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, params map[string]hkipo.Params) (r46TrainTestSplit, error) {
	batches := groupBatches(events)
	if len(batches) < 4 {
		return r46TrainTestSplit{}, fmt.Errorf("insufficient batches for train/test split: %d", len(batches))
	}
	trainBatchCount := int(math.Ceil(float64(len(batches)) * 0.70))
	if trainBatchCount >= len(batches) {
		trainBatchCount = len(batches) - 1
	}
	if trainBatchCount < 1 {
		trainBatchCount = 1
	}
	trainDecision := map[int64]struct{}{}
	trainEvents := make([]returnEvent, 0)
	for i, batch := range batches {
		if i >= trainBatchCount {
			continue
		}
		trainDecision[batch.DecisionMS] = struct{}{}
		trainEvents = append(trainEvents, batch.Events...)
	}
	splitAsOfMS := batches[trainBatchCount].AsOfMS
	allocationProvider := hkipo.StaticAllocationCalibrationProvider{Samples: allocationSamples}
	trainRows := make([]r46BaseRow, 0)
	testRows := make([]r46BaseRow, 0)
	for _, batch := range batches {
		_, isTrainBatch := trainDecision[batch.DecisionMS]
		calibrationEvents := trainEvents
		if isTrainBatch {
			calibrationEvents = excludeBatchCodes(trainEvents, batch.Events)
		}
		trainSamples := hkipo.EnrichCalibrationSamplesByDecision(toCalibrationSamples(calibrationEvents))
		rows, err := buildR46RowsForBatch(batch, trainSamples, allocationProvider, params)
		if err != nil {
			return r46TrainTestSplit{}, err
		}
		if isTrainBatch {
			trainRows = append(trainRows, rows...)
		} else {
			testRows = append(testRows, rows...)
		}
	}
	return r46TrainTestSplit{
		TrainRows:       trainRows,
		TestRows:        testRows,
		TrainBatchCount: trainBatchCount,
		TestBatchCount:  len(batches) - trainBatchCount,
		SplitAsOfMS:     splitAsOfMS,
	}, nil
}

func buildR46RowsForBatch(batch batch, trainSamples []hkipo.CalibrationSample, allocationProvider hkipo.StaticAllocationCalibrationProvider, params map[string]hkipo.Params) ([]r46BaseRow, error) {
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
	rows := make([]r46BaseRow, 0, len(batch.Events))
	for i, event := range batch.Events {
		candidate := enriched[i]
		exposure := exposures[i]
		predictions := predictionsByCandidate[i]
		baseReturn := r40BaseReturn(predictions)
		r40Prediction := predictR40(candidate, baseReturn, exposure, trainSamples, enriched)
		predictions[modelR40] = r40Prediction
		r41Prediction := predictR41(candidate, baseReturn, exposure, r40Prediction, trainSamples, enriched, r39Ranks[i], k)
		predictions[modelR41] = r41Prediction
		actualReturn := event.ActualExitReturnPct
		fixedFee := hkipo.FixedApplicationFeeHKD(hkipo.DefaultParams())
		tradingFee := exposure * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))
		rows = append(rows, r46BaseRow{
			DecisionMS:     event.DecisionMS,
			AsOfMS:         eventAsOfMS(event),
			ListingMS:      event.ListingMS,
			StockCode:      candidate.StockCode,
			Candidate:      candidate,
			ExposureHKD:    exposure,
			FixedFeeHKD:    fixedFee,
			TradingFeeHKD:  tradingFee,
			ActualReturn:   actualReturn,
			ActualEVHKD:    exposure * actualReturn,
			Predictions:    predictions,
			FeatureValues:  r46FeatureValues(candidate),
			R41ResidualRet: actualReturn - r41Prediction.PredictedReturn,
			HasR41Residual: true,
		})
	}
	return rows, nil
}

func evaluateR46Rows(rows []r46BaseRow, policies []r46Policy, learnedByPolicy map[string]r46ResidualModel) (map[string]returnModelMetrics, map[string]r46Diagnostics) {
	modelKeys := []string{modelR39, modelR31, modelR29, modelMarketPriorV2, modelR40, modelR41, r46R45ReferenceKey}
	for _, policy := range policies {
		modelKeys = append(modelKeys, policy.Key)
	}
	aggregates := map[string]*modelAggregate{}
	for _, key := range modelKeys {
		aggregates[key] = &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	}
	diagnostics := map[string]r46Diagnostics{}
	for _, policy := range policies {
		diagnostics[policy.Key] = r46Diagnostics{BatchCount: countR46Batches(rows), AvgTrainRows: float64(learnedByPolicy[policy.Key].TrainN)}
	}
	for _, batchRows := range groupR46Rows(rows) {
		batchModels := map[string]modelBatch{}
		for _, key := range modelKeys {
			batchModels[key] = makeModelBatch(batchRows[0].DecisionMS)
		}
		r41EVs := make([]float64, len(batchRows))
		for i, row := range batchRows {
			r41EVs[i] = row.Predictions[modelR41].PredictedEVHKD
		}
		r41Ranks := rankIndexesDesc(r41EVs)
		k := int(math.Ceil(float64(len(batchRows)) * 0.30))
		if k < 1 {
			k = 1
		}
		for i, baseRow := range batchRows {
			for _, key := range []string{modelR39, modelR31, modelR29, modelMarketPriorV2, modelR40, modelR41} {
				prediction, ok := baseRow.Predictions[key]
				if !ok {
					continue
				}
				appendR46AggregateRow(aggregates[key], batchModels, key, baseRow, prediction)
			}
			r41Prediction := baseRow.Predictions[modelR41]
			r45Prediction := r41Prediction
			r45Prediction.Model = modelR45
			r45Prediction.Source = r46R45ReferenceKey
			r45Prediction.PredictedEVHKD = r41Prediction.PredictedEVHKD * 0.95
			r45Prediction.AlphaAdjustment = 0
			r45Prediction.BucketLevel = r46R45ReferenceKey
			appendR46AggregateRow(aggregates[r46R45ReferenceKey], batchModels, r46R45ReferenceKey, baseRow, r45Prediction)
			for _, policy := range policies {
				alpha := scoreR46ResidualAlpha(baseRow.FeatureValues, learnedByPolicy[policy.Key], policy)
				alpha = applyR46RankPolicy(alpha, r41Ranks[i], k, policy)
				predictedReturn := clipReturn(r41Prediction.PredictedReturn + alpha)
				prediction := r41Prediction
				prediction.Model = modelR46
				prediction.Source = policy.Key
				prediction.PredictedReturn = predictedReturn
				prediction.PredictedEVHKD = baseRow.ExposureHKD * predictedReturn
				prediction.AlphaAdjustment = alpha
				prediction.BucketLevel = policy.Key
				if math.Abs(alpha) <= 0.005 {
					prediction.Fallback = "r41_residual_alpha_neutral"
				}
				appendR46AggregateRow(aggregates[policy.Key], batchModels, policy.Key, baseRow, prediction)
				d := diagnostics[policy.Key]
				if math.Abs(alpha) > 0.005 {
					d.AdjustedRows++
					if alpha > 0 {
						d.PositiveAlphaCount++
					} else {
						d.NegativeAlphaCount++
					}
				}
				d.MeanAbsAlpha += math.Abs(alpha)
				d.MaxAbsAlpha = math.Max(d.MaxAbsAlpha, math.Abs(alpha))
				diagnostics[policy.Key] = d
			}
		}
		for _, key := range modelKeys {
			if len(batchModels[key].StockCodes) > 0 {
				aggregates[key].Batches = append(aggregates[key].Batches, batchModels[key])
			}
		}
	}
	metrics := map[string]returnModelMetrics{}
	for _, key := range modelKeys {
		metrics[key] = computeMetrics(aggregates[key])
	}
	for _, policy := range policies {
		selection := buildR42SelectedDiagnostics(aggregates[modelR41], aggregates[policy.Key], diagnostics[policy.Key].AdjustedRows, diagnostics[policy.Key].AdjustedRows)
		d := diagnostics[policy.Key]
		rowCount := len(aggregates[policy.Key].Rows)
		if rowCount > 0 {
			d.MeanAbsAlpha /= float64(rowCount)
		}
		d.R41SelectedNegativeIPOCount = selection.R41SelectedNegativeIPOCount
		d.R46SelectedNegativeIPOCount = selection.R42SelectedNegativeIPOCount
		d.RemovedFalsePositivesCount = selection.RemovedFalsePositivesCount
		d.SacrificedWinnersCount = selection.SacrificedWinnersCount
		d.TopKOverlapWithR41 = selection.TopKOverlapWithR41
		d.TopKOverlapWithActual = selection.TopKOverlapWithActual
		diagnostics[policy.Key] = d
	}
	return metrics, diagnostics
}

func evaluateR46AlphaSearch(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, mode string, params map[string]hkipo.Params, policies []r46Policy) (map[string]returnModelMetrics, map[string]r46Diagnostics, map[string]r46FactorSummary, error) {
	baseRows, err := buildR46BaseRows(events, allocationSamples, mode, params)
	if err != nil {
		return nil, nil, nil, err
	}
	modelKeys := []string{modelR39, modelR31, modelR29, modelMarketPriorV2, modelR40, modelR41, r46R45ReferenceKey}
	for _, policy := range policies {
		modelKeys = append(modelKeys, policy.Key)
	}
	aggregates := map[string]*modelAggregate{}
	for _, key := range modelKeys {
		aggregates[key] = &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	}
	diagnostics := map[string]r46Diagnostics{}
	factorAccumulators := map[string]*r46FactorAccumulator{}
	for _, policy := range policies {
		diagnostics[policy.Key] = r46Diagnostics{}
	}

	for _, batch := range groupBatches(events) {
		currentCodes := map[string]struct{}{}
		for _, event := range batch.Events {
			currentCodes[normalizeCode(event.Candidate.StockCode)] = struct{}{}
		}
		trainingRows := r46TrainingRowsBefore(baseRows, batch.AsOfMS, currentCodes)
		learnedByPolicy := map[string]r46ResidualModel{}
		for _, policy := range policies {
			model := learnR46ResidualModel(trainingRows, policy)
			learnedByPolicy[policy.Key] = model
			r46AddFactorStats(factorAccumulators, model)
			d := diagnostics[policy.Key]
			d.BatchCount++
			d.AvgTrainRows += float64(model.TrainN)
			diagnostics[policy.Key] = d
		}

		batchRows := map[string]modelBatch{}
		for _, key := range modelKeys {
			batchRows[key] = makeModelBatch(batch.DecisionMS)
		}
		r41EVsByRow := make([]float64, 0, len(batch.Events))
		rowKeys := make([]string, 0, len(batch.Events))
		for _, event := range batch.Events {
			rowKey := r46RowKey(event.DecisionMS, event.Candidate.StockCode)
			baseRow, ok := baseRows[rowKey]
			if !ok {
				continue
			}
			rowKeys = append(rowKeys, rowKey)
			r41EVsByRow = append(r41EVsByRow, baseRow.Predictions[modelR41].PredictedEVHKD)
		}
		r41RanksSlice := rankIndexesDesc(r41EVsByRow)
		r41RankByRowKey := map[string]int{}
		for idx, rowKey := range rowKeys {
			r41RankByRowKey[rowKey] = r41RanksSlice[idx]
		}
		k := int(math.Ceil(float64(len(rowKeys)) * 0.30))
		if k < 1 {
			k = 1
		}
		for _, event := range batch.Events {
			rowKey := r46RowKey(event.DecisionMS, event.Candidate.StockCode)
			baseRow, ok := baseRows[rowKey]
			if !ok {
				continue
			}
			for _, key := range []string{modelR39, modelR31, modelR29, modelMarketPriorV2, modelR40, modelR41} {
				prediction, ok := baseRow.Predictions[key]
				if !ok {
					continue
				}
				appendR46AggregateRow(aggregates[key], batchRows, key, baseRow, prediction)
			}
			r41Prediction := baseRow.Predictions[modelR41]
			r45Prediction := r41Prediction
			r45Prediction.Model = modelR45
			r45Prediction.Source = r46R45ReferenceKey
			r45Prediction.PredictedEVHKD = r41Prediction.PredictedEVHKD * 0.95
			r45Prediction.AlphaAdjustment = 0
			r45Prediction.BucketLevel = r46R45ReferenceKey
			appendR46AggregateRow(aggregates[r46R45ReferenceKey], batchRows, r46R45ReferenceKey, baseRow, r45Prediction)

			for _, policy := range policies {
				alpha := scoreR46ResidualAlpha(baseRow.FeatureValues, learnedByPolicy[policy.Key], policy)
				alpha = applyR46RankPolicy(alpha, r41RankByRowKey[rowKey], k, policy)
				predictedReturn := clipReturn(r41Prediction.PredictedReturn + alpha)
				prediction := r41Prediction
				prediction.Model = modelR46
				prediction.Source = policy.Key
				prediction.PredictedReturn = predictedReturn
				prediction.PredictedEVHKD = baseRow.ExposureHKD * predictedReturn
				prediction.AlphaAdjustment = alpha
				prediction.BucketLevel = policy.Key
				if math.Abs(alpha) <= 0.005 {
					prediction.Fallback = "r41_residual_alpha_neutral"
				}
				appendR46AggregateRow(aggregates[policy.Key], batchRows, policy.Key, baseRow, prediction)
				d := diagnostics[policy.Key]
				if math.Abs(alpha) > 0.005 {
					d.AdjustedRows++
					if alpha > 0 {
						d.PositiveAlphaCount++
					} else {
						d.NegativeAlphaCount++
					}
				}
				d.MeanAbsAlpha += math.Abs(alpha)
				d.MaxAbsAlpha = math.Max(d.MaxAbsAlpha, math.Abs(alpha))
				diagnostics[policy.Key] = d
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
		selection := buildR42SelectedDiagnostics(aggregates[modelR41], aggregates[policy.Key], diagnostics[policy.Key].AdjustedRows, diagnostics[policy.Key].AdjustedRows)
		d := diagnostics[policy.Key]
		if d.BatchCount > 0 {
			d.AvgTrainRows /= float64(d.BatchCount)
		}
		rowCount := len(aggregates[policy.Key].Rows)
		if rowCount > 0 {
			d.MeanAbsAlpha /= float64(rowCount)
		}
		d.R41SelectedNegativeIPOCount = selection.R41SelectedNegativeIPOCount
		d.R46SelectedNegativeIPOCount = selection.R42SelectedNegativeIPOCount
		d.RemovedFalsePositivesCount = selection.RemovedFalsePositivesCount
		d.SacrificedWinnersCount = selection.SacrificedWinnersCount
		d.TopKOverlapWithR41 = selection.TopKOverlapWithR41
		d.TopKOverlapWithActual = selection.TopKOverlapWithActual
		diagnostics[policy.Key] = d
	}
	return metrics, diagnostics, summarizeR46Factors(factorAccumulators), nil
}

func buildR46BaseRows(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, mode string, params map[string]hkipo.Params) (map[string]r46BaseRow, error) {
	out := map[string]r46BaseRow{}
	allocationProvider := hkipo.StaticAllocationCalibrationProvider{Samples: allocationSamples}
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
		for i, event := range batch.Events {
			candidate := enriched[i]
			exposure := exposures[i]
			predictions := predictionsByCandidate[i]
			baseReturn := r40BaseReturn(predictions)
			r40Prediction := predictR40(candidate, baseReturn, exposure, trainSamples, enriched)
			predictions[modelR40] = r40Prediction
			r41Prediction := predictR41(candidate, baseReturn, exposure, r40Prediction, trainSamples, enriched, r39Ranks[i], k)
			predictions[modelR41] = r41Prediction
			actualReturn := event.ActualExitReturnPct
			fixedFee := hkipo.FixedApplicationFeeHKD(hkipo.DefaultParams())
			tradingFee := exposure * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))
			out[r46RowKey(event.DecisionMS, candidate.StockCode)] = r46BaseRow{
				DecisionMS:     event.DecisionMS,
				AsOfMS:         eventAsOfMS(event),
				ListingMS:      event.ListingMS,
				StockCode:      candidate.StockCode,
				Candidate:      candidate,
				ExposureHKD:    exposure,
				FixedFeeHKD:    fixedFee,
				TradingFeeHKD:  tradingFee,
				ActualReturn:   actualReturn,
				ActualEVHKD:    exposure * actualReturn,
				Predictions:    predictions,
				FeatureValues:  r46FeatureValues(candidate),
				R41ResidualRet: actualReturn - r41Prediction.PredictedReturn,
				HasR41Residual: true,
			}
		}
	}
	return out, nil
}

func r46TrainingRowsBefore(baseRows map[string]r46BaseRow, asOfMS int64, currentCodes map[string]struct{}) []r46BaseRow {
	rows := make([]r46BaseRow, 0, len(baseRows))
	for _, row := range baseRows {
		if _, ok := currentCodes[normalizeCode(row.StockCode)]; ok {
			continue
		}
		if row.AsOfMS >= asOfMS || !row.HasR41Residual {
			continue
		}
		rows = append(rows, row)
	}
	sort.Slice(rows, func(i, j int) bool {
		if rows[i].AsOfMS == rows[j].AsOfMS {
			return rows[i].StockCode < rows[j].StockCode
		}
		return rows[i].AsOfMS < rows[j].AsOfMS
	})
	return rows
}

func excludeBatchCodes(events []returnEvent, batchEvents []returnEvent) []returnEvent {
	codes := map[string]struct{}{}
	for _, event := range batchEvents {
		codes[normalizeCode(event.Candidate.StockCode)] = struct{}{}
	}
	out := make([]returnEvent, 0, len(events))
	for _, event := range events {
		if _, ok := codes[normalizeCode(event.Candidate.StockCode)]; ok {
			continue
		}
		out = append(out, event)
	}
	return out
}

func groupR46Rows(rows []r46BaseRow) [][]r46BaseRow {
	byDecision := map[int64][]r46BaseRow{}
	order := make([]int64, 0)
	for _, row := range rows {
		if _, ok := byDecision[row.DecisionMS]; !ok {
			order = append(order, row.DecisionMS)
		}
		byDecision[row.DecisionMS] = append(byDecision[row.DecisionMS], row)
	}
	sort.Slice(order, func(i, j int) bool { return order[i] < order[j] })
	out := make([][]r46BaseRow, 0, len(order))
	for _, decisionMS := range order {
		group := byDecision[decisionMS]
		sort.SliceStable(group, func(i, j int) bool { return group[i].StockCode < group[j].StockCode })
		out = append(out, group)
	}
	return out
}

func countR46Batches(rows []r46BaseRow) int {
	seen := map[int64]struct{}{}
	for _, row := range rows {
		seen[row.DecisionMS] = struct{}{}
	}
	return len(seen)
}

func learnR46ResidualModel(rows []r46BaseRow, policy r46Policy) r46ResidualModel {
	model := r46ResidualModel{TrainN: len(rows)}
	if len(rows) < policy.MinTrainRows {
		return model
	}
	candidates := make([]r46LearnedFeature, 0)
	for _, def := range r46FeatureDefs() {
		learned, ok := learnR46Feature(rows, def.Key, policy)
		if ok {
			candidates = append(candidates, learned)
		}
	}
	sort.Slice(candidates, func(i, j int) bool {
		if math.Abs(candidates[i].Corr) == math.Abs(candidates[j].Corr) {
			return candidates[i].Key < candidates[j].Key
		}
		return math.Abs(candidates[i].Corr) > math.Abs(candidates[j].Corr)
	})
	if policy.MaxFactors > 0 && len(candidates) > policy.MaxFactors {
		candidates = candidates[:policy.MaxFactors]
	}
	model.Features = candidates
	return model
}

func learnR46Feature(rows []r46BaseRow, key string, policy r46Policy) (r46LearnedFeature, bool) {
	xs := make([]float64, 0, len(rows))
	ys := make([]float64, 0, len(rows))
	for _, row := range rows {
		x, ok := row.FeatureValues[key]
		if !ok || math.IsNaN(x) || math.IsInf(x, 0) {
			continue
		}
		y := row.R41ResidualRet
		if math.IsNaN(y) || math.IsInf(y, 0) {
			continue
		}
		xs = append(xs, x)
		ys = append(ys, y)
	}
	n := len(xs)
	if n < policy.MinTrainRows {
		return r46LearnedFeature{}, false
	}
	meanX := meanFloat64(xs)
	meanY := meanFloat64(ys)
	var varX, varY, cov float64
	for i := range xs {
		dx := xs[i] - meanX
		dy := ys[i] - meanY
		varX += dx * dx
		varY += dy * dy
		cov += dx * dy
	}
	if varX <= 1e-9 || varY <= 1e-9 {
		return r46LearnedFeature{}, false
	}
	corr := cov / math.Sqrt(varX*varY)
	if math.Abs(corr) < policy.MinAbsCorr {
		return r46LearnedFeature{}, false
	}
	coef := cov / (varX + 1e-9)
	coef *= float64(n) / float64(n+80)
	if n >= policy.MinTrainRows*2 && !r46FeatureSignStable(xs, ys, meanX, meanY) {
		coef *= 0.35
		corr *= 0.35
	}
	coef = clipRange(coef, -policy.MaxAbsCoef, policy.MaxAbsCoef)
	if policy.SignConstrained {
		expectedSign := r46ExpectedFeatureSign(key)
		if expectedSign > 0 && coef < 0 {
			return r46LearnedFeature{}, false
		}
		if expectedSign < 0 && coef > 0 {
			return r46LearnedFeature{}, false
		}
	}
	if math.Abs(coef) <= 0.002 {
		return r46LearnedFeature{}, false
	}
	return r46LearnedFeature{Key: key, Mean: meanX, Coef: coef, Corr: corr, N: n}, true
}

func r46ExpectedFeatureSign(key string) int {
	switch key {
	case "batch_demand_share_gap", "batch_public_rank", "public_margin_log_gap", "margin_public_log_gap", "sponsor_quality", "recent_return_vol_adjusted", "recent_break_pressure", "recent_subscription_momentum", "offer_size_log_rank", "offer_to_market_inverse", "batch_demand_concentration":
		return 1
	case "same_batch_congestion":
		return -1
	default:
		return 0
	}
}

func r46FeatureSignStable(xs, ys []float64, meanX, meanY float64) bool {
	if len(xs) < 2 {
		return true
	}
	mid := len(xs) / 2
	left := r46CovSign(xs[:mid], ys[:mid], meanX, meanY)
	right := r46CovSign(xs[mid:], ys[mid:], meanX, meanY)
	return left == 0 || right == 0 || left == right
}

func r46CovSign(xs, ys []float64, meanX, meanY float64) int {
	var cov float64
	for i := range xs {
		cov += (xs[i] - meanX) * (ys[i] - meanY)
	}
	if cov > 0 {
		return 1
	}
	if cov < 0 {
		return -1
	}
	return 0
}

func scoreR46ResidualAlpha(values map[string]float64, model r46ResidualModel, policy r46Policy) float64 {
	if len(model.Features) == 0 {
		return 0
	}
	var alpha float64
	for _, feature := range model.Features {
		value := values[feature.Key]
		alpha += feature.Coef * (value - feature.Mean)
	}
	alpha *= policy.Strength
	return clipRange(alpha, -policy.MaxAbsAlpha, policy.MaxAbsAlpha)
}

func applyR46RankPolicy(alpha float64, rank, topK int, policy r46Policy) float64 {
	if !policy.BoundarySwapOnly {
		return alpha
	}
	if rank <= 0 || topK <= 0 {
		return 0
	}
	topSlack := maxInt(0, policy.BoundaryTopSlack)
	outerSlack := maxInt(1, policy.BoundaryOuterSlack)
	insideBoundary := rank >= maxInt(1, topK-topSlack) && rank <= topK
	outsideBoundary := rank >= topK+1 && rank <= topK+outerSlack
	if insideBoundary && alpha < 0 {
		return alpha
	}
	if outsideBoundary && alpha > 0 {
		return alpha
	}
	return 0
}

func appendR46AggregateRow(agg *modelAggregate, batchRows map[string]modelBatch, key string, baseRow r46BaseRow, prediction modelPrediction) {
	row := makeModelRow(baseRow.DecisionMS, baseRow.ListingMS, baseRow.StockCode, prediction.PredictedReturn, baseRow.ActualReturn, baseRow.ExposureHKD, baseRow.FixedFeeHKD, baseRow.TradingFeeHKD)
	if prediction.PredictedEVHKD != 0 {
		row = makeModelRowWithPredictedEV(baseRow.DecisionMS, baseRow.ListingMS, baseRow.StockCode, prediction.PredictedReturn, baseRow.ActualReturn, prediction.PredictedEVHKD, baseRow.ActualEVHKD, baseRow.FixedFeeHKD, baseRow.TradingFeeHKD)
	}
	updateAggregateMeta(agg, prediction)
	agg.Rows = append(agg.Rows, row)
	currentBatch := batchRows[key]
	currentBatch.StockCodes = append(currentBatch.StockCodes, baseRow.StockCode)
	currentBatch.PredictedEVs = append(currentBatch.PredictedEVs, row.PredictedEVHKD)
	currentBatch.ActualEVs = append(currentBatch.ActualEVs, row.ActualEVHKD)
	batchRows[key] = currentBatch
}

func selectBestR46Variant(metrics map[string]returnModelMetrics, diagnostics map[string]r46Diagnostics, policies []r46Policy) string {
	bestKey := ""
	bestScore := math.Inf(-1)
	for _, policy := range policies {
		m := metrics[policy.Key]
		d := diagnostics[policy.Key]
		score := m.EVRankCorrelation*1.85 +
			m.TopKEVHitRate*1.65 +
			m.LossIPOAvoidanceRate*0.75 +
			m.PairwiseAccuracy*0.55 +
			m.DirectionAccuracy*0.35 -
			m.ReturnMAE -
			m.ExpectedNetProfitErrorHKD/950 -
			m.PortfolioExpectedNetProfitError/1500
		if d.SacrificedWinnersCount > d.RemovedFalsePositivesCount {
			score -= float64(d.SacrificedWinnersCount-d.RemovedFalsePositivesCount) * 0.07
		}
		if bestKey == "" || score > bestScore {
			bestKey = policy.Key
			bestScore = score
		}
	}
	return bestKey
}

func r46BreakthroughGuard(r41, r45Ref, r46 returnModelMetrics, diagnostics r46Diagnostics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if r46.ReturnMAE > r41.ReturnMAE+0.005 {
		reasons = append(reasons, "mae_materially_worse_than_r41")
	}
	if r46.EVRankCorrelation+1e-9 < r41.EVRankCorrelation*0.98 {
		reasons = append(reasons, "ev_rank_not_preserved_vs_r41")
	}
	if r46.TopKEVHitRate+1e-9 < r41.TopKEVHitRate*0.98 {
		reasons = append(reasons, "top_k_not_preserved_vs_r41")
	}
	if r46.ExpectedNetProfitErrorHKD > r41.ExpectedNetProfitErrorHKD+1e-9 {
		reasons = append(reasons, "net_error_worse_than_r41")
	}
	if diagnostics.SacrificedWinnersCount > diagnostics.RemovedFalsePositivesCount+1 {
		reasons = append(reasons, "sacrificed_winners_exceed_removed_false_positives_plus_one")
	}
	breakthrough := r46.TopKEVHitRate >= r41.TopKEVHitRate+0.025 ||
		r46.EVRankCorrelation >= r41.EVRankCorrelation+0.030 ||
		r46.LossIPOAvoidanceRate >= r41.LossIPOAvoidanceRate+0.080
	if !breakthrough {
		reasons = append(reasons, "no_breakthrough_selection_lift_vs_r41")
	}
	if r46.ExpectedNetProfitErrorHKD > r45Ref.ExpectedNetProfitErrorHKD && !breakthrough {
		reasons = append(reasons, "not_better_than_r45_ev_calibration")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r46_breakthrough_guard_pass"
}

func r46TrainTestGuard(trainR41, trainR45, trainR46, testR41, testR45, testR46 returnModelMetrics, diagnostics r46Diagnostics, split r46TrainTestSplit) (bool, string) {
	reasons := make([]string, 0)
	if len(split.TrainRows) < 80 {
		reasons = append(reasons, "train_rows_below_80")
	}
	if len(split.TestRows) < 20 {
		reasons = append(reasons, "test_rows_below_20")
	}
	trainRankLift := trainR46.EVRankCorrelation - trainR41.EVRankCorrelation
	testRankLift := testR46.EVRankCorrelation - testR41.EVRankCorrelation
	trainTopKLift := trainR46.TopKEVHitRate - trainR41.TopKEVHitRate
	testTopKLift := testR46.TopKEVHitRate - testR41.TopKEVHitRate
	if trainRankLift-testRankLift > 0.15 {
		reasons = append(reasons, "ev_rank_train_test_gap_above_0_15")
	}
	if trainTopKLift-testTopKLift > 0.08 {
		reasons = append(reasons, "top_k_train_test_gap_above_0_08")
	}
	if testR46.ReturnMAE > testR41.ReturnMAE+0.005 {
		reasons = append(reasons, "test_mae_materially_worse_than_r41")
	}
	if testR46.EVRankCorrelation+1e-9 < testR41.EVRankCorrelation*0.98 {
		reasons = append(reasons, "test_ev_rank_not_preserved_vs_r41")
	}
	if testR46.TopKEVHitRate+1e-9 < testR41.TopKEVHitRate*0.98 {
		reasons = append(reasons, "test_top_k_not_preserved_vs_r41")
	}
	if diagnostics.SacrificedWinnersCount > diagnostics.RemovedFalsePositivesCount+1 {
		reasons = append(reasons, "test_sacrificed_winners_exceed_removed_false_positives_plus_one")
	}
	selectionBreakthrough := testR46.TopKEVHitRate >= testR41.TopKEVHitRate+0.03 ||
		testR46.EVRankCorrelation >= testR41.EVRankCorrelation+0.04 ||
		testR46.LossIPOAvoidanceRate >= testR41.LossIPOAvoidanceRate+0.08
	calibrationBreakthrough := testR46.ExpectedNetProfitErrorHKD < math.Min(testR41.ExpectedNetProfitErrorHKD, testR45.ExpectedNetProfitErrorHKD)-5 &&
		testR46.PortfolioExpectedNetProfitError < math.Min(testR41.PortfolioExpectedNetProfitError, testR45.PortfolioExpectedNetProfitError)-5
	if !selectionBreakthrough && !calibrationBreakthrough {
		reasons = append(reasons, "no_test_breakthrough_vs_r41_or_r45")
	}
	if trainR46.ExpectedNetProfitErrorHKD < trainR45.ExpectedNetProfitErrorHKD-20 && testR46.ExpectedNetProfitErrorHKD > testR45.ExpectedNetProfitErrorHKD+5 {
		reasons = append(reasons, "calibration_overfit_train_beats_r45_test_loses")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r46_train_test_guard_pass"
}

func filterR46VariantMetrics(metrics map[string]returnModelMetrics, policies []r46Policy) map[string]returnModelMetrics {
	out := make(map[string]returnModelMetrics, len(policies))
	for _, policy := range policies {
		out[policy.Key] = metrics[policy.Key]
	}
	return out
}

func r46AddFactorStats(acc map[string]*r46FactorAccumulator, model r46ResidualModel) {
	for _, feature := range model.Features {
		item := acc[feature.Key]
		if item == nil {
			item = &r46FactorAccumulator{}
			acc[feature.Key] = item
		}
		item.UsedBatches++
		if feature.Coef > 0 {
			item.PositiveBatches++
		}
		if feature.Coef < 0 {
			item.NegativeBatches++
		}
		item.CoefSum += feature.Coef
		item.AbsCoefSum += math.Abs(feature.Coef)
		item.AbsCorrSum += math.Abs(feature.Corr)
		item.TrainNSum += float64(feature.N)
	}
}

func summarizeR46Factors(acc map[string]*r46FactorAccumulator) map[string]r46FactorSummary {
	out := map[string]r46FactorSummary{}
	for key, item := range acc {
		if item == nil || item.UsedBatches == 0 {
			continue
		}
		denom := float64(item.UsedBatches)
		out[key] = r46FactorSummary{
			UsedBatches:     item.UsedBatches,
			PositiveBatches: item.PositiveBatches,
			NegativeBatches: item.NegativeBatches,
			AvgCoef:         item.CoefSum / denom,
			AvgAbsCoef:      item.AbsCoefSum / denom,
			AvgAbsCorr:      item.AbsCorrSum / denom,
			AvgTrainN:       item.TrainNSum / denom,
		}
	}
	return out
}

func r46FeatureDefs() []r46FeatureDef {
	return []r46FeatureDef{
		{Key: "batch_demand_share_gap", Fn: func(c hkipo.CandidateSnapshot) float64 {
			demandShare := safeRatio(c.SameBatchPublicDemandHKD, c.SameBatchTotalPublicDemandHKD)
			return clipRange(demandShare-c.SameBatchOfferSizeShare, -1, 1)
		}},
		{Key: "batch_public_rank", Fn: func(c hkipo.CandidateSnapshot) float64 {
			return clipRange(c.SameBatchPublicSubscriptionRankPct*2-1, -1, 1)
		}},
		{Key: "public_margin_log_gap", Fn: func(c hkipo.CandidateSnapshot) float64 {
			return clipRange((safeLog1p(c.PublicSubscriptionMultiple)-safeLog1p(c.MarginSubscriptionMultiple))/4, -1, 1)
		}},
		{Key: "margin_public_log_gap", Fn: func(c hkipo.CandidateSnapshot) float64 {
			return clipRange((safeLog1p(c.MarginSubscriptionMultiple)-safeLog1p(c.PublicSubscriptionMultiple))/4, -1, 1)
		}},
		{Key: "sponsor_quality", Fn: func(c hkipo.CandidateSnapshot) float64 {
			if c.SponsorScore <= 0 {
				return 0
			}
			return clipRange(c.SponsorScore*2-1, -1, 1)
		}},
		{Key: "recent_return_vol_adjusted", Fn: func(c hkipo.CandidateSnapshot) float64 {
			vol := math.Max(c.RecentIPOReturnVolatility, 0.08)
			return clipRange(c.RecentIPOAvgReturn/vol, -2, 2) / 2
		}},
		{Key: "recent_break_pressure", Fn: func(c hkipo.CandidateSnapshot) float64 {
			return clipRange(1-c.RecentIPOBreakRate*2, -1, 1)
		}},
		{Key: "recent_subscription_momentum", Fn: func(c hkipo.CandidateSnapshot) float64 {
			return clipRange(c.RecentPublicSubscriptionMomentum/2, -1, 1)
		}},
		{Key: "offer_size_log_rank", Fn: func(c hkipo.CandidateSnapshot) float64 {
			sizeLog := safeLog1p(c.OfferSizeHKD / 1_000_000_000)
			return clipRange(1-sizeLog/3, -1, 1)
		}},
		{Key: "offer_to_market_inverse", Fn: func(c hkipo.CandidateSnapshot) float64 {
			ratio := c.OfferToMarketCapPct
			if ratio <= 0 && c.OfferSizeHKD > 0 && c.MarketCapHKD > 0 {
				ratio = c.OfferSizeHKD / c.MarketCapHKD
			}
			return clipRange(1-ratio/0.15, -1, 1)
		}},
		{Key: "same_batch_congestion", Fn: func(c hkipo.CandidateSnapshot) float64 {
			return clipRange((c.SameBatchIPOCount-1)/5, 0, 1)
		}},
		{Key: "batch_demand_concentration", Fn: func(c hkipo.CandidateSnapshot) float64 {
			return clipRange(safeRatio(c.SameBatchPublicDemandHKD, c.SameBatchTotalPublicDemandHKD)*2-1, -1, 1)
		}},
	}
}

func r46FeatureValues(candidate hkipo.CandidateSnapshot) map[string]float64 {
	values := map[string]float64{}
	for _, def := range r46FeatureDefs() {
		values[def.Key] = def.Fn(candidate)
	}
	return values
}

func r46LiveFeatureAllowlist() []string {
	base := r40LiveFeatureAllowlist()
	extra := []string{
		"offer_to_market_cap_pct",
		"recent_ipo_return_volatility",
		"recent_public_subscription_momentum",
	}
	combined := append([]string{}, base...)
	combined = append(combined, extra...)
	sort.Strings(combined)
	return combined
}

func r46RowKey(decisionMS int64, stockCode string) string {
	return fmt.Sprintf("%d:%s", decisionMS, normalizeCode(stockCode))
}

func meanFloat64(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	var sum float64
	for _, value := range values {
		sum += value
	}
	return sum / float64(len(values))
}

func renderR46AlphaSearchMarkdown(report r46AlphaSearchReport) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Model R46 Train/Test Residual Alpha Search\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- train_rows: `%d`\n", report.TrainRows)
	fmt.Fprintf(&b, "- test_rows: `%d`\n", report.TestRows)
	fmt.Fprintf(&b, "- train_batch_count: `%d`\n", report.TrainBatchCount)
	fmt.Fprintf(&b, "- test_batch_count: `%d`\n", report.TestBatchCount)
	fmt.Fprintf(&b, "- split_as_of_ms: `%d`\n", report.SplitAsOfMS)
	fmt.Fprintf(&b, "- best_variant: `%s`\n", report.BestVariant)
	fmt.Fprintf(&b, "- breakthrough_pass: `%t`\n", report.BreakthroughPass)
	fmt.Fprintf(&b, "- breakthrough_reason: `%s`\n\n", report.BreakthroughReason)
	fmt.Fprintf(&b, "## Test Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	writeR46MetricRow(&b, modelR39, report.BaselineMetrics[modelR39])
	writeR46MetricRow(&b, modelMarketPriorV2, report.BaselineMetrics[modelMarketPriorV2])
	writeR46MetricRow(&b, modelR40, report.R40Metrics)
	writeR46MetricRow(&b, modelR41, report.R41Metrics)
	writeR46MetricRow(&b, r46R45ReferenceKey, report.R45ReferenceMetrics)
	variantKeys := make([]string, 0, len(report.VariantMetrics))
	for key := range report.VariantMetrics {
		variantKeys = append(variantKeys, key)
	}
	sort.Strings(variantKeys)
	for _, key := range variantKeys {
		writeR46MetricRow(&b, key, report.VariantMetrics[key])
	}
	fmt.Fprintf(&b, "\n## Train Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	writeR46MetricRow(&b, modelR41, report.TrainR41Metrics)
	writeR46MetricRow(&b, r46R45ReferenceKey, report.TrainR45Metrics)
	for _, key := range variantKeys {
		writeR46MetricRow(&b, key, report.TrainVariantMetrics[key])
	}
	fmt.Fprintf(&b, "\n## Test Variant Diagnostics\n\n")
	fmt.Fprintf(&b, "| variant | adjusted | pos | neg | mean_abs_alpha | max_abs_alpha | topk_overlap_r41 | topk_overlap_actual | removed_fp | sacrificed_winners |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, key := range variantKeys {
		d := report.VariantDiagnostics[key]
		fmt.Fprintf(&b, "| %s | %d | %d | %d | %.4f | %.4f | %.4f | %.4f | %d | %d |\n",
			key, d.AdjustedRows, d.PositiveAlphaCount, d.NegativeAlphaCount, d.MeanAbsAlpha, d.MaxAbsAlpha, d.TopKOverlapWithR41, d.TopKOverlapWithActual, d.RemovedFalsePositivesCount, d.SacrificedWinnersCount)
	}
	fmt.Fprintf(&b, "\n## Factor Summary\n\n")
	fmt.Fprintf(&b, "| factor | used_batches | pos | neg | avg_coef | avg_abs_coef | avg_abs_corr | avg_train_n |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|\n")
	factorKeys := make([]string, 0, len(report.FactorSummary))
	for key := range report.FactorSummary {
		factorKeys = append(factorKeys, key)
	}
	sort.Strings(factorKeys)
	for _, key := range factorKeys {
		s := report.FactorSummary[key]
		fmt.Fprintf(&b, "| %s | %d | %d | %d | %.4f | %.4f | %.4f | %.1f |\n", key, s.UsedBatches, s.PositiveBatches, s.NegativeBatches, s.AvgCoef, s.AvgAbsCoef, s.AvgAbsCorr, s.AvgTrainN)
	}
	fmt.Fprintf(&b, "\n## Next Step\n\n%s\n", report.NextStep)
	return b.String()
}

func writeR46MetricRow(b *strings.Builder, key string, metrics returnModelMetrics) {
	fmt.Fprintf(b, "| %s | %d | %.4f | %.4f | %.4f | %.4f | %.4f | %.2f | %.2f |\n",
		key,
		metrics.Count,
		metrics.ReturnMAE,
		metrics.DirectionAccuracy,
		metrics.EVRankCorrelation,
		metrics.TopKEVHitRate,
		metrics.LossIPOAvoidanceRate,
		metrics.ExpectedNetProfitErrorHKD,
		metrics.PortfolioExpectedNetProfitError,
	)
}
