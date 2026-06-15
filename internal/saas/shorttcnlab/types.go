package shorttcnlab

const (
	StrategyID   = "shorttcn-btc-spot"
	StrategyName = "ShortTCN BTC Spot"
	Version      = "0.1.0"

	ModelType  = "go_short_tcn_surrogate"
	DataPolicy = "btc_ohlc_only"

	ActionFlat       = "flat"
	ActionHold       = "hold"
	ActionLongSmall  = "long_small"
	ActionLongMedium = "long_medium"
	ActionReduce     = "reduce"
	ActionRiskOff    = "risk_off"
)

type Config struct {
	StrategyID         string       `json:"strategy_id"`
	Symbol             string       `json:"symbol"`
	Timeframe          string       `json:"timeframe"`
	PrimaryTimeframe   string       `json:"primary_timeframe"`
	SecondaryTimeframe string       `json:"secondary_timeframe"`
	Enable1HExecution  bool         `json:"enable_1h_execution"`
	Enable1HShadow     bool         `json:"enable_1h_shadow"`
	InputLength        int          `json:"input_length"`
	Horizons           []int        `json:"horizons"`
	ATRWindow          int          `json:"atr_window"`
	TakeProfitATR      float64      `json:"take_profit_atr"`
	StopLossATR        float64      `json:"stop_loss_atr"`
	MaxHoldBars        int          `json:"max_hold_bars"`
	PurgeBars          int          `json:"purge_bars"`
	EmbargoBars        int          `json:"embargo_bars"`
	SameBarTPSLPolicy  string       `json:"same_bar_tp_sl_policy"`
	TrainRatio         float64      `json:"train_ratio"`
	Replay             ReplayConfig `json:"replay"`
	WalkForward        WFOConfig    `json:"walk_forward"`
	ResearchOnly       bool         `json:"research_only"`
	ShadowOnly         bool         `json:"shadow_only"`
	ProductionEnabled  bool         `json:"production_enabled"`
	PromoteAllowed     bool         `json:"promote_allowed"`
	ModelType          string       `json:"model_type"`
	IsDeepModel        bool         `json:"is_deep_model"`
	DataPolicy         string       `json:"data_policy"`
}

type ReplayConfig struct {
	MinTradeDelta       float64 `json:"min_trade_delta"`
	CooldownBars4H      int     `json:"cooldown_bars_4h"`
	CooldownBars1H      int     `json:"cooldown_bars_1h"`
	MaxPosition         float64 `json:"max_position"`
	ResearchMaxPosition float64 `json:"research_max_position"`
	FeeRate             float64 `json:"fee_rate"`
	Slippage            float64 `json:"slippage"`
	CostBufferMultiple  float64 `json:"cost_buffer_multiple"`
	AllowShort          bool    `json:"allow_short"`
}

type WFOConfig struct {
	TrainMonths int `json:"train_months"`
	TestMonths  int `json:"test_months"`
	StepMonths  int `json:"step_months"`
	PurgeBars   int `json:"purge_bars"`
	EmbargoBars int `json:"embargo_bars"`
}

type PriceBar struct {
	Symbol    string  `json:"symbol"`
	Timeframe string  `json:"timeframe"`
	OpenTime  int64   `json:"open_time"`
	Open      float64 `json:"open"`
	High      float64 `json:"high"`
	Low       float64 `json:"low"`
	Close     float64 `json:"close"`
}

type FeatureSchema struct {
	StrategyID     string   `json:"strategy_id"`
	FeatureNames   []string `json:"feature_names"`
	Hash           string   `json:"feature_schema_hash"`
	DataPolicy     string   `json:"data_policy"`
	ForbiddenTerms []string `json:"forbidden_terms"`
}

type FeatureAudit struct {
	Passed            bool     `json:"passed"`
	ForbiddenHits     []string `json:"forbidden_hits,omitempty"`
	FeatureCount      int      `json:"feature_count"`
	FeatureSchemaHash string   `json:"feature_schema_hash"`
	DataPolicy        string   `json:"data_policy"`
}

type FeaturePoint struct {
	Symbol    string    `json:"symbol"`
	Timeframe string    `json:"timeframe"`
	Index     int       `json:"index"`
	OpenTime  int64     `json:"open_time"`
	Open      float64   `json:"open"`
	High      float64   `json:"high"`
	Low       float64   `json:"low"`
	Close     float64   `json:"close"`
	Values    []float64 `json:"values"`
}

type Label struct {
	LabelLongWin          int     `json:"label_long_win"`
	LabelLongLoss         int     `json:"label_long_loss"`
	LabelNeutral          int     `json:"label_neutral"`
	LabelShortRisk        float64 `json:"label_short_risk"`
	FwdReturn1            float64 `json:"fwd_return_1"`
	FwdReturn3            float64 `json:"fwd_return_3"`
	FwdReturn5            float64 `json:"fwd_return_5"`
	FwdReturn10           float64 `json:"fwd_return_10"`
	FwdMaxDrawdown        float64 `json:"fwd_max_drawdown"`
	FwdMaxRunup           float64 `json:"fwd_max_runup"`
	ExpectedEdgeAfterCost float64 `json:"expected_edge_after_cost"`
}

type DatasetRow struct {
	Symbol           string    `json:"symbol"`
	Timeframe        string    `json:"timeframe"`
	Index            int       `json:"index"`
	WindowStartIndex int       `json:"window_start_index"`
	WindowEndIndex   int       `json:"window_end_index"`
	OpenTime         int64     `json:"open_time"`
	Features         []float64 `json:"features"`
	Label            Label     `json:"label"`
	HasLabel         bool      `json:"has_label"`
}

type Dataset struct {
	StrategyID     string        `json:"strategy_id"`
	Symbol         string        `json:"symbol"`
	Timeframe      string        `json:"timeframe"`
	Config         Config        `json:"config"`
	FeatureSchema  FeatureSchema `json:"feature_schema"`
	FeatureColumns []string      `json:"feature_columns"`
	LabelColumns   []string      `json:"label_columns"`
	Rows           []DatasetRow  `json:"rows"`
	TrainStartMS   int64         `json:"train_start_ms"`
	TrainEndMS     int64         `json:"train_end_ms"`
}

type Scaler struct {
	Type              string    `json:"scaler_type"`
	Means             []float64 `json:"means"`
	StdDevs           []float64 `json:"std_devs"`
	FitStart          int64     `json:"fit_start"`
	FitEnd            int64     `json:"fit_end"`
	FitSampleCount    int       `json:"fit_sample_count"`
	FeatureSchemaHash string    `json:"feature_schema_hash"`
}

type TrainerConfig struct {
	TrainRatio float64 `json:"train_ratio"`
	L2         float64 `json:"l2"`
}

type ModelMetadata struct {
	StrategyID        string `json:"strategy_id"`
	ModelType         string `json:"model_type"`
	IsDeepModel       bool   `json:"is_deep_model"`
	TrainingObjective string `json:"training_objective"`
	DataPolicy        string `json:"data_policy"`
	FeatureSchemaHash string `json:"feature_schema_hash"`
	ConfigHash        string `json:"config_hash"`
	GeneratedAt       string `json:"generated_at"`
	Version           string `json:"version"`
	ResearchOnly      bool   `json:"research_only"`
	ShadowOnly        bool   `json:"shadow_only"`
	ProductionEnabled bool   `json:"production_enabled"`
	PromoteAllowed    bool   `json:"promote_allowed"`
}

type ModelMetrics struct {
	TrainRows         int     `json:"train_rows"`
	ValidationRows    int     `json:"validation_rows"`
	MeanValidationMAE float64 `json:"mean_validation_mae"`
	Confidence        float64 `json:"confidence"`
}

type ModelBundle struct {
	StrategyID    string        `json:"strategy_id"`
	Symbol        string        `json:"symbol"`
	Timeframe     string        `json:"timeframe"`
	CreatedAt     string        `json:"created_at"`
	TrainStartMS  int64         `json:"train_start_ms"`
	TrainEndMS    int64         `json:"train_end_ms"`
	Config        Config        `json:"config"`
	Metadata      ModelMetadata `json:"metadata"`
	FeatureSchema FeatureSchema `json:"feature_schema"`
	Scaler        Scaler        `json:"scaler"`
	Weights       []float64     `json:"weights"`
	Bias          float64       `json:"bias"`
	Metrics       ModelMetrics  `json:"metrics"`
}

