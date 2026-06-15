package pricecyclemllab

type LabelHorizons struct {
	ShortBars  int `json:"short_bars"`
	MediumBars int `json:"medium_bars"`
	LongBars   int `json:"long_bars"`
}

type DatasetConfig struct {
	WarmupBars int           `json:"warmup_bars"`
	Horizons   LabelHorizons `json:"label_horizons"`
	LabelMode  string        `json:"label_mode"`
}

type Dataset struct {
	SchemaVersion        int           `json:"schema_version"`
	StrategyID           string        `json:"strategy_id"`
	Symbol               string        `json:"symbol"`
	Interval             string        `json:"interval"`
	CreatedAt            string        `json:"created_at"`
	WarmupBars           int           `json:"warmup_bars"`
	LabelHorizons        LabelHorizons `json:"label_horizons"`
	LabelMode            string        `json:"label_mode"`
	FeatureSchemaHash    string        `json:"feature_schema_hash,omitempty"`
	ConfigHash           string        `json:"config_hash,omitempty"`
	TCNFeatureNames      []string      `json:"tcn_feature_names"`
	PatchTSTFeatureNames []string      `json:"patchtst_feature_names"`
	Rows                 []DatasetRow  `json:"rows"`
}

type DatasetRow struct {
	FeaturePoint
	Labels         ScoreLayer             `json:"labels"`
	ResidualLabels ResidualOverrideLabels `json:"residual_labels,omitempty"`
	SampleWeight   float64                `json:"sample_weight"`
}

type FeaturePoint struct {
	BarIndex         int       `json:"-"`
	OpenTimeMS       int64     `json:"open_time_ms"`
	CloseTimeMS      int64     `json:"close_time_ms,omitempty"`
	Close            float64   `json:"close"`
	TCNFeatures      []float64 `json:"tcn_features"`
	PatchTSTFeatures []float64 `json:"patchtst_features"`
}

type ScoreLayer struct {
	BuyScore          float64 `json:"buy_score"`
	SellScore         float64 `json:"sell_score"`
	TrendScore        float64 `json:"trend_score"`
	DrawdownRiskScore float64 `json:"drawdown_risk_score"`
	Confidence        float64 `json:"confidence"`
	Available         bool    `json:"available"`
}

type TrainerConfig struct {
	TrainRatio   float64 `json:"train_ratio"`
	Epochs       int     `json:"epochs"`
	LearningRate float64 `json:"learning_rate"`
	L2           float64 `json:"l2"`
}

type ModelBundle struct {
	SchemaVersion int                         `json:"schema_version"`
	StrategyID    string                      `json:"strategy_id"`
	Symbol        string                      `json:"symbol"`
	Interval      string                      `json:"interval"`
	CreatedAt     string                      `json:"created_at"`
	Metadata      ModelMetadata               `json:"model_metadata"`
	TrainStartMS  int64                       `json:"train_start_ms"`
	TrainEndMS    int64                       `json:"train_end_ms"`
	LabelHorizons LabelHorizons               `json:"label_horizons"`
	LabelMode     string                      `json:"label_mode"`
	Models        map[string]LinearScoreModel `json:"models"`
}

type LinearScoreModel struct {
	Name           string                `json:"name"`
	Family         string                `json:"family"`
	FeatureNames   []string              `json:"feature_names"`
	FeatureMeans   []float64             `json:"feature_means"`
	FeatureStdDevs []float64             `json:"feature_stddevs"`
	Heads          map[string]LinearHead `json:"heads"`
	Metrics        ModelMetrics          `json:"metrics"`
	Trainer        TrainerConfig         `json:"trainer"`
	TrainRows      int                   `json:"train_rows"`
	ValidationRows int                   `json:"validation_rows"`
}

type LinearHead struct {
	Bias          float64   `json:"bias"`
	Weights       []float64 `json:"weights"`
	TrainMAE      float64   `json:"train_mae"`
	ValidationMAE float64   `json:"validation_mae"`
}

type ModelMetrics struct {
	BuyMAE            float64 `json:"buy_mae"`
	SellMAE           float64 `json:"sell_mae"`
	TrendMAE          float64 `json:"trend_mae"`
	DrawdownRiskMAE   float64 `json:"drawdown_risk_mae"`
	MeanValidationMAE float64 `json:"mean_validation_mae"`
	Confidence        float64 `json:"confidence"`
}

type InferenceOutput struct {
	StrategyID        string                 `json:"strategy_id"`
	Symbol            string                 `json:"symbol"`
	Interval          string                 `json:"interval"`
	Metadata          ModelMetadata          `json:"model_metadata"`
	AsOf              AsOfInfo               `json:"as_of"`
	OpenTimeMS        int64                  `json:"open_time_ms"`
	Close             float64                `json:"close"`
	TCNScores         ScoreLayer             `json:"tcn_scores"`
	PatchTSTScores    ScoreLayer             `json:"patchtst_scores"`
	RuntimeStatePatch map[string]interface{} `json:"runtime_state_patch"`
}

type ScorePoint struct {
	OpenTimeMS           int64                  `json:"open_time_ms"`
	Close                float64                `json:"close"`
	Metadata             ModelMetadata          `json:"model_metadata,omitempty"`
	AsOf                 AsOfInfo               `json:"as_of"`
	ModelConfidence      float64                `json:"model_confidence"`
	RawModelConfidence   float64                `json:"raw_model_confidence"`
	CalibratedConfidence float64                `json:"calibrated_confidence"`
	PredPositionResidual float64                `json:"pred_position_residual,omitempty"`
	PredIncreaseProb     float64                `json:"pred_increase_prob,omitempty"`
	PredReduceProb       float64                `json:"pred_reduce_prob,omitempty"`
	PredHoldProb         float64                `json:"pred_hold_prob,omitempty"`
	TCNBuyScore          float64                `json:"tcn_buy_score"`
	TCNSellScore         float64                `json:"tcn_sell_score"`
	TCNTrendScore        float64                `json:"tcn_trend_score"`
	TCNRiskScore         float64                `json:"tcn_drawdown_risk_score"`
	PatchBuyScore        float64                `json:"patch_buy_score"`
	PatchSellScore       float64                `json:"patch_sell_score"`
	PatchTrendScore      float64                `json:"patch_trend_score"`
	PatchRiskScore       float64                `json:"patch_drawdown_risk_score"`
	TCNScores            ScoreLayer             `json:"tcn_scores"`
	PatchTSTScores       ScoreLayer             `json:"patchtst_scores"`
	RuntimeStatePatch    map[string]interface{} `json:"runtime_state_patch"`
}

