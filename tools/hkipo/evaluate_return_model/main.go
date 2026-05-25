package main

import (
	"database/sql"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"

	"github.com/goccy/go-yaml"
	"gorm.io/driver/postgres"
	"gorm.io/gorm"

	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"
)

const (
	targetStrategyID     = "hkipo-subscription"
	modelTypeReturn      = "return"
	modelCurrent         = "current_production_return_model"
	modelRule            = "heuristic_rule_baseline"
	modelMarket          = "market_bucket_baseline"
	modelMarketPriorV2   = "market_regime_prior_v2"
	modelAlphaOverlay    = "alpha_overlay_challenger"
	modelBatchRank       = "batch_rank_challenger"
	modelBreakTail       = "break_tail_guard_challenger"
	modelCombo           = "market_regime_alpha_rank_tail_challenger"
	modelChallenger      = "return_residual_challenger"
	modelMarketChallenge = "market_bucket_challenger"
	modelR39             = "r39_baseline"
	modelR31             = "r31_baseline"
	modelR29             = "r29_baseline"
	modelR40             = "r40_topk_boundary_demand_batch_tail_alpha"
	modelR41             = "r41_sparse_gated_r40_alpha"
)

var marketBucketFeatures = []string{
	"recent_ipo_return_env",
	"public_demand_bucket_rolling_quantile",
	"margin_demand_bucket_rolling_quantile",
	"offer_size_bucket",
	"ipo_market_phase",
	"allocation_mechanism",
	"is_specialist_18c",
}

var marketBucketDefinitions = []string{
	"recent_ipo_return_env=hot/neutral/cold based on recent_ipo_avg_return, recent_ipo_momentum, recent_ipo_break_rate",
	"public_demand_bucket=rolling low/mid/high/extreme using train-window p25/p60/p85, fixed thresholds only as fallback",
	"margin_demand_bucket=rolling low/mid/high/extreme using train-window p25/p60/p85, fixed thresholds only as fallback",
	"offer_size_bucket=small(<500m)/medium(500m-5b)/large(>=5b HKD)",
	"ipo_market_phase=hot/neutral/cold market state plus recent top-tail and break-rate context",
	"allocation_mechanism=mechanism_a/mechanism_b/specialist_18c/unknown from pre-listing metadata only",
}

var marketBucketFallbackRule = []string{
	"exact_bucket",
	"market_regime_demand_size",
	"market_regime_demand",
	"demand_only",
	"global_historical_median",
	"heuristic_rule_baseline",
}

type eventFile struct {
	Events []returnEvent `json:"events"`
}

type returnEvent struct {
	DecisionMS           int64                   `json:"decision_ms"`
	ListingMS            int64                   `json:"listing_ms"`
	DataAsOfMS           int64                   `json:"data_as_of_ms"`
	Source               string                  `json:"source"`
	Sponsors             string                  `json:"sponsors"`
	Candidate            hkipo.CandidateSnapshot `json:"candidate"`
	ActualExitReturnPct  float64                 `json:"actual_exit_return_pct"`
	ActualWeek1ReturnPct float64                 `json:"actual_week1_return_pct"`
}

type batch struct {
	DecisionMS int64
	AsOfMS     int64
	Events     []returnEvent
}

type modelPrediction struct {
	Model                   string
	Source                  string
	PredictedReturn         float64
	PredictedEVHKD          float64
	LossProbability         float64
	Neighbors               int
	WeightSum               float64
	Shrink                  float64
	Fallback                string
	BucketLevel             string
	BucketSampleCount       int
	BucketMeanReturn        float64
	BucketMedianReturn      float64
	BucketTrimmedMeanReturn float64
	BucketPositiveRate      float64
	BucketLossRate          float64
	BucketTopTailMean       float64
	PeerCount               int
	AlphaAdjustment         float64
	AlphaClipped            bool
	BreakRiskScore          float64
	TailUpsideScore         float64
	RankConfidence          float64
}

type modelRow struct {
	DecisionMS       int64
	ListingMS        int64
	StockCode        string
	PredictedReturn  float64
	ActualReturn     float64
	PredictedEVHKD   float64
	ActualEVHKD      float64
	PredictedNetHKD  float64
	ActualNetHKD     float64
	ProfitableActual bool
	LossActual       bool
}

type modelBatch struct {
	DecisionMS   int64
	StockCodes   []string
	PredictedEVs []float64
	ActualEVs    []float64
}

type modelAggregate struct {
	Rows            []modelRow
	Batches         []modelBatch
	ActiveCount     int
	FallbackCount   int
	AvgNeighbors    float64
	AvgShrink       float64
	FallbackReasons map[string]int
	LevelCounts     map[string]int
	PeerCountSum    float64
	ClipCount       int
	PositiveCount   int
	NegativeCount   int
	BreakRiskSum    float64
	TailUpsideSum   float64
}

type marketBucketStats struct {
	Count        int
	Mean         float64
	Median       float64
	TrimmedMean  float64
	PositiveRate float64
	LossRate     float64
	TopTailMean  float64
}

type demandBucketThresholds struct {
	Source string  `json:"source"`
	P25    float64 `json:"p25"`
	P60    float64 `json:"p60"`
	P85    float64 `json:"p85"`
}

type marketBucketLevelStat struct {
	Level             string  `json:"level"`
	SampleCount       int     `json:"sample_count"`
	ReturnMean        float64 `json:"bucket_return_mean"`
	ReturnMedian      float64 `json:"bucket_return_median"`
	ReturnTrimmedMean float64 `json:"bucket_return_trimmed_mean"`
	PositiveRate      float64 `json:"positive_rate"`
	LossRate          float64 `json:"loss_rate"`
	TopTailMean       float64 `json:"top_tail_mean"`
}

type returnModelMetrics struct {
	Count                           int            `json:"count"`
	ReturnMAE                       float64        `json:"return_mae"`
	ReturnRMSE                      float64        `json:"return_rmse"`
	DirectionAccuracy               float64        `json:"direction_accuracy"`
	PositivePrecision               float64        `json:"positive_precision"`
	NegativePrecision               float64        `json:"negative_precision"`
	TailLossCapture                 float64        `json:"tail_loss_capture"`
	TopQuantileReturnError          float64        `json:"top_quantile_return_error"`
	EVRankCorrelation               float64        `json:"ev_rank_correlation"`
	PredictedEVErrorHKD             float64        `json:"predicted_ev_error_hkd"`
	ExpectedNetProfitErrorHKD       float64        `json:"expected_net_profit_error_hkd"`
	TopKEVHitRate                   float64        `json:"top_k_ev_hit_rate"`
	ProfitableIPORecall             float64        `json:"profitable_ipo_recall"`
	LossIPOAvoidanceRate            float64        `json:"loss_ipo_avoidance_rate"`
	SameBatchBestPickRate           float64        `json:"same_batch_best_pick_rate"`
	SameBatchLossAvoidance          float64        `json:"same_batch_loss_avoidance"`
	PairwiseAccuracy                float64        `json:"pairwise_accuracy,omitempty"`
	PortfolioExpectedNetProfitError float64        `json:"portfolio_expected_net_profit_error,omitempty"`
	TopDecileCapture                float64        `json:"top_decile_capture,omitempty"`
	BreakRecall                     float64        `json:"break_recall,omitempty"`
	MeanPredictedReturn             float64        `json:"mean_predicted_return"`
	MeanActualReturn                float64        `json:"mean_actual_return"`
	ActiveCount                     int            `json:"active_count,omitempty"`
	FallbackCount                   int            `json:"fallback_count,omitempty"`
	AvgNeighbors                    float64        `json:"avg_neighbors,omitempty"`
	AvgShrink                       float64        `json:"avg_shrink,omitempty"`
	AvgPeerCount                    float64        `json:"avg_peer_count,omitempty"`
	ClipCount                       int            `json:"clip_count,omitempty"`
	ClipPct                         float64        `json:"clip_pct,omitempty"`
	PositiveAdjustmentCount         int            `json:"positive_adjustment_count,omitempty"`
	NegativeAdjustmentCount         int            `json:"negative_adjustment_count,omitempty"`
	BreakRiskScoreAvg               float64        `json:"break_risk_score_avg,omitempty"`
	TailUpsideScoreAvg              float64        `json:"tail_upside_score_avg,omitempty"`
	FallbackReasons                 map[string]int `json:"fallback_reasons,omitempty"`
}

type returnModelReport struct {
	Mode                                    string                     `json:"mode"`
	SampleCount                             int                        `json:"sample_count"`
	TrainMinSamples                         int                        `json:"train_min_samples"`
	WalkForwardEnabled                      bool                       `json:"walk_forward_enabled"`
	LeakageGuardPass                        bool                       `json:"leakage_guard_pass"`
	ReturnPredictionEntrypoint              string                     `json:"return_prediction_entrypoint"`
	ReturnPredictionFeatures                []string                   `json:"return_prediction_features"`
	ReturnPredictionSource                  string                     `json:"return_prediction_source"`
	ReturnPredictionLeakageRisk             string                     `json:"return_prediction_leakage_risk"`
	ReturnPredictionLiveSafe                bool                       `json:"return_prediction_live_safe"`
	MarketBucketFeatures                    []string                   `json:"market_bucket_features,omitempty"`
	BucketDefinition                        []string                   `json:"bucket_definition,omitempty"`
	BucketFallbackRule                      []string                   `json:"bucket_fallback_rule,omitempty"`
	MarketBucketLeakageGuard                string                     `json:"leakage_guard,omitempty"`
	MarketBucketLevelStats                  []marketBucketLevelStat    `json:"market_bucket_level_stats,omitempty"`
	CurrentModelMetrics                     returnModelMetrics         `json:"current_model_metrics"`
	RuleBaselineMetrics                     returnModelMetrics         `json:"rule_baseline_metrics"`
	MarketBucketBaselineMetrics             returnModelMetrics         `json:"market_bucket_baseline_metrics"`
	MarketRegimePriorV2Metrics              returnModelMetrics         `json:"market_regime_prior_v2_metrics"`
	AlphaOverlayChallengerMetrics           returnModelMetrics         `json:"alpha_overlay_challenger_metrics"`
	BatchRankChallengerMetrics              returnModelMetrics         `json:"batch_rank_challenger_metrics"`
	BreakTailGuardChallengerMetrics         returnModelMetrics         `json:"break_tail_guard_challenger_metrics"`
	ComboChallengerMetrics                  returnModelMetrics         `json:"market_regime_alpha_rank_tail_challenger_metrics"`
	ReturnResidualChallengerMetrics         returnModelMetrics         `json:"return_residual_challenger_metrics"`
	MarketBucketChallengerMetrics           returnModelMetrics         `json:"market_bucket_challenger_metrics"`
	ChallengerVsCurrentImprovementPct       float64                    `json:"challenger_vs_current_improvement_pct"`
	ChallengerVsRuleImprovementPct          float64                    `json:"challenger_vs_rule_improvement_pct"`
	MarketBucketVsCurrentImprovementPct     float64                    `json:"market_bucket_vs_current_improvement_pct,omitempty"`
	MarketBucketVsBaselineImprovementPct    float64                    `json:"market_bucket_vs_baseline_improvement_pct,omitempty"`
	MarketBucketEVRankLift                  float64                    `json:"market_bucket_ev_rank_lift,omitempty"`
	MarketBucketTopKLift                    float64                    `json:"market_bucket_top_k_lift,omitempty"`
	MarketBucketLossAvoidanceLift           float64                    `json:"market_bucket_loss_avoidance_lift,omitempty"`
	MarketBucketPromotionCandidate          bool                       `json:"market_bucket_promotion_candidate"`
	MarketBucketPromotionReason             string                     `json:"market_bucket_promotion_reason,omitempty"`
	MarketBucketFallbackDistribution        map[string]int             `json:"market_bucket_fallback_distribution,omitempty"`
	MarketRegimePriorV2VsBaselinePass       bool                       `json:"market_regime_prior_v2_vs_baseline_pass"`
	MarketRegimePriorV2GuardReason          string                     `json:"market_regime_prior_v2_guard_reason,omitempty"`
	MarketRegimePriorV2FallbackDistribution map[string]int             `json:"market_regime_prior_v2_fallback_distribution,omitempty"`
	ModuleGuardResults                      map[string]string          `json:"module_guard_results,omitempty"`
	ComboEnabledModules                     []string                   `json:"combo_enabled_modules,omitempty"`
	ComboDisabledModules                    []string                   `json:"combo_disabled_modules,omitempty"`
	ComboPromotionCandidate                 bool                       `json:"combo_promotion_candidate"`
	ComboPromotionReason                    string                     `json:"combo_promotion_reason,omitempty"`
	SelectedProductionReturnModel           string                     `json:"selected_production_return_model,omitempty"`
	SelectedProductionModelKind             string                     `json:"selected_production_model_kind,omitempty"`
	SelectedProductionRankModel             string                     `json:"selected_production_rank_model,omitempty"`
	SelectedProductionGuardModel            string                     `json:"selected_production_guard_model,omitempty"`
	SelectedProductionEnabledModules        []string                   `json:"selected_production_enabled_modules,omitempty"`
	SelectedProductionDisabledModules       []string                   `json:"selected_production_disabled_modules,omitempty"`
	ChampionParamPack                       hkipo.CalibrationParamPack `json:"-"`
	ChampionParamModelKind                  string                     `json:"champion_param_model_kind,omitempty"`
	ChampionParamActivationReady            bool                       `json:"champion_param_activation_ready"`
	ChampionParamVersion                    string                     `json:"champion_param_version,omitempty"`
	ChampionParamFallbackChain              []string                   `json:"champion_param_fallback_chain,omitempty"`
	ChampionParamPromotionGuardPass         bool                       `json:"champion_param_promotion_guard_pass"`
	ChampionParamOutputPath                 string                     `json:"champion_param_output_path,omitempty"`
	AlphaSearchSummary                      string                     `json:"alpha_search_summary,omitempty"`
	AlphaCandidateResults                   map[string]string          `json:"alpha_candidate_results,omitempty"`
	ProductionGuardPass                     bool                       `json:"production_guard_pass"`
	ProductionGuardReason                   string                     `json:"production_guard_reason,omitempty"`
	ReturnProductionActivationReady         bool                       `json:"return_production_activation_ready"`
	ReturnProductionModelKind               string                     `json:"return_production_model_kind,omitempty"`
	ReturnProductionActivationReason        string                     `json:"return_production_activation_reason,omitempty"`
	FallbackDistribution                    map[string]int             `json:"fallback_distribution,omitempty"`
	ProductionVsCurrentMetrics              map[string]float64         `json:"production_vs_current_metrics,omitempty"`
	ProductionVsPriorMetrics                map[string]float64         `json:"production_vs_prior_metrics,omitempty"`
	RecommendedNextAction                   string                     `json:"recommended_next_action,omitempty"`
	PromotionCandidate                      bool                       `json:"promotion_candidate"`
	PromotionReason                         string                     `json:"promotion_reason"`
}

func main() {
	inputPath := flag.String("input", "data/hkipo_recent_events.json", "event JSON path")
	allocationPath := flag.String("allocation", "data/hkipo/allocation_ladder_results.tsv", "allocation ladder TSV path")
	mdPath := flag.String("md", "data/hkipo/return_model_evaluation_report.md", "markdown report output path")
	jsonPath := flag.String("json", "data/hkipo/return_model_evaluation_summary.json", "json summary output path")
	championPath := flag.String("champion", "data/hkipo/return_model_champion_param_pack.json", "champion param pack output path")
	mode := flag.String("mode", "ordinary", "evaluation mode: ordinary or walk_forward")
	includeR40 := flag.Bool("include-r40", false, "write R40 breakthrough alpha diagnostics")
	includeR41 := flag.Bool("include-r41", false, "write R41 sparse gated R40 diagnostics")
	flag.Parse()

	report, err := run(*inputPath, *allocationPath, *mode)
	if err != nil {
		fmt.Fprintf(os.Stderr, "evaluate return model: %v\n", err)
		os.Exit(1)
	}
	report.ChampionParamOutputPath = *championPath
	if err := writeFile(*mdPath, []byte(renderMarkdown(report))); err != nil {
		fmt.Fprintf(os.Stderr, "evaluate return model: %v\n", err)
		os.Exit(1)
	}
	jsonBytes, err := json.MarshalIndent(report, "", "  ")
	if err != nil {
		fmt.Fprintf(os.Stderr, "evaluate return model: %v\n", err)
		os.Exit(1)
	}
	jsonBytes = append(jsonBytes, '\n')
	if err := writeFile(*jsonPath, jsonBytes); err != nil {
		fmt.Fprintf(os.Stderr, "evaluate return model: %v\n", err)
		os.Exit(1)
	}
	if err := writeChampionParamPack(*championPath, report.ChampionParamPack); err != nil {
		fmt.Fprintf(os.Stderr, "evaluate return model: %v\n", err)
		os.Exit(1)
	}

	fmt.Printf("mode=%s sample_count=%d leakage_guard_pass=%t promotion_candidate=%t promotion_reason=%s\n",
		report.Mode, report.SampleCount, report.LeakageGuardPass, report.PromotionCandidate, report.PromotionReason)
	fmt.Printf("selected_production_model_kind=%s activation_ready=%t activation_reason=%s\n",
		report.SelectedProductionModelKind, report.ReturnProductionActivationReady, report.ReturnProductionActivationReason)
	printMetrics("current", report.CurrentModelMetrics)
	printMetrics("rule_baseline", report.RuleBaselineMetrics)
	printMetrics("market_bucket", report.MarketBucketBaselineMetrics)
	printMetrics("market_regime_prior_v2", report.MarketRegimePriorV2Metrics)
	printMetrics("alpha_overlay", report.AlphaOverlayChallengerMetrics)
	printMetrics("batch_rank", report.BatchRankChallengerMetrics)
	printMetrics("break_tail", report.BreakTailGuardChallengerMetrics)
	printMetrics("combo", report.ComboChallengerMetrics)
	printMetrics("challenger", report.ReturnResidualChallengerMetrics)
	printMetrics("market_bucket_challenger", report.MarketBucketChallengerMetrics)
	fmt.Printf("wrote %s\n", *mdPath)
	fmt.Printf("wrote %s\n", *jsonPath)
	fmt.Printf("wrote %s\n", *championPath)

	if *includeR40 {
		r40Report, err := runR40(*inputPath, *allocationPath, *mode)
		if err != nil {
			fmt.Fprintf(os.Stderr, "evaluate return model R40: %v\n", err)
			os.Exit(1)
		}
		summaryPath := "data/hkipo/r40_breakthrough_alpha_summary.json"
		reportPath := "data/hkipo/r40_breakthrough_alpha_report.md"
		r40Bytes, err := json.MarshalIndent(r40Report, "", "  ")
		if err != nil {
			fmt.Fprintf(os.Stderr, "evaluate return model R40: %v\n", err)
			os.Exit(1)
		}
		r40Bytes = append(r40Bytes, '\n')
		if err := writeFile(summaryPath, r40Bytes); err != nil {
			fmt.Fprintf(os.Stderr, "evaluate return model R40: %v\n", err)
			os.Exit(1)
		}
		if err := writeFile(reportPath, []byte(renderR40Markdown(r40Report))); err != nil {
			fmt.Fprintf(os.Stderr, "evaluate return model R40: %v\n", err)
			os.Exit(1)
		}
		printMetrics(modelR40, r40Report.R40Metrics)
		fmt.Printf("wrote %s\n", summaryPath)
		fmt.Printf("wrote %s\n", reportPath)
	}
	if *includeR41 {
		r41Report, err := runR41(*inputPath, *allocationPath, *mode)
		if err != nil {
			fmt.Fprintf(os.Stderr, "evaluate return model R41: %v\n", err)
			os.Exit(1)
		}
		summaryPath := "data/hkipo/r41_sparse_gated_r40_summary.json"
		reportPath := "data/hkipo/r41_sparse_gated_r40_report.md"
		r41Bytes, err := json.MarshalIndent(r41Report, "", "  ")
		if err != nil {
			fmt.Fprintf(os.Stderr, "evaluate return model R41: %v\n", err)
			os.Exit(1)
		}
		r41Bytes = append(r41Bytes, '\n')
		if err := writeFile(summaryPath, r41Bytes); err != nil {
			fmt.Fprintf(os.Stderr, "evaluate return model R41: %v\n", err)
			os.Exit(1)
		}
		if err := writeFile(reportPath, []byte(renderR41Markdown(r41Report))); err != nil {
			fmt.Fprintf(os.Stderr, "evaluate return model R41: %v\n", err)
			os.Exit(1)
		}
		printMetrics(modelR41, r41Report.R41Metrics)
		fmt.Printf("wrote %s\n", summaryPath)
		fmt.Printf("wrote %s\n", reportPath)
	}
}

func run(inputPath, allocationPath, mode string) (returnModelReport, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return returnModelReport{}, err
	}
	if len(events) < 20 {
		return returnModelReport{}, fmt.Errorf("at least 20 events are required")
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return returnModelReport{}, err
	}
	report := evaluate(events, allocationSamples, mode)
	return report, nil
}

type r40AppConfig struct {
	Database r40DatabaseConfig `yaml:"database"`
}

type r40DatabaseConfig struct {
	Host     string `yaml:"host"`
	Port     int    `yaml:"port"`
	User     string `yaml:"user"`
	Password string `yaml:"password"`
	Name     string `yaml:"name"`
	SSLMode  string `yaml:"ssl_mode"`
	DSN      string `yaml:"dsn"`
}

func (c r40DatabaseConfig) effectiveDSN() string {
	if strings.TrimSpace(c.DSN) != "" {
		return c.DSN
	}
	password := c.Password
	if strings.TrimSpace(password) == "" {
		password = os.Getenv("DATABASE_PASSWORD")
	}
	sslMode := c.SSLMode
	if strings.TrimSpace(sslMode) == "" {
		sslMode = "disable"
	}
	host := c.Host
	if strings.TrimSpace(host) == "" {
		host = "localhost"
	}
	port := c.Port
	if port == 0 {
		port = 5432
	}
	user := c.User
	if strings.TrimSpace(user) == "" {
		user = "postgres"
	}
	name := c.Name
	if strings.TrimSpace(name) == "" {
		name = "quantsaas"
	}
	parts := []string{
		fmt.Sprintf("host=%s", host),
		fmt.Sprintf("port=%d", port),
		fmt.Sprintf("user=%s", user),
		fmt.Sprintf("dbname=%s", name),
		fmt.Sprintf("sslmode=%s", sslMode),
	}
	if strings.TrimSpace(password) != "" {
		parts = append(parts, fmt.Sprintf("password=%s", password))
	}
	return strings.Join(parts, " ")
}