type ScorePoint struct {
	Symbol              string  `json:"symbol"`
	Timeframe           string  `json:"timeframe"`
	BarTime             int64   `json:"bar_time"`
	AsOfBarTime         int64   `json:"asof_bar_time"`
	ExecutionBarTime    int64   `json:"execution_bar_time"`
	ExecutionLagBars    int     `json:"execution_lag_bars"`
	ModelType           string  `json:"model_type"`
	IsDeepModel         bool    `json:"is_deep_model"`
	DataPolicy          string  `json:"data_policy"`
	FeatureSchemaHash   string  `json:"feature_schema_hash"`
	ConfigHash          string  `json:"config_hash"`
	ShortBuyScore       float64 `json:"short_buy_score"`
	ShortSellScore      float64 `json:"short_sell_score"`
	ShortHoldScore      float64 `json:"short_hold_score"`
	ShortRiskScore      float64 `json:"short_risk_score"`
	ShortExpectedEdge   float64 `json:"short_expected_edge"`
	ShortTargetPosition float64 `json:"short_target_position"`
	ShortAction         string  `json:"short_action"`
	ModelConfidence     float64 `json:"model_confidence"`
}

type EquityPoint struct {
	Time     int64   `json:"time"`
	Equity   float64 `json:"equity"`
	Position float64 `json:"position"`
}

type Trade struct {
	Time           int64   `json:"time"`
	Action         string  `json:"action"`
	FromPosition   float64 `json:"from_position"`
	ToPosition     float64 `json:"to_position"`
	Price          float64 `json:"price"`
	FeeImpact      float64 `json:"fee_impact"`
	SlippageImpact float64 `json:"slippage_impact"`
	ExpectedEdge   float64 `json:"expected_edge"`
	Reason         string  `json:"reason"`
	HoldingBars    int     `json:"holding_bars"`
}

type MetricView struct {
	ROI                float64 `json:"roi"`
	CAGR               float64 `json:"cagr"`
	MaxDD              float64 `json:"maxdd"`
	MAR                float64 `json:"mar"`
	Sharpe             float64 `json:"sharpe"`
	Sortino            float64 `json:"sortino"`
	ProfitFactor       float64 `json:"profit_factor"`
	WinRate            float64 `json:"win_rate"`
	AverageTradeReturn float64 `json:"average_trade_return"`
	AverageHoldingBars float64 `json:"average_holding_bars"`
	Turnover           float64 `json:"turnover"`
	FeeImpact          float64 `json:"fee_impact"`
	SlippageImpact     float64 `json:"slippage_impact"`
	TimeInMarket       float64 `json:"time_in_market"`
	AveragePosition    float64 `json:"average_position"`
	Trades             int     `json:"trades"`
}

type ReplayReport struct {
	StrategyID      string        `json:"strategy_id"`
	Symbol          string        `json:"symbol"`
	Timeframe       string        `json:"timeframe"`
	ModelMetadata   ModelMetadata `json:"model_metadata"`
	Config          Config        `json:"config"`
	FeatureAudit    FeatureAudit  `json:"feature_audit"`
	ScorePointCount int           `json:"score_point_count"`
	ExecutionPolicy string        `json:"execution_policy"`
	Fallbacks       []string      `json:"fallbacks,omitempty"`
	EquityCurve     []EquityPoint `json:"equity_curve"`
	Trades          []Trade       `json:"trades"`
	ReplaySummary   MetricView    `json:"replay_summary"`
	ScoreSeries     []ScorePoint  `json:"score_series,omitempty"`
}

type BaselineReport struct {
	StrategyID string                `json:"strategy_id"`
	Symbol     string                `json:"symbol"`
	Timeframe  string                `json:"timeframe"`
	Runs       map[string]MetricView `json:"runs"`
}

type ControlComparison struct {
	Name    string     `json:"name"`
	Metrics MetricView `json:"metrics"`
}

type ShuffledDistribution struct {
	Seeds           int       `json:"seeds"`
	ROIs            []float64 `json:"rois"`
	MeanROI         float64   `json:"mean_roi"`
	MedianROI       float64   `json:"median_roi"`
	P95ROI          float64   `json:"p95_roi"`
	ModelPercentile float64   `json:"model_percentile"`
}

type ControlsReport struct {
	StrategyID          string                       `json:"strategy_id"`
	Symbol              string                       `json:"symbol"`
	Timeframe           string                       `json:"timeframe"`
	RandomOverlay       ControlComparison            `json:"random_overlay"`
	ShuffledShortScores ShuffledDistribution         `json:"shuffled_short_scores"`
	LaggedShortScores   map[string]ControlComparison `json:"lagged_short_scores"`
	NeutralShortScores  ControlComparison            `json:"neutral_short_scores"`
}

type CostStressRun struct {
	Name               string     `json:"name"`
	FeeMultiplier      float64    `json:"fee_multiplier"`
	SlippageMultiplier float64    `json:"slippage_multiplier"`
	Metrics            MetricView `json:"metrics"`
	CostStressPassed   bool       `json:"cost_stress_passed"`
}

type CostStressReport struct {
	StrategyID string                   `json:"strategy_id"`
	Symbol     string                   `json:"symbol"`
	Timeframe  string                   `json:"timeframe"`
	Runs       map[string]CostStressRun `json:"runs"`
	Verdict    string                   `json:"verdict"`
	Passed     bool                     `json:"passed"`
}

type WFOFold struct {
	FoldID                      string  `json:"fold_id"`
	Timeframe                   string  `json:"timeframe"`
	TrainStart                  int64   `json:"train_start"`
	TrainEnd                    int64   `json:"train_end"`
	TrainEffectiveEndAfterPurge int64   `json:"train_effective_end_after_purge"`
	TestStart                   int64   `json:"test_start"`
	TestEnd                     int64   `json:"test_end"`
	TrainSamples                int     `json:"train_samples"`
	TestSamples                 int     `json:"test_samples"`
	ShortTCNROI                 float64 `json:"short_tcn_roi"`
	BuyHoldROI                  float64 `json:"buy_hold_roi"`
	FlatROI                     float64 `json:"flat_roi"`
	BestSimpleRuleROI           float64 `json:"best_simple_rule_roi"`
	ROIDeltaVsFlat              float64 `json:"roi_delta_vs_flat"`
	ROIDeltaVsBuyHold           float64 `json:"roi_delta_vs_buy_hold"`
	ROIDeltaVsBestSimpleRule    float64 `json:"roi_delta_vs_best_simple_rule"`
	MARDelta                    float64 `json:"mar_delta"`
	MaxDDDelta                  float64 `json:"maxdd_delta"`
	Turnover                    float64 `json:"turnover"`
	BeatsFlat                   bool    `json:"beats_flat"`
	BeatsBuyHold                bool    `json:"beats_buy_hold"`
	BeatsSimpleRules            bool    `json:"beats_simple_rules"`
	BeatsRandom                 bool    `json:"beats_random"`
	BeatsShuffled               bool    `json:"beats_shuffled"`
	BeatsLagged                 bool    `json:"beats_lagged"`
	BeatsNeutral                bool    `json:"beats_neutral"`
	CostX2Passed                bool    `json:"cost_x2_passed"`
	CostX3Passed                bool    `json:"cost_x3_passed"`
	ShortTCNMaxDD               float64 `json:"short_tcn_maxdd"`
	ShortTCNMAR                 float64 `json:"short_tcn_mar"`
	ShortTCNTrades              int     `json:"short_tcn_trades"`
	RandomControlROI            float64 `json:"random_control_roi"`
	CostX2ROI                   float64 `json:"cost_x2_roi"`
	CostX3ROI                   float64 `json:"cost_x3_roi"`
}

type WFOReport struct {
	StrategyID              string    `json:"strategy_id"`
	Symbol                  string    `json:"symbol"`
	Timeframe               string    `json:"timeframe"`
	Folds                   []WFOFold `json:"folds"`
	PositiveROIDeltaFolds   int       `json:"positive_roi_delta_folds"`
	PositiveMARDeltaFolds   int       `json:"positive_mar_delta_folds"`
	FoldsBeatingControls    int       `json:"folds_beating_controls"`
	FoldsBeatingSimpleRules int       `json:"folds_beating_simple_rules"`
	MeanROIDelta            float64   `json:"mean_roi_delta"`
	MeanMARDelta            float64   `json:"mean_mar_delta"`
	MedianROIDelta          float64   `json:"median_roi_delta"`
	WorstFold               string    `json:"worst_fold"`
	BestFold                string    `json:"best_fold"`
	Verdict                 string    `json:"verdict"`
	NoLookaheadPassed       bool      `json:"no_lookahead_passed"`
	FeatureAuditPassed      bool      `json:"feature_audit_passed"`
}

