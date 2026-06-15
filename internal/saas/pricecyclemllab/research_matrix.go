package pricecyclemllab

import (
	"context"
	"errors"
	"math"
	"sort"
	"strings"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/pricecycleml"
)

const (
	ResearchMatrixVerdictDiagnosticOnly = "diagnostic_only_no_promote"

	researchFeatureSetAll           = "all_features"
	researchFeatureSetCycleOnly     = "cycle_only"
	researchFeatureSetCycleTrend    = "cycle_trend"
	researchFeatureSetCycleDrawdown = "cycle_drawdown"
	researchFeatureSetCycleMomentum = "cycle_momentum"
)

type ResearchMatrixReport struct {
	SchemaVersion       int                   `json:"schema_version"`
	StrategyID          string                `json:"strategy_id"`
	Symbol              string                `json:"symbol"`
	Interval            string                `json:"interval"`
	CreatedAt           string                `json:"created_at"`
	GeneratedAt         string                `json:"generated_at"`
	ModelMetadata       ModelMetadata         `json:"model_metadata"`
	DataPolicy          string                `json:"data_policy"`
	ExecutionMode       string                `json:"execution_mode"`
	NormalizationPolicy string                `json:"normalization_policy"`
	ReplayMode          string                `json:"replay_mode"`
	BaselineRun         string                `json:"baseline_run"`
	Summary             ResearchMatrixSummary `json:"summary"`
	Runs                []ResearchMatrixRun   `json:"runs"`
	Notes               []string              `json:"notes,omitempty"`
}

type ResearchMatrixSummary struct {
	BestRun         string                         `json:"best_run"`
	WorstRun        string                         `json:"worst_run"`
	BestFeatureSet  string                         `json:"best_feature_set"`
	Verdict         string                         `json:"verdict"`
	CandidateReview *ResearchMatrixCandidateReview `json:"candidate_review,omitempty"`
	Notes           []string                       `json:"notes,omitempty"`
}

type ResearchMatrixCandidateReview struct {
	CandidateRun                   string   `json:"candidate_run"`
	CandidateStatus                string   `json:"candidate_status"`
	LabelMode                      string   `json:"label_mode"`
	FeatureSet                     string   `json:"feature_set"`
	WFOMeanROIDelta                float64  `json:"wfo_mean_roi_delta"`
	WFOMeanMARDelta                float64  `json:"wfo_mean_mar_delta"`
	NegativeControlsPassed         bool     `json:"negative_controls_passed"`
	NoLookaheadPassed              bool     `json:"no_lookahead_passed"`
	FeatureAuditPassed             bool     `json:"feature_audit_passed"`
	ScoreUtilityStatus             string   `json:"score_utility_status,omitempty"`
	ScoreUtilityPrimarySignal      string   `json:"score_utility_primary_signal,omitempty"`
	ScoreUtilityGateRecommendation string   `json:"score_utility_gate_recommendation,omitempty"`
	PrimaryFailure                 string   `json:"primary_failure,omitempty"`
	NextAction                     string   `json:"next_action"`
	Reason                         []string `json:"reason,omitempty"`
}

type ResearchMatrixRun struct {
	Name                   string                            `json:"name"`
	LabelMode              string                            `json:"label_mode"`
	FeatureSet             string                            `json:"feature_set"`
	ModelType              string                            `json:"model_type"`
	ModelFamily            string                            `json:"model_family"`
	IsDeepModel            bool                              `json:"is_deep_model"`
	IncludedTCNFeatures    int                               `json:"included_tcn_features"`
	IncludedPatchFeatures  int                               `json:"included_patch_features"`
	TotalTCNFeatures       int                               `json:"total_tcn_features"`
	TotalPatchFeatures     int                               `json:"total_patch_features"`
	TrainRows              int                               `json:"train_rows"`
	ValidationRows         int                               `json:"validation_rows"`
	TCNValidationMAE       float64                           `json:"tcn_validation_mae"`
	PatchTSTValidationMAE  float64                           `json:"patchtst_validation_mae"`
	EvalStartMS            int64                             `json:"eval_start_ms"`
	RuleOnly               ReplayMetricView                  `json:"rule_only"`
	ModelReplay            ReplayMetricView                  `json:"model_replay"`
	ROIDelta               float64                           `json:"roi_delta"`
	MARDelta               float64                           `json:"mar_delta"`
	MaxDDDelta             float64                           `json:"max_dd_delta"`
	TurnoverDelta          float64                           `json:"turnover_delta"`
	NegativeControlsPassed bool                              `json:"negative_controls_passed"`
	NegativeControlFailed  []string                          `json:"negative_control_failed,omitempty"`
	ControlAttribution     *ResearchMatrixControlAttribution `json:"control_attribution,omitempty"`
	ScoreUtility           ResearchMatrixScoreUtility        `json:"score_utility"`
	WalkForward            ResearchMatrixWalkForwardSummary  `json:"walk_forward"`
	RegimeBreakdowns       []ResearchMatrixRegimeBreakdown   `json:"regime_breakdowns,omitempty"`
	IsCandidate            bool                              `json:"is_candidate"`
	NoLookaheadPassed      bool                              `json:"no_lookahead_passed"`
	FeatureAuditPassed     bool                              `json:"feature_audit_passed"`
	Verdict                string                            `json:"verdict"`
}

type ResearchMatrixWalkForwardSummary struct {
	FoldCount                 int                     `json:"fold_count"`
	MeanROIDelta              float64                 `json:"mean_roi_delta"`
	MedianROIDelta            float64                 `json:"median_roi_delta"`
	PositiveROIDeltaFoldRatio float64                 `json:"positive_roi_delta_fold_ratio"`
	MeanMARDelta              float64                 `json:"mean_mar_delta"`
	PositiveMARDeltaFoldRatio float64                 `json:"positive_mar_delta_fold_ratio"`
	MeanMaxDDDelta            float64                 `json:"mean_max_dd_delta"`
	WorstFold                 string                  `json:"worst_fold,omitempty"`
	WorstFoldROIDelta         float64                 `json:"worst_fold_roi_delta"`
	AggregateVerdict          string                  `json:"aggregate_verdict"`
	Folds                     []WalkForwardFoldResult `json:"folds,omitempty"`
}

type ResearchMatrixRegimeBreakdown struct {
	Year             int     `json:"year"`
	RegimeHint       string  `json:"regime_hint"`
	Start            string  `json:"start"`
	End              string  `json:"end"`
	SampleDays       int     `json:"sample_days"`
	RuleROI          float64 `json:"rule_roi"`
	ModelROI         float64 `json:"model_roi"`
	ROIDelta         float64 `json:"roi_delta"`
	AvgPositionDelta float64 `json:"avg_position_delta"`
	TurnoverDelta    float64 `json:"turnover_delta"`
}