type r40GeneSummary struct {
	ID                 uint                     `json:"id"`
	DisplayID          string                   `json:"display_id"`
	Role               string                   `json:"role,omitempty"`
	SourceModels       string                   `json:"source_models,omitempty"`
	ScoreTotal         float64                  `json:"score_total,omitempty"`
	CreatedAt          time.Time                `json:"created_at"`
	ActivatedAt        *time.Time               `json:"activated_at,omitempty"`
	ParamModelKind     string                   `json:"param_model_kind,omitempty"`
	ReturnModelVersion string                   `json:"return_model_version,omitempty"`
	WindowReport       *hkipo.CalibrationReport `json:"window_report,omitempty"`
}

type r40Report struct {
	GeneratedAt             time.Time                     `json:"generated_at"`
	Mode                    string                        `json:"mode"`
	ModelKey                string                        `json:"model_key"`
	LeakageGuardPass        bool                          `json:"leakage_guard_pass"`
	LiveFeatureAllowlist    []string                      `json:"live_feature_allowlist"`
	GeneSummaries           map[string]*r40GeneSummary    `json:"gene_summaries"`
	BaselineMetrics         map[string]returnModelMetrics `json:"baseline_metrics"`
	R40Metrics              returnModelMetrics            `json:"r40_metrics"`
	TopKBoundaryDiagnostics r40BoundaryDiagnostics        `json:"top_k_boundary_diagnostics"`
	R40AlphaActiveCount     int                           `json:"r40_alpha_active_count"`
	R40AlphaActiveBreakdown map[string]int                `json:"r40_alpha_active_breakdown"`
	BeatsR39                bool                          `json:"beats_r39"`
	BeatsR31                bool                          `json:"beats_r31"`
	BeatsR29                bool                          `json:"beats_r29"`
	BeatsMarketRegimePrior  bool                          `json:"beats_market_regime_prior_v2"`
	PromotionCandidate      bool                          `json:"promotion_candidate"`
	PromotionReason         string                        `json:"promotion_reason"`
	NextAlphaDirection      string                        `json:"next_alpha_direction"`
}

type r41Report struct {
	GeneratedAt             time.Time                     `json:"generated_at"`
	Mode                    string                        `json:"mode"`
	ModelKey                string                        `json:"model_key"`
	LeakageGuardPass        bool                          `json:"leakage_guard_pass"`
	LiveFeatureAllowlist    []string                      `json:"live_feature_allowlist"`
	BaselineMetrics         map[string]returnModelMetrics `json:"baseline_metrics"`
	R40Metrics              returnModelMetrics            `json:"r40_metrics"`
	R41Metrics              returnModelMetrics            `json:"r41_metrics"`
	TopKBoundaryDiagnostics r40BoundaryDiagnostics        `json:"top_k_boundary_diagnostics"`
	R41AlphaActiveCount     int                           `json:"r41_alpha_active_count"`
	R41AlphaActiveBreakdown map[string]int                `json:"r41_alpha_active_breakdown"`
	BeatsR39                bool                          `json:"beats_r39"`
	BeatsMarketRegimePrior  bool                          `json:"beats_market_regime_prior_v2"`
	PreservesR40EVRank      bool                          `json:"preserves_r40_ev_rank"`
	PreservesR40TopK        bool                          `json:"preserves_r40_top_k"`
	PreservesR40LossAvoid   bool                          `json:"preserves_r40_loss_avoidance"`
	RepairsDirection        bool                          `json:"repairs_direction_accuracy"`
	RepairsNetError         bool                          `json:"repairs_net_error_hkd"`
	PromotionCandidate      bool                          `json:"promotion_candidate"`
	PromotionReason         string                        `json:"promotion_reason"`
}

type r40BoundaryDiagnostics struct {
	BatchCount           int                                   `json:"batch_count"`
	TopKFraction         float64                               `json:"top_k_fraction"`
	ModelSummaries       map[string]r40BoundaryModelSummary    `json:"model_summaries"`
	FeatureDistributions map[string]map[string]r40FeatureStats `json:"feature_distributions"`
	SampleRows           []r40BoundaryRow                      `json:"sample_rows,omitempty"`
	Conclusion           string                                `json:"conclusion"`
}

type r40BoundaryModelSummary struct {
	ModelKey           string   `json:"model_key"`
	SelectedTopK       int      `json:"selected_top_k"`
	ActualTopK         int      `json:"actual_top_k"`
	MissedWinners      int      `json:"missed_winners"`
	FalsePositives     int      `json:"false_positives"`
	BoundaryCandidates int      `json:"boundary_candidates"`
	HitRate            float64  `json:"hit_rate"`
	MissedCodes        []string `json:"missed_codes,omitempty"`
	FalsePositiveCodes []string `json:"false_positive_codes,omitempty"`
}

type r40BoundaryRow struct {
	ModelKey        string  `json:"model_key"`
	DecisionMS      int64   `json:"decision_ms"`
	StockCode       string  `json:"stock_code"`
	Role            string  `json:"role"`
	PredictedRank   int     `json:"predicted_rank"`
	ActualRank      int     `json:"actual_rank"`
	PredictedEVHKD  float64 `json:"predicted_ev_hkd"`
	ActualEVHKD     float64 `json:"actual_ev_hkd"`
	PublicMultiple  float64 `json:"public_subscription_multiple"`
	MarginMultiple  float64 `json:"margin_subscription_multiple"`
	OfferSizeHKD    float64 `json:"offer_size_hkd"`
	MarketCapHKD    float64 `json:"market_cap_hkd"`
	SponsorScore    float64 `json:"sponsor_score"`
	BatchRankPct    float64 `json:"same_batch_public_subscription_rank_pct"`
	OfferShare      float64 `json:"same_batch_offer_size_share"`
	RecentAvgReturn float64 `json:"recent_ipo_avg_return"`
	RecentBreakRate float64 `json:"recent_ipo_break_rate"`
}

type r40FeatureStats struct {
	Count int     `json:"count"`
	Mean  float64 `json:"mean"`
	P25   float64 `json:"p25"`
	P50   float64 `json:"p50"`
	P75   float64 `json:"p75"`
}

type r40FeatureVector struct {
	PublicMultiple  float64
	MarginMultiple  float64
	OfferSizeHKD    float64
	MarketCapHKD    float64
	SponsorScore    float64
	BatchRankPct    float64
	OfferShare      float64
	RecentAvgReturn float64
	RecentBreakRate float64
	RecentMomentum  float64
}

type r40FeatureAccumulator struct {
	values map[string]map[string][]float64
}

func runR40(inputPath, allocationPath, mode string) (r40Report, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return r40Report{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return r40Report{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return r40Report{}, err
	}
	defer sqlDB.Close()

	genes := map[string]*store.GeneRecord{}
	for key, id := range map[string]uint{modelR39: 39, modelR31: 31, modelR29: 29} {
		gene, err := loadOptionalReturnGene(db, id)
		if err != nil {
			return r40Report{}, fmt.Errorf("load %s: %w", key, err)
		}
		genes[key] = gene
	}
	if genes[modelR39] == nil {
		return r40Report{}, errors.New("R39 gene not found")
	}
	params := map[string]hkipo.Params{}
	for key, gene := range genes {
		if gene == nil {
			continue
		}
		decoded, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return r40Report{}, fmt.Errorf("decode %s param_pack: %w", key, err)
		}
		params[key] = decoded
	}

	metrics, boundary, activeCounts, alphaBreakdowns := evaluateR40(events, allocationSamples, mode, params)
	r40Metrics := metrics[modelR40]
	report := r40Report{
		GeneratedAt:          time.Now().UTC(),
		Mode:                 mode,
		ModelKey:             modelR40,
		LeakageGuardPass:     mode == "walk_forward",
		LiveFeatureAllowlist: r40LiveFeatureAllowlist(),
		GeneSummaries: map[string]*r40GeneSummary{
			modelR39: r40GeneSummaryPtr(genes[modelR39]),
			modelR31: r40GeneSummaryPtr(genes[modelR31]),
			modelR29: r40GeneSummaryPtr(genes[modelR29]),
		},
		BaselineMetrics: map[string]returnModelMetrics{
			modelR39:           metrics[modelR39],
			modelR31:           metrics[modelR31],
			modelR29:           metrics[modelR29],
			modelMarketPriorV2: metrics[modelMarketPriorV2],
		},
		R40Metrics:              r40Metrics,
		TopKBoundaryDiagnostics: boundary,
		R40AlphaActiveCount:     activeCounts[modelR40],
		R40AlphaActiveBreakdown: alphaBreakdowns[modelR40],
		BeatsR39:                beatsBaseline(r40Metrics, metrics[modelR39]),
		BeatsR31:                beatsBaseline(r40Metrics, metrics[modelR31]),
		BeatsR29:                beatsBaseline(r40Metrics, metrics[modelR29]),
		BeatsMarketRegimePrior:  beatsBaseline(r40Metrics, metrics[modelMarketPriorV2]),
	}
	report.PromotionCandidate, report.PromotionReason = r40PromotionGuard(report)
	report.NextAlphaDirection = r40NextAlphaDirection(report)
	return report, nil
}

func runR41(inputPath, allocationPath, mode string) (r41Report, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return r41Report{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return r41Report{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return r41Report{}, err
	}
	defer sqlDB.Close()
	genes := map[string]*store.GeneRecord{}
	for key, id := range map[string]uint{modelR39: 39, modelR31: 31, modelR29: 29} {
		gene, err := loadOptionalReturnGene(db, id)
		if err != nil {
			return r41Report{}, fmt.Errorf("load %s: %w", key, err)
		}
		genes[key] = gene
	}
	if genes[modelR39] == nil {
		return r41Report{}, errors.New("R39 gene not found")
	}
	params := map[string]hkipo.Params{}
	for key, gene := range genes {
		if gene == nil {
			continue
		}
		decoded, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return r41Report{}, fmt.Errorf("decode %s param_pack: %w", key, err)
		}
		params[key] = decoded
	}
	metrics, boundary, activeCounts, alphaBreakdowns := evaluateR40(events, allocationSamples, mode, params)
	report := r41Report{
		GeneratedAt:          time.Now().UTC(),
		Mode:                 mode,
		ModelKey:             modelR41,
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
		TopKBoundaryDiagnostics: boundary,
		R41AlphaActiveCount:     activeCounts[modelR41],
		R41AlphaActiveBreakdown: alphaBreakdowns[modelR41],
		BeatsR39:                beatsBaseline(metrics[modelR41], metrics[modelR39]),
		BeatsMarketRegimePrior:  beatsBaseline(metrics[modelR41], metrics[modelMarketPriorV2]),
		PreservesR40EVRank:      metrics[modelR41].EVRankCorrelation >= 0.45,
		PreservesR40TopK:        metrics[modelR41].TopKEVHitRate+1e-9 >= metrics[modelR40].TopKEVHitRate,
		PreservesR40LossAvoid:   metrics[modelR41].LossIPOAvoidanceRate >= 0.50,
		RepairsDirection:        metrics[modelR41].DirectionAccuracy+1e-9 >= metrics[modelR39].DirectionAccuracy-0.01,
		RepairsNetError:         metrics[modelR41].ExpectedNetProfitErrorHKD <= 400,
	}
	report.PromotionCandidate, report.PromotionReason = r41PromotionGuard(report)
	return report, nil
}

func evaluateR40(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, mode string, params map[string]hkipo.Params) (map[string]returnModelMetrics, r40BoundaryDiagnostics, map[string]int, map[string]map[string]int) {
	modelKeys := []string{modelR39, modelR31, modelR29, modelMarketPriorV2, modelR40, modelR41}
	aggregates := map[string]*modelAggregate{}
	for _, key := range modelKeys {
		aggregates[key] = &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	}
	featureByRow := map[string]r40FeatureVector{}
	alphaBreakdowns := map[string]map[string]int{modelR40: {}, modelR41: {}}
	activeCounts := map[string]int{}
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

		batchRows := map[string]modelBatch{}
		for _, key := range modelKeys {
			batchRows[key] = makeModelBatch(batch.DecisionMS)
		}

		predictionsByCandidate := make([]map[string]modelPrediction, len(batch.Events))
		r39EVs := make([]float64, len(batch.Events))
		for i := range batch.Events {
			candidate := enriched[i]
			exposure := allocationExposureHKD(candidate)
			rulePrediction := hkipo.PredictReturnFromCandidateFeatures(candidate, hkipo.DefaultParams())
			marketPrediction := predictMarketBucketBaseline(candidate, trainSamples)
			priorPrediction := predictMarketRegimePriorV2(candidate, rulePrediction.ExpectedReturnPct, trainSamples, marketPrediction)
			predictions := map[string]modelPrediction{
				modelMarketPriorV2: priorPrediction,
			}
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
			actualReturn := event.ActualExitReturnPct
			exposure := allocationExposureHKD(candidate)
			fixedFee := hkipo.FixedApplicationFeeHKD(hkipo.DefaultParams())
			tradingFee := exposure * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))
			predictions := predictionsByCandidate[i]
			baseReturn := r40BaseReturn(predictions)
			r40Prediction := predictR40(candidate, baseReturn, exposure, trainSamples, enriched)
			predictions[modelR40] = r40Prediction
			r41Prediction := predictR41(candidate, baseReturn, exposure, r40Prediction, trainSamples, enriched, r39Ranks[i], k)
			predictions[modelR41] = r41Prediction
			if math.Abs(r40Prediction.AlphaAdjustment) > 0.005 {
				activeCounts[modelR40]++
			}
			if math.Abs(r41Prediction.AlphaAdjustment) > 0.005 {
				activeCounts[modelR41]++
			}
			for _, component := range strings.Split(r40Prediction.BucketLevel, "+") {
				component = strings.TrimSpace(component)
				if component != "" && component != "base_only" {
					alphaBreakdowns[modelR40][component]++
				}
			}
			for _, component := range strings.Split(r41Prediction.BucketLevel, "+") {
				component = strings.TrimSpace(component)
				if component != "" && component != "base_only" {
					alphaBreakdowns[modelR41][component]++
				}
			}

			featureByRow[rowKey(batch.DecisionMS, candidate.StockCode)] = r40Features(candidate)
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
	boundary := buildR40BoundaryDiagnostics(aggregates, featureByRow, []string{modelR39, modelR31, modelR29})
	return metrics, boundary, activeCounts, alphaBreakdowns
}

func r40BaseReturn(predictions map[string]modelPrediction) float64 {
	for _, key := range []string{modelR39, modelR31, modelR29, modelMarketPriorV2} {
		if prediction, ok := predictions[key]; ok {
			return prediction.PredictedReturn
		}
	}
	return 0
}

func predictR40(candidate hkipo.CandidateSnapshot, baseReturn, exposure float64, samples []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot) modelPrediction {
	components := make([]string, 0, 6)
	demandAlpha := r40DemandConvictionAlpha(candidate, samples)
	batchAlpha := r40SameBatchCapitalAlpha(candidate, batchCandidates)
	boundaryAlpha := r40TopKBoundaryCorrection(candidate, batchCandidates)
	tailBonus := r40TailProbabilityBonus(candidate)
	breakPenalty := r40BreakProbabilityPenalty(candidate)
	positive := math.Max(0, demandAlpha) + math.Max(0, batchAlpha) + math.Max(0, boundaryAlpha) + tailBonus
	negative := math.Min(0, demandAlpha) + math.Min(0, batchAlpha) + math.Min(0, boundaryAlpha) - breakPenalty
	switch marketState(candidate) {
	case "hot":
		positive *= 1.12
		negative *= 0.85
	case "cold":
		positive *= 0.35
		negative *= 1.25
	}
	adjustment := positive + negative
	if adjustment > 0.35 {
		adjustment = 0.35
	}
	if adjustment < -0.30 {
		adjustment = -0.30
	}
	if math.Abs(demandAlpha) > 0.005 {
		components = append(components, "demand_conviction_alpha")
	}
	if math.Abs(batchAlpha) > 0.005 {
		components = append(components, "same_batch_capital_competition_alpha")
	}
	if math.Abs(boundaryAlpha) > 0.005 {
		components = append(components, "topk_boundary_correction")
	}
	if tailBonus > 0.005 {
		components = append(components, "tail_probability_bonus")
	}
	if breakPenalty > 0.005 {
		components = append(components, "break_probability_penalty")
	}
	if len(components) == 0 {
		components = append(components, "base_only")
	}
	predictedReturn := clipReturn(baseReturn + adjustment)
	scoreReturn := clipReturn(predictedReturn + boundaryAlpha*0.65 + batchAlpha*0.35)
	return modelPrediction{
		Model:           modelR40,
		Source:          modelR40,
		PredictedReturn: predictedReturn,
		PredictedEVHKD:  exposure * scoreReturn,
		AlphaAdjustment: adjustment,
		BreakRiskScore:  breakPenalty,
		TailUpsideScore: tailBonus,
		RankConfidence:  math.Abs(boundaryAlpha) + math.Abs(batchAlpha),
		BucketLevel:     strings.Join(components, "+"),
	}
}

func predictR41(candidate hkipo.CandidateSnapshot, baseReturn, exposure float64, r40Prediction modelPrediction, samples []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot, baseRank, topK int) modelPrediction {
	demandAlpha := r40DemandConvictionAlpha(candidate, samples)
	batchAlpha := r40SameBatchCapitalAlpha(candidate, batchCandidates)
	boundaryAlpha := r40TopKBoundaryCorrection(candidate, batchCandidates)
	tailBonus := r40TailProbabilityBonus(candidate)
	breakPenalty := r40BreakProbabilityPenalty(candidate)
	components := make([]string, 0, 4)
	boundaryWindow := baseRank >= maxInt(1, topK-1) && baseRank <= topK+3
	boundaryGate := boundaryWindow && math.Abs(boundaryAlpha) >= 0.030
	breakGate := breakPenalty >= 0.09 && baseReturn >= 0.10 && (baseRank <= topK+4 || candidate.SameBatchOfferSizeShare >= 0.45)
	tailGate := tailBonus >= 0.10 && baseRank >= topK+1 && baseRank <= topK+3
	mismatchGate := math.Abs(batchAlpha) >= 0.070 && boundaryWindow
	if !boundaryGate && !breakGate && !tailGate && !mismatchGate {
		return modelPrediction{
			Model:           modelR41,
			Source:          "r39_base_fallback",
			PredictedReturn: clipReturn(baseReturn),
			PredictedEVHKD:  exposure * baseReturn,
			Fallback:        "sparse_gate_no_trigger",
			BucketLevel:     "base_only",
		}
	}
	returnCorrection := r40Prediction.PredictedReturn - baseReturn
	scoreCorrection := returnCorrection
	shrink := 0.0
	if boundaryGate {
		shrink = math.Max(shrink, 0.42)
		components = append(components, "topk_boundary_correction")
	}
	if breakGate {
		shrink = math.Max(shrink, 0.58)
		components = append(components, "break_probability_penalty")
	}
	if tailGate {
		shrink = math.Max(shrink, 0.62)
		components = append(components, "tail_probability_bonus")
	}
	if mismatchGate {
		shrink = math.Max(shrink, 0.48)
		components = append(components, "same_batch_capital_competition_alpha")
	}
	if math.Abs(demandAlpha) >= 0.08 && (boundaryGate || tailGate || breakGate) {
		shrink = math.Max(shrink, 0.38)
		components = append(components, "demand_conviction_alpha")
	}
	returnCorrection = clipRange(returnCorrection*shrink*0.55, -0.08, 0.10)
	scoreCorrection = clipRange((scoreCorrection+boundaryAlpha*0.75+batchAlpha*0.45+tailBonus*0.45-breakPenalty*0.65)*shrink, -0.26, 0.24)
	if breakGate {
		scoreCorrection = math.Min(scoreCorrection, -0.12)
	}
	if tailGate {
		scoreCorrection = math.Max(scoreCorrection, 0.12)
	}
	if baseReturn >= 0 && baseReturn+returnCorrection < 0 && breakPenalty < 0.16 {
		returnCorrection = -math.Max(0, baseReturn-0.015)
	}
	if baseReturn < 0 && baseReturn+returnCorrection >= 0 && tailBonus < 0.12 {
		returnCorrection = math.Min(-baseReturn-0.015, returnCorrection)
	}
	predictedReturn := clipReturn(baseReturn + returnCorrection)
	predictedEVReturn := clipReturn(baseReturn + scoreCorrection)
	if len(components) == 0 || math.Abs(scoreCorrection) <= 0.005 {
		components = []string{"base_only"}
	}
	return modelPrediction{
		Model:           modelR41,
		Source:          modelR41,
		PredictedReturn: predictedReturn,
		PredictedEVHKD:  exposure * predictedEVReturn,
		AlphaAdjustment: scoreCorrection,
		BreakRiskScore:  breakPenalty,
		TailUpsideScore: tailBonus,
		RankConfidence:  math.Abs(boundaryAlpha) + math.Abs(batchAlpha),
		BucketLevel:     strings.Join(components, "+"),
	}
}

func r40DemandConvictionAlpha(candidate hkipo.CandidateSnapshot, samples []hkipo.CalibrationSample) float64 {
	thresholds := rollingDemandBucketThresholds(samples)
	publicBucket := rollingDemandBucket(candidate.PublicSubscriptionMultiple, thresholds)
	marginBucket := rollingDemandBucket(candidate.MarginSubscriptionMultiple, thresholds)
	publicLog := safeLog1p(candidate.PublicSubscriptionMultiple)
	marginLog := safeLog1p(candidate.MarginSubscriptionMultiple)
	divergence := publicLog - marginLog
	alpha := 0.0
	if (publicBucket == "high" || publicBucket == "extreme") && (marginBucket == "high" || marginBucket == "extreme") {
		alpha += 0.055
	}
	if publicBucket == "extreme" && marginBucket == "extreme" {
		alpha += 0.045
	}
	if publicBucket == "extreme" && (marginBucket == "low" || marginBucket == "mid") {
		alpha -= 0.070
	}
	if marginBucket == "extreme" && (publicBucket == "low" || publicBucket == "mid") {
		alpha -= 0.035
	}
	if divergence > 2.2 {
		alpha -= 0.030
	}
	if divergence < -2.0 {
		alpha -= 0.020
	}
	return alpha
}