type ResearchVerdict struct {
	Verdict            string     `json:"verdict"`
	ProductionEnabled  bool       `json:"production_enabled"`
	PromoteAllowed     bool       `json:"promote_allowed"`
	ResearchOnly       bool       `json:"research_only"`
	ShadowOnly         bool       `json:"shadow_only"`
	IsDeepModel        bool       `json:"is_deep_model"`
	Reason             string     `json:"reason"`
	FailedGates        []string   `json:"failed_gates,omitempty"`
	PromotionBlockers  []string   `json:"promotion_blockers"`
	NoLookaheadPassed  bool       `json:"no_lookahead_passed"`
	FeatureAuditPassed bool       `json:"feature_audit_passed"`
	CostStressPassed   bool       `json:"cost_stress_passed"`
	WFOSummary         *WFOReport `json:"wfo_summary,omitempty"`
}

type ArtifactDataRange struct {
	Start   string `json:"start"`
	End     string `json:"end"`
	StartMS int64  `json:"start_ms"`
	EndMS   int64  `json:"end_ms"`
}

type ArtifactManifestItem struct {
	Name   string `json:"name"`
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
}

type ArtifactManifest struct {
	Module               string                 `json:"module"`
	Symbol               string                 `json:"symbol"`
	Interval             string                 `json:"interval"`
	GeneratedAt          string                 `json:"generated_at"`
	DataRange            ArtifactDataRange      `json:"data_range"`
	Artifacts            []ArtifactManifestItem `json:"artifacts"`
	FeatureSchemaSHA256  string                 `json:"feature_schema_sha256"`
	ConfigSnapshotSHA256 string                 `json:"config_snapshot_sha256"`
	ModelSnapshotSHA256  string                 `json:"model_snapshot_sha256"`
	ProductionEnabled    bool                   `json:"production_enabled"`
	PromoteAllowed       bool                   `json:"promote_allowed"`
	ShadowOnly           bool                   `json:"shadow_only"`
	IsDeepModel          bool                   `json:"is_deep_model"`
	Verdict              string                 `json:"verdict"`
	PromotionBlockers    []string               `json:"promotion_blockers"`
}

type IntervalMetrics struct {
	ReplayROI                float64 `json:"replay_roi"`
	MaxDrawdown              float64 `json:"max_drawdown"`
	MAR                      float64 `json:"mar"`
	Trades                   int     `json:"trades"`
	WFOFolds                 int     `json:"wfo_folds"`
	WFOMeanROIDeltaVsFlat    float64 `json:"wfo_mean_roi_delta_vs_flat"`
	WFOPositiveROIDeltaFolds int     `json:"wfo_positive_roi_delta_folds"`
	BuyAndHoldROI            float64 `json:"buy_and_hold_roi"`
	BestSimpleRuleROI        float64 `json:"best_simple_rule_roi"`
	RandomROI                float64 `json:"random_roi"`
	ShuffledMeanROI          float64 `json:"shuffled_mean_roi"`
	CostX2ROI                float64 `json:"cost_x2_roi"`
	CostX3ROI                float64 `json:"cost_x3_roi"`
	Verdict                  string  `json:"verdict"`
	ProductionEnabled        bool    `json:"production_enabled"`
	PromoteAllowed           bool    `json:"promote_allowed"`
	ShadowOnly               bool    `json:"shadow_only"`
	IsDeepModel              bool    `json:"is_deep_model"`
	PromotionBlockerCount    int     `json:"promotion_blocker_count"`
	Available                bool    `json:"available"`
}

type ComparisonSummary struct {
	BetterReplayMAR          string `json:"better_replay_mar"`
	BetterCostResilience     string `json:"better_cost_resilience"`
	BetterWFOStability       string `json:"better_wfo_stability"`
	RecommendedResearchFocus string `json:"recommended_research_focus"`
}

type IntervalCompareReport struct {
	Module            string                      `json:"module"`
	Symbol            string                      `json:"symbol"`
	Intervals         []string                    `json:"intervals"`
	GeneratedAt       string                      `json:"generated_at"`
	Verdict           string                      `json:"verdict"`
	ProductionEnabled bool                        `json:"production_enabled"`
	PromoteAllowed    bool                        `json:"promote_allowed"`
	ShadowOnly        bool                        `json:"shadow_only"`
	IsDeepModel       bool                        `json:"is_deep_model"`
	Metrics           map[string]IntervalMetrics  `json:"metrics"`
	MissingArtifacts  []string                    `json:"missing_artifacts,omitempty"`
	ComparisonSummary ComparisonSummary           `json:"comparison_summary"`
	PromotionBlockers []string                    `json:"promotion_blockers"`
	ArtifactManifests map[string]ArtifactManifest `json:"artifact_manifests,omitempty"`
}

type DiagnosticsSummary struct {
	ReplayROI                float64 `json:"replay_roi"`
	MaxDrawdown              float64 `json:"max_drawdown"`
	MAR                      float64 `json:"mar"`
	Trades                   int     `json:"trades"`
	WFOFolds                 int     `json:"wfo_folds"`
	WFOMeanROIDeltaVsFlat    float64 `json:"wfo_mean_roi_delta_vs_flat"`
	WFOPositiveROIDeltaFolds int     `json:"wfo_positive_roi_delta_folds"`
	CostX2ROI                float64 `json:"cost_x2_roi"`
	CostX3ROI                float64 `json:"cost_x3_roi"`
}

type PeriodAttribution struct {
	Period      string  `json:"period"`
	Start       string  `json:"start"`
	End         string  `json:"end"`
	StartMS     int64   `json:"start_ms"`
	EndMS       int64   `json:"end_ms"`
	ROI         float64 `json:"roi"`
	MaxDrawdown float64 `json:"max_drawdown"`
	Trades      int     `json:"trades"`
	AvgTradeROI float64 `json:"avg_trade_roi"`
	WinRate     float64 `json:"win_rate"`
	CostX2ROI   float64 `json:"cost_x2_roi"`
	CostX3ROI   float64 `json:"cost_x3_roi"`
}

type PnLConcentration struct {
	Top5PercentPeriodsShare  float64 `json:"top_5_percent_periods_share"`
	Top10PercentPeriodsShare float64 `json:"top_10_percent_periods_share"`
	LargestWinShare          float64 `json:"largest_win_share"`
	LargestLossShare         float64 `json:"largest_loss_share"`
}

type TimeAttributionReport struct {
	Module             string              `json:"module"`
	Symbol             string              `json:"symbol"`
	Interval           string              `json:"interval"`
	GeneratedAt        string              `json:"generated_at"`
	ProductionEnabled  bool                `json:"production_enabled"`
	PromoteAllowed     bool                `json:"promote_allowed"`
	ShadowOnly         bool                `json:"shadow_only"`
	IsDeepModel        bool                `json:"is_deep_model"`
	Verdict            string              `json:"verdict"`
	ByYear             []PeriodAttribution `json:"by_year"`
	ByQuarter          []PeriodAttribution `json:"by_quarter"`
	ByMonth            []PeriodAttribution `json:"by_month"`
	BestPeriods        []PeriodAttribution `json:"best_periods"`
	WorstPeriods       []PeriodAttribution `json:"worst_periods"`
	DrawdownPeriods    []PeriodAttribution `json:"drawdown_periods"`
	PnLConcentration   PnLConcentration    `json:"pnl_concentration"`
	DiagnosticBlockers []string            `json:"diagnostic_blockers"`
}

type WFOFoldDetail struct {
	FoldIndex        int      `json:"fold_index"`
	FoldID           string   `json:"fold_id"`
	TrainStart       string   `json:"train_start"`
	TrainEnd         string   `json:"train_end"`
	TestStart        string   `json:"test_start"`
	TestEnd          string   `json:"test_end"`
	TrainStartMS     int64    `json:"train_start_ms"`
	TrainEndMS       int64    `json:"train_end_ms"`
	TestStartMS      int64    `json:"test_start_ms"`
	TestEndMS        int64    `json:"test_end_ms"`
	TrainRows        int      `json:"train_rows"`
	TestRows         int      `json:"test_rows"`
	ROI              float64  `json:"roi"`
	ROIDeltaVsFlat   float64  `json:"roi_delta_vs_flat"`
	MaxDrawdown      float64  `json:"max_drawdown"`
	MAR              float64  `json:"mar"`
	Trades           int      `json:"trades"`
	BuyAndHoldROI    float64  `json:"buy_and_hold_roi"`
	FlatROI          float64  `json:"flat_roi"`
	RandomControlROI float64  `json:"random_control_roi"`
	CostX2ROI        float64  `json:"cost_x2_roi"`
	CostX3ROI        float64  `json:"cost_x3_roi"`
	PositiveROIDelta bool     `json:"positive_roi_delta"`
	BlockerTags      []string `json:"blocker_tags"`
}