type ScoreSeries struct {
	SchemaVersion int           `json:"schema_version"`
	StrategyID    string        `json:"strategy_id"`
	Symbol        string        `json:"symbol"`
	Interval      string        `json:"interval"`
	CreatedAt     string        `json:"created_at"`
	Metadata      ModelMetadata `json:"model_metadata"`
	ReplayMode    string        `json:"replay_mode"`
	ExecutionMode string        `json:"execution_mode"`
	DataPolicy    string        `json:"data_policy"`
	Points        []ScorePoint  `json:"points"`
}

type ReplayReport struct {
	SchemaVersion              int                          `json:"schema_version"`
	StrategyID                 string                       `json:"strategy_id"`
	Symbol                     string                       `json:"symbol"`
	Interval                   string                       `json:"interval"`
	CreatedAt                  string                       `json:"created_at"`
	GeneratedAt                string                       `json:"generated_at"`
	ReplayMode                 string                       `json:"replay_mode"`
	ModelMetadata              ModelMetadata                `json:"model_metadata"`
	ExecutionMode              string                       `json:"execution_mode"`
	FeeRate                    float64                      `json:"fee_rate"`
	Slippage                   float64                      `json:"slippage"`
	DataPolicy                 string                       `json:"data_policy"`
	NormalizationPolicy        string                       `json:"normalization_policy"`
	EvalStartMS                int64                        `json:"eval_start_ms"`
	ScorePointCount            int                          `json:"score_point_count"`
	RuleOnly                   ReplayMetricView             `json:"rule_only"`
	ModelReplay                ReplayMetricView             `json:"model_replay"`
	ROIDelta                   float64                      `json:"roi_delta"`
	AlphaROIDelta              float64                      `json:"alpha_roi_delta"`
	DrawdownDelta              float64                      `json:"drawdown_delta"`
	DecisionDelta              int                          `json:"decision_delta"`
	Attribution                *ReplayAttribution           `json:"attribution,omitempty"`
	NegativeControls           *NegativeControlReport       `json:"negative_controls,omitempty"`
	NegativeControlDiagnosis   *NegativeControlDiagnosis    `json:"negative_control_diagnosis,omitempty"`
	MultiSeedShuffledTest      *MultiSeedShuffledTest       `json:"multi_seed_shuffled_test,omitempty"`
	ExposureMatchedControls    *ExposureMatchedControls     `json:"exposure_matched_controls,omitempty"`
	ExposureMatchThreshold     *ExposureMatchThresholdAudit `json:"exposure_match_threshold_audit,omitempty"`
	WalkForward                *WalkForwardReplay           `json:"walk_forward,omitempty"`
	LabelPurgeAudit            *LabelPurgeAudit             `json:"label_purge_audit,omitempty"`
	ModelWeightAblation        *ModelWeightAblation         `json:"model_weight_ablation,omitempty"`
	ResidualOverrideExperiment *ResidualOverrideExperiment  `json:"residual_override_experiment,omitempty"`
	ConfidenceBinAnalysis      *ConfidenceBinAnalysis       `json:"confidence_bin_analysis,omitempty"`
	RuleAlphaMatrix            *RuleAlphaMatrix             `json:"rule_alpha_matrix,omitempty"`
	ActionPolicyMatrix         *ActionPolicyMatrix          `json:"action_policy_matrix,omitempty"`
	PromoteReview              *ModelReplayPromoteReview    `json:"promote_review,omitempty"`
	NoLookaheadPassed          bool                         `json:"no_lookahead_passed"`
	FeatureAuditPassed         bool                         `json:"feature_audit_passed"`
}

type WFOCandidateFoldResult struct {
	FoldID               string  `json:"fold_id"`
	TestStart            string  `json:"test_start"`
	TestEnd              string  `json:"test_end"`
	ROI                  float64 `json:"roi"`
	MAR                  float64 `json:"mar"`
	MaxDrawdown          float64 `json:"max_drawdown"`
	Turnover             float64 `json:"turnover"`
	AvgPosition          float64 `json:"avg_position"`
	TimeInMarket         float64 `json:"time_in_market"`
	ROIDelta             float64 `json:"roi_delta"`
	MARDelta             float64 `json:"mar_delta"`
	DDDelta              float64 `json:"dd_delta"`
	TurnoverDelta        float64 `json:"turnover_delta"`
	BeatsRule            bool    `json:"beats_rule"`
	BeatsAllControls     bool    `json:"beats_all_controls"`
	BeatsShuffledControl bool    `json:"beats_shuffled_control"`
	BeatsLaggedControl   bool    `json:"beats_lagged_control"`
	BeatsNeutralControl  bool    `json:"beats_neutral_control"`
}

type WFOCandidateResult struct {
	Name                      string                   `json:"name"`
	MeanROIDelta              float64                  `json:"mean_roi_delta"`
	MedianROIDelta            float64                  `json:"median_roi_delta"`
	PositiveROIDeltaFolds     int                      `json:"positive_roi_delta_folds"`
	PositiveROIDeltaFoldRatio float64                  `json:"positive_roi_delta_fold_ratio"`
	MeanMARDelta              float64                  `json:"mean_mar_delta"`
	PositiveMARDeltaFolds     int                      `json:"positive_mar_delta_folds"`
	PositiveMARDeltaFoldRatio float64                  `json:"positive_mar_delta_fold_ratio"`
	MeanDDDelta               float64                  `json:"mean_dd_delta"`
	FoldsWithWorseDD          int                      `json:"folds_with_worse_dd"`
	WorstFoldROIDelta         float64                  `json:"worst_fold_roi_delta"`
	WorstFoldDDDelta          float64                  `json:"worst_fold_dd_delta"`
	MeanTurnoverDelta         float64                  `json:"mean_turnover_delta"`
	FoldsBeatingRule          int                      `json:"folds_beating_rule"`
	FoldsBeatingAllControls   int                      `json:"folds_beating_all_controls"`
	Verdict                   string                   `json:"verdict"`
	Folds                     []WFOCandidateFoldResult `json:"folds,omitempty"`
}

type WFOLeaderboard struct {
	SourceOfTruth              string               `json:"source_of_truth"`
	SingleReplaySmokeOnly      bool                 `json:"single_replay_smoke_only"`
	SelectedCandidate          string               `json:"selected_candidate"`
	ControlScheduleMatchMethod string               `json:"control_schedule_match_method,omitempty"`
	Candidates                 []WFOCandidateResult `json:"candidates"`
	FoldCount                  int                  `json:"fold_count"`
	RequiredFolds              int                  `json:"required_folds"`
	RequiredRuleBeatRatio      float64              `json:"required_rule_beat_ratio"`
	RequiredControlsBeatRatio  float64              `json:"required_controls_beat_ratio"`
	RequiredPositiveMARRatio   float64              `json:"required_positive_mar_ratio"`
	MaxAllowedDDWorseningRatio float64              `json:"max_allowed_dd_worsening_ratio"`
	MaxAllowedTurnoverDelta    float64              `json:"max_allowed_turnover_delta"`
}