type ResearchMatrixControlAttribution struct {
	Status                         string             `json:"status"`
	PrimaryFailure                 string             `json:"primary_failure,omitempty"`
	FailureReason                  []string           `json:"failure_reason,omitempty"`
	FailedControls                 []string           `json:"failed_controls,omitempty"`
	ControlsBeaten                 int                `json:"controls_beaten"`
	ControlsTotal                  int                `json:"controls_total"`
	RawControlsBeaten              int                `json:"raw_controls_beaten"`
	RawControlsTotal               int                `json:"raw_controls_total"`
	ScheduleControlsBeaten         int                `json:"schedule_controls_beaten"`
	ScheduleControlsTotal          int                `json:"schedule_controls_total"`
	ModelVsShuffled                ControlComparison  `json:"model_vs_shuffled"`
	ModelVsLagged                  ControlComparison  `json:"model_vs_lagged"`
	ModelVsNeutral                 ControlComparison  `json:"model_vs_neutral"`
	ModelVsScheduleMatchedShuffled *ControlComparison `json:"model_vs_schedule_matched_shuffled,omitempty"`
	ModelVsScheduleMatchedLagged   *ControlComparison `json:"model_vs_schedule_matched_lagged,omitempty"`
	ModelVsScheduleMatchedNeutral  *ControlComparison `json:"model_vs_schedule_matched_neutral,omitempty"`
	ModelAvgPositionDeltaVsRule    float64            `json:"model_avg_position_delta_vs_rule"`
	ModelTimeInMarketDeltaVsRule   float64            `json:"model_time_in_market_delta_vs_rule"`
	ModelTurnoverDeltaVsRule       float64            `json:"model_turnover_delta_vs_rule"`
	ExposureExplainsReplay         bool               `json:"exposure_explains_replay"`
	ScheduleExplainsReplay         bool               `json:"schedule_explains_replay"`
	TemporalOrderRequired          bool               `json:"temporal_order_required"`
}

type ResearchMatrixScoreUtility struct {
	Status                    string                          `json:"status"`
	ValidationMode            string                          `json:"validation_mode"`
	PrimarySignal             string                          `json:"primary_signal,omitempty"`
	SampleCount               int                             `json:"sample_count"`
	EdgeReturn30RankCorr      float64                         `json:"edge_return_30_rank_corr"`
	EdgeReturn90RankCorr      float64                         `json:"edge_return_90_rank_corr"`
	RiskDrawdown90RankCorr    float64                         `json:"risk_drawdown_90_rank_corr"`
	TopVsBottom90ReturnSpread float64                         `json:"top_vs_bottom_90_return_spread"`
	TopVsBottomDD90Spread     float64                         `json:"top_vs_bottom_dd90_spread"`
	MonotonicEdgeBins         bool                            `json:"monotonic_edge_bins"`
	MonotonicRiskBins         bool                            `json:"monotonic_risk_bins"`
	GateRecommendation        string                          `json:"gate_recommendation"`
	FailureReason             []string                        `json:"failure_reason,omitempty"`
	Bins                      []ResearchMatrixScoreUtilityBin `json:"bins,omitempty"`
}

type ResearchMatrixScoreUtilityBin struct {
	Name             string  `json:"name"`
	Samples          int     `json:"samples"`
	AvgEdge          float64 `json:"avg_edge"`
	AvgRiskScore     float64 `json:"avg_risk_score"`
	AvgConfidence    float64 `json:"avg_confidence"`
	AvgPredResidual  float64 `json:"avg_pred_residual"`
	AvgNext30DReturn float64 `json:"avg_next_30d_return"`
	AvgNext90DReturn float64 `json:"avg_next_90d_return"`
	AvgForwardDD90   float64 `json:"avg_forward_dd_90d"`
}

type researchMatrixSpec struct {
	name       string
	labelMode  string
	featureSet string
}

// BuildResearchMatrix runs a diagnostic-only matrix over label modes and OHLC/cycle feature families.
// It keeps the current Go surrogate model shape intact and uses feature masking for ablations.
func BuildResearchMatrix(ctx context.Context, symbol, interval string, rows []store.KLine, strategyConfig pricecycleml.Config, params pricecycleml.Params, datasetCfg DatasetConfig, trainerCfg TrainerConfig) (ResearchMatrixReport, error) {
	datasetCfg = normalizeDatasetConfig(datasetCfg)
	trainerCfg = normalizeTrainerConfig(trainerCfg)
	if len(rows) == 0 {
		return ResearchMatrixReport{}, errors.New("no klines available for research matrix")
	}
	now := time.Now().UTC().Format(time.RFC3339)
	report := ResearchMatrixReport{
		SchemaVersion:       1,
		StrategyID:          StrategyID,
		Symbol:              symbol,
		Interval:            interval,
		CreatedAt:           now,
		GeneratedAt:         now,
		DataPolicy:          DataPolicyBTCOHLCCycleOnly,
		ExecutionMode:       ExecutionModeNextBarOpen,
		NormalizationPolicy: "chronological_train_standardizer_only",
		ReplayMode:          ReplayModeWalkForward,
		BaselineRun:         "teacher_blend_all_features",
		Notes: []string{
			"diagnostic-only matrix; no gene promotion is written",
			"TCN/PatchTST labels are Go linear surrogates, not PyTorch deep models",
			"inputs are restricted to BTC daily OHLC and cycle-derived features",
		},
	}

	for _, spec := range researchMatrixSpecs() {
		run, err := buildResearchMatrixRun(ctx, symbol, interval, rows, strategyConfig, params, datasetCfg, trainerCfg, spec)
		if err != nil {
			return ResearchMatrixReport{}, err
		}
		if report.ModelMetadata.ModelType == "" {
			report.ModelMetadata = ModelMetadata{
				ModelType:         run.ModelType,
				ModelFamily:       run.ModelFamily,
				IsDeepModel:       run.IsDeepModel,
				TrainingObjective: spec.labelMode,
				DataPolicy:        DataPolicyBTCOHLCCycleOnly,
				GeneratedAt:       now,
				Version:           "research_matrix_v1",
			}
		}
		report.Runs = append(report.Runs, run)
	}
	report.Summary = summarizeResearchMatrix(report.Runs, report.BaselineRun)
	markResearchMatrixCandidate(&report)
	return report, nil
}