func r40SameBatchCapitalAlpha(candidate hkipo.CandidateSnapshot, batchCandidates []hkipo.CandidateSnapshot) float64 {
	if len(batchCandidates) < 2 {
		return 0
	}
	rankPct := candidate.SameBatchPublicSubscriptionRankPct
	if rankPct == 0 {
		rankPct = percentileRank(candidate.PublicSubscriptionMultiple, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.PublicSubscriptionMultiple })
	}
	demandShare := safeRatio(candidate.SameBatchPublicDemandHKD, candidate.SameBatchTotalPublicDemandHKD)
	alpha := (rankPct - 0.50) * 0.09
	if demandShare > 0 && candidate.SameBatchOfferSizeShare > 0 {
		alpha += clipRange((demandShare-candidate.SameBatchOfferSizeShare)*0.18, -0.06, 0.08)
	}
	if candidate.SameBatchOfferSizeShare >= 0.55 && rankPct < 0.65 {
		alpha -= 0.055
	}
	if candidate.SameBatchIPOCount >= 4 && rankPct < 0.35 {
		alpha -= 0.035
	}
	return alpha
}

func r40TopKBoundaryCorrection(candidate hkipo.CandidateSnapshot, batchCandidates []hkipo.CandidateSnapshot) float64 {
	if len(batchCandidates) < 3 {
		return 0
	}
	publicRank := percentileRank(candidate.PublicSubscriptionMultiple, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.PublicSubscriptionMultiple })
	marginRank := percentileRank(candidate.MarginSubscriptionMultiple, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.MarginSubscriptionMultiple })
	sizeRank := percentileRank(-safeLog1p(candidate.OfferSizeHKD), batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return -safeLog1p(c.OfferSizeHKD) })
	sponsorRank := percentileRank(candidate.SponsorScore, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.SponsorScore })
	score := 0.48*publicRank + 0.22*marginRank + 0.20*sizeRank + 0.10*sponsorRank
	if score >= 0.72 {
		return 0.070
	}
	if score >= 0.62 {
		return 0.035
	}
	if score <= 0.30 {
		return -0.060
	}
	if score <= 0.40 {
		return -0.030
	}
	return 0
}

func r40TailProbabilityBonus(candidate hkipo.CandidateSnapshot) float64 {
	if marketState(candidate) != "hot" && candidate.RecentIPOAvgReturn < 0.20 {
		return 0
	}
	alpha := 0.0
	if candidate.PublicSubscriptionMultiple >= 800 && candidate.MarginSubscriptionMultiple >= 100 {
		alpha += 0.055
	}
	if candidate.PublicSubscriptionMultiple >= 2500 && candidate.SameBatchPublicSubscriptionRankPct >= 0.70 {
		alpha += 0.060
	}
	if offerSizeBucket(candidate.OfferSizeHKD) == "small" {
		alpha += 0.025
	}
	if candidate.SponsorScore >= 0.65 {
		alpha += 0.025
	}
	return math.Min(0.14, alpha)
}

func r40BreakProbabilityPenalty(candidate hkipo.CandidateSnapshot) float64 {
	penalty := 0.0
	if marketState(candidate) == "cold" {
		penalty += 0.060
	}
	if candidate.RecentIPOBreakRate >= 0.45 {
		penalty += 0.070
	}
	if offerSizeBucket(candidate.OfferSizeHKD) == "large" {
		penalty += 0.040
	}
	if candidate.IsSpecialist18C {
		penalty += 0.035
	}
	if candidate.SponsorScore > 0 && candidate.SponsorScore < 0.35 {
		penalty += 0.035
	}
	publicLog := safeLog1p(candidate.PublicSubscriptionMultiple)
	marginLog := safeLog1p(candidate.MarginSubscriptionMultiple)
	if publicLog-marginLog > 2.4 || marginLog-publicLog > 2.2 {
		penalty += 0.045
	}
	return math.Min(0.20, penalty)
}

func openR40DB(configPath string) (*gorm.DB, *sql.DB, error) {
	raw, err := os.ReadFile(configPath)
	if err != nil {
		return nil, nil, fmt.Errorf("read config: %w", err)
	}
	cfg := r40AppConfig{}
	if err := yaml.Unmarshal([]byte(os.ExpandEnv(string(raw))), &cfg); err != nil {
		return nil, nil, fmt.Errorf("unmarshal config: %w", err)
	}
	if strings.TrimSpace(cfg.Database.DSN) == "" {
		cfg.Database.DSN = os.Getenv("DATABASE_DSN")
	}
	gormDB, err := gorm.Open(postgres.Open(cfg.Database.effectiveDSN()), &gorm.Config{})
	if err != nil {
		return nil, nil, fmt.Errorf("open postgres: %w", err)
	}
	sqlDB, err := gormDB.DB()
	if err != nil {
		return nil, nil, fmt.Errorf("unwrap sql db: %w", err)
	}
	if err := sqlDB.Ping(); err != nil {
		_ = sqlDB.Close()
		return nil, nil, fmt.Errorf("ping postgres: %w", err)
	}
	return gormDB, sqlDB, nil
}

func loadOptionalReturnGene(db *gorm.DB, id uint) (*store.GeneRecord, error) {
	var gene store.GeneRecord
	err := db.Where("id = ? AND strategy_id = ? AND model_type = ?", id, targetStrategyID, modelTypeReturn).First(&gene).Error
	if err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return nil, nil
		}
		return nil, err
	}
	return &gene, nil
}

func r40GeneSummaryPtr(gene *store.GeneRecord) *r40GeneSummary {
	if gene == nil {
		return nil
	}
	params, _ := hkipo.DecodeParams(gene.ParamPack)
	return &r40GeneSummary{
		ID:                 gene.ID,
		DisplayID:          fmt.Sprintf("R%d", gene.ID),
		Role:               gene.Role,
		SourceModels:       gene.SourceModels,
		ScoreTotal:         gene.ScoreTotal,
		CreatedAt:          gene.CreatedAt,
		ActivatedAt:        gene.ActivatedAt,
		ParamModelKind:     params.Config.ModelKind,
		ReturnModelVersion: params.Config.ReturnModelVersion,
		WindowReport:       decodeR40CalibrationReport(gene.WindowScores),
	}
}

func decodeR40CalibrationReport(raw []byte) *hkipo.CalibrationReport {
	if len(raw) == 0 {
		return nil
	}
	var report hkipo.CalibrationReport
	if err := json.Unmarshal(raw, &report); err != nil {
		return nil
	}
	if report.SampleCount == 0 {
		return nil
	}
	return &report
}

func buildR40BoundaryDiagnostics(aggregates map[string]*modelAggregate, features map[string]r40FeatureVector, modelKeys []string) r40BoundaryDiagnostics {
	acc := r40FeatureAccumulator{values: map[string]map[string][]float64{}}
	diagnostics := r40BoundaryDiagnostics{
		TopKFraction:         0.30,
		ModelSummaries:       map[string]r40BoundaryModelSummary{},
		FeatureDistributions: map[string]map[string]r40FeatureStats{},
		SampleRows:           make([]r40BoundaryRow, 0, 80),
	}
	for _, key := range modelKeys {
		agg := aggregates[key]
		if agg == nil || len(agg.Batches) == 0 {
			continue
		}
		summary := r40BoundaryModelSummary{ModelKey: key}
		for _, batch := range agg.Batches {
			n := len(batch.StockCodes)
			if n < 2 {
				continue
			}
			if key == modelKeys[0] {
				diagnostics.BatchCount++
			}
			k := int(math.Ceil(float64(n) * 0.30))
			if k < 1 {
				k = 1
			}
			predTop := topKIndexes(batch.PredictedEVs, k)
			actTop := topKIndexes(batch.ActualEVs, k)
			predRanks := rankIndexesDesc(batch.PredictedEVs)
			actRanks := rankIndexesDesc(batch.ActualEVs)
			summary.SelectedTopK += k
			summary.ActualTopK += k
			for i, code := range batch.StockCodes {
				feature := features[rowKey(batch.DecisionMS, code)]
				role := ""
				if actTop[i] && !predTop[i] {
					role = "missed_winner"
					summary.MissedWinners++
					if len(summary.MissedCodes) < 20 {
						summary.MissedCodes = append(summary.MissedCodes, code)
					}
				}
				if predTop[i] && !actTop[i] {
					role = "false_positive"
					summary.FalsePositives++
					if len(summary.FalsePositiveCodes) < 20 {
						summary.FalsePositiveCodes = append(summary.FalsePositiveCodes, code)
					}
				}
				if predTop[i] && actTop[i] {
					role = "topk_hit"
				}
				if role != "" {
					acc.add(role, feature)
					if len(diagnostics.SampleRows) < 80 {
						diagnostics.SampleRows = append(diagnostics.SampleRows, r40BoundaryRow{
							ModelKey:        key,
							DecisionMS:      batch.DecisionMS,
							StockCode:       code,
							Role:            role,
							PredictedRank:   predRanks[i],
							ActualRank:      actRanks[i],
							PredictedEVHKD:  batch.PredictedEVs[i],
							ActualEVHKD:     batch.ActualEVs[i],
							PublicMultiple:  feature.PublicMultiple,
							MarginMultiple:  feature.MarginMultiple,
							OfferSizeHKD:    feature.OfferSizeHKD,
							MarketCapHKD:    feature.MarketCapHKD,
							SponsorScore:    feature.SponsorScore,
							BatchRankPct:    feature.BatchRankPct,
							OfferShare:      feature.OfferShare,
							RecentAvgReturn: feature.RecentAvgReturn,
							RecentBreakRate: feature.RecentBreakRate,
						})
					}
				}
				if predRanks[i] >= k-1 && predRanks[i] <= k+3 {
					summary.BoundaryCandidates++
					acc.add("boundary_k_plus_minus_2", feature)
				}
			}
		}
		hits := summary.SelectedTopK - summary.FalsePositives
		summary.HitRate = safeRatio(float64(hits), float64(summary.SelectedTopK))
		diagnostics.ModelSummaries[key] = summary
	}
	diagnostics.FeatureDistributions = acc.stats()
	diagnostics.Conclusion = r40BoundaryConclusion(diagnostics)
	return diagnostics
}

func (a *r40FeatureAccumulator) add(group string, feature r40FeatureVector) {
	if a.values[group] == nil {
		a.values[group] = map[string][]float64{}
	}
	a.values[group]["public_subscription_multiple"] = append(a.values[group]["public_subscription_multiple"], feature.PublicMultiple)
	a.values[group]["margin_subscription_multiple"] = append(a.values[group]["margin_subscription_multiple"], feature.MarginMultiple)
	a.values[group]["offer_size_hkd"] = append(a.values[group]["offer_size_hkd"], feature.OfferSizeHKD)
	a.values[group]["market_cap_hkd"] = append(a.values[group]["market_cap_hkd"], feature.MarketCapHKD)
	a.values[group]["sponsor_score"] = append(a.values[group]["sponsor_score"], feature.SponsorScore)
	a.values[group]["same_batch_public_subscription_rank_pct"] = append(a.values[group]["same_batch_public_subscription_rank_pct"], feature.BatchRankPct)
	a.values[group]["same_batch_offer_size_share"] = append(a.values[group]["same_batch_offer_size_share"], feature.OfferShare)
	a.values[group]["recent_ipo_avg_return"] = append(a.values[group]["recent_ipo_avg_return"], feature.RecentAvgReturn)
	a.values[group]["recent_ipo_break_rate"] = append(a.values[group]["recent_ipo_break_rate"], feature.RecentBreakRate)
	a.values[group]["recent_ipo_momentum"] = append(a.values[group]["recent_ipo_momentum"], feature.RecentMomentum)
}

func (a r40FeatureAccumulator) stats() map[string]map[string]r40FeatureStats {
	out := map[string]map[string]r40FeatureStats{}
	for group, features := range a.values {
		out[group] = map[string]r40FeatureStats{}
		for name, values := range features {
			if len(values) == 0 {
				continue
			}
			sorted := append([]float64(nil), values...)
			sort.Float64s(sorted)
			sum := 0.0
			for _, value := range sorted {
				sum += value
			}
			out[group][name] = r40FeatureStats{
				Count: len(sorted),
				Mean:  sum / float64(len(sorted)),
				P25:   quantile(sorted, 0.25),
				P50:   quantile(sorted, 0.50),
				P75:   quantile(sorted, 0.75),
			}
		}
	}
	return out
}

func r40Features(candidate hkipo.CandidateSnapshot) r40FeatureVector {
	return r40FeatureVector{
		PublicMultiple:  candidate.PublicSubscriptionMultiple,
		MarginMultiple:  candidate.MarginSubscriptionMultiple,
		OfferSizeHKD:    candidate.OfferSizeHKD,
		MarketCapHKD:    candidate.MarketCapHKD,
		SponsorScore:    candidate.SponsorScore,
		BatchRankPct:    candidate.SameBatchPublicSubscriptionRankPct,
		OfferShare:      candidate.SameBatchOfferSizeShare,
		RecentAvgReturn: candidate.RecentIPOAvgReturn,
		RecentBreakRate: candidate.RecentIPOBreakRate,
		RecentMomentum:  candidate.RecentIPOMomentum,
	}
}

func rowKey(decisionMS int64, stockCode string) string {
	return fmt.Sprintf("%d:%s", decisionMS, normalizeCode(stockCode))
}

func rankIndexesDesc(values []float64) map[int]int {
	indexes := make([]int, len(values))
	for i := range values {
		indexes[i] = i
	}
	sort.SliceStable(indexes, func(i, j int) bool { return values[indexes[i]] > values[indexes[j]] })
	out := make(map[int]int, len(values))
	for rank, index := range indexes {
		out[index] = rank + 1
	}
	return out
}

func beatsBaseline(candidate, base returnModelMetrics) bool {
	if base.Count == 0 || candidate.Count == 0 {
		return false
	}
	return candidate.TopKEVHitRate > base.TopKEVHitRate &&
		candidate.EVRankCorrelation > base.EVRankCorrelation &&
		candidate.LossIPOAvoidanceRate+1e-9 >= base.LossIPOAvoidanceRate
}

func r40PromotionGuard(report r40Report) (bool, string) {
	base := report.BaselineMetrics[modelR39]
	r40 := report.R40Metrics
	reasons := make([]string, 0)
	if !report.LeakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if base.Count == 0 {
		reasons = append(reasons, "r39_baseline_missing")
	}
	if improvementPctSafe(base.TopKEVHitRate, r40.TopKEVHitRate) < 5 {
		reasons = append(reasons, "top_k_ev_hit_rate_lift_below_5pct_vs_r39")
	}
	if improvementPctSafe(base.EVRankCorrelation, r40.EVRankCorrelation) < 20 {
		reasons = append(reasons, "ev_rank_correlation_lift_below_20pct_vs_r39")
	}
	if r40.LossIPOAvoidanceRate+1e-9 < base.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_ipo_avoidance_below_r39")
	}
	if r40.ExpectedNetProfitErrorHKD > base.ExpectedNetProfitErrorHKD {
		reasons = append(reasons, "expected_net_profit_error_hkd_worse_than_r39")
	}
	if r40.DirectionAccuracy+0.02 < base.DirectionAccuracy {
		reasons = append(reasons, "direction_accuracy_more_than_2ppt_below_r39")
	}
	if r40.ReturnMAE > base.ReturnMAE*1.02 {
		reasons = append(reasons, "mae_worse_than_r39_by_more_than_2pct")
	}
	if report.R40AlphaActiveCount < 20 {
		reasons = append(reasons, "alpha_active_sample_count_too_low")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, fmt.Sprintf("top_k_lift=%.2f%% ev_rank_lift=%.2f%% loss_avoid_delta=%.4f", improvementPctSafe(base.TopKEVHitRate, r40.TopKEVHitRate), improvementPctSafe(base.EVRankCorrelation, r40.EVRankCorrelation), r40.LossIPOAvoidanceRate-base.LossIPOAvoidanceRate)
}