type WFOFoldStability struct {
	PositiveROIDeltaFolds int     `json:"positive_roi_delta_folds"`
	NegativeROIDeltaFolds int     `json:"negative_roi_delta_folds"`
	MeanROIDelta          float64 `json:"mean_roi_delta"`
	MedianROIDelta        float64 `json:"median_roi_delta"`
	StdROIDelta           float64 `json:"std_roi_delta"`
	WorstFoldROIDelta     float64 `json:"worst_fold_roi_delta"`
	BestFoldROIDelta      float64 `json:"best_fold_roi_delta"`
}

type WFOFoldDiagnosticsReport struct {
	Module            string           `json:"module"`
	Symbol            string           `json:"symbol"`
	Interval          string           `json:"interval"`
	GeneratedAt       string           `json:"generated_at"`
	ProductionEnabled bool             `json:"production_enabled"`
	PromoteAllowed    bool             `json:"promote_allowed"`
	ShadowOnly        bool             `json:"shadow_only"`
	IsDeepModel       bool             `json:"is_deep_model"`
	Verdict           string           `json:"verdict"`
	Folds             []WFOFoldDetail  `json:"folds"`
	FoldStability     WFOFoldStability `json:"fold_stability"`
}

type ScoreDistribution struct {
	Min    float64 `json:"min"`
	P05    float64 `json:"p05"`
	P25    float64 `json:"p25"`
	Median float64 `json:"median"`
	P75    float64 `json:"p75"`
	P95    float64 `json:"p95"`
	Max    float64 `json:"max"`
}

type ScoreBucketDiagnostic struct {
	Bucket              string  `json:"bucket"`
	ScoreMin            float64 `json:"score_min"`
	ScoreMax            float64 `json:"score_max"`
	Count               int     `json:"count"`
	MeanForwardReturn   float64 `json:"mean_forward_return"`
	MedianForwardReturn float64 `json:"median_forward_return"`
	HitRate             float64 `json:"hit_rate"`
	AvgTradeROI         float64 `json:"avg_trade_roi"`
	Trades              int     `json:"trades"`
}

type ScoreCalibration struct {
	MonotonicityHint         string  `json:"monotonicity_hint"`
	TopBucketEdgeVsMiddle    float64 `json:"top_bucket_edge_vs_middle"`
	BottomBucketEdgeVsMiddle float64 `json:"bottom_bucket_edge_vs_middle"`
	UsableSignalHint         string  `json:"usable_signal_hint"`
}

type ScoreDiagnosticsReport struct {
	Module            string                  `json:"module"`
	Symbol            string                  `json:"symbol"`
	Interval          string                  `json:"interval"`
	GeneratedAt       string                  `json:"generated_at"`
	ProductionEnabled bool                    `json:"production_enabled"`
	PromoteAllowed    bool                    `json:"promote_allowed"`
	ShadowOnly        bool                    `json:"shadow_only"`
	IsDeepModel       bool                    `json:"is_deep_model"`
	Verdict           string                  `json:"verdict"`
	ScoreDistribution ScoreDistribution       `json:"score_distribution"`
	ScoreBuckets      []ScoreBucketDiagnostic `json:"score_buckets"`
	Calibration       ScoreCalibration        `json:"calibration"`
}

type RegimeDefinitions struct {
	Trend      string `json:"trend"`
	Volatility string `json:"volatility"`
	Drawdown   string `json:"drawdown"`
}

type RegimeMetric struct {
	Regime      string  `json:"regime"`
	Rows        int     `json:"rows"`
	Trades      int     `json:"trades"`
	ROI         float64 `json:"roi"`
	MaxDrawdown float64 `json:"max_drawdown"`
	MAR         float64 `json:"mar"`
	AvgTradeROI float64 `json:"avg_trade_roi"`
	WinRate     float64 `json:"win_rate"`
	WFOROIDelta float64 `json:"wfo_roi_delta"`
	CostX2ROI   float64 `json:"cost_x2_roi"`
	CostX3ROI   float64 `json:"cost_x3_roi"`
}

type RegimeDiagnosticsReport struct {
	Module                 string            `json:"module"`
	Symbol                 string            `json:"symbol"`
	Interval               string            `json:"interval"`
	GeneratedAt            string            `json:"generated_at"`
	ProductionEnabled      bool              `json:"production_enabled"`
	PromoteAllowed         bool              `json:"promote_allowed"`
	ShadowOnly             bool              `json:"shadow_only"`
	IsDeepModel            bool              `json:"is_deep_model"`
	Verdict                string            `json:"verdict"`
	RegimeDefinitions      RegimeDefinitions `json:"regime_definitions"`
	ByTrendRegime          []RegimeMetric    `json:"by_trend_regime"`
	ByVolatilityRegime     []RegimeMetric    `json:"by_volatility_regime"`
	ByMarketDrawdownRegime []RegimeMetric    `json:"by_market_drawdown_regime"`
}

type FeatureGroup struct {
	Name     string   `json:"name"`
	Features []string `json:"features"`
}

type LeaveOneGroupOutDiagnostic struct {
	FeatureGroup          string  `json:"feature_group"`
	ReplayROI             float64 `json:"replay_roi"`
	MaxDrawdown           float64 `json:"max_drawdown"`
	MAR                   float64 `json:"mar"`
	Trades                int     `json:"trades"`
	WFOMeanROIDeltaVsFlat float64 `json:"wfo_mean_roi_delta_vs_flat"`
	PositiveWFOFolds      int     `json:"positive_wfo_folds"`
	DeltaVsFullModel      float64 `json:"delta_vs_full_model"`
	Interpretation        string  `json:"interpretation"`
}

type PermutationDiagnostic struct {
	FeatureGroup           string  `json:"feature_group"`
	PermutedReplayROI      float64 `json:"permuted_replay_roi"`
	PermutedWFOMeanDelta   float64 `json:"permuted_wfo_mean_delta"`
	DegradationVsFullModel float64 `json:"degradation_vs_full_model"`
	Interpretation         string  `json:"interpretation"`
}

type FeatureDiagnosticsReport struct {
	Module            string                       `json:"module"`
	Symbol            string                       `json:"symbol"`
	Interval          string                       `json:"interval"`
	GeneratedAt       string                       `json:"generated_at"`
	ProductionEnabled bool                         `json:"production_enabled"`
	PromoteAllowed    bool                         `json:"promote_allowed"`
	ShadowOnly        bool                         `json:"shadow_only"`
	IsDeepModel       bool                         `json:"is_deep_model"`
	Verdict           string                       `json:"verdict"`
	DiagnosticsMode   string                       `json:"diagnostics_mode"`
	FeatureGroups     []FeatureGroup               `json:"feature_groups"`
	LeaveOneGroupOut  []LeaveOneGroupOutDiagnostic `json:"leave_one_group_out"`
	PermutationChecks []PermutationDiagnostic      `json:"permutation_checks"`
}

type ThresholdGridPoint struct {
	Threshold             float64 `json:"threshold"`
	MinTradeGapBars       int     `json:"min_trade_gap_bars"`
	CooldownBars          int     `json:"cooldown_bars"`
	ReplayROI             float64 `json:"replay_roi"`
	MaxDrawdown           float64 `json:"max_drawdown"`
	MAR                   float64 `json:"mar"`
	Trades                int     `json:"trades"`
	AvgTradeROI           float64 `json:"avg_trade_roi"`
	CostX2ROI             float64 `json:"cost_x2_roi"`
	CostX3ROI             float64 `json:"cost_x3_roi"`
	WFOMeanROIDeltaVsFlat float64 `json:"wfo_mean_roi_delta_vs_flat"`
	PositiveWFOFolds      int     `json:"positive_wfo_folds"`
}

type ThresholdSensitivityReport struct {
	Module                  string               `json:"module"`
	Symbol                  string               `json:"symbol"`
	Interval                string               `json:"interval"`
	GeneratedAt             string               `json:"generated_at"`
	ProductionEnabled       bool                 `json:"production_enabled"`
	PromoteAllowed          bool                 `json:"promote_allowed"`
	ShadowOnly              bool                 `json:"shadow_only"`
	IsDeepModel             bool                 `json:"is_deep_model"`
	Verdict                 string               `json:"verdict"`
	Note                    string               `json:"note"`
	CurrentThreshold        float64              `json:"current_threshold"`
	Grid                    []ThresholdGridPoint `json:"grid"`
	SelectedThresholdPolicy string               `json:"selected_threshold_policy"`
}

type CostSensitivityPoint struct {
	CostMultiplier float64 `json:"cost_multiplier"`
	ROI            float64 `json:"roi"`
	MaxDrawdown    float64 `json:"max_drawdown"`
	MAR            float64 `json:"mar"`
	Trades         int     `json:"trades"`
}