func researchMatrixSpecs() []researchMatrixSpec {
	return []researchMatrixSpec{
		{name: "teacher_blend_all_features", labelMode: LabelModeTeacherBlend, featureSet: researchFeatureSetAll},
		{name: "teacher_blend_cycle_only", labelMode: LabelModeTeacherBlend, featureSet: researchFeatureSetCycleOnly},
		{name: "teacher_blend_cycle_trend", labelMode: LabelModeTeacherBlend, featureSet: researchFeatureSetCycleTrend},
		{name: "teacher_blend_cycle_drawdown", labelMode: LabelModeTeacherBlend, featureSet: researchFeatureSetCycleDrawdown},
		{name: "teacher_blend_cycle_momentum", labelMode: LabelModeTeacherBlend, featureSet: researchFeatureSetCycleMomentum},
		{name: "future_outcomes_all_features", labelMode: LabelModeFutureOutcomes, featureSet: researchFeatureSetAll},
	}
}

func buildResearchMatrixRun(ctx context.Context, symbol, interval string, rows []store.KLine, strategyConfig pricecycleml.Config, params pricecycleml.Params, baseDatasetCfg DatasetConfig, trainerCfg TrainerConfig, spec researchMatrixSpec) (ResearchMatrixRun, error) {
	datasetCfg := baseDatasetCfg
	datasetCfg.LabelMode = spec.labelMode
	dataset, err := BuildDatasetFromKLines(symbol, interval, rows, strategyConfig, datasetCfg)
	if err != nil {
		return ResearchMatrixRun{}, err
	}
	dataset = maskDatasetFeatures(dataset, spec.featureSet)
	bundle, err := TrainBundle(dataset, trainerCfg)
	if err != nil {
		return ResearchMatrixRun{}, err
	}
	points, err := BuildFeaturePointsFromKLines(rows, strategyConfig, datasetCfg)
	if err != nil {
		return ResearchMatrixRun{}, err
	}
	points = maskFeaturePoints(points, dataset, spec.featureSet)
	series, err := PredictScoreSeries(bundle, points)
	if err != nil {
		return ResearchMatrixRun{}, err
	}
	evalStartMS := replayEvalStartMS(dataset, bundle)
	bars := barsFromKLines(rows)
	ruleOnly, err := backtest.RunPriceCycleMLBacktest(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin)
	if err != nil {
		return ResearchMatrixRun{}, err
	}
	modelReplay, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, runtimeScoresByDecisionOpenTime(series, evalStartMS))
	if err != nil {
		return ResearchMatrixRun{}, err
	}
	negativeControls, err := buildNegativeControls(ctx, bars, evalStartMS, params, series, ruleOnly, modelReplay)
	if err != nil {
		return ResearchMatrixRun{}, err
	}
	walkForward, err := buildResearchMatrixWalkForward(ctx, symbol, interval, rows, strategyConfig, params, datasetCfg, trainerCfg, spec)
	if err != nil {
		return ResearchMatrixRun{}, err
	}
	ruleView := replayMetricView(ruleOnly)
	modelView := replayMetricView(modelReplay)
	tcn := bundle.Models[ModelKeyTCN]
	patch := bundle.Models[ModelKeyPatchTST]
	out := ResearchMatrixRun{
		Name:                   spec.name,
		LabelMode:              spec.labelMode,
		FeatureSet:             spec.featureSet,
		ModelType:              bundle.Metadata.ModelType,
		ModelFamily:            bundle.Metadata.ModelFamily,
		IsDeepModel:            bundle.Metadata.IsDeepModel,
		IncludedTCNFeatures:    includedFeatureCount(dataset.TCNFeatureNames, spec.featureSet),
		IncludedPatchFeatures:  includedFeatureCount(dataset.PatchTSTFeatureNames, spec.featureSet),
		TotalTCNFeatures:       len(dataset.TCNFeatureNames),
		TotalPatchFeatures:     len(dataset.PatchTSTFeatureNames),
		TrainRows:              tcn.TrainRows,
		ValidationRows:         tcn.ValidationRows,
		TCNValidationMAE:       tcn.Metrics.MeanValidationMAE,
		PatchTSTValidationMAE:  patch.Metrics.MeanValidationMAE,
		EvalStartMS:            evalStartMS,
		RuleOnly:               ruleView,
		ModelReplay:            modelView,
		ROIDelta:               modelView.ROI - ruleView.ROI,
		MARDelta:               modelView.MAR - ruleView.MAR,
		MaxDDDelta:             modelView.MaxDrawdown - ruleView.MaxDrawdown,
		TurnoverDelta:          modelView.Turnover - ruleView.Turnover,
		NegativeControlsPassed: negativeControls != nil && negativeControls.Passed,
		NegativeControlFailed:  researchNegativeControlFailures(negativeControls),
		ControlAttribution:     buildResearchControlAttribution(negativeControls),
		ScoreUtility:           buildResearchScoreUtility(bars, series, evalStartMS),
		WalkForward:            walkForward,
		RegimeBreakdowns:       buildResearchRegimeBreakdowns(rows, evalStartMS, ruleOnly, modelReplay),
		NoLookaheadPassed:      validateScoreSeriesNoLookahead(series, evalStartMS) && researchWalkForwardNoLookaheadPassed(walkForward),
		FeatureAuditPassed:     AuditDatasetFeaturePolicy(dataset),
		Verdict:                PromoteStatusReject,
	}
	out.Verdict = researchRunVerdict(out)
	return out, nil
}