type WFODecisionAttributionFold struct {
	FoldID                            string               `json:"fold_id"`
	TestStart                         string               `json:"test_start"`
	TestEnd                           string               `json:"test_end"`
	CandidateName                     string               `json:"candidate_name"`
	AvgPositionDelta                  float64              `json:"avg_position_delta"`
	MaxPositionDelta                  float64              `json:"max_position_delta"`
	DaysIncreasedExposure             int                  `json:"days_increased_exposure"`
	DaysReducedExposure               int                  `json:"days_reduced_exposure"`
	MissedRallyDays                   int                  `json:"missed_rally_days"`
	RiskTrimDays                      int                  `json:"risk_trim_days"`
	TurnoverEvents                    int                  `json:"turnover_events"`
	TurnoverDelta                     float64              `json:"turnover_delta"`
	PnLDeltaFromIncreasedExposureDays float64              `json:"pnl_delta_from_increased_exposure_days"`
	PnLDeltaFromReducedExposureDays   float64              `json:"pnl_delta_from_reduced_exposure_days"`
	ROIDelta                          float64              `json:"roi_delta"`
	MARDelta                          float64              `json:"mar_delta"`
	DDDelta                           float64              `json:"dd_delta"`
	TopPositionDeltaDates             []PositionDeltaPoint `json:"top_position_delta_dates,omitempty"`
}

type WFODecisionAttribution struct {
	CandidateName                     string                       `json:"candidate_name"`
	Folds                             []WFODecisionAttributionFold `json:"folds"`
	AvgPositionDelta                  float64                      `json:"avg_position_delta"`
	MaxPositionDelta                  float64                      `json:"max_position_delta"`
	DaysIncreasedExposure             int                          `json:"days_increased_exposure"`
	DaysReducedExposure               int                          `json:"days_reduced_exposure"`
	MissedRallyDays                   int                          `json:"missed_rally_days"`
	RiskTrimDays                      int                          `json:"risk_trim_days"`
	TurnoverEvents                    int                          `json:"turnover_events"`
	TurnoverDelta                     float64                      `json:"turnover_delta"`
	PnLDeltaFromIncreasedExposureDays float64                      `json:"pnl_delta_from_increased_exposure_days"`
	PnLDeltaFromReducedExposureDays   float64                      `json:"pnl_delta_from_reduced_exposure_days"`
	MeanROIDelta                      float64                      `json:"mean_roi_delta"`
	MeanMARDelta                      float64                      `json:"mean_mar_delta"`
	MeanDDDelta                       float64                      `json:"mean_dd_delta"`
	WorstFold                         string                       `json:"worst_fold,omitempty"`
	BestFold                          string                       `json:"best_fold,omitempty"`
}

type ReplayMetricView struct {
	FinalEquity    float64 `json:"final_equity"`
	ROI            float64 `json:"roi"`
	AlphaROI       float64 `json:"alpha_roi"`
	MaxDrawdown    float64 `json:"max_drawdown"`
	DecisionCount  int     `json:"decision_count"`
	MAR            float64 `json:"mar"`
	Sharpe         float64 `json:"sharpe"`
	Turnover       float64 `json:"turnover"`
	TimeInMarket   float64 `json:"time_in_market"`
	Trades         int     `json:"trades"`
	AvgPosition    float64 `json:"avg_position"`
	RebalanceCount int     `json:"rebalance_count"`
}

type ModelMetadata struct {
	ModelType         string `json:"model_type"`
	ModelFamily       string `json:"model_family"`
	IsDeepModel       bool   `json:"is_deep_model"`
	TrainingObjective string `json:"training_objective"`
	DataPolicy        string `json:"data_policy"`
	FeatureSchemaHash string `json:"feature_schema_hash"`
	ConfigHash        string `json:"config_hash"`
	GeneratedAt       string `json:"generated_at"`
	Version           string `json:"version"`
}

type AsOfInfo struct {
	FoldID                string `json:"fold_id,omitempty"`
	AsOfTrainStartTimeMS  int64  `json:"asof_train_start_time_ms"`
	AsOfTrainEndTimeMS    int64  `json:"asof_train_end_time_ms"`
	AsOfOpenTimeMS        int64  `json:"asof_open_time_ms"`
	AsOfCloseTimeMS       int64  `json:"asof_close_time_ms"`
	FeatureEndOpenTimeMS  int64  `json:"feature_end_open_time_ms"`
	DecisionForOpenTimeMS int64  `json:"decision_for_open_time_ms"`
	ExecutionLagBars      int    `json:"execution_lag_bars"`
}

type ReplayAttribution struct {
	RuleAvgPosition                   float64              `json:"rule_avg_position"`
	ModelAvgPosition                  float64              `json:"model_avg_position"`
	AvgPositionDelta                  float64              `json:"avg_position_delta"`
	MaxPositionDelta                  float64              `json:"max_position_delta"`
	DaysModelIncreasedExposure        int                  `json:"days_model_increased_exposure"`
	DaysModelReducedExposure          int                  `json:"days_model_reduced_exposure"`
	TurnoverRule                      float64              `json:"turnover_rule"`
	TurnoverModel                     float64              `json:"turnover_model"`
	TurnoverDelta                     float64              `json:"turnover_delta"`
	TradesRule                        int                  `json:"trades_rule"`
	TradesModel                       int                  `json:"trades_model"`
	TradesDelta                       int                  `json:"trades_delta"`
	TimeInMarketRule                  float64              `json:"time_in_market_rule"`
	TimeInMarketModel                 float64              `json:"time_in_market_model"`
	TimeInMarketDelta                 float64              `json:"time_in_market_delta"`
	PnLDeltaFromIncreasedExposureDays float64              `json:"pnl_delta_from_increased_exposure_days"`
	PnLDeltaFromReducedExposureDays   float64              `json:"pnl_delta_from_reduced_exposure_days"`
	Top10PositionDeltaDates           []PositionDeltaPoint `json:"top_10_position_delta_dates,omitempty"`
	Top10PnLDeltaDates                []PnLDeltaPoint      `json:"top_10_pnl_delta_dates,omitempty"`
}