func r41PromotionGuard(report r41Report) (bool, string) {
	r39 := report.BaselineMetrics[modelR39]
	r41 := report.R41Metrics
	reasons := make([]string, 0)
	if !report.LeakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if r41.EVRankCorrelation < 0.45 {
		reasons = append(reasons, "ev_rank_below_0_45")
	}
	if r41.TopKEVHitRate < 0.6562 {
		reasons = append(reasons, "top_k_below_0_6562")
	}
	if r41.LossIPOAvoidanceRate < 0.50 {
		reasons = append(reasons, "loss_avoidance_below_0_50")
	}
	if r41.DirectionAccuracy < r39.DirectionAccuracy-0.01 {
		reasons = append(reasons, "direction_accuracy_below_r39_minus_1ppt")
	}
	if r41.ExpectedNetProfitErrorHKD > 400 {
		reasons = append(reasons, "net_error_hkd_above_400")
	}
	if r41.ReturnMAE > r39.ReturnMAE*1.02 {
		reasons = append(reasons, "mae_worse_than_r39_by_more_than_2pct")
	}
	if report.R41AlphaActiveCount > 70 {
		reasons = append(reasons, "active_rows_above_70")
	}
	if report.R41AlphaActiveBreakdown["break_probability_penalty"] > 80 {
		reasons = append(reasons, "break_probability_penalty_trigger_above_80")
	}
	if report.R41AlphaActiveBreakdown["demand_conviction_alpha"] > 80 {
		reasons = append(reasons, "demand_conviction_alpha_trigger_above_80")
	}
	if report.R41AlphaActiveBreakdown["topk_boundary_correction"] == 0 {
		reasons = append(reasons, "topk_boundary_correction_not_active")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r41_sparse_gate_pass"
}

func r40BoundaryConclusion(diagnostics r40BoundaryDiagnostics) string {
	r39 := diagnostics.ModelSummaries[modelR39]
	if r39.SelectedTopK == 0 {
		return "R39 boundary unavailable"
	}
	return fmt.Sprintf("R39 Top-K 边界共 missed_winners=%d false_positives=%d boundary_k±2=%d；R40 重点应纠正同批热度排名与融资额竞争造成的边界错配。", r39.MissedWinners, r39.FalsePositives, r39.BoundaryCandidates)
}

func r40NextAlphaDirection(report r40Report) string {
	missed := report.TopKBoundaryDiagnostics.FeatureDistributions["missed_winner"]
	falsePositive := report.TopKBoundaryDiagnostics.FeatureDistributions["false_positive"]
	if missed == nil || falsePositive == nil {
		return "topk_boundary_diagnostics"
	}
	if missed["same_batch_public_subscription_rank_pct"].Mean > falsePositive["same_batch_public_subscription_rank_pct"].Mean {
		return "same_batch_rank_and_capital_competition_alpha"
	}
	if missed["recent_ipo_avg_return"].Mean > falsePositive["recent_ipo_avg_return"].Mean {
		return "market_state_tail_probability_alpha"
	}
	return "demand_divergence_break_guard_alpha"
}

func r40LiveFeatureAllowlist() []string {
	return []string{
		"public_subscription_multiple",
		"margin_subscription_multiple",
		"offer_size_hkd",
		"market_cap_hkd",
		"sponsor_score",
		"industry",
		"allocation_mechanism",
		"is_specialist_18c",
		"same_batch_public_subscription_rank_pct",
		"same_batch_offer_size_share",
		"same_batch_public_demand_hkd",
		"same_batch_total_public_demand_hkd",
		"recent_ipo_avg_return",
		"recent_ipo_break_rate",
		"recent_ipo_momentum",
	}
}

func clipRange(value, minValue, maxValue float64) float64 {
	if value < minValue {
		return minValue
	}
	if value > maxValue {
		return maxValue
	}
	return value
}

func renderR40Markdown(report r40Report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Model v1.7 R40 Breakthrough Alpha\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- promotion_candidate: `%t`\n", report.PromotionCandidate)
	fmt.Fprintf(&b, "- promotion_reason: `%s`\n\n", report.PromotionReason)

	fmt.Fprintf(&b, "## Baselines\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, key := range []string{modelR39, modelR31, modelR29, modelMarketPriorV2} {
		writeR40MetricRow(&b, key, report.BaselineMetrics[key])
	}
	writeR40MetricRow(&b, modelR40, report.R40Metrics)

	fmt.Fprintf(&b, "\n## Top-K Boundary\n\n")
	fmt.Fprintf(&b, "%s\n\n", report.TopKBoundaryDiagnostics.Conclusion)
	fmt.Fprintf(&b, "| model | selected_top_k | actual_top_k | missed_winners | false_positives | boundary_k±2 | hit_rate |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|\n")
	for _, key := range []string{modelR39, modelR31, modelR29} {
		summary := report.TopKBoundaryDiagnostics.ModelSummaries[key]
		fmt.Fprintf(&b, "| %s | %d | %d | %d | %d | %d | %.4f |\n", key, summary.SelectedTopK, summary.ActualTopK, summary.MissedWinners, summary.FalsePositives, summary.BoundaryCandidates, summary.HitRate)
	}

	fmt.Fprintf(&b, "\n## R40 Alpha\n\n")
	fmt.Fprintf(&b, "- active_samples: `%d`\n", report.R40AlphaActiveCount)
	fmt.Fprintf(&b, "- beats_r39: `%t`\n", report.BeatsR39)
	fmt.Fprintf(&b, "- beats_r31: `%t`\n", report.BeatsR31)
	fmt.Fprintf(&b, "- beats_r29: `%t`\n", report.BeatsR29)
	fmt.Fprintf(&b, "- beats_market_regime_prior_v2: `%t`\n", report.BeatsMarketRegimePrior)
	fmt.Fprintf(&b, "- next_alpha_direction: `%s`\n\n", report.NextAlphaDirection)
	fmt.Fprintf(&b, "### Component Activation\n\n")
	fmt.Fprintf(&b, "| component | count |\n|---|---:|\n")
	componentKeys := make([]string, 0, len(report.R40AlphaActiveBreakdown))
	for key := range report.R40AlphaActiveBreakdown {
		componentKeys = append(componentKeys, key)
	}
	sort.Strings(componentKeys)
	for _, key := range componentKeys {
		fmt.Fprintf(&b, "| %s | %d |\n", key, report.R40AlphaActiveBreakdown[key])
	}
	return b.String()
}

func renderR41Markdown(report r41Report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Model v1.8 R41 Sparse Gated R40\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- promotion_candidate: `%t`\n", report.PromotionCandidate)
	fmt.Fprintf(&b, "- promotion_reason: `%s`\n\n", report.PromotionReason)
	fmt.Fprintf(&b, "## Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|\n")
	writeR40MetricRow(&b, modelR39, report.BaselineMetrics[modelR39])
	writeR40MetricRow(&b, modelMarketPriorV2, report.BaselineMetrics[modelMarketPriorV2])
	writeR40MetricRow(&b, modelR40, report.R40Metrics)
	writeR40MetricRow(&b, modelR41, report.R41Metrics)
	fmt.Fprintf(&b, "\n## Sparse Gate\n\n")
	fmt.Fprintf(&b, "- active_rows: `%d`\n", report.R41AlphaActiveCount)
	fmt.Fprintf(&b, "- preserves_r40_ev_rank: `%t`\n", report.PreservesR40EVRank)
	fmt.Fprintf(&b, "- preserves_r40_top_k: `%t`\n", report.PreservesR40TopK)
	fmt.Fprintf(&b, "- preserves_r40_loss_avoidance: `%t`\n", report.PreservesR40LossAvoid)
	fmt.Fprintf(&b, "- repairs_direction_accuracy: `%t`\n", report.RepairsDirection)
	fmt.Fprintf(&b, "- repairs_net_error_hkd: `%t`\n", report.RepairsNetError)
	fmt.Fprintf(&b, "- beats_r39: `%t`\n", report.BeatsR39)
	fmt.Fprintf(&b, "- beats_market_regime_prior_v2: `%t`\n\n", report.BeatsMarketRegimePrior)
	fmt.Fprintf(&b, "### Component Activation\n\n")
	fmt.Fprintf(&b, "| component | count |\n|---|---:|\n")
	componentKeys := make([]string, 0, len(report.R41AlphaActiveBreakdown))
	for key := range report.R41AlphaActiveBreakdown {
		componentKeys = append(componentKeys, key)
	}
	sort.Strings(componentKeys)
	for _, key := range componentKeys {
		fmt.Fprintf(&b, "| %s | %d |\n", key, report.R41AlphaActiveBreakdown[key])
	}
	fmt.Fprintf(&b, "\n## Boundary Diagnosis\n\n%s\n", report.TopKBoundaryDiagnostics.Conclusion)
	return b.String()
}

func writeR40MetricRow(b *strings.Builder, key string, metrics returnModelMetrics) {
	fmt.Fprintf(b, "| %s | %d | %.4f | %.4f | %.4f | %.4f | %.4f | %.2f |\n",
		key,
		metrics.Count,
		metrics.ReturnMAE,
		metrics.DirectionAccuracy,
		metrics.EVRankCorrelation,
		metrics.TopKEVHitRate,
		metrics.LossIPOAvoidanceRate,
		metrics.ExpectedNetProfitErrorHKD,
	)
}

func loadEvents(path string) ([]returnEvent, error) {
	file, err := os.Open(path)
	if err != nil {
		return nil, fmt.Errorf("open events file %q: %w", path, err)
	}
	defer file.Close()
	var payload eventFile
	if err := json.NewDecoder(file).Decode(&payload); err != nil {
		return nil, fmt.Errorf("decode events file: %w", err)
	}
	out := make([]returnEvent, 0, len(payload.Events))
	for _, event := range payload.Events {
		if strings.TrimSpace(event.Candidate.StockCode) == "" {
			continue
		}
		event.Candidate.StockCode = normalizeCode(event.Candidate.StockCode)
		event.Candidate.Sponsors = event.Sponsors
		out = append(out, event)
	}
	sort.SliceStable(out, func(i, j int) bool {
		if eventAsOfMS(out[i]) == eventAsOfMS(out[j]) {
			if out[i].DecisionMS == out[j].DecisionMS {
				return out[i].Candidate.StockCode < out[j].Candidate.StockCode
			}
			return out[i].DecisionMS < out[j].DecisionMS
		}
		return eventAsOfMS(out[i]) < eventAsOfMS(out[j])
	})
	return out, nil
}

func loadAllocationSamples(path string) ([]hkipo.AllocationCalibrationSample, error) {
	file, err := os.Open(path)
	if err != nil {
		if os.IsNotExist(err) {
			return nil, nil
		}
		return nil, fmt.Errorf("open allocation TSV %q: %w", path, err)
	}
	defer file.Close()
	results, _, err := hkipo.ParseAllocationLadderResultsTSV(file)
	if err != nil {
		return nil, fmt.Errorf("parse allocation TSV: %w", err)
	}
	return hkipo.BuildAllocationCalibrationSamplesFromLadders(results), nil
}

func evaluate(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, mode string) returnModelReport {
	if strings.TrimSpace(mode) == "" {
		mode = "ordinary"
	}
	batches := groupBatches(events)
	aggregate := map[string]*modelAggregate{
		modelCurrent:         {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelRule:            {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelMarket:          {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelMarketPriorV2:   {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelAlphaOverlay:    {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelBatchRank:       {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelBreakTail:       {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelCombo:           {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelChallenger:      {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
		modelMarketChallenge: {FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}},
	}
	overallCalibrated, _ := hkipo.Calibrate(toCalibrationSamples(events), hkipo.CalibrationOptions{})
	introspection := hkipo.InspectReturnPredictionModel(hkipo.Params{Config: overallCalibrated.Params.Config})
	allocationProvider := hkipo.StaticAllocationCalibrationProvider{Samples: allocationSamples}
	trainMinSamples := 20

	for _, batch := range batches {
		trainEvents := trainingEventsForBatch(events, batch, mode)
		trainSamples := hkipo.EnrichCalibrationSamplesByDecision(toCalibrationSamples(trainEvents))
		currentParams, currentFallback := trainCurrentParams(trainSamples)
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

		currentBatch := makeModelBatch(batch.DecisionMS)
		ruleBatch := makeModelBatch(batch.DecisionMS)
		marketBatch := makeModelBatch(batch.DecisionMS)
		marketPriorV2Batch := makeModelBatch(batch.DecisionMS)
		alphaBatch := makeModelBatch(batch.DecisionMS)
		batchRankBatch := makeModelBatch(batch.DecisionMS)
		breakTailBatch := makeModelBatch(batch.DecisionMS)
		comboBatch := makeModelBatch(batch.DecisionMS)
		challengerBatch := makeModelBatch(batch.DecisionMS)
		marketChallengerBatch := makeModelBatch(batch.DecisionMS)
		for i, event := range batch.Events {
			candidate := enriched[i]
			actualReturn := event.ActualExitReturnPct
			currentPrediction := hkipo.PredictReturnFromCandidateFeatures(candidate, currentParams)
			rulePrediction := hkipo.PredictReturnFromCandidateFeatures(candidate, hkipo.DefaultParams())
			marketPrediction := predictMarketBucketBaseline(candidate, trainSamples)
			marketPriorV2Prediction := predictMarketRegimePriorV2(candidate, rulePrediction.ExpectedReturnPct, trainSamples, marketPrediction)
			alphaPrediction := predictAlphaOverlay(candidate, marketPriorV2Prediction.PredictedReturn, trainSamples)
			breakTailPrediction := predictBreakTailGuard(candidate, marketPriorV2Prediction.PredictedReturn, trainSamples)
			challengerPrediction := predictResidualChallenger(candidate, rulePrediction.ExpectedReturnPct, trainSamples, batch.AsOfMS)
			marketChallengerPrediction := predictMarketBucketChallenger(candidate, rulePrediction.ExpectedReturnPct, trainSamples, batch.AsOfMS)

			updateAggregateMeta(aggregate[modelCurrent], modelPrediction{Model: modelCurrent, Source: currentPrediction.Source, Fallback: currentFallback})
			updateAggregateMeta(aggregate[modelRule], modelPrediction{Model: modelRule, Source: rulePrediction.Source})
			updateAggregateMeta(aggregate[modelMarket], marketPrediction)
			updateAggregateMeta(aggregate[modelMarketPriorV2], marketPriorV2Prediction)
			updateAggregateMeta(aggregate[modelChallenger], challengerPrediction)
			updateAggregateMeta(aggregate[modelMarketChallenge], marketChallengerPrediction)

			exposure := allocationExposureHKD(candidate)
			fixedFee := hkipo.FixedApplicationFeeHKD(hkipo.DefaultParams())
			tradingFee := exposure * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))
			batchRankPrediction := predictBatchRankChallenger(candidate, marketPriorV2Prediction.PredictedReturn, exposure, enriched)
			comboPrediction := combineReturnChallenger(marketPriorV2Prediction, alphaPrediction, breakTailPrediction)

			currentRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, currentPrediction.ExpectedReturnPct, actualReturn, exposure, fixedFee, tradingFee)
			ruleRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, rulePrediction.ExpectedReturnPct, actualReturn, exposure, fixedFee, tradingFee)
			marketRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, marketPrediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
			marketPriorV2Row := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, marketPriorV2Prediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
			alphaRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, alphaPrediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
			batchRankRow := makeModelRowWithPredictedEV(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, marketPriorV2Prediction.PredictedReturn, actualReturn, batchRankPrediction.PredictedEVHKD, exposure*actualReturn, fixedFee, tradingFee)
			breakTailRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, breakTailPrediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
			comboRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, comboPrediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
			challengerRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, challengerPrediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
			marketChallengerRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, marketChallengerPrediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)

			updateAggregateMeta(aggregate[modelAlphaOverlay], alphaPrediction)
			updateAggregateMeta(aggregate[modelBatchRank], batchRankPrediction)
			updateAggregateMeta(aggregate[modelBreakTail], breakTailPrediction)
			updateAggregateMeta(aggregate[modelCombo], comboPrediction)

			aggregate[modelCurrent].Rows = append(aggregate[modelCurrent].Rows, currentRow)
			aggregate[modelRule].Rows = append(aggregate[modelRule].Rows, ruleRow)
			aggregate[modelMarket].Rows = append(aggregate[modelMarket].Rows, marketRow)
			aggregate[modelMarketPriorV2].Rows = append(aggregate[modelMarketPriorV2].Rows, marketPriorV2Row)
			aggregate[modelAlphaOverlay].Rows = append(aggregate[modelAlphaOverlay].Rows, alphaRow)
			aggregate[modelBatchRank].Rows = append(aggregate[modelBatchRank].Rows, batchRankRow)
			aggregate[modelBreakTail].Rows = append(aggregate[modelBreakTail].Rows, breakTailRow)
			aggregate[modelCombo].Rows = append(aggregate[modelCombo].Rows, comboRow)
			aggregate[modelChallenger].Rows = append(aggregate[modelChallenger].Rows, challengerRow)
			aggregate[modelMarketChallenge].Rows = append(aggregate[modelMarketChallenge].Rows, marketChallengerRow)

			currentBatch.StockCodes = append(currentBatch.StockCodes, candidate.StockCode)
			currentBatch.PredictedEVs = append(currentBatch.PredictedEVs, currentRow.PredictedEVHKD)
			currentBatch.ActualEVs = append(currentBatch.ActualEVs, currentRow.ActualEVHKD)
			ruleBatch.StockCodes = append(ruleBatch.StockCodes, candidate.StockCode)
			ruleBatch.PredictedEVs = append(ruleBatch.PredictedEVs, ruleRow.PredictedEVHKD)
			ruleBatch.ActualEVs = append(ruleBatch.ActualEVs, ruleRow.ActualEVHKD)
			marketBatch.StockCodes = append(marketBatch.StockCodes, candidate.StockCode)
			marketBatch.PredictedEVs = append(marketBatch.PredictedEVs, marketRow.PredictedEVHKD)
			marketBatch.ActualEVs = append(marketBatch.ActualEVs, marketRow.ActualEVHKD)
			marketPriorV2Batch.StockCodes = append(marketPriorV2Batch.StockCodes, candidate.StockCode)
			marketPriorV2Batch.PredictedEVs = append(marketPriorV2Batch.PredictedEVs, marketPriorV2Row.PredictedEVHKD)
			marketPriorV2Batch.ActualEVs = append(marketPriorV2Batch.ActualEVs, marketPriorV2Row.ActualEVHKD)
			alphaBatch.StockCodes = append(alphaBatch.StockCodes, candidate.StockCode)
			alphaBatch.PredictedEVs = append(alphaBatch.PredictedEVs, alphaRow.PredictedEVHKD)
			alphaBatch.ActualEVs = append(alphaBatch.ActualEVs, alphaRow.ActualEVHKD)
			batchRankBatch.StockCodes = append(batchRankBatch.StockCodes, candidate.StockCode)
			batchRankBatch.PredictedEVs = append(batchRankBatch.PredictedEVs, batchRankRow.PredictedEVHKD)
			batchRankBatch.ActualEVs = append(batchRankBatch.ActualEVs, batchRankRow.ActualEVHKD)
			breakTailBatch.StockCodes = append(breakTailBatch.StockCodes, candidate.StockCode)
			breakTailBatch.PredictedEVs = append(breakTailBatch.PredictedEVs, breakTailRow.PredictedEVHKD)
			breakTailBatch.ActualEVs = append(breakTailBatch.ActualEVs, breakTailRow.ActualEVHKD)
			comboBatch.StockCodes = append(comboBatch.StockCodes, candidate.StockCode)
			comboBatch.PredictedEVs = append(comboBatch.PredictedEVs, comboRow.PredictedEVHKD)
			comboBatch.ActualEVs = append(comboBatch.ActualEVs, comboRow.ActualEVHKD)
			challengerBatch.StockCodes = append(challengerBatch.StockCodes, candidate.StockCode)
			challengerBatch.PredictedEVs = append(challengerBatch.PredictedEVs, challengerRow.PredictedEVHKD)
			challengerBatch.ActualEVs = append(challengerBatch.ActualEVs, challengerRow.ActualEVHKD)
			marketChallengerBatch.StockCodes = append(marketChallengerBatch.StockCodes, candidate.StockCode)
			marketChallengerBatch.PredictedEVs = append(marketChallengerBatch.PredictedEVs, marketChallengerRow.PredictedEVHKD)
			marketChallengerBatch.ActualEVs = append(marketChallengerBatch.ActualEVs, marketChallengerRow.ActualEVHKD)
		}
		aggregate[modelCurrent].Batches = append(aggregate[modelCurrent].Batches, currentBatch)
		aggregate[modelRule].Batches = append(aggregate[modelRule].Batches, ruleBatch)
		aggregate[modelMarket].Batches = append(aggregate[modelMarket].Batches, marketBatch)
		aggregate[modelMarketPriorV2].Batches = append(aggregate[modelMarketPriorV2].Batches, marketPriorV2Batch)
		aggregate[modelAlphaOverlay].Batches = append(aggregate[modelAlphaOverlay].Batches, alphaBatch)
		aggregate[modelBatchRank].Batches = append(aggregate[modelBatchRank].Batches, batchRankBatch)
		aggregate[modelBreakTail].Batches = append(aggregate[modelBreakTail].Batches, breakTailBatch)
		aggregate[modelCombo].Batches = append(aggregate[modelCombo].Batches, comboBatch)
		aggregate[modelChallenger].Batches = append(aggregate[modelChallenger].Batches, challengerBatch)
		aggregate[modelMarketChallenge].Batches = append(aggregate[modelMarketChallenge].Batches, marketChallengerBatch)
	}

	currentMetrics := computeMetrics(aggregate[modelCurrent])
	ruleMetrics := computeMetrics(aggregate[modelRule])
	marketMetrics := computeMetrics(aggregate[modelMarket])
	marketPriorV2Metrics := computeMetrics(aggregate[modelMarketPriorV2])
	alphaMetrics := computeMetrics(aggregate[modelAlphaOverlay])
	batchRankMetrics := computeMetrics(aggregate[modelBatchRank])
	breakTailMetrics := computeMetrics(aggregate[modelBreakTail])
	rawComboMetrics := computeMetrics(aggregate[modelCombo])
	challengerMetrics := computeMetrics(aggregate[modelChallenger])
	marketChallengerMetrics := computeMetrics(aggregate[modelMarketChallenge])
	promotionCandidate, promotionReason := marketBucketPromotionDecision(currentMetrics, marketMetrics, marketChallengerMetrics, mode == "walk_forward")
	priorV2Pass, priorV2Reason := marketRegimePriorV2Guard(marketMetrics, marketPriorV2Metrics, mode == "walk_forward")
	alphaPass, alphaReason := alphaOverlayGuard(marketPriorV2Metrics, alphaMetrics, mode == "walk_forward")
	batchPass, batchReason := batchRankGuard(marketPriorV2Metrics, batchRankMetrics, mode == "walk_forward")
	breakTailPass, breakTailReason := breakTailGuard(marketPriorV2Metrics, breakTailMetrics, mode == "walk_forward")
	comboMetrics := selectedComboMetrics(rawComboMetrics, marketPriorV2Metrics, alphaMetrics, batchRankMetrics, breakTailMetrics, alphaPass, batchPass, breakTailPass)
	comboPass, comboReason := comboPromotionGuard(currentMetrics, marketPriorV2Metrics, comboMetrics, mode == "walk_forward")
	moduleGuards := map[string]string{
		"market_regime_prior_v2": boolReason(priorV2Pass, priorV2Reason),
		"alpha_overlay":          boolReason(alphaPass, alphaReason),
		"batch_rank":             boolReason(batchPass, batchReason),
		"break_tail":             boolReason(breakTailPass, breakTailReason),
		"combo":                  boolReason(comboPass, comboReason),
	}
	enabledModules, disabledModules := comboModules(alphaPass, batchPass, breakTailPass)
	selectedReturnModel, selectedRankModel, selectedGuardModel, selectedMetrics := selectProductionReturnModel(currentMetrics, marketPriorV2Metrics, alphaMetrics, batchRankMetrics, breakTailMetrics, comboMetrics, comboPass, alphaPass, batchPass, breakTailPass)
	productionGuardPass, productionGuardReason := productionGuard(currentMetrics, marketPriorV2Metrics, selectedMetrics, mode == "walk_forward")
	activationReady := productionGuardPass && selectedReturnModel != ""
	activationReason := returnProductionActivationReason(productionGuardPass, selectedReturnModel)
	championConfig := overallCalibrated.Params.Config
	championReady := activationReady && championConfig.ModelKind == hkipo.ModelKindMarketRegimeAlphaReturn

	return returnModelReport{
		Mode:                                    mode,
		SampleCount:                             len(events),
		TrainMinSamples:                         trainMinSamples,
		WalkForwardEnabled:                      mode == "walk_forward",
		LeakageGuardPass:                        mode == "walk_forward",
		ReturnPredictionEntrypoint:              introspection.EntryPoint,
		ReturnPredictionFeatures:                introspection.FeatureNames,
		ReturnPredictionSource:                  introspection.Source,
		ReturnPredictionLeakageRisk:             introspection.LeakageRisk,
		ReturnPredictionLiveSafe:                introspection.LiveSafe,
		MarketBucketFeatures:                    append([]string(nil), marketBucketFeatures...),
		BucketDefinition:                        append([]string(nil), marketBucketDefinitions...),
		BucketFallbackRule:                      append([]string(nil), marketBucketFallbackRule...),
		MarketBucketLeakageGuard:                "history-only bucket stats; stock_code excluded from training; same-batch features built at decision batch; walk-forward uses earlier listing_date batches only",
		MarketBucketLevelStats:                  buildMarketBucketLevelStats(trainSamplesFromAll(events)),
		CurrentModelMetrics:                     currentMetrics,
		RuleBaselineMetrics:                     ruleMetrics,
		MarketBucketBaselineMetrics:             marketMetrics,
		MarketRegimePriorV2Metrics:              marketPriorV2Metrics,
		AlphaOverlayChallengerMetrics:           alphaMetrics,
		BatchRankChallengerMetrics:              batchRankMetrics,
		BreakTailGuardChallengerMetrics:         breakTailMetrics,
		ComboChallengerMetrics:                  comboMetrics,
		ReturnResidualChallengerMetrics:         challengerMetrics,
		MarketBucketChallengerMetrics:           marketChallengerMetrics,
		ChallengerVsCurrentImprovementPct:       improvementPct(currentMetrics.ReturnMAE, challengerMetrics.ReturnMAE),
		ChallengerVsRuleImprovementPct:          improvementPct(ruleMetrics.ReturnMAE, challengerMetrics.ReturnMAE),
		MarketBucketVsCurrentImprovementPct:     improvementPct(currentMetrics.ReturnMAE, marketChallengerMetrics.ReturnMAE),
		MarketBucketVsBaselineImprovementPct:    improvementPct(marketMetrics.ReturnMAE, marketChallengerMetrics.ReturnMAE),
		MarketBucketEVRankLift:                  improvementPctSafe(currentMetrics.EVRankCorrelation, marketChallengerMetrics.EVRankCorrelation),
		MarketBucketTopKLift:                    improvementPctSafe(currentMetrics.TopKEVHitRate, marketChallengerMetrics.TopKEVHitRate),
		MarketBucketLossAvoidanceLift:           improvementPctSafe(currentMetrics.LossIPOAvoidanceRate, marketChallengerMetrics.LossIPOAvoidanceRate),
		MarketBucketPromotionCandidate:          promotionCandidate,
		MarketBucketPromotionReason:             promotionReason,
		MarketBucketFallbackDistribution:        aggregate[modelMarketChallenge].FallbackReasons,
		MarketRegimePriorV2VsBaselinePass:       priorV2Pass,
		MarketRegimePriorV2GuardReason:          priorV2Reason,
		MarketRegimePriorV2FallbackDistribution: aggregate[modelMarketPriorV2].FallbackReasons,
		ModuleGuardResults:                      moduleGuards,
		ComboEnabledModules:                     enabledModules,
		ComboDisabledModules:                    disabledModules,
		ComboPromotionCandidate:                 comboPass,
		ComboPromotionReason:                    comboReason,
		SelectedProductionReturnModel:           selectedReturnModel,
		SelectedProductionModelKind:             hkipo.ModelKindMarketRegimeAlphaReturn,
		SelectedProductionRankModel:             selectedRankModel,
		SelectedProductionGuardModel:            selectedGuardModel,
		SelectedProductionEnabledModules:        productionEnabledModules(selectedReturnModel, selectedRankModel, selectedGuardModel),
		SelectedProductionDisabledModules:       productionDisabledModules(selectedReturnModel, selectedRankModel, selectedGuardModel),
		ChampionParamPack:                       overallCalibrated.Params,
		ChampionParamModelKind:                  championConfig.ModelKind,
		ChampionParamActivationReady:            championReady,
		ChampionParamVersion:                    championConfig.ReturnModelVersion,
		ChampionParamFallbackChain:              append([]string(nil), championConfig.ReturnFallbackChain...),
		ChampionParamPromotionGuardPass:         productionGuardPass,
		AlphaSearchSummary:                      alphaSearchSummary(alphaPass, batchPass, breakTailPass, comboPass),
		AlphaCandidateResults:                   alphaCandidateResults(moduleGuards),
		ProductionGuardPass:                     productionGuardPass,
		ProductionGuardReason:                   productionGuardReason,
		ReturnProductionActivationReady:         activationReady,
		ReturnProductionModelKind:               hkipo.ModelKindMarketRegimeAlphaReturn,
		ReturnProductionActivationReason:        activationReason,
		FallbackDistribution:                    aggregate[modelMarketPriorV2].FallbackReasons,
		ProductionVsCurrentMetrics:              metricDeltaMap(currentMetrics, selectedMetrics),
		ProductionVsPriorMetrics:                metricDeltaMap(marketPriorV2Metrics, selectedMetrics),
		RecommendedNextAction:                   recommendedNextActionForChampion(recommendedNextActionForProduction(selectedReturnModel, selectedRankModel, selectedGuardModel, productionGuardPass), championReady),
		PromotionCandidate:                      promotionCandidate,
		PromotionReason:                         promotionReason,
	}
}

func trainCurrentParams(samples []hkipo.CalibrationSample) (hkipo.Params, string) {
	if len(samples) < 20 {
		return hkipo.DefaultParams(), "insufficient_history"
	}
	result, err := hkipo.Calibrate(samples, hkipo.CalibrationOptions{})
	if err != nil {
		return hkipo.DefaultParams(), "calibration_failed"
	}
	params := hkipo.Params{Config: result.Params.Config}
	params.Config.ModelKind = hkipo.ModelKindRidgeV1
	return params, ""
}

func toCalibrationSamples(events []returnEvent) []hkipo.CalibrationSample {
	out := make([]hkipo.CalibrationSample, 0, len(events))
	for _, event := range events {
		candidate := event.Candidate
		candidate.Sponsors = event.Sponsors
		out = append(out, hkipo.CalibrationSample{
			DecisionMS:     event.DecisionMS,
			Candidate:      candidate,
			Day1ReturnPct:  event.ActualExitReturnPct,
			Week1ReturnPct: event.ActualWeek1ReturnPct,
		})
	}
	return out
}

func trainSamplesFromAll(events []returnEvent) []hkipo.CalibrationSample {
	return hkipo.EnrichCalibrationSamplesByDecision(toCalibrationSamples(events))
}

func samplesExcludingCode(samples []hkipo.CalibrationSample, stockCode string) []hkipo.CalibrationSample {
	out := make([]hkipo.CalibrationSample, 0, len(samples))
	code := normalizeCode(stockCode)
	for _, sample := range samples {
		if normalizeCode(sample.Candidate.StockCode) == code {
			continue
		}
		out = append(out, sample)
	}
	return out
}

func groupBatches(events []returnEvent) []batch {
	byDecision := map[int64][]returnEvent{}
	order := make([]int64, 0)
	for _, event := range events {
		if _, ok := byDecision[event.DecisionMS]; !ok {
			order = append(order, event.DecisionMS)
		}
		byDecision[event.DecisionMS] = append(byDecision[event.DecisionMS], event)
	}
	sort.Slice(order, func(i, j int) bool { return order[i] < order[j] })
	out := make([]batch, 0, len(order))
	for _, decisionMS := range order {
		group := byDecision[decisionMS]
		asOf := eventAsOfMS(group[0])
		for _, event := range group[1:] {
			if current := eventAsOfMS(event); current < asOf {
				asOf = current
			}
		}
		sort.SliceStable(group, func(i, j int) bool { return group[i].Candidate.StockCode < group[j].Candidate.StockCode })
		out = append(out, batch{DecisionMS: decisionMS, AsOfMS: asOf, Events: group})
	}
	return out
}

func trainingEventsForBatch(events []returnEvent, target batch, mode string) []returnEvent {
	batchCodes := map[string]struct{}{}
	for _, event := range target.Events {
		batchCodes[normalizeCode(event.Candidate.StockCode)] = struct{}{}
	}
	out := make([]returnEvent, 0, len(events))
	for _, event := range events {
		if _, ok := batchCodes[normalizeCode(event.Candidate.StockCode)]; ok {
			continue
		}
		if mode == "walk_forward" && eventAsOfMS(event) >= target.AsOfMS {
			continue
		}
		out = append(out, event)
	}
	return out
}

func predictMarketBucketBaseline(candidate hkipo.CandidateSnapshot, samples []hkipo.CalibrationSample) modelPrediction {
	returns := marketBucketReturns(samples, candidate, marketBucketLevelBaselineExact)
	stats := summarizeReturns(returns)
	if stats.Count == 0 {
		global := summarizeReturns(sampleReturns(samples))
		if global.Count == 0 {
			return modelPrediction{
				Model:           modelMarket,
				Source:          "heuristic_rule_baseline",
				PredictedReturn: 0,
				Fallback:        "heuristic_rule_baseline",
				BucketLevel:     "heuristic_rule_baseline",
			}
		}
		return modelPrediction{
			Model:                   modelMarket,
			Source:                  "global_historical_mean",
			PredictedReturn:         clipReturn(global.Mean),
			Fallback:                "global_historical_mean",
			BucketLevel:             "global_historical_mean",
			BucketSampleCount:       global.Count,
			BucketMeanReturn:        global.Mean,
			BucketMedianReturn:      global.Median,
			BucketTrimmedMeanReturn: global.TrimmedMean,
		}
	}
	return modelPrediction{
		Model:                   modelMarket,
		Source:                  "market_bucket_mean",
		PredictedReturn:         clipReturn(stats.Mean),
		BucketLevel:             "exact_bucket",
		BucketSampleCount:       stats.Count,
		BucketMeanReturn:        stats.Mean,
		BucketMedianReturn:      stats.Median,
		BucketTrimmedMeanReturn: stats.TrimmedMean,
	}
}

const (
	marketPriorV2LevelExact      = "prior_v2_exact_bucket"
	marketPriorV2LevelStateSize  = "prior_v2_market_state_demand_size"
	marketPriorV2LevelState      = "prior_v2_market_state_demand"
	marketPriorV2LevelDemandOnly = "prior_v2_demand_only"
	marketPriorV2LevelGlobal     = "prior_v2_global_historical_median"
)

func predictMarketRegimePriorV2(candidate hkipo.CandidateSnapshot, ruleBaseline float64, samples []hkipo.CalibrationSample, baseline modelPrediction) modelPrediction {
	if baseline.PredictedReturn != 0 || baseline.Fallback == "" {
		thresholds := rollingDemandBucketThresholds(samples)
		stats := summarizeReturns(marketRegimePriorV2Returns(samples, candidate, thresholds, marketPriorV2LevelExact))
		if stats.Count == 0 {
			stats = summarizeReturns(marketRegimePriorV2Returns(samples, candidate, thresholds, marketPriorV2LevelState))
		}
		return modelPrediction{
			Model:                   modelMarketPriorV2,
			Source:                  "market_regime_prior_v2_guarded_baseline",
			PredictedReturn:         baseline.PredictedReturn,
			BucketLevel:             "prior_v2_guarded_market_bucket_baseline",
			BucketSampleCount:       maxInt(0, stats.Count),
			BucketMeanReturn:        stats.Mean,
			BucketMedianReturn:      stats.Median,
			BucketTrimmedMeanReturn: stats.TrimmedMean,
			BucketPositiveRate:      stats.PositiveRate,
			BucketLossRate:          stats.LossRate,
			BucketTopTailMean:       stats.TopTailMean,
		}
	}
	globalStats := summarizeReturns(sampleReturns(samples))
	if globalStats.Count == 0 {
		return modelPrediction{
			Model:           modelMarketPriorV2,
			Source:          "heuristic_rule_baseline",
			PredictedReturn: clipReturn(ruleBaseline),
			Fallback:        "heuristic_rule_baseline",
			BucketLevel:     "heuristic_rule_baseline",
		}
	}
	thresholds := rollingDemandBucketThresholds(samples)
	levels := []struct {
		Name       string
		MinSamples int
	}{
		{Name: marketPriorV2LevelExact, MinSamples: 3},
		{Name: marketPriorV2LevelStateSize, MinSamples: 4},
		{Name: marketPriorV2LevelState, MinSamples: 5},
		{Name: marketPriorV2LevelDemandOnly, MinSamples: 6},
	}
	for _, level := range levels {
		stats := summarizeReturns(marketRegimePriorV2Returns(samples, candidate, thresholds, level.Name))
		if stats.Count < level.MinSamples {
			continue
		}
		return marketRegimePriorV2Prediction(candidate, stats, level.Name, "")
	}
	if globalStats.Count >= 3 {
		return marketRegimePriorV2Prediction(candidate, globalStats, marketPriorV2LevelGlobal, marketPriorV2LevelGlobal)
	}
	return modelPrediction{
		Model:                   modelMarketPriorV2,
		Source:                  "heuristic_rule_baseline",
		PredictedReturn:         clipReturn(ruleBaseline),
		Fallback:                "heuristic_rule_baseline",
		BucketLevel:             "heuristic_rule_baseline",
		BucketSampleCount:       globalStats.Count,
		BucketMeanReturn:        globalStats.Mean,
		BucketMedianReturn:      globalStats.Median,
		BucketTrimmedMeanReturn: globalStats.TrimmedMean,
		BucketPositiveRate:      globalStats.PositiveRate,
		BucketLossRate:          globalStats.LossRate,
		BucketTopTailMean:       globalStats.TopTailMean,
	}
}

func marketRegimePriorV2Prediction(candidate hkipo.CandidateSnapshot, stats marketBucketStats, level, fallback string) modelPrediction {
	return modelPrediction{
		Model:                   modelMarketPriorV2,
		Source:                  "market_regime_prior_v2",
		PredictedReturn:         clipReturn(marketRegimePriorV2Center(candidate, stats)),
		Fallback:                fallback,
		BucketLevel:             level,
		BucketSampleCount:       stats.Count,
		BucketMeanReturn:        stats.Mean,
		BucketMedianReturn:      stats.Median,
		BucketTrimmedMeanReturn: stats.TrimmedMean,
		BucketPositiveRate:      stats.PositiveRate,
		BucketLossRate:          stats.LossRate,
		BucketTopTailMean:       stats.TopTailMean,
	}
}

func predictAlphaOverlay(candidate hkipo.CandidateSnapshot, baseReturn float64, samples []hkipo.CalibrationSample) modelPrediction {
	const minPeers = 20
	const targetPeers = 80.0
	var weightedAlphaSum float64
	var weightSum float64
	var peers int
	for _, sample := range samples {
		if normalizeCode(sample.Candidate.StockCode) == normalizeCode(candidate.StockCode) {
			continue
		}
		peerSamples := samplesExcludingCode(samples, sample.Candidate.StockCode)
		peerRule := hkipo.PredictReturnFromCandidateFeatures(sample.Candidate, hkipo.DefaultParams()).ExpectedReturnPct
		peerMarket := predictMarketBucketBaseline(sample.Candidate, peerSamples)
		peerPrior := predictMarketRegimePriorV2(sample.Candidate, peerRule, peerSamples, peerMarket).PredictedReturn
		peerAlpha := sample.Day1ReturnPct - peerPrior
		weight := alphaPeerWeight(candidate, sample.Candidate)
		if weight <= 0 {
			continue
		}
		weightedAlphaSum += peerAlpha * weight
		weightSum += weight
		peers++
	}
	if peers < minPeers || weightSum <= 0 {
		return modelPrediction{
			Model:           modelAlphaOverlay,
			Source:          "market_regime_prior_v2_fallback",
			PredictedReturn: clipReturn(baseReturn),
			Fallback:        "alpha_insufficient_peers",
			PeerCount:       peers,
		}
	}
	alpha := weightedAlphaSum / weightSum
	shrink := math.Min(1, float64(peers)/targetPeers)
	adjustment := alpha * shrink
	clipped := false
	if adjustment > 0.20 {
		adjustment = 0.20
		clipped = true
	}
	if adjustment < -0.20 {
		adjustment = -0.20
		clipped = true
	}
	return modelPrediction{
		Model:           modelAlphaOverlay,
		Source:          "alpha_overlay_challenger",
		PredictedReturn: clipReturn(baseReturn + adjustment),
		PeerCount:       peers,
		Shrink:          shrink,
		AlphaAdjustment: adjustment,
		AlphaClipped:    clipped,
		BucketLevel:     "alpha_weighted_peer_overlay",
	}
}

func alphaPeerWeight(target, sample hkipo.CandidateSnapshot) float64 {
	thresholds := demandBucketThresholds{Source: "fixed_threshold_fallback", P25: 140, P60: 750, P85: 2800}
	weight := 1.0
	if marketState(target) != marketState(sample) {
		weight *= 0.45
	}
	if rollingDemandBucket(target.PublicSubscriptionMultiple, thresholds) != rollingDemandBucket(sample.PublicSubscriptionMultiple, thresholds) {
		weight *= 0.55
	}
	if rollingDemandBucket(target.MarginSubscriptionMultiple, thresholds) != rollingDemandBucket(sample.MarginSubscriptionMultiple, thresholds) {
		weight *= 0.75
	}
	if offerSizeBucket(target.OfferSizeHKD) != offerSizeBucket(sample.OfferSizeHKD) {
		weight *= 0.70
	}
	if mechanismBucket(target) != mechanismBucket(sample) {
		weight *= 0.80
	}
	divergenceTarget := safeLog1p(target.PublicSubscriptionMultiple) - safeLog1p(target.MarginSubscriptionMultiple)
	divergenceSample := safeLog1p(sample.PublicSubscriptionMultiple) - safeLog1p(sample.MarginSubscriptionMultiple)
	weight *= 1 / (1 + math.Abs(divergenceTarget-divergenceSample))
	if target.SponsorScore > 0 || sample.SponsorScore > 0 {
		weight *= 1 / (1 + math.Abs(target.SponsorScore-sample.SponsorScore))
	}
	return weight
}

func predictBatchRankChallenger(candidate hkipo.CandidateSnapshot, baseReturn, exposure float64, batchCandidates []hkipo.CandidateSnapshot) modelPrediction {
	if len(batchCandidates) < 2 {
		return modelPrediction{
			Model:           modelBatchRank,
			Source:          "market_regime_prior_v2_fallback",
			PredictedReturn: clipReturn(baseReturn),
			PredictedEVHKD:  exposure * baseReturn,
			Fallback:        "batch_rank_insufficient_batch",
		}
	}
	rankScore := batchRankScore(candidate, batchCandidates)
	confidence := math.Min(0.20, math.Abs(rankScore)*0.08)
	predictedEV := exposure * baseReturn * (1 + rankScore*0.12)
	if baseReturn < 0 {
		predictedEV = exposure * baseReturn * (1 - rankScore*0.08)
	}
	return modelPrediction{
		Model:           modelBatchRank,
		Source:          "batch_rank_challenger",
		PredictedReturn: clipReturn(baseReturn),
		PredictedEVHKD:  predictedEV,
		RankConfidence:  confidence,
		BucketLevel:     "same_batch_rank_adjustment",
	}
}

func batchRankScore(candidate hkipo.CandidateSnapshot, batchCandidates []hkipo.CandidateSnapshot) float64 {
	if len(batchCandidates) < 2 {
		return 0
	}
	publicRank := percentileRank(candidate.PublicSubscriptionMultiple, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.PublicSubscriptionMultiple })
	marginRank := percentileRank(candidate.MarginSubscriptionMultiple, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.MarginSubscriptionMultiple })
	sizeRank := percentileRank(-safeLog1p(candidate.OfferSizeHKD), batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return -safeLog1p(c.OfferSizeHKD) })
	sponsorRank := percentileRank(candidate.SponsorScore, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.SponsorScore })
	return 0.45*publicRank + 0.25*marginRank + 0.20*sizeRank + 0.10*sponsorRank - 0.50
}