func buildResearchMatrixWalkForward(ctx context.Context, symbol, interval string, rows []store.KLine, strategyConfig pricecycleml.Config, params pricecycleml.Params, datasetCfg DatasetConfig, trainerCfg TrainerConfig, spec researchMatrixSpec) (ResearchMatrixWalkForwardSummary, error) {
	years := klineYears(rows)
	report := &WalkForwardReplay{
		Mode:             walkForwardModeExpanding,
		AggregateVerdict: PromoteStatusWatchlist,
	}
	if len(years) < 2 {
		return researchWalkForwardSummary(report), nil
	}
	maxHorizonDays := maxInt(datasetCfg.Horizons.ShortBars, datasetCfg.Horizons.MediumBars, datasetCfg.Horizons.LongBars)
	for _, testYear := range years[1:] {
		trainRows := rowsBeforeYear(rows, testYear)
		testRows := rowsInYear(rows, testYear)
		if len(testRows) == 0 {
			continue
		}
		purgedTrainRows := purgeTrainRowsForLabelHorizon(trainRows, testRows[0].OpenTime, maxHorizonDays)
		minTrainRows := datasetCfg.WarmupBars + maxHorizonDays + 20
		if len(purgedTrainRows) < minTrainRows {
			continue
		}
		dataset, err := BuildDatasetFromKLines(symbol, interval, purgedTrainRows, strategyConfig, datasetCfg)
		if err != nil {
			continue
		}
		dataset = maskDatasetFeatures(dataset, spec.featureSet)
		bundle, err := TrainBundle(dataset, trainerCfg)
		if err != nil {
			continue
		}
		allRows := rowsThroughTime(rows, testRows[len(testRows)-1].OpenTime)
		points, err := BuildFeaturePointsFromKLines(allRows, strategyConfig, datasetCfg)
		if err != nil {
			continue
		}
		points = maskFeaturePoints(points, dataset, spec.featureSet)
		series, err := PredictScoreSeries(bundle, points)
		if err != nil {
			continue
		}
		for i := range series.Points {
			series.Points[i].AsOf.FoldID = foldID(testYear)
		}
		bars := barsFromKLines(allRows)
		testStartMS := testRows[0].OpenTime
		ruleOnly, err := backtest.RunPriceCycleMLBacktest(ctx, bars, testStartMS, params, defaultReplayLotStep, defaultReplayLotMin)
		if err != nil {
			return ResearchMatrixWalkForwardSummary{}, err
		}
		modelReplay, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, testStartMS, params, defaultReplayLotStep, defaultReplayLotMin, runtimeScoresByDecisionOpenTime(series, testStartMS))
		if err != nil {
			return ResearchMatrixWalkForwardSummary{}, err
		}
		ruleView := replayMetricView(ruleOnly)
		modelView := replayMetricView(modelReplay)
		report.Folds = append(report.Folds, WalkForwardFoldResult{
			FoldID:             foldID(testYear),
			Mode:               walkForwardModeExpanding,
			TrainStart:         dayString(purgedTrainRows[0].OpenTime),
			TrainEnd:           dayString(purgedTrainRows[len(purgedTrainRows)-1].OpenTime),
			TestStart:          dayString(testRows[0].OpenTime),
			TestEnd:            dayString(testRows[len(testRows)-1].OpenTime),
			TrainSamples:       len(dataset.Rows),
			TestSamples:        len(testRows),
			RuleROI:            ruleView.ROI,
			ModelROI:           modelView.ROI,
			ROIDelta:           modelView.ROI - ruleView.ROI,
			RuleMaxDD:          ruleView.MaxDrawdown,
			ModelMaxDD:         modelView.MaxDrawdown,
			MaxDDDelta:         modelView.MaxDrawdown - ruleView.MaxDrawdown,
			RuleMAR:            ruleView.MAR,
			ModelMAR:           modelView.MAR,
			MARDelta:           modelView.MAR - ruleView.MAR,
			RuleTurnover:       ruleView.Turnover,
			ModelTurnover:      modelView.Turnover,
			TurnoverDelta:      modelView.Turnover - ruleView.Turnover,
			ModelBeatsRuleROI:  modelView.ROI > ruleView.ROI,
			ModelBeatsRuleMAR:  modelView.MAR > ruleView.MAR,
			ModelNotWorseDD:    modelView.MaxDrawdown <= ruleView.MaxDrawdown*1.10+1e-9,
			AsOfTrainEndTimeMS: bundle.TrainEndMS,
		})
	}
	attachWalkForwardAggregates(report)
	return researchWalkForwardSummary(report), nil
}

func researchWalkForwardSummary(report *WalkForwardReplay) ResearchMatrixWalkForwardSummary {
	out := ResearchMatrixWalkForwardSummary{
		AggregateVerdict: PromoteStatusWatchlist,
	}
	if report == nil {
		return out
	}
	out.FoldCount = len(report.Folds)
	out.MeanROIDelta = report.MeanROIDelta
	out.MedianROIDelta = report.MedianROIDelta
	out.PositiveROIDeltaFoldRatio = report.PositiveROIDeltaFoldRatio
	out.MeanMARDelta = report.MeanMARDelta
	out.PositiveMARDeltaFoldRatio = report.PositiveMARDeltaFoldRatio
	out.MeanMaxDDDelta = report.MeanMaxDDDelta
	out.WorstFoldROIDelta = report.WorstFoldROIDelta
	out.AggregateVerdict = report.AggregateVerdict
	out.Folds = report.Folds
	if len(report.Folds) > 0 {
		worst := report.Folds[0]
		for _, fold := range report.Folds[1:] {
			if fold.ROIDelta < worst.ROIDelta {
				worst = fold
			}
		}
		out.WorstFold = worst.FoldID
	}
	return out
}

func maskDatasetFeatures(dataset Dataset, featureSet string) Dataset {
	out := dataset
	out.Rows = append([]DatasetRow(nil), dataset.Rows...)
	for i := range out.Rows {
		out.Rows[i].TCNFeatures = maskFeatureVector(dataset.TCNFeatureNames, out.Rows[i].TCNFeatures, featureSet)
		out.Rows[i].PatchTSTFeatures = maskFeatureVector(dataset.PatchTSTFeatureNames, out.Rows[i].PatchTSTFeatures, featureSet)
	}
	return out
}

func maskFeaturePoints(points []FeaturePoint, dataset Dataset, featureSet string) []FeaturePoint {
	out := append([]FeaturePoint(nil), points...)
	for i := range out {
		out[i].TCNFeatures = maskFeatureVector(dataset.TCNFeatureNames, out[i].TCNFeatures, featureSet)
		out[i].PatchTSTFeatures = maskFeatureVector(dataset.PatchTSTFeatureNames, out[i].PatchTSTFeatures, featureSet)
	}
	return out
}

func maskFeatureVector(names []string, values []float64, featureSet string) []float64 {
	out := append([]float64(nil), values...)
	for i := range out {
		if i >= len(names) || !researchFeatureAllowed(names[i], featureSet) {
			out[i] = 0
		}
	}
	return out
}

func includedFeatureCount(names []string, featureSet string) int {
	count := 0
	for _, name := range names {
		if researchFeatureAllowed(name, featureSet) {
			count++
		}
	}
	return count
}

func researchFeatureAllowed(name, featureSet string) bool {
	if featureSet == researchFeatureSetAll || strings.TrimSpace(featureSet) == "" {
		return true
	}
	lower := strings.ToLower(name)
	cycle := hasAnyToken(lower, "cycle", "halving", "top_window", "top_core", "bottom_core", "pre_halving")
	trend := hasAnyToken(lower, "sma", "macd", "crossed_above", "crossed_below", "trend")
	drawdown := hasAnyToken(lower, "drawdown", "rebound", "ath", "rolling_low", "zscore", "rolling_price_percentile")
	momentum := hasAnyToken(lower, "return", "momentum", "roc", "gap", "candle", "shadow", "close_position")
	switch featureSet {
	case researchFeatureSetCycleOnly:
		return cycle
	case researchFeatureSetCycleTrend:
		return cycle || trend
	case researchFeatureSetCycleDrawdown:
		return cycle || drawdown
	case researchFeatureSetCycleMomentum:
		return cycle || momentum
	default:
		return true
	}
}

func hasAnyToken(value string, tokens ...string) bool {
	for _, token := range tokens {
		if strings.Contains(value, token) {
			return true
		}
	}
	return false
}