type CostSensitivityReport struct {
	Multipliers                     []CostSensitivityPoint `json:"multipliers"`
	BreakevenCostMultiplierEstimate float64                `json:"breakeven_cost_multiplier_estimate"`
}

type LeakageCheckStatus struct {
	Status string `json:"status"`
	Reason string `json:"reason,omitempty"`
}

type LeakageChecksReport struct {
	Module                   string             `json:"module"`
	Symbol                   string             `json:"symbol"`
	Interval                 string             `json:"interval"`
	GeneratedAt              string             `json:"generated_at"`
	ProductionEnabled        bool               `json:"production_enabled"`
	PromoteAllowed           bool               `json:"promote_allowed"`
	ShadowOnly               bool               `json:"shadow_only"`
	IsDeepModel              bool               `json:"is_deep_model"`
	Verdict                  string             `json:"verdict"`
	TrainStart               string             `json:"train_start"`
	TrainEnd                 string             `json:"train_end"`
	TestStart                string             `json:"test_start"`
	TestEnd                  string             `json:"test_end"`
	TrainRows                int                `json:"train_rows"`
	TestRows                 int                `json:"test_rows"`
	TrainTestOverlapDetected bool               `json:"train_test_overlap_detected"`
	FeatureFutureShiftCheck  LeakageCheckStatus `json:"feature_future_shift_check"`
	LabelShuffleDegradation  LeakageCheckStatus `json:"label_shuffle_degradation"`
	RandomControlDegradation LeakageCheckStatus `json:"random_control_degradation"`
	TimeReverseCheck         LeakageCheckStatus `json:"time_reverse_check"`
	EmbargoGapBars           int                `json:"embargo_gap_bars"`
	Warnings                 []string           `json:"warnings"`
	DiagnosticBlockers       []string           `json:"diagnostic_blockers"`
}

type DiagnosticsReport struct {
	Module               string                     `json:"module"`
	Symbol               string                     `json:"symbol"`
	Interval             string                     `json:"interval"`
	GeneratedAt          string                     `json:"generated_at"`
	ProductionEnabled    bool                       `json:"production_enabled"`
	PromoteAllowed       bool                       `json:"promote_allowed"`
	ShadowOnly           bool                       `json:"shadow_only"`
	IsDeepModel          bool                       `json:"is_deep_model"`
	Verdict              string                     `json:"verdict"`
	DiagnosticsOnly      bool                       `json:"diagnostics_only"`
	DiagnosticsVersion   int                        `json:"diagnostics_version"`
	Summary              DiagnosticsSummary         `json:"summary"`
	TimeAttribution      TimeAttributionReport      `json:"time_attribution"`
	WFODiagnostics       WFOFoldDiagnosticsReport   `json:"wfo_diagnostics"`
	ScoreDiagnostics     ScoreDiagnosticsReport     `json:"score_diagnostics"`
	RegimeDiagnostics    RegimeDiagnosticsReport    `json:"regime_diagnostics"`
	FeatureDiagnostics   FeatureDiagnosticsReport   `json:"feature_diagnostics"`
	ThresholdSensitivity ThresholdSensitivityReport `json:"threshold_sensitivity"`
	CostSensitivity      CostSensitivityReport      `json:"cost_sensitivity"`
	LeakageChecks        LeakageChecksReport        `json:"leakage_checks"`
	DiagnosticBlockers   []string                   `json:"diagnostic_blockers"`
}

type DiagnosticComparison struct {
	BetterReplayMAR           string `json:"better_replay_mar"`
	BetterCostResilience      string `json:"better_cost_resilience"`
	BetterWFOStability        string `json:"better_wfo_stability"`
	LowerTradeFrequency       string `json:"lower_trade_frequency"`
	BetterScoreMonotonicity   string `json:"better_score_monotonicity"`
	LowerPnLConcentration     string `json:"lower_pnl_concentration"`
	BetterRegimeRobustness    string `json:"better_regime_robustness"`
	BetterFeatureStability    string `json:"better_feature_ablation_stability"`
	LowerThresholdSensitivity string `json:"lower_threshold_sensitivity"`
	FewerLeakageWarnings      string `json:"fewer_leakage_warnings"`
}

type DiagnosticsResearchConclusion struct {
	PrimaryFocus             string `json:"primary_focus"`
	OneHourRole              string `json:"one_hour_role"`
	FourHourRole             string `json:"four_hour_role"`
	ProductionRecommendation string `json:"production_recommendation"`
}

type DiagnosticsCompareReport struct {
	Module               string                        `json:"module"`
	Symbol               string                        `json:"symbol"`
	Intervals            []string                      `json:"intervals"`
	GeneratedAt          string                        `json:"generated_at"`
	Verdict              string                        `json:"verdict"`
	ProductionEnabled    bool                          `json:"production_enabled"`
	PromoteAllowed       bool                          `json:"promote_allowed"`
	ShadowOnly           bool                          `json:"shadow_only"`
	IsDeepModel          bool                          `json:"is_deep_model"`
	DiagnosticsOnly      bool                          `json:"diagnostics_only"`
	MissingArtifacts     []string                      `json:"missing_artifacts,omitempty"`
	DiagnosticComparison DiagnosticComparison          `json:"diagnostic_comparison"`
	ResearchConclusion   DiagnosticsResearchConclusion `json:"research_conclusion"`
	PromotionBlockers    []string                      `json:"promotion_blockers"`
}

type FrozenPolicy struct {
	NoParameterSelection bool `json:"no_parameter_selection"`
	NoAutoTuning         bool `json:"no_auto_tuning"`
	NoConfigWriteback    bool `json:"no_config_writeback"`
	ExistingConfigOnly   bool `json:"existing_config_only"`
}

type FrozenBaseline struct {
	Module                string       `json:"module"`
	Symbol                string       `json:"symbol"`
	Interval              string       `json:"interval"`
	GeneratedAt           string       `json:"generated_at"`
	FrozenBaselineVersion int          `json:"frozen_baseline_version"`
	ConfigSource          string       `json:"config_source"`
	FeatureSchemaSource   string       `json:"feature_schema_source"`
	ModelSnapshotSource   string       `json:"model_snapshot_source"`
	ConfigSHA256          string       `json:"config_sha256"`
	FeatureSchemaSHA256   string       `json:"feature_schema_sha256"`
	ModelSnapshotSHA256   string       `json:"model_snapshot_sha256"`
	FrozenPolicy          FrozenPolicy `json:"frozen_policy"`
	ProductionEnabled     bool         `json:"production_enabled"`
	PromoteAllowed        bool         `json:"promote_allowed"`
	ShadowOnly            bool         `json:"shadow_only"`
	IsDeepModel           bool         `json:"is_deep_model"`
	DiagnosticsOnly       bool         `json:"diagnostics_only"`
	ValidationOnly        bool         `json:"validation_only"`
	Verdict               string       `json:"verdict"`
}

type OOSHoldoutReport struct {
	Module                string   `json:"module"`
	Symbol                string   `json:"symbol"`
	Interval              string   `json:"interval"`
	GeneratedAt           string   `json:"generated_at"`
	FrozenBaselineSHA256  string   `json:"frozen_baseline_sha256"`
	ValidationModelPolicy string   `json:"validation_model_policy"`
	TrainStart            string   `json:"train_start"`
	TrainEnd              string   `json:"train_end"`
	HoldoutStart          string   `json:"holdout_start"`
	HoldoutEnd            string   `json:"holdout_end"`
	TrainRows             int      `json:"train_rows"`
	HoldoutRows           int      `json:"holdout_rows"`
	HoldoutROI            float64  `json:"holdout_roi"`
	MaxDrawdown           float64  `json:"max_drawdown"`
	MAR                   float64  `json:"mar"`
	Trades                int      `json:"trades"`
	WinRate               float64  `json:"win_rate"`
	AvgTradeROI           float64  `json:"avg_trade_roi"`
	ROIDeltaVsFlat        float64  `json:"roi_delta_vs_flat"`
	ROIDeltaVsBuyAndHold  float64  `json:"roi_delta_vs_buy_and_hold"`
	CostX2ROI             float64  `json:"cost_x2_roi"`
	CostX3ROI             float64  `json:"cost_x3_roi"`
	RandomControlROI      float64  `json:"random_control_roi"`
	ShuffledMeanROI       float64  `json:"shuffled_mean_roi"`
	NeutralControlROI     float64  `json:"neutral_control_roi"`
	HoldoutPassHint       string   `json:"holdout_pass_hint"`
	Blockers              []string `json:"blockers"`
	ProductionEnabled     bool     `json:"production_enabled"`
	PromoteAllowed        bool     `json:"promote_allowed"`
	ShadowOnly            bool     `json:"shadow_only"`
	IsDeepModel           bool     `json:"is_deep_model"`
	DiagnosticsOnly       bool     `json:"diagnostics_only"`
	ValidationOnly        bool     `json:"validation_only"`
	Verdict               string   `json:"verdict"`
}