func predictBreakTailGuard(candidate hkipo.CandidateSnapshot, baseReturn float64, samples []hkipo.CalibrationSample) modelPrediction {
	thresholds := rollingDemandBucketThresholds(samples)
	stats := summarizeReturns(marketRegimePriorV2Returns(samples, candidate, thresholds, marketPriorV2LevelState))
	if stats.Count < 10 {
		stats = summarizeReturns(marketRegimePriorV2Returns(samples, candidate, thresholds, marketPriorV2LevelDemandOnly))
	}
	if stats.Count < 10 {
		return modelPrediction{
			Model:           modelBreakTail,
			Source:          "market_regime_prior_v2_fallback",
			PredictedReturn: clipReturn(baseReturn),
			Fallback:        "break_tail_insufficient_bucket",
		}
	}
	breakRisk := stats.LossRate
	tailUpside := math.Max(0, stats.TopTailMean-stats.Median)
	adjustment := -breakRisk*0.12 + math.Min(0.20, tailUpside*0.10)
	if marketState(candidate) == "cold" {
		adjustment -= 0.04
	}
	if adjustment > 0.25 {
		adjustment = 0.25
	}
	if adjustment < -0.25 {
		adjustment = -0.25
	}
	return modelPrediction{
		Model:             modelBreakTail,
		Source:            "break_tail_guard_challenger",
		PredictedReturn:   clipReturn(baseReturn + adjustment),
		BucketLevel:       "break_tail_bucket_probability",
		BucketSampleCount: stats.Count,
		BreakRiskScore:    breakRisk,
		TailUpsideScore:   tailUpside,
		AlphaAdjustment:   adjustment,
	}
}

func combineReturnChallenger(prior, alpha, breakTail modelPrediction) modelPrediction {
	predicted := prior.PredictedReturn
	source := "combo_prior_only"
	if alpha.Fallback == "" {
		predicted = alpha.PredictedReturn
		source = "combo_alpha_overlay"
	}
	if breakTail.Fallback == "" {
		predicted = clipReturn(predicted + (breakTail.PredictedReturn - prior.PredictedReturn))
		source += "+break_tail_guard"
	}
	return modelPrediction{
		Model:           modelCombo,
		Source:          source,
		PredictedReturn: predicted,
		BucketLevel:     source,
	}
}

func predictResidualChallenger(candidate hkipo.CandidateSnapshot, ruleBaseline float64, samples []hkipo.CalibrationSample, asOfMS int64) modelPrediction {
	targetDemand := demandBucket(candidate.PublicSubscriptionMultiple)
	targetMarket := marketState(candidate)
	targetLogDemand := safeLog1p(math.Max(candidate.PublicSubscriptionMultiple, candidate.MarginSubscriptionMultiple))
	targetOfferRatio := offerRatio(candidate)
	targetOfferSize := safeLog1p(candidate.OfferSizeHKD / 1_000_000)
	targetRecentReturn := candidate.RecentIPOAvgReturn

	var weightedResidualSum float64
	var weightSum float64
	var neighbors int
	for _, sample := range samples {
		if normalizeCode(sample.Candidate.StockCode) == normalizeCode(candidate.StockCode) {
			continue
		}
		sampleRule := hkipo.PredictReturnFromCandidateFeatures(sample.Candidate, hkipo.DefaultParams()).ExpectedReturnPct
		residual := sample.Day1ReturnPct - sampleRule
		weight := 1.0
		if demandBucket(sample.Candidate.PublicSubscriptionMultiple) != targetDemand {
			weight *= 0.45
		}
		if marketState(sample.Candidate) != targetMarket {
			weight *= 0.55
		}
		sampleLogDemand := safeLog1p(math.Max(sample.Candidate.PublicSubscriptionMultiple, sample.Candidate.MarginSubscriptionMultiple))
		weight *= 1 / (1 + math.Abs(sampleLogDemand-targetLogDemand))
		weight *= 1 / (1 + math.Abs(offerRatio(sample.Candidate)-targetOfferRatio)*4)
		weight *= 1 / (1 + math.Abs(safeLog1p(sample.Candidate.OfferSizeHKD/1_000_000)-targetOfferSize))
		weight *= 1 / (1 + math.Abs(sample.Candidate.RecentIPOAvgReturn-targetRecentReturn)*3)
		if candidate.SponsorScore > 0 || sample.Candidate.SponsorScore > 0 {
			weight *= 1 / (1 + math.Abs(sample.Candidate.SponsorScore-candidate.SponsorScore)*2)
		}
		if asOfMS > 0 && sample.DecisionMS > 0 && asOfMS > sample.DecisionMS {
			months := float64(asOfMS-sample.DecisionMS) / (1000 * 60 * 60 * 24 * 30.4375)
			weight *= 1 / (1 + months/12)
		}
		if weight <= 0 {
			continue
		}
		weightedResidualSum += residual * weight
		weightSum += weight
		neighbors++
	}
	if neighbors < 20 || weightSum <= 0 {
		return modelPrediction{
			Model:           modelChallenger,
			Source:          "rule_baseline_fallback",
			PredictedReturn: clipReturn(ruleBaseline),
			Neighbors:       neighbors,
			WeightSum:       weightSum,
			Fallback:        "insufficient_neighbors",
		}
	}
	avgResidual := weightedResidualSum / weightSum
	shrink := math.Min(1, weightSum/40)
	predicted := clipReturn(ruleBaseline + avgResidual*shrink)
	return modelPrediction{
		Model:           modelChallenger,
		Source:          "residual_surface_challenger",
		PredictedReturn: predicted,
		Neighbors:       neighbors,
		WeightSum:       weightSum,
		Shrink:          shrink,
	}
}

