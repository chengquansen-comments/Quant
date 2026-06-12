package hkipo

import (
	"fmt"
	"math"
	"sort"
	"strings"
	"time"

	"quantsaas/internal/quant"
)

const (
	AllocationEvaluationModelRuleOnly           = "rule_only"
	AllocationEvaluationModelBucketEmpirical    = "bucket_empirical"
	AllocationEvaluationModelWeightedHistory    = "weighted_ladder_history"
	AllocationEvaluationModelSelectorManaged    = "selector_managed_production"
	AllocationEvaluationModelWeightedV2         = "weighted_ladder_history_v2"
	AllocationEvaluationModelWeightedV3         = "weighted_ladder_history_v3"
	AllocationEvaluationModelResidualSurface    = "residual_surface_challenger"
	AllocationEvaluationModelResidualProduction = "residual_surface_production"
	AllocationEvaluationModelExposureRouter     = "allocation_exposure_router"
	AllocationEvaluationModelBCurveExpert       = "allocation_b_curve_expert"
	AllocationEvaluationModelLotInterval        = "allocation_lot_interval_model_v0"
	AllocationEvaluationModelHighCapitalV14     = "allocation_high_capital_structural_router_v14"
	AllocationModelVersionHighCapitalV14        = "HKIPO_ALLOCATION_HIGH_CAPITAL_STRUCTURAL_ROUTER_V14"

	AllocationProductionGuardRuleTolerance  = 1.01
	AllocationProductionGuardOldWeightedMax = 0.95

	allocationResidualSurfaceMinNeighbors    = 30
	allocationResidualSurfaceTargetNeighbors = 80.0
	allocationResidualSurfaceClip            = 1.5
	allocationBCurveExpertMinNeighbors       = 12
	allocationBCurveExpertTargetNeighbors    = 8.0
	allocationBCurveExpertClip               = 3.0
)