type PositionDeltaPoint struct {
	Date          string  `json:"date"`
	RulePosition  float64 `json:"rule_position"`
	ModelPosition float64 `json:"model_position"`
	PositionDelta float64 `json:"position_delta"`
	Close         float64 `json:"close"`
}

type PnLDeltaPoint struct {
	Date        string  `json:"date"`
	RuleEquity  float64 `json:"rule_equity"`
	ModelEquity float64 `json:"model_equity"`
	PnLDelta    float64 `json:"pnl_delta"`
	Close       float64 `json:"close"`
}

type NegativeControlReport struct {
	RuleOnly                      ReplayMetricView  `json:"rule_only"`
	ModelReplay                   ReplayMetricView  `json:"model_replay"`
	ShuffledScoreReplay           ReplayMetricView  `json:"shuffled_score_replay"`
	LaggedScoreReplay             ReplayMetricView  `json:"lagged_score_replay"`
	NeutralScoreReplay            ReplayMetricView  `json:"neutral_score_replay"`
	ScheduleMatchedShuffledReplay *ReplayMetricView `json:"schedule_matched_shuffled_replay,omitempty"`
	ScheduleMatchedLaggedReplay   *ReplayMetricView `json:"schedule_matched_lagged_replay,omitempty"`
	ScheduleMatchedNeutralReplay  *ReplayMetricView `json:"schedule_matched_neutral_replay,omitempty"`
	ScheduleMatchMethod           string            `json:"schedule_match_method,omitempty"`
	Seed                          int64             `json:"seed"`
	LagBars                       int               `json:"lag_bars"`
	Passed                        bool              `json:"passed"`
}

type ControlComparison struct {
	ROIDelta         float64 `json:"roi_delta"`
	MARDelta         float64 `json:"mar_delta"`
	MaxDDDelta       float64 `json:"max_dd_delta"`
	TurnoverDelta    float64 `json:"turnover_delta"`
	AvgPositionDelta float64 `json:"avg_position_delta"`
	Verdict          string  `json:"verdict"`
}

type NegativeControlDiagnosis struct {
	Status                         string             `json:"status"`
	FailedControls                 []string           `json:"failed_controls,omitempty"`
	ModelVsShuffled                ControlComparison  `json:"model_vs_shuffled"`
	ModelVsLagged                  ControlComparison  `json:"model_vs_lagged"`
	ModelVsNeutral                 ControlComparison  `json:"model_vs_neutral"`
	ModelVsScheduleMatchedShuffled *ControlComparison `json:"model_vs_schedule_matched_shuffled,omitempty"`
	ModelVsScheduleMatchedLagged   *ControlComparison `json:"model_vs_schedule_matched_lagged,omitempty"`
	ModelVsScheduleMatchedNeutral  *ControlComparison `json:"model_vs_schedule_matched_neutral,omitempty"`
	FailureReason                  []string           `json:"failure_reason,omitempty"`
}

type ExposureMatchedMetricView struct {
	ReplayMetricView
	MatchMethod                       string  `json:"match_method,omitempty"`
	ExposureMatchError                float64 `json:"exposure_match_error"`
	AvgPositionError                  float64 `json:"avg_position_error"`
	TimeInMarketError                 float64 `json:"time_in_market_error"`
	TurnoverError                     float64 `json:"turnover_error"`
	RebalanceCountError               float64 `json:"rebalance_count_error"`
	TotalMatchError                   float64 `json:"total_match_error"`
	ThresholdPassed                   bool    `json:"threshold_passed"`
	MatchFailedReason                 string  `json:"match_failed_reason,omitempty"`
	ControlExcludedFromStrongEvidence bool    `json:"control_excluded_from_strong_evidence"`
}

type ExposureMatchedControls struct {
	Shuffled         ExposureMatchedMetricView `json:"shuffled"`
	Lagged           ExposureMatchedMetricView `json:"lagged"`
	Neutral          ExposureMatchedMetricView `json:"neutral"`
	MatchMethod      string                    `json:"match_method,omitempty"`
	Passed           bool                      `json:"passed"`
	WeakAlpha        bool                      `json:"weak_alpha"`
	StrongerEvidence bool                      `json:"stronger_evidence"`
	FailureReason    []string                  `json:"failure_reason,omitempty"`
}

type WalkForwardFoldResult struct {
	FoldID             string  `json:"fold_id"`
	Mode               string  `json:"mode"`
	TrainStart         string  `json:"train_start"`
	TrainEnd           string  `json:"train_end"`
	TestStart          string  `json:"test_start"`
	TestEnd            string  `json:"test_end"`
	TrainSamples       int     `json:"train_samples"`
	TestSamples        int     `json:"test_samples"`
	RuleROI            float64 `json:"rule_roi"`
	ModelROI           float64 `json:"model_roi"`
	ROIDelta           float64 `json:"roi_delta"`
	RuleMaxDD          float64 `json:"rule_max_dd"`
	ModelMaxDD         float64 `json:"model_max_dd"`
	MaxDDDelta         float64 `json:"max_dd_delta"`
	RuleMAR            float64 `json:"rule_mar"`
	ModelMAR           float64 `json:"model_mar"`
	MARDelta           float64 `json:"mar_delta"`
	RuleTurnover       float64 `json:"rule_turnover"`
	ModelTurnover      float64 `json:"model_turnover"`
	TurnoverDelta      float64 `json:"turnover_delta"`
	ModelBeatsRuleROI  bool    `json:"model_beats_rule_roi"`
	ModelBeatsRuleMAR  bool    `json:"model_beats_rule_mar"`
	ModelNotWorseDD    bool    `json:"model_not_worse_dd"`
	AsOfTrainEndTimeMS int64   `json:"asof_train_end_time_ms"`
}

type WalkForwardReplay struct {
	Mode                      string                   `json:"mode"`
	Folds                     []WalkForwardFoldResult  `json:"folds"`
	Leaderboard               *WFOLeaderboard          `json:"wfo_leaderboard,omitempty"`
	LabelPurgeAudit           *LabelPurgeAudit         `json:"label_purge_audit,omitempty"`
	FoldFailureDiagnosis      *FoldFailureDiagnosis    `json:"fold_failure_diagnosis,omitempty"`
	DecisionAttribution       []WFODecisionAttribution `json:"decision_attribution,omitempty"`
	MeanROIDelta              float64                  `json:"mean_roi_delta"`
	MedianROIDelta            float64                  `json:"median_roi_delta"`
	PositiveROIDeltaFolds     int                      `json:"positive_roi_delta_folds"`
	PositiveROIDeltaFoldRatio float64                  `json:"positive_roi_delta_fold_ratio"`
	MeanMARDelta              float64                  `json:"mean_mar_delta"`
	PositiveMARDeltaFolds     int                      `json:"positive_mar_delta_folds"`
	PositiveMARDeltaFoldRatio float64                  `json:"positive_mar_delta_fold_ratio"`
	MeanMaxDDDelta            float64                  `json:"mean_max_dd_delta"`
	FoldsWithWorseDD          int                      `json:"folds_with_worse_dd"`
	WorstFoldROIDelta         float64                  `json:"worst_fold_roi_delta"`
	WorstFoldDDDelta          float64                  `json:"worst_fold_dd_delta"`
	AggregateVerdict          string                   `json:"aggregate_verdict"`
}