func researchNegativeControlFailures(controls *NegativeControlReport) []string {
	if controls == nil || controls.Passed {
		return nil
	}
	failed := make([]string, 0, 6)
	model := controls.ModelReplay
	if model.ROI <= controls.ShuffledScoreReplay.ROI || model.MAR <= controls.ShuffledScoreReplay.MAR {
		failed = append(failed, "shuffled")
	}
	if model.ROI <= controls.LaggedScoreReplay.ROI || model.MAR <= controls.LaggedScoreReplay.MAR {
		failed = append(failed, "lagged")
	}
	if model.ROI <= controls.NeutralScoreReplay.ROI || model.MAR <= controls.NeutralScoreReplay.MAR {
		failed = append(failed, "neutral")
	}
	if controls.ScheduleMatchedShuffledReplay != nil && (model.ROI <= controls.ScheduleMatchedShuffledReplay.ROI || model.MAR <= controls.ScheduleMatchedShuffledReplay.MAR) {
		failed = append(failed, "schedule_matched_shuffled")
	}
	if controls.ScheduleMatchedLaggedReplay != nil && (model.ROI <= controls.ScheduleMatchedLaggedReplay.ROI || model.MAR <= controls.ScheduleMatchedLaggedReplay.MAR) {
		failed = append(failed, "schedule_matched_lagged")
	}
	if controls.ScheduleMatchedNeutralReplay != nil && (model.ROI <= controls.ScheduleMatchedNeutralReplay.ROI || model.MAR <= controls.ScheduleMatchedNeutralReplay.MAR) {
		failed = append(failed, "schedule_matched_neutral")
	}
	return failed
}

func buildResearchControlAttribution(controls *NegativeControlReport) *ResearchMatrixControlAttribution {
	if controls == nil {
		return nil
	}
	out := &ResearchMatrixControlAttribution{
		Status:                       "failed",
		ModelVsShuffled:              compareControl(controls.ModelReplay, controls.ShuffledScoreReplay),
		ModelVsLagged:                compareControl(controls.ModelReplay, controls.LaggedScoreReplay),
		ModelVsNeutral:               compareControl(controls.ModelReplay, controls.NeutralScoreReplay),
		ModelAvgPositionDeltaVsRule:  controls.ModelReplay.AvgPosition - controls.RuleOnly.AvgPosition,
		ModelTimeInMarketDeltaVsRule: controls.ModelReplay.TimeInMarket - controls.RuleOnly.TimeInMarket,
		ModelTurnoverDeltaVsRule:     controls.ModelReplay.Turnover - controls.RuleOnly.Turnover,
		RawControlsTotal:             3,
	}
	out.addControlComparison("shuffled", out.ModelVsShuffled, false)
	out.addControlComparison("lagged", out.ModelVsLagged, false)
	out.addControlComparison("neutral", out.ModelVsNeutral, false)
	if controls.ScheduleMatchedShuffledReplay != nil {
		cmp := compareControl(controls.ModelReplay, *controls.ScheduleMatchedShuffledReplay)
		out.ModelVsScheduleMatchedShuffled = &cmp
		out.addControlComparison("schedule_matched_shuffled", cmp, true)
	}
	if controls.ScheduleMatchedLaggedReplay != nil {
		cmp := compareControl(controls.ModelReplay, *controls.ScheduleMatchedLaggedReplay)
		out.ModelVsScheduleMatchedLagged = &cmp
		out.addControlComparison("schedule_matched_lagged", cmp, true)
	}
	if controls.ScheduleMatchedNeutralReplay != nil {
		cmp := compareControl(controls.ModelReplay, *controls.ScheduleMatchedNeutralReplay)
		out.ModelVsScheduleMatchedNeutral = &cmp
		out.addControlComparison("schedule_matched_neutral", cmp, true)
	}
	out.ControlsTotal = out.RawControlsTotal + out.ScheduleControlsTotal
	out.ControlsBeaten = out.RawControlsBeaten + out.ScheduleControlsBeaten
	out.ExposureExplainsReplay = controls.ModelReplay.ROI > controls.RuleOnly.ROI &&
		out.ModelAvgPositionDeltaVsRule > 0.03 &&
		out.ModelTimeInMarketDeltaVsRule > 0.03
	out.ScheduleExplainsReplay = out.RawControlsBeaten == out.RawControlsTotal &&
		out.ScheduleControlsTotal > 0 &&
		out.ScheduleControlsBeaten < out.ScheduleControlsTotal
	out.TemporalOrderRequired = out.ModelVsLagged.Verdict == controlVerdictModelBeats &&
		(out.ModelVsScheduleMatchedLagged == nil || out.ModelVsScheduleMatchedLagged.Verdict == controlVerdictModelBeats)
	if out.ExposureExplainsReplay {
		out.FailureReason = appendReason(out.FailureReason, "model_only_improves_exposure")
	}
	if out.ScheduleExplainsReplay {
		out.FailureReason = appendReason(out.FailureReason, "rebalance_schedule_explains_edge")
	}
	if out.RawControlsBeaten < out.RawControlsTotal {
		out.FailureReason = appendReason(out.FailureReason, "raw_controls_match_or_beat_model")
	}
	if out.ScheduleControlsTotal > 0 && out.ScheduleControlsBeaten < out.ScheduleControlsTotal {
		out.FailureReason = appendReason(out.FailureReason, "schedule_matched_controls_match_or_beat_model")
	}
	if !out.TemporalOrderRequired {
		out.FailureReason = appendReason(out.FailureReason, "lagged_control_does_not_break_edge")
	}
	out.PrimaryFailure = researchPrimaryControlFailure(out)
	if controls.Passed {
		out.Status = "passed"
		out.PrimaryFailure = "model_beats_all_controls"
		out.FailureReason = nil
		out.FailedControls = nil
	}
	return out
}

func (a *ResearchMatrixControlAttribution) addControlComparison(name string, cmp ControlComparison, scheduleMatched bool) {
	if scheduleMatched {
		a.ScheduleControlsTotal++
	} else if a.RawControlsTotal == 0 {
		a.RawControlsTotal++
	}
	if cmp.Verdict == controlVerdictModelBeats {
		if scheduleMatched {
			a.ScheduleControlsBeaten++
		} else {
			a.RawControlsBeaten++
		}
		return
	}
	a.FailedControls = append(a.FailedControls, name)
	switch name {
	case "shuffled":
		a.FailureReason = appendReason(a.FailureReason, "shuffled_score_order_matches_or_beats_model")
	case "lagged":
		a.FailureReason = appendReason(a.FailureReason, "lagged_scores_match_or_beat_model")
	case "neutral":
		a.FailureReason = appendReason(a.FailureReason, "neutral_scores_match_or_beat_model")
	default:
		a.FailureReason = appendReason(a.FailureReason, name+"_matches_or_beats_model")
	}
}