type AllocationCalibrationEvaluationReport struct {
	TotalRows                                         int                                                          `json:"total_rows"`
	EvaluatedRows                                     int                                                          `json:"evaluated_rows"`
	SkippedRows                                       int                                                          `json:"skipped_rows"`
	Mode                                              string                                                       `json:"mode,omitempty"`
	TrainStockCount                                   int                                                          `json:"train_stock_count,omitempty"`
	TestStockCount                                    int                                                          `json:"test_stock_count,omitempty"`
	TrainRowCount                                     int                                                          `json:"train_row_count,omitempty"`
	TestRowCount                                      int                                                          `json:"test_row_count,omitempty"`
	WalkForwardStartDate                              string                                                       `json:"walk_forward_start_date,omitempty"`
	WalkForwardEndDate                                string                                                       `json:"walk_forward_end_date,omitempty"`
	WalkForwardEnabled                                bool                                                         `json:"walk_forward_enabled"`
	LeakageGuardEnabled                               bool                                                         `json:"leakage_guard_enabled"`
	GroupedByStockCode                                bool                                                         `json:"grouped_by_stock_code"`
	BucketSelectorEnabled                             bool                                                         `json:"bucket_selector_enabled"`
	RollingDemandBucketEnabled                        bool                                                         `json:"rolling_demand_bucket_enabled"`
	OneLotSubmodelEnabled                             bool                                                         `json:"one_lot_submodel_enabled"`
	ProfitErrorDay1ReturnRows                         int                                                          `json:"profit_error_day1_return_rows"`
	ProfitErrorFallbackRows                           int                                                          `json:"profit_error_fallback_rows"`
	ProfitErrorUsesDay1Return                         bool                                                         `json:"profit_error_uses_day1_return"`
	BestModel                                         string                                                       `json:"best_model"`
	BestModelByProfitError                            string                                                       `json:"best_model_by_profit_error,omitempty"`
	BestModelByClippedMAPE20                          string                                                       `json:"best_model_by_clipped_mape_20,omitempty"`
	BestClippedMAPE                                   float64                                                      `json:"best_clipped_mape"`
	BestAmountWeightedAbsError                        float64                                                      `json:"best_amount_weighted_abs_error,omitempty"`
	BestProfitErrorHKD                                float64                                                      `json:"best_profit_error_hkd"`
	BestMAE                                           float64                                                      `json:"best_mae"`
	BestVsRuleImprovementPct                          float64                                                      `json:"best_vs_rule_improvement_pct"`
	BestVsProdImprovementPct                          float64                                                      `json:"best_vs_prod_improvement_pct"`
	BestVsRuleMAEImprovementPct                       float64                                                      `json:"best_vs_rule_mae_improvement_pct,omitempty"`
	BestVsProdMAEImprovementPct                       float64                                                      `json:"best_vs_prod_mae_improvement_pct,omitempty"`
	ProductionModel                                   string                                                       `json:"production_model"`
	ExternalModelName                                 string                                                       `json:"external_model_name,omitempty"`
	ActualProductionModel                             string                                                       `json:"actual_production_model,omitempty"`
	SelectorEnabled                                   bool                                                         `json:"selector_enabled"`
	SelectorPolicyVersion                             string                                                       `json:"selector_policy_version,omitempty"`
	ProductionGuardFailFastEnabled                    bool                                                         `json:"production_guard_fail_fast_enabled"`
	RecommendedCICommand                              string                                                       `json:"recommended_ci_command,omitempty"`
	RuleOnlyMetrics                                   AllocationCalibrationEvaluationMetrics                       `json:"rule_only_metrics"`
	ProductionModelMetrics                            AllocationCalibrationEvaluationMetrics                       `json:"production_model_metrics"`
	ProductionVsRuleImprovementPct                    float64                                                      `json:"production_vs_rule_improvement_pct,omitempty"`
	SelectorManagedProductionMetrics                  AllocationCalibrationEvaluationMetrics                       `json:"selector_managed_production_metrics"`
	SelectorVsRuleImprovementPct                      float64                                                      `json:"selector_vs_rule_improvement_pct,omitempty"`
	ResidualSurfaceProductionMetrics                  AllocationCalibrationEvaluationMetrics                       `json:"residual_surface_production_metrics"`
	ResidualSurfaceProductionActiveCount              int                                                          `json:"residual_surface_production_active_count,omitempty"`
	ResidualSurfaceProductionFallbackSelectorCount    int                                                          `json:"residual_surface_production_fallback_selector_count,omitempty"`
	ResidualSurfaceProductionFallbackRuleCount        int                                                          `json:"residual_surface_production_fallback_rule_count,omitempty"`
	ResidualSurfaceProductionActivePct                float64                                                      `json:"residual_surface_production_active_pct,omitempty"`
	ResidualSurfaceProductionVsSelectorImprovementPct float64                                                      `json:"residual_surface_production_vs_selector_improvement_pct,omitempty"`
	ResidualSurfaceProductionVsRuleImprovementPct     float64                                                      `json:"residual_surface_production_vs_rule_improvement_pct,omitempty"`
	ProductionGuardPass                               bool                                                         `json:"production_guard_pass"`
	ProductionGuardReason                             string                                                       `json:"production_guard_reason,omitempty"`
	SelectorSelectedRuleOnlyCount                     int                                                          `json:"selector_selected_rule_only_count,omitempty"`
	SelectorSelectedHistoryCount                      int                                                          `json:"selector_selected_history_count,omitempty"`
	SelectorSelectedEmpiricalCount                    int                                                          `json:"selector_selected_empirical_count,omitempty"`
	SelectorSelectedV2Count                           int                                                          `json:"selector_selected_v2_count,omitempty"`
	SelectorSelectedV3Count                           int                                                          `json:"selector_selected_v3_count,omitempty"`
	SelectorRuleOnlyPct                               float64                                                      `json:"selector_rule_only_pct,omitempty"`
	SelectorHistoryLikePct                            float64                                                      `json:"selector_history_like_pct,omitempty"`
	SelectorTotalRows                                 int                                                          `json:"selector_total_rows,omitempty"`
	ResidualSurfaceChallengerMetrics                  AllocationCalibrationEvaluationMetrics                       `json:"residual_surface_challenger_metrics"`
	ResidualVsRuleImprovementPct                      float64                                                      `json:"residual_vs_rule_improvement_pct,omitempty"`
	ResidualVsSelectorImprovementPct                  float64                                                      `json:"residual_vs_selector_improvement_pct,omitempty"`
	ResidualSurfaceActiveCount                        int                                                          `json:"residual_surface_active_count,omitempty"`
	ResidualSurfaceFallbackCount                      int                                                          `json:"residual_surface_fallback_count,omitempty"`
	ResidualSurfaceActivePct                          float64                                                      `json:"residual_surface_active_pct,omitempty"`
	ResidualSurfaceAvgNeighbors                       float64                                                      `json:"residual_surface_avg_neighbors,omitempty"`
	ResidualSurfaceAvgEffectiveNeighbors              float64                                                      `json:"residual_surface_avg_effective_neighbors,omitempty"`
	ResidualSurfaceAvgShrink                          float64                                                      `json:"residual_surface_avg_shrink,omitempty"`
	ResidualSurfaceAvgResidual                        float64                                                      `json:"residual_surface_avg_residual,omitempty"`
	ResidualSurfaceClippedCount                       int                                                          `json:"residual_surface_clipped_count,omitempty"`
	ResidualSurfaceFallbackReason                     string                                                       `json:"residual_surface_fallback_reason,omitempty"`
	ResidualSurfacePromotionCandidate                 bool                                                         `json:"residual_surface_promotion_candidate"`
	ResidualSurfacePromotionReason                    string                                                       `json:"residual_surface_promotion_reason,omitempty"`
	ResidualSurfacePromotionGuardPass                 bool                                                         `json:"residual_surface_promotion_guard_pass"`
	ResidualSurfacePromotionGuardReason               string                                                       `json:"residual_surface_promotion_guard_reason,omitempty"`
	ResidualSurfaceSegmentWinRateVsSelector           float64                                                      `json:"residual_surface_segment_win_rate_vs_selector,omitempty"`
	ResidualSurfaceSegmentWinRateVsRule               float64                                                      `json:"residual_surface_segment_win_rate_vs_rule,omitempty"`
	ResidualSurfaceBadSegmentCount                    int                                                          `json:"residual_surface_bad_segment_count,omitempty"`
	ResidualSurfaceHighClipSegmentCount               int                                                          `json:"residual_surface_high_clip_segment_count,omitempty"`
	ResidualSurfaceSegmentDiagnostics                 []ResidualSurfaceSegmentDiagnostic                           `json:"residual_surface_segment_diagnostics,omitempty"`
	ResidualSurfaceTopBadSegments                     []ResidualSurfaceSegmentDiagnostic                           `json:"residual_surface_top_bad_segments,omitempty"`
	ResidualSurfaceClipDiagnostics                    ResidualSurfaceClipDiagnostics                               `json:"residual_surface_clip_diagnostics,omitempty"`
	ProductionModelStillBest                          bool                                                         `json:"production_model_still_best"`
	BucketTuningRecommendations                       []AllocationCalibrationBucketTuningRecommendation            `json:"bucket_tuning_recommendations,omitempty"`
	BucketTuningPromoteCandidates                     []AllocationCalibrationBucketTuningRecommendation            `json:"bucket_tuning_promote_candidates,omitempty"`
	Models                                            map[string]AllocationCalibrationEvaluationMetrics            `json:"models"`
	Segments                                          map[string]map[string]AllocationCalibrationSegmentStats      `json:"segments,omitempty"`
	PerPeriodMetrics                                  map[string]map[string]AllocationCalibrationEvaluationMetrics `json:"per_period_metrics,omitempty"`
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

type ResidualSurfaceSegmentDiagnostic struct {
	Dimension                        string  `json:"dimension,omitempty"`
	Segment                          string  `json:"segment,omitempty"`
	GroupKey                         string  `json:"group_key"`
	RowCount                         int     `json:"row_count"`
	ResidualProfitErrorHKD           float64 `json:"residual_profit_error_hkd"`
	SelectorProfitErrorHKD           float64 `json:"selector_profit_error_hkd"`
	RuleOnlyProfitErrorHKD           float64 `json:"rule_only_profit_error_hkd"`
	ResidualRegretHKD                float64 `json:"residual_regret_hkd,omitempty"`
	ResidualVsSelectorImprovementPct float64 `json:"residual_vs_selector_improvement_pct"`
	ResidualVsRuleImprovementPct     float64 `json:"residual_vs_rule_improvement_pct"`
	ResidualClippedCount             int     `json:"residual_clipped_count,omitempty"`
	ResidualClippedPct               float64 `json:"residual_clipped_pct,omitempty"`
	ResidualFallbackCount            int     `json:"residual_fallback_count,omitempty"`
	ResidualFallbackPct              float64 `json:"residual_fallback_pct,omitempty"`
	ResidualAvgNeighbors             float64 `json:"residual_avg_neighbors,omitempty"`
	ResidualAvgShrink                float64 `json:"residual_avg_shrink,omitempty"`
}

type ResidualSurfaceClipDiagnostics struct {
	ResidualClipCount                     int     `json:"residual_clip_count,omitempty"`
	ResidualClipPct                       float64 `json:"residual_clip_pct,omitempty"`
	ClippedRowsProfitErrorHKD             float64 `json:"clipped_rows_profit_error_hkd,omitempty"`
	UnclippedRowsProfitErrorHKD           float64 `json:"unclipped_rows_profit_error_hkd,omitempty"`
	ClippedRowsSelectorProfitErrorHKD     float64 `json:"clipped_rows_selector_profit_error_hkd,omitempty"`
	UnclippedRowsSelectorProfitErrorHKD   float64 `json:"unclipped_rows_selector_profit_error_hkd,omitempty"`
	ClippedRowsVsSelectorImprovementPct   float64 `json:"clipped_rows_vs_selector_improvement_pct,omitempty"`
	UnclippedRowsVsSelectorImprovementPct float64 `json:"unclipped_rows_vs_selector_improvement_pct,omitempty"`
	ClipDrivenGainRisk                    bool    `json:"clip_driven_gain_risk,omitempty"`
	Conclusion                            string  `json:"conclusion,omitempty"`
}

type allocationEvaluationPrediction struct {
	Model                             string
	Rate                              float64
	Source                            string
	SampleCount                       int
	SelectedModel                     string
	ResidualSurfaceActive             bool
	ResidualSurfaceNeighbors          int
	ResidualSurfaceEffectiveNeighbors float64
	ResidualSurfaceShrink             float64
	ResidualSurfaceAvgResidual        float64
	ResidualSurfaceClipped            bool
	ResidualSurfaceFallback           string
}

type allocationEvaluationRowContext struct {
	Input    AllocationInput
	Provider StaticAllocationCalibrationProvider
	RuleRate float64
	Selector AllocationCalibrationResult
	Residual allocationResidualSurfaceEstimate
}

type residualSurfaceDiagnosticAccumulator struct {
	dimension             string
	segment               string
	rowCount              int
	residualProfitSum     float64
	selectorProfitSum     float64
	ruleProfitSum         float64
	residualActiveCount   int
	residualClipCount     int
	residualFallbackCount int
	residualNeighborsSum  float64
	residualShrinkSum     float64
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

func EvaluateAllocationModelReport(results []AllocationLadderResult, returns []AllocationEvaluationReturnSample) CalibrationReport {
	report := EvaluateAllocationCalibrationWithReturns(results, returns)
	production := report.ProductionModelMetrics
	ruleOnly := report.RuleOnlyMetrics
	modelKind := report.ActualProductionModel
	if strings.TrimSpace(modelKind) == "" {
		modelKind = report.ProductionModel
	}
	if strings.TrimSpace(modelKind) == "" {
		modelKind = AllocationEvaluationModelHighCapitalV14
	}
	return CalibrationReport{
		ModelKind:                   modelKind,
		SampleCount:                 report.EvaluatedRows,
		TrainCount:                  report.TrainRowCount,
		TestCount:                   report.TestRowCount,
		AllocationRMSE:              production.RMSE,
		AllocationMAE:               production.MAE,
		AllocationClippedMAPE20:     production.ClippedMAPE20,
		AllocationAmountWeightedAbs: production.AmountWeightedAbsError,
		AllocationExposureErrorHKD:  production.AllocationProfitExposureErrorHKD,
		AllocationWorstDecileError:  production.WorstDecileError,
		AllocationBaselineRMSE:      ruleOnly.RMSE,
		AllocationVsRuleImprovePct:  report.ProductionVsRuleImprovementPct,
		AllocationCalibratedCount:   production.CalibratedCount,
		AllocationRuleFallbackCount: production.RuleFallbackCount,
		AllocationProductionModel:   modelKind,
		AllocationEvaluatedRows:     report.EvaluatedRows,
	}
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
	residualSegmentDiagnostics := map[string]*residualSurfaceDiagnosticAccumulator{}
	residualClipDiagnostics := map[string]*residualSurfaceDiagnosticAccumulator{}
	stockCodes := map[string]struct{}{}
	report := AllocationCalibrationEvaluationReport{
		TotalRows:                  len(results),
		Mode:                       mode,
		ExternalModelName:          AllocationEvaluationModelWeightedHistory,
		ActualProductionModel:      AllocationEvaluationModelHighCapitalV14,
		SelectorEnabled:            true,
		SelectorPolicyVersion:      AllocationSelectorPolicyVersion,
		RecommendedCICommand:       "go run ./tools/hkipo/evaluate_allocation_calibration --mode walk_forward --fail-on-guard",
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
		rowContext := newAllocationEvaluationRowContext(input, historyProvider)
		predictions := []allocationEvaluationPrediction{
			allocationEvaluationRuleOnlyFromContext(rowContext),
			allocationEvaluationBucketEmpirical(input, historyProvider),
			allocationEvaluationWeightedHistory(input, historyProvider),
			allocationEvaluationSelectorManagedProductionFromContext(rowContext),
			allocationEvaluationResidualSurfaceProductionFromContext(rowContext),
			allocationEvaluationResidualSurfaceChallengerFromContext(rowContext),
			allocationEvaluationExposureRouterFromContext(rowContext),
			allocationEvaluationBCurveExpertFromContext(rowContext),
			allocationEvaluationHighCapitalV14FromContext(rowContext),
			allocationEvaluationWeightedHistoryV2(input, historyProvider),
			allocationEvaluationWeightedHistoryV3(input, historyProvider),
		}
		predictionByModel := allocationEvaluationPredictionsByModel(predictions)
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
		addResidualSurfaceRowDiagnostics(residualSegmentDiagnostics, residualClipDiagnostics, predictionByModel, input, bucket, actual, result, day1Return, hasDay1Return)
		period := allocationEvaluationPeriod(result.ListingDate)
		for _, prediction := range predictions {
			if prediction.Model == AllocationEvaluationModelSelectorManaged {
				report.addSelectorManagedSelection(prediction.SelectedModel)
			}
			if prediction.Model == AllocationEvaluationModelResidualSurface {
				report.addResidualSurfacePrediction(prediction)
			}
			if prediction.Model == AllocationEvaluationModelResidualProduction {
				report.addResidualSurfaceProductionPrediction(prediction)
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
	report.applyResidualSurfaceSegmentDiagnostics(residualSegmentDiagnostics)
	report.applyResidualSurfaceClipDiagnostics(residualClipDiagnostics)
	report.applyBestModelSummary()
	report.applySelectorDistributionSummary()
	report.applyResidualSurfaceSummary()
	report.applyResidualSurfacePromotionGuard()
	report.applyProductionGuard()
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
	b.WriteString(fmt.Sprintf("- external_model_name: %s\n", report.ExternalModelName))
	b.WriteString(fmt.Sprintf("- actual_production_model: %s\n", report.ActualProductionModel))
	b.WriteString(fmt.Sprintf("- selector_enabled: %t\n", report.SelectorEnabled))
	b.WriteString(fmt.Sprintf("- selector_policy_version: %s\n", report.SelectorPolicyVersion))
	b.WriteString(fmt.Sprintf("- production_guard_fail_fast_enabled: %t\n", report.ProductionGuardFailFastEnabled))
	b.WriteString(fmt.Sprintf("- recommended_ci_command: %s\n", report.RecommendedCICommand))
	b.WriteString(fmt.Sprintf("- production_guard_pass: %t\n", report.ProductionGuardPass))
	b.WriteString(fmt.Sprintf("- production_guard_reason: %s\n", report.ProductionGuardReason))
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
	b.WriteString(fmt.Sprintf("- selector_rule_only_pct: %.2f%%\n", report.SelectorRuleOnlyPct*100))
	b.WriteString(fmt.Sprintf("- selector_history_like_pct: %.2f%%\n", report.SelectorHistoryLikePct*100))
	b.WriteString(fmt.Sprintf("- selector_total_rows: %d\n", report.SelectorTotalRows))
	b.WriteString("- selector_policy_note: selector 大量选择 rule_only 是保守生产策略结果，不代表 selector 未生效。\n")
	b.WriteString(fmt.Sprintf("- residual_vs_rule_improvement_pct: %.2f%%\n", report.ResidualVsRuleImprovementPct))
	b.WriteString(fmt.Sprintf("- residual_vs_selector_improvement_pct: %.2f%%\n", report.ResidualVsSelectorImprovementPct))
	b.WriteString(fmt.Sprintf("- residual_surface_active_count: %d\n", report.ResidualSurfaceActiveCount))
	b.WriteString(fmt.Sprintf("- residual_surface_fallback_count: %d\n", report.ResidualSurfaceFallbackCount))
	b.WriteString(fmt.Sprintf("- residual_surface_active_pct: %.2f%%\n", report.ResidualSurfaceActivePct*100))
	b.WriteString(fmt.Sprintf("- residual_surface_avg_neighbors: %.2f\n", report.ResidualSurfaceAvgNeighbors))
	b.WriteString(fmt.Sprintf("- residual_surface_avg_effective_neighbors: %.2f\n", report.ResidualSurfaceAvgEffectiveNeighbors))
	b.WriteString(fmt.Sprintf("- residual_surface_avg_shrink: %.4f\n", report.ResidualSurfaceAvgShrink))
	b.WriteString(fmt.Sprintf("- residual_surface_avg_residual: %.6f\n", report.ResidualSurfaceAvgResidual))
	b.WriteString(fmt.Sprintf("- residual_surface_clipped_count: %d\n", report.ResidualSurfaceClippedCount))
	b.WriteString(fmt.Sprintf("- residual_surface_fallback_reason: %s\n", report.ResidualSurfaceFallbackReason))
	b.WriteString(fmt.Sprintf("- residual_surface_promotion_candidate: %t\n", report.ResidualSurfacePromotionCandidate))
	b.WriteString(fmt.Sprintf("- residual_surface_promotion_reason: %s\n", report.ResidualSurfacePromotionReason))
	b.WriteString(fmt.Sprintf("- residual_surface_promotion_guard_pass: %t\n", report.ResidualSurfacePromotionGuardPass))
	b.WriteString(fmt.Sprintf("- residual_surface_promotion_guard_reason: %s\n", report.ResidualSurfacePromotionGuardReason))
	b.WriteString(fmt.Sprintf("- residual_surface_segment_win_rate_vs_selector: %.2f%%\n", report.ResidualSurfaceSegmentWinRateVsSelector*100))
	b.WriteString(fmt.Sprintf("- residual_surface_segment_win_rate_vs_rule: %.2f%%\n", report.ResidualSurfaceSegmentWinRateVsRule*100))
	b.WriteString(fmt.Sprintf("- residual_surface_bad_segment_count: %d\n", report.ResidualSurfaceBadSegmentCount))
	b.WriteString(fmt.Sprintf("- residual_surface_high_clip_segment_count: %d\n", report.ResidualSurfaceHighClipSegmentCount))
	b.WriteString(fmt.Sprintf("- residual_surface_production_active_count: %d\n", report.ResidualSurfaceProductionActiveCount))
	b.WriteString(fmt.Sprintf("- residual_surface_production_fallback_selector_count: %d\n", report.ResidualSurfaceProductionFallbackSelectorCount))
	b.WriteString(fmt.Sprintf("- residual_surface_production_fallback_rule_count: %d\n", report.ResidualSurfaceProductionFallbackRuleCount))
	b.WriteString(fmt.Sprintf("- residual_surface_production_active_pct: %.2f%%\n", report.ResidualSurfaceProductionActivePct*100))
	b.WriteString(fmt.Sprintf("- residual_surface_production_vs_selector_improvement_pct: %.2f%%\n", report.ResidualSurfaceProductionVsSelectorImprovementPct))
	b.WriteString(fmt.Sprintf("- residual_surface_production_vs_rule_improvement_pct: %.2f%%\n", report.ResidualSurfaceProductionVsRuleImprovementPct))
	b.WriteString(fmt.Sprintf("- primary_metric: amount_weighted_abs_error\n"))
	b.WriteString(fmt.Sprintf("- secondary_metric: profit_error_hkd\n"))
	b.WriteString(fmt.Sprintf("- primary_metric_definition: sum(abs(predicted_allocation_rate - actual_allocation_rate) * application_amount_hkd) / sum(application_amount_hkd)\n"))
	b.WriteString(fmt.Sprintf("- profit_error_definition: abs(predicted_allocation_rate - actual_allocation_rate) * application_amount_hkd * abs(actual_day1_return_pct)\n"))
	b.WriteString(fmt.Sprintf("- profit_error_hkd_alias: allocation_profit_exposure_error_hkd when day1 return is unavailable\n"))
	b.WriteString(fmt.Sprintf("- profit_error_day1_return_rows: %d\n", report.ProfitErrorDay1ReturnRows))
	b.WriteString(fmt.Sprintf("- profit_error_fallback_rows: %d\n", report.ProfitErrorFallbackRows))
	b.WriteString(fmt.Sprintf("- clipped_mape_denominator_floor: %.8f\n", allocationEvaluationMAPEDenominatorFloor))
	b.WriteString(fmt.Sprintf("- clipped_mape_row_cap: %.2f\n", allocationEvaluationMAPEClip))
	b.WriteString(fmt.Sprintf("- best_clipped_mape: %.6f\n", report.BestClippedMAPE))
	b.WriteString(fmt.Sprintf("- best_amount_weighted_abs_error: %.8f\n", report.BestAmountWeightedAbsError))
	b.WriteString(fmt.Sprintf("- best_profit_error_hkd: %.2f\n", report.BestProfitErrorHKD))
	b.WriteString(fmt.Sprintf("- best_vs_rule_improvement_pct: %.2f%%\n", report.BestVsRuleImprovementPct))
	b.WriteString(fmt.Sprintf("- best_vs_prod_improvement_pct: %.2f%%\n", report.BestVsProdImprovementPct))
	b.WriteString("\n## Model Metrics\n\n")
	writeEvaluationMetricsTable(&b, report.Models)
	writeResidualSurfaceSection(&b, report)
	writeResidualSurfacePromotionGuardSection(&b, report)
	writeResidualSurfaceSegmentDiagnosticsSection(&b, report)
	writeResidualSurfaceClipDiagnosticsSection(&b, report)
	writeResidualSurfaceBadSegmentsSection(&b, report)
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

func (report *AllocationCalibrationEvaluationReport) applySelectorDistributionSummary() {
	report.SelectorTotalRows = report.SelectorSelectedRuleOnlyCount +
		report.SelectorSelectedHistoryCount +
		report.SelectorSelectedEmpiricalCount +
		report.SelectorSelectedV2Count +
		report.SelectorSelectedV3Count
	if report.SelectorTotalRows <= 0 {
		return
	}
	total := float64(report.SelectorTotalRows)
	historyLike := report.SelectorSelectedHistoryCount +
		report.SelectorSelectedEmpiricalCount +
		report.SelectorSelectedV2Count +
		report.SelectorSelectedV3Count
	report.SelectorRuleOnlyPct = float64(report.SelectorSelectedRuleOnlyCount) / total
	report.SelectorHistoryLikePct = float64(historyLike) / total
}

func (report *AllocationCalibrationEvaluationReport) addResidualSurfacePrediction(prediction allocationEvaluationPrediction) {
	if prediction.ResidualSurfaceActive {
		report.ResidualSurfaceActiveCount++
		report.ResidualSurfaceAvgNeighbors += float64(prediction.ResidualSurfaceNeighbors)
		report.ResidualSurfaceAvgEffectiveNeighbors += prediction.ResidualSurfaceEffectiveNeighbors
		report.ResidualSurfaceAvgShrink += prediction.ResidualSurfaceShrink
		report.ResidualSurfaceAvgResidual += prediction.ResidualSurfaceAvgResidual
		if prediction.ResidualSurfaceClipped {
			report.ResidualSurfaceClippedCount++
		}
		return
	}
	report.ResidualSurfaceFallbackCount++
	if report.ResidualSurfaceFallbackReason == "" {
		report.ResidualSurfaceFallbackReason = prediction.ResidualSurfaceFallback
	}
}

func (report *AllocationCalibrationEvaluationReport) addResidualSurfaceProductionPrediction(prediction allocationEvaluationPrediction) {
	switch prediction.Source {
	case AllocationSourceResidualProduction:
		report.ResidualSurfaceProductionActiveCount++
	case AllocationSourceResidualFallbackRule:
		report.ResidualSurfaceProductionFallbackRuleCount++
	default:
		report.ResidualSurfaceProductionFallbackSelectorCount++
	}
}

func (report *AllocationCalibrationEvaluationReport) applyResidualSurfaceSummary() {
	report.ResidualSurfaceChallengerMetrics = report.Models[AllocationEvaluationModelResidualSurface]
	report.ResidualSurfaceProductionMetrics = report.Models[AllocationEvaluationModelResidualProduction]
	total := report.ResidualSurfaceActiveCount + report.ResidualSurfaceFallbackCount
	if total > 0 {
		report.ResidualSurfaceActivePct = float64(report.ResidualSurfaceActiveCount) / float64(total)
	}
	if report.ResidualSurfaceActiveCount > 0 {
		active := float64(report.ResidualSurfaceActiveCount)
		report.ResidualSurfaceAvgNeighbors /= active
		report.ResidualSurfaceAvgEffectiveNeighbors /= active
		report.ResidualSurfaceAvgShrink /= active
		report.ResidualSurfaceAvgResidual /= active
	}
	rule := report.Models[AllocationEvaluationModelRuleOnly]
	selector := report.Models[AllocationEvaluationModelSelectorManaged]
	residual := report.Models[AllocationEvaluationModelResidualSurface]
	if rule.ProfitErrorHKD > 0 && residual.ProfitErrorHKD > 0 {
		report.ResidualVsRuleImprovementPct = (rule.ProfitErrorHKD - residual.ProfitErrorHKD) / rule.ProfitErrorHKD * 100
	}
	if selector.ProfitErrorHKD > 0 && residual.ProfitErrorHKD > 0 {
		report.ResidualVsSelectorImprovementPct = (selector.ProfitErrorHKD - residual.ProfitErrorHKD) / selector.ProfitErrorHKD * 100
	}
	productionTotal := report.ResidualSurfaceProductionActiveCount + report.ResidualSurfaceProductionFallbackSelectorCount + report.ResidualSurfaceProductionFallbackRuleCount
	if productionTotal > 0 {
		report.ResidualSurfaceProductionActivePct = float64(report.ResidualSurfaceProductionActiveCount) / float64(productionTotal)
	}
	if selector.ProfitErrorHKD > 0 && report.ResidualSurfaceProductionMetrics.ProfitErrorHKD > 0 {
		report.ResidualSurfaceProductionVsSelectorImprovementPct = (selector.ProfitErrorHKD - report.ResidualSurfaceProductionMetrics.ProfitErrorHKD) / selector.ProfitErrorHKD * 100
	}
	if rule.ProfitErrorHKD > 0 && report.ResidualSurfaceProductionMetrics.ProfitErrorHKD > 0 {
		report.ResidualSurfaceProductionVsRuleImprovementPct = (rule.ProfitErrorHKD - report.ResidualSurfaceProductionMetrics.ProfitErrorHKD) / rule.ProfitErrorHKD * 100
	}
	report.ResidualSurfacePromotionCandidate, report.ResidualSurfacePromotionReason = residualSurfacePromotionDecision(rule, selector, residual, report.ResidualSurfaceActivePct)
}

func (report *AllocationCalibrationEvaluationReport) applyResidualSurfaceSegmentDiagnostics(values map[string]*residualSurfaceDiagnosticAccumulator) {
	diagnostics := make([]ResidualSurfaceSegmentDiagnostic, 0, len(values))
	for _, accumulator := range values {
		diagnostic, ok := accumulator.diagnostic()
		if !ok || diagnostic.RowCount < 20 {
			continue
		}
		diagnostics = append(diagnostics, diagnostic)
	}
	sort.SliceStable(diagnostics, func(i, j int) bool {
		if diagnostics[i].Dimension != diagnostics[j].Dimension {
			return diagnostics[i].Dimension < diagnostics[j].Dimension
		}
		return diagnostics[i].Segment < diagnostics[j].Segment
	})
	report.ResidualSurfaceSegmentDiagnostics = diagnostics

	var selectorWins, ruleWins int
	badSegments := []ResidualSurfaceSegmentDiagnostic{}
	for _, diagnostic := range diagnostics {
		if diagnostic.ResidualVsSelectorImprovementPct > 0 {
			selectorWins++
		}
		if diagnostic.ResidualVsRuleImprovementPct > 0 {
			ruleWins++
		}
		if diagnostic.ResidualRegretHKD > 0 {
			report.ResidualSurfaceBadSegmentCount++
			badSegments = append(badSegments, diagnostic)
		}
		if diagnostic.ResidualClippedPct >= 0.80 {
			report.ResidualSurfaceHighClipSegmentCount++
		}
	}
	if len(diagnostics) > 0 {
		total := float64(len(diagnostics))
		report.ResidualSurfaceSegmentWinRateVsSelector = float64(selectorWins) / total
		report.ResidualSurfaceSegmentWinRateVsRule = float64(ruleWins) / total
	}
	sort.SliceStable(badSegments, func(i, j int) bool {
		return badSegments[i].ResidualRegretHKD > badSegments[j].ResidualRegretHKD
	})
	if len(badSegments) > 10 {
		badSegments = badSegments[:10]
	}
	report.ResidualSurfaceTopBadSegments = badSegments
}

func (report *AllocationCalibrationEvaluationReport) applyResidualSurfaceClipDiagnostics(values map[string]*residualSurfaceDiagnosticAccumulator) {
	clipped, _ := values["residual_clipped\x00clipped"].diagnostic()
	unclipped, _ := values["residual_clipped\x00not_clipped"].diagnostic()
	totalRows := clipped.RowCount + unclipped.RowCount
	diag := ResidualSurfaceClipDiagnostics{
		ResidualClipCount:                     clipped.RowCount,
		ClippedRowsProfitErrorHKD:             clipped.ResidualProfitErrorHKD,
		UnclippedRowsProfitErrorHKD:           unclipped.ResidualProfitErrorHKD,
		ClippedRowsSelectorProfitErrorHKD:     clipped.SelectorProfitErrorHKD,
		UnclippedRowsSelectorProfitErrorHKD:   unclipped.SelectorProfitErrorHKD,
		ClippedRowsVsSelectorImprovementPct:   clipped.ResidualVsSelectorImprovementPct,
		UnclippedRowsVsSelectorImprovementPct: unclipped.ResidualVsSelectorImprovementPct,
	}
	if totalRows > 0 {
		diag.ResidualClipPct = float64(clipped.RowCount) / float64(totalRows)
	}
	diag.ClipDrivenGainRisk = diag.ClippedRowsVsSelectorImprovementPct > 0 && diag.UnclippedRowsVsSelectorImprovementPct <= 0
	if diag.ClipDrivenGainRisk {
		diag.Conclusion = "clip_driven_gain_risk"
	} else if diag.ClippedRowsVsSelectorImprovementPct > 0 && diag.UnclippedRowsVsSelectorImprovementPct > 0 {
		diag.Conclusion = "both_clipped_and_unclipped_rows_improve"
	} else {
		diag.Conclusion = "no_clip_concentration_risk_detected"
	}
	report.ResidualSurfaceClipDiagnostics = diag
}

func (report *AllocationCalibrationEvaluationReport) applyResidualSurfacePromotionGuard() {
	rule := report.Models[AllocationEvaluationModelRuleOnly]
	selector := report.Models[AllocationEvaluationModelSelectorManaged]
	residual := report.Models[AllocationEvaluationModelResidualSurface]
	reasons := []string{}
	if residual.Count == 0 || selector.Count == 0 || rule.Count == 0 {
		reasons = append(reasons, "missing_required_metrics")
	}
	if report.ResidualVsSelectorImprovementPct < 5 {
		reasons = append(reasons, "overall_vs_selector_below_5pct")
	}
	if report.ResidualVsRuleImprovementPct < 5 {
		reasons = append(reasons, "overall_vs_rule_only_below_5pct")
	}
	if report.ResidualSurfaceSegmentWinRateVsSelector < 0.60 {
		reasons = append(reasons, "segment_win_rate_vs_selector_below_60pct")
	}
	if report.ResidualSurfaceSegmentWinRateVsRule < 0.60 {
		reasons = append(reasons, "segment_win_rate_vs_rule_below_60pct")
	}
	if selector.WorstDecileError > 0 && residual.WorstDecileError > selector.WorstDecileError*1.05 {
		reasons = append(reasons, "worst_decile_error_worse_than_selector_over_5pct")
	}
	if selector.ClippedMAPE20 > 0 && residual.ClippedMAPE20 > selector.ClippedMAPE20 {
		reasons = append(reasons, "clipped_mape20_worse_than_selector")
	}
	if report.ResidualSurfaceClipDiagnostics.ClipDrivenGainRisk {
		reasons = append(reasons, "clip_driven_gain_risk")
	}
	if len(reasons) > 0 {
		report.ResidualSurfacePromotionGuardPass = false
		report.ResidualSurfacePromotionGuardReason = strings.Join(reasons, ";")
		return
	}
	report.ResidualSurfacePromotionGuardPass = true
	report.ResidualSurfacePromotionGuardReason = "residual_surface_stable_across_segments_and_clip_diagnostics"
}

func residualSurfacePromotionDecision(rule, selector, residual AllocationCalibrationEvaluationMetrics, activePct float64) (bool, string) {
	reasons := []string{}
	if residual.Count == 0 || selector.Count == 0 || rule.Count == 0 {
		return false, "missing_required_metrics"
	}
	if residual.ProfitErrorHKD > selector.ProfitErrorHKD*0.95 {
		reasons = append(reasons, "profit_error_not_5pct_better_than_selector")
	}
	if residual.ProfitErrorHKD > rule.ProfitErrorHKD*0.95 {
		reasons = append(reasons, "profit_error_not_5pct_better_than_rule_only")
	}
	if residual.ClippedMAPE20 > selector.ClippedMAPE20*1.02 {
		reasons = append(reasons, "clipped_mape20_worse_than_selector_over_2pct")
	}
	if activePct < 0.20 {
		reasons = append(reasons, "active_rows_below_20pct")
	}
	if residual.WorstDecileError > selector.WorstDecileError*1.05 {
		reasons = append(reasons, "worst_decile_error_worse_than_selector_over_5pct")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "meets_walk_forward_promotion_thresholds"
}

func (report *AllocationCalibrationEvaluationReport) applyProductionGuard() {
	rule := report.Models[AllocationEvaluationModelRuleOnly]
	selector := report.Models[AllocationEvaluationModelSelectorManaged]
	oldWeighted := report.Models[AllocationEvaluationModelWeightedHistory]
	production := report.Models[report.ProductionModel]
	if rule.Count == 0 || selector.Count == 0 || oldWeighted.Count == 0 || production.Count == 0 {
		report.ProductionGuardPass = false
		report.ProductionGuardReason = "missing_required_model_metrics"
		return
	}
	if production.ProfitErrorHKD > rule.ProfitErrorHKD*0.95 {
		report.ProductionGuardPass = false
		report.ProductionGuardReason = fmt.Sprintf("production_profit_error %.2f not at least 5.00%% better than rule_only %.2f", production.ProfitErrorHKD, rule.ProfitErrorHKD)
		return
	}
	if production.ProfitErrorHKD > selector.ProfitErrorHKD*0.95 {
		report.ProductionGuardPass = false
		report.ProductionGuardReason = fmt.Sprintf("production_profit_error %.2f not at least 5.00%% better than selector %.2f", production.ProfitErrorHKD, selector.ProfitErrorHKD)
		return
	}
	if production.ProfitErrorHKD > oldWeighted.ProfitErrorHKD*AllocationProductionGuardOldWeightedMax {
		report.ProductionGuardPass = false
		report.ProductionGuardReason = fmt.Sprintf("production_profit_error %.2f not at least %.2f%% better than old weighted %.2f", production.ProfitErrorHKD, (1-AllocationProductionGuardOldWeightedMax)*100, oldWeighted.ProfitErrorHKD)
		return
	}
	report.ProductionGuardPass = true
	report.ProductionGuardReason = "production_better_than_selector_rule_and_old_weighted"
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

func newAllocationEvaluationRowContext(input AllocationInput, provider StaticAllocationCalibrationProvider) allocationEvaluationRowContext {
	input.CalibrationSamples = nil
	input.CalibrationProvider = provider
	lotAmount := input.OfferPriceHKD * float64(input.LotSize)
	group := allocationApplicationGroup(input.AppliedAmountHKD)
	regime := allocationRegime(input.ListingDate, input.Mechanism, input.IsSpecialist18C)
	publicFinalPct := allocationPublicFinalPct(input, regime)
	ruleRate := allocationRuleRate(input, group, publicFinalPct)
	if input.OneLotSuccessRate > 0 && group == allocationApplicationGroupA && lotAmount > 0 && AllocationCalibrationBucketForWithThresholds(calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple), input.AppliedAmountHKD, input.DemandBucketThresholds).ApplicationBucket == AllocationAmountSmall {
		ruleRate = math.Max(ruleRate, quant.ClipFloat64(input.OneLotSuccessRate, allocationRateFloor, 1)*lotAmount/input.AppliedAmountHKD)
	}
	selector := calibrateAllocationRateSelectorManaged(input, ruleRate)
	residual := estimateAllocationResidualSurface(input, ruleRate)
	return allocationEvaluationRowContext{
		Input:    input,
		Provider: provider,
		RuleRate: ruleRate,
		Selector: selector,
		Residual: residual,
	}
}

func allocationEvaluationRuleOnlyFromContext(ctx allocationEvaluationRowContext) allocationEvaluationPrediction {
	return allocationEvaluationPrediction{
		Model:  AllocationEvaluationModelRuleOnly,
		Rate:   ctx.RuleRate,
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
	return allocationEvaluationSelectorManagedProductionFromContext(newAllocationEvaluationRowContext(input, provider))
}

func allocationEvaluationSelectorManagedProductionFromContext(ctx allocationEvaluationRowContext) allocationEvaluationPrediction {
	calibration := ctx.Selector
	selectedModel := calibration.SelectedModel
	if selectedModel == "" {
		selectedModel = AllocationEvaluationModelRuleOnly
	}
	return allocationEvaluationPrediction{
		Model:         AllocationEvaluationModelSelectorManaged,
		Rate:          calibration.FinalRate,
		Source:        calibration.Source,
		SampleCount:   calibration.SampleCount,
		SelectedModel: selectedModel,
	}
}

func allocationEvaluationResidualSurfaceProduction(input AllocationInput, provider StaticAllocationCalibrationProvider) allocationEvaluationPrediction {
	return allocationEvaluationResidualSurfaceProductionFromContext(newAllocationEvaluationRowContext(input, provider))
}

func allocationEvaluationResidualSurfaceProductionFromContext(ctx allocationEvaluationRowContext) allocationEvaluationPrediction {
	result := chooseResidualSurfaceProduction(ctx.Input, ctx.RuleRate, ctx.Selector, ctx.Residual)
	return allocationEvaluationPrediction{
		Model:                             AllocationEvaluationModelResidualProduction,
		Rate:                              result.FinalRate,
		Source:                            result.Source,
		SampleCount:                       result.SampleCount,
		SelectedModel:                     result.SelectedModel,
		ResidualSurfaceActive:             result.ResidualSurfaceEnabled,
		ResidualSurfaceNeighbors:          result.ResidualSurfaceNeighbors,
		ResidualSurfaceEffectiveNeighbors: float64(result.ResidualSurfaceNeighbors),
		ResidualSurfaceShrink:             result.ResidualSurfaceShrink,
		ResidualSurfaceClipped:            result.ResidualSurfaceClipped,
		ResidualSurfaceFallback:           result.ResidualSurfaceFallbackReason,
	}
}

func allocationEvaluationResidualSurfaceChallenger(input AllocationInput, provider StaticAllocationCalibrationProvider) allocationEvaluationPrediction {
	return allocationEvaluationResidualSurfaceChallengerFromContext(newAllocationEvaluationRowContext(input, provider))
}

func allocationEvaluationResidualSurfaceChallengerFromContext(ctx allocationEvaluationRowContext) allocationEvaluationPrediction {
	if !ctx.Residual.Enabled {
		return allocationEvaluationPrediction{
			Model:                             AllocationEvaluationModelResidualSurface,
			Rate:                              ctx.RuleRate,
			Source:                            AllocationSourceRuleFallback,
			ResidualSurfaceNeighbors:          ctx.Residual.Neighbors,
			ResidualSurfaceEffectiveNeighbors: ctx.Residual.EffectiveNeighbors,
			ResidualSurfaceFallback:           ctx.Residual.FallbackReason,
		}
	}
	return allocationEvaluationPrediction{
		Model:                             AllocationEvaluationModelResidualSurface,
		Rate:                              ctx.Residual.Rate,
		Source:                            AllocationSourceCalibratedLadder,
		SampleCount:                       ctx.Residual.Neighbors,
		ResidualSurfaceActive:             true,
		ResidualSurfaceNeighbors:          ctx.Residual.Neighbors,
		ResidualSurfaceEffectiveNeighbors: ctx.Residual.EffectiveNeighbors,
		ResidualSurfaceShrink:             ctx.Residual.Shrink,
		ResidualSurfaceAvgResidual:        ctx.Residual.AvgResidual,
		ResidualSurfaceClipped:            ctx.Residual.Clipped,
	}
}

func allocationEvaluationExposureRouterFromContext(ctx allocationEvaluationRowContext) allocationEvaluationPrediction {
	result := chooseAllocationExposureRouter(ctx.Input, ctx.RuleRate, ctx.Selector, ctx.Residual)
	return allocationEvaluationPrediction{
		Model:                             AllocationEvaluationModelExposureRouter,
		Rate:                              result.FinalRate,
		Source:                            result.Source,
		SampleCount:                       result.SampleCount,
		SelectedModel:                     result.SelectedModel,
		ResidualSurfaceActive:             result.ResidualSurfaceEnabled,
		ResidualSurfaceNeighbors:          result.ResidualSurfaceNeighbors,
		ResidualSurfaceEffectiveNeighbors: float64(result.ResidualSurfaceNeighbors),
		ResidualSurfaceShrink:             result.ResidualSurfaceShrink,
		ResidualSurfaceClipped:            result.ResidualSurfaceClipped,
		ResidualSurfaceFallback:           result.ResidualSurfaceFallbackReason,
	}
}

func allocationEvaluationBCurveExpertFromContext(ctx allocationEvaluationRowContext) allocationEvaluationPrediction {
	result := chooseAllocationBCurveExpert(ctx.Input, ctx.RuleRate, ctx.Selector, ctx.Residual)
	return allocationEvaluationPrediction{
		Model:                             AllocationEvaluationModelBCurveExpert,
		Rate:                              result.FinalRate,
		Source:                            result.Source,
		SampleCount:                       result.SampleCount,
		SelectedModel:                     result.SelectedModel,
		ResidualSurfaceActive:             result.ResidualSurfaceEnabled,
		ResidualSurfaceNeighbors:          result.ResidualSurfaceNeighbors,
		ResidualSurfaceEffectiveNeighbors: float64(result.ResidualSurfaceNeighbors),
		ResidualSurfaceShrink:             result.ResidualSurfaceShrink,
		ResidualSurfaceClipped:            result.ResidualSurfaceClipped,
		ResidualSurfaceFallback:           result.ResidualSurfaceFallbackReason,
	}
}

func allocationEvaluationHighCapitalV14FromContext(ctx allocationEvaluationRowContext) allocationEvaluationPrediction {
	result := chooseAllocationHighCapitalV14(ctx.Input, ctx.RuleRate, ctx.Selector, ctx.Residual)
	return allocationEvaluationPrediction{
		Model:                             AllocationEvaluationModelHighCapitalV14,
		Rate:                              result.FinalRate,
		Source:                            result.Source,
		SampleCount:                       result.SampleCount,
		SelectedModel:                     result.SelectedModel,
		ResidualSurfaceActive:             result.ResidualSurfaceEnabled,
		ResidualSurfaceNeighbors:          result.ResidualSurfaceNeighbors,
		ResidualSurfaceEffectiveNeighbors: float64(result.ResidualSurfaceNeighbors),
		ResidualSurfaceShrink:             result.ResidualSurfaceShrink,
		ResidualSurfaceClipped:            result.ResidualSurfaceClipped,
		ResidualSurfaceFallback:           result.ResidualSurfaceFallbackReason,
	}
}

func residualSurfaceComparableSample(input AllocationInput, targetBucket AllocationCalibrationBucket, targetGroup string, sample AllocationCalibrationSample) bool {
	rate, ok := sampleAllocationRate(sample)
	if !ok || rate <= 0 {
		return false
	}
	sampleGroup := normalizedAllocationPool(sample.AllocationPool, sample.AppliedAmountHKD)
	if targetGroup == allocationApplicationGroupB {
		return sampleGroup == allocationApplicationGroupB && isLadderHistorySample(sample)
	}
	if sampleGroup != allocationApplicationGroupA {
		return false
	}
	if isOneLotAnchorSample(sample) {
		return input.AppliedLots <= 1 || targetBucket.ApplicationBucket == AllocationAmountSmall
	}
	if input.AppliedLots <= 1 {
		return sample.AppliedLots <= 1 || targetBucket.ApplicationBucket == AllocationAmountSmall
	}
	if targetBucket.ApplicationBucket != AllocationAmountSmall && sample.AppliedLots <= 1 {
		return false
	}
	return isLadderHistorySample(sample)
}

func residualSurfaceSampleInput(target AllocationInput, sample AllocationCalibrationSample) AllocationInput {
	return AllocationInput{
		StockCode:                  sample.StockCode,
		OfferPriceHKD:              target.OfferPriceHKD,
		LotSize:                    sample.LotSize,
		AppliedLots:                sample.AppliedLots,
		AppliedAmountHKD:           sample.AppliedAmountHKD,
		PublicSubscriptionMultiple: sample.PublicSubscriptionMultiple,
		MarginSubscriptionMultiple: sample.MarginSubscriptionMultiple,
		PublicOfferRatio:           sample.PublicOfferRatio,
		ClawbackRatio:              sample.ClawbackRatio,
		PoolPublicOfferShares:      sample.PoolPublicOfferShares,
		ListingDate:                sample.ListingDate,
		DemandBucketThresholds:     target.DemandBucketThresholds,
	}
}

func residualSurfaceSampleWeight(input AllocationInput, targetRegime, targetGroup string, targetBucket AllocationCalibrationBucket, targetEffectiveBHead int, targetBRatio, targetBRankPct float64, sample AllocationCalibrationSample) float64 {
	weight := 1.0
	sampleRegime := allocationRegime(sample.ListingDate, "", false)
	if targetRegime != "" && sampleRegime != targetRegime {
		weight *= 0.35
	}
	inputDemand := calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
	sampleDemand := calibrationDemandMultiple(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple)
	if inputDemand > 0 && sampleDemand > 0 {
		weight *= 1 / (1 + math.Abs(math.Log(sampleDemand/inputDemand)))
	}
	if input.AppliedAmountHKD > 0 && sample.AppliedAmountHKD > 0 {
		weight *= 1 / (1 + math.Abs(math.Log(sample.AppliedAmountHKD/input.AppliedAmountHKD)))
	}
	if input.AppliedLots > 0 && sample.AppliedLots > 0 {
		weight *= 1 / (1 + 0.5*math.Abs(math.Log(float64(sample.AppliedLots)/float64(input.AppliedLots))))
	}
	if targetGroup == allocationApplicationGroupB {
		weight *= residualSurfaceBPositionWeight(targetBucket, targetEffectiveBHead, targetBRatio, targetBRankPct, sample)
	}
	if !input.ListingDate.IsZero() && !sample.ListingDate.IsZero() {
		monthsGap := input.ListingDate.Sub(sample.ListingDate).Hours() / 24 / 30.4375
		if monthsGap > 0 {
			weight *= 1 / (1 + monthsGap/12)
		}
	}
	return weight
}

func residualSurfaceBPositionWeight(targetBucket AllocationCalibrationBucket, targetEffectiveBHead int, targetBRatio, targetBRankPct float64, sample AllocationCalibrationSample) float64 {
	weight := 1.0
	samplePosition := normalizedBPosition(sample.BPosition)
	if samplePosition == targetBucket.BPosition {
		weight *= 1
	} else {
		weight *= 0.45
	}
	if targetEffectiveBHead > 0 && targetBRatio > 0 && sample.AppliedLots > 0 {
		sampleRatio := float64(sample.AppliedLots) / float64(targetEffectiveBHead)
		if sampleRatio > 0 {
			weight *= 1 / (1 + math.Abs(math.Log(sampleRatio/targetBRatio)))
		}
	}
	if targetBRankPct > 0 {
		switch samplePosition {
		case AllocationBPositionHead:
			weight *= 1 / (1 + math.Abs(0.05-targetBRankPct))
		case AllocationBPositionTop:
			weight *= 1 / (1 + math.Abs(0.90-targetBRankPct))
		default:
			weight *= 1 / (1 + math.Abs(0.50-targetBRankPct))
		}
	}
	return weight
}

func (report *AllocationCalibrationEvaluationReport) applyBestModelSummary() {
	report.ProductionModel = AllocationEvaluationModelHighCapitalV14
	bestModel := ""
	bestMetrics := AllocationCalibrationEvaluationMetrics{}
	bestProfitModel := ""
	bestProfitMetrics := AllocationCalibrationEvaluationMetrics{}
	bestClippedMAPEModel := ""
	bestClippedMAPEMetrics := AllocationCalibrationEvaluationMetrics{}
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
		if bestClippedMAPEModel == "" || metrics.ClippedMAPE20 < bestClippedMAPEMetrics.ClippedMAPE20 {
			bestClippedMAPEModel = model
			bestClippedMAPEMetrics = metrics
		}
	}
	report.BestModel = bestModel
	report.BestModelByProfitError = bestProfitModel
	report.BestModelByClippedMAPE20 = bestClippedMAPEModel
	report.BestClippedMAPE = bestMetrics.ClippedMAPE
	report.BestAmountWeightedAbsError = bestMetrics.AmountWeightedAbsError
	report.BestProfitErrorHKD = bestMetrics.ProfitErrorHKD
	report.BestMAE = bestMetrics.MAE
	report.ProductionModelStillBest = bestModel == report.ProductionModel
	report.RuleOnlyMetrics = report.Models[AllocationEvaluationModelRuleOnly]
	report.SelectorManagedProductionMetrics = report.Models[AllocationEvaluationModelSelectorManaged]
	report.ProductionModelMetrics = report.Models[report.ProductionModel]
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
	if candidate.AmountWeightedAbsError > 0 && current.AmountWeightedAbsError > 0 && candidate.AmountWeightedAbsError != current.AmountWeightedAbsError {
		return candidate.AmountWeightedAbsError < current.AmountWeightedAbsError
	}
	if candidate.ProfitErrorHKD != current.ProfitErrorHKD {
		return candidate.ProfitErrorHKD < current.ProfitErrorHKD
	}
	if candidate.WorstDecileError > 0 && current.WorstDecileError > 0 && candidate.WorstDecileError != current.WorstDecileError {
		return candidate.WorstDecileError < current.WorstDecileError
	}
	if candidate.ClippedMAPE != current.ClippedMAPE {
		return candidate.ClippedMAPE < current.ClippedMAPE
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
		PoolPublicOfferShares:      result.PoolPublicOfferShares,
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

func allocationEvaluationPredictionsByModel(predictions []allocationEvaluationPrediction) map[string]allocationEvaluationPrediction {
	out := make(map[string]allocationEvaluationPrediction, len(predictions))
	for _, prediction := range predictions {
		out[prediction.Model] = prediction
	}
	return out
}

func addResidualSurfaceRowDiagnostics(segmentValues, clipValues map[string]*residualSurfaceDiagnosticAccumulator, predictions map[string]allocationEvaluationPrediction, input AllocationInput, bucket AllocationCalibrationBucket, actual float64, result AllocationLadderResult, day1Return float64, hasDay1Return bool) {
	rule, okRule := predictions[AllocationEvaluationModelRuleOnly]
	selector, okSelector := predictions[AllocationEvaluationModelSelectorManaged]
	residual, okResidual := predictions[AllocationEvaluationModelResidualSurface]
	if !okRule || !okSelector || !okResidual {
		return
	}
	selectedModel := allocationActualSelectedModelLabel(selector.SelectedModel)
	if selectedModel == "" {
		selectedModel = AllocationEvaluationModelRuleOnly
	}
	residualState := "fallback"
	if residual.ResidualSurfaceActive {
		residualState = "active"
	}
	clipState := "not_clipped"
	if residual.ResidualSurfaceClipped {
		clipState = "clipped"
	}
	dimensions := map[string]string{
		"regime":                allocationRegime(input.ListingDate, input.Mechanism, input.IsSpecialist18C),
		"pool":                  bucket.AllocationPool,
		"allocation_group":      allocationApplicationGroup(input.AppliedAmountHKD),
		"demand_bucket":         bucket.DemandBucket,
		"amount_bucket":         bucket.ApplicationBucket,
		"actual_selected_model": selectedModel,
		"residual_active":       residualState,
		"residual_clipped":      clipState,
	}
	for dimension, segment := range dimensions {
		addResidualSurfaceDiagnostic(segmentValues, dimension, segment, residual, selector, rule, actual, result, day1Return, hasDay1Return)
	}
	addResidualSurfaceDiagnostic(clipValues, "residual_clipped", clipState, residual, selector, rule, actual, result, day1Return, hasDay1Return)
}

func addResidualSurfaceDiagnostic(values map[string]*residualSurfaceDiagnosticAccumulator, dimension, segment string, residual, selector, rule allocationEvaluationPrediction, actual float64, result AllocationLadderResult, day1Return float64, hasDay1Return bool) {
	if strings.TrimSpace(segment) == "" {
		segment = "unknown"
	}
	key := dimension + "\x00" + segment
	accumulator := values[key]
	if accumulator == nil {
		accumulator = &residualSurfaceDiagnosticAccumulator{
			dimension: dimension,
			segment:   segment,
		}
		values[key] = accumulator
	}
	accumulator.add(residual, selector, rule, actual, result, day1Return, hasDay1Return)
}

func (a *residualSurfaceDiagnosticAccumulator) add(residual, selector, rule allocationEvaluationPrediction, actual float64, result AllocationLadderResult, day1Return float64, hasDay1Return bool) {
	if a == nil {
		return
	}
	a.rowCount++
	a.residualProfitSum += allocationProfitErrorHKD(residual.Rate, actual, result, day1Return, hasDay1Return)
	a.selectorProfitSum += allocationProfitErrorHKD(selector.Rate, actual, result, day1Return, hasDay1Return)
	a.ruleProfitSum += allocationProfitErrorHKD(rule.Rate, actual, result, day1Return, hasDay1Return)
	if residual.ResidualSurfaceActive {
		a.residualActiveCount++
		a.residualShrinkSum += residual.ResidualSurfaceShrink
	} else {
		a.residualFallbackCount++
	}
	if residual.ResidualSurfaceClipped {
		a.residualClipCount++
	}
	a.residualNeighborsSum += float64(residual.ResidualSurfaceNeighbors)
}

func (a *residualSurfaceDiagnosticAccumulator) diagnostic() (ResidualSurfaceSegmentDiagnostic, bool) {
	if a == nil || a.rowCount == 0 {
		return ResidualSurfaceSegmentDiagnostic{}, false
	}
	count := float64(a.rowCount)
	residualProfit := a.residualProfitSum / count
	selectorProfit := a.selectorProfitSum / count
	ruleProfit := a.ruleProfitSum / count
	diagnostic := ResidualSurfaceSegmentDiagnostic{
		Dimension:                        a.dimension,
		Segment:                          a.segment,
		GroupKey:                         a.dimension + "=" + a.segment,
		RowCount:                         a.rowCount,
		ResidualProfitErrorHKD:           residualProfit,
		SelectorProfitErrorHKD:           selectorProfit,
		RuleOnlyProfitErrorHKD:           ruleProfit,
		ResidualRegretHKD:                residualProfit - selectorProfit,
		ResidualVsSelectorImprovementPct: safeImprovementPct(selectorProfit, residualProfit),
		ResidualVsRuleImprovementPct:     safeImprovementPct(ruleProfit, residualProfit),
		ResidualClippedCount:             a.residualClipCount,
		ResidualClippedPct:               float64(a.residualClipCount) / count,
		ResidualFallbackCount:            a.residualFallbackCount,
		ResidualFallbackPct:              float64(a.residualFallbackCount) / count,
		ResidualAvgNeighbors:             a.residualNeighborsSum / count,
	}
	if a.residualActiveCount > 0 {
		diagnostic.ResidualAvgShrink = a.residualShrinkSum / float64(a.residualActiveCount)
	}
	return diagnostic, true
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

func safeImprovementPct(baseline, challenger float64) float64 {
	if baseline <= 0 {
		return 0
	}
	return (baseline - challenger) / baseline * 100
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

func writeResidualSurfaceSection(b *strings.Builder, report AllocationCalibrationEvaluationReport) {
	metrics := report.ResidualSurfaceChallengerMetrics
	if metrics.Count == 0 {
		return
	}
	b.WriteString("\n## Residual Surface Challenger\n\n")
	b.WriteString("- model: rule-prior local weighted residual surface\n")
	b.WriteString("- rule_prior: rule_only allocation rate\n")
	b.WriteString("- residual_target: log(actual_allocation_rate / rule_only_allocation_rate)\n")
	b.WriteString("- fallback: rule_only when effective neighbors are below 30\n")
	b.WriteString(fmt.Sprintf("- active_count: %d\n", report.ResidualSurfaceActiveCount))
	b.WriteString(fmt.Sprintf("- fallback_count: %d\n", report.ResidualSurfaceFallbackCount))
	b.WriteString(fmt.Sprintf("- active_pct: %.2f%%\n", report.ResidualSurfaceActivePct*100))
	b.WriteString(fmt.Sprintf("- avg_neighbors: %.2f\n", report.ResidualSurfaceAvgNeighbors))
	b.WriteString(fmt.Sprintf("- avg_effective_neighbors: %.2f\n", report.ResidualSurfaceAvgEffectiveNeighbors))
	b.WriteString(fmt.Sprintf("- avg_shrink: %.4f\n", report.ResidualSurfaceAvgShrink))
	b.WriteString(fmt.Sprintf("- avg_residual: %.6f\n", report.ResidualSurfaceAvgResidual))
	b.WriteString(fmt.Sprintf("- clipped_count: %d\n", report.ResidualSurfaceClippedCount))
	b.WriteString(fmt.Sprintf("- fallback_reason: %s\n", report.ResidualSurfaceFallbackReason))
	b.WriteString(fmt.Sprintf("- residual_vs_rule_improvement_pct: %.2f%%\n", report.ResidualVsRuleImprovementPct))
	b.WriteString(fmt.Sprintf("- residual_vs_selector_improvement_pct: %.2f%%\n", report.ResidualVsSelectorImprovementPct))
	b.WriteString(fmt.Sprintf("- promotion_candidate: %t\n", report.ResidualSurfacePromotionCandidate))
	b.WriteString(fmt.Sprintf("- promotion_reason: %s\n", report.ResidualSurfacePromotionReason))
	b.WriteString(fmt.Sprintf("- production_active_count: %d\n", report.ResidualSurfaceProductionActiveCount))
	b.WriteString(fmt.Sprintf("- production_fallback_selector_count: %d\n", report.ResidualSurfaceProductionFallbackSelectorCount))
	b.WriteString(fmt.Sprintf("- production_fallback_rule_count: %d\n", report.ResidualSurfaceProductionFallbackRuleCount))
	b.WriteString(fmt.Sprintf("- production_active_pct: %.2f%%\n", report.ResidualSurfaceProductionActivePct*100))
	b.WriteString(fmt.Sprintf("- production_vs_selector_improvement_pct: %.2f%%\n", report.ResidualSurfaceProductionVsSelectorImprovementPct))
	b.WriteString(fmt.Sprintf("- production_vs_rule_improvement_pct: %.2f%%\n", report.ResidualSurfaceProductionVsRuleImprovementPct))
	b.WriteString("\n")
}

func writeResidualSurfacePromotionGuardSection(b *strings.Builder, report AllocationCalibrationEvaluationReport) {
	b.WriteString("\n## Residual Surface Promotion Guard\n\n")
	b.WriteString(fmt.Sprintf("- pass: %t\n", report.ResidualSurfacePromotionGuardPass))
	b.WriteString(fmt.Sprintf("- reason: %s\n", report.ResidualSurfacePromotionGuardReason))
	b.WriteString(fmt.Sprintf("- segment_win_rate_vs_selector: %.2f%%\n", report.ResidualSurfaceSegmentWinRateVsSelector*100))
	b.WriteString(fmt.Sprintf("- segment_win_rate_vs_rule: %.2f%%\n", report.ResidualSurfaceSegmentWinRateVsRule*100))
	b.WriteString(fmt.Sprintf("- bad_segment_count: %d\n", report.ResidualSurfaceBadSegmentCount))
	b.WriteString(fmt.Sprintf("- high_clip_segment_count: %d\n", report.ResidualSurfaceHighClipSegmentCount))
	b.WriteString("\n")
}

func writeResidualSurfaceSegmentDiagnosticsSection(b *strings.Builder, report AllocationCalibrationEvaluationReport) {
	if len(report.ResidualSurfaceSegmentDiagnostics) == 0 {
		return
	}
	b.WriteString("\n## Residual Surface Segment Diagnostics\n\n")
	writeResidualSurfaceSegmentDiagnosticsTable(b, report.ResidualSurfaceSegmentDiagnostics)
}

func writeResidualSurfaceClipDiagnosticsSection(b *strings.Builder, report AllocationCalibrationEvaluationReport) {
	diag := report.ResidualSurfaceClipDiagnostics
	b.WriteString("\n## Residual Surface Clip Diagnostics\n\n")
	b.WriteString(fmt.Sprintf("- residual_clip_count: %d\n", diag.ResidualClipCount))
	b.WriteString(fmt.Sprintf("- residual_clip_pct: %.2f%%\n", diag.ResidualClipPct*100))
	b.WriteString(fmt.Sprintf("- clipped_rows_profit_error_hkd: %.2f\n", diag.ClippedRowsProfitErrorHKD))
	b.WriteString(fmt.Sprintf("- unclipped_rows_profit_error_hkd: %.2f\n", diag.UnclippedRowsProfitErrorHKD))
	b.WriteString(fmt.Sprintf("- clipped_rows_vs_selector_improvement_pct: %.2f%%\n", diag.ClippedRowsVsSelectorImprovementPct))
	b.WriteString(fmt.Sprintf("- unclipped_rows_vs_selector_improvement_pct: %.2f%%\n", diag.UnclippedRowsVsSelectorImprovementPct))
	b.WriteString(fmt.Sprintf("- clip_driven_gain_risk: %t\n", diag.ClipDrivenGainRisk))
	b.WriteString(fmt.Sprintf("- conclusion: %s\n\n", diag.Conclusion))
}

func writeResidualSurfaceBadSegmentsSection(b *strings.Builder, report AllocationCalibrationEvaluationReport) {
	if len(report.ResidualSurfaceTopBadSegments) == 0 {
		b.WriteString("\n## Residual Surface Bad Segments\n\n")
		b.WriteString("- none\n\n")
		return
	}
	b.WriteString("\n## Residual Surface Bad Segments\n\n")
	writeResidualSurfaceSegmentDiagnosticsTable(b, report.ResidualSurfaceTopBadSegments)
}

func writeResidualSurfaceSegmentDiagnosticsTable(b *strings.Builder, values []ResidualSurfaceSegmentDiagnostic) {
	b.WriteString("| group_key | rows | residual_profit_error_hkd | selector_profit_error_hkd | rule_only_profit_error_hkd | residual_regret_hkd | vs_selector | vs_rule | clipped_pct | fallback_pct | avg_neighbors | avg_shrink |\n")
	b.WriteString("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, value := range values {
		b.WriteString(fmt.Sprintf(
			"| %s | %d | %.2f | %.2f | %.2f | %.2f | %.2f%% | %.2f%% | %.2f%% | %.2f%% | %.2f | %.4f |\n",
			value.GroupKey,
			value.RowCount,
			value.ResidualProfitErrorHKD,
			value.SelectorProfitErrorHKD,
			value.RuleOnlyProfitErrorHKD,
			value.ResidualRegretHKD,
			value.ResidualVsSelectorImprovementPct,
			value.ResidualVsRuleImprovementPct,
			value.ResidualClippedPct*100,
			value.ResidualFallbackPct*100,
			value.ResidualAvgNeighbors,
			value.ResidualAvgShrink,
		))
	}
	b.WriteString("\n")
}

func sortedEvaluationModels(values map[string]AllocationCalibrationEvaluationMetrics) []string {
	preferred := []string{
		AllocationEvaluationModelRuleOnly,
		AllocationEvaluationModelBucketEmpirical,
		AllocationEvaluationModelWeightedHistory,
		AllocationEvaluationModelSelectorManaged,
		AllocationEvaluationModelResidualProduction,
		AllocationEvaluationModelHighCapitalV14,
		AllocationEvaluationModelResidualSurface,
		AllocationEvaluationModelExposureRouter,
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