type SplitValidationSummary struct {
	SplitName            string  `json:"split_name"`
	FoldCount            int     `json:"fold_count"`
	PositiveFolds        int     `json:"positive_folds"`
	NegativeFolds        int     `json:"negative_folds"`
	MeanROIDeltaVsFlat   float64 `json:"mean_roi_delta_vs_flat"`
	MedianROIDeltaVsFlat float64 `json:"median_roi_delta_vs_flat"`
	StdROIDelta          float64 `json:"std_roi_delta"`
	WorstFoldDelta       float64 `json:"worst_fold_delta"`
	BestFoldDelta        float64 `json:"best_fold_delta"`
	MeanTrades           float64 `json:"mean_trades"`
	WorstFoldTrades      int     `json:"worst_fold_trades"`
	CostX2MeanROI        float64 `json:"cost_x2_mean_roi"`
	CostX3MeanROI        float64 `json:"cost_x3_mean_roi"`
	Assessment           string  `json:"assessment"`
}

type SplitRobustnessReport struct {
	Module               string                   `json:"module"`
	Symbol               string                   `json:"symbol"`
	Interval             string                   `json:"interval"`
	GeneratedAt          string                   `json:"generated_at"`
	FrozenBaselineSHA256 string                   `json:"frozen_baseline_sha256"`
	Splits               []SplitValidationSummary `json:"splits"`
	Blockers             []string                 `json:"blockers"`
	ProductionEnabled    bool                     `json:"production_enabled"`
	PromoteAllowed       bool                     `json:"promote_allowed"`
	ShadowOnly           bool                     `json:"shadow_only"`
	IsDeepModel          bool                     `json:"is_deep_model"`
	DiagnosticsOnly      bool                     `json:"diagnostics_only"`
	ValidationOnly       bool                     `json:"validation_only"`
	Verdict              string                   `json:"verdict"`
}

type ExecutionDelayPoint struct {
	DelayBars        int     `json:"delay_bars"`
	ReplayROI        float64 `json:"replay_roi"`
	MaxDrawdown      float64 `json:"max_drawdown"`
	MAR              float64 `json:"mar"`
	Trades           int     `json:"trades"`
	AvgTradeROI      float64 `json:"avg_trade_roi"`
	CostX2ROI        float64 `json:"cost_x2_roi"`
	CostX3ROI        float64 `json:"cost_x3_roi"`
	ROIDeltaVsDelay0 float64 `json:"roi_delta_vs_delay0"`
	Assessment       string  `json:"assessment"`
}

type ExecutionDelayReport struct {
	Module               string                `json:"module"`
	Symbol               string                `json:"symbol"`
	Interval             string                `json:"interval"`
	GeneratedAt          string                `json:"generated_at"`
	FrozenBaselineSHA256 string                `json:"frozen_baseline_sha256"`
	Note                 string                `json:"note"`
	Grid                 []ExecutionDelayPoint `json:"grid"`
	Blockers             []string              `json:"blockers"`
	ProductionEnabled    bool                  `json:"production_enabled"`
	PromoteAllowed       bool                  `json:"promote_allowed"`
	ShadowOnly           bool                  `json:"shadow_only"`
	IsDeepModel          bool                  `json:"is_deep_model"`
	DiagnosticsOnly      bool                  `json:"diagnostics_only"`
	ValidationOnly       bool                  `json:"validation_only"`
	Verdict              string                `json:"verdict"`
}

type TemporalIntegrityItem struct {
	Name   string `json:"name"`
	Status string `json:"status"`
	Reason string `json:"reason,omitempty"`
}

type MissingGapSummary struct {
	ExpectedGapMS int64 `json:"expected_gap_ms"`
	LargeGaps     int   `json:"large_gaps"`
	ZeroGaps      int   `json:"zero_gaps"`
}

type TemporalIntegrityReport struct {
	Module               string                  `json:"module"`
	Symbol               string                  `json:"symbol"`
	Interval             string                  `json:"interval"`
	GeneratedAt          string                  `json:"generated_at"`
	FrozenBaselineSHA256 string                  `json:"frozen_baseline_sha256"`
	Status               string                  `json:"status"`
	CheckedItems         []TemporalIntegrityItem `json:"checked_items"`
	FailedItems          []TemporalIntegrityItem `json:"failed_items"`
	UnknownItems         []TemporalIntegrityItem `json:"unknown_items"`
	MissingGapsSummary   MissingGapSummary       `json:"missing_timestamp_gaps_summary"`
	Warnings             []string                `json:"warnings"`
	BlockersToAdd        []string                `json:"blockers_to_add"`
	ProductionEnabled    bool                    `json:"production_enabled"`
	PromoteAllowed       bool                    `json:"promote_allowed"`
	ShadowOnly           bool                    `json:"shadow_only"`
	IsDeepModel          bool                    `json:"is_deep_model"`
	DiagnosticsOnly      bool                    `json:"diagnostics_only"`
	ValidationOnly       bool                    `json:"validation_only"`
	Verdict              string                  `json:"verdict"`
}

type ThresholdPerturbationPoint struct {
	Perturbation float64 `json:"perturbation"`
	Threshold    float64 `json:"threshold"`
	ReplayROI    float64 `json:"replay_roi"`
	MaxDrawdown  float64 `json:"max_drawdown"`
	MAR          float64 `json:"mar"`
	Trades       int     `json:"trades"`
	CostX2ROI    float64 `json:"cost_x2_roi"`
	CostX3ROI    float64 `json:"cost_x3_roi"`
	WFOMeanDelta float64 `json:"wfo_mean_delta"`
	Assessment   string  `json:"assessment"`
}

type ThresholdPerturbationReport struct {
	Module                  string                       `json:"module"`
	Symbol                  string                       `json:"symbol"`
	Interval                string                       `json:"interval"`
	GeneratedAt             string                       `json:"generated_at"`
	FrozenBaselineSHA256    string                       `json:"frozen_baseline_sha256"`
	Note                    string                       `json:"note"`
	CurrentThreshold        float64                      `json:"current_threshold"`
	SelectedThresholdPolicy string                       `json:"selected_threshold_policy"`
	Grid                    []ThresholdPerturbationPoint `json:"grid"`
	Blockers                []string                     `json:"blockers"`
	ProductionEnabled       bool                         `json:"production_enabled"`
	PromoteAllowed          bool                         `json:"promote_allowed"`
	ShadowOnly              bool                         `json:"shadow_only"`
	IsDeepModel             bool                         `json:"is_deep_model"`
	DiagnosticsOnly         bool                         `json:"diagnostics_only"`
	ValidationOnly          bool                         `json:"validation_only"`
	Verdict                 string                       `json:"verdict"`
}

type JointStressPoint struct {
	CostMultiplier     float64 `json:"cost_multiplier"`
	SlippageMultiplier float64 `json:"slippage_multiplier"`
	ExecutionDelayBars int     `json:"execution_delay_bars"`
	ROI                float64 `json:"roi"`
	MaxDrawdown        float64 `json:"max_drawdown"`
	MAR                float64 `json:"mar"`
	Trades             int     `json:"trades"`
	Assessment         string  `json:"assessment"`
}

type JointStressSummary struct {
	PassCount             int     `json:"pass_count"`
	FailCount             int     `json:"fail_count"`
	WorstCaseROI          float64 `json:"worst_case_roi"`
	WorstCaseMAR          float64 `json:"worst_case_mar"`
	RobustRegionCount     int     `json:"robust_region_count"`
	FragileRegionCount    int     `json:"fragile_region_count"`
	BreakevenBoundaryHint string  `json:"breakeven_boundary_hint"`
}

type JointStressReport struct {
	Module               string             `json:"module"`
	Symbol               string             `json:"symbol"`
	Interval             string             `json:"interval"`
	GeneratedAt          string             `json:"generated_at"`
	FrozenBaselineSHA256 string             `json:"frozen_baseline_sha256"`
	Grid                 []JointStressPoint `json:"grid"`
	Summary              JointStressSummary `json:"summary"`
	Blockers             []string           `json:"blockers"`
	ProductionEnabled    bool               `json:"production_enabled"`
	PromoteAllowed       bool               `json:"promote_allowed"`
	ShadowOnly           bool               `json:"shadow_only"`
	IsDeepModel          bool               `json:"is_deep_model"`
	DiagnosticsOnly      bool               `json:"diagnostics_only"`
	ValidationOnly       bool               `json:"validation_only"`
	Verdict              string             `json:"verdict"`
}

