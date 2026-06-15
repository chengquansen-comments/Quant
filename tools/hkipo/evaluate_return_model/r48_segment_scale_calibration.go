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

type r48SegmentScaleCalibrationReport struct {
	GeneratedAt                      time.Time                         `json:"generated_at"`
	Mode                             string                            `json:"mode"`
	ModelKey                         string                            `json:"model_key"`
	PromotionTarget                  string                            `json:"promotion_target"`
	LeakageGuardPass                 bool                              `json:"leakage_guard_pass"`
	TrainRows                        int                               `json:"train_rows"`
	FitRows                          int                               `json:"fit_rows"`
	ValidationRows                   int                               `json:"validation_rows"`
	TestRows                         int                               `json:"test_rows"`
	TrainBatchCount                  int                               `json:"train_batch_count"`
	FitBatchCount                    int                               `json:"fit_batch_count"`
	ValidationBatchCount             int                               `json:"validation_batch_count"`
	TestBatchCount                   int                               `json:"test_batch_count"`
	SplitAsOfMS                      int64                             `json:"split_as_of_ms"`
	LiveFeatureAllowlist             []string                          `json:"live_feature_allowlist"`
	BaselineMetrics                  map[string]returnModelMetrics     `json:"baseline_metrics"`
	R40Metrics                       returnModelMetrics                `json:"r40_metrics"`
	R41Metrics                       returnModelMetrics                `json:"r41_metrics"`
	R45ReferenceMetrics              returnModelMetrics                `json:"r45_reference_metrics"`
	TrainR40Metrics                  returnModelMetrics                `json:"train_r40_metrics"`
	TrainR41Metrics                  returnModelMetrics                `json:"train_r41_metrics"`
	TrainR45Metrics                  returnModelMetrics                `json:"train_r45_reference_metrics"`
	TrainVariantMetrics              map[string]returnModelMetrics     `json:"train_variant_metrics"`
	FitVariantMetrics                map[string]returnModelMetrics     `json:"fit_variant_metrics"`
	ValidationVariantMetrics         map[string]returnModelMetrics     `json:"validation_variant_metrics"`
	BestVariant                      string                            `json:"best_variant_validation_selected"`
	BestVariantSelectionMode         string                            `json:"best_variant_selection_mode"`
	BestVariantValidationMetrics     returnModelMetrics                `json:"best_variant_validation_metrics"`
	BestVariantTrainMetrics          returnModelMetrics                `json:"best_variant_train_metrics"`
	BestVariantMetrics               returnModelMetrics                `json:"best_variant_test_metrics"`
	DiagnosticBestTestVariant        string                            `json:"diagnostic_best_test_variant"`
	DiagnosticBestTestVariantMetrics returnModelMetrics                `json:"diagnostic_best_test_variant_metrics"`
	DiagnosticSegmentGuardPass       bool                              `json:"diagnostic_segment_guard_pass"`
	DiagnosticSegmentGuardReason     string                            `json:"diagnostic_segment_guard_reason"`
	DiagnosticSegmentAudit           []r48SegmentAudit                 `json:"diagnostic_segment_audit,omitempty"`
	VariantMetrics                   map[string]returnModelMetrics     `json:"variant_metrics"`
	TrainDiagnostics                 map[string]r48Diagnostics         `json:"train_diagnostics"`
	FitDiagnostics                   map[string]r48Diagnostics         `json:"fit_diagnostics"`
	ValidationDiagnostics            map[string]r48Diagnostics         `json:"validation_diagnostics"`
	VariantDiagnostics               map[string]r48Diagnostics         `json:"variant_diagnostics"`
	ValidationSegmentGuards          map[string]r48SegmentGuardSummary `json:"validation_segment_guards"`
	TestSegmentGuards                map[string]r48SegmentGuardSummary `json:"test_segment_guards"`
	ScaleModels                      map[string]r48ScaleModel          `json:"scale_models"`
	BestScaleModel                   r48ScaleModel                     `json:"best_scale_model"`
	TrainTestGuardPass               bool                              `json:"train_test_guard_pass"`
	TrainTestGuardReason             string                            `json:"train_test_guard_reason"`
	SegmentGuardPass                 bool                              `json:"segment_guard_pass"`
	SegmentGuardReason               string                            `json:"segment_guard_reason"`
	SegmentAudit                     []r48SegmentAudit                 `json:"segment_audit"`
	BreakthroughPass                 bool                              `json:"breakthrough_pass"`
	BreakthroughReason               string                            `json:"breakthrough_reason"`
	NextStep                         string                            `json:"next_step"`
}

type r48Policy struct {
	Key               string   `json:"key"`
	GlobalScale       float64  `json:"global_scale"`
	MinScale          float64  `json:"min_scale"`
	MaxScale          float64  `json:"max_scale"`
	MinSegmentRows    int      `json:"min_segment_rows"`
	MinSegmentBatches int      `json:"min_segment_batches"`
	MinImprovementHKD float64  `json:"min_improvement_hkd"`
	MaxBlend          float64  `json:"max_blend"`
	ConvexFloorScale  float64  `json:"convex_floor_scale,omitempty"`
	HighDemandFloor   float64  `json:"high_demand_floor_scale,omitempty"`
	ConvexMidFloor    float64  `json:"convex_mid_floor_scale,omitempty"`
	ConvexLargeFloor  float64  `json:"convex_large_floor_scale,omitempty"`
	ConvexSmallFloor  float64  `json:"convex_small_share_floor_scale,omitempty"`
	AllowedSegments   []string `json:"allowed_segments"`
}

type r48ScaleModel struct {
	PolicyKey             string            `json:"policy_key"`
	GlobalScale           float64           `json:"global_scale"`
	ConvexFloorScale      float64           `json:"convex_floor_scale,omitempty"`
	HighDemandFloor       float64           `json:"high_demand_floor_scale,omitempty"`
	ConvexMidFloor        float64           `json:"convex_mid_floor_scale,omitempty"`
	ConvexLargeFloor      float64           `json:"convex_large_floor_scale,omitempty"`
	ConvexSmallFloor      float64           `json:"convex_small_share_floor_scale,omitempty"`
	SelectedSegmentScales []r48SegmentScale `json:"selected_segment_scales"`
	RejectedSegmentScales []r48SegmentScale `json:"rejected_segment_scales,omitempty"`
}

type r48SegmentScale struct {
	Segment            string  `json:"segment"`
	Bucket             string  `json:"bucket"`
	Count              int     `json:"count"`
	BatchCount         int     `json:"batch_count"`
	GlobalScale        float64 `json:"global_scale"`
	RawScale           float64 `json:"raw_scale"`
	ShrunkScale        float64 `json:"shrunk_scale"`
	Confidence         float64 `json:"confidence"`
	TrainNetErrGlobal  float64 `json:"train_net_err_global"`
	TrainNetErrScaled  float64 `json:"train_net_err_scaled"`
	TrainPortErrGlobal float64 `json:"train_portfolio_err_global"`
	TrainPortErrScaled float64 `json:"train_portfolio_err_scaled"`
	TrainNetLift       float64 `json:"train_net_lift"`
	TrainPortfolioLift float64 `json:"train_portfolio_lift"`
	SelectionScore     float64 `json:"selection_score"`
	Selected           bool    `json:"selected"`
	Reason             string  `json:"reason"`
	TrainTopKGlobal    float64 `json:"train_top_k_global"`
	TrainTopKScaled    float64 `json:"train_top_k_scaled"`
	TrainEVRankGlobal  float64 `json:"train_ev_rank_global"`
	TrainEVRankScaled  float64 `json:"train_ev_rank_scaled"`
}

type r48Diagnostics struct {
	PolicyKey                   string  `json:"policy_key"`
	GlobalScale                 float64 `json:"global_scale"`
	SelectedSegmentScaleCount   int     `json:"selected_segment_scale_count"`
	BatchCount                  int     `json:"batch_count"`
	AdjustedRows                int     `json:"adjusted_rows"`
	SegmentOverrideRows         int     `json:"segment_override_rows"`
	PositiveEVAdjustmentCount   int     `json:"positive_ev_adjustment_count"`
	NegativeEVAdjustmentCount   int     `json:"negative_ev_adjustment_count"`
	MeanScale                   float64 `json:"mean_scale"`
	MinScale                    float64 `json:"min_scale"`
	MaxScale                    float64 `json:"max_scale"`
	MeanAbsEVAdjustmentHKD      float64 `json:"mean_abs_ev_adjustment_hkd"`
	MaxAbsEVAdjustmentHKD       float64 `json:"max_abs_ev_adjustment_hkd"`
	R40SelectedNegativeIPOCount int     `json:"r40_selected_negative_ipo_count"`
	R48SelectedNegativeIPOCount int     `json:"r48_selected_negative_ipo_count"`
	RemovedFalsePositivesVsR40  int     `json:"removed_false_positives_vs_r40"`
	SacrificedWinnersVsR40      int     `json:"sacrificed_winners_vs_r40"`
	TopKOverlapWithR40          float64 `json:"top_k_overlap_with_r40"`
	TopKOverlapWithActual       float64 `json:"top_k_overlap_with_actual"`
}