type LabelPurgeFoldAudit struct {
	FoldID                  string `json:"fold_id"`
	MaxLabelHorizonDays     int    `json:"max_label_horizon_days"`
	TrainRawStart           string `json:"train_raw_start"`
	TrainRawEnd             string `json:"train_raw_end"`
	TrainEffectiveStart     string `json:"train_effective_start"`
	TrainEffectiveEnd       string `json:"train_effective_end"`
	TestStart               string `json:"test_start"`
	TestEnd                 string `json:"test_end"`
	PurgedTrainTailDays     int    `json:"purged_train_tail_days"`
	TrainSamplesBeforePurge int    `json:"train_samples_before_purge"`
	TrainSamplesAfterPurge  int    `json:"train_samples_after_purge"`
	LabelPurgePassed        bool   `json:"label_purge_passed"`
}

type LabelPurgeAudit struct {
	Passed              bool                  `json:"passed"`
	MaxLabelHorizonDays int                   `json:"max_label_horizon_days"`
	Folds               []LabelPurgeFoldAudit `json:"folds"`
	FailedFolds         []string              `json:"failed_folds,omitempty"`
}

type ModelWeightAblationRun struct {
	Name                  string  `json:"name"`
	RuleWeight            float64 `json:"rule_weight"`
	TCNWeight             float64 `json:"tcn_weight"`
	PatchWeight           float64 `json:"patch_weight"`
	ROI                   float64 `json:"roi"`
	MaxDrawdown           float64 `json:"max_drawdown"`
	MAR                   float64 `json:"mar"`
	Sharpe                float64 `json:"sharpe"`
	Turnover              float64 `json:"turnover"`
	TimeInMarket          float64 `json:"time_in_market"`
	AvgPosition           float64 `json:"avg_position"`
	PositiveROIDeltaFolds int     `json:"positive_roi_delta_folds"`
	PositiveMARDeltaFolds int     `json:"positive_mar_delta_folds"`
	Verdict               string  `json:"verdict"`
}

type ModelWeightAblation struct {
	Runs           []ModelWeightAblationRun `json:"runs"`
	BestByMAR      string                   `json:"best_by_mar"`
	BestByDrawdown string                   `json:"best_by_drawdown"`
	BestStableRun  string                   `json:"best_stable_run"`
	Verdict        string                   `json:"verdict"`
}

type ConfidenceBin struct {
	Range                   string  `json:"range"`
	BinCount                int     `json:"bin_count"`
	SampleCount             int     `json:"sample_count"`
	AvgConfidence           float64 `json:"avg_confidence"`
	AvgCalibratedConfidence float64 `json:"avg_calibrated_confidence"`
	AvgPositionDelta        float64 `json:"avg_position_delta"`
	RealizedROIDelta        float64 `json:"realized_roi_delta"`
	RealizedMARDelta        float64 `json:"realized_mar_delta"`
	WinRateVsRule           float64 `json:"win_rate_vs_rule"`
	AvgNext30DReturn        float64 `json:"avg_next_30d_return"`
	AvgNext90DReturn        float64 `json:"avg_next_90d_return"`
	AvgDrawdownNext90D      float64 `json:"avg_drawdown_next_90d"`
}

type ConfidenceBinAnalysis struct {
	Bins    []ConfidenceBin `json:"bins"`
	Verdict string          `json:"verdict"`
}

type ActionPolicyMatrix struct {
	DefaultPolicy string            `json:"default_policy"`
	BestPolicy    string            `json:"best_policy"`
	Verdict       string            `json:"verdict"`
	Runs          []ActionPolicyRun `json:"runs"`
	Notes         []string          `json:"notes,omitempty"`
}

type ActionPolicyRun struct {
	Name                   string                          `json:"name"`
	Description            string                          `json:"description"`
	Status                 string                          `json:"status"`
	Replay                 ReplayMetricView                `json:"replay"`
	ROIDelta               float64                         `json:"roi_delta"`
	MARDelta               float64                         `json:"mar_delta"`
	MaxDDDelta             float64                         `json:"max_dd_delta"`
	TurnoverDelta          float64                         `json:"turnover_delta"`
	AvgPositionDelta       float64                         `json:"avg_position_delta"`
	NegativeControlsPassed bool                            `json:"negative_controls_passed"`
	ControlsBeaten         int                             `json:"controls_beaten"`
	ControlsTotal          int                             `json:"controls_total"`
	ActiveSampleCount      int                             `json:"active_sample_count"`
	ActiveCoverage         float64                         `json:"active_coverage"`
	MinActiveBinSamples    int                             `json:"min_active_bin_samples"`
	SmallestActiveBin      int                             `json:"smallest_active_bin_samples"`
	SampleGatePassed       bool                            `json:"sample_gate_passed"`
	PrimaryFailure         string                          `json:"primary_failure,omitempty"`
	FailureReason          []string                        `json:"failure_reason,omitempty"`
	WalkForward            *ActionPolicyWalkForwardSummary `json:"walk_forward,omitempty"`
	BinAttribution         []ActionPolicyBinAttribution    `json:"bin_attribution,omitempty"`
}

type ActionPolicyWalkForwardSummary struct {
	FoldCount                    int                      `json:"fold_count"`
	MeanROIDelta                 float64                  `json:"mean_roi_delta"`
	MedianROIDelta               float64                  `json:"median_roi_delta"`
	PositiveROIDeltaFoldRatio    float64                  `json:"positive_roi_delta_fold_ratio"`
	MeanMARDelta                 float64                  `json:"mean_mar_delta"`
	PositiveMARDeltaFoldRatio    float64                  `json:"positive_mar_delta_fold_ratio"`
	MeanDDDelta                  float64                  `json:"mean_dd_delta"`
	WorstFold                    string                   `json:"worst_fold,omitempty"`
	WorstFoldROIDelta            float64                  `json:"worst_fold_roi_delta"`
	WorstFoldDDDelta             float64                  `json:"worst_fold_dd_delta"`
	FoldsBeatingRule             int                      `json:"folds_beating_rule"`
	FoldsBeatingAllControls      int                      `json:"folds_beating_all_controls"`
	FoldsBeatingAllControlsRatio float64                  `json:"folds_beating_all_controls_ratio"`
	Verdict                      string                   `json:"verdict"`
	Folds                        []WFOCandidateFoldResult `json:"folds,omitempty"`
}