type RiskFilterBucket struct {
	Bucket            string  `json:"bucket"`
	Count             int     `json:"count"`
	ValueMin          float64 `json:"value_min"`
	ValueMax          float64 `json:"value_max"`
	MeanForwardReturn float64 `json:"mean_forward_return"`
	HitRate           float64 `json:"hit_rate"`
}

type RiskFilterTriggerDependency struct {
	TradesWhenFilterOn  int     `json:"trades_when_filter_on"`
	TradesWhenFilterOff int     `json:"trades_when_filter_off"`
	ROIWhenFilterOn     float64 `json:"roi_when_filter_on"`
	ROIWhenFilterOff    float64 `json:"roi_when_filter_off"`
}

type RiskFilterBaselines struct {
	RiskFilterOnlyROI     float64 `json:"risk_filter_only_roi"`
	NoRiskFilterROI       float64 `json:"no_risk_filter_roi"`
	ShuffledRiskFilterROI float64 `json:"shuffled_risk_filter_roi"`
}

type RiskFilterAssessment struct {
	DependencyLevel       string   `json:"dependency_level"`
	PossibleRuleDominance bool     `json:"possible_rule_dominance"`
	PossibleOverfit       bool     `json:"possible_overfit"`
	Notes                 []string `json:"notes"`
}

type RiskFilterAuditReport struct {
	Module                 string                      `json:"module"`
	Symbol                 string                      `json:"symbol"`
	Interval               string                      `json:"interval"`
	GeneratedAt            string                      `json:"generated_at"`
	FrozenBaselineSHA256   string                      `json:"frozen_baseline_sha256"`
	RiskFilterFeatures     []string                    `json:"risk_filter_features"`
	MissingRate            float64                     `json:"missing_rate"`
	Distribution           ScoreDistribution           `json:"distribution"`
	FutureReturnBuckets    []RiskFilterBucket          `json:"future_return_buckets"`
	TradeTriggerDependency RiskFilterTriggerDependency `json:"trade_trigger_dependency"`
	Baselines              RiskFilterBaselines         `json:"baselines"`
	Assessment             RiskFilterAssessment        `json:"assessment"`
	Status                 string                      `json:"status"`
	UnknownReason          string                      `json:"unknown_reason,omitempty"`
	Blockers               []string                    `json:"blockers"`
	ProductionEnabled      bool                        `json:"production_enabled"`
	PromoteAllowed         bool                        `json:"promote_allowed"`
	ShadowOnly             bool                        `json:"shadow_only"`
	IsDeepModel            bool                        `json:"is_deep_model"`
	DiagnosticsOnly        bool                        `json:"diagnostics_only"`
	ValidationOnly         bool                        `json:"validation_only"`
	Verdict                string                      `json:"verdict"`
}

type ValidationReport struct {
	Module                string                      `json:"module"`
	Symbol                string                      `json:"symbol"`
	Interval              string                      `json:"interval"`
	GeneratedAt           string                      `json:"generated_at"`
	ProductionEnabled     bool                        `json:"production_enabled"`
	PromoteAllowed        bool                        `json:"promote_allowed"`
	ShadowOnly            bool                        `json:"shadow_only"`
	IsDeepModel           bool                        `json:"is_deep_model"`
	DiagnosticsOnly       bool                        `json:"diagnostics_only"`
	ValidationOnly        bool                        `json:"validation_only"`
	Verdict               string                      `json:"verdict"`
	FrozenBaseline        FrozenBaseline              `json:"frozen_baseline"`
	OOSHoldout            OOSHoldoutReport            `json:"oos_holdout"`
	SplitRobustness       SplitRobustnessReport       `json:"split_robustness"`
	ExecutionDelay        ExecutionDelayReport        `json:"execution_delay"`
	TemporalIntegrity     TemporalIntegrityReport     `json:"temporal_integrity"`
	ThresholdPerturbation ThresholdPerturbationReport `json:"threshold_perturbation"`
	JointStress           JointStressReport           `json:"joint_stress"`
	RiskFilterAudit       RiskFilterAuditReport       `json:"risk_filter_audit"`
	ValidationBlockers    []string                    `json:"validation_blockers"`
}

type ValidationComparison struct {
	BetterOOSHoldout               string `json:"better_oos_holdout"`
	BetterSplitRobustness          string `json:"better_split_robustness"`
	BetterExecutionDelayRobustness string `json:"better_execution_delay_robustness"`
	BetterThresholdStability       string `json:"better_threshold_stability"`
	BetterJointStressResilience    string `json:"better_joint_stress_resilience"`
	LowerRiskFilterDependency      string `json:"lower_risk_filter_dependency"`
	FewerTemporalIntegrityWarnings string `json:"fewer_temporal_integrity_warnings"`
}

type ValidationResearchConclusion struct {
	PrimaryResearchSubject   string   `json:"primary_research_subject"`
	OneHourRole              string   `json:"one_hour_role"`
	ProductionRecommendation string   `json:"production_recommendation"`
	NextResearchFocus        []string `json:"next_research_focus"`
}

type ValidationCompareReport struct {
	Module             string                       `json:"module"`
	Symbol             string                       `json:"symbol"`
	Intervals          []string                     `json:"intervals"`
	GeneratedAt        string                       `json:"generated_at"`
	ProductionEnabled  bool                         `json:"production_enabled"`
	PromoteAllowed     bool                         `json:"promote_allowed"`
	ShadowOnly         bool                         `json:"shadow_only"`
	IsDeepModel        bool                         `json:"is_deep_model"`
	DiagnosticsOnly    bool                         `json:"diagnostics_only"`
	ValidationOnly     bool                         `json:"validation_only"`
	Verdict            string                       `json:"verdict"`
	MissingArtifacts   []string                     `json:"missing_artifacts,omitempty"`
	Comparison         ValidationComparison         `json:"comparison"`
	ResearchConclusion ValidationResearchConclusion `json:"research_conclusion"`
	PromotionBlockers  []string                     `json:"promotion_blockers"`
}

type DecompositionScenario struct {
	Name        string     `json:"name"`
	Description string     `json:"description"`
	Metrics     MetricView `json:"metrics"`
	CostX2ROI   float64    `json:"cost_x2_roi"`
	CostX3ROI   float64    `json:"cost_x3_roi"`
	Comparable  bool       `json:"comparable"`
	Warnings    []string   `json:"warnings,omitempty"`
}

type BaselineSemanticsAudit struct {
	Status       string   `json:"status"`
	CheckedItems []string `json:"checked_items"`
	FailedItems  []string `json:"failed_items,omitempty"`
	UnknownItems []string `json:"unknown_items,omitempty"`
	Reason       string   `json:"reason,omitempty"`
}

type ConditionalScoreCalibration struct {
	RiskFilterSample         string  `json:"risk_filter_sample"`
	Status                   string  `json:"status"`
	TopBucketEdgeVsMiddle    float64 `json:"top_bucket_edge_vs_middle"`
	BottomBucketEdgeVsMiddle float64 `json:"bottom_bucket_edge_vs_middle"`
	UsableSignalHint         string  `json:"usable_signal_hint"`
	BucketCount              int     `json:"bucket_count"`
	SampleCount              int     `json:"sample_count"`
	Reason                   string  `json:"reason,omitempty"`
}

type AlphaDecompositionReport struct {
	Module                      string                      `json:"module"`
	Symbol                      string                      `json:"symbol"`
	Interval                    string                      `json:"interval"`
	GeneratedAt                 string                      `json:"generated_at"`
	ProductionEnabled           bool                        `json:"production_enabled"`
	PromoteAllowed              bool                        `json:"promote_allowed"`
	ShadowOnly                  bool                        `json:"shadow_only"`
	IsDeepModel                 bool                        `json:"is_deep_model"`
	DiagnosticsOnly             bool                        `json:"diagnostics_only"`
	ValidationOnly              bool                        `json:"validation_only"`
	DecompositionOnly           bool                        `json:"decomposition_only"`
	Verdict                     string                      `json:"verdict"`
	DecompositionVersion        int                         `json:"decomposition_version"`
	Note                        string                      `json:"note"`
	BaselineSemanticsAudit      BaselineSemanticsAudit      `json:"baseline_semantics_audit"`
	FullCurrent                 DecompositionScenario       `json:"full_current"`
	RiskFilterOnlyComparable    DecompositionScenario       `json:"risk_filter_only_comparable"`
	ScoreOnlyNoRiskFilter       DecompositionScenario       `json:"score_only_no_risk_filter"`
	RandomScore                 DecompositionScenario       `json:"random_score"`
	ShuffledScore               DecompositionScenario       `json:"shuffled_score"`
	ConditionalScoreCalibration ConditionalScoreCalibration `json:"conditional_score_calibration"`
	FullMinusRiskFilterOnlyROI  float64                     `json:"full_minus_risk_filter_only_roi"`
	FullMinusRandomScoreROI     float64                     `json:"full_minus_random_score_roi"`
	FullMinusShuffledScoreROI   float64                     `json:"full_minus_shuffled_score_roi"`
	ScoreIncrementalLiftROI     float64                     `json:"score_incremental_lift_roi"`
	ScoreSpecificity            string                      `json:"score_specificity"`
	IndependentShortTCNAlpha    string                      `json:"independent_shorttcn_alpha"`
	RiskFilterDominance         string                      `json:"risk_filter_dominance"`
	DecompositionBlockers       []string                    `json:"decomposition_blockers"`
	PromotionBlockers           []string                    `json:"promotion_blockers"`
}

