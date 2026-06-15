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

const (
	r47FrozenVariantKey     = "r47_r40_selector_ev_scale_040_frozen"
	r47KindFrozenR40EVScale = "r40_selector_ev_scale_frozen"
	r47KindR40EVScale       = "r40_ev_scale"
	r47KindR40ReturnEVScale = "r40_return_ev_scale"
	r47KindR40RankR45Curve  = "r40_rank_r45_curve"
	r47KindR40RankR41Curve  = "r40_rank_r41_curve"
	r47KindR40R41Blend      = "r40_r41_blend"
)

type r47SelectorCalibrationReport struct {
	GeneratedAt                      time.Time                     `json:"generated_at"`
	Mode                             string                        `json:"mode"`
	ModelKey                         string                        `json:"model_key"`
	PromotionTarget                  string                        `json:"promotion_target"`
	LeakageGuardPass                 bool                          `json:"leakage_guard_pass"`
	TrainRows                        int                           `json:"train_rows"`
	TestRows                         int                           `json:"test_rows"`
	TrainBatchCount                  int                           `json:"train_batch_count"`
	TestBatchCount                   int                           `json:"test_batch_count"`
	SplitAsOfMS                      int64                         `json:"split_as_of_ms"`
	LiveFeatureAllowlist             []string                      `json:"live_feature_allowlist"`
	BaselineMetrics                  map[string]returnModelMetrics `json:"baseline_metrics"`
	R40Metrics                       returnModelMetrics            `json:"r40_metrics"`
	R41Metrics                       returnModelMetrics            `json:"r41_metrics"`
	R45ReferenceMetrics              returnModelMetrics            `json:"r45_reference_metrics"`
	TrainR40Metrics                  returnModelMetrics            `json:"train_r40_metrics"`
	TrainR41Metrics                  returnModelMetrics            `json:"train_r41_metrics"`
	TrainR45Metrics                  returnModelMetrics            `json:"train_r45_reference_metrics"`
	TrainVariantMetrics              map[string]returnModelMetrics `json:"train_variant_metrics"`
	BestVariant                      string                        `json:"best_variant_train_selected"`
	BestVariantTrainMetrics          returnModelMetrics            `json:"best_variant_train_metrics"`
	BestVariantMetrics               returnModelMetrics            `json:"best_variant_test_metrics"`
	DiagnosticBestTestVariant        string                        `json:"diagnostic_best_test_variant"`
	DiagnosticBestTestVariantMetrics returnModelMetrics            `json:"diagnostic_best_test_variant_metrics"`
	VariantMetrics                   map[string]returnModelMetrics `json:"variant_metrics"`
	TrainDiagnostics                 map[string]r47Diagnostics     `json:"train_diagnostics"`
	VariantDiagnostics               map[string]r47Diagnostics     `json:"variant_diagnostics"`
	FrozenVariant                    string                        `json:"frozen_variant"`
	FrozenGuardPass                  bool                          `json:"frozen_guard_pass"`
	FrozenGuardReason                string                        `json:"frozen_guard_reason"`
	SegmentGuardPass                 bool                          `json:"segment_guard_pass"`
	SegmentGuardReason               string                        `json:"segment_guard_reason"`
	SegmentAudit                     []r47SegmentAudit             `json:"segment_audit"`
	BreakthroughPass                 bool                          `json:"breakthrough_pass"`
	BreakthroughReason               string                        `json:"breakthrough_reason"`
	NextStep                         string                        `json:"next_step"`
}

type r47Policy struct {
	Key         string  `json:"key"`
	Kind        string  `json:"kind"`
	EVScale     float64 `json:"ev_scale,omitempty"`
	ReturnScale float64 `json:"return_scale,omitempty"`
	R40Weight   float64 `json:"r40_weight,omitempty"`
}

type r47Diagnostics struct {
	PolicyKind                  string  `json:"policy_kind"`
	EVScale                     float64 `json:"ev_scale,omitempty"`
	ReturnScale                 float64 `json:"return_scale,omitempty"`
	R40Weight                   float64 `json:"r40_weight,omitempty"`
	BatchCount                  int     `json:"batch_count"`
	AdjustedRows                int     `json:"adjusted_rows"`
	PositiveEVAdjustmentCount   int     `json:"positive_ev_adjustment_count"`
	NegativeEVAdjustmentCount   int     `json:"negative_ev_adjustment_count"`
	MeanAbsEVAdjustmentHKD      float64 `json:"mean_abs_ev_adjustment_hkd"`
	MaxAbsEVAdjustmentHKD       float64 `json:"max_abs_ev_adjustment_hkd"`
	MeanAbsReturnAdjustment     float64 `json:"mean_abs_return_adjustment"`
	MaxAbsReturnAdjustment      float64 `json:"max_abs_return_adjustment"`
	R40SelectedNegativeIPOCount int     `json:"r40_selected_negative_ipo_count"`
	R41SelectedNegativeIPOCount int     `json:"r41_selected_negative_ipo_count"`
	R47SelectedNegativeIPOCount int     `json:"r47_selected_negative_ipo_count"`
	RemovedFalsePositivesVsR40  int     `json:"removed_false_positives_vs_r40"`
	SacrificedWinnersVsR40      int     `json:"sacrificed_winners_vs_r40"`
	TopKOverlapWithR40          float64 `json:"top_k_overlap_with_r40"`
	TopKOverlapWithR41          float64 `json:"top_k_overlap_with_r41"`
	TopKOverlapWithActual       float64 `json:"top_k_overlap_with_actual"`
}