func researchPrimaryControlFailure(attr *ResearchMatrixControlAttribution) string {
	if attr == nil {
		return ""
	}
	if attr.ScheduleExplainsReplay {
		return "rebalance_schedule_explains_edge"
	}
	if attr.ExposureExplainsReplay {
		return "exposure_increase_explains_replay"
	}
	for _, name := range attr.FailedControls {
		switch name {
		case "shuffled":
			return "score_order_not_required"
		case "lagged":
			return "temporal_order_not_required"
		case "neutral":
			return "neutral_score_matches_model"
		}
	}
	if len(attr.FailedControls) > 0 {
		return attr.FailedControls[0] + "_control_matches_model"
	}
	return "control_matches_model"
}

func buildResearchRegimeBreakdowns(rows []store.KLine, evalStartMS int64, ruleOnly, modelReplay backtest.Metrics) []ResearchMatrixRegimeBreakdown {
	bars := barsFromKLines(rows)
	startBarIdx := firstQuantBarIndexAtOrAfter(bars, evalStartMS)
	if startBarIdx < 0 {
		startBarIdx = 0
	}
	limit := minInt(len(ruleOnly.EquityCurve), len(modelReplay.EquityCurve), len(ruleOnly.PositionCurve), len(modelReplay.PositionCurve))
	if limit <= 1 {
		return nil
	}
	out := make([]ResearchMatrixRegimeBreakdown, 0)
	for _, year := range klineYears(rows) {
		yearRows := rowsInYear(rows, year)
		if len(yearRows) < 2 || yearRows[len(yearRows)-1].OpenTime < evalStartMS {
			continue
		}
		firstBar := firstQuantBarIndexAtOrAfter(bars, maxInt64(evalStartMS, yearRows[0].OpenTime))
		lastBar := firstQuantBarIndexAtOrAfter(bars, yearRows[len(yearRows)-1].OpenTime)
		if firstBar < 0 || lastBar < firstBar {
			continue
		}
		curveStart := firstBar - startBarIdx
		curveEnd := lastBar - startBarIdx
		if curveStart < 0 {
			curveStart = 0
		}
		if curveEnd >= limit {
			curveEnd = limit - 1
		}
		if curveStart >= curveEnd {
			continue
		}
		regime := foldRegimeStats(yearRows)
		ruleROI := safeReturn(ruleOnly.EquityCurve[curveStart], ruleOnly.EquityCurve[curveEnd])
		modelROI := safeReturn(modelReplay.EquityCurve[curveStart], modelReplay.EquityCurve[curveEnd])
		positionDelta := 0.0
		for i := curveStart; i <= curveEnd; i++ {
			positionDelta += modelReplay.PositionCurve[i] - ruleOnly.PositionCurve[i]
		}
		samples := curveEnd - curveStart + 1
		out = append(out, ResearchMatrixRegimeBreakdown{
			Year:             year,
			RegimeHint:       regime.hint,
			Start:            dayString(bars[firstBar].OpenTime),
			End:              dayString(bars[minInt(lastBar, len(bars)-1)].OpenTime),
			SampleDays:       samples,
			RuleROI:          ruleROI,
			ModelROI:         modelROI,
			ROIDelta:         modelROI - ruleROI,
			AvgPositionDelta: positionDelta / float64(samples),
			TurnoverDelta:    modelReplay.Turnover - ruleOnly.Turnover,
		})
	}
	return out
}

type researchScoreUtilitySample struct {
	edge       float64
	risk       float64
	confidence float64
	residual   float64
	next30     float64
	next90     float64
	dd90       float64
}

func buildResearchScoreUtility(bars []quant.Bar, series ScoreSeries, evalStartMS int64) ResearchMatrixScoreUtility {
	out := ResearchMatrixScoreUtility{
		Status:             PromoteStatusReject,
		ValidationMode:     "asof_scores_vs_future_ohlc_outcomes",
		GateRecommendation: "disable_model_overlay_until_score_utility_improves",
	}
	if len(bars) == 0 || len(series.Points) == 0 {
		out.FailureReason = appendReason(out.FailureReason, "missing_bars_or_scores")
		return out
	}
	if !validateScoreSeriesNoLookahead(series, evalStartMS) {
		out.FailureReason = appendReason(out.FailureReason, "no_lookahead_guard_failed")
		return out
	}
	byOpenTime := make(map[int64]int, len(bars))
	for i, bar := range bars {
		byOpenTime[bar.OpenTime] = i
	}
	samples := make([]researchScoreUtilitySample, 0, len(series.Points))
	for _, point := range eligibleScorePoints(series, evalStartMS) {
		decisionOpenTime := point.AsOf.DecisionForOpenTimeMS
		idx, ok := byOpenTime[decisionOpenTime]
		if !ok {
			idx = firstQuantBarIndexAtOrAfter(bars, decisionOpenTime)
		}
		if idx < 0 || idx+90 >= len(bars) || idx+30 >= len(bars) || bars[idx].Open <= 0 {
			continue
		}
		edge, risk, confidence := researchScoreEdge(point)
		samples = append(samples, researchScoreUtilitySample{
			edge:       edge,
			risk:       risk,
			confidence: confidence,
			residual:   point.PredPositionResidual,
			next30:     safeReturn(bars[idx].Open, bars[idx+30].Close),
			next90:     safeReturn(bars[idx].Open, bars[idx+90].Close),
			dd90:       researchForwardDrawdownFromOpen(bars, idx, 90),
		})
	}
	out.SampleCount = len(samples)
	out.Bins = buildResearchScoreUtilityBins(samples)
	if len(samples) == 0 {
		out.FailureReason = appendReason(out.FailureReason, "insufficient_samples")
		return out
	}
	edges := make([]float64, 0, len(samples))
	risks := make([]float64, 0, len(samples))
	next30 := make([]float64, 0, len(samples))
	next90 := make([]float64, 0, len(samples))
	dd90 := make([]float64, 0, len(samples))
	for _, sample := range samples {
		edges = append(edges, sample.edge)
		risks = append(risks, sample.risk)
		next30 = append(next30, sample.next30)
		next90 = append(next90, sample.next90)
		dd90 = append(dd90, sample.dd90)
	}
	out.EdgeReturn30RankCorr = rankCorrelation(edges, next30)
	out.EdgeReturn90RankCorr = rankCorrelation(edges, next90)
	out.RiskDrawdown90RankCorr = rankCorrelation(risks, dd90)
	if len(out.Bins) >= 5 {
		low := out.Bins[0]
		high := out.Bins[len(out.Bins)-1]
		out.TopVsBottom90ReturnSpread = high.AvgNext90DReturn - low.AvgNext90DReturn
		out.TopVsBottomDD90Spread = high.AvgForwardDD90 - low.AvgForwardDD90
		lowPair := (out.Bins[0].AvgNext90DReturn + out.Bins[1].AvgNext90DReturn) / 2
		highPair := (out.Bins[len(out.Bins)-1].AvgNext90DReturn + out.Bins[len(out.Bins)-2].AvgNext90DReturn) / 2
		out.MonotonicEdgeBins = high.AvgNext90DReturn > low.AvgNext90DReturn && highPair > lowPair
	}
	out.MonotonicRiskBins = out.RiskDrawdown90RankCorr > 0.05
	if out.SampleCount < 100 {
		out.FailureReason = appendReason(out.FailureReason, "insufficient_samples")
		return out
	}
	edgeAligned := out.EdgeReturn90RankCorr > 0.05 || out.TopVsBottom90ReturnSpread > 0.03 || out.MonotonicEdgeBins
	riskAligned := out.RiskDrawdown90RankCorr > 0.08
	switch {
	case edgeAligned:
		out.Status = PromoteStatusWatchlist
		out.PrimarySignal = "edge_return_alignment"
		out.GateRecommendation = "allow_research_only_confidence_gate"
	case riskAligned:
		out.Status = PromoteStatusWatchlist
		out.PrimarySignal = "risk_drawdown_alignment"
		out.GateRecommendation = "allow_research_only_risk_gate"
	default:
		out.PrimarySignal = "no_score_utility"
		out.FailureReason = appendReason(out.FailureReason, "edge_return_alignment_failed")
		out.FailureReason = appendReason(out.FailureReason, "risk_drawdown_alignment_failed")
	}
	return out
}