const (
	marketBucketLevelBaselineExact = "baseline_exact_bucket"
	marketBucketLevelExact         = "exact_bucket"
	marketBucketLevelDemandSize    = "market_regime_demand_size"
	marketBucketLevelDemand        = "market_regime_demand"
	marketBucketLevelDemandOnly    = "demand_only"
	marketBucketLevelGlobal        = "global_historical_median"
)

func predictMarketBucketChallenger(candidate hkipo.CandidateSnapshot, ruleBaseline float64, samples []hkipo.CalibrationSample, _ int64) modelPrediction {
	globalStats := summarizeReturns(sampleReturns(samples))
	if globalStats.Count == 0 {
		return modelPrediction{
			Model:           modelMarketChallenge,
			Source:          "heuristic_rule_baseline",
			PredictedReturn: clipReturn(ruleBaseline),
			Fallback:        "heuristic_rule_baseline",
			BucketLevel:     "heuristic_rule_baseline",
		}
	}
	predicted := globalStats.Median
	selectedLevel := marketBucketLevelGlobal
	selectedStats := globalStats

	levels := []struct {
		Name       string
		MinSamples int
		Alpha      float64
	}{
		{Name: marketBucketLevelDemandOnly, MinSamples: 5, Alpha: 0.55},
		{Name: marketBucketLevelDemand, MinSamples: 5, Alpha: 0.60},
		{Name: marketBucketLevelDemandSize, MinSamples: 5, Alpha: 0.65},
		{Name: marketBucketLevelExact, MinSamples: 10, Alpha: 0.70},
	}
	for _, level := range levels {
		stats := summarizeReturns(marketBucketReturns(samples, candidate, level.Name))
		if stats.Count == 0 {
			continue
		}
		center := robustBucketCenter(candidate, stats)
		weight := math.Min(1, float64(stats.Count)/float64(level.MinSamples)) * level.Alpha
		predicted = predicted*(1-weight) + center*weight
		selectedLevel = level.Name
		selectedStats = stats
	}

	if marketState(candidate) == "cold" {
		if predicted > globalStats.Median {
			predicted = globalStats.Median + 0.90*(predicted-globalStats.Median)
		}
		if candidate.RecentIPOBreakRate >= 0.45 {
			predicted -= 0.04 * math.Min(1, candidate.RecentIPOBreakRate/0.60)
		}
	}
	if marketState(candidate) == "hot" && demandBucket(candidate.PublicSubscriptionMultiple) == "extreme" && predicted > globalStats.Median {
		predicted = globalStats.Median + 1.05*(predicted-globalStats.Median)
	}
	if selectedStats.Count < 3 {
		return modelPrediction{
			Model:                   modelMarketChallenge,
			Source:                  "heuristic_rule_baseline",
			PredictedReturn:         clipReturn(ruleBaseline),
			Fallback:                "heuristic_rule_baseline",
			BucketLevel:             "heuristic_rule_baseline",
			BucketSampleCount:       selectedStats.Count,
			BucketMeanReturn:        selectedStats.Mean,
			BucketMedianReturn:      selectedStats.Median,
			BucketTrimmedMeanReturn: selectedStats.TrimmedMean,
		}
	}
	return modelPrediction{
		Model:                   modelMarketChallenge,
		Source:                  "market_bucket_challenger",
		PredictedReturn:         clipReturn(predicted),
		Shrink:                  math.Min(1, float64(selectedStats.Count)/10),
		BucketLevel:             selectedLevel,
		BucketSampleCount:       selectedStats.Count,
		BucketMeanReturn:        selectedStats.Mean,
		BucketMedianReturn:      selectedStats.Median,
		BucketTrimmedMeanReturn: selectedStats.TrimmedMean,
	}
}

func marketBucketReturns(samples []hkipo.CalibrationSample, candidate hkipo.CandidateSnapshot, level string) []float64 {
	out := make([]float64, 0, len(samples))
	for _, sample := range samples {
		if matchMarketBucketLevel(sample.Candidate, candidate, level) {
			out = append(out, sample.Day1ReturnPct)
		}
	}
	return out
}

func marketRegimePriorV2Returns(samples []hkipo.CalibrationSample, candidate hkipo.CandidateSnapshot, thresholds demandBucketThresholds, level string) []float64 {
	out := make([]float64, 0, len(samples))
	for _, sample := range samples {
		if matchMarketRegimePriorV2Level(sample.Candidate, candidate, thresholds, level) {
			out = append(out, sample.Day1ReturnPct)
		}
	}
	return out
}

func matchMarketRegimePriorV2Level(sample, target hkipo.CandidateSnapshot, thresholds demandBucketThresholds, level string) bool {
	switch level {
	case marketPriorV2LevelExact:
		return marketRegimePriorV2ExactKey(sample, thresholds) == marketRegimePriorV2ExactKey(target, thresholds)
	case marketPriorV2LevelStateSize:
		return marketRegimePriorV2StateSizeKey(sample, thresholds) == marketRegimePriorV2StateSizeKey(target, thresholds)
	case marketPriorV2LevelState:
		return marketRegimePriorV2StateDemandKey(sample, thresholds) == marketRegimePriorV2StateDemandKey(target, thresholds)
	case marketPriorV2LevelDemandOnly:
		return rollingDemandBucket(sample.PublicSubscriptionMultiple, thresholds) == rollingDemandBucket(target.PublicSubscriptionMultiple, thresholds)
	default:
		return false
	}
}

func matchMarketBucketLevel(sample, target hkipo.CandidateSnapshot, level string) bool {
	switch level {
	case marketBucketLevelBaselineExact:
		return marketBucketBaseKey(sample) == marketBucketBaseKey(target)
	case marketBucketLevelExact:
		return marketBucketExactKey(sample) == marketBucketExactKey(target)
	case marketBucketLevelDemandSize:
		return marketBucketDemandSizeKey(sample) == marketBucketDemandSizeKey(target)
	case marketBucketLevelDemand:
		return marketBucketDemandKey(sample) == marketBucketDemandKey(target)
	case marketBucketLevelDemandOnly:
		return demandBucket(sample.PublicSubscriptionMultiple) == demandBucket(target.PublicSubscriptionMultiple)
	default:
		return false
	}
}

func marketBucketBaseKey(candidate hkipo.CandidateSnapshot) string {
	return demandBucket(candidate.PublicSubscriptionMultiple) + ":" + marketState(candidate)
}

func marketRegimePriorV2ExactKey(candidate hkipo.CandidateSnapshot, thresholds demandBucketThresholds) string {
	return strings.Join([]string{
		marketState(candidate),
		rollingDemandBucket(candidate.PublicSubscriptionMultiple, thresholds),
		rollingDemandBucket(candidate.MarginSubscriptionMultiple, thresholds),
		offerSizeBucket(candidate.OfferSizeHKD),
		ipoMarketPhase(candidate),
		mechanismBucket(candidate),
	}, ":")
}

func marketRegimePriorV2StateSizeKey(candidate hkipo.CandidateSnapshot, thresholds demandBucketThresholds) string {
	return strings.Join([]string{
		marketState(candidate),
		rollingDemandBucket(candidate.PublicSubscriptionMultiple, thresholds),
		offerSizeBucket(candidate.OfferSizeHKD),
		mechanismBucket(candidate),
	}, ":")
}

func marketRegimePriorV2StateDemandKey(candidate hkipo.CandidateSnapshot, thresholds demandBucketThresholds) string {
	return strings.Join([]string{
		marketState(candidate),
		rollingDemandBucket(candidate.PublicSubscriptionMultiple, thresholds),
	}, ":")
}

func marketBucketExactKey(candidate hkipo.CandidateSnapshot) string {
	return strings.Join([]string{
		marketState(candidate),
		demandBucket(candidate.PublicSubscriptionMultiple),
		demandBucket(candidate.MarginSubscriptionMultiple),
		offerSizeBucket(candidate.OfferSizeHKD),
		listingQuarterRegime(candidate.AllocationCalibrationListingDate),
		mechanismBucket(candidate),
	}, ":")
}

func marketBucketDemandSizeKey(candidate hkipo.CandidateSnapshot) string {
	return strings.Join([]string{
		marketState(candidate),
		demandBucket(candidate.PublicSubscriptionMultiple),
		offerSizeBucket(candidate.OfferSizeHKD),
		mechanismBucket(candidate),
	}, ":")
}

func marketBucketDemandKey(candidate hkipo.CandidateSnapshot) string {
	return strings.Join([]string{
		marketState(candidate),
		demandBucket(candidate.PublicSubscriptionMultiple),
	}, ":")
}

func offerSizeBucket(offerSizeHKD float64) string {
	switch {
	case offerSizeHKD >= 5_000_000_000:
		return "large"
	case offerSizeHKD >= 500_000_000:
		return "medium"
	default:
		return "small"
	}
}

func listingQuarterRegime(t time.Time) string {
	if t.IsZero() {
		return "unknown"
	}
	month := int(t.Month())
	quarter := (month-1)/3 + 1
	return fmt.Sprintf("%04dQ%d", t.Year(), quarter)
}

func mechanismBucket(candidate hkipo.CandidateSnapshot) string {
	if candidate.IsSpecialist18C {
		return "specialist_18c"
	}
	switch strings.ToLower(strings.TrimSpace(candidate.AllocationMechanism)) {
	case "mechanism_b":
		return "mechanism_b"
	case "mechanism_a":
		return "mechanism_a"
	default:
		return "unknown"
	}
}

func sampleReturns(samples []hkipo.CalibrationSample) []float64 {
	out := make([]float64, 0, len(samples))
	for _, sample := range samples {
		out = append(out, sample.Day1ReturnPct)
	}
	return out
}

func summarizeReturns(values []float64) marketBucketStats {
	if len(values) == 0 {
		return marketBucketStats{}
	}
	sorted := append([]float64(nil), values...)
	sort.Float64s(sorted)
	sum := 0.0
	positiveCount := 0
	lossCount := 0
	for _, value := range sorted {
		sum += value
		if value >= 0 {
			positiveCount++
		} else {
			lossCount++
		}
	}
	topStart := int(math.Floor(float64(len(sorted)) * 0.80))
	if topStart >= len(sorted) {
		topStart = len(sorted) - 1
	}
	topSum := 0.0
	for _, value := range sorted[topStart:] {
		topSum += value
	}
	return marketBucketStats{
		Count:        len(sorted),
		Mean:         sum / float64(len(sorted)),
		Median:       quantile(sorted, 0.50),
		TrimmedMean:  trimmedMean(sorted, 0.10),
		PositiveRate: float64(positiveCount) / float64(len(sorted)),
		LossRate:     float64(lossCount) / float64(len(sorted)),
		TopTailMean:  topSum / float64(len(sorted)-topStart),
	}
}

func trimmedMean(sorted []float64, trimPct float64) float64 {
	if len(sorted) == 0 {
		return 0
	}
	trim := int(math.Floor(float64(len(sorted)) * trimPct))
	if trim*2 >= len(sorted) {
		trim = 0
	}
	values := sorted[trim : len(sorted)-trim]
	sum := 0.0
	for _, value := range values {
		sum += value
	}
	return sum / float64(len(values))
}

func robustBucketCenter(candidate hkipo.CandidateSnapshot, stats marketBucketStats) float64 {
	demand := demandBucket(candidate.PublicSubscriptionMultiple)
	state := marketState(candidate)
	switch {
	case state == "hot" && (demand == "high" || demand == "extreme"):
		return 0.35*stats.Median + 0.65*stats.TrimmedMean
	case state == "cold":
		return 0.75*stats.Median + 0.25*stats.TrimmedMean
	default:
		return 0.55*stats.Median + 0.45*stats.TrimmedMean
	}
}

func buildMarketBucketLevelStats(samples []hkipo.CalibrationSample) []marketBucketLevelStat {
	byLevel := map[string][]float64{}
	for _, sample := range samples {
		key := marketBucketExactKey(sample.Candidate)
		byLevel[key] = append(byLevel[key], sample.Day1ReturnPct)
	}
	levels := make([]marketBucketLevelStat, 0, len(byLevel))
	for level, values := range byLevel {
		stats := summarizeReturns(values)
		levels = append(levels, marketBucketLevelStat{
			Level:             level,
			SampleCount:       stats.Count,
			ReturnMean:        stats.Mean,
			ReturnMedian:      stats.Median,
			ReturnTrimmedMean: stats.TrimmedMean,
			PositiveRate:      stats.PositiveRate,
			LossRate:          stats.LossRate,
			TopTailMean:       stats.TopTailMean,
		})
	}
	sort.SliceStable(levels, func(i, j int) bool {
		if levels[i].SampleCount == levels[j].SampleCount {
			return levels[i].Level < levels[j].Level
		}
		return levels[i].SampleCount > levels[j].SampleCount
	})
	return levels
}

func allocationExposureHKD(candidate hkipo.CandidateSnapshot) float64 {
	applicationAmount := candidate.OfferPriceHKD * float64(candidate.BoardLotSize)
	if applicationAmount <= 0 {
		return 0
	}
	allocation := hkipo.EstimateAllocationForCandidate(candidate, applicationAmount)
	return allocation.ExpectedAllocatedAmountHKD
}

func makeModelRow(decisionMS, listingMS int64, stockCode string, predictedReturn, actualReturn, exposure, fixedFee, tradingFee float64) modelRow {
	predEV := exposure * predictedReturn
	actualEV := exposure * actualReturn
	return makeModelRowWithPredictedEV(decisionMS, listingMS, stockCode, predictedReturn, actualReturn, predEV, actualEV, fixedFee, tradingFee)
}

func makeModelRowWithPredictedEV(decisionMS, listingMS int64, stockCode string, predictedReturn, actualReturn, predictedEV, actualEV, fixedFee, tradingFee float64) modelRow {
	predNet := predictedEV - fixedFee - tradingFee
	actualNet := actualEV - fixedFee - tradingFee
	return modelRow{
		DecisionMS:       decisionMS,
		ListingMS:        listingMS,
		StockCode:        stockCode,
		PredictedReturn:  predictedReturn,
		ActualReturn:     actualReturn,
		PredictedEVHKD:   predictedEV,
		ActualEVHKD:      actualEV,
		PredictedNetHKD:  predNet,
		ActualNetHKD:     actualNet,
		ProfitableActual: actualEV > 0,
		LossActual:       actualEV < 0,
	}
}

func updateAggregateMeta(agg *modelAggregate, prediction modelPrediction) {
	switch prediction.Model {
	case modelChallenger:
		if prediction.Fallback == "" {
			agg.ActiveCount++
			agg.AvgNeighbors += float64(prediction.Neighbors)
			agg.AvgShrink += prediction.Shrink
		} else {
			agg.FallbackCount++
			agg.FallbackReasons[prediction.Fallback]++
		}
		return
	case modelMarket, modelMarketPriorV2, modelMarketChallenge, modelAlphaOverlay, modelBatchRank, modelBreakTail, modelCombo, modelR39, modelR31, modelR29, modelR40, modelR41:
		if prediction.BucketLevel != "" {
			agg.LevelCounts[prediction.BucketLevel]++
		}
		if prediction.Fallback == "" {
			agg.ActiveCount++
			agg.AvgShrink += prediction.Shrink
			agg.PeerCountSum += float64(prediction.PeerCount)
			if prediction.AlphaClipped {
				agg.ClipCount++
			}
			if prediction.AlphaAdjustment > 0 {
				agg.PositiveCount++
			}
			if prediction.AlphaAdjustment < 0 {
				agg.NegativeCount++
			}
			agg.BreakRiskSum += prediction.BreakRiskScore
			agg.TailUpsideSum += prediction.TailUpsideScore
			return
		}
		agg.FallbackCount++
		agg.FallbackReasons[prediction.Fallback]++
		return
	case modelCurrent:
		if prediction.Fallback != "" {
			agg.FallbackCount++
			agg.FallbackReasons[prediction.Fallback]++
		}
	}
}

func computeMetrics(agg *modelAggregate) returnModelMetrics {
	rows := agg.Rows
	if len(rows) == 0 {
		return returnModelMetrics{}
	}
	actuals := make([]float64, len(rows))
	for i, row := range rows {
		actuals[i] = row.ActualReturn
	}
	tailThreshold := quantile(actuals, 0.10)
	topThreshold := quantile(actuals, 0.90)

	var absSum, sqSum, predSum, actSum float64
	var directionOK, predPos, truePos, predNeg, trueNeg int
	var tailCount, tailCaptured, topCount int
	var topAbsSum float64
	var topDecilePredictedCount, topDecileActualCount int
	var evErrSum, netErrSum float64
	var profitableCount, profitableRecall int
	var lossCount, lossAvoid int
	for _, row := range rows {
		err := row.PredictedReturn - row.ActualReturn
		absSum += math.Abs(err)
		sqSum += err * err
		predSum += row.PredictedReturn
		actSum += row.ActualReturn
		evErrSum += math.Abs(row.PredictedEVHKD - row.ActualEVHKD)
		netErrSum += math.Abs(row.PredictedNetHKD - row.ActualNetHKD)
		if (row.PredictedReturn >= 0) == (row.ActualReturn >= 0) {
			directionOK++
		}
		if row.PredictedReturn >= 0 {
			predPos++
			if row.ActualReturn >= 0 {
				truePos++
			}
		}
		if row.PredictedReturn < 0 {
			predNeg++
			if row.ActualReturn < 0 {
				trueNeg++
			}
		}
		if row.ActualReturn <= tailThreshold {
			tailCount++
			if row.PredictedReturn < 0 {
				tailCaptured++
			}
		}
		if row.ActualReturn >= topThreshold {
			topCount++
			topAbsSum += math.Abs(err)
			topDecileActualCount++
			if row.PredictedReturn >= topThreshold {
				topDecilePredictedCount++
			}
		}
		if row.ProfitableActual {
			profitableCount++
			if row.PredictedEVHKD > 0 {
				profitableRecall++
			}
		}
		if row.LossActual {
			lossCount++
			if row.PredictedEVHKD <= 0 {
				lossAvoid++
			}
		}
	}

	return returnModelMetrics{
		Count:                           len(rows),
		ReturnMAE:                       absSum / float64(len(rows)),
		ReturnRMSE:                      math.Sqrt(sqSum / float64(len(rows))),
		DirectionAccuracy:               float64(directionOK) / float64(len(rows)),
		PositivePrecision:               safeRatio(float64(truePos), float64(predPos)),
		NegativePrecision:               safeRatio(float64(trueNeg), float64(predNeg)),
		TailLossCapture:                 safeRatio(float64(tailCaptured), float64(tailCount)),
		TopQuantileReturnError:          safeRatio(topAbsSum, float64(topCount)),
		EVRankCorrelation:               averageSpearman(agg.Batches),
		PredictedEVErrorHKD:             evErrSum / float64(len(rows)),
		ExpectedNetProfitErrorHKD:       netErrSum / float64(len(rows)),
		TopKEVHitRate:                   averageTopKHitRate(agg.Batches),
		ProfitableIPORecall:             safeRatio(float64(profitableRecall), float64(profitableCount)),
		LossIPOAvoidanceRate:            safeRatio(float64(lossAvoid), float64(lossCount)),
		SameBatchBestPickRate:           averageSameBatchBestPickRate(agg.Batches),
		SameBatchLossAvoidance:          averageSameBatchLossAvoidance(agg.Batches),
		PairwiseAccuracy:                averagePairwiseAccuracy(agg.Batches),
		PortfolioExpectedNetProfitError: averagePortfolioNetError(agg.Batches),
		TopDecileCapture:                safeRatio(float64(topDecilePredictedCount), float64(topDecileActualCount)),
		BreakRecall:                     safeRatio(float64(lossAvoid), float64(lossCount)),
		MeanPredictedReturn:             predSum / float64(len(rows)),
		MeanActualReturn:                actSum / float64(len(rows)),
		ActiveCount:                     agg.ActiveCount,
		FallbackCount:                   agg.FallbackCount,
		AvgNeighbors:                    safeRatio(agg.AvgNeighbors, float64(maxInt(1, agg.ActiveCount))),
		AvgShrink:                       safeRatio(agg.AvgShrink, float64(maxInt(1, agg.ActiveCount))),
		AvgPeerCount:                    safeRatio(agg.PeerCountSum, float64(maxInt(1, agg.ActiveCount))),
		ClipCount:                       agg.ClipCount,
		ClipPct:                         safeRatio(float64(agg.ClipCount), float64(len(rows))),
		PositiveAdjustmentCount:         agg.PositiveCount,
		NegativeAdjustmentCount:         agg.NegativeCount,
		BreakRiskScoreAvg:               safeRatio(agg.BreakRiskSum, float64(maxInt(1, agg.ActiveCount))),
		TailUpsideScoreAvg:              safeRatio(agg.TailUpsideSum, float64(maxInt(1, agg.ActiveCount))),
		FallbackReasons:                 agg.FallbackReasons,
	}
}

func marketBucketPromotionDecision(current, baseline, challenger returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if improvementPct(current.ReturnMAE, challenger.ReturnMAE) < 5 {
		reasons = append(reasons, "mae_not_5pct_better_than_current")
	}
	if challenger.DirectionAccuracy+0.02 < current.DirectionAccuracy {
		reasons = append(reasons, "direction_accuracy_more_than_2ppt_below_current")
	}
	if improvementPctSafe(current.EVRankCorrelation, challenger.EVRankCorrelation) < 20 {
		reasons = append(reasons, "ev_rank_correlation_lift_below_20pct")
	}
	if challenger.TopKEVHitRate < current.TopKEVHitRate {
		reasons = append(reasons, "top_k_ev_hit_rate_below_current")
	}
	if challenger.LossIPOAvoidanceRate < current.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_ipo_avoidance_rate_below_current")
	}
	if challenger.ReturnMAE >= baseline.ReturnMAE {
		reasons = append(reasons, "market_bucket_challenger_not_better_than_baseline")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, fmt.Sprintf(
		"mae_vs_current=%.2f%% ev_rank_lift=%.2f%% top_k_lift=%.2f%% loss_avoidance_lift=%.2f%%",
		improvementPct(current.ReturnMAE, challenger.ReturnMAE),
		improvementPctSafe(current.EVRankCorrelation, challenger.EVRankCorrelation),
		improvementPctSafe(current.TopKEVHitRate, challenger.TopKEVHitRate),
		improvementPctSafe(current.LossIPOAvoidanceRate, challenger.LossIPOAvoidanceRate),
	)
}