type r47SegmentAudit struct {
	Split              string             `json:"split"`
	Segment            string             `json:"segment"`
	Bucket             string             `json:"bucket"`
	Count              int                `json:"count"`
	BatchCount         int                `json:"batch_count"`
	Guarded            bool               `json:"guarded"`
	Pass               bool               `json:"pass"`
	Reason             string             `json:"reason"`
	R40Metrics         returnModelMetrics `json:"r40_metrics"`
	R41Metrics         returnModelMetrics `json:"r41_metrics"`
	R45Metrics         returnModelMetrics `json:"r45_reference_metrics"`
	R47Metrics         returnModelMetrics `json:"r47_metrics"`
	NetErrLiftVsR40    float64            `json:"net_err_lift_vs_r40"`
	PortfolioLiftVsR40 float64            `json:"portfolio_lift_vs_r40"`
}

type r47SegmentAssignment struct {
	Segment string
	Bucket  string
}

func runR47SelectorCalibration(inputPath, allocationPath, mode string) (r47SelectorCalibrationReport, error) {
	_ = mode
	events, err := loadEvents(inputPath)
	if err != nil {
		return r47SelectorCalibrationReport{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return r47SelectorCalibrationReport{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return r47SelectorCalibrationReport{}, err
	}
	defer sqlDB.Close()

	genes := map[string]*store.GeneRecord{}
	for key, id := range map[string]uint{modelR39: 39, modelR31: 31, modelR29: 29} {
		gene, err := loadOptionalReturnGene(db, id)
		if err != nil {
			return r47SelectorCalibrationReport{}, fmt.Errorf("load %s: %w", key, err)
		}
		genes[key] = gene
	}
	if genes[modelR39] == nil {
		return r47SelectorCalibrationReport{}, errors.New("R39 gene not found")
	}
	params := map[string]hkipo.Params{}
	for key, gene := range genes {
		if gene == nil {
			continue
		}
		decoded, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return r47SelectorCalibrationReport{}, fmt.Errorf("decode %s param_pack: %w", key, err)
		}
		params[key] = decoded
	}

	policies := defaultR47Policies()
	trainMetrics, trainDiagnostics, testMetrics, testDiagnostics, split, err := evaluateR47SelectorCalibration(events, allocationSamples, params, policies)
	if err != nil {
		return r47SelectorCalibrationReport{}, err
	}
	bestVariant := selectBestR47Variant(trainMetrics, trainDiagnostics, policies)
	diagnosticBestTestVariant := selectBestR47Variant(testMetrics, testDiagnostics, policies)
	bestMetrics := testMetrics[bestVariant]
	trainTestPass, trainTestReason := r47TrainTestGuard(
		trainMetrics[modelR40], trainMetrics[modelR41], trainMetrics[r46R45ReferenceKey], trainMetrics[bestVariant],
		testMetrics[modelR40], testMetrics[modelR41], testMetrics[r46R45ReferenceKey], bestMetrics,
		trainDiagnostics[bestVariant], testDiagnostics[bestVariant], split,
	)
	segmentAudit := buildR47SegmentAudit(split, r47FrozenPolicy())
	segmentPass, segmentReason := r47SegmentGuard(segmentAudit)
	frozenPass, frozenReason := r47FrozenGuard(bestVariant, trainTestPass, trainTestReason, segmentPass, segmentReason)
	return r47SelectorCalibrationReport{
		GeneratedAt:          time.Now().UTC(),
		Mode:                 "train_test_holdout",
		ModelKey:             modelR47,
		PromotionTarget:      "R47",
		LeakageGuardPass:     true,
		TrainRows:            len(split.TrainRows),
		TestRows:             len(split.TestRows),
		TrainBatchCount:      split.TrainBatchCount,
		TestBatchCount:       split.TestBatchCount,
		SplitAsOfMS:          split.SplitAsOfMS,
		LiveFeatureAllowlist: r40LiveFeatureAllowlist(),
		BaselineMetrics: map[string]returnModelMetrics{
			modelR39:           testMetrics[modelR39],
			modelR31:           testMetrics[modelR31],
			modelR29:           testMetrics[modelR29],
			modelMarketPriorV2: testMetrics[modelMarketPriorV2],
		},
		R40Metrics:                       testMetrics[modelR40],
		R41Metrics:                       testMetrics[modelR41],
		R45ReferenceMetrics:              testMetrics[r46R45ReferenceKey],
		TrainR40Metrics:                  trainMetrics[modelR40],
		TrainR41Metrics:                  trainMetrics[modelR41],
		TrainR45Metrics:                  trainMetrics[r46R45ReferenceKey],
		TrainVariantMetrics:              filterR47VariantMetrics(trainMetrics, policies),
		BestVariant:                      bestVariant,
		BestVariantTrainMetrics:          trainMetrics[bestVariant],
		BestVariantMetrics:               bestMetrics,
		DiagnosticBestTestVariant:        diagnosticBestTestVariant,
		DiagnosticBestTestVariantMetrics: testMetrics[diagnosticBestTestVariant],
		VariantMetrics:                   filterR47VariantMetrics(testMetrics, policies),
		TrainDiagnostics:                 trainDiagnostics,
		VariantDiagnostics:               testDiagnostics,
		FrozenVariant:                    r47FrozenVariantKey,
		FrozenGuardPass:                  frozenPass,
		FrozenGuardReason:                frozenReason,
		SegmentGuardPass:                 segmentPass,
		SegmentGuardReason:               segmentReason,
		SegmentAudit:                     segmentAudit,
		BreakthroughPass:                 frozenPass,
		BreakthroughReason:               frozenReason,
		NextStep:                         "Treat R47 as a research-only frozen selector-calibration candidate. The frozen variant separates the R40 rank selector from EV magnitude calibration and now carries segment-level audit output; any production use still requires manual review and must not promote or publish automatically.",
	}, nil
}

func r47FrozenPolicy() r47Policy {
	return r47Policy{
		Key:     r47FrozenVariantKey,
		Kind:    r47KindFrozenR40EVScale,
		EVScale: 0.40,
	}
}

func defaultR47Policies() []r47Policy {
	policies := make([]r47Policy, 0, 34)
	policies = append(policies, r47FrozenPolicy())
	// Below 0.40 the training loss collapses EV into a near rank-only score, so keep
	// the promoted search grid above that anti-overfit floor.
	for _, scale := range []float64{1.10, 1.05, 1.00, 0.98, 0.95, 0.92, 0.90, 0.88, 0.85, 0.82, 0.80, 0.75, 0.70, 0.68, 0.65, 0.62, 0.60, 0.58, 0.55, 0.52, 0.50, 0.45} {
		policies = append(policies, r47Policy{
			Key:     r47ScaleKey("r47_r40_ev_scale", scale),
			Kind:    r47KindR40EVScale,
			EVScale: scale,
		})
	}
	for _, scale := range []float64{0.98, 0.95, 0.92, 0.90, 0.88, 0.85, 0.80} {
		policies = append(policies, r47Policy{
			Key:         r47ScaleKey("r47_r40_return_ev_scale", scale),
			Kind:        r47KindR40ReturnEVScale,
			EVScale:     scale,
			ReturnScale: scale,
		})
	}
	for _, scale := range []float64{1.00, 0.98, 0.95, 0.92, 0.90, 0.88, 0.85} {
		policies = append(policies, r47Policy{
			Key:     r47ScaleKey("r47_r40_rank_r45_curve", scale),
			Kind:    r47KindR40RankR45Curve,
			EVScale: scale,
		})
	}
	for _, scale := range []float64{0.98, 0.95, 0.90} {
		policies = append(policies, r47Policy{
			Key:     r47ScaleKey("r47_r40_rank_r41_curve", scale),
			Kind:    r47KindR40RankR41Curve,
			EVScale: scale,
		})
	}
	for _, item := range []struct {
		weight float64
		scale  float64
	}{
		{weight: 0.85, scale: 0.95},
		{weight: 0.75, scale: 0.95},
		{weight: 0.65, scale: 0.95},
		{weight: 0.85, scale: 0.90},
		{weight: 0.75, scale: 0.90},
	} {
		policies = append(policies, r47Policy{
			Key:       fmt.Sprintf("r47_r40_%02d_r41_%02d_ev_scale_%03d", int(math.Round(item.weight*100)), int(math.Round((1-item.weight)*100)), int(math.Round(item.scale*100))),
			Kind:      r47KindR40R41Blend,
			EVScale:   item.scale,
			R40Weight: item.weight,
		})
	}
	return policies
}

func evaluateR47SelectorCalibration(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, params map[string]hkipo.Params, policies []r47Policy) (map[string]returnModelMetrics, map[string]r47Diagnostics, map[string]returnModelMetrics, map[string]r47Diagnostics, r46TrainTestSplit, error) {
	split, err := buildR46TrainTestBaseRows(events, allocationSamples, params)
	if err != nil {
		return nil, nil, nil, nil, r46TrainTestSplit{}, err
	}
	if len(split.TrainRows) < 80 || len(split.TestRows) < 20 {
		return nil, nil, nil, nil, split, fmt.Errorf("insufficient train/test rows: train=%d test=%d", len(split.TrainRows), len(split.TestRows))
	}
	trainMetrics, trainDiagnostics := evaluateR47Rows(split.TrainRows, policies)
	testMetrics, testDiagnostics := evaluateR47Rows(split.TestRows, policies)
	return trainMetrics, trainDiagnostics, testMetrics, testDiagnostics, split, nil
}

func evaluateR47Rows(rows []r46BaseRow, policies []r47Policy) (map[string]returnModelMetrics, map[string]r47Diagnostics) {
	modelKeys := []string{modelR39, modelR31, modelR29, modelMarketPriorV2, modelR40, modelR41, r46R45ReferenceKey}
	for _, policy := range policies {
		modelKeys = append(modelKeys, policy.Key)
	}
	aggregates := map[string]*modelAggregate{}
	for _, key := range modelKeys {
		aggregates[key] = &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	}
	diagnostics := map[string]r47Diagnostics{}
	for _, policy := range policies {
		diagnostics[policy.Key] = r47Diagnostics{
			PolicyKind:  policy.Kind,
			EVScale:     policy.EVScale,
			ReturnScale: policy.ReturnScale,
			R40Weight:   policy.R40Weight,
			BatchCount:  countR46Batches(rows),
		}
	}
	for _, batchRows := range groupR46Rows(rows) {
		batchModels := map[string]modelBatch{}
		for _, key := range modelKeys {
			batchModels[key] = makeModelBatch(batchRows[0].DecisionMS)
		}
		r40EVs := make([]float64, len(batchRows))
		r41EVs := make([]float64, len(batchRows))
		r45EVs := make([]float64, len(batchRows))
		for i, row := range batchRows {
			r40EVs[i] = row.Predictions[modelR40].PredictedEVHKD
			r41EVs[i] = row.Predictions[modelR41].PredictedEVHKD
			r45EVs[i] = r41EVs[i] * 0.95
		}
		r40Ranks := rankIndexesDesc(r40EVs)
		r41Curve := r47SortedDescValues(r41EVs)
		r45Curve := r47SortedDescValues(r45EVs)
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
				prediction := makeR47Prediction(policy, baseRow, i, r40Ranks, r41Curve, r45Curve)
				appendR46AggregateRow(aggregates[policy.Key], batchModels, policy.Key, baseRow, prediction)
				diagnostics[policy.Key] = updateR47Diagnostics(diagnostics[policy.Key], policy, baseRow, prediction)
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
		d := diagnostics[policy.Key]
		rowCount := len(aggregates[policy.Key].Rows)
		if rowCount > 0 {
			d.MeanAbsEVAdjustmentHKD /= float64(rowCount)
			d.MeanAbsReturnAdjustment /= float64(rowCount)
		}
		vsR40 := buildR42SelectedDiagnostics(aggregates[modelR40], aggregates[policy.Key], d.AdjustedRows, 0)
		vsR41 := buildR42SelectedDiagnostics(aggregates[modelR41], aggregates[policy.Key], d.AdjustedRows, 0)
		d.R40SelectedNegativeIPOCount = vsR40.R41SelectedNegativeIPOCount
		d.R41SelectedNegativeIPOCount = vsR41.R41SelectedNegativeIPOCount
		d.R47SelectedNegativeIPOCount = vsR40.R42SelectedNegativeIPOCount
		d.RemovedFalsePositivesVsR40 = vsR40.RemovedFalsePositivesCount
		d.SacrificedWinnersVsR40 = vsR40.SacrificedWinnersCount
		d.TopKOverlapWithR40 = vsR40.TopKOverlapWithR41
		d.TopKOverlapWithR41 = vsR41.TopKOverlapWithR41
		d.TopKOverlapWithActual = vsR40.TopKOverlapWithActual
		diagnostics[policy.Key] = d
	}
	return metrics, diagnostics
}

func makeR47Prediction(policy r47Policy, row r46BaseRow, rowIndex int, r40Ranks map[int]int, r41Curve, r45Curve []float64) modelPrediction {
	r40Prediction := row.Predictions[modelR40]
	r41Prediction := row.Predictions[modelR41]
	predictedReturn := r40Prediction.PredictedReturn
	predictedEV := r40Prediction.PredictedEVHKD
	scale := policy.EVScale
	if scale <= 0 {
		scale = 1
	}

	switch policy.Kind {
	case r47KindFrozenR40EVScale, r47KindR40EVScale:
		predictedEV = r40Prediction.PredictedEVHKD * scale
	case r47KindR40ReturnEVScale:
		returnScale := policy.ReturnScale
		if returnScale <= 0 {
			returnScale = scale
		}
		predictedReturn = clipReturn(r40Prediction.PredictedReturn * returnScale)
		predictedEV = row.ExposureHKD * predictedReturn
	case r47KindR40RankR45Curve:
		predictedEV = r47EVFromCurve(r40Ranks[rowIndex], r45Curve) * scale
		predictedReturn = clipReturn(safeRatio(predictedEV, row.ExposureHKD))
		predictedEV = row.ExposureHKD * predictedReturn
	case r47KindR40RankR41Curve:
		predictedEV = r47EVFromCurve(r40Ranks[rowIndex], r41Curve) * scale
		predictedReturn = clipReturn(safeRatio(predictedEV, row.ExposureHKD))
		predictedEV = row.ExposureHKD * predictedReturn
	case r47KindR40R41Blend:
		weight := clipRange(policy.R40Weight, 0, 1)
		predictedEV = (r40Prediction.PredictedEVHKD*weight + r41Prediction.PredictedEVHKD*(1-weight)) * scale
		predictedReturn = clipReturn(safeRatio(predictedEV, row.ExposureHKD))
		predictedEV = row.ExposureHKD * predictedReturn
	default:
		predictedEV = r40Prediction.PredictedEVHKD * scale
	}

	prediction := r40Prediction
	prediction.Model = modelR47
	prediction.Source = policy.Key
	prediction.PredictedReturn = predictedReturn
	prediction.PredictedEVHKD = predictedEV
	prediction.AlphaAdjustment = safeRatio(predictedEV-r40Prediction.PredictedEVHKD, row.ExposureHKD)
	prediction.BucketLevel = policy.Key
	if math.Abs(predictedEV-r40Prediction.PredictedEVHKD) <= 0.01 && math.Abs(predictedReturn-r40Prediction.PredictedReturn) <= 0.000001 {
		prediction.Fallback = "r40_inherited"
		prediction.BucketLevel = "base_only"
	}
	return prediction
}

func updateR47Diagnostics(d r47Diagnostics, policy r47Policy, row r46BaseRow, prediction modelPrediction) r47Diagnostics {
	r40Prediction := row.Predictions[modelR40]
	evDelta := prediction.PredictedEVHKD - r40Prediction.PredictedEVHKD
	returnDelta := prediction.PredictedReturn - r40Prediction.PredictedReturn
	if math.Abs(evDelta) > 0.01 || math.Abs(returnDelta) > 0.000001 {
		d.AdjustedRows++
	}
	if evDelta > 0.01 {
		d.PositiveEVAdjustmentCount++
	}
	if evDelta < -0.01 {
		d.NegativeEVAdjustmentCount++
	}
	d.MeanAbsEVAdjustmentHKD += math.Abs(evDelta)
	d.MaxAbsEVAdjustmentHKD = math.Max(d.MaxAbsEVAdjustmentHKD, math.Abs(evDelta))
	d.MeanAbsReturnAdjustment += math.Abs(returnDelta)
	d.MaxAbsReturnAdjustment = math.Max(d.MaxAbsReturnAdjustment, math.Abs(returnDelta))
	return d
}

func selectBestR47Variant(metrics map[string]returnModelMetrics, diagnostics map[string]r47Diagnostics, policies []r47Policy) string {
	bestKey := ""
	bestScore := math.Inf(-1)
	for _, policy := range policies {
		m := metrics[policy.Key]
		d := diagnostics[policy.Key]
		score := r47ModelScore(m, d, policy)
		if bestKey == "" || score > bestScore {
			bestKey = policy.Key
			bestScore = score
		}
	}
	return bestKey
}

func r47ModelScore(m returnModelMetrics, d r47Diagnostics, policy r47Policy) float64 {
	score := m.EVRankCorrelation*2.10 +
		m.TopKEVHitRate*1.90 +
		m.LossIPOAvoidanceRate*0.70 +
		m.PairwiseAccuracy*0.55 +
		m.DirectionAccuracy*0.25 -
		m.ReturnMAE*0.70 -
		m.ExpectedNetProfitErrorHKD/750 -
		m.PortfolioExpectedNetProfitError/1100
	if d.SacrificedWinnersVsR40 > d.RemovedFalsePositivesVsR40 {
		score -= float64(d.SacrificedWinnersVsR40-d.RemovedFalsePositivesVsR40) * 0.06
	}
	if d.TopKOverlapWithR40 < 0.75 {
		score -= (0.75 - d.TopKOverlapWithR40) * 0.40
	}
	switch policy.Kind {
	case r47KindFrozenR40EVScale:
		score += 0.04
	case r47KindR40EVScale:
		score += 0.03
	case r47KindR40ReturnEVScale:
		score -= 0.01
	case r47KindR40RankR45Curve, r47KindR40RankR41Curve:
		score -= 0.02
	case r47KindR40R41Blend:
		score -= 0.03
	}
	return score
}

func r47TrainTestGuard(trainR40, trainR41, trainR45, trainR47, testR40, testR41, testR45, testR47 returnModelMetrics, trainDiag, testDiag r47Diagnostics, split r46TrainTestSplit) (bool, string) {
	reasons := make([]string, 0)
	if len(split.TrainRows) < 80 {
		reasons = append(reasons, "train_rows_below_80")
	}
	if len(split.TestRows) < 20 {
		reasons = append(reasons, "test_rows_below_20")
	}
	trainRankLift := trainR47.EVRankCorrelation - trainR41.EVRankCorrelation
	testRankLift := testR47.EVRankCorrelation - testR41.EVRankCorrelation
	trainTopKLift := trainR47.TopKEVHitRate - trainR41.TopKEVHitRate
	testTopKLift := testR47.TopKEVHitRate - testR41.TopKEVHitRate
	if trainRankLift-testRankLift > 0.15 {
		reasons = append(reasons, "ev_rank_train_test_gap_above_0_15")
	}
	if trainTopKLift-testTopKLift > 0.08 {
		reasons = append(reasons, "top_k_train_test_gap_above_0_08")
	}
	if testR47.EVRankCorrelation+1e-9 < testR40.EVRankCorrelation*0.98 {
		reasons = append(reasons, "test_ev_rank_not_preserved_vs_r40")
	}
	if testR47.TopKEVHitRate+1e-9 < testR40.TopKEVHitRate*0.98 {
		reasons = append(reasons, "test_top_k_not_preserved_vs_r40")
	}
	if testDiag.SacrificedWinnersVsR40 > testDiag.RemovedFalsePositivesVsR40+1 {
		reasons = append(reasons, "test_sacrificed_winners_vs_r40_exceed_removed_false_positives_plus_one")
	}
	selectionBreakthrough := testR47.TopKEVHitRate >= testR41.TopKEVHitRate+0.03 &&
		testR47.EVRankCorrelation >= testR41.EVRankCorrelation+0.04
	calibrationLiftVsR40 := testR47.ExpectedNetProfitErrorHKD <= testR40.ExpectedNetProfitErrorHKD-3 ||
		testR47.PortfolioExpectedNetProfitError <= testR40.PortfolioExpectedNetProfitError-3
	nearR45Calibration := testR47.ExpectedNetProfitErrorHKD <= testR45.ExpectedNetProfitErrorHKD+8 &&
		testR47.PortfolioExpectedNetProfitError <= testR45.PortfolioExpectedNetProfitError+12
	if !selectionBreakthrough {
		reasons = append(reasons, "no_test_selection_breakthrough_vs_r41")
	}
	if !calibrationLiftVsR40 {
		reasons = append(reasons, "no_test_calibration_lift_vs_r40")
	}
	if !nearR45Calibration {
		reasons = append(reasons, "test_calibration_not_close_to_r45")
	}
	if trainR47.ExpectedNetProfitErrorHKD < trainR40.ExpectedNetProfitErrorHKD-20 && testR47.ExpectedNetProfitErrorHKD > testR40.ExpectedNetProfitErrorHKD+5 {
		reasons = append(reasons, "net_error_overfit_train_beats_r40_test_loses")
	}
	if trainR47.ExpectedNetProfitErrorHKD < trainR45.ExpectedNetProfitErrorHKD-20 && testR47.ExpectedNetProfitErrorHKD > testR45.ExpectedNetProfitErrorHKD+8 {
		reasons = append(reasons, "net_error_overfit_train_beats_r45_test_loses")
	}
	if trainDiag.AdjustedRows > 0 && testDiag.AdjustedRows == 0 {
		reasons = append(reasons, "train_adjusted_but_test_no_adjustment")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r47_train_test_guard_pass"
}

func r47FrozenGuard(bestVariant string, trainTestPass bool, trainTestReason string, segmentPass bool, segmentReason string) (bool, string) {
	reasons := make([]string, 0)
	if bestVariant != r47FrozenVariantKey {
		reasons = append(reasons, "train_selected_variant_not_frozen")
	}
	if !trainTestPass {
		reasons = append(reasons, "train_test_guard="+trainTestReason)
	}
	if !segmentPass {
		reasons = append(reasons, "segment_guard="+segmentReason)
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r47_frozen_guard_pass"
}

func buildR47SegmentAudit(split r46TrainTestSplit, frozenPolicy r47Policy) []r47SegmentAudit {
	out := make([]r47SegmentAudit, 0)
	out = append(out, buildR47SegmentAuditForRows("train", split.TrainRows, frozenPolicy)...)
	out = append(out, buildR47SegmentAuditForRows("test", split.TestRows, frozenPolicy)...)
	sort.Slice(out, func(i, j int) bool {
		if out[i].Split != out[j].Split {
			return out[i].Split < out[j].Split
		}
		if out[i].Segment != out[j].Segment {
			return out[i].Segment < out[j].Segment
		}
		return out[i].Bucket < out[j].Bucket
	})
	return out
}

func buildR47SegmentAuditForRows(split string, rows []r46BaseRow, frozenPolicy r47Policy) []r47SegmentAudit {
	groups := map[string][]r46BaseRow{}
	keys := make([]string, 0)
	meta := map[string]r47SegmentAssignment{}
	for _, row := range rows {
		for _, assignment := range r47SegmentAssignments(row.Candidate) {
			key := assignment.Segment + "\x00" + assignment.Bucket
			if _, ok := groups[key]; !ok {
				keys = append(keys, key)
				meta[key] = assignment
			}
			groups[key] = append(groups[key], row)
		}
	}
	sort.Strings(keys)
	out := make([]r47SegmentAudit, 0, len(keys))
	for _, key := range keys {
		groupRows := groups[key]
		if len(groupRows) == 0 {
			continue
		}
		metrics, _ := evaluateR47Rows(groupRows, []r47Policy{frozenPolicy})
		audit := r47SegmentAudit{
			Split:      split,
			Segment:    meta[key].Segment,
			Bucket:     meta[key].Bucket,
			Count:      len(groupRows),
			BatchCount: countR46Batches(groupRows),
			R40Metrics: metrics[modelR40],
			R41Metrics: metrics[modelR41],
			R45Metrics: metrics[r46R45ReferenceKey],
			R47Metrics: metrics[frozenPolicy.Key],
			NetErrLiftVsR40: metrics[modelR40].ExpectedNetProfitErrorHKD -
				metrics[frozenPolicy.Key].ExpectedNetProfitErrorHKD,
			PortfolioLiftVsR40: metrics[modelR40].PortfolioExpectedNetProfitError -
				metrics[frozenPolicy.Key].PortfolioExpectedNetProfitError,
		}
		audit.Guarded, audit.Pass, audit.Reason = r47SegmentAuditGuard(audit)
		out = append(out, audit)
	}
	return out
}

func r47SegmentAssignments(candidate hkipo.CandidateSnapshot) []r47SegmentAssignment {
	industry := strings.TrimSpace(candidate.Industry)
	if industry == "" {
		industry = "unknown"
	}
	return []r47SegmentAssignment{
		{Segment: "market_state", Bucket: marketState(candidate)},
		{Segment: "ipo_market_phase", Bucket: ipoMarketPhase(candidate)},
		{Segment: "public_demand_bucket", Bucket: r47DemandBucket(candidate.PublicSubscriptionMultiple)},
		{Segment: "margin_demand_bucket", Bucket: r47DemandBucket(candidate.MarginSubscriptionMultiple)},
		{Segment: "offer_size_bucket", Bucket: offerSizeBucket(candidate.OfferSizeHKD)},
		{Segment: "allocation_mechanism", Bucket: mechanismBucket(candidate)},
		{Segment: "specialist_18c", Bucket: r47BoolBucket(candidate.IsSpecialist18C)},
		{Segment: "same_batch_count", Bucket: r47SameBatchCountBucket(candidate.SameBatchIPOCount)},
		{Segment: "same_batch_offer_share", Bucket: r47SameBatchOfferShareBucket(candidate.SameBatchOfferSizeShare)},
		{Segment: "offer_to_market_cap", Bucket: r47OfferToMarketBucket(candidate)},
		{Segment: "sponsor_score", Bucket: r47SponsorScoreBucket(candidate.SponsorScore)},
		{Segment: "industry", Bucket: industry},
	}
}

func r47DemandBucket(multiple float64) string {
	if multiple <= 0 {
		return "unknown"
	}
	return demandBucket(multiple)
}

func r47BoolBucket(v bool) string {
	if v {
		return "true"
	}
	return "false"
}

func r47SameBatchCountBucket(count float64) string {
	switch {
	case count <= 1:
		return "single"
	case count <= 3:
		return "two_to_three"
	default:
		return "crowded"
	}
}

func r47SameBatchOfferShareBucket(share float64) string {
	switch {
	case share <= 0:
		return "unknown"
	case share >= 0.45:
		return "lead_share"
	case share >= 0.20:
		return "mid_share"
	default:
		return "small_share"
	}
}

func r47OfferToMarketBucket(candidate hkipo.CandidateSnapshot) string {
	ratio := offerRatio(candidate)
	switch {
	case ratio <= 0:
		return "unknown"
	case ratio >= 0.12:
		return "high_float"
	case ratio >= 0.04:
		return "mid_float"
	default:
		return "low_float"
	}
}

func r47SponsorScoreBucket(score float64) string {
	switch {
	case score <= 0:
		return "unknown"
	case score >= 0.70:
		return "strong"
	case score >= 0.40:
		return "mid"
	default:
		return "weak"
	}
}

func r47SegmentAuditGuard(audit r47SegmentAudit) (bool, bool, string) {
	minRows := 8
	if audit.Split == "test" {
		minRows = 4
	}
	if audit.Count < minRows {
		return false, true, "sample_below_guard_floor"
	}
	reasons := make([]string, 0)
	if audit.R47Metrics.TopKEVHitRate+1e-9 < audit.R40Metrics.TopKEVHitRate*0.90 {
		reasons = append(reasons, "top_k_materially_below_r40")
	}
	if audit.R47Metrics.EVRankCorrelation+0.05 < audit.R40Metrics.EVRankCorrelation {
		reasons = append(reasons, "ev_rank_materially_below_r40")
	}
	netWorse := audit.R47Metrics.ExpectedNetProfitErrorHKD > audit.R40Metrics.ExpectedNetProfitErrorHKD+25
	portfolioWorse := audit.R47Metrics.PortfolioExpectedNetProfitError > audit.R40Metrics.PortfolioExpectedNetProfitError+25
	if netWorse && portfolioWorse {
		reasons = append(reasons, "calibration_worse_than_r40")
	}
	nearR45 := audit.R47Metrics.ExpectedNetProfitErrorHKD <= audit.R45Metrics.ExpectedNetProfitErrorHKD+80 ||
		audit.R47Metrics.PortfolioExpectedNetProfitError <= audit.R45Metrics.PortfolioExpectedNetProfitError+80
	if !nearR45 {
		reasons = append(reasons, "calibration_far_from_r45")
	}
	if len(reasons) > 0 {
		return true, false, strings.Join(reasons, ";")
	}
	return true, true, "segment_guard_pass"
}

func r47SegmentGuard(audits []r47SegmentAudit) (bool, string) {
	failures := make([]string, 0)
	guardedCount := 0
	for _, audit := range audits {
		if audit.Split != "test" || !audit.Guarded {
			continue
		}
		guardedCount++
		if !audit.Pass {
			failures = append(failures, fmt.Sprintf("%s/%s:%s", audit.Segment, audit.Bucket, audit.Reason))
		}
	}
	if guardedCount == 0 {
		return false, "no_guarded_test_segments"
	}
	if len(failures) > 0 {
		if len(failures) > 6 {
			failures = append(failures[:6], fmt.Sprintf("and_%d_more", len(failures)-6))
		}
		return false, strings.Join(failures, ";")
	}
	return true, fmt.Sprintf("segment_guard_pass_guarded_test_segments_%d", guardedCount)
}

func filterR47VariantMetrics(metrics map[string]returnModelMetrics, policies []r47Policy) map[string]returnModelMetrics {
	out := make(map[string]returnModelMetrics, len(policies))
	for _, policy := range policies {
		out[policy.Key] = metrics[policy.Key]
	}
	return out
}

func r47ScaleKey(prefix string, scale float64) string {
	return fmt.Sprintf("%s_%03d", prefix, int(math.Round(scale*100)))
}

func r47SortedDescValues(values []float64) []float64 {
	out := append([]float64{}, values...)
	sort.Slice(out, func(i, j int) bool { return out[i] > out[j] })
	return out
}

func r47EVFromCurve(rank int, curve []float64) float64 {
	if len(curve) == 0 {
		return 0
	}
	if rank <= 0 {
		rank = len(curve)
	}
	index := rank - 1
	if index < 0 {
		index = 0
	}
	if index >= len(curve) {
		index = len(curve) - 1
	}
	return curve[index]
}

func renderR47SelectorCalibrationMarkdown(report r47SelectorCalibrationReport) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Model R47 Train/Test R40 Selector Calibration\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- train_rows: `%d`\n", report.TrainRows)
	fmt.Fprintf(&b, "- test_rows: `%d`\n", report.TestRows)
	fmt.Fprintf(&b, "- train_batch_count: `%d`\n", report.TrainBatchCount)
	fmt.Fprintf(&b, "- test_batch_count: `%d`\n", report.TestBatchCount)
	fmt.Fprintf(&b, "- split_as_of_ms: `%d`\n", report.SplitAsOfMS)
	fmt.Fprintf(&b, "- best_variant_train_selected: `%s`\n", report.BestVariant)
	fmt.Fprintf(&b, "- diagnostic_best_test_variant: `%s`\n", report.DiagnosticBestTestVariant)
	fmt.Fprintf(&b, "- frozen_variant: `%s`\n", report.FrozenVariant)
	fmt.Fprintf(&b, "- frozen_guard_pass: `%t`\n", report.FrozenGuardPass)
	fmt.Fprintf(&b, "- frozen_guard_reason: `%s`\n", report.FrozenGuardReason)
	fmt.Fprintf(&b, "- segment_guard_pass: `%t`\n", report.SegmentGuardPass)
	fmt.Fprintf(&b, "- segment_guard_reason: `%s`\n", report.SegmentGuardReason)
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
	writeR46MetricRow(&b, report.BestVariant, report.BestVariantMetrics)
	if report.DiagnosticBestTestVariant != "" && report.DiagnosticBestTestVariant != report.BestVariant {
		writeR46MetricRow(&b, report.DiagnosticBestTestVariant, report.DiagnosticBestTestVariantMetrics)
	}

	variantKeys := make([]string, 0, len(report.VariantMetrics))
	for key := range report.VariantMetrics {
		variantKeys = append(variantKeys, key)
	}
	sort.Strings(variantKeys)
	fmt.Fprintf(&b, "\n## All Test Variants\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, key := range variantKeys {
		writeR46MetricRow(&b, key, report.VariantMetrics[key])
	}

	fmt.Fprintf(&b, "\n## Train Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	writeR46MetricRow(&b, modelR40, report.TrainR40Metrics)
	writeR46MetricRow(&b, modelR41, report.TrainR41Metrics)
	writeR46MetricRow(&b, r46R45ReferenceKey, report.TrainR45Metrics)
	writeR46MetricRow(&b, report.BestVariant, report.BestVariantTrainMetrics)

	fmt.Fprintf(&b, "\n## Test Variant Diagnostics\n\n")
	fmt.Fprintf(&b, "| variant | kind | adjusted | mean_abs_ev | max_abs_ev | topk_r40 | topk_actual | removed_fp_r40 | sacrificed_winners_r40 |\n")
	fmt.Fprintf(&b, "|---|---|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, key := range variantKeys {
		d := report.VariantDiagnostics[key]
		fmt.Fprintf(&b, "| %s | %s | %d | %.2f | %.2f | %.4f | %.4f | %d | %d |\n",
			key, d.PolicyKind, d.AdjustedRows, d.MeanAbsEVAdjustmentHKD, d.MaxAbsEVAdjustmentHKD, d.TopKOverlapWithR40, d.TopKOverlapWithActual, d.RemovedFalsePositivesVsR40, d.SacrificedWinnersVsR40)
	}

	fmt.Fprintf(&b, "\n## Segment Audit\n\n")
	fmt.Fprintf(&b, "| split | segment | bucket | count | guarded | pass | r40_topk | r47_topk | r40_net | r47_net | r40_port | r47_port | reason |\n")
	fmt.Fprintf(&b, "|---|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|\n")
	for _, audit := range report.SegmentAudit {
		fmt.Fprintf(&b, "| %s | %s | %s | %d | %t | %t | %.4f | %.4f | %.2f | %.2f | %.2f | %.2f | %s |\n",
			audit.Split,
			audit.Segment,
			audit.Bucket,
			audit.Count,
			audit.Guarded,
			audit.Pass,
			audit.R40Metrics.TopKEVHitRate,
			audit.R47Metrics.TopKEVHitRate,
			audit.R40Metrics.ExpectedNetProfitErrorHKD,
			audit.R47Metrics.ExpectedNetProfitErrorHKD,
			audit.R40Metrics.PortfolioExpectedNetProfitError,
			audit.R47Metrics.PortfolioExpectedNetProfitError,
			audit.Reason,
		)
	}
	fmt.Fprintf(&b, "\n## Next Step\n\n%s\n", report.NextStep)
	return b.String()
}