type GoNoGoCondition struct {
	Condition string `json:"condition"`
	Status    string `json:"status"`
	Reason    string `json:"reason"`
}

type GoNoGoDecisionInputs struct {
	FullCurrentROI             float64 `json:"full_current_roi"`
	RiskFilterOnlyROI          float64 `json:"risk_filter_only_roi"`
	ScoreOnlyROI               float64 `json:"score_only_roi"`
	RandomScoreROI             float64 `json:"random_score_roi"`
	ShuffledScoreROI           float64 `json:"shuffled_score_roi"`
	FullMinusRiskFilterOnlyROI float64 `json:"full_minus_risk_filter_only_roi"`
	FullMinusRandomScoreROI    float64 `json:"full_minus_random_score_roi"`
	ScoreIncrementalLiftROI    float64 `json:"score_incremental_lift_roi"`
	ConditionalScoreEdge       string  `json:"conditional_score_edge"`
	OOSHoldoutROI              float64 `json:"oos_holdout_roi"`
	RiskFilterDependencyLevel  string  `json:"risk_filter_dependency_level"`
}

type ResearchGoNoGoReport struct {
	Module                   string               `json:"module"`
	Symbol                   string               `json:"symbol"`
	Interval                 string               `json:"interval"`
	GeneratedAt              string               `json:"generated_at"`
	ProductionEnabled        bool                 `json:"production_enabled"`
	PromoteAllowed           bool                 `json:"promote_allowed"`
	ShadowOnly               bool                 `json:"shadow_only"`
	IsDeepModel              bool                 `json:"is_deep_model"`
	DiagnosticsOnly          bool                 `json:"diagnostics_only"`
	ValidationOnly           bool                 `json:"validation_only"`
	DecompositionOnly        bool                 `json:"decomposition_only"`
	GoNoGoOnly               bool                 `json:"go_no_go_only"`
	Verdict                  string               `json:"verdict"`
	ResearchRecommendation   string               `json:"research_recommendation"`
	IndependentShortTCNAlpha string               `json:"independent_shorttcn_alpha"`
	RiskFilterDominance      string               `json:"risk_filter_dominance"`
	ScoreMarginalEdge        string               `json:"score_marginal_edge"`
	ScoreSpecificity         string               `json:"score_specificity"`
	OOSStatus                string               `json:"oos_status"`
	BaselineSemanticsStatus  string               `json:"baseline_semantics_status"`
	DecisionInputs           GoNoGoDecisionInputs `json:"decision_inputs"`
	GoConditions             []GoNoGoCondition    `json:"go_conditions"`
	NoGoReasons              []string             `json:"no_go_reasons"`
	RecommendedNextAction    []string             `json:"recommended_next_action"`
	PromotionBlockers        []string             `json:"promotion_blockers"`
}

type GoNoGoDecisionSummary struct {
	OneHourRole              string `json:"one_hour_role"`
	FourHourRole             string `json:"four_hour_role"`
	IndependentShortTCNAlpha string `json:"independent_shorttcn_alpha"`
	RiskFilterDominance      string `json:"risk_filter_dominance"`
	ProductionRecommendation string `json:"production_recommendation"`
}

type ResearchGoNoGoCompareReport struct {
	Module                        string                `json:"module"`
	Symbol                        string                `json:"symbol"`
	Intervals                     []string              `json:"intervals"`
	GeneratedAt                   string                `json:"generated_at"`
	ProductionEnabled             bool                  `json:"production_enabled"`
	PromoteAllowed                bool                  `json:"promote_allowed"`
	ShadowOnly                    bool                  `json:"shadow_only"`
	IsDeepModel                   bool                  `json:"is_deep_model"`
	DiagnosticsOnly               bool                  `json:"diagnostics_only"`
	ValidationOnly                bool                  `json:"validation_only"`
	DecompositionOnly             bool                  `json:"decomposition_only"`
	GoNoGoOnly                    bool                  `json:"go_no_go_only"`
	Verdict                       string                `json:"verdict"`
	MissingArtifacts              []string              `json:"missing_artifacts,omitempty"`
	IntervalRecommendations       map[string]string     `json:"interval_recommendations"`
	OverallResearchRecommendation string                `json:"overall_research_recommendation"`
	DecisionSummary               GoNoGoDecisionSummary `json:"decision_summary"`
	StopOrContinueReason          []string              `json:"stop_or_continue_reason"`
	PromotionBlockers             []string              `json:"promotion_blockers"`
}

type MultiSymbolMetric struct {
	Symbol            string  `json:"symbol"`
	Rows              int     `json:"rows"`
	ReplayROI         float64 `json:"replay_roi"`
	MaxDrawdown       float64 `json:"max_drawdown"`
	MAR               float64 `json:"mar"`
	Trades            int     `json:"trades"`
	WFOMeanDelta      float64 `json:"wfo_mean_delta"`
	CostX2ROI         float64 `json:"cost_x2_roi"`
	CostX3ROI         float64 `json:"cost_x3_roi"`
	ScoreMonotonicity string  `json:"score_monotonicity"`
	Verdict           string  `json:"verdict"`
}

type MultiSymbolAggregate struct {
	PositiveSymbols          int     `json:"positive_symbols"`
	NegativeSymbols          int     `json:"negative_symbols"`
	MeanROI                  float64 `json:"mean_roi"`
	MedianROI                float64 `json:"median_roi"`
	WorstSymbol              string  `json:"worst_symbol"`
	BestSymbol               string  `json:"best_symbol"`
	CrossSymbolStabilityHint string  `json:"cross_symbol_stability_hint"`
}

type MultiSymbolValidationReport struct {
	Module            string               `json:"module"`
	GeneratedAt       string               `json:"generated_at"`
	RequestedSymbols  []string             `json:"requested_symbols"`
	AvailableSymbols  []string             `json:"available_symbols"`
	MissingSymbols    []string             `json:"missing_symbols"`
	Interval          string               `json:"interval"`
	Status            string               `json:"status"`
	FrozenPolicy      FrozenPolicy         `json:"frozen_policy"`
	PerSymbolMetrics  []MultiSymbolMetric  `json:"per_symbol_metrics"`
	Aggregate         MultiSymbolAggregate `json:"aggregate"`
	Blockers          []string             `json:"blockers"`
	ProductionEnabled bool                 `json:"production_enabled"`
	PromoteAllowed    bool                 `json:"promote_allowed"`
	ShadowOnly        bool                 `json:"shadow_only"`
	IsDeepModel       bool                 `json:"is_deep_model"`
	DiagnosticsOnly   bool                 `json:"diagnostics_only"`
	ValidationOnly    bool                 `json:"validation_only"`
	Verdict           string               `json:"verdict"`
}

type PipelineResult struct {
	Config        Config                   `json:"config"`
	Metadata      ModelMetadata            `json:"metadata"`
	Dataset       Dataset                  `json:"dataset"`
	ModelBundle   ModelBundle              `json:"model_bundle"`
	ScoreSeries   []ScorePoint             `json:"score_series"`
	ReplayReport  ReplayReport             `json:"replay_report"`
	Baselines     BaselineReport           `json:"baselines"`
	Controls      ControlsReport           `json:"controls"`
	CostStress    CostStressReport         `json:"cost_stress"`
	WFOReport     WFOReport                `json:"wfo_report"`
	Verdict       ResearchVerdict          `json:"verdict"`
	Diagnostics   DiagnosticsReport        `json:"diagnostics_report"`
	Validation    ValidationReport         `json:"validation_report"`
	Decomposition AlphaDecompositionReport `json:"alpha_decomposition_report"`
	GoNoGo        ResearchGoNoGoReport     `json:"research_go_no_go_report"`
	Artifacts     map[string]string        `json:"artifact_paths,omitempty"`
}