func researchScoreEdge(point ScorePoint) (float64, float64, float64) {
	avgBuy := (point.TCNBuyScore + point.PatchBuyScore) / 2
	avgSell := (point.TCNSellScore + point.PatchSellScore) / 2
	avgTrend := (point.TCNTrendScore + point.PatchTrendScore) / 2
	avgRisk := (point.TCNRiskScore + point.PatchRiskScore) / 2
	confidence := point.CalibratedConfidence
	if confidence <= 0 {
		confidence = point.ModelConfidence
	}
	confidence = quant.ClipFloat64(confidence, 0, 1)
	edge := (avgBuy-avgSell)/100 + 0.50*((avgTrend-50)/100) - 0.50*((avgRisk-50)/100) + point.PredPositionResidual
	return edge, quant.ClipFloat64(avgRisk/100, 0, 1), confidence
}

func researchForwardDrawdownFromOpen(bars []quant.Bar, startIdx int, horizon int) float64 {
	if startIdx < 0 || startIdx >= len(bars) || bars[startIdx].Open <= 0 {
		return 0
	}
	low := bars[startIdx].Open
	for i := startIdx; i <= startIdx+horizon && i < len(bars); i++ {
		if bars[i].Low > 0 && bars[i].Low < low {
			low = bars[i].Low
		}
	}
	return quant.ClipFloat64(1-low/bars[startIdx].Open, 0, 1)
}

func buildResearchScoreUtilityBins(samples []researchScoreUtilitySample) []ResearchMatrixScoreUtilityBin {
	if len(samples) == 0 {
		return nil
	}
	sortedSamples := append([]researchScoreUtilitySample(nil), samples...)
	sort.Slice(sortedSamples, func(i, j int) bool {
		return sortedSamples[i].edge < sortedSamples[j].edge
	})
	names := []string{"q1_low_edge", "q2", "q3", "q4", "q5_high_edge"}
	bins := make([]ResearchMatrixScoreUtilityBin, 0, len(names))
	for i, name := range names {
		start := i * len(sortedSamples) / len(names)
		end := (i + 1) * len(sortedSamples) / len(names)
		if start >= end {
			continue
		}
		bins = append(bins, summarizeScoreUtilityBin(name, sortedSamples[start:end]))
	}
	return bins
}

func summarizeScoreUtilityBin(name string, samples []researchScoreUtilitySample) ResearchMatrixScoreUtilityBin {
	out := ResearchMatrixScoreUtilityBin{Name: name, Samples: len(samples)}
	if len(samples) == 0 {
		return out
	}
	for _, sample := range samples {
		out.AvgEdge += sample.edge
		out.AvgRiskScore += sample.risk
		out.AvgConfidence += sample.confidence
		out.AvgPredResidual += sample.residual
		out.AvgNext30DReturn += sample.next30
		out.AvgNext90DReturn += sample.next90
		out.AvgForwardDD90 += sample.dd90
	}
	scale := float64(len(samples))
	out.AvgEdge /= scale
	out.AvgRiskScore /= scale
	out.AvgConfidence /= scale
	out.AvgPredResidual /= scale
	out.AvgNext30DReturn /= scale
	out.AvgNext90DReturn /= scale
	out.AvgForwardDD90 /= scale
	return out
}

func rankCorrelation(x, y []float64) float64 {
	if len(x) != len(y) || len(x) < 2 {
		return 0
	}
	return pearson(ranks(x), ranks(y))
}

func ranks(values []float64) []float64 {
	out := make([]float64, len(values))
	type item struct {
		value float64
		index int
	}
	items := make([]item, 0, len(values))
	for i, value := range values {
		items = append(items, item{value: value, index: i})
	}
	sort.SliceStable(items, func(i, j int) bool {
		return items[i].value < items[j].value
	})
	for i := 0; i < len(items); {
		j := i + 1
		for j < len(items) && math.Abs(items[j].value-items[i].value) <= 1e-12 {
			j++
		}
		rank := (float64(i) + float64(j-1)) / 2.0
		for k := i; k < j; k++ {
			out[items[k].index] = rank
		}
		i = j
	}
	return out
}

func pearson(x, y []float64) float64 {
	if len(x) != len(y) || len(x) < 2 {
		return 0
	}
	meanX := mean(x)
	meanY := mean(y)
	numerator := 0.0
	varianceX := 0.0
	varianceY := 0.0
	for i := range x {
		dx := x[i] - meanX
		dy := y[i] - meanY
		numerator += dx * dy
		varianceX += dx * dx
		varianceY += dy * dy
	}
	if varianceX <= 1e-12 || varianceY <= 1e-12 {
		return 0
	}
	return quant.ClipFloat64(numerator/math.Sqrt(varianceX*varianceY), -1, 1)
}

func researchRunVerdict(run ResearchMatrixRun) string {
	if !run.NoLookaheadPassed || !run.FeatureAuditPassed {
		return PromoteStatusReject
	}
	if run.ScoreUtility.Status == PromoteStatusReject {
		return PromoteStatusReject
	}
	if run.WalkForward.FoldCount == 0 {
		return PromoteStatusWatchlist
	}
	if run.WalkForward.AggregateVerdict == PromoteStatusPromote && run.NegativeControlsPassed {
		return PromoteStatusWatchlist
	}
	if run.WalkForward.AggregateVerdict == PromoteStatusReject && run.ROIDelta < 0 {
		return PromoteStatusReject
	}
	return PromoteStatusWatchlist
}