func marketRegimePriorV2Guard(baseline, priorV2 returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if priorV2.TopKEVHitRate+1e-9 < baseline.TopKEVHitRate {
		reasons = append(reasons, "top_k_ev_hit_rate_below_market_bucket_baseline")
	}
	if priorV2.EVRankCorrelation+1e-9 < baseline.EVRankCorrelation {
		reasons = append(reasons, "ev_rank_correlation_below_market_bucket_baseline")
	}
	if priorV2.LossIPOAvoidanceRate+1e-9 < baseline.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_ipo_avoidance_rate_below_market_bucket_baseline")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, fmt.Sprintf(
		"prior_v2_guard_pass top_k_delta=%.4f ev_rank_delta=%.4f loss_avoid_delta=%.4f",
		priorV2.TopKEVHitRate-baseline.TopKEVHitRate,
		priorV2.EVRankCorrelation-baseline.EVRankCorrelation,
		priorV2.LossIPOAvoidanceRate-baseline.LossIPOAvoidanceRate,
	)
}

func alphaOverlayGuard(prior, alpha returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if alpha.TopKEVHitRate+1e-9 < prior.TopKEVHitRate {
		reasons = append(reasons, "top_k_below_prior")
	}
	if alpha.EVRankCorrelation+1e-9 < prior.EVRankCorrelation {
		reasons = append(reasons, "ev_rank_below_prior")
	}
	if alpha.LossIPOAvoidanceRate+1e-9 < prior.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_avoidance_below_prior")
	}
	if alpha.ReturnMAE > prior.ReturnMAE*1.02 {
		reasons = append(reasons, "mae_worse_than_prior_by_more_than_2pct")
	}
	if alpha.DirectionAccuracy+0.02 < prior.DirectionAccuracy {
		reasons = append(reasons, "direction_more_than_2ppt_below_prior")
	}
	if safeRatio(float64(alpha.ActiveCount), float64(maxInt(1, alpha.Count))) < 0.20 {
		reasons = append(reasons, "alpha_active_rows_below_20pct")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "alpha_overlay_guard_pass"
}

func batchRankGuard(prior, batchRank returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if batchRank.SameBatchBestPickRate <= prior.SameBatchBestPickRate {
		reasons = append(reasons, "same_batch_best_pick_not_better_than_prior")
	}
	if improvementPctSafe(prior.TopKEVHitRate, batchRank.TopKEVHitRate) < 5 {
		reasons = append(reasons, "top_k_lift_below_5pct")
	}
	if batchRank.LossIPOAvoidanceRate+1e-9 < prior.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_avoidance_below_prior")
	}
	if batchRank.EVRankCorrelation+1e-9 < prior.EVRankCorrelation {
		reasons = append(reasons, "ev_rank_below_prior")
	}
	if batchRank.ReturnMAE > prior.ReturnMAE*1.02 {
		reasons = append(reasons, "mae_worse_than_prior_by_more_than_2pct")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "batch_rank_guard_pass"
}

func breakTailGuard(prior, breakTail returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if breakTail.LossIPOAvoidanceRate <= prior.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_avoidance_not_improved")
	}
	if breakTail.TopKEVHitRate+1e-9 < prior.TopKEVHitRate {
		reasons = append(reasons, "top_k_below_prior")
	}
	if breakTail.TopDecileCapture+1e-9 < prior.TopDecileCapture {
		reasons = append(reasons, "top_decile_capture_below_prior")
	}
	if breakTail.ReturnMAE > prior.ReturnMAE*1.02 {
		reasons = append(reasons, "mae_worse_than_prior_by_more_than_2pct")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "break_tail_guard_pass"
}