type ActionPolicyBinAttribution struct {
	Bin              string  `json:"bin"`
	SampleCount      int     `json:"sample_count"`
	AvgEdge          float64 `json:"avg_edge"`
	AvgConfidence    float64 `json:"avg_confidence"`
	AvgPositionDelta float64 `json:"avg_position_delta"`
	RealizedROIDelta float64 `json:"realized_roi_delta"`
	WinRateVsRule    float64 `json:"win_rate_vs_rule"`
	AvgNext90DReturn float64 `json:"avg_next_90d_return"`
	AvgForwardDD90   float64 `json:"avg_forward_dd_90d"`
}

type RuleAlphaMatrix struct {
	BaselineStrategyID string         `json:"baseline_strategy_id"`
	BestCandidate      string         `json:"best_candidate"`
	Verdict            string         `json:"verdict"`
	Mode               string         `json:"mode"`
	ExecutionMode      string         `json:"execution_mode"`
	DataPolicy         string         `json:"data_policy"`
	NoLookaheadPassed  bool           `json:"no_lookahead_passed"`
	Runs               []RuleAlphaRun `json:"runs"`
	Notes              []string       `json:"notes,omitempty"`
}

type RuleAlphaRun struct {
	Name            string                `json:"name"`
	StrategyID      string                `json:"strategy_id"`
	Family          string                `json:"family"`
	Status          string                `json:"status"`
	Replay          ReplayMetricView      `json:"replay"`
	DeltaVsBaseline RuleAlphaDelta        `json:"delta_vs_baseline"`
	FailureReason   []string              `json:"failure_reason,omitempty"`
	WalkForward     *RuleAlphaWalkForward `json:"walk_forward,omitempty"`
}

type RuleAlphaDelta struct {
	ROIDelta         float64 `json:"roi_delta"`
	MARDelta         float64 `json:"mar_delta"`
	MaxDDDelta       float64 `json:"max_dd_delta"`
	TurnoverDelta    float64 `json:"turnover_delta"`
	AvgPositionDelta float64 `json:"avg_position_delta"`
	AlphaROIDelta    float64 `json:"alpha_roi_delta"`
}

type RuleAlphaWalkForward struct {
	FoldCount                  int                   `json:"fold_count"`
	MeanROIDelta               float64               `json:"mean_roi_delta"`
	MedianROIDelta             float64               `json:"median_roi_delta"`
	PositiveROIDeltaFolds      int                   `json:"positive_roi_delta_folds"`
	PositiveROIDeltaFoldRatio  float64               `json:"positive_roi_delta_fold_ratio"`
	MeanMARDelta               float64               `json:"mean_mar_delta"`
	PositiveMARDeltaFolds      int                   `json:"positive_mar_delta_folds"`
	PositiveMARDeltaFoldRatio  float64               `json:"positive_mar_delta_fold_ratio"`
	MeanDDDelta                float64               `json:"mean_dd_delta"`
	WorstFoldROIDelta          float64               `json:"worst_fold_roi_delta"`
	WorstFoldDDDelta           float64               `json:"worst_fold_dd_delta"`
	FoldsBeatingBaseline       int                   `json:"folds_beating_baseline"`
	FoldsBeatingBaselineRatio  float64               `json:"folds_beating_baseline_ratio"`
	MaxAllowedDDWorseningRatio float64               `json:"max_allowed_dd_worsening_ratio"`
	RequiredPositiveFoldRatio  float64               `json:"required_positive_fold_ratio"`
	RequiredBaselineBeatRatio  float64               `json:"required_baseline_beat_ratio"`
	Verdict                    string                `json:"verdict"`
	Folds                      []RuleAlphaFoldResult `json:"folds,omitempty"`
}

type RuleAlphaFoldResult struct {
	FoldID               string  `json:"fold_id"`
	TestStart            string  `json:"test_start"`
	TestEnd              string  `json:"test_end"`
	BaselineROI          float64 `json:"baseline_roi"`
	CandidateROI         float64 `json:"candidate_roi"`
	ROIDelta             float64 `json:"roi_delta"`
	BaselineMAR          float64 `json:"baseline_mar"`
	CandidateMAR         float64 `json:"candidate_mar"`
	MARDelta             float64 `json:"mar_delta"`
	BaselineMaxDD        float64 `json:"baseline_max_dd"`
	CandidateMaxDD       float64 `json:"candidate_max_dd"`
	MaxDDDelta           float64 `json:"max_dd_delta"`
	BaselineTurnover     float64 `json:"baseline_turnover"`
	CandidateTurnover    float64 `json:"candidate_turnover"`
	TurnoverDelta        float64 `json:"turnover_delta"`
	BaselineAvgPosition  float64 `json:"baseline_avg_position"`
	CandidateAvgPosition float64 `json:"candidate_avg_position"`
	AvgPositionDelta     float64 `json:"avg_position_delta"`
	BeatsBaseline        bool    `json:"beats_baseline"`
}