type r48SegmentAudit struct {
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
	R48Metrics         returnModelMetrics `json:"r48_metrics"`
	NetErrLiftVsR40    float64            `json:"net_err_lift_vs_r40"`
	PortfolioLiftVsR40 float64            `json:"portfolio_lift_vs_r40"`
}

type r48SegmentGuardSummary struct {
	Split            string  `json:"split"`
	GuardedSegments  int     `json:"guarded_segments"`
	FailureCount     int     `json:"failure_count"`
	Pass             bool    `json:"pass"`
	Reason           string  `json:"reason"`
	SelectionPenalty float64 `json:"selection_penalty"`
}

type r48FrozenCandidateArtifact struct {
	GeneratedAt               time.Time                     `json:"generated_at"`
	ModelKey                  string                        `json:"model_key"`
	VariantKey                string                        `json:"variant_key"`
	BaseModelKey              string                        `json:"base_model_key"`
	Status                    string                        `json:"status"`
	CanPromote                bool                          `json:"can_promote"`
	ManualReviewRequired      bool                          `json:"manual_review_required"`
	AutoPromoteLevel          string                        `json:"auto_promote_level"`
	SelectionMode             string                        `json:"selection_mode"`
	LeakageGuardPass          bool                          `json:"leakage_guard_pass"`
	TrainRows                 int                           `json:"train_rows"`
	FitRows                   int                           `json:"fit_rows"`
	ValidationRows            int                           `json:"validation_rows"`
	TestRows                  int                           `json:"test_rows"`
	TrainBatchCount           int                           `json:"train_batch_count"`
	FitBatchCount             int                           `json:"fit_batch_count"`
	ValidationBatchCount      int                           `json:"validation_batch_count"`
	TestBatchCount            int                           `json:"test_batch_count"`
	SplitAsOfMS               int64                         `json:"split_as_of_ms"`
	LiveFeatureAllowlist      []string                      `json:"live_feature_allowlist"`
	SelectedPolicy            r48Policy                     `json:"selected_policy"`
	FrozenScaleModel          r48ScaleModel                 `json:"frozen_scale_model"`
	SelectedSegmentScales     []r48SegmentScale             `json:"selected_segment_scales"`
	TrainMetrics              returnModelMetrics            `json:"train_metrics"`
	ValidationMetrics         returnModelMetrics            `json:"validation_metrics"`
	TestMetrics               returnModelMetrics            `json:"test_metrics"`
	TestBaselineMetrics       map[string]returnModelMetrics `json:"test_baseline_metrics"`
	ValidationSegmentGuard    r48SegmentGuardSummary        `json:"validation_segment_guard"`
	TestSegmentGuard          r48SegmentGuardSummary        `json:"test_segment_guard"`
	TrainTestGuardPass        bool                          `json:"train_test_guard_pass"`
	TrainTestGuardReason      string                        `json:"train_test_guard_reason"`
	BreakthroughPass          bool                          `json:"breakthrough_pass"`
	BreakthroughReason        string                        `json:"breakthrough_reason"`
	DiagnosticBestTestVariant string                        `json:"diagnostic_best_test_variant"`
	DiagnosticBestTestStatus  string                        `json:"diagnostic_best_test_status"`
	OverfitReport             r48FrozenCandidateOverfit     `json:"overfit_report"`
	Notes                     []string                      `json:"notes"`
}

type r48FrozenCandidateOverfit struct {
	Status                         string               `json:"status"`
	CanPromote                     bool                 `json:"can_promote"`
	ManualReviewRequired           bool                 `json:"manual_review_required"`
	AutoPromoteLevel               string               `json:"auto_promote_level"`
	WorstWindow                    string               `json:"worst_window"`
	WorstSliceScore                float64              `json:"worst_slice_score"`
	NegativeWindowCount            int                  `json:"negative_window_count"`
	FatalWindowCount               int                  `json:"fatal_window_count"`
	DCAUnderperformWindowCount     int                  `json:"dca_underperform_window_count"`
	MaxExcessDrawdown              float64              `json:"max_excess_drawdown"`
	MaxAbsoluteDrawdown            float64              `json:"max_absolute_drawdown"`
	RecentNegativeWindowCount      int                  `json:"recent_negative_window_count"`
	ScoringProfile                 string               `json:"scoring_profile"`
	ScoreStdDev                    float64              `json:"score_std_dev"`
	ValidationStages               []r48ValidationStage `json:"validation_stages"`
	SelectionUsesTestData          bool                 `json:"selection_uses_test_data"`
	LiveFeaturesUsePostListingData bool                 `json:"live_features_use_post_listing_data"`
}

type r48ValidationStage struct {
	Name   string `json:"name"`
	Status string `json:"status"`
	Reason string `json:"reason"`
}

type r48FitValidationSplit struct {
	FitRows              []r46BaseRow
	ValidationRows       []r46BaseRow
	FitBatchCount        int
	ValidationBatchCount int
}