func comboPromotionGuard(current, prior, combo returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if improvementPctSafe(current.TopKEVHitRate, combo.TopKEVHitRate) < 5 {
		reasons = append(reasons, "combo_top_k_lift_vs_current_below_5pct")
	}
	if combo.TopKEVHitRate+1e-9 < prior.TopKEVHitRate {
		reasons = append(reasons, "combo_top_k_below_prior")
	}
	if improvementPctSafe(current.EVRankCorrelation, combo.EVRankCorrelation) < 20 {
		reasons = append(reasons, "combo_ev_rank_lift_vs_current_below_20pct")
	}
	if combo.EVRankCorrelation+1e-9 < prior.EVRankCorrelation {
		reasons = append(reasons, "combo_ev_rank_below_prior")
	}
	if combo.LossIPOAvoidanceRate+1e-9 < prior.LossIPOAvoidanceRate {
		reasons = append(reasons, "combo_loss_avoidance_below_prior")
	}
	if combo.DirectionAccuracy+0.02 < current.DirectionAccuracy {
		reasons = append(reasons, "combo_direction_more_than_2ppt_below_current")
	}
	if combo.ExpectedNetProfitErrorHKD > current.ExpectedNetProfitErrorHKD {
		reasons = append(reasons, "combo_net_profit_error_not_improved_vs_current")
	}
	if combo.ExpectedNetProfitErrorHKD > prior.ExpectedNetProfitErrorHKD {
		reasons = append(reasons, "combo_net_profit_error_worse_than_prior")
	}
	if combo.ReturnMAE > prior.ReturnMAE*1.02 {
		reasons = append(reasons, "combo_mae_worse_than_prior_by_more_than_2pct")
	}
	if !businessMetricLift(prior, combo) {
		reasons = append(reasons, "combo_no_core_business_metric_lift_vs_prior")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "combo_promotion_guard_pass"
}

func boolReason(pass bool, reason string) string {
	if pass {
		return "pass:" + reason
	}
	return "fail:" + reason
}

func comboModules(alphaPass, batchPass, breakTailPass bool) ([]string, []string) {
	enabled := []string{"market_regime_prior_v2"}
	disabled := make([]string, 0)
	if alphaPass {
		enabled = append(enabled, "alpha_overlay")
	} else {
		disabled = append(disabled, "alpha_overlay")
	}
	if batchPass {
		enabled = append(enabled, "batch_rank")
	} else {
		disabled = append(disabled, "batch_rank")
	}
	if breakTailPass {
		enabled = append(enabled, "break_tail")
	} else {
		disabled = append(disabled, "break_tail")
	}
	return enabled, disabled
}

func recommendedNextAction(comboPass, priorPass, alphaPass, batchPass, breakTailPass bool, prior, alpha, batchRank, breakTail returnModelMetrics) string {
	switch {
	case comboPass:
		return "promote_combo_to_production_candidate"
	case alphaPass && businessMetricLift(prior, alpha):
		return "promote_alpha_only_candidate"
	case batchPass && businessMetricLift(prior, batchRank):
		return "use_batch_rank_for_ev_sorting_only"
	case breakTailPass && businessMetricLift(prior, breakTail):
		return "use_break_tail_as_guard_only"
	case priorPass:
		return "keep_market_regime_prior_v2_as_candidate"
	case alpha.TopKEVHitRate < prior.TopKEVHitRate && batchRank.TopKEVHitRate < prior.TopKEVHitRate && breakTail.TopKEVHitRate < prior.TopKEVHitRate:
		return "keep_prior_and_stop_complexification"
	default:
		return "fix_prior_regression"
	}
}

func businessMetricLift(base, candidate returnModelMetrics) bool {
	const eps = 1e-9
	return candidate.TopKEVHitRate > base.TopKEVHitRate+eps ||
		candidate.EVRankCorrelation > base.EVRankCorrelation+eps ||
		candidate.LossIPOAvoidanceRate > base.LossIPOAvoidanceRate+eps ||
		candidate.SameBatchBestPickRate > base.SameBatchBestPickRate+eps
}

func selectedComboMetrics(rawCombo, prior, alpha, batchRank, breakTail returnModelMetrics, alphaPass, batchPass, breakTailPass bool) returnModelMetrics {
	if alphaPass && breakTailPass {
		return rawCombo
	}
	if alphaPass {
		return alpha
	}
	if breakTailPass {
		return breakTail
	}
	if batchPass {
		return batchRank
	}
	return prior
}

func selectProductionReturnModel(current, prior, alpha, batchRank, breakTail, combo returnModelMetrics, comboPass, alphaPass, batchPass, breakTailPass bool) (string, string, string, returnModelMetrics) {
	_ = current
	if comboPass {
		return "market_regime_alpha_rank_tail_production", "", "", combo
	}
	if alphaPass && businessMetricLift(prior, alpha) && alpha.ExpectedNetProfitErrorHKD <= prior.ExpectedNetProfitErrorHKD {
		return "market_regime_prior_v2_plus_alpha", "", "", alpha
	}
	if batchPass && businessMetricLift(prior, batchRank) {
		return "market_regime_prior_v2_production", "batch_rank_alpha", "", prior
	}
	if breakTailPass && businessMetricLift(prior, breakTail) {
		return "market_regime_prior_v2_production", "", "break_tail_alpha", prior
	}
	return "market_regime_prior_v2_production", "", "", prior
}

func productionGuard(current, prior, selected returnModelMetrics, leakageGuardPass bool) (bool, string) {
	reasons := make([]string, 0)
	if !leakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if selected.TopKEVHitRate+1e-9 < prior.TopKEVHitRate {
		reasons = append(reasons, "selected_top_k_below_prior")
	}
	if selected.EVRankCorrelation+1e-9 < prior.EVRankCorrelation {
		reasons = append(reasons, "selected_ev_rank_below_prior")
	}
	if selected.LossIPOAvoidanceRate+1e-9 < prior.LossIPOAvoidanceRate {
		reasons = append(reasons, "selected_loss_avoidance_below_prior")
	}
	if selected.ExpectedNetProfitErrorHKD > prior.ExpectedNetProfitErrorHKD {
		reasons = append(reasons, "selected_net_profit_error_worse_than_prior")
	}
	if selected.ReturnMAE > prior.ReturnMAE*1.02 {
		reasons = append(reasons, "selected_mae_worse_than_prior_by_more_than_2pct")
	}
	if selected.DirectionAccuracy+0.02 < current.DirectionAccuracy {
		reasons = append(reasons, "selected_direction_more_than_2ppt_below_current")
	}
	if improvementPctSafe(current.TopKEVHitRate, selected.TopKEVHitRate) < 5 {
		reasons = append(reasons, "selected_top_k_lift_vs_current_below_5pct")
	}
	if improvementPctSafe(current.EVRankCorrelation, selected.EVRankCorrelation) < 20 {
		reasons = append(reasons, "selected_ev_rank_lift_vs_current_below_20pct")
	}
	if selected.LossIPOAvoidanceRate <= current.LossIPOAvoidanceRate {
		reasons = append(reasons, "selected_loss_avoidance_not_better_than_current")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "production_guard_pass"
}

func metricDeltaMap(base, selected returnModelMetrics) map[string]float64 {
	return map[string]float64{
		"mae_delta":                       selected.ReturnMAE - base.ReturnMAE,
		"ev_rank_delta":                   selected.EVRankCorrelation - base.EVRankCorrelation,
		"top_k_delta":                     selected.TopKEVHitRate - base.TopKEVHitRate,
		"loss_avoidance_delta":            selected.LossIPOAvoidanceRate - base.LossIPOAvoidanceRate,
		"expected_net_profit_error_delta": selected.ExpectedNetProfitErrorHKD - base.ExpectedNetProfitErrorHKD,
	}
}

func productionEnabledModules(returnModel, rankModel, guardModel string) []string {
	enabled := []string{returnModel}
	if rankModel != "" {
		enabled = append(enabled, rankModel)
	}
	if guardModel != "" {
		enabled = append(enabled, guardModel)
	}
	return enabled
}

func productionDisabledModules(returnModel, rankModel, guardModel string) []string {
	_ = returnModel
	disabled := make([]string, 0)
	if !strings.Contains(returnModel, "alpha") {
		disabled = append(disabled, "alpha_overlay")
	}
	if rankModel == "" {
		disabled = append(disabled, "batch_rank")
	}
	if guardModel == "" {
		disabled = append(disabled, "break_tail")
	}
	return disabled
}

func alphaSearchSummary(alphaPass, batchPass, breakTailPass, comboPass bool) string {
	parts := []string{
		fmt.Sprintf("alpha_overlay_pass=%t", alphaPass),
		fmt.Sprintf("batch_rank_pass=%t", batchPass),
		fmt.Sprintf("break_tail_pass=%t", breakTailPass),
		fmt.Sprintf("combo_pass=%t", comboPass),
	}
	return strings.Join(parts, ";")
}

func alphaCandidateResults(moduleGuards map[string]string) map[string]string {
	return map[string]string{
		"alpha_overlay": moduleGuards["alpha_overlay"],
		"batch_rank":    moduleGuards["batch_rank"],
		"break_tail":    moduleGuards["break_tail"],
		"combo":         moduleGuards["combo"],
	}
}

func recommendedNextActionForProduction(returnModel, rankModel, guardModel string, productionGuardPass bool) string {
	if !productionGuardPass {
		return "block_return_production_change"
	}
	switch {
	case returnModel == "market_regime_alpha_rank_tail_production":
		return "use_combo_production"
	case returnModel == "market_regime_prior_v2_plus_alpha":
		return "use_prior_plus_alpha_production"
	case rankModel != "":
		return "use_prior_return_with_batch_rank_score"
	case guardModel != "":
		return "use_prior_return_with_break_tail_guard"
	default:
		return "use_market_regime_prior_v2_production_and_continue_alpha_search"
	}
}

func recommendedNextActionForChampion(baseAction string, championReady bool) string {
	if championReady {
		return "monitor_market_regime_alpha_return_live"
	}
	if baseAction == "block_return_production_change" {
		return baseAction
	}
	return "write_or_select_market_regime_alpha_champion_params"
}

func returnProductionActivationReason(productionGuardPass bool, selectedReturnModel string) string {
	if !productionGuardPass {
		return "production_guard_failed"
	}
	switch selectedReturnModel {
	case "market_regime_alpha_rank_tail_production":
		return "market_regime_alpha_return_kind_enabled_with_combo_modules"
	case "market_regime_prior_v2_plus_alpha":
		return "market_regime_alpha_return_kind_enabled_with_alpha_overlay"
	case "market_regime_prior_v2_production":
		return "market_regime_alpha_return_kind_enabled_with_prior_v2_and_disabled_alpha_modules"
	default:
		return "market_regime_alpha_return_kind_enabled_with_guarded_fallback"
	}
}

func averageTopKHitRate(batches []modelBatch) float64 {
	var sum float64
	var count int
	for _, batch := range batches {
		n := len(batch.StockCodes)
		if n < 2 {
			continue
		}
		k := int(math.Ceil(float64(n) * 0.30))
		if k < 1 {
			k = 1
		}
		predTop := topKIndexes(batch.PredictedEVs, k)
		actTop := topKIndexes(batch.ActualEVs, k)
		hit := 0
		for index := range predTop {
			if actTop[index] {
				hit++
			}
		}
		sum += float64(hit) / float64(k)
		count++
	}
	return safeRatio(sum, float64(count))
}

func averageSameBatchBestPickRate(batches []modelBatch) float64 {
	var hits, count int
	for _, batch := range batches {
		if len(batch.StockCodes) < 2 {
			continue
		}
		predTop := topKIndexes(batch.PredictedEVs, 1)
		actTop := topKIndexes(batch.ActualEVs, 1)
		for index := range predTop {
			if actTop[index] {
				hits++
			}
			break
		}
		count++
	}
	return safeRatio(float64(hits), float64(count))
}

func averageSameBatchLossAvoidance(batches []modelBatch) float64 {
	var sum float64
	var count int
	for _, batch := range batches {
		n := len(batch.StockCodes)
		if n < 2 {
			continue
		}
		k := int(math.Ceil(float64(n) * 0.30))
		if k < 1 {
			k = 1
		}
		predTop := topKIndexes(batch.PredictedEVs, k)
		nonLoss := 0
		for index := range predTop {
			if batch.ActualEVs[index] >= 0 {
				nonLoss++
			}
		}
		sum += float64(nonLoss) / float64(k)
		count++
	}
	return safeRatio(sum, float64(count))
}

func averagePairwiseAccuracy(batches []modelBatch) float64 {
	var correct, total int
	for _, batch := range batches {
		n := len(batch.StockCodes)
		for i := 0; i < n; i++ {
			for j := i + 1; j < n; j++ {
				actualDelta := batch.ActualEVs[i] - batch.ActualEVs[j]
				predDelta := batch.PredictedEVs[i] - batch.PredictedEVs[j]
				if actualDelta == 0 || predDelta == 0 {
					continue
				}
				total++
				if (actualDelta > 0) == (predDelta > 0) {
					correct++
				}
			}
		}
	}
	return safeRatio(float64(correct), float64(total))
}

func averagePortfolioNetError(batches []modelBatch) float64 {
	var sum float64
	var count int
	for _, batch := range batches {
		n := len(batch.StockCodes)
		if n == 0 {
			continue
		}
		k := int(math.Ceil(float64(n) * 0.30))
		if k < 1 {
			k = 1
		}
		predTop := topKIndexes(batch.PredictedEVs, k)
		var predicted, actual float64
		for index := range predTop {
			predicted += batch.PredictedEVs[index]
			actual += batch.ActualEVs[index]
		}
		sum += math.Abs(predicted - actual)
		count++
	}
	return safeRatio(sum, float64(count))
}

func averageSpearman(batches []modelBatch) float64 {
	var sum float64
	var count int
	for _, batch := range batches {
		if len(batch.StockCodes) < 2 {
			continue
		}
		sum += spearman(batch.PredictedEVs, batch.ActualEVs)
		count++
	}
	return safeRatio(sum, float64(count))
}

func topKIndexes(values []float64, k int) map[int]bool {
	indexes := make([]int, len(values))
	for i := range values {
		indexes[i] = i
	}
	sort.SliceStable(indexes, func(i, j int) bool { return values[indexes[i]] > values[indexes[j]] })
	out := make(map[int]bool, k)
	for i := 0; i < len(indexes) && i < k; i++ {
		out[indexes[i]] = true
	}
	return out
}

func spearman(a, b []float64) float64 {
	if len(a) != len(b) || len(a) < 2 {
		return 0
	}
	ra := ranks(a)
	rb := ranks(b)
	var meanA, meanB float64
	for i := range ra {
		meanA += ra[i]
		meanB += rb[i]
	}
	meanA /= float64(len(ra))
	meanB /= float64(len(rb))
	var cov, varA, varB float64
	for i := range ra {
		da := ra[i] - meanA
		db := rb[i] - meanB
		cov += da * db
		varA += da * da
		varB += db * db
	}
	if varA == 0 || varB == 0 {
		return 0
	}
	return cov / math.Sqrt(varA*varB)
}

func ranks(values []float64) []float64 {
	type pair struct {
		index int
		value float64
	}
	pairs := make([]pair, len(values))
	for i, value := range values {
		pairs[i] = pair{index: i, value: value}
	}
	sort.SliceStable(pairs, func(i, j int) bool { return pairs[i].value < pairs[j].value })
	out := make([]float64, len(values))
	for rank, pair := range pairs {
		out[pair.index] = float64(rank + 1)
	}
	return out
}

func percentileRank(value float64, candidates []hkipo.CandidateSnapshot, valueFn func(hkipo.CandidateSnapshot) float64) float64 {
	if len(candidates) <= 1 {
		return 0.5
	}
	less := 0
	total := 0
	for _, candidate := range candidates {
		other := valueFn(candidate)
		if math.IsNaN(other) || math.IsInf(other, 0) {
			continue
		}
		total++
		if other < value {
			less++
		}
	}
	if total <= 1 {
		return 0.5
	}
	return float64(less) / float64(total-1)
}

func marketBucketKey(candidate hkipo.CandidateSnapshot) string {
	return demandBucket(candidate.PublicSubscriptionMultiple) + ":" + marketState(candidate)
}

func demandBucket(multiple float64) string {
	switch {
	case multiple >= 2800:
		return "extreme"
	case multiple >= 750:
		return "high"
	case multiple >= 140:
		return "mid"
	default:
		return "low"
	}
}

func rollingDemandBucketThresholds(samples []hkipo.CalibrationSample) demandBucketThresholds {
	values := make([]float64, 0, len(samples))
	for _, sample := range samples {
		if sample.Candidate.PublicSubscriptionMultiple > 0 {
			values = append(values, sample.Candidate.PublicSubscriptionMultiple)
		}
	}
	if len(values) < 20 {
		return demandBucketThresholds{Source: "fixed_threshold_fallback", P25: 140, P60: 750, P85: 2800}
	}
	sort.Float64s(values)
	return demandBucketThresholds{
		Source: "rolling_train_quantile",
		P25:    quantile(values, 0.25),
		P60:    quantile(values, 0.60),
		P85:    quantile(values, 0.85),
	}
}

func rollingDemandBucket(multiple float64, thresholds demandBucketThresholds) string {
	if multiple <= 0 {
		return "unknown"
	}
	switch {
	case multiple > thresholds.P85:
		return "extreme"
	case multiple > thresholds.P60:
		return "high"
	case multiple > thresholds.P25:
		return "mid"
	default:
		return "low"
	}
}

func marketState(candidate hkipo.CandidateSnapshot) string {
	if candidate.RecentIPOAvgReturn >= 0.20 || candidate.RecentIPOMomentum >= 0.10 {
		return "hot"
	}
	if candidate.RecentIPOAvgReturn <= -0.05 || candidate.RecentIPOBreakRate >= 0.45 || candidate.RecentIPOMomentum <= -0.05 {
		return "cold"
	}
	return "neutral"
}

func ipoMarketPhase(candidate hkipo.CandidateSnapshot) string {
	state := marketState(candidate)
	switch {
	case state == "hot" && candidate.RecentIPOAvgReturn >= 0.35:
		return "hot_top_tail"
	case state == "cold" && candidate.RecentIPOBreakRate >= 0.45:
		return "cold_break_cluster"
	default:
		return state
	}
}

func marketRegimePriorV2Center(candidate hkipo.CandidateSnapshot, stats marketBucketStats) float64 {
	center := robustBucketCenter(candidate, stats)
	state := marketState(candidate)
	switch {
	case state == "cold":
		center -= 0.04 * stats.LossRate
	case state == "hot" && stats.TopTailMean > center:
		center = 0.90*center + 0.10*stats.TopTailMean
	}
	return center
}

func eventAsOfMS(event returnEvent) int64 {
	if event.ListingMS > 0 {
		return event.ListingMS
	}
	if event.DecisionMS > 0 {
		return event.DecisionMS
	}
	return event.DataAsOfMS
}

func msToTime(ms int64) time.Time {
	if ms <= 0 {
		return time.Time{}
	}
	return time.UnixMilli(ms).UTC()
}

func offerRatio(candidate hkipo.CandidateSnapshot) float64 {
	if candidate.OfferToMarketCapPct > 0 {
		return candidate.OfferToMarketCapPct
	}
	if candidate.OfferSizeHKD > 0 && candidate.MarketCapHKD > 0 {
		return candidate.OfferSizeHKD / candidate.MarketCapHKD
	}
	return 0
}

func safeLog1p(v float64) float64 {
	if v <= 0 {
		return 0
	}
	return math.Log1p(v)
}

func clipReturn(v float64) float64 {
	if v < -1.5 {
		return -1.5
	}
	if v > 4.0 {
		return 4.0
	}
	return v
}

func quantile(values []float64, q float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sorted := append([]float64(nil), values...)
	sort.Float64s(sorted)
	if len(sorted) == 1 {
		return sorted[0]
	}
	q = math.Max(0, math.Min(1, q))
	pos := q * float64(len(sorted)-1)
	lo := int(math.Floor(pos))
	hi := int(math.Ceil(pos))
	if lo == hi {
		return sorted[lo]
	}
	weight := pos - float64(lo)
	return sorted[lo]*(1-weight) + sorted[hi]*weight
}

func makeModelBatch(decisionMS int64) modelBatch {
	return modelBatch{DecisionMS: decisionMS}
}

func improvementPct(base, candidate float64) float64 {
	if base <= 0 {
		return 0
	}
	return (base - candidate) / base * 100
}

func improvementPctSafe(base, candidate float64) float64 {
	if base == 0 {
		if candidate > 0 {
			return 100
		}
		if candidate < 0 {
			return -100
		}
		return 0
	}
	return (candidate - base) / math.Abs(base) * 100
}

func safeRatio(num, den float64) float64 {
	if den == 0 {
		return 0
	}
	return num / den
}

func normalizeCode(code string) string {
	return strings.ToUpper(strings.TrimSpace(code))
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}

func renderMarkdown(report returnModelReport) string {
	var b strings.Builder
	b.WriteString("# HKIPO Return Model Evaluation\n\n")
	b.WriteString("## Executive Summary\n\n")
	b.WriteString(fmt.Sprintf("- mode: %s\n", report.Mode))
	b.WriteString(fmt.Sprintf("- sample_count: %d\n", report.SampleCount))
	b.WriteString(fmt.Sprintf("- leakage_guard_pass: %t\n", report.LeakageGuardPass))
	b.WriteString(fmt.Sprintf("- return_production_activation_ready: %t\n", report.ReturnProductionActivationReady))
	b.WriteString(fmt.Sprintf("- selected_production_model_kind: %s\n", report.SelectedProductionModelKind))
	b.WriteString(fmt.Sprintf("- champion_param_activation_ready: %t\n", report.ChampionParamActivationReady))
	b.WriteString(fmt.Sprintf("- promotion_candidate: %t\n", report.MarketBucketPromotionCandidate))
	b.WriteString(fmt.Sprintf("- promotion_reason: %s\n\n", report.MarketBucketPromotionReason))

	b.WriteString("## CodeGraph Impact Check\n\n")
	b.WriteString("- production_entry: Step -> scoreCandidate -> expectedReturn\n")
	b.WriteString("- return_callers: PredictReturnFromCandidateFeatures, scoreCandidateWithCashReserve, scoreCandidateAtApplicationAmount\n")
	b.WriteString("- impact_scope: hkipo model scoring, ladder evaluation, optimizer ranking, API/frontend read returned fields\n")
	b.WriteString("- untouched: Allocation Model, residual_surface_production, frontend, trading, optimizer main logic\n\n")

	b.WriteString("## 当前涨幅预测入口\n\n")
	b.WriteString(fmt.Sprintf("- return_prediction_entrypoint: %s\n", report.ReturnPredictionEntrypoint))
	b.WriteString(fmt.Sprintf("- return_prediction_source: %s\n", report.ReturnPredictionSource))
	b.WriteString(fmt.Sprintf("- return_prediction_features: %s\n", strings.Join(report.ReturnPredictionFeatures, ", ")))
	b.WriteString(fmt.Sprintf("- return_prediction_leakage_risk: %s\n", report.ReturnPredictionLeakageRisk))
	b.WriteString(fmt.Sprintf("- return_prediction_live_safe: %t\n\n", report.ReturnPredictionLiveSafe))

	b.WriteString("## Market Bucket Walk-forward Safety\n\n")
	b.WriteString(fmt.Sprintf("- market_bucket_features: %s\n", strings.Join(report.MarketBucketFeatures, ", ")))
	for _, rule := range report.BucketDefinition {
		b.WriteString(fmt.Sprintf("- bucket_definition: %s\n", rule))
	}
	for _, fallback := range report.BucketFallbackRule {
		b.WriteString(fmt.Sprintf("- bucket_fallback_rule: %s\n", fallback))
	}
	b.WriteString(fmt.Sprintf("- leakage_guard: %s\n\n", report.MarketBucketLeakageGuard))

	b.WriteString("## Baseline Comparison\n\n")
	b.WriteString(renderMetricsTable(report))

	b.WriteString("\n## Alpha Search Summary\n\n")
	b.WriteString(fmt.Sprintf("- alpha_search_summary: %s\n", report.AlphaSearchSummary))
	for _, key := range sortedMapKeysString(report.AlphaCandidateResults) {
		b.WriteString(fmt.Sprintf("- %s: %s\n", key, report.AlphaCandidateResults[key]))
	}

	b.WriteString("\n## Walk-forward Metrics\n\n")
	b.WriteString("- walk-forward mode is the promotion source of truth; ordinary mode is diagnostic only.\n")
	b.WriteString(fmt.Sprintf("- prior_top_k_ev_hit_rate: %.4f\n", report.MarketRegimePriorV2Metrics.TopKEVHitRate))
	b.WriteString(fmt.Sprintf("- combo_top_k_ev_hit_rate: %.4f\n", report.ComboChallengerMetrics.TopKEVHitRate))
	b.WriteString(fmt.Sprintf("- prior_ev_rank_correlation: %.4f\n", report.MarketRegimePriorV2Metrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- combo_ev_rank_correlation: %.4f\n\n", report.ComboChallengerMetrics.EVRankCorrelation))

	b.WriteString("\n## Market Bucket Challenger\n\n")
	b.WriteString("- model: walk-forward-safe hierarchical market bucket center\n")
	b.WriteString("- robust_center: median + trimmed mean blend by demand/market state\n")
	b.WriteString(fmt.Sprintf("- challenger_vs_current_improvement_pct: %.2f%%\n", report.MarketBucketVsCurrentImprovementPct))
	b.WriteString(fmt.Sprintf("- challenger_vs_baseline_improvement_pct: %.2f%%\n", report.MarketBucketVsBaselineImprovementPct))
	b.WriteString(fmt.Sprintf("- challenger_active_count: %d\n", report.MarketBucketChallengerMetrics.ActiveCount))
	b.WriteString(fmt.Sprintf("- challenger_fallback_count: %d\n", report.MarketBucketChallengerMetrics.FallbackCount))
	for _, level := range sortedMapKeys(report.MarketBucketFallbackDistribution) {
		count := report.MarketBucketFallbackDistribution[level]
		b.WriteString(fmt.Sprintf("- challenger_fallback[%s]: %d\n", level, count))
	}
	b.WriteString("\n")

	b.WriteString("## Market Regime Prior V2\n\n")
	b.WriteString("- model: rolling quantile demand buckets + robust center + diagnostics fallback\n")
	b.WriteString(fmt.Sprintf("- guard_pass_vs_market_bucket_baseline: %t\n", report.MarketRegimePriorV2VsBaselinePass))
	b.WriteString(fmt.Sprintf("- guard_reason: %s\n", report.MarketRegimePriorV2GuardReason))
	b.WriteString(fmt.Sprintf("- active_count: %d\n", report.MarketRegimePriorV2Metrics.ActiveCount))
	b.WriteString(fmt.Sprintf("- fallback_count: %d\n", report.MarketRegimePriorV2Metrics.FallbackCount))
	for _, level := range sortedMapKeys(report.MarketRegimePriorV2FallbackDistribution) {
		count := report.MarketRegimePriorV2FallbackDistribution[level]
		b.WriteString(fmt.Sprintf("- prior_v2_fallback[%s]: %d\n", level, count))
	}
	b.WriteString("\n")

	b.WriteString("## Alpha Overlay Challenger\n\n")
	b.WriteString("- model: market_regime_prior_v2 + clipped weighted peer alpha\n")
	b.WriteString(fmt.Sprintf("- active_count: %d\n", report.AlphaOverlayChallengerMetrics.ActiveCount))
	b.WriteString(fmt.Sprintf("- fallback_count: %d\n", report.AlphaOverlayChallengerMetrics.FallbackCount))
	b.WriteString(fmt.Sprintf("- avg_peer_count: %.2f\n", report.AlphaOverlayChallengerMetrics.AvgPeerCount))
	b.WriteString(fmt.Sprintf("- avg_shrink: %.4f\n", report.AlphaOverlayChallengerMetrics.AvgShrink))
	b.WriteString(fmt.Sprintf("- clip_count: %d\n", report.AlphaOverlayChallengerMetrics.ClipCount))
	b.WriteString(fmt.Sprintf("- guard: %s\n\n", report.ModuleGuardResults["alpha_overlay"]))

	b.WriteString("## Batch Rank Challenger\n\n")
	b.WriteString("- model: same-batch EV rank adjustment only; return point forecast remains prior based\n")
	b.WriteString(fmt.Sprintf("- active_count: %d\n", report.BatchRankChallengerMetrics.ActiveCount))
	b.WriteString(fmt.Sprintf("- fallback_count: %d\n", report.BatchRankChallengerMetrics.FallbackCount))
	b.WriteString(fmt.Sprintf("- pairwise_accuracy: %.4f\n", report.BatchRankChallengerMetrics.PairwiseAccuracy))
	b.WriteString(fmt.Sprintf("- same_batch_best_pick_rate: %.4f\n", report.BatchRankChallengerMetrics.SameBatchBestPickRate))
	b.WriteString(fmt.Sprintf("- same_batch_loss_avoidance: %.4f\n", report.BatchRankChallengerMetrics.SameBatchLossAvoidance))
	b.WriteString(fmt.Sprintf("- guard: %s\n\n", report.ModuleGuardResults["batch_rank"]))

	b.WriteString("## Break / Tail Guard\n\n")
	b.WriteString("- model: historical bucket break risk and top-tail adjustment, clipped to small return moves\n")
	b.WriteString(fmt.Sprintf("- break_risk_active_count: %d\n", report.BreakTailGuardChallengerMetrics.ActiveCount))
	b.WriteString(fmt.Sprintf("- fallback_count: %d\n", report.BreakTailGuardChallengerMetrics.FallbackCount))
	b.WriteString(fmt.Sprintf("- break_risk_score_avg: %.4f\n", report.BreakTailGuardChallengerMetrics.BreakRiskScoreAvg))
	b.WriteString(fmt.Sprintf("- tail_upside_score_avg: %.4f\n", report.BreakTailGuardChallengerMetrics.TailUpsideScoreAvg))
	b.WriteString(fmt.Sprintf("- break_recall: %.4f\n", report.BreakTailGuardChallengerMetrics.BreakRecall))
	b.WriteString(fmt.Sprintf("- top_decile_capture: %.4f\n", report.BreakTailGuardChallengerMetrics.TopDecileCapture))
	b.WriteString(fmt.Sprintf("- guard: %s\n\n", report.ModuleGuardResults["break_tail"]))

	b.WriteString("## Combined Challenger\n\n")
	b.WriteString(fmt.Sprintf("- enabled_modules: %s\n", strings.Join(report.ComboEnabledModules, ", ")))
	b.WriteString(fmt.Sprintf("- disabled_modules: %s\n", strings.Join(report.ComboDisabledModules, ", ")))
	b.WriteString(fmt.Sprintf("- combo_promotion_candidate: %t\n", report.ComboPromotionCandidate))
	b.WriteString(fmt.Sprintf("- combo_promotion_reason: %s\n", report.ComboPromotionReason))
	b.WriteString(fmt.Sprintf("- recommended_next_action: %s\n\n", report.RecommendedNextAction))

	b.WriteString("## Selected Production Return Model\n\n")
	b.WriteString(fmt.Sprintf("- selected_production_return_model: %s\n", report.SelectedProductionReturnModel))
	b.WriteString(fmt.Sprintf("- selected_production_model_kind: %s\n", report.SelectedProductionModelKind))
	b.WriteString(fmt.Sprintf("- selected_production_rank_model: %s\n", report.SelectedProductionRankModel))
	b.WriteString(fmt.Sprintf("- selected_production_guard_model: %s\n", report.SelectedProductionGuardModel))
	b.WriteString(fmt.Sprintf("- selected_production_enabled_modules: %s\n", strings.Join(report.SelectedProductionEnabledModules, ", ")))
	b.WriteString(fmt.Sprintf("- selected_production_disabled_modules: %s\n", strings.Join(report.SelectedProductionDisabledModules, ", ")))
	b.WriteString(fmt.Sprintf("- return_production_activation_ready: %t\n", report.ReturnProductionActivationReady))
	b.WriteString(fmt.Sprintf("- return_production_model_kind: %s\n", report.ReturnProductionModelKind))
	b.WriteString(fmt.Sprintf("- return_production_activation_reason: %s\n", report.ReturnProductionActivationReason))
	b.WriteString(fmt.Sprintf("- champion_param_model_kind: %s\n", report.ChampionParamModelKind))
	b.WriteString(fmt.Sprintf("- champion_param_activation_ready: %t\n", report.ChampionParamActivationReady))
	b.WriteString(fmt.Sprintf("- champion_param_version: %s\n", report.ChampionParamVersion))
	b.WriteString(fmt.Sprintf("- champion_param_fallback_chain: %s\n", strings.Join(report.ChampionParamFallbackChain, " -> ")))
	b.WriteString(fmt.Sprintf("- champion_param_promotion_guard_pass: %t\n", report.ChampionParamPromotionGuardPass))
	b.WriteString(fmt.Sprintf("- champion_param_output_path: %s\n", report.ChampionParamOutputPath))
	for _, fallback := range sortedMapKeys(report.FallbackDistribution) {
		b.WriteString(fmt.Sprintf("- fallback_distribution[%s]: %d\n", fallback, report.FallbackDistribution[fallback]))
	}
	b.WriteString(fmt.Sprintf("- production_guard_pass: %t\n", report.ProductionGuardPass))
	b.WriteString(fmt.Sprintf("- production_guard_reason: %s\n\n", report.ProductionGuardReason))

	b.WriteString("## Production Guard\n\n")
	b.WriteString(fmt.Sprintf("- production_guard_pass: %t\n", report.ProductionGuardPass))
	b.WriteString(fmt.Sprintf("- production_guard_reason: %s\n", report.ProductionGuardReason))
	b.WriteString(fmt.Sprintf("- vs_current_top_k_delta: %.4f\n", report.ProductionVsCurrentMetrics["top_k_delta"]))
	b.WriteString(fmt.Sprintf("- vs_current_ev_rank_delta: %.4f\n", report.ProductionVsCurrentMetrics["ev_rank_delta"]))
	b.WriteString(fmt.Sprintf("- vs_current_loss_avoidance_delta: %.4f\n", report.ProductionVsCurrentMetrics["loss_avoidance_delta"]))
	b.WriteString(fmt.Sprintf("- vs_prior_top_k_delta: %.4f\n", report.ProductionVsPriorMetrics["top_k_delta"]))
	b.WriteString(fmt.Sprintf("- vs_prior_ev_rank_delta: %.4f\n", report.ProductionVsPriorMetrics["ev_rank_delta"]))
	b.WriteString(fmt.Sprintf("- vs_prior_loss_avoidance_delta: %.4f\n\n", report.ProductionVsPriorMetrics["loss_avoidance_delta"]))

	b.WriteString("## EV Ranking Diagnostics\n\n")
	b.WriteString(fmt.Sprintf("- current_ev_rank_correlation: %.4f\n", report.CurrentModelMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- residual_ev_rank_correlation: %.4f\n", report.ReturnResidualChallengerMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- market_bucket_baseline_ev_rank_correlation: %.4f\n", report.MarketBucketBaselineMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- market_regime_prior_v2_ev_rank_correlation: %.4f\n", report.MarketRegimePriorV2Metrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- market_bucket_challenger_ev_rank_correlation: %.4f\n", report.MarketBucketChallengerMetrics.EVRankCorrelation))
	b.WriteString(fmt.Sprintf("- market_bucket_top_k_lift: %.2f%%\n", report.MarketBucketTopKLift))
	b.WriteString(fmt.Sprintf("- market_bucket_loss_avoidance_lift: %.2f%%\n\n", report.MarketBucketLossAvoidanceLift))

	b.WriteString("## Segment Stability\n\n")
	b.WriteString("- segment diagnostics are represented by bucket-level fallback and guard distributions in this v0.4 framework.\n")
	b.WriteString("- no stock_code or IPO-name special cases are used.\n\n")

	b.WriteString("## Promotion Decision\n\n")
	b.WriteString(fmt.Sprintf("- market_bucket_promotion_candidate: %t\n", report.MarketBucketPromotionCandidate))
	b.WriteString(fmt.Sprintf("- market_bucket_promotion_reason: %s\n", report.MarketBucketPromotionReason))
	b.WriteString(fmt.Sprintf("- combo_promotion_candidate: %t\n", report.ComboPromotionCandidate))
	b.WriteString(fmt.Sprintf("- combo_promotion_reason: %s\n", report.ComboPromotionReason))
	b.WriteString(fmt.Sprintf("- production_guard_pass: %t\n", report.ProductionGuardPass))
	b.WriteString(fmt.Sprintf("- production_guard_reason: %s\n", report.ProductionGuardReason))
	b.WriteString("\n## Risks and Disabled Modules\n\n")
	b.WriteString(fmt.Sprintf("- disabled_modules: %s\n", strings.Join(report.ComboDisabledModules, ", ")))
	b.WriteString("- disabled modules remain available for diagnostics but are not counted in guarded combo metrics.\n")
	if len(report.MarketBucketLevelStats) > 0 {
		b.WriteString("- top_bucket_samples:\n")
		for i, level := range report.MarketBucketLevelStats {
			if i >= 5 {
				break
			}
			b.WriteString(fmt.Sprintf("  - %s sample_count=%d median=%.4f trimmed_mean=%.4f\n", level.Level, level.SampleCount, level.ReturnMedian, level.ReturnTrimmedMean))
		}
	}
	return b.String()
}

func renderMetricsTable(report returnModelReport) string {
	rows := []struct {
		Name    string
		Metrics returnModelMetrics
	}{
		{modelCurrent, report.CurrentModelMetrics},
		{modelRule, report.RuleBaselineMetrics},
		{modelMarket, report.MarketBucketBaselineMetrics},
		{modelMarketPriorV2, report.MarketRegimePriorV2Metrics},
		{modelAlphaOverlay, report.AlphaOverlayChallengerMetrics},
		{modelBatchRank, report.BatchRankChallengerMetrics},
		{modelBreakTail, report.BreakTailGuardChallengerMetrics},
		{modelCombo, report.ComboChallengerMetrics},
		{modelChallenger, report.ReturnResidualChallengerMetrics},
		{modelMarketChallenge, report.MarketBucketChallengerMetrics},
	}
	var b strings.Builder
	b.WriteString("| model | mae | rmse | direction | positive_precision | negative_precision | tail_loss_capture | ev_rank_corr | top_k_ev_hit_rate | loss_avoid |\n")
	b.WriteString("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n")
	for _, row := range rows {
		b.WriteString(fmt.Sprintf("| %s | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f |\n",
			row.Name,
			row.Metrics.ReturnMAE,
			row.Metrics.ReturnRMSE,
			row.Metrics.DirectionAccuracy,
			row.Metrics.PositivePrecision,
			row.Metrics.NegativePrecision,
			row.Metrics.TailLossCapture,
			row.Metrics.EVRankCorrelation,
			row.Metrics.TopKEVHitRate,
			row.Metrics.LossIPOAvoidanceRate,
		))
	}
	return b.String()
}

func printMetrics(name string, metrics returnModelMetrics) {
	fmt.Printf("%s return_mae=%.6f return_rmse=%.6f direction_accuracy=%.4f ev_rank_correlation=%.4f top_k_ev_hit_rate=%.4f loss_ipo_avoidance_rate=%.4f\n",
		name,
		metrics.ReturnMAE,
		metrics.ReturnRMSE,
		metrics.DirectionAccuracy,
		metrics.EVRankCorrelation,
		metrics.TopKEVHitRate,
		metrics.LossIPOAvoidanceRate,
	)
}

func writeFile(path string, contents []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return fmt.Errorf("create output dir for %q: %w", path, err)
	}
	if err := os.WriteFile(path, contents, 0o644); err != nil {
		return fmt.Errorf("write %q: %w", path, err)
	}
	return nil
}

func writeChampionParamPack(path string, pack hkipo.CalibrationParamPack) error {
	bytes, err := json.MarshalIndent(pack, "", "  ")
	if err != nil {
		return fmt.Errorf("marshal champion param pack: %w", err)
	}
	bytes = append(bytes, '\n')
	return writeFile(path, bytes)
}

func sortedMapKeys(values map[string]int) []string {
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}

func sortedMapKeysString(values map[string]string) []string {
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}