type ModelReplayPromoteReview struct {
	PromoteStatus                 string        `json:"promote_status"`
	Reason                        string        `json:"reason"`
	SourceOfDecision              string        `json:"source_of_decision"`
	SingleReplayIgnoredForPromote bool          `json:"single_replay_ignored_for_promote"`
	SelectedCandidate             string        `json:"selected_candidate"`
	FailedGates                   []string      `json:"failed_gates,omitempty"`
	MinFolds                      int           `json:"min_folds"`
	ActualFolds                   int           `json:"actual_folds"`
	PositiveROIDeltaFolds         int           `json:"positive_roi_delta_folds"`
	PositiveROIDeltaFoldRatio     float64       `json:"positive_roi_delta_fold_ratio"`
	PositiveMARDeltaFolds         int           `json:"positive_mar_delta_folds"`
	PositiveMARDeltaFoldRatio     float64       `json:"positive_mar_delta_fold_ratio"`
	WorstFoldROIDelta             float64       `json:"worst_fold_roi_delta"`
	WorstFoldDDDelta              float64       `json:"worst_fold_dd_delta"`
	MeanROIDelta                  float64       `json:"mean_roi_delta"`
	MeanMARDelta                  float64       `json:"mean_mar_delta"`
	MeanMaxDDDelta                float64       `json:"mean_max_dd_delta"`
	TurnoverDelta                 float64       `json:"turnover_delta"`
	NegativeControlPassed         bool          `json:"negative_control_passed"`
	NegativeControlFailureReason  []string      `json:"negative_control_failure_reason,omitempty"`
	ExposureMatchedControlsPassed bool          `json:"exposure_matched_controls_passed"`
	LabelPurgePassed              bool          `json:"label_purge_passed"`
	BestWeightAblationRun         string        `json:"best_weight_ablation_run,omitempty"`
	ConfidenceBinVerdict          string        `json:"confidence_bin_verdict,omitempty"`
	MultiSeedShuffledVerdict      string        `json:"multi_seed_shuffled_verdict,omitempty"`
	ModelROIPercentileVsShuffled  float64       `json:"model_roi_percentile_vs_shuffled,omitempty"`
	ModelMARPercentileVsShuffled  float64       `json:"model_mar_percentile_vs_shuffled,omitempty"`
	ExposureMatchThresholdPassed  bool          `json:"exposure_match_threshold_passed"`
	FoldsModelBeatsAllControls    int           `json:"folds_model_beats_all_controls"`
	ResidualOverrideVerdict       string        `json:"residual_override_verdict,omitempty"`
	CalibratedConfidenceVerdict   string        `json:"calibrated_confidence_verdict,omitempty"`
	NoLookaheadPassed             bool          `json:"no_lookahead_passed"`
	FeatureAuditPassed            bool          `json:"feature_audit_passed"`
	ModelMetadata                 ModelMetadata `json:"model_metadata"`
}

type PromoteGateConfig struct {
	Enabled                                bool    `json:"enabled"`
	MinFolds                               int     `json:"min_folds"`
	MinPositiveROIDeltaFoldRatio           float64 `json:"min_positive_roi_delta_fold_ratio"`
	MinPositiveMARDeltaFoldRatio           float64 `json:"min_positive_mar_delta_fold_ratio"`
	MaxAllowedDDWorseningRatio             float64 `json:"max_allowed_dd_worsening_ratio"`
	MaxAllowedTurnoverIncreaseRatio        float64 `json:"max_allowed_turnover_increase_ratio"`
	RequireModelBetterThanNegativeControls bool    `json:"require_model_better_than_negative_controls"`
	RequireExposureMatchedControlsPassed   bool    `json:"require_exposure_matched_controls_passed"`
	RequireNegativeControlDiagnosisClean   bool    `json:"require_negative_control_diagnosis_clean"`
	RequireLabelPurgePassed                bool    `json:"require_label_purge_passed"`
	RequireNoLookaheadTestsPassed          bool    `json:"require_no_lookahead_tests_passed"`
	RequireFeatureAuditPassed              bool    `json:"require_feature_audit_passed"`
	RequireMultiSeedShuffledSignificance   bool    `json:"require_multi_seed_shuffled_significance"`
	RequireExposureMatchThresholdPassed    bool    `json:"require_exposure_match_threshold_passed"`
	RequireFoldControlsMajority            bool    `json:"require_fold_controls_majority"`
	RequireCalibratedConfidenceUseful      bool    `json:"require_calibrated_confidence_useful"`
}

type MultiSeedShuffledRun struct {
	Seed         int64   `json:"seed"`
	ROI          float64 `json:"roi"`
	MAR          float64 `json:"mar"`
	MaxDrawdown  float64 `json:"max_drawdown"`
	Turnover     float64 `json:"turnover"`
	AvgPosition  float64 `json:"avg_position"`
	TimeInMarket float64 `json:"time_in_market"`
}

type MultiSeedMetricSummary struct {
	P25    float64 `json:"p25"`
	Median float64 `json:"median"`
	P75    float64 `json:"p75"`
	P90    float64 `json:"p90"`
}

type MultiSeedShuffledTest struct {
	SeedCount                  int                    `json:"seed_count"`
	SeedStart                  int64                  `json:"seed_start"`
	Runs                       []MultiSeedShuffledRun `json:"runs"`
	ROI                        MultiSeedMetricSummary `json:"roi"`
	MAR                        MultiSeedMetricSummary `json:"mar"`
	MaxDrawdown                MultiSeedMetricSummary `json:"max_drawdown"`
	ModelROI                   float64                `json:"model_roi"`
	ModelMAR                   float64                `json:"model_mar"`
	ModelMaxDrawdown           float64                `json:"model_max_drawdown"`
	ModelROIPercentile         float64                `json:"model_roi_percentile"`
	ModelMARPercentile         float64                `json:"model_mar_percentile"`
	ModelMaxDrawdownPercentile float64                `json:"model_max_drawdown_percentile"`
	ROIPValue                  float64                `json:"roi_p_value"`
	MARPValue                  float64                `json:"mar_p_value"`
	MaxDrawdownPValue          float64                `json:"max_drawdown_p_value"`
	Verdict                    string                 `json:"verdict"`
}

type ExposureMatchThresholdConfig struct {
	MaxAvgPositionError    float64 `json:"max_avg_position_error"`
	MaxTimeInMarketError   float64 `json:"max_time_in_market_error"`
	MaxTurnoverError       float64 `json:"max_turnover_error"`
	MaxRebalanceCountError float64 `json:"max_rebalance_count_error"`
	MaxTotalMatchError     float64 `json:"max_total_match_error"`
}

type ExposureMatchThresholdAudit struct {
	Config                     ExposureMatchThresholdConfig `json:"config"`
	Shuffled                   ExposureMatchedMetricView    `json:"shuffled"`
	Lagged                     ExposureMatchedMetricView    `json:"lagged"`
	Neutral                    ExposureMatchedMetricView    `json:"neutral"`
	MatchMethod                string                       `json:"match_method,omitempty"`
	AllControlsThresholdPassed bool                         `json:"all_controls_threshold_passed"`
	FailedControls             []string                     `json:"failed_controls,omitempty"`
	Verdict                    string                       `json:"verdict"`
}