func summarizeResearchMatrix(runs []ResearchMatrixRun, baseline string) ResearchMatrixSummary {
	out := ResearchMatrixSummary{
		Verdict: ResearchMatrixVerdictDiagnosticOnly,
		Notes: []string{
			"selection is for research triage only; promote remains governed by replay_report promote_review",
			"ranking favors walk-forward MAR delta, then walk-forward ROI delta, then single replay ROI delta",
		},
	}
	if len(runs) == 0 {
		return out
	}
	bestIdx := 0
	worstIdx := 0
	for i := range runs {
		if researchRunBetter(runs[i], runs[bestIdx]) {
			bestIdx = i
		}
		if researchRunWorse(runs[i], runs[worstIdx]) {
			worstIdx = i
		}
	}
	out.BestRun = runs[bestIdx].Name
	out.WorstRun = runs[worstIdx].Name
	out.BestFeatureSet = runs[bestIdx].FeatureSet
	if baseline != "" {
		out.Notes = append(out.Notes, "baseline_run="+baseline)
	}
	return out
}

func markResearchMatrixCandidate(report *ResearchMatrixReport) {
	if report == nil || len(report.Runs) == 0 || report.Summary.BestRun == "" {
		return
	}
	for i := range report.Runs {
		if report.Runs[i].Name != report.Summary.BestRun {
			continue
		}
		report.Runs[i].IsCandidate = true
		report.Summary.CandidateReview = buildResearchCandidateReview(report.Runs[i])
		return
	}
}

func buildResearchCandidateReview(run ResearchMatrixRun) *ResearchMatrixCandidateReview {
	review := &ResearchMatrixCandidateReview{
		CandidateRun:                   run.Name,
		CandidateStatus:                PromoteStatusReject,
		LabelMode:                      run.LabelMode,
		FeatureSet:                     run.FeatureSet,
		WFOMeanROIDelta:                run.WalkForward.MeanROIDelta,
		WFOMeanMARDelta:                run.WalkForward.MeanMARDelta,
		NegativeControlsPassed:         run.NegativeControlsPassed,
		NoLookaheadPassed:              run.NoLookaheadPassed,
		FeatureAuditPassed:             run.FeatureAuditPassed,
		ScoreUtilityStatus:             run.ScoreUtility.Status,
		ScoreUtilityPrimarySignal:      run.ScoreUtility.PrimarySignal,
		ScoreUtilityGateRecommendation: run.ScoreUtility.GateRecommendation,
		NextAction:                     "do_not_promote_revisit_label_or_feature_set",
	}
	if run.ControlAttribution != nil {
		review.PrimaryFailure = run.ControlAttribution.PrimaryFailure
	}
	if run.ScoreUtility.Status == PromoteStatusReject {
		review.PrimaryFailure = "score_utility_failed"
		review.Reason = appendReason(review.Reason, "score_utility_failed")
		for _, reason := range run.ScoreUtility.FailureReason {
			review.Reason = appendReason(review.Reason, reason)
		}
		if run.ScoreUtility.GateRecommendation != "" {
			review.NextAction = run.ScoreUtility.GateRecommendation
		}
	}
	if !run.NoLookaheadPassed {
		review.Reason = appendReason(review.Reason, "no_lookahead_guard_failed")
	}
	if !run.FeatureAuditPassed {
		review.Reason = appendReason(review.Reason, "feature_policy_guard_failed")
	}
	if run.WalkForward.MeanROIDelta <= 0 {
		review.Reason = appendReason(review.Reason, "wfo_roi_delta_not_positive")
	}
	if run.WalkForward.MeanMARDelta <= 0 {
		review.Reason = appendReason(review.Reason, "wfo_mar_delta_not_positive")
	}
	if !run.NegativeControlsPassed {
		review.Reason = appendReason(review.Reason, "negative_controls_failed")
		review.NextAction = "inspect_negative_control_failure_and_exposure_matching"
	}
	if run.NoLookaheadPassed && run.FeatureAuditPassed && run.ScoreUtility.Status != PromoteStatusReject && run.WalkForward.MeanROIDelta > 0 && run.WalkForward.MeanMARDelta > 0 {
		review.CandidateStatus = PromoteStatusWatchlist
		if run.NegativeControlsPassed {
			review.NextAction = "run_residual_overlay_and_confidence_calibration"
		}
	}
	if run.NegativeControlsPassed && run.ScoreUtility.Status != PromoteStatusReject && run.WalkForward.AggregateVerdict == PromoteStatusPromote {
		review.Reason = appendReason(review.Reason, "diagnostic_matrix_never_promotes_directly")
		review.CandidateStatus = PromoteStatusWatchlist
	}
	return review
}

func researchRunBetter(a, b ResearchMatrixRun) bool {
	if a.WalkForward.MeanMARDelta != b.WalkForward.MeanMARDelta {
		return a.WalkForward.MeanMARDelta > b.WalkForward.MeanMARDelta
	}
	if a.WalkForward.MeanROIDelta != b.WalkForward.MeanROIDelta {
		return a.WalkForward.MeanROIDelta > b.WalkForward.MeanROIDelta
	}
	if a.NegativeControlsPassed != b.NegativeControlsPassed {
		return a.NegativeControlsPassed
	}
	return a.ROIDelta > b.ROIDelta
}

func researchRunWorse(a, b ResearchMatrixRun) bool {
	if a.WalkForward.MeanMARDelta != b.WalkForward.MeanMARDelta {
		return a.WalkForward.MeanMARDelta < b.WalkForward.MeanMARDelta
	}
	if a.WalkForward.MeanROIDelta != b.WalkForward.MeanROIDelta {
		return a.WalkForward.MeanROIDelta < b.WalkForward.MeanROIDelta
	}
	if a.NegativeControlsPassed != b.NegativeControlsPassed {
		return !a.NegativeControlsPassed
	}
	return a.ROIDelta < b.ROIDelta
}

func researchWalkForwardNoLookaheadPassed(summary ResearchMatrixWalkForwardSummary) bool {
	if summary.FoldCount == 0 {
		return true
	}
	for _, fold := range summary.Folds {
		testStart, err := time.Parse("2006-01-02", fold.TestStart)
		if err != nil {
			return false
		}
		if fold.AsOfTrainEndTimeMS >= testStart.UnixMilli() {
			return false
		}
	}
	return true
}

func maxInt64(values ...int64) int64 {
	if len(values) == 0 {
		return 0
	}
	out := values[0]
	for _, value := range values[1:] {
		if value > out {
			out = value
		}
	}
	return out
}