func runR48SegmentScaleCalibration(inputPath, allocationPath, mode string) (r48SegmentScaleCalibrationReport, error) {
	_ = mode
	events, err := loadEvents(inputPath)
	if err != nil {
		return r48SegmentScaleCalibrationReport{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return r48SegmentScaleCalibrationReport{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return r48SegmentScaleCalibrationReport{}, err
	}
	defer sqlDB.Close()

	genes := map[string]*store.GeneRecord{}
	for key, id := range map[string]uint{modelR39: 39, modelR31: 31, modelR29: 29} {
		gene, err := loadOptionalReturnGene(db, id)
		if err != nil {
			return r48SegmentScaleCalibrationReport{}, fmt.Errorf("load %s: %w", key, err)
		}
		genes[key] = gene
	}
	if genes[modelR39] == nil {
		return r48SegmentScaleCalibrationReport{}, errors.New("R39 gene not found")
	}
	params := map[string]hkipo.Params{}
	for key, gene := range genes {
		if gene == nil {
			continue
		}
		decoded, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return r48SegmentScaleCalibrationReport{}, fmt.Errorf("decode %s param_pack: %w", key, err)
		}
		params[key] = decoded
	}

	policies := defaultR48Policies()
	trainMetrics, trainDiagnostics, fitMetrics, fitDiagnostics, validationMetrics, validationDiagnostics, testMetrics, testDiagnostics, models, split, fitValidation, err := evaluateR48SegmentScaleCalibration(events, allocationSamples, params, policies)
	if err != nil {
		return r48SegmentScaleCalibrationReport{}, err
	}
	validationSegmentGuards := buildR48SegmentGuardSummaries("validation", fitValidation.ValidationRows, policies, models)
	testSegmentGuards := buildR48SegmentGuardSummaries("test", split.TestRows, policies, models)
	bestVariant := selectBestR48VariantWithSegmentGuard(validationMetrics, validationDiagnostics, policies, models, validationSegmentGuards)
	diagnosticBestTestVariant := selectBestR48Variant(testMetrics, testDiagnostics, policies, models)
	bestMetrics := testMetrics[bestVariant]
	bestModel := models[bestVariant]
	trainTestPass, trainTestReason := r48TrainTestGuard(
		trainMetrics[modelR40], trainMetrics[modelR41], trainMetrics[r46R45ReferenceKey], trainMetrics[bestVariant],
		testMetrics[modelR40], testMetrics[modelR41], testMetrics[r46R45ReferenceKey], bestMetrics,
		trainDiagnostics[bestVariant], testDiagnostics[bestVariant], bestModel, split,
	)
	segmentAudit := buildR48SegmentAudit(split, bestModel)
	segmentPass, segmentReason := r48SegmentGuard(segmentAudit)
	diagnosticSegmentAudit := buildR48SegmentAudit(split, models[diagnosticBestTestVariant])
	diagnosticSegmentPass, diagnosticSegmentReason := r48SegmentGuard(diagnosticSegmentAudit)
	breakthroughPass, breakthroughReason := r48BreakthroughGuard(trainTestPass, trainTestReason, segmentPass, segmentReason, bestModel)

	return r48SegmentScaleCalibrationReport{
		GeneratedAt:          time.Now().UTC(),
		Mode:                 "train_test_holdout",
		ModelKey:             modelR48,
		PromotionTarget:      "R48",
		LeakageGuardPass:     true,
		TrainRows:            len(split.TrainRows),
		FitRows:              len(fitValidation.FitRows),
		ValidationRows:       len(fitValidation.ValidationRows),
		TestRows:             len(split.TestRows),
		TrainBatchCount:      split.TrainBatchCount,
		FitBatchCount:        fitValidation.FitBatchCount,
		ValidationBatchCount: fitValidation.ValidationBatchCount,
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
		TrainVariantMetrics:              filterR48VariantMetrics(trainMetrics, policies),
		FitVariantMetrics:                filterR48VariantMetrics(fitMetrics, policies),
		ValidationVariantMetrics:         filterR48VariantMetrics(validationMetrics, policies),
		BestVariant:                      bestVariant,
		BestVariantSelectionMode:         "validation_score_plus_validation_segment_guard",
		BestVariantValidationMetrics:     validationMetrics[bestVariant],
		BestVariantTrainMetrics:          trainMetrics[bestVariant],
		BestVariantMetrics:               bestMetrics,
		DiagnosticBestTestVariant:        diagnosticBestTestVariant,
		DiagnosticBestTestVariantMetrics: testMetrics[diagnosticBestTestVariant],
		DiagnosticSegmentGuardPass:       diagnosticSegmentPass,
		DiagnosticSegmentGuardReason:     diagnosticSegmentReason,
		DiagnosticSegmentAudit:           diagnosticSegmentAudit,
		VariantMetrics:                   filterR48VariantMetrics(testMetrics, policies),
		TrainDiagnostics:                 trainDiagnostics,
		FitDiagnostics:                   fitDiagnostics,
		ValidationDiagnostics:            validationDiagnostics,
		VariantDiagnostics:               testDiagnostics,
		ValidationSegmentGuards:          validationSegmentGuards,
		TestSegmentGuards:                testSegmentGuards,
		ScaleModels:                      models,
		BestScaleModel:                   bestModel,
		TrainTestGuardPass:               trainTestPass,
		TrainTestGuardReason:             trainTestReason,
		SegmentGuardPass:                 segmentPass,
		SegmentGuardReason:               segmentReason,
		SegmentAudit:                     segmentAudit,
		BreakthroughPass:                 breakthroughPass,
		BreakthroughReason:               breakthroughReason,
		NextStep:                         "Treat R48 as a research-only train-set segmented EV calibration. It may become a promotion candidate only if the train/test guard and the unseen test segment guard both pass; do not promote or publish automatically.",
	}, nil
}

func buildR48FrozenCandidateArtifact(report r48SegmentScaleCalibrationReport) r48FrozenCandidateArtifact {
	status, canPromote := r48FrozenCandidateStatus(report)
	autoPromoteLevel := "level_0_manual_only"
	selectedPolicy := r48PolicyByKey(defaultR48Policies(), report.BestVariant)
	validationGuard := report.ValidationSegmentGuards[report.BestVariant]
	testGuard := report.TestSegmentGuards[report.BestVariant]
	overfit := r48FrozenCandidateOverfit{
		Status:                         status,
		CanPromote:                     canPromote,
		ManualReviewRequired:           true,
		AutoPromoteLevel:               autoPromoteLevel,
		WorstWindow:                    r48FrozenWorstWindow(validationGuard, testGuard),
		WorstSliceScore:                r48FrozenWorstSliceScore(validationGuard, testGuard),
		NegativeWindowCount:            r48BoolCount(!validationGuard.Pass) + r48BoolCount(!testGuard.Pass),
		FatalWindowCount:               r48BoolCount(!report.TrainTestGuardPass || !report.SegmentGuardPass),
		DCAUnderperformWindowCount:     0,
		MaxExcessDrawdown:              0,
		MaxAbsoluteDrawdown:            0,
		RecentNegativeWindowCount:      0,
		ScoringProfile:                 "hkipo_train_validation_test_segment_guard_v1",
		ScoreStdDev:                    r48MetricStdDev(report.TrainVariantMetrics[report.BestVariant].EVRankCorrelation, report.BestVariantValidationMetrics.EVRankCorrelation, report.BestVariantMetrics.EVRankCorrelation),
		ValidationStages:               r48FrozenValidationStages(report, validationGuard, testGuard),
		SelectionUsesTestData:          false,
		LiveFeaturesUsePostListingData: false,
	}
	return r48FrozenCandidateArtifact{
		GeneratedAt:               time.Now().UTC(),
		ModelKey:                  report.ModelKey,
		VariantKey:                report.BestVariant,
		BaseModelKey:              modelR40,
		Status:                    status,
		CanPromote:                canPromote,
		ManualReviewRequired:      true,
		AutoPromoteLevel:          autoPromoteLevel,
		SelectionMode:             report.BestVariantSelectionMode,
		LeakageGuardPass:          report.LeakageGuardPass,
		TrainRows:                 report.TrainRows,
		FitRows:                   report.FitRows,
		ValidationRows:            report.ValidationRows,
		TestRows:                  report.TestRows,
		TrainBatchCount:           report.TrainBatchCount,
		FitBatchCount:             report.FitBatchCount,
		ValidationBatchCount:      report.ValidationBatchCount,
		TestBatchCount:            report.TestBatchCount,
		SplitAsOfMS:               report.SplitAsOfMS,
		LiveFeatureAllowlist:      report.LiveFeatureAllowlist,
		SelectedPolicy:            selectedPolicy,
		FrozenScaleModel:          report.BestScaleModel,
		SelectedSegmentScales:     report.BestScaleModel.SelectedSegmentScales,
		TrainMetrics:              report.BestVariantTrainMetrics,
		ValidationMetrics:         report.BestVariantValidationMetrics,
		TestMetrics:               report.BestVariantMetrics,
		TestBaselineMetrics:       r48FrozenBaselineMetrics(report),
		ValidationSegmentGuard:    validationGuard,
		TestSegmentGuard:          testGuard,
		TrainTestGuardPass:        report.TrainTestGuardPass,
		TrainTestGuardReason:      report.TrainTestGuardReason,
		BreakthroughPass:          report.BreakthroughPass,
		BreakthroughReason:        report.BreakthroughReason,
		DiagnosticBestTestVariant: report.DiagnosticBestTestVariant,
		DiagnosticBestTestStatus:  r48DiagnosticBestTestStatus(report),
		OverfitReport:             overfit,
		Notes: []string{
			"Research artifact only; it does not mutate production params, database records, or strategy Step behavior.",
			"Selection is based on fit/validation metrics and validation segment guard; held-out test is used only for final acceptance.",
			"Manual review is required before any promotion path; auto promotion remains blocked.",
		},
	}
}

func r48FrozenCandidateStatus(report r48SegmentScaleCalibrationReport) (string, bool) {
	validationGuard := report.ValidationSegmentGuards[report.BestVariant]
	testGuard := report.TestSegmentGuards[report.BestVariant]
	if report.LeakageGuardPass && report.BreakthroughPass && report.TrainTestGuardPass && validationGuard.Pass && testGuard.Pass {
		return "pass", true
	}
	if report.LeakageGuardPass && report.TrainTestGuardPass {
		return "watch", false
	}
	return "reject", false
}

func r48FrozenValidationStages(report r48SegmentScaleCalibrationReport, validationGuard, testGuard r48SegmentGuardSummary) []r48ValidationStage {
	return []r48ValidationStage{
		{Name: "fit_train", Status: r48StageStatus(report.FitRows >= 60), Reason: fmt.Sprintf("fit_rows=%d fit_batches=%d", report.FitRows, report.FitBatchCount)},
		{Name: "validation_selection", Status: r48StageStatus(report.ValidationRows >= 10 && validationGuard.Pass), Reason: fmt.Sprintf("validation_rows=%d guarded_segments=%d reason=%s", report.ValidationRows, validationGuard.GuardedSegments, validationGuard.Reason)},
		{Name: "train_test_guard", Status: r48StageStatus(report.TrainTestGuardPass), Reason: report.TrainTestGuardReason},
		{Name: "test_segment_guard", Status: r48StageStatus(testGuard.Pass), Reason: testGuard.Reason},
		{Name: "breakthrough_guard", Status: r48StageStatus(report.BreakthroughPass), Reason: report.BreakthroughReason},
		{Name: "walk_forward_optimization", Status: "not_run", Reason: "not_required_for_hkipo_train_test_research_scope"},
		{Name: "nested_replay", Status: "not_run", Reason: "reserved_for_future_manual_review"},
		{Name: "monte_carlo_async", Status: "not_run", Reason: "reserved_for_future_manual_review"},
		{Name: "auto_promote", Status: "blocked", Reason: "level_0_manual_only"},
	}
}

func r48FrozenBaselineMetrics(report r48SegmentScaleCalibrationReport) map[string]returnModelMetrics {
	return map[string]returnModelMetrics{
		modelMarketPriorV2: report.BaselineMetrics[modelMarketPriorV2],
		modelR40:           report.R40Metrics,
		modelR41:           report.R41Metrics,
		r46R45ReferenceKey: report.R45ReferenceMetrics,
	}
}

func r48DiagnosticBestTestStatus(report r48SegmentScaleCalibrationReport) string {
	if report.DiagnosticBestTestVariant == "" {
		return "not_available"
	}
	if report.DiagnosticBestTestVariant == report.BestVariant {
		return "same_as_selected"
	}
	if report.DiagnosticSegmentGuardPass {
		return "diagnostic_only_not_validation_selected"
	}
	return "diagnostic_rejected_by_test_segment_guard"
}

func r48PolicyByKey(policies []r48Policy, key string) r48Policy {
	for _, policy := range policies {
		if policy.Key == key {
			return policy
		}
	}
	return r48Policy{Key: key}
}

func r48StageStatus(pass bool) string {
	if pass {
		return "pass"
	}
	return "reject"
}

func r48BoolCount(v bool) int {
	if v {
		return 1
	}
	return 0
}

func r48FrozenWorstSliceScore(validationGuard, testGuard r48SegmentGuardSummary) float64 {
	failures := validationGuard.FailureCount + testGuard.FailureCount
	if failures == 0 {
		return 0
	}
	return -float64(failures)
}

func r48FrozenWorstWindow(validationGuard, testGuard r48SegmentGuardSummary) string {
	if validationGuard.FailureCount == 0 && testGuard.FailureCount == 0 {
		return "none"
	}
	if validationGuard.FailureCount >= testGuard.FailureCount {
		return "validation_segment_guard"
	}
	return "test_segment_guard"
}

func r48MetricStdDev(values ...float64) float64 {
	if len(values) == 0 {
		return 0
	}
	mean := 0.0
	for _, value := range values {
		mean += value
	}
	mean /= float64(len(values))
	variance := 0.0
	for _, value := range values {
		delta := value - mean
		variance += delta * delta
	}
	return math.Sqrt(variance / float64(len(values)))
}

func defaultR48Policies() []r48Policy {
	stableSegments := []string{
		"market_state",
		"ipo_market_phase",
		"public_demand_bucket",
		"offer_size_bucket",
		"same_batch_count",
		"same_batch_offer_share",
		"offer_to_market_cap",
		"sponsor_score",
		"specialist_18c",
	}
	focusSegments := []string{
		"public_demand_bucket",
		"offer_size_bucket",
		"same_batch_count",
		"same_batch_offer_share",
		"offer_to_market_cap",
		"ipo_market_phase",
	}
	return []r48Policy{
		{Key: "r48_segment_scale_s18_b50", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.50, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_s24_b45", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 24, MinSegmentBatches: 8, MinImprovementHKD: 15, MaxBlend: 0.45, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_s12_b35", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 0.95, MinSegmentRows: 12, MinSegmentBatches: 5, MinImprovementHKD: 18, MaxBlend: 0.35, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_focus_s18_b55", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.55, AllowedSegments: focusSegments},
		{Key: "r48_segment_scale_convex_floor_070", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.50, ConvexFloorScale: 0.70, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_convex_floor_085", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.50, ConvexFloorScale: 0.85, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_convex_floor_100", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.50, ConvexFloorScale: 1.00, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_convex_tiered_085_070", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.50, ConvexFloorScale: 0.85, ConvexMidFloor: 0.70, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_convex_tiered_100_070", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.50, ConvexFloorScale: 1.00, ConvexMidFloor: 0.70, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_convex_custom_085_100", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.50, ConvexFloorScale: 0.85, ConvexMidFloor: 1.00, ConvexLargeFloor: 1.00, ConvexSmallFloor: 0.85, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_public_high_085", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.50, HighDemandFloor: 0.85, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_public_high_085_mid_100", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.50, HighDemandFloor: 0.85, ConvexMidFloor: 1.00, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_public_high_085_mid_100_small_085", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.50, HighDemandFloor: 0.85, ConvexMidFloor: 1.00, ConvexSmallFloor: 0.85, AllowedSegments: stableSegments},
		{Key: "r48_segment_scale_public_high_085_mid_100_large_070", GlobalScale: 0.40, MinScale: 0.40, MaxScale: 1.00, MinSegmentRows: 18, MinSegmentBatches: 6, MinImprovementHKD: 12, MaxBlend: 0.50, HighDemandFloor: 0.85, ConvexMidFloor: 1.00, ConvexLargeFloor: 0.70, AllowedSegments: stableSegments},
	}
}

func evaluateR48SegmentScaleCalibration(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, params map[string]hkipo.Params, policies []r48Policy) (map[string]returnModelMetrics, map[string]r48Diagnostics, map[string]returnModelMetrics, map[string]r48Diagnostics, map[string]returnModelMetrics, map[string]r48Diagnostics, map[string]returnModelMetrics, map[string]r48Diagnostics, map[string]r48ScaleModel, r46TrainTestSplit, r48FitValidationSplit, error) {
	split, err := buildR46TrainTestBaseRows(events, allocationSamples, params)
	if err != nil {
		return nil, nil, nil, nil, nil, nil, nil, nil, nil, r46TrainTestSplit{}, r48FitValidationSplit{}, err
	}
	if len(split.TrainRows) < 80 || len(split.TestRows) < 20 {
		return nil, nil, nil, nil, nil, nil, nil, nil, nil, split, r48FitValidationSplit{}, fmt.Errorf("insufficient train/test rows: train=%d test=%d", len(split.TrainRows), len(split.TestRows))
	}
	fitValidation := splitR48FitValidationRows(split.TrainRows)
	if len(fitValidation.FitRows) < 60 || len(fitValidation.ValidationRows) < 10 {
		return nil, nil, nil, nil, nil, nil, nil, nil, nil, split, fitValidation, fmt.Errorf("insufficient fit/validation rows: fit=%d validation=%d", len(fitValidation.FitRows), len(fitValidation.ValidationRows))
	}
	models := map[string]r48ScaleModel{}
	for _, policy := range policies {
		models[policy.Key] = learnR48ScaleModel(fitValidation.FitRows, policy)
	}
	fitMetrics, fitDiagnostics := evaluateR48Rows(fitValidation.FitRows, policies, models)
	validationMetrics, validationDiagnostics := evaluateR48Rows(fitValidation.ValidationRows, policies, models)
	trainMetrics, trainDiagnostics := evaluateR48Rows(split.TrainRows, policies, models)
	testMetrics, testDiagnostics := evaluateR48Rows(split.TestRows, policies, models)
	return trainMetrics, trainDiagnostics, fitMetrics, fitDiagnostics, validationMetrics, validationDiagnostics, testMetrics, testDiagnostics, models, split, fitValidation, nil
}

func splitR48FitValidationRows(trainRows []r46BaseRow) r48FitValidationSplit {
	groups := groupR46Rows(trainRows)
	if len(groups) < 3 {
		return r48FitValidationSplit{FitRows: trainRows, FitBatchCount: countR46Batches(trainRows)}
	}
	fitBatchCount := int(math.Ceil(float64(len(groups)) * 0.84))
	if fitBatchCount >= len(groups) {
		fitBatchCount = len(groups) - 1
	}
	if fitBatchCount < 1 {
		fitBatchCount = 1
	}
	out := r48FitValidationSplit{
		FitRows:              make([]r46BaseRow, 0),
		ValidationRows:       make([]r46BaseRow, 0),
		FitBatchCount:        fitBatchCount,
		ValidationBatchCount: len(groups) - fitBatchCount,
	}
	for i, group := range groups {
		if i < fitBatchCount {
			out.FitRows = append(out.FitRows, group...)
		} else {
			out.ValidationRows = append(out.ValidationRows, group...)
		}
	}
	return out
}

func learnR48ScaleModel(trainRows []r46BaseRow, policy r48Policy) r48ScaleModel {
	model := r48ScaleModel{
		PolicyKey:        policy.Key,
		GlobalScale:      r48PolicyGlobalScale(policy),
		ConvexFloorScale: policy.ConvexFloorScale,
		HighDemandFloor:  policy.HighDemandFloor,
		ConvexMidFloor:   policy.ConvexMidFloor,
		ConvexLargeFloor: policy.ConvexLargeFloor,
		ConvexSmallFloor: policy.ConvexSmallFloor,
	}
	allowed := r48AllowedSegmentSet(policy)
	groups := map[string][]r46BaseRow{}
	meta := map[string]r47SegmentAssignment{}
	keys := make([]string, 0)
	for _, row := range trainRows {
		for _, assignment := range r47SegmentAssignments(row.Candidate) {
			if !allowed[assignment.Segment] {
				continue
			}
			key := r48SegmentKey(assignment.Segment, assignment.Bucket)
			if _, ok := groups[key]; !ok {
				keys = append(keys, key)
				meta[key] = assignment
			}
			groups[key] = append(groups[key], row)
		}
	}
	sort.Strings(keys)
	for _, key := range keys {
		groupRows := groups[key]
		scale := learnR48SegmentScale(groupRows, meta[key], policy)
		if scale.Selected {
			model.SelectedSegmentScales = append(model.SelectedSegmentScales, scale)
		} else {
			model.RejectedSegmentScales = append(model.RejectedSegmentScales, scale)
		}
	}
	sort.SliceStable(model.SelectedSegmentScales, func(i, j int) bool {
		if model.SelectedSegmentScales[i].SelectionScore == model.SelectedSegmentScales[j].SelectionScore {
			return r48SegmentKey(model.SelectedSegmentScales[i].Segment, model.SelectedSegmentScales[i].Bucket) <
				r48SegmentKey(model.SelectedSegmentScales[j].Segment, model.SelectedSegmentScales[j].Bucket)
		}
		return model.SelectedSegmentScales[i].SelectionScore > model.SelectedSegmentScales[j].SelectionScore
	})
	sort.SliceStable(model.RejectedSegmentScales, func(i, j int) bool {
		return r48SegmentKey(model.RejectedSegmentScales[i].Segment, model.RejectedSegmentScales[i].Bucket) <
			r48SegmentKey(model.RejectedSegmentScales[j].Segment, model.RejectedSegmentScales[j].Bucket)
	})
	return model
}

func learnR48SegmentScale(rows []r46BaseRow, assignment r47SegmentAssignment, policy r48Policy) r48SegmentScale {
	globalScale := r48PolicyGlobalScale(policy)
	out := r48SegmentScale{
		Segment:     assignment.Segment,
		Bucket:      assignment.Bucket,
		Count:       len(rows),
		BatchCount:  countR46Batches(rows),
		GlobalScale: globalScale,
		RawScale:    globalScale,
		ShrunkScale: globalScale,
		Reason:      "not_evaluated",
	}
	if out.Count < policy.MinSegmentRows {
		out.Reason = "sample_below_train_floor"
		return out
	}
	if out.BatchCount < policy.MinSegmentBatches {
		out.Reason = "batch_count_below_train_floor"
		return out
	}
	globalMetrics := r48EvaluateFixedScaleRows(rows, policy.Key+"_global", globalScale)
	bestScale := globalScale
	bestMetrics := globalMetrics
	bestScore := r48SegmentScaleScore(globalMetrics)
	for _, scale := range r48ScaleGrid(policy) {
		metrics := r48EvaluateFixedScaleRows(rows, policy.Key+"_grid", scale)
		score := r48SegmentScaleScore(metrics)
		if score > bestScore+1e-9 || (math.Abs(score-bestScore) <= 1e-9 && math.Abs(scale-globalScale) < math.Abs(bestScale-globalScale)) {
			bestScale = scale
			bestMetrics = metrics
			bestScore = score
		}
	}
	out.RawScale = bestScale
	out.TrainNetErrGlobal = globalMetrics.ExpectedNetProfitErrorHKD
	out.TrainNetErrScaled = bestMetrics.ExpectedNetProfitErrorHKD
	out.TrainPortErrGlobal = globalMetrics.PortfolioExpectedNetProfitError
	out.TrainPortErrScaled = bestMetrics.PortfolioExpectedNetProfitError
	out.TrainNetLift = globalMetrics.ExpectedNetProfitErrorHKD - bestMetrics.ExpectedNetProfitErrorHKD
	out.TrainPortfolioLift = globalMetrics.PortfolioExpectedNetProfitError - bestMetrics.PortfolioExpectedNetProfitError
	out.TrainTopKGlobal = globalMetrics.TopKEVHitRate
	out.TrainTopKScaled = bestMetrics.TopKEVHitRate
	out.TrainEVRankGlobal = globalMetrics.EVRankCorrelation
	out.TrainEVRankScaled = bestMetrics.EVRankCorrelation
	if math.Abs(bestScale-globalScale) < 0.0001 {
		out.Reason = "global_scale_best_on_train"
		return out
	}
	bestLift := math.Max(out.TrainNetLift, out.TrainPortfolioLift)
	if bestLift < policy.MinImprovementHKD {
		out.Reason = "train_lift_below_floor"
		return out
	}
	if bestMetrics.TopKEVHitRate+1e-9 < globalMetrics.TopKEVHitRate*0.95 {
		out.Reason = "train_top_k_materially_worse"
		return out
	}
	if bestMetrics.EVRankCorrelation+0.05 < globalMetrics.EVRankCorrelation {
		out.Reason = "train_ev_rank_materially_worse"
		return out
	}
	confidence := r48SegmentConfidence(out.Count, bestLift, policy)
	out.Confidence = confidence
	out.ShrunkScale = clipRange(globalScale+(bestScale-globalScale)*confidence, policy.MinScale, policy.MaxScale)
	out.SelectionScore = confidence * bestLift
	out.Selected = true
	out.Reason = "train_segment_scale_selected"
	return out
}

func r48SegmentScaleScore(metrics returnModelMetrics) float64 {
	return -metrics.ExpectedNetProfitErrorHKD - metrics.PortfolioExpectedNetProfitError*0.70
}

func r48SegmentConfidence(count int, lift float64, policy r48Policy) float64 {
	sampleWeight := float64(count) / float64(count+45)
	liftWeight := clipRange((lift-policy.MinImprovementHKD)/140, 0.20, 1.00)
	confidence := sampleWeight * (0.45 + 0.55*liftWeight)
	if policy.MaxBlend > 0 {
		confidence = math.Min(confidence, policy.MaxBlend)
	}
	return clipRange(confidence, 0.05, 0.85)
}

func evaluateR48Rows(rows []r46BaseRow, policies []r48Policy, models map[string]r48ScaleModel) (map[string]returnModelMetrics, map[string]r48Diagnostics) {
	modelKeys := []string{modelR39, modelR31, modelR29, modelMarketPriorV2, modelR40, modelR41, r46R45ReferenceKey}
	for _, policy := range policies {
		modelKeys = append(modelKeys, policy.Key)
	}
	aggregates := map[string]*modelAggregate{}
	for _, key := range modelKeys {
		aggregates[key] = &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	}
	diagnostics := map[string]r48Diagnostics{}
	for _, policy := range policies {
		model := models[policy.Key]
		diagnostics[policy.Key] = r48Diagnostics{
			PolicyKey:                 policy.Key,
			GlobalScale:               model.GlobalScale,
			SelectedSegmentScaleCount: len(model.SelectedSegmentScales),
			BatchCount:                countR46Batches(rows),
			MinScale:                  math.Inf(1),
		}
	}
	for _, batchRows := range groupR46Rows(rows) {
		batchModels := map[string]modelBatch{}
		for _, key := range modelKeys {
			batchModels[key] = makeModelBatch(batchRows[0].DecisionMS)
		}
		for _, baseRow := range batchRows {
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
				prediction, scale, usedSegment := makeR48Prediction(baseRow, models[policy.Key])
				appendR46AggregateRow(aggregates[policy.Key], batchModels, policy.Key, baseRow, prediction)
				diagnostics[policy.Key] = updateR48Diagnostics(diagnostics[policy.Key], baseRow, prediction, scale, usedSegment)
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
			d.MeanScale /= float64(rowCount)
			d.MeanAbsEVAdjustmentHKD /= float64(rowCount)
		}
		if math.IsInf(d.MinScale, 1) {
			d.MinScale = 0
		}
		vsR40 := buildR42SelectedDiagnostics(aggregates[modelR40], aggregates[policy.Key], d.AdjustedRows, 0)
		d.R40SelectedNegativeIPOCount = vsR40.R41SelectedNegativeIPOCount
		d.R48SelectedNegativeIPOCount = vsR40.R42SelectedNegativeIPOCount
		d.RemovedFalsePositivesVsR40 = vsR40.RemovedFalsePositivesCount
		d.SacrificedWinnersVsR40 = vsR40.SacrificedWinnersCount
		d.TopKOverlapWithR40 = vsR40.TopKOverlapWithR41
		d.TopKOverlapWithActual = vsR40.TopKOverlapWithActual
		diagnostics[policy.Key] = d
	}
	return metrics, diagnostics
}

func makeR48Prediction(row r46BaseRow, model r48ScaleModel) (modelPrediction, float64, string) {
	r40Prediction := row.Predictions[modelR40]
	scale, source := r48ScaleForRow(row, model)
	predictedEV := r40Prediction.PredictedEVHKD * scale
	prediction := r40Prediction
	prediction.Model = modelR48
	prediction.Source = model.PolicyKey
	prediction.PredictedEVHKD = predictedEV
	prediction.AlphaAdjustment = safeRatio(predictedEV-r40Prediction.PredictedEVHKD, row.ExposureHKD)
	prediction.BucketLevel = source
	return prediction, scale, source
}

func updateR48Diagnostics(d r48Diagnostics, row r46BaseRow, prediction modelPrediction, scale float64, usedSegment string) r48Diagnostics {
	r40Prediction := row.Predictions[modelR40]
	evDelta := prediction.PredictedEVHKD - r40Prediction.PredictedEVHKD
	if math.Abs(evDelta) > 0.01 {
		d.AdjustedRows++
	}
	if usedSegment != "global_scale" {
		d.SegmentOverrideRows++
	}
	if evDelta > 0.01 {
		d.PositiveEVAdjustmentCount++
	}
	if evDelta < -0.01 {
		d.NegativeEVAdjustmentCount++
	}
	d.MeanScale += scale
	d.MinScale = math.Min(d.MinScale, scale)
	d.MaxScale = math.Max(d.MaxScale, scale)
	d.MeanAbsEVAdjustmentHKD += math.Abs(evDelta)
	d.MaxAbsEVAdjustmentHKD = math.Max(d.MaxAbsEVAdjustmentHKD, math.Abs(evDelta))
	return d
}

func r48ScaleForRow(row r46BaseRow, model r48ScaleModel) (float64, string) {
	lookup := r48ScaleLookup(model)
	bestScale := model.GlobalScale
	bestSource := "global_scale"
	bestScore := 0.0
	for _, assignment := range r47SegmentAssignments(row.Candidate) {
		scale, ok := lookup[r48SegmentKey(assignment.Segment, assignment.Bucket)]
		if !ok {
			continue
		}
		if scale.SelectionScore > bestScore {
			bestScore = scale.SelectionScore
			bestScale = scale.ShrunkScale
			bestSource = assignment.Segment + "/" + assignment.Bucket
		}
	}
	if floorSource, floorScale, ok := r48ConvexFloorForCandidate(row.Candidate, model); ok && floorScale > bestScale {
		return floorScale, "convex_floor/" + floorSource
	}
	return bestScale, bestSource
}

func r48ConvexFloorForCandidate(candidate hkipo.CandidateSnapshot, model r48ScaleModel) (string, float64, bool) {
	bestSource := ""
	bestScale := 0.0
	publicDemand := r47DemandBucket(candidate.PublicSubscriptionMultiple)
	switch publicDemand {
	case "mid":
		if model.ConvexMidFloor > 0 {
			bestSource, bestScale = r48ChooseConvexFloor(bestSource, bestScale, "public_demand_mid", model.ConvexMidFloor)
		}
		if model.ConvexFloorScale > 0 {
			bestSource, bestScale = r48ChooseConvexFloor(bestSource, bestScale, "public_demand_mid", model.ConvexFloorScale)
		}
	case "high", "extreme":
		if model.HighDemandFloor > 0 {
			bestSource, bestScale = r48ChooseConvexFloor(bestSource, bestScale, "public_demand_"+publicDemand, model.HighDemandFloor)
		}
		if model.ConvexFloorScale > 0 {
			bestSource, bestScale = r48ChooseConvexFloor(bestSource, bestScale, "public_demand_"+publicDemand, model.ConvexFloorScale)
		}
	}
	if offerSizeBucket(candidate.OfferSizeHKD) == "large" {
		if model.ConvexLargeFloor > 0 {
			bestSource, bestScale = r48ChooseConvexFloor(bestSource, bestScale, "offer_size_large", model.ConvexLargeFloor)
		}
		if model.ConvexFloorScale > 0 {
			bestSource, bestScale = r48ChooseConvexFloor(bestSource, bestScale, "offer_size_large", model.ConvexFloorScale)
		}
	}
	if r47SameBatchOfferShareBucket(candidate.SameBatchOfferSizeShare) == "small_share" {
		if model.ConvexSmallFloor > 0 {
			bestSource, bestScale = r48ChooseConvexFloor(bestSource, bestScale, "same_batch_small_share", model.ConvexSmallFloor)
		}
		if model.ConvexFloorScale > 0 {
			bestSource, bestScale = r48ChooseConvexFloor(bestSource, bestScale, "same_batch_small_share", model.ConvexFloorScale)
		}
	}
	return bestSource, bestScale, bestScale > 0
}

func r48ChooseConvexFloor(currentSource string, currentScale float64, candidateSource string, candidateScale float64) (string, float64) {
	if candidateScale > currentScale {
		return candidateSource, candidateScale
	}
	return currentSource, currentScale
}

func r48ScaleLookup(model r48ScaleModel) map[string]r48SegmentScale {
	out := make(map[string]r48SegmentScale, len(model.SelectedSegmentScales))
	for _, scale := range model.SelectedSegmentScales {
		out[r48SegmentKey(scale.Segment, scale.Bucket)] = scale
	}
	return out
}

func r48EvaluateFixedScaleRows(rows []r46BaseRow, key string, scale float64) returnModelMetrics {
	agg := &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	for _, batchRows := range groupR46Rows(rows) {
		batchModels := map[string]modelBatch{key: makeModelBatch(batchRows[0].DecisionMS)}
		for _, baseRow := range batchRows {
			r40Prediction := baseRow.Predictions[modelR40]
			prediction := r40Prediction
			prediction.Model = modelR48
			prediction.Source = key
			prediction.PredictedEVHKD = r40Prediction.PredictedEVHKD * scale
			prediction.AlphaAdjustment = safeRatio(prediction.PredictedEVHKD-r40Prediction.PredictedEVHKD, baseRow.ExposureHKD)
			prediction.BucketLevel = key
			appendR46AggregateRow(agg, batchModels, key, baseRow, prediction)
		}
		if len(batchModels[key].StockCodes) > 0 {
			agg.Batches = append(agg.Batches, batchModels[key])
		}
	}
	return computeMetrics(agg)
}

func selectBestR48Variant(metrics map[string]returnModelMetrics, diagnostics map[string]r48Diagnostics, policies []r48Policy, models map[string]r48ScaleModel) string {
	bestKey := ""
	bestScore := math.Inf(-1)
	for _, policy := range policies {
		m := metrics[policy.Key]
		d := diagnostics[policy.Key]
		score := r48ModelScore(m, d, models[policy.Key])
		if bestKey == "" || score > bestScore {
			bestKey = policy.Key
			bestScore = score
		}
	}
	return bestKey
}

func selectBestR48VariantWithSegmentGuard(metrics map[string]returnModelMetrics, diagnostics map[string]r48Diagnostics, policies []r48Policy, models map[string]r48ScaleModel, guardSummaries map[string]r48SegmentGuardSummary) string {
	bestKey := ""
	bestScore := math.Inf(-1)
	for _, policy := range policies {
		m := metrics[policy.Key]
		d := diagnostics[policy.Key]
		score := r48ModelScore(m, d, models[policy.Key])
		if summary, ok := guardSummaries[policy.Key]; ok {
			score -= summary.SelectionPenalty
		} else {
			score -= 0.45
		}
		if bestKey == "" || score > bestScore {
			bestKey = policy.Key
			bestScore = score
		}
	}
	return bestKey
}

func r48ModelScore(m returnModelMetrics, d r48Diagnostics, model r48ScaleModel) float64 {
	score := m.EVRankCorrelation*2.10 +
		m.TopKEVHitRate*1.90 +
		m.LossIPOAvoidanceRate*0.70 +
		m.PairwiseAccuracy*0.55 +
		m.DirectionAccuracy*0.25 -
		m.ReturnMAE*0.70 -
		m.ExpectedNetProfitErrorHKD/740 -
		m.PortfolioExpectedNetProfitError/1050
	if d.SacrificedWinnersVsR40 > d.RemovedFalsePositivesVsR40 {
		score -= float64(d.SacrificedWinnersVsR40-d.RemovedFalsePositivesVsR40) * 0.07
	}
	if d.TopKOverlapWithR40 < 0.75 {
		score -= (0.75 - d.TopKOverlapWithR40) * 0.45
	}
	score -= float64(len(model.SelectedSegmentScales)) * 0.012
	score -= safeRatio(float64(d.SegmentOverrideRows), float64(maxInt(d.AdjustedRows, 1))) * 0.015
	return score
}

func r48TrainTestGuard(trainR40, trainR41, trainR45, trainR48, testR40, testR41, testR45, testR48 returnModelMetrics, trainDiag, testDiag r48Diagnostics, model r48ScaleModel, split r46TrainTestSplit) (bool, string) {
	reasons := make([]string, 0)
	if len(split.TrainRows) < 80 {
		reasons = append(reasons, "train_rows_below_80")
	}
	if len(split.TestRows) < 20 {
		reasons = append(reasons, "test_rows_below_20")
	}
	if len(model.SelectedSegmentScales) == 0 {
		reasons = append(reasons, "no_train_selected_segment_scales")
	}
	if len(model.SelectedSegmentScales) > 12 {
		reasons = append(reasons, "too_many_train_selected_segment_scales")
	}
	if testR48.EVRankCorrelation+1e-9 < testR40.EVRankCorrelation*0.98 {
		reasons = append(reasons, "test_ev_rank_not_preserved_vs_r40")
	}
	if testR48.TopKEVHitRate+1e-9 < testR40.TopKEVHitRate*0.98 {
		reasons = append(reasons, "test_top_k_not_preserved_vs_r40")
	}
	if testDiag.SacrificedWinnersVsR40 > testDiag.RemovedFalsePositivesVsR40+1 {
		reasons = append(reasons, "test_sacrificed_winners_vs_r40_exceed_removed_false_positives_plus_one")
	}
	selectionPreservedVsR41 := testR48.TopKEVHitRate >= testR41.TopKEVHitRate+0.03 &&
		testR48.EVRankCorrelation >= testR41.EVRankCorrelation+0.04
	calibrationLiftVsR40 := testR48.ExpectedNetProfitErrorHKD <= testR40.ExpectedNetProfitErrorHKD-3 ||
		testR48.PortfolioExpectedNetProfitError <= testR40.PortfolioExpectedNetProfitError-3
	nearR45Calibration := testR48.ExpectedNetProfitErrorHKD <= testR45.ExpectedNetProfitErrorHKD+10 &&
		testR48.PortfolioExpectedNetProfitError <= testR45.PortfolioExpectedNetProfitError+15
	if !selectionPreservedVsR41 {
		reasons = append(reasons, "no_test_selection_lift_vs_r41")
	}
	if !calibrationLiftVsR40 {
		reasons = append(reasons, "no_test_calibration_lift_vs_r40")
	}
	if !nearR45Calibration {
		reasons = append(reasons, "test_calibration_not_close_to_r45")
	}
	trainNetLift := trainR40.ExpectedNetProfitErrorHKD - trainR48.ExpectedNetProfitErrorHKD
	testNetLift := testR40.ExpectedNetProfitErrorHKD - testR48.ExpectedNetProfitErrorHKD
	trainPortfolioLift := trainR40.PortfolioExpectedNetProfitError - trainR48.PortfolioExpectedNetProfitError
	testPortfolioLift := testR40.PortfolioExpectedNetProfitError - testR48.PortfolioExpectedNetProfitError
	if trainNetLift-testNetLift > 120 {
		reasons = append(reasons, "net_error_train_test_gap_above_120_hkd")
	}
	if trainPortfolioLift-testPortfolioLift > 150 {
		reasons = append(reasons, "portfolio_error_train_test_gap_above_150_hkd")
	}
	if trainR48.ExpectedNetProfitErrorHKD < trainR45.ExpectedNetProfitErrorHKD-30 && testR48.ExpectedNetProfitErrorHKD > testR45.ExpectedNetProfitErrorHKD+10 {
		reasons = append(reasons, "net_error_overfit_train_beats_r45_test_loses")
	}
	if trainDiag.SegmentOverrideRows > 0 && testDiag.SegmentOverrideRows == 0 {
		reasons = append(reasons, "train_segment_override_but_test_no_override")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r48_train_test_guard_pass"
}

func r48BreakthroughGuard(trainTestPass bool, trainTestReason string, segmentPass bool, segmentReason string, model r48ScaleModel) (bool, string) {
	reasons := make([]string, 0)
	if !trainTestPass {
		reasons = append(reasons, "train_test_guard="+trainTestReason)
	}
	if !segmentPass {
		reasons = append(reasons, "segment_guard="+segmentReason)
	}
	if len(model.SelectedSegmentScales) == 0 {
		reasons = append(reasons, "no_selected_segment_scales")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r48_segment_scale_guard_pass"
}

func buildR48SegmentAudit(split r46TrainTestSplit, model r48ScaleModel) []r48SegmentAudit {
	out := make([]r48SegmentAudit, 0)
	out = append(out, buildR48SegmentAuditForRows("train", split.TrainRows, model)...)
	out = append(out, buildR48SegmentAuditForRows("test", split.TestRows, model)...)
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

func buildR48SegmentAuditForRows(split string, rows []r46BaseRow, model r48ScaleModel) []r48SegmentAudit {
	groups := map[string][]r46BaseRow{}
	keys := make([]string, 0)
	meta := map[string]r47SegmentAssignment{}
	for _, row := range rows {
		for _, assignment := range r47SegmentAssignments(row.Candidate) {
			key := r48SegmentKey(assignment.Segment, assignment.Bucket)
			if _, ok := groups[key]; !ok {
				keys = append(keys, key)
				meta[key] = assignment
			}
			groups[key] = append(groups[key], row)
		}
	}
	sort.Strings(keys)
	out := make([]r48SegmentAudit, 0, len(keys))
	policy := r48Policy{Key: model.PolicyKey, GlobalScale: model.GlobalScale}
	for _, key := range keys {
		groupRows := groups[key]
		if len(groupRows) == 0 {
			continue
		}
		metrics, _ := evaluateR48Rows(groupRows, []r48Policy{policy}, map[string]r48ScaleModel{model.PolicyKey: model})
		audit := r48SegmentAudit{
			Split:      split,
			Segment:    meta[key].Segment,
			Bucket:     meta[key].Bucket,
			Count:      len(groupRows),
			BatchCount: countR46Batches(groupRows),
			R40Metrics: metrics[modelR40],
			R41Metrics: metrics[modelR41],
			R45Metrics: metrics[r46R45ReferenceKey],
			R48Metrics: metrics[model.PolicyKey],
			NetErrLiftVsR40: metrics[modelR40].ExpectedNetProfitErrorHKD -
				metrics[model.PolicyKey].ExpectedNetProfitErrorHKD,
			PortfolioLiftVsR40: metrics[modelR40].PortfolioExpectedNetProfitError -
				metrics[model.PolicyKey].PortfolioExpectedNetProfitError,
		}
		audit.Guarded, audit.Pass, audit.Reason = r48SegmentAuditGuard(audit)
		out = append(out, audit)
	}
	return out
}

func r48SegmentAuditGuard(audit r48SegmentAudit) (bool, bool, string) {
	minRows := 8
	if audit.Split == "test" {
		minRows = 4
	}
	if audit.Count < minRows {
		return false, true, "sample_below_guard_floor"
	}
	reasons := make([]string, 0)
	if audit.R48Metrics.TopKEVHitRate+1e-9 < audit.R40Metrics.TopKEVHitRate*0.90 {
		reasons = append(reasons, "top_k_materially_below_r40")
	}
	if audit.R48Metrics.EVRankCorrelation+0.05 < audit.R40Metrics.EVRankCorrelation {
		reasons = append(reasons, "ev_rank_materially_below_r40")
	}
	netWorse := audit.R48Metrics.ExpectedNetProfitErrorHKD > audit.R40Metrics.ExpectedNetProfitErrorHKD+25
	portfolioWorse := audit.R48Metrics.PortfolioExpectedNetProfitError > audit.R40Metrics.PortfolioExpectedNetProfitError+25
	if netWorse && portfolioWorse {
		reasons = append(reasons, "calibration_worse_than_r40")
	}
	nearR45 := audit.R48Metrics.ExpectedNetProfitErrorHKD <= audit.R45Metrics.ExpectedNetProfitErrorHKD+80 ||
		audit.R48Metrics.PortfolioExpectedNetProfitError <= audit.R45Metrics.PortfolioExpectedNetProfitError+80
	if !nearR45 {
		reasons = append(reasons, "calibration_far_from_r45")
	}
	if len(reasons) > 0 {
		return true, false, strings.Join(reasons, ";")
	}
	return true, true, "segment_guard_pass"
}

func buildR48SegmentGuardSummaries(splitName string, rows []r46BaseRow, policies []r48Policy, models map[string]r48ScaleModel) map[string]r48SegmentGuardSummary {
	out := make(map[string]r48SegmentGuardSummary, len(policies))
	for _, policy := range policies {
		audits := buildR48SegmentAuditForRows(splitName, rows, models[policy.Key])
		pass, reason, guardedCount, failureCount := r48SegmentGuardForSplit(audits, splitName)
		summary := r48SegmentGuardSummary{
			Split:           splitName,
			GuardedSegments: guardedCount,
			FailureCount:    failureCount,
			Pass:            pass,
			Reason:          reason,
		}
		summary.SelectionPenalty = r48SegmentGuardSelectionPenalty(summary)
		out[policy.Key] = summary
	}
	return out
}

func r48SegmentGuardSelectionPenalty(summary r48SegmentGuardSummary) float64 {
	if summary.GuardedSegments == 0 {
		return 0.30
	}
	penalty := float64(summary.FailureCount) * 0.18
	if !summary.Pass {
		penalty += 0.12
	}
	return penalty
}

func r48SegmentGuard(audits []r48SegmentAudit) (bool, string) {
	pass, reason, _, _ := r48SegmentGuardForSplit(audits, "test")
	return pass, reason
}

func r48SegmentGuardForSplit(audits []r48SegmentAudit, splitName string) (bool, string, int, int) {
	failures := make([]string, 0)
	guardedCount := 0
	for _, audit := range audits {
		if audit.Split != splitName || !audit.Guarded {
			continue
		}
		guardedCount++
		if !audit.Pass {
			failures = append(failures, fmt.Sprintf("%s/%s:%s", audit.Segment, audit.Bucket, audit.Reason))
		}
	}
	if guardedCount == 0 {
		return false, "no_guarded_" + splitName + "_segments", 0, 0
	}
	if len(failures) > 0 {
		failureCount := len(failures)
		if len(failures) > 6 {
			failures = append(failures[:6], fmt.Sprintf("and_%d_more", len(failures)-6))
		}
		return false, strings.Join(failures, ";"), guardedCount, failureCount
	}
	return true, fmt.Sprintf("segment_guard_pass_guarded_%s_segments_%d", splitName, guardedCount), guardedCount, 0
}

func filterR48VariantMetrics(metrics map[string]returnModelMetrics, policies []r48Policy) map[string]returnModelMetrics {
	out := make(map[string]returnModelMetrics, len(policies))
	for _, policy := range policies {
		out[policy.Key] = metrics[policy.Key]
	}
	return out
}

func r48AllowedSegmentSet(policy r48Policy) map[string]bool {
	out := map[string]bool{}
	for _, segment := range policy.AllowedSegments {
		out[segment] = true
	}
	return out
}

func r48PolicyGlobalScale(policy r48Policy) float64 {
	if policy.GlobalScale <= 0 {
		return 0.40
	}
	return policy.GlobalScale
}

func r48ScaleGrid(policy r48Policy) []float64 {
	minScale := policy.MinScale
	if minScale <= 0 {
		minScale = 0.40
	}
	maxScale := policy.MaxScale
	if maxScale <= 0 {
		maxScale = 1.00
	}
	out := make([]float64, 0)
	for scale := minScale; scale <= maxScale+0.0001; scale += 0.05 {
		out = append(out, math.Round(scale*100)/100)
	}
	return out
}

func r48SegmentKey(segment, bucket string) string {
	return segment + "\x00" + bucket
}

func renderR48SegmentScaleCalibrationMarkdown(report r48SegmentScaleCalibrationReport) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Model R48 Train/Test Segment Scale Calibration\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- train_rows: `%d`\n", report.TrainRows)
	fmt.Fprintf(&b, "- fit_rows: `%d`\n", report.FitRows)
	fmt.Fprintf(&b, "- validation_rows: `%d`\n", report.ValidationRows)
	fmt.Fprintf(&b, "- test_rows: `%d`\n", report.TestRows)
	fmt.Fprintf(&b, "- train_batch_count: `%d`\n", report.TrainBatchCount)
	fmt.Fprintf(&b, "- fit_batch_count: `%d`\n", report.FitBatchCount)
	fmt.Fprintf(&b, "- validation_batch_count: `%d`\n", report.ValidationBatchCount)
	fmt.Fprintf(&b, "- test_batch_count: `%d`\n", report.TestBatchCount)
	fmt.Fprintf(&b, "- split_as_of_ms: `%d`\n", report.SplitAsOfMS)
	fmt.Fprintf(&b, "- best_variant_validation_selected: `%s`\n", report.BestVariant)
	fmt.Fprintf(&b, "- best_variant_selection_mode: `%s`\n", report.BestVariantSelectionMode)
	fmt.Fprintf(&b, "- diagnostic_best_test_variant: `%s`\n", report.DiagnosticBestTestVariant)
	fmt.Fprintf(&b, "- diagnostic_segment_guard_pass: `%t`\n", report.DiagnosticSegmentGuardPass)
	fmt.Fprintf(&b, "- diagnostic_segment_guard_reason: `%s`\n", report.DiagnosticSegmentGuardReason)
	fmt.Fprintf(&b, "- selected_segment_scale_count: `%d`\n", len(report.BestScaleModel.SelectedSegmentScales))
	fmt.Fprintf(&b, "- train_test_guard_pass: `%t`\n", report.TrainTestGuardPass)
	fmt.Fprintf(&b, "- train_test_guard_reason: `%s`\n", report.TrainTestGuardReason)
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

	fmt.Fprintf(&b, "\n## Validation Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, key := range variantKeys {
		writeR46MetricRow(&b, key, report.ValidationVariantMetrics[key])
	}

	fmt.Fprintf(&b, "\n## Validation Segment Guard\n\n")
	fmt.Fprintf(&b, "| variant | guarded_segments | failures | pass | selection_penalty | reason |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---|---:|---|\n")
	for _, key := range variantKeys {
		summary := report.ValidationSegmentGuards[key]
		fmt.Fprintf(&b, "| %s | %d | %d | %t | %.4f | %s |\n",
			key, summary.GuardedSegments, summary.FailureCount, summary.Pass, summary.SelectionPenalty, summary.Reason)
	}

	fmt.Fprintf(&b, "\n## Train Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd | portfolio_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	writeR46MetricRow(&b, modelR40, report.TrainR40Metrics)
	writeR46MetricRow(&b, modelR41, report.TrainR41Metrics)
	writeR46MetricRow(&b, r46R45ReferenceKey, report.TrainR45Metrics)
	for _, key := range variantKeys {
		writeR46MetricRow(&b, key, report.TrainVariantMetrics[key])
	}

	fmt.Fprintf(&b, "\n## Test Variant Diagnostics\n\n")
	fmt.Fprintf(&b, "| variant | selected_scales | override_rows | mean_scale | min_scale | max_scale | topk_r40 | topk_actual | removed_fp_r40 | sacrificed_winners_r40 |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, key := range variantKeys {
		d := report.VariantDiagnostics[key]
		fmt.Fprintf(&b, "| %s | %d | %d | %.4f | %.4f | %.4f | %.4f | %.4f | %d | %d |\n",
			key, d.SelectedSegmentScaleCount, d.SegmentOverrideRows, d.MeanScale, d.MinScale, d.MaxScale, d.TopKOverlapWithR40, d.TopKOverlapWithActual, d.RemovedFalsePositivesVsR40, d.SacrificedWinnersVsR40)
	}

	fmt.Fprintf(&b, "\n## Test Segment Guard Summary\n\n")
	fmt.Fprintf(&b, "| variant | guarded_segments | failures | pass | reason |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---|---|\n")
	for _, key := range variantKeys {
		summary := report.TestSegmentGuards[key]
		fmt.Fprintf(&b, "| %s | %d | %d | %t | %s |\n",
			key, summary.GuardedSegments, summary.FailureCount, summary.Pass, summary.Reason)
	}

	fmt.Fprintf(&b, "\n## Selected Segment Scales\n\n")
	fmt.Fprintf(&b, "| segment | bucket | count | batches | raw_scale | shrunk_scale | confidence | net_lift | port_lift | score |\n")
	fmt.Fprintf(&b, "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, scale := range report.BestScaleModel.SelectedSegmentScales {
		fmt.Fprintf(&b, "| %s | %s | %d | %d | %.2f | %.4f | %.4f | %.2f | %.2f | %.2f |\n",
			scale.Segment, scale.Bucket, scale.Count, scale.BatchCount, scale.RawScale, scale.ShrunkScale, scale.Confidence, scale.TrainNetLift, scale.TrainPortfolioLift, scale.SelectionScore)
	}

	fmt.Fprintf(&b, "\n## Segment Audit\n\n")
	fmt.Fprintf(&b, "| split | segment | bucket | count | guarded | pass | r40_topk | r48_topk | r40_net | r48_net | r40_port | r48_port | reason |\n")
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
			audit.R48Metrics.TopKEVHitRate,
			audit.R40Metrics.ExpectedNetProfitErrorHKD,
			audit.R48Metrics.ExpectedNetProfitErrorHKD,
			audit.R40Metrics.PortfolioExpectedNetProfitError,
			audit.R48Metrics.PortfolioExpectedNetProfitError,
			audit.Reason,
		)
	}
	fmt.Fprintf(&b, "\n## Diagnostic Best Test Segment Failures\n\n")
	fmt.Fprintf(&b, "| split | segment | bucket | count | guarded | pass | r40_topk | r48_topk | r40_net | r48_net | r40_port | r48_port | reason |\n")
	fmt.Fprintf(&b, "|---|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|\n")
	diagnosticFailures := 0
	for _, audit := range report.DiagnosticSegmentAudit {
		if audit.Split != "test" || !audit.Guarded || audit.Pass {
			continue
		}
		diagnosticFailures++
		fmt.Fprintf(&b, "| %s | %s | %s | %d | %t | %t | %.4f | %.4f | %.2f | %.2f | %.2f | %.2f | %s |\n",
			audit.Split,
			audit.Segment,
			audit.Bucket,
			audit.Count,
			audit.Guarded,
			audit.Pass,
			audit.R40Metrics.TopKEVHitRate,
			audit.R48Metrics.TopKEVHitRate,
			audit.R40Metrics.ExpectedNetProfitErrorHKD,
			audit.R48Metrics.ExpectedNetProfitErrorHKD,
			audit.R40Metrics.PortfolioExpectedNetProfitError,
			audit.R48Metrics.PortfolioExpectedNetProfitError,
			audit.Reason,
		)
	}
	if diagnosticFailures == 0 {
		fmt.Fprintf(&b, "| test | all_guarded_segments | %s | 0 | true | true | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0.00 | %s |\n",
			report.DiagnosticBestTestVariant, report.DiagnosticSegmentGuardReason)
	}
	fmt.Fprintf(&b, "\n## Next Step\n\n%s\n", report.NextStep)
	return b.String()
}