type FoldFailureResult struct {
	FoldID                   string   `json:"fold_id"`
	TestStart                string   `json:"test_start"`
	TestEnd                  string   `json:"test_end"`
	MarketRegimeHint         string   `json:"market_regime_hint"`
	RegimeHint               string   `json:"regime_hint"`
	TrendReturn              float64  `json:"trend_return"`
	MaxDrawdown              float64  `json:"max_drawdown"`
	RealizedVol              float64  `json:"realized_vol"`
	RuleROI                  float64  `json:"rule_roi"`
	ModelROI                 float64  `json:"model_roi"`
	ResidualROI              float64  `json:"residual_roi"`
	ROIDelta                 float64  `json:"roi_delta"`
	RuleMAR                  float64  `json:"rule_mar"`
	ModelMAR                 float64  `json:"model_mar"`
	ResidualMAR              float64  `json:"residual_mar"`
	MARDelta                 float64  `json:"mar_delta"`
	RuleMaxDD                float64  `json:"rule_max_dd"`
	ModelMaxDD               float64  `json:"model_max_dd"`
	ResidualMaxDD            float64  `json:"residual_max_dd"`
	MaxDDDelta               float64  `json:"max_dd_delta"`
	ShuffledROI              float64  `json:"shuffled_roi"`
	LaggedROI                float64  `json:"lagged_roi"`
	NeutralROI               float64  `json:"neutral_roi"`
	ModelBeatsRule           bool     `json:"model_beats_rule"`
	ModelBeatsShuffled       bool     `json:"model_beats_shuffled"`
	ModelBeatsLagged         bool     `json:"model_beats_lagged"`
	ModelBeatsNeutral        bool     `json:"model_beats_neutral"`
	ModelBeatsAllControls    bool     `json:"model_beats_all_controls"`
	ResidualBeatsRule        bool     `json:"residual_beats_rule"`
	ResidualBeatsAllControls bool     `json:"residual_beats_all_controls"`
	ModelReducesDD           bool     `json:"model_reduces_dd"`
	ModelImprovesMAR         bool     `json:"model_improves_mar"`
	ModelFailureReason       []string `json:"model_failure_reason,omitempty"`
	ResidualFailureReason    []string `json:"residual_failure_reason,omitempty"`
	FailureReason            []string `json:"failure_reason,omitempty"`
}

type FoldFailureDiagnosis struct {
	Folds                         []FoldFailureResult `json:"folds"`
	FoldsModelBeatsRule           int                 `json:"folds_model_beats_rule"`
	FoldsModelBeatsAllControls    int                 `json:"folds_model_beats_all_controls"`
	FoldsModelReducesDD           int                 `json:"folds_model_reduces_dd"`
	FoldsModelImprovesMAR         int                 `json:"folds_model_improves_mar"`
	FoldsResidualBeatsRule        int                 `json:"folds_residual_beats_rule"`
	FoldsResidualBeatsAllControls int                 `json:"folds_residual_beats_all_controls"`
	ModelSuccessByRegime          map[string]int      `json:"model_success_by_regime,omitempty"`
	ResidualSuccessByRegime       map[string]int      `json:"residual_success_by_regime,omitempty"`
	WorstRegime                   string              `json:"worst_regime,omitempty"`
	BestRegime                    string              `json:"best_regime,omitempty"`
	WorstFailureFold              string              `json:"worst_failure_fold,omitempty"`
	BestSuccessFold               string              `json:"best_success_fold,omitempty"`
}

type ResidualOverrideLabels struct {
	LabelRuleTargetPosition    float64 `json:"label_rule_target_position"`
	LabelTeacherTargetPosition float64 `json:"label_teacher_target_position"`
	LabelPositionResidual      float64 `json:"label_position_residual"`
	LabelShouldIncreaseVsRule  bool    `json:"label_should_increase_vs_rule"`
	LabelShouldReduceVsRule    bool    `json:"label_should_reduce_vs_rule"`
	LabelShouldHoldRule        bool    `json:"label_should_hold_rule"`
}

type ResidualOverrideRun struct {
	Name                    string  `json:"name"`
	SurrogateMode           string  `json:"surrogate_mode"`
	ResidualClipMin         float64 `json:"residual_clip_min"`
	ResidualClipMax         float64 `json:"residual_clip_max"`
	ROI                     float64 `json:"roi"`
	MaxDrawdown             float64 `json:"max_drawdown"`
	MAR                     float64 `json:"mar"`
	Turnover                float64 `json:"turnover"`
	AvgPosition             float64 `json:"avg_position"`
	ReplayROIDelta          float64 `json:"replay_roi_delta"`
	ReplayMARDelta          float64 `json:"replay_mar_delta"`
	WalkForwardMeanROIDelta float64 `json:"walk_forward_mean_roi_delta"`
	WalkForwardMeanMARDelta float64 `json:"walk_forward_mean_mar_delta"`
	FoldsBeatingControls    int     `json:"folds_beating_controls"`
	PromoteStatus           string  `json:"promote_status"`
}

type ResidualOverrideExperiment struct {
	DefaultRun                           string                `json:"default_run"`
	Runs                                 []ResidualOverrideRun `json:"runs"`
	ResidualOverrideMeanROIDelta         float64               `json:"residual_override_mean_roi_delta"`
	ResidualOverrideMeanMARDelta         float64               `json:"residual_override_mean_mar_delta"`
	ResidualOverrideFoldsBeatingRule     int                   `json:"residual_override_folds_beating_rule"`
	ResidualOverrideFoldsBeatingControls int                   `json:"residual_override_folds_beating_controls"`
	ResidualOverrideWorstFold            string                `json:"residual_override_worst_fold,omitempty"`
	ResidualOverrideVerdict              string                `json:"residual_override_verdict"`
	Verdict                              string                `json:"verdict"`
	Notes                                []string              `json:"notes,omitempty"`
}

const (
	StrategyID                       = "pricecycleml-btc-spot"
	ModelKeyTCN                      = "tcn"
	ModelKeyPatchTST                 = "patchtst"
	LabelModeTeacherBlend            = "teacher_blend"
	LabelModeFutureOutcomes          = "future_outcomes"
	ReplayModeSingleSplit            = "single_split"
	ReplayModeWalkForward            = "walk_forward"
	ExecutionModeNextBarOpen         = "t_plus_1_bar"
	DataPolicyBTCOHLCCycleOnly       = "btc_ohlc_cycle_only"
	ModelTypeGoLinearSurrogate       = "go_linear_surrogate"
	ModelFamilyPriceCycleMLSurrogate = "price_cycle_ml_surrogate"
	PromoteStatusPromote             = "promote"
	PromoteStatusWatchlist           = "watchlist"
	PromoteStatusReject              = "reject"
)

func DefaultDatasetConfig() DatasetConfig {
	return DatasetConfig{
		WarmupBars: 370,
		LabelMode:  LabelModeTeacherBlend,
		Horizons: LabelHorizons{
			ShortBars:  30,
			MediumBars: 90,
			LongBars:   180,
		},
	}
}

func DefaultTrainerConfig() TrainerConfig {
	return TrainerConfig{
		TrainRatio:   0.80,
		Epochs:       320,
		LearningRate: 0.015,
		L2:           0.002,
	}
}
