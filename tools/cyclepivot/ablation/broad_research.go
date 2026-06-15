package main

import (
	"context"
	"encoding/csv"
	"fmt"
	"math"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivot"
	"quantsaas/internal/strategies/cyclepivotalpha"
	"quantsaas/internal/strategies/cyclepivotma"
)

const (
	broadFamilyBaseline       = "baseline"
	broadFamilyMA             = "ma_signal_variants"
	broadFamilyAlpha          = "alpha_signal_variants"
	broadFamilyHybrid         = "ma_alpha_hybrid_variants"
	broadFamilyExit           = "exit_risk_overlay_variants"
	broadFamilyPositionSizing = "position_sizing_variants"

	broadBaseLegacy    = legacyRunName
	broadBaseSell      = sellBypassRunName
	broadBaseMA        = maRunName
	broadBaseAlpha     = alphaRunName
	broadBaseHybrid    = "ma_alpha_hybrid"
	broadBaseRouter    = "legacy_router"
	broadTopN          = 20
	broadDefaultMinRun = 60
	broadDefaultMaxRun = 120
)

var broadMultiStartDates = []string{
	"2014-06-12",
	"2017-01-01",
	"2018-12-15",
	"2020-05-11",
	"2021-11-10",
	"2022-11-21",
	"2024-04-20",
}

type broadExplorationReport struct {
	DataQuality                 explorationDataQuality                `json:"data_quality"`
	RunCount                    int                                   `json:"run_count"`
	StrategyBehaviorDiagnostics map[string]strategyBehaviorDiagnostic `json:"strategy_behavior_diagnostics"`
	Rows                        []broadRunRow                         `json:"rows"`
	Top20                       []broadRunRow                         `json:"top20"`
	MultiStart                  broadMultiStartReport                 `json:"multi_start"`
	FamilySummary               []broadFamilySummary                  `json:"family_summary"`
	BroadExplorationConclusion  broadExplorationConclusion            `json:"broad_exploration_conclusion"`
	Artifacts                   map[string]string                     `json:"artifacts,omitempty"`
	KnownLimits                 []string                              `json:"known_limits"`
}

type broadRunRow struct {
	Rank                           int            `json:"rank"`
	Family                         string         `json:"family"`
	PresetName                     string         `json:"preset_name"`
	Parameters                     map[string]any `json:"parameters"`
	BaseStrategy                   string         `json:"base_strategy"`
	ResearchOnly                   bool           `json:"research_only"`
	ROI                            float64        `json:"roi"`
	CAGR                           float64        `json:"cagr"`
	MaxDD                          float64        `json:"max_dd"`
	MAR                            float64        `json:"mar"`
	Sharpe                         float64        `json:"sharpe"`
	Sortino                        float64        `json:"sortino"`
	Turnover                       float64        `json:"turnover"`
	Trades                         int            `json:"trades"`
	TimeInMarket                   float64        `json:"time_in_market"`
	AveragePosition                float64        `json:"average_position"`
	AverageHoldingPeriod           float64        `json:"average_holding_period"`
	WinRate                        float64        `json:"win_rate"`
	ProfitFactor                   float64        `json:"profit_factor"`
	FeeImpact                      float64        `json:"fee_impact"`
	SlippageImpact                 float64        `json:"slippage_impact"`
	MaxMissedRally                 float64        `json:"max_missed_rally"`
	ROI20240420                    float64        `json:"roi_2024_04_20"`
	MAR2024                        float64        `json:"mar_2024"`
	MaxDD2024                      float64        `json:"max_dd_2024_04_20"`
	Bear2022ROI                    float64        `json:"bear_2022_roi"`
	Bear2022MaxDD                  float64        `json:"bear_2022_max_dd"`
	Bear2022MAR                    float64        `json:"bear_2022_mar"`
	ROIRetentionVsMA               float64        `json:"roi_retention_vs_cyclepivot_ma"`
	ROIRetentionVsAlpha            float64        `json:"roi_retention_vs_cyclepivot_alpha"`
	TurnoverReductionVsMA          float64        `json:"turnover_reduction_vs_cyclepivot_ma"`
	TurnoverReductionVsAlpha       float64        `json:"turnover_reduction_vs_cyclepivot_alpha"`
	MaxDDDeltaVsMA                 float64        `json:"maxdd_delta_vs_cyclepivot_ma"`
	MaxDDDeltaVsAlpha              float64        `json:"maxdd_delta_vs_cyclepivot_alpha"`
	MARDeltaVsMA                   float64        `json:"mar_delta_vs_cyclepivot_ma"`
	MARDeltaVsAlpha                float64        `json:"mar_delta_vs_cyclepivot_alpha"`
	BuyFilteredCount               int            `json:"buy_filtered_count"`
	SellBypassTriggerCount         int            `json:"sell_bypass_trigger_count"`
	OrdinaryRebalanceFilteredCount int            `json:"ordinary_rebalance_filtered_count"`
	DirectionalBuyAllowedCount     int            `json:"directional_buy_allowed_count"`
	MissedRallyVsBase              float64        `json:"missed_rally_vs_base"`
	AvoidedDrawdownVsBase          float64        `json:"avoided_drawdown_vs_base"`
	WhipsawTradeCount              int            `json:"whipsaw_trade_count"`
	SmallRebalanceTradeCount       int            `json:"small_rebalance_trade_count"`
	PassedBasicGate                bool           `json:"passed_basic_gate"`
	PassedStrongGate               bool           `json:"passed_strong_gate"`
	ResearchScore                  float64        `json:"research_score"`
	Verdict                        string         `json:"verdict"`
	PassedGates                    []string       `json:"passed_gates"`
	FailedGates                    []string       `json:"failed_gates"`
}

type broadMultiStartReport struct {
	Rows      []broadMultiStartRow     `json:"rows"`
	Skipped   []skipRecord             `json:"skipped"`
	Summaries []broadMultiStartSummary `json:"summaries"`
}

type broadMultiStartRow struct {
	StartDate  string  `json:"start_date"`
	Family     string  `json:"family"`
	PresetName string  `json:"preset_name"`
	ROI        float64 `json:"roi"`
	CAGR       float64 `json:"cagr"`
	MaxDD      float64 `json:"max_dd"`
	MAR        float64 `json:"mar"`
	Turnover   float64 `json:"turnover"`
	Trades     int     `json:"trades"`
}

type broadMultiStartSummary struct {
	Family                     string  `json:"family"`
	PresetName                 string  `json:"preset_name"`
	MeanROI                    float64 `json:"mean_roi"`
	MedianROI                  float64 `json:"median_roi"`
	MeanMAR                    float64 `json:"mean_mar"`
	MedianMAR                  float64 `json:"median_mar"`
	WorstMaxDD                 float64 `json:"worst_max_dd"`
	PositiveROICount           int     `json:"positive_roi_count"`
	MARAboveLegacyCount        int     `json:"mar_above_legacy_count"`
	MaxDDBelowMACount          int     `json:"maxdd_below_ma_count"`
	TurnoverReductionVsMACount int     `json:"turnover_reduction_vs_ma_count"`
	ROI20240420                float64 `json:"roi_2024_04_20"`
	MAR2024                    float64 `json:"mar_2024"`
	EvaluationCount            int     `json:"evaluation_count"`
}

type broadFamilySummary struct {
	Family            string  `json:"family"`
	RunCount          int     `json:"run_count"`
	BestRun           string  `json:"best_run"`
	MeanScore         float64 `json:"mean_score"`
	BestScore         float64 `json:"best_score"`
	PassedBasicCount  int     `json:"passed_basic_count"`
	PassedStrongCount int     `json:"passed_strong_count"`
	Notes             string  `json:"notes"`
}

type broadExplorationConclusion struct {
	BestByROI              string               `json:"best_by_roi"`
	BestByMAR              string               `json:"best_by_mar"`
	BestByMaxDD            string               `json:"best_by_maxdd"`
	BestByTurnover         string               `json:"best_by_turnover"`
	BestRecent2024         string               `json:"best_recent_2024"`
	BestFamily             string               `json:"best_family"`
	MostPromisingRun       string               `json:"most_promising_run"`
	TopWatchlistCandidates []broadWatchlistItem `json:"top_watchlist_candidates"`
	RejectedFamilies       []string             `json:"rejected_families"`
	ShouldContinueResearch bool                 `json:"should_continue_research"`
	ShouldEnterGASearch    bool                 `json:"should_enter_ga_search"`
	KeepDefaultLegacy      bool                 `json:"keep_default_legacy"`
	Reason                 string               `json:"reason"`
	NextParameterFocus     []string             `json:"next_parameter_focus"`
}

type broadWatchlistItem struct {
	PresetName  string      `json:"preset_name"`
	Family      string      `json:"family"`
	Metrics     broadRunRow `json:"metrics"`
	PassedGates []string    `json:"passed_gates"`
	Reason      string      `json:"reason"`
}

type strategyBehaviorDiagnostic struct {
	AvgPosition                float64              `json:"avg_position"`
	MedianPosition             float64              `json:"median_position"`
	MaxPosition                float64              `json:"max_position"`
	TimeInMarket               float64              `json:"time_in_market"`
	Turnover                   float64              `json:"turnover"`
	Trades                     int                  `json:"trades"`
	AvgTradeSize               float64              `json:"avg_trade_size"`
	AvgHoldingPeriod           float64              `json:"avg_holding_period"`
	PositionChangeDistribution map[string]int       `json:"position_change_distribution"`
	PNLByPositionBucket        map[string]float64   `json:"pnl_by_position_bucket"`
	PNLByCycleState            map[string]float64   `json:"pnl_by_cycle_state"`
	PNLByTrendState            map[string]float64   `json:"pnl_by_trend_state"`
	PNLByDrawdownBucket        map[string]float64   `json:"pnl_by_drawdown_bucket"`
	PNLByYear                  map[string]float64   `json:"pnl_by_year"`
	PNLByMarketPhase           map[string]float64   `json:"pnl_by_market_phase"`
	DrawdownByYear             map[string]float64   `json:"drawdown_by_year"`
	MaxDDPeriodStart           string               `json:"maxdd_period_start"`
	MaxDDPeriodEnd             string               `json:"maxdd_period_end"`
	MaxDDPositionPath          []broadPositionPoint `json:"maxdd_position_path"`
	TurnoverByYear             map[string]float64   `json:"turnover_by_year"`
	TurnoverByState            map[string]float64   `json:"turnover_by_state"`
	MissedRallyAfterReduce     float64              `json:"missed_rally_after_reduce"`
	AvoidedDrawdownAfterReduce float64              `json:"avoided_drawdown_after_reduce"`
	LateEntryCount             int                  `json:"late_entry_count"`
	EarlyExitCount             int                  `json:"early_exit_count"`
	WhipsawTradeCount          int                  `json:"whipsaw_trade_count"`
	SmallRebalanceTradeCount   int                  `json:"small_rebalance_trade_count"`
}

type broadPositionPoint struct {
	Date     string  `json:"date"`
	Position float64 `json:"position"`
	Equity   float64 `json:"equity"`
}

type broadRunSpec struct {
	Family       string
	PresetName   string
	Parameters   map[string]any
	BaseStrategy string
	ResearchOnly bool
	Config       broadPolicyConfig
	Run          func(context.Context, []quant.Bar, int64) (backtest.Metrics, comboRunStats, error)
}

type broadRunResult struct {
	Spec    broadRunSpec
	Metrics backtest.Metrics
	Stats   comboRunStats
}

type broadPolicyConfig struct {
	Family              string
	PresetName          string
	BaseStrategy        string
	Parameters          map[string]any
	MinDelta            float64
	BuyCooldownBars     int
	TradeFrequencyLimit int
	ReductionsBypass    bool
	Variant             string
}

type broadFeatureSet struct {
	Price             float64
	MA20W             float64
	MA50W             float64
	MA200D            float64
	MA20WSlope        float64
	MA50WSlope        float64
	Momentum90        float64
	Momentum180       float64
	DrawdownFromATH   float64
	RealizedVol90     float64
	StrongTrend       bool
	WeakTrend         bool
	TrendConfirmCount int
	Reclaim20W        bool
	Reclaim200D       bool
	NewHigh90         bool
	LowerHigh         bool
}

type broadStepOutputSet struct {
	Legacy quant.StrategyOutput
	Sell   quant.StrategyOutput
	MA     quant.StrategyOutput
	Alpha  quant.StrategyOutput
}

func evaluateBroadExploration(ctx context.Context, options runOptions, window serviceBacktestWindow, client *http.Client, token string) (broadExplorationReport, error) {
	bars, dataQuality, err := loadComboResearchBars(ctx, options, window, client, token)
	if err != nil {
		return broadExplorationReport{}, err
	}
	specs := broadResearchSpecs(options.ATHMode, options.DrawdownMode)
	if len(specs) < broadDefaultMinRun || len(specs) > broadDefaultMaxRun {
		return broadExplorationReport{}, fmt.Errorf("broad research run_count=%d outside [%d,%d]", len(specs), broadDefaultMinRun, broadDefaultMaxRun)
	}
	evalStartMS := comboEvalStartMS(bars, window.FromMS)
	fullRuns, err := runBroadResearchSpecs(ctx, bars, evalStartMS, specs)
	if err != nil {
		return broadExplorationReport{}, err
	}
	recentRuns, err := broadWindowRuns(ctx, bars, specs, "2024-04-20", "")
	if err != nil {
		return broadExplorationReport{}, err
	}
	bearRuns, err := broadWindowRuns(ctx, bars, specs, "2022-01-01", "2022-12-31")
	if err != nil {
		return broadExplorationReport{}, err
	}
	rows := buildBroadRows(fullRuns, recentRuns, bearRuns)
	rankBroadRows(rows)
	top20 := selectBroadTopN(rows, broadTopN)
	topSpecs := broadSpecsForRows(specs, top20)
	topSpecs = broadAppendComparisonSpecs(specs, topSpecs)
	multiStart, err := evaluateBroadMultiStart(ctx, bars, topSpecs)
	if err != nil {
		return broadExplorationReport{}, err
	}
	familySummary := buildBroadFamilySummary(rows)
	behavior := buildStrategyBehaviorDiagnostics(fullRuns, bars)
	conclusion := buildBroadExplorationConclusion(rows, familySummary)
	return broadExplorationReport{
		DataQuality:                 dataQuality,
		RunCount:                    len(specs),
		StrategyBehaviorDiagnostics: behavior,
		Rows:                        rows,
		Top20:                       top20,
		MultiStart:                  multiStart,
		FamilySummary:               familySummary,
		BroadExplorationConclusion:  conclusion,
		KnownLimits: []string{
			"Research-only deterministic preset sweep; no GA, randomness, or evolution is run.",
			"DefaultConfig remains legacy and no historical strategy implementation is overwritten.",
			"All new variants live in the ablation tool wrapper and are not registered as production strategies.",
			"Input data is loaded from the local 8080 OHLC KLine endpoint; volume and external data are not used.",
			"All runs use t signal and t+1 execution through the shared spot backtest adapter.",
			"Behavior diagnostics are post-backtest approximations for research triage, not production recommendation evidence.",
		},
	}, nil
}

func broadResearchSpecs(athMode, drawdownMode string) []broadRunSpec {
	cyclePivotPresets := map[string]cyclepivot.AblationPreset{}
	for _, preset := range sellBypassCorePresets(athMode, drawdownMode) {
		cyclePivotPresets[preset.Name] = preset
	}
	legacyPreset := cyclePivotPresets[legacyRunName]
	sellPreset := cyclePivotPresets[sellBypassRunName]
	maParams := cyclepivotma.DefaultParams()
	alphaParams := cyclepivotalpha.DefaultParams()
	maConfig := cyclepivotma.ClampConfig(maParams.Config)
	alphaConfig := cyclepivotalpha.ClampConfig(alphaParams.Config)

	deps := func() broadStepDeps {
		return broadStepDeps{
			LegacyParams: legacyPreset.Params,
			SellParams:   sellPreset.Params,
			MAParams:     maParams,
			AlphaParams:  alphaParams,
			MASpawn:      maParams.SpawnPoint,
			AlphaSpawn:   alphaParams.SpawnPoint,
			MAMaxStep:    maConfig.MaxWeightStep,
			AlphaMaxStep: alphaConfig.MaxWeightStep,
		}
	}

	specs := []broadRunSpec{
		broadBaselineSpec(legacyRunName, broadBaseLegacy, legacyPreset.Params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
			return cyclepivot.Step(input, legacyPreset.Params)
		}),
		broadBaselineSpec(sellBypassRunName, broadBaseLegacy, sellPreset.Params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
			return cyclepivot.Step(input, sellPreset.Params)
		}),
		broadBaselineSpec(alphaRunName, broadBaseAlpha, alphaParams.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
			return cyclepivotalpha.Step(input, alphaParams)
		}),
		broadBaselineSpec(maRunName, broadBaseMA, maParams.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
			return cyclepivotma.Step(input, maParams)
		}),
	}

	addGrid := func(family, variant, base string, values []map[string]any) {
		for i, params := range values {
			name := fmt.Sprintf("%s_%02d", variant, i+1)
			cfg := broadPolicyConfig{
				Family:           family,
				PresetName:       name,
				BaseStrategy:     base,
				Parameters:       cloneParamMap(params),
				Variant:          variant,
				MinDelta:         paramFloat(params, "min_delta", 0.03),
				BuyCooldownBars:  paramInt(params, "buy_cooldown_bars", 0),
				ReductionsBypass: true,
			}
			specs = append(specs, broadWrapperSpec(cfg, deps()))
		}
	}

	addGrid(broadFamilyMA, "ma_slow_confirm", broadBaseMA, []map[string]any{
		{"confirm_count": 3, "min_delta": 0.03},
		{"confirm_count": 4, "min_delta": 0.03},
		{"confirm_count": 4, "min_delta": 0.05},
	})
	addGrid(broadFamilyMA, "ma_fast_reclaim", broadBaseMA, []map[string]any{
		{"reclaim_boost": 0.05, "min_delta": 0.02},
		{"reclaim_boost": 0.08, "min_delta": 0.02},
		{"reclaim_boost": 0.10, "min_delta": 0.03},
	})
	addGrid(broadFamilyMA, "ma_slope_weighted", broadBaseMA, []map[string]any{
		{"slope_weight": 0.15, "min_delta": 0.03},
		{"slope_weight": 0.25, "min_delta": 0.04},
		{"slope_weight": 0.35, "min_delta": 0.05},
	})
	addGrid(broadFamilyMA, "ma_pullback_entry", broadBaseMA, []map[string]any{
		{"pullback_min": 0.10, "pullback_max": 0.20, "retain": 0.90, "min_delta": 0.03},
		{"pullback_min": 0.08, "pullback_max": 0.18, "retain": 0.85, "min_delta": 0.03},
		{"pullback_min": 0.12, "pullback_max": 0.25, "retain": 0.95, "min_delta": 0.04},
	})
	addGrid(broadFamilyMA, "ma_no_small_rebalance", broadBaseMA, []map[string]any{
		{"min_delta": 0.03},
		{"min_delta": 0.05},
		{"min_delta": 0.07},
	})

	addGrid(broadFamilyAlpha, "alpha_low_turnover", broadBaseAlpha, []map[string]any{
		{"min_delta": 0.03, "buy_cooldown_bars": 5},
		{"min_delta": 0.05, "buy_cooldown_bars": 7},
		{"min_delta": 0.07, "buy_cooldown_bars": 10},
	})
	addGrid(broadFamilyAlpha, "alpha_risk_cap", broadBaseAlpha, []map[string]any{
		{"risk_scale": 1.00, "min_delta": 0.03},
		{"risk_scale": 0.90, "min_delta": 0.03},
		{"risk_scale": 0.80, "min_delta": 0.05},
	})
	addGrid(broadFamilyAlpha, "alpha_recent_guard", broadBaseAlpha, []map[string]any{
		{"weak_cap": 0.65, "pause_add_momentum": 0.00, "min_delta": 0.03},
		{"weak_cap": 0.55, "pause_add_momentum": 0.00, "min_delta": 0.04},
		{"weak_cap": 0.50, "pause_add_momentum": -0.03, "min_delta": 0.04},
	})
	addGrid(broadFamilyAlpha, "alpha_slow_buy_fast_sell", broadBaseAlpha, []map[string]any{
		{"min_delta": 0.04, "buy_cooldown_bars": 5},
		{"min_delta": 0.06, "buy_cooldown_bars": 7},
		{"min_delta": 0.08, "buy_cooldown_bars": 10},
	})
	addGrid(broadFamilyAlpha, "alpha_ma_confirmed", broadBaseAlpha, []map[string]any{
		{"confirm_count": 2, "min_delta": 0.03},
		{"confirm_count": 3, "min_delta": 0.03},
		{"confirm_count": 4, "min_delta": 0.05},
	})

	addGrid(broadFamilyHybrid, "ma_alpha_blend_static", broadBaseHybrid, []map[string]any{
		{"alpha_weight": 0.35, "min_delta": 0.03},
		{"alpha_weight": 0.50, "min_delta": 0.03},
		{"alpha_weight": 0.65, "min_delta": 0.04},
	})
	addGrid(broadFamilyHybrid, "ma_alpha_blend_dynamic", broadBaseHybrid, []map[string]any{
		{"alpha_weight_strong": 0.70, "alpha_weight_weak": 0.30, "min_delta": 0.03},
		{"alpha_weight_strong": 0.80, "alpha_weight_weak": 0.25, "min_delta": 0.04},
		{"alpha_weight_strong": 0.60, "alpha_weight_weak": 0.20, "min_delta": 0.03},
	})
	addGrid(broadFamilyHybrid, "ma_core_alpha_boost", broadBaseHybrid, []map[string]any{
		{"alpha_boost": 0.25, "min_delta": 0.03},
		{"alpha_boost": 0.40, "min_delta": 0.03},
		{"alpha_boost": 0.55, "min_delta": 0.04},
	})
	addGrid(broadFamilyHybrid, "alpha_core_ma_defense", broadBaseHybrid, []map[string]any{
		{"defense_weight": 0.50, "min_delta": 0.03},
		{"defense_weight": 0.70, "min_delta": 0.03},
		{"defense_weight": 0.90, "min_delta": 0.04},
	})
	addGrid(broadFamilyHybrid, "legacy_router_ma_alpha", broadBaseRouter, []map[string]any{
		{"strong_route": "alpha", "weak_route": "legacy", "min_delta": 0.03},
		{"strong_route": "ma", "weak_route": "sell_bypass", "min_delta": 0.03},
		{"strong_route": "alpha", "weak_route": "sell_bypass", "min_delta": 0.04},
	})

	addGrid(broadFamilyExit, "exit_trend_break_fast", broadBaseMA, []map[string]any{
		{"break_cap": 0.65, "min_delta": 0.03},
		{"break_cap": 0.50, "min_delta": 0.03},
		{"break_cap": 0.40, "min_delta": 0.04},
	})
	addGrid(broadFamilyExit, "exit_lower_high_confirm", broadBaseMA, []map[string]any{
		{"break_cap": 0.65, "min_delta": 0.03},
		{"break_cap": 0.55, "min_delta": 0.03},
		{"break_cap": 0.45, "min_delta": 0.04},
	})
	addGrid(broadFamilyExit, "exit_drawdown_ladder", broadBaseMA, []map[string]any{
		{"ladder_shift": 0.00, "min_delta": 0.03},
		{"ladder_shift": -0.05, "min_delta": 0.03},
		{"ladder_shift": 0.05, "min_delta": 0.04},
	})
	addGrid(broadFamilyExit, "exit_reclaim_reentry", broadBaseMA, []map[string]any{
		{"reentry_boost": 0.05, "min_delta": 0.02},
		{"reentry_boost": 0.10, "min_delta": 0.03},
		{"reentry_boost": 0.15, "min_delta": 0.04},
	})
	addGrid(broadFamilyExit, "exit_runner_protection", broadBaseMA, []map[string]any{
		{"runner_floor": 0.25, "min_delta": 0.03},
		{"runner_floor": 0.35, "min_delta": 0.03},
		{"runner_floor": 0.45, "min_delta": 0.04},
	})

	addGrid(broadFamilyPositionSizing, "vol_scaled_position_price_only", broadBaseAlpha, []map[string]any{
		{"vol_cap": 0.65, "vol_threshold": 0.045, "min_delta": 0.03},
		{"vol_cap": 0.55, "vol_threshold": 0.040, "min_delta": 0.04},
	})
	addGrid(broadFamilyPositionSizing, "drawdown_scaled_position", broadBaseAlpha, []map[string]any{
		{"risk_scale": 1.00, "min_delta": 0.03},
		{"risk_scale": 0.85, "min_delta": 0.04},
	})
	addGrid(broadFamilyPositionSizing, "momentum_scaled_position", broadBaseAlpha, []map[string]any{
		{"momentum_weight": 0.20, "min_delta": 0.03},
		{"momentum_weight": 0.35, "min_delta": 0.04},
	})
	addGrid(broadFamilyPositionSizing, "equity_curve_guard", broadBaseAlpha, []map[string]any{
		{"equity_dd_cap": 0.20, "cap": 0.60, "min_delta": 0.03},
		{"equity_dd_cap": 0.30, "cap": 0.50, "min_delta": 0.04},
	})
	addGrid(broadFamilyPositionSizing, "trade_frequency_guard", broadBaseAlpha, []map[string]any{
		{"monthly_trade_limit": 5, "min_delta": 0.04},
		{"monthly_trade_limit": 3, "min_delta": 0.05},
	})

	return specs
}

type broadStepDeps struct {
	LegacyParams cyclepivot.Params
	SellParams   cyclepivot.Params
	MAParams     cyclepivotma.Params
	AlphaParams  cyclepivotalpha.Params
	MASpawn      quant.SpawnPoint
	AlphaSpawn   quant.SpawnPoint
	MAMaxStep    float64
	AlphaMaxStep float64
}

func broadBaselineSpec(name, base string, spawn quant.SpawnPoint, step func(quant.StrategyInput) quant.StrategyOutput) broadRunSpec {
	return broadRunSpec{
		Family:       broadFamilyBaseline,
		PresetName:   name,
		Parameters:   map[string]any{"baseline": name},
		BaseStrategy: base,
		ResearchOnly: true,
		Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
			metrics, err := backtest.RunSpotStrategyBacktestWithExecutionLag(ctx, bars, evalStartMS, spawn, step, defaultLotStep, defaultLotMin, comboResearchExecutionLagBars)
			return metrics, comboRunStats{}, err
		},
	}
}

func broadWrapperSpec(cfg broadPolicyConfig, deps broadStepDeps) broadRunSpec {
	spawn := deps.MASpawn
	maxStep := deps.MAMaxStep
	if cfg.BaseStrategy == broadBaseAlpha || strings.HasPrefix(cfg.Variant, "alpha_") || cfg.Family == broadFamilyPositionSizing {
		spawn = deps.AlphaSpawn
		maxStep = deps.AlphaMaxStep
	}
	if cfg.Family == broadFamilyHybrid {
		maxStep = math.Max(deps.MAMaxStep, deps.AlphaMaxStep)
	}
	return broadRunSpec{
		Family:       cfg.Family,
		PresetName:   cfg.PresetName,
		Parameters:   cloneParamMap(cfg.Parameters),
		BaseStrategy: cfg.BaseStrategy,
		ResearchOnly: true,
		Config:       cfg,
		Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
			stats := &comboRunStats{}
			step := newBroadResearchStep(cfg, deps, spawn, maxStep, stats)
			metrics, err := backtest.RunSpotStrategyBacktestWithExecutionLag(ctx, bars, evalStartMS, spawn, step, defaultLotStep, defaultLotMin, comboResearchExecutionLagBars)
			stats.WhipsawTradeCount = broadWhipsawTradeCount(metrics.RebalanceEvents)
			stats.SmallRebalanceTradeCount += broadSmallRebalanceTradeCount(metrics.RebalanceEvents)
			return metrics, *stats, err
		},
	}
}

func runBroadResearchSpecs(ctx context.Context, bars []quant.Bar, evalStartMS int64, specs []broadRunSpec) ([]broadRunResult, error) {
	runs := make([]broadRunResult, 0, len(specs))
	for _, spec := range specs {
		metrics, stats, err := spec.Run(ctx, bars, evalStartMS)
		if err != nil {
			return nil, fmt.Errorf("%s: %w", spec.PresetName, err)
		}
		runs = append(runs, broadRunResult{Spec: spec, Metrics: metrics, Stats: stats})
	}
	return runs, nil
}

func broadWindowRuns(ctx context.Context, bars []quant.Bar, specs []broadRunSpec, startDate, endDate string) (map[string]backtest.Metrics, error) {
	startMS, err := parseDate(startDate)
	if err != nil {
		return nil, err
	}
	windowBars := bars
	if endDate != "" {
		endMS, err := parseEndDate(endDate)
		if err != nil {
			return nil, err
		}
		windowBars = barsThrough(bars, endMS)
	}
	if len(windowBars) == 0 || startMS >= windowBars[len(windowBars)-1].OpenTime {
		return map[string]backtest.Metrics{}, nil
	}
	runs, err := runBroadResearchSpecs(ctx, windowBars, startMS, specs)
	if err != nil {
		return nil, err
	}
	out := make(map[string]backtest.Metrics, len(runs))
	for _, run := range runs {
		out[run.Spec.PresetName] = run.Metrics
	}
	return out, nil
}

func newBroadResearchStep(cfg broadPolicyConfig, deps broadStepDeps, spawn quant.SpawnPoint, maxStep float64, stats *comboRunStats) func(quant.StrategyInput) quant.StrategyOutput {
	return func(input quant.StrategyInput) quant.StrategyOutput {
		outputs, nextState := broadCallBaseSteps(input, deps)
		base := broadPrimaryOutput(outputs, cfg.BaseStrategy)
		diagnostics := cloneAnyMap(base.Diagnostics)
		baseTarget := broadTargetFromOutput(base)
		currentWeight := broadCurrentWeight(input)
		features := broadFeatures(input.Closes)
		target := broadApplyVariantTarget(cfg, outputs, baseTarget, currentWeight, features, input, nextState, stats)
		target = quant.ClipFloat64(target, 0, 1)
		price := comboCurrentPrice(input)
		totalEquity := input.Portfolio.USDTBalance + input.Portfolio.FloatBTC*price
		if totalEquity <= 0 || price <= 0 {
			base.RuntimeStateNext = nextState
			return base
		}
		delta := target - currentWeight
		orders := []quant.TradeIntent(nil)
		orderUSD := delta * totalEquity
		actualOrderUSD := 0.0
		filtered := false
		directionalBuyAllowed := false
		if math.Abs(delta) > 1e-9 {
			allow := true
			if cfg.MinDelta > 0 && math.Abs(delta) < cfg.MinDelta {
				if delta < 0 && cfg.ReductionsBypass {
					if stats != nil {
						stats.SellBypassTriggerCount++
					}
				} else {
					allow = false
					filtered = true
				}
			}
			if allow && delta > 0 && cfg.BuyCooldownBars > 0 && broadBarsSinceState(input.RuntimeState, "broad_last_buy_ms", input.NowMS) < cfg.BuyCooldownBars {
				allow = false
				filtered = true
			}
			if allow && cfg.Variant == "trade_frequency_guard" && delta > 0 && broadMonthlyTradeCount(input.RuntimeState, input.NowMS) >= paramInt(cfg.Parameters, "monthly_trade_limit", cfg.TradeFrequencyLimit) {
				allow = false
				filtered = true
			}
			if allow {
				orders, orderUSD, actualOrderUSD = comboBuildOrders(input.Portfolio, price, totalEquity, currentWeight, target, comboStepOptions{
					Name:          cfg.PresetName,
					BaseStrategy:  cfg.BaseStrategy,
					Spawn:         spawn,
					MaxWeightStep: maxStep,
				}, "broad_research_"+cfg.Variant)
				if len(orders) > 0 && delta > 0 && comboDirectionalBuy(currentWeight, target) {
					directionalBuyAllowed = true
				}
			}
		}
		if filtered && stats != nil {
			stats.BuyFilteredCount++
			stats.OrdinaryRebalanceFilteredCount++
		}
		if directionalBuyAllowed && stats != nil {
			stats.DirectionalBuyAllowedCount++
		}
		broadUpdateRuntimeState(input, nextState, orders)
		diagnostics["base_strategy"] = cfg.BaseStrategy
		diagnostics["family"] = cfg.Family
		diagnostics["preset_name"] = cfg.PresetName
		diagnostics["research_only"] = true
		diagnostics["base_target_weight"] = baseTarget
		diagnostics["target_weight"] = target
		diagnostics["current_weight"] = currentWeight
		diagnostics["order_usd"] = quant.RoundToUSDT(orderUSD)
		diagnostics["actual_order_usd"] = quant.RoundToUSDT(actualOrderUSD)
		diagnostics["buy_filtered"] = filtered
		diagnostics["directional_buy_allowed"] = directionalBuyAllowed
		diagnostics["broad_trend_state"] = broadTrendState(features)
		diagnostics["drawdown_from_ath"] = features.DrawdownFromATH
		diagnostics["momentum_90d"] = features.Momentum90
		diagnostics["execution_lag_bars"] = comboResearchExecutionLagBars
		diagnostics["signal_timestamp_ms"] = input.NowMS
		return quant.StrategyOutput{
			Orders:           orders,
			RuntimeStateNext: nextState,
			Diagnostics:      diagnostics,
		}
	}
}

func broadCallBaseSteps(input quant.StrategyInput, deps broadStepDeps) (broadStepOutputSet, map[string]any) {
	nextState := map[string]any{}
	call := func(prefix string, step func(quant.StrategyInput) quant.StrategyOutput) quant.StrategyOutput {
		sub := input
		sub.RuntimeState = broadSubState(input.RuntimeState, prefix)
		out := step(sub)
		broadMergeSubState(nextState, prefix, out.RuntimeStateNext)
		return out
	}
	return broadStepOutputSet{
		Legacy: call("legacy", func(in quant.StrategyInput) quant.StrategyOutput { return cyclepivot.Step(in, deps.LegacyParams) }),
		Sell:   call("sell", func(in quant.StrategyInput) quant.StrategyOutput { return cyclepivot.Step(in, deps.SellParams) }),
		MA:     call("ma", func(in quant.StrategyInput) quant.StrategyOutput { return cyclepivotma.Step(in, deps.MAParams) }),
		Alpha:  call("alpha", func(in quant.StrategyInput) quant.StrategyOutput { return cyclepivotalpha.Step(in, deps.AlphaParams) }),
	}, nextState
}

func broadPrimaryOutput(outputs broadStepOutputSet, base string) quant.StrategyOutput {
	switch base {
	case broadBaseLegacy:
		return outputs.Legacy
	case broadBaseSell:
		return outputs.Sell
	case broadBaseAlpha:
		return outputs.Alpha
	case broadBaseMA:
		return outputs.MA
	default:
		return outputs.MA
	}
}

func broadApplyVariantTarget(cfg broadPolicyConfig, outputs broadStepOutputSet, baseTarget, currentWeight float64, features broadFeatureSet, input quant.StrategyInput, nextState map[string]any, stats *comboRunStats) float64 {
	params := cfg.Parameters
	maTarget := broadTargetFromOutput(outputs.MA)
	alphaTarget := broadTargetFromOutput(outputs.Alpha)
	legacyTarget := broadTargetFromOutput(outputs.Legacy)
	sellTarget := broadTargetFromOutput(outputs.Sell)
	target := baseTarget
	switch cfg.Variant {
	case "ma_slow_confirm":
		if target > currentWeight && features.TrendConfirmCount < paramInt(params, "confirm_count", 3) {
			target = currentWeight
		}
	case "ma_fast_reclaim":
		if features.Reclaim20W || features.Reclaim200D || features.NewHigh90 {
			target = math.Max(target, currentWeight+paramFloat(params, "reclaim_boost", 0.05))
		}
	case "ma_slope_weighted":
		strength := quant.ClipFloat64(features.MA20WSlope*150+features.Momentum90, -1, 1)
		target = target * (1 + paramFloat(params, "slope_weight", 0.20)*strength)
	case "ma_pullback_entry":
		minPB := paramFloat(params, "pullback_min", 0.10)
		maxPB := paramFloat(params, "pullback_max", 0.20)
		if features.StrongTrend && features.DrawdownFromATH >= minPB && features.DrawdownFromATH <= maxPB && target < currentWeight {
			target = math.Max(target, currentWeight*paramFloat(params, "retain", 0.90))
		}
	case "ma_no_small_rebalance":
		target = baseTarget
	case "alpha_low_turnover", "alpha_slow_buy_fast_sell":
		target = baseTarget
	case "alpha_risk_cap":
		target = math.Min(target, broadDrawdownCap(features.DrawdownFromATH, paramFloat(params, "risk_scale", 1.0)))
	case "alpha_recent_guard":
		if features.WeakTrend {
			target = math.Min(target, paramFloat(params, "weak_cap", 0.60))
		}
		if features.Momentum90 < paramFloat(params, "pause_add_momentum", 0) && target > currentWeight {
			target = currentWeight
		}
	case "alpha_ma_confirmed":
		if target > currentWeight && features.TrendConfirmCount < paramInt(params, "confirm_count", 3) {
			target = currentWeight
		}
	case "ma_alpha_blend_static":
		w := paramFloat(params, "alpha_weight", 0.5)
		target = (1-w)*maTarget + w*alphaTarget
	case "ma_alpha_blend_dynamic":
		w := paramFloat(params, "alpha_weight_strong", 0.7)
		if features.WeakTrend {
			w = paramFloat(params, "alpha_weight_weak", 0.3)
		} else if !features.StrongTrend {
			w = 0.5
		}
		target = (1-w)*maTarget + w*alphaTarget
	case "ma_core_alpha_boost":
		target = maTarget
		if features.StrongTrend && alphaTarget > maTarget {
			target = maTarget + paramFloat(params, "alpha_boost", 0.35)*(alphaTarget-maTarget)
		}
	case "alpha_core_ma_defense":
		target = alphaTarget
		if features.WeakTrend || features.DrawdownFromATH >= 0.35 {
			w := paramFloat(params, "defense_weight", 0.7)
			target = w*maTarget + (1-w)*alphaTarget
		}
	case "legacy_router_ma_alpha":
		if features.StrongTrend {
			if paramString(params, "strong_route", "alpha") == "ma" {
				target = maTarget
			} else {
				target = alphaTarget
			}
		} else if features.WeakTrend || features.DrawdownFromATH >= 0.35 {
			if paramString(params, "weak_route", "sell_bypass") == "legacy" {
				target = legacyTarget
			} else {
				target = sellTarget
			}
		} else {
			target = legacyTarget
		}
	case "exit_trend_break_fast":
		if features.WeakTrend {
			target = math.Min(target, paramFloat(params, "break_cap", 0.55))
		}
	case "exit_lower_high_confirm":
		if features.LowerHigh && features.WeakTrend {
			target = math.Min(target, paramFloat(params, "break_cap", 0.55))
		}
	case "exit_drawdown_ladder":
		target = math.Min(target, broadDrawdownLadderCap(features.DrawdownFromATH, paramFloat(params, "ladder_shift", 0)))
	case "exit_reclaim_reentry":
		if (features.Reclaim20W || features.Reclaim200D) && target > currentWeight {
			target = math.Max(target, currentWeight+paramFloat(params, "reentry_boost", 0.10))
		}
	case "exit_runner_protection":
		if features.StrongTrend && target < currentWeight {
			target = math.Max(target, paramFloat(params, "runner_floor", 0.35))
		}
	case "vol_scaled_position_price_only":
		if features.RealizedVol90 >= paramFloat(params, "vol_threshold", 0.04) {
			target = math.Min(target, paramFloat(params, "vol_cap", 0.60))
		}
	case "drawdown_scaled_position":
		target = math.Min(target, broadDrawdownCap(features.DrawdownFromATH, paramFloat(params, "risk_scale", 0.9)))
	case "momentum_scaled_position":
		scale := 1 + paramFloat(params, "momentum_weight", 0.25)*quant.ClipFloat64(features.Momentum90+0.5*features.Momentum180, -1, 1)
		target *= scale
	case "equity_curve_guard":
		equityDD := broadUpdateEquityGuard(input, nextState)
		if equityDD >= paramFloat(params, "equity_dd_cap", 0.25) {
			target = math.Min(target, paramFloat(params, "cap", 0.55))
		}
	case "trade_frequency_guard":
		target = baseTarget
	}
	return target
}

func broadTargetFromOutput(out quant.StrategyOutput) float64 {
	if target, ok := floatFromAny(out.Diagnostics["target_weight"]); ok {
		return target
	}
	if target, ok := floatFromAny(out.Diagnostics["target_position"]); ok {
		return target
	}
	return 0
}

func broadCurrentWeight(input quant.StrategyInput) float64 {
	price := comboCurrentPrice(input)
	totalEquity := input.Portfolio.USDTBalance + input.Portfolio.FloatBTC*price
	if totalEquity <= 0 || price <= 0 {
		return 0
	}
	return quant.ClipFloat64(input.Portfolio.FloatBTC*price/totalEquity, 0, 1)
}

func broadFeatures(closes []float64) broadFeatureSet {
	f := broadFeatureSet{Price: 0}
	if len(closes) == 0 {
		return f
	}
	f.Price = closes[len(closes)-1]
	f.MA20W = comboSMA(closes, 140)
	f.MA50W = comboSMA(closes, 350)
	f.MA200D = comboSMA(closes, 200)
	if len(closes) > 140 {
		f.MA20WSlope = safeLogRatio(comboSMA(closes, 140), comboSMA(closes[:len(closes)-1], 140))
	}
	if len(closes) > 350 {
		f.MA50WSlope = safeLogRatio(comboSMA(closes, 350), comboSMA(closes[:len(closes)-1], 350))
	}
	if len(closes) > 90 && closes[len(closes)-91] > 0 {
		f.Momentum90 = f.Price/closes[len(closes)-91] - 1
	}
	if len(closes) > 180 && closes[len(closes)-181] > 0 {
		f.Momentum180 = f.Price/closes[len(closes)-181] - 1
	}
	f.DrawdownFromATH = comboDrawdownFromCloseATH(closes)
	f.RealizedVol90 = broadRealizedVol(closes, 90)
	f.StrongTrend = f.Price > f.MA20W && f.Price > f.MA200D && f.MA20WSlope > 0 && f.Momentum90 > 0
	f.WeakTrend = (f.MA20W > 0 && f.Price < f.MA20W && f.MA20WSlope < 0) || f.Momentum90 < 0
	for _, ok := range []bool{f.MA20W > 0 && f.Price > f.MA20W, f.MA50W > 0 && f.Price > f.MA50W, f.MA200D > 0 && f.Price > f.MA200D, f.MA20WSlope > 0} {
		if ok {
			f.TrendConfirmCount++
		}
	}
	if len(closes) > 1 {
		prev := closes[:len(closes)-1]
		prevPrice := prev[len(prev)-1]
		prev20W := comboSMA(prev, 140)
		prev200D := comboSMA(prev, 200)
		f.Reclaim20W = prev20W > 0 && prevPrice <= prev20W && f.Price > f.MA20W
		f.Reclaim200D = prev200D > 0 && prevPrice <= prev200D && f.Price > f.MA200D
	}
	if len(closes) > 90 {
		recentHigh := maxFloat64(closes[len(closes)-90:])
		prevHigh := maxFloat64(closes[maxInt(0, len(closes)-180):maxInt(0, len(closes)-90)])
		f.NewHigh90 = f.Price >= recentHigh
		f.LowerHigh = prevHigh > 0 && recentHigh < prevHigh*0.98
	}
	return f
}

func broadTrendState(f broadFeatureSet) string {
	switch {
	case f.StrongTrend:
		return "strong_trend"
	case f.WeakTrend:
		return "weak_trend"
	default:
		return "neutral"
	}
}

func broadDrawdownCap(drawdown, scale float64) float64 {
	if scale <= 0 {
		scale = 1
	}
	switch {
	case drawdown >= 0.55*scale:
		return 0.35
	case drawdown >= 0.45*scale:
		return 0.50
	case drawdown >= 0.35*scale:
		return 0.65
	default:
		return 1
	}
}

func broadDrawdownLadderCap(drawdown, shift float64) float64 {
	switch {
	case drawdown >= 0.50+shift:
		return 0.35
	case drawdown >= 0.40+shift:
		return 0.50
	case drawdown >= 0.30+shift:
		return 0.65
	default:
		return 1
	}
}

func broadUpdateEquityGuard(input quant.StrategyInput, nextState map[string]any) float64 {
	price := comboCurrentPrice(input)
	equity := input.Portfolio.USDTBalance + input.Portfolio.FloatBTC*price
	peak, _ := floatFromAny(input.RuntimeState["broad_equity_peak"])
	if equity > peak {
		peak = equity
	}
	nextState["broad_equity_peak"] = peak
	if peak <= 0 || equity <= 0 {
		return 0
	}
	return 1 - equity/peak
}

func broadSubState(state map[string]any, prefix string) map[string]any {
	out := map[string]any{}
	keyPrefix := prefix + "."
	for key, value := range state {
		if strings.HasPrefix(key, keyPrefix) {
			out[strings.TrimPrefix(key, keyPrefix)] = value
		}
	}
	return out
}

func broadMergeSubState(next map[string]any, prefix string, sub map[string]any) {
	keyPrefix := prefix + "."
	for key, value := range sub {
		next[keyPrefix+key] = value
	}
}

func broadUpdateRuntimeState(input quant.StrategyInput, next map[string]any, orders []quant.TradeIntent) {
	monthKey := time.UnixMilli(input.NowMS).UTC().Format("2006-01")
	lastMonth, _ := stringFromAny(input.RuntimeState["broad_trade_month"])
	count := broadMonthlyTradeCount(input.RuntimeState, input.NowMS)
	if lastMonth != monthKey {
		count = 0
	}
	for _, order := range orders {
		switch strings.ToUpper(order.Action) {
		case "BUY":
			next["broad_last_buy_ms"] = input.NowMS
			count++
		case "SELL":
			next["broad_last_sell_ms"] = input.NowMS
			count++
		}
	}
	next["broad_trade_month"] = monthKey
	next["broad_month_trade_count"] = count
}

func broadBarsSinceState(state map[string]any, key string, nowMS int64) int {
	lastMS, ok := int64FromAny(state[key])
	if !ok || lastMS <= 0 {
		return math.MaxInt / 2
	}
	return comboBarsElapsed(lastMS, nowMS)
}

func broadMonthlyTradeCount(state map[string]any, nowMS int64) int {
	monthKey := time.UnixMilli(nowMS).UTC().Format("2006-01")
	lastMonth, _ := stringFromAny(state["broad_trade_month"])
	if lastMonth != monthKey {
		return 0
	}
	count, _ := int64FromAny(state["broad_month_trade_count"])
	return int(count)
}

func buildBroadRows(fullRuns []broadRunResult, recentRuns, bearRuns map[string]backtest.Metrics) []broadRunRow {
	fullByName := map[string]broadRunResult{}
	for _, run := range fullRuns {
		fullByName[run.Spec.PresetName] = run
	}
	ma := fullByName[maRunName].Metrics
	alpha := fullByName[alphaRunName].Metrics
	rows := make([]broadRunRow, 0, len(fullRuns))
	for _, run := range fullRuns {
		recent := recentRuns[run.Spec.PresetName]
		bear := bearRuns[run.Spec.PresetName]
		row := broadRunRow{
			Family:                         run.Spec.Family,
			PresetName:                     run.Spec.PresetName,
			Parameters:                     cloneParamMap(run.Spec.Parameters),
			BaseStrategy:                   run.Spec.BaseStrategy,
			ResearchOnly:                   run.Spec.ResearchOnly,
			ROI:                            run.Metrics.ROI,
			CAGR:                           run.Metrics.CAGR,
			MaxDD:                          run.Metrics.MaxDrawdown,
			MAR:                            run.Metrics.MAR,
			Sharpe:                         run.Metrics.Sharpe,
			Sortino:                        run.Metrics.Sortino,
			Turnover:                       run.Metrics.Turnover,
			Trades:                         run.Metrics.Trades,
			TimeInMarket:                   run.Metrics.TimeInMarket,
			AveragePosition:                avgFloat64(run.Metrics.PositionCurve),
			AverageHoldingPeriod:           run.Metrics.AverageHoldingPeriod,
			WinRate:                        run.Metrics.WinRate,
			ProfitFactor:                   run.Metrics.ProfitFactor,
			FeeImpact:                      run.Metrics.FeeImpact,
			SlippageImpact:                 run.Metrics.SlippageImpact,
			MaxMissedRally:                 run.Metrics.MaxMissedRally,
			ROI20240420:                    recent.ROI,
			MAR2024:                        recent.MAR,
			MaxDD2024:                      recent.MaxDrawdown,
			Bear2022ROI:                    bear.ROI,
			Bear2022MaxDD:                  bear.MaxDrawdown,
			Bear2022MAR:                    bear.MAR,
			ROIRetentionVsMA:               safeRatio(run.Metrics.ROI, ma.ROI),
			ROIRetentionVsAlpha:            safeRatio(run.Metrics.ROI, alpha.ROI),
			TurnoverReductionVsMA:          safeRatio(ma.Turnover-run.Metrics.Turnover, math.Max(ma.Turnover, 1e-9)),
			TurnoverReductionVsAlpha:       safeRatio(alpha.Turnover-run.Metrics.Turnover, math.Max(alpha.Turnover, 1e-9)),
			MaxDDDeltaVsMA:                 run.Metrics.MaxDrawdown - ma.MaxDrawdown,
			MaxDDDeltaVsAlpha:              run.Metrics.MaxDrawdown - alpha.MaxDrawdown,
			MARDeltaVsMA:                   run.Metrics.MAR - ma.MAR,
			MARDeltaVsAlpha:                run.Metrics.MAR - alpha.MAR,
			BuyFilteredCount:               run.Stats.BuyFilteredCount,
			SellBypassTriggerCount:         run.Stats.SellBypassTriggerCount,
			OrdinaryRebalanceFilteredCount: run.Stats.OrdinaryRebalanceFilteredCount,
			DirectionalBuyAllowedCount:     run.Stats.DirectionalBuyAllowedCount,
			WhipsawTradeCount:              run.Stats.WhipsawTradeCount,
			SmallRebalanceTradeCount:       run.Stats.SmallRebalanceTradeCount,
		}
		if run.Spec.BaseStrategy == broadBaseAlpha {
			row.MissedRallyVsBase = approximateMissedRallyVsBase(alpha, run.Metrics)
			row.AvoidedDrawdownVsBase = alpha.MaxDrawdown - run.Metrics.MaxDrawdown
		} else {
			row.MissedRallyVsBase = approximateMissedRallyVsBase(ma, run.Metrics)
			row.AvoidedDrawdownVsBase = ma.MaxDrawdown - run.Metrics.MaxDrawdown
		}
		row.PassedBasicGate, row.PassedStrongGate, row.PassedGates, row.FailedGates = broadGateResult(row)
		row.ResearchScore = broadResearchScore(row)
		switch {
		case row.PassedStrongGate:
			row.Verdict = "watchlist"
		case row.PassedBasicGate:
			row.Verdict = "research"
		default:
			row.Verdict = "reject"
		}
		rows = append(rows, row)
	}
	return rows
}

func broadGateResult(row broadRunRow) (bool, bool, []string, []string) {
	passed := []string{}
	failed := []string{}
	add := func(name string, ok bool) {
		if ok {
			passed = append(passed, name)
			return
		}
		failed = append(failed, name)
	}
	basicChecks := []struct {
		name string
		ok   bool
	}{
		{"basic ROI >= 300", row.ROI >= 300},
		{"basic MAR >= 1.20", row.MAR >= 1.20},
		{"basic MaxDD <= 0.52", row.MaxDD <= 0.52},
		{"basic Turnover <= 8000", row.Turnover <= 8000},
		{"basic 2024 ROI >= 0.10", row.ROI20240420 >= 0.10},
		{"basic 2024 MAR >= 0.18", row.MAR2024 >= 0.18},
	}
	basic := true
	for _, check := range basicChecks {
		if !check.ok {
			basic = false
		}
		add(check.name, check.ok)
	}
	strongChecks := []struct {
		name string
		ok   bool
	}{
		{"strong ROI >= 311", row.ROI >= 311},
		{"strong MAR >= 1.25", row.MAR >= 1.25},
		{"strong MaxDD <= 0.48", row.MaxDD <= 0.48},
		{"strong Turnover <= 5000", row.Turnover <= 5000},
		{"strong 2024 ROI >= 0.12", row.ROI20240420 >= 0.12},
		{"strong 2024 MAR >= 0.24", row.MAR2024 >= 0.24},
		{"strong 2022 bear MaxDD <= 0.25", row.Bear2022MaxDD > 0 && row.Bear2022MaxDD <= 0.25},
	}
	strong := true
	for _, check := range strongChecks {
		if !check.ok {
			strong = false
		}
		add(check.name, check.ok)
	}
	return basic, strong, passed, failed
}

func broadResearchScore(row broadRunRow) float64 {
	marScore := 30 * quant.ClipFloat64(row.MAR/1.25, 0, 1.5)
	retentionScore := 20 * quant.ClipFloat64(math.Max(row.ROIRetentionVsMA, row.ROIRetentionVsAlpha), 0, 1.2)
	ddScore := 20 * quant.ClipFloat64((-row.MaxDDDeltaVsMA)/0.20, -1, 1)
	turnoverScore := 15 * quant.ClipFloat64(row.TurnoverReductionVsMA, -1, 1)
	recentScore := 10 * (0.5*quant.ClipFloat64(row.ROI20240420/0.12, -1, 1.5) + 0.5*quant.ClipFloat64(row.MAR2024/0.24, -1, 1.5))
	bearScore := 0.0
	if row.Bear2022MaxDD > 0 {
		bearScore = 5 * quant.ClipFloat64((0.35-row.Bear2022MaxDD)/0.10, -1, 1)
	}
	return marScore + retentionScore + ddScore + turnoverScore + recentScore + bearScore
}

func rankBroadRows(rows []broadRunRow) {
	sort.SliceStable(rows, func(i, j int) bool {
		if rows[i].ResearchScore == rows[j].ResearchScore {
			return rows[i].MAR > rows[j].MAR
		}
		return rows[i].ResearchScore > rows[j].ResearchScore
	})
	for i := range rows {
		rows[i].Rank = i + 1
	}
}

func selectBroadTopN(rows []broadRunRow, n int) []broadRunRow {
	if n > len(rows) {
		n = len(rows)
	}
	out := make([]broadRunRow, n)
	copy(out, rows[:n])
	return out
}

func broadSpecsForRows(specs []broadRunSpec, rows []broadRunRow) []broadRunSpec {
	byName := map[string]broadRunSpec{}
	for _, spec := range specs {
		byName[spec.PresetName] = spec
	}
	out := make([]broadRunSpec, 0, len(rows))
	for _, row := range rows {
		if spec, ok := byName[row.PresetName]; ok {
			out = append(out, spec)
		}
	}
	return out
}

func broadAppendComparisonSpecs(allSpecs, selected []broadRunSpec) []broadRunSpec {
	seen := map[string]bool{}
	for _, spec := range selected {
		seen[spec.PresetName] = true
	}
	need := map[string]bool{legacyRunName: true, maRunName: true}
	for _, spec := range allSpecs {
		if need[spec.PresetName] && !seen[spec.PresetName] {
			selected = append(selected, spec)
			seen[spec.PresetName] = true
		}
	}
	return selected
}

func evaluateBroadMultiStart(ctx context.Context, bars []quant.Bar, specs []broadRunSpec) (broadMultiStartReport, error) {
	report := broadMultiStartReport{}
	for _, startDate := range broadMultiStartDates {
		startMS, err := parseDate(startDate)
		if err != nil {
			return report, err
		}
		if !comboStartAvailable(bars, startMS) {
			report.Skipped = append(report.Skipped, skipRecord{StartDate: startDate, Reason: "start date unavailable in KLine table"})
			continue
		}
		runs, err := runBroadResearchSpecs(ctx, bars, startMS, specs)
		if err != nil {
			return report, fmt.Errorf("multi-start %s: %w", startDate, err)
		}
		for _, run := range runs {
			report.Rows = append(report.Rows, broadMultiStartRow{
				StartDate:  startDate,
				Family:     run.Spec.Family,
				PresetName: run.Spec.PresetName,
				ROI:        run.Metrics.ROI,
				CAGR:       run.Metrics.CAGR,
				MaxDD:      run.Metrics.MaxDrawdown,
				MAR:        run.Metrics.MAR,
				Turnover:   run.Metrics.Turnover,
				Trades:     run.Metrics.Trades,
			})
		}
	}
	report.Summaries = summarizeBroadMultiStart(report.Rows)
	return report, nil
}

func summarizeBroadMultiStart(rows []broadMultiStartRow) []broadMultiStartSummary {
	byName := map[string][]broadMultiStartRow{}
	byStartName := map[string]broadMultiStartRow{}
	for _, row := range rows {
		byName[row.PresetName] = append(byName[row.PresetName], row)
		byStartName[row.StartDate+"|"+row.PresetName] = row
	}
	out := make([]broadMultiStartSummary, 0, len(byName))
	for name, group := range byName {
		summary := broadMultiStartSummary{PresetName: name, Family: group[0].Family, EvaluationCount: len(group)}
		var rois, mars []float64
		var sumROI, sumMAR float64
		for _, row := range group {
			rois = append(rois, row.ROI)
			mars = append(mars, row.MAR)
			sumROI += row.ROI
			sumMAR += row.MAR
			if row.MaxDD > summary.WorstMaxDD {
				summary.WorstMaxDD = row.MaxDD
			}
			if row.ROI > 0 {
				summary.PositiveROICount++
			}
			if legacy, ok := byStartName[row.StartDate+"|"+legacyRunName]; ok && row.MAR > legacy.MAR {
				summary.MARAboveLegacyCount++
			}
			if ma, ok := byStartName[row.StartDate+"|"+maRunName]; ok {
				if row.MaxDD < ma.MaxDD {
					summary.MaxDDBelowMACount++
				}
				if row.Turnover < ma.Turnover {
					summary.TurnoverReductionVsMACount++
				}
			}
			if row.StartDate == "2024-04-20" {
				summary.ROI20240420 = row.ROI
				summary.MAR2024 = row.MAR
			}
		}
		if len(group) > 0 {
			summary.MeanROI = sumROI / float64(len(group))
			summary.MeanMAR = sumMAR / float64(len(group))
			summary.MedianROI = median(rois)
			summary.MedianMAR = median(mars)
		}
		out = append(out, summary)
	}
	sort.SliceStable(out, func(i, j int) bool {
		if out[i].MeanMAR == out[j].MeanMAR {
			return out[i].MeanROI > out[j].MeanROI
		}
		return out[i].MeanMAR > out[j].MeanMAR
	})
	return out
}

func buildBroadFamilySummary(rows []broadRunRow) []broadFamilySummary {
	byFamily := map[string][]broadRunRow{}
	for _, row := range rows {
		byFamily[row.Family] = append(byFamily[row.Family], row)
	}
	families := make([]string, 0, len(byFamily))
	for family := range byFamily {
		families = append(families, family)
	}
	sort.Strings(families)
	out := make([]broadFamilySummary, 0, len(families))
	for _, family := range families {
		group := byFamily[family]
		summary := broadFamilySummary{Family: family, RunCount: len(group), BestRun: group[0].PresetName, BestScore: group[0].ResearchScore}
		var sum float64
		for _, row := range group {
			sum += row.ResearchScore
			if row.ResearchScore > summary.BestScore {
				summary.BestScore = row.ResearchScore
				summary.BestRun = row.PresetName
			}
			if row.PassedBasicGate {
				summary.PassedBasicCount++
			}
			if row.PassedStrongGate {
				summary.PassedStrongCount++
			}
		}
		if len(group) > 0 {
			summary.MeanScore = sum / float64(len(group))
		}
		if summary.PassedBasicCount > 0 {
			summary.Notes = "continue research: at least one preset passed the basic gate"
		} else {
			summary.Notes = "reject for now: no preset passed the basic gate"
		}
		out = append(out, summary)
	}
	sort.SliceStable(out, func(i, j int) bool { return out[i].BestScore > out[j].BestScore })
	return out
}

func buildBroadExplorationConclusion(rows []broadRunRow, families []broadFamilySummary) broadExplorationConclusion {
	out := broadExplorationConclusion{
		BestByROI:              bestBroadMetricBy(rows, func(a, b broadRunRow) bool { return a.ROI > b.ROI }),
		BestByMAR:              bestBroadMetricBy(rows, func(a, b broadRunRow) bool { return a.MAR > b.MAR }),
		BestByMaxDD:            bestBroadMetricBy(rows, func(a, b broadRunRow) bool { return a.MaxDD < b.MaxDD }),
		BestByTurnover:         bestBroadMetricBy(rows, func(a, b broadRunRow) bool { return a.Turnover < b.Turnover }),
		BestRecent2024:         bestBroadMetricBy(rows, func(a, b broadRunRow) bool { return a.MAR2024 > b.MAR2024 }),
		MostPromisingRun:       "none",
		ShouldEnterGASearch:    false,
		KeepDefaultLegacy:      true,
		ShouldContinueResearch: false,
		NextParameterFocus: []string{
			"ma_core_alpha_boost trend confirmation",
			"alpha_slow_buy_fast_sell min_delta/cooldown",
			"dynamic alpha/MA routing under weak trend",
			"position caps that do not over-sacrifice ROI",
		},
	}
	if len(rows) > 0 {
		out.MostPromisingRun = rows[0].PresetName
		out.ShouldContinueResearch = rows[0].Verdict == "watchlist" || rows[0].Verdict == "research"
		out.Reason = fmt.Sprintf("%s ranked first with score=%.4f verdict=%s; keep default legacy and do not enter GA from this deterministic sweep alone", rows[0].PresetName, rows[0].ResearchScore, rows[0].Verdict)
	}
	if len(families) > 0 {
		out.BestFamily = families[0].Family
	}
	for _, row := range rows {
		if row.Verdict == "watchlist" || row.Verdict == "research" {
			out.TopWatchlistCandidates = append(out.TopWatchlistCandidates, broadWatchlistItem{
				PresetName:  row.PresetName,
				Family:      row.Family,
				Metrics:     row,
				PassedGates: row.PassedGates,
				Reason:      fmt.Sprintf("score %.4f with verdict=%s", row.ResearchScore, row.Verdict),
			})
			if len(out.TopWatchlistCandidates) >= 10 {
				break
			}
		}
	}
	for _, family := range families {
		if family.PassedBasicCount == 0 {
			out.RejectedFamilies = append(out.RejectedFamilies, family.Family)
		}
	}
	return out
}

func bestBroadMetricBy(rows []broadRunRow, better func(broadRunRow, broadRunRow) bool) string {
	if len(rows) == 0 {
		return ""
	}
	best := rows[0]
	for _, row := range rows[1:] {
		if better(row, best) {
			best = row
		}
	}
	return best.PresetName
}

func buildStrategyBehaviorDiagnostics(runs []broadRunResult, bars []quant.Bar) map[string]strategyBehaviorDiagnostic {
	want := map[string]bool{
		legacyRunName:     true,
		alphaRunName:      true,
		maRunName:         true,
		sellBypassRunName: true,
	}
	out := map[string]strategyBehaviorDiagnostic{}
	for _, run := range runs {
		if !want[run.Spec.PresetName] {
			continue
		}
		out[run.Spec.PresetName] = strategyBehaviorDiagnosticFromMetrics(run.Metrics, bars)
	}
	return out
}

func strategyBehaviorDiagnosticFromMetrics(metrics backtest.Metrics, bars []quant.Bar) strategyBehaviorDiagnostic {
	diag := strategyBehaviorDiagnostic{
		AvgPosition:                avgFloat64(metrics.PositionCurve),
		MedianPosition:             median(metrics.PositionCurve),
		MaxPosition:                maxFloat64(metrics.PositionCurve),
		TimeInMarket:               metrics.TimeInMarket,
		Turnover:                   metrics.Turnover,
		Trades:                     metrics.Trades,
		AvgTradeSize:               broadAverageTradeSize(metrics.RebalanceEvents),
		AvgHoldingPeriod:           metrics.AverageHoldingPeriod,
		PositionChangeDistribution: broadPositionChangeDistribution(metrics.PositionCurve),
		PNLByPositionBucket:        broadPNLByPositionBucket(metrics),
		PNLByCycleState:            broadPNLByCycleState(metrics),
		PNLByTrendState:            broadPNLByTrendState(metrics, bars),
		PNLByDrawdownBucket:        broadPNLByDrawdownBucket(metrics),
		PNLByYear:                  broadPNLByYear(metrics),
		PNLByMarketPhase:           broadPNLByTrendState(metrics, bars),
		DrawdownByYear:             broadDrawdownByYear(metrics),
		TurnoverByYear:             broadTurnoverByYear(metrics.RebalanceEvents),
		TurnoverByState:            broadTurnoverByState(metrics.RebalanceEvents),
		MissedRallyAfterReduce:     broadReduceOutcome(metrics.RebalanceEvents, bars, true),
		AvoidedDrawdownAfterReduce: broadReduceOutcome(metrics.RebalanceEvents, bars, false),
		LateEntryCount:             broadLateEntryCount(metrics.RebalanceEvents, bars),
		EarlyExitCount:             broadEarlyExitCount(metrics.RebalanceEvents),
		WhipsawTradeCount:          broadWhipsawTradeCount(metrics.RebalanceEvents),
		SmallRebalanceTradeCount:   broadSmallRebalanceTradeCount(metrics.RebalanceEvents),
	}
	diag.MaxDDPeriodStart, diag.MaxDDPeriodEnd, diag.MaxDDPositionPath = broadMaxDDPath(metrics)
	return diag
}

func broadMaxDDPath(metrics backtest.Metrics) (string, string, []broadPositionPoint) {
	if len(metrics.EquityCurve) == 0 || len(metrics.EquityTimestamps) != len(metrics.EquityCurve) {
		return "", "", nil
	}
	peakIdx, troughIdx := 0, 0
	peak := metrics.EquityCurve[0]
	maxDD := 0.0
	currentPeakIdx := 0
	for i, equity := range metrics.EquityCurve {
		if equity > peak {
			peak = equity
			currentPeakIdx = i
		}
		if peak > 0 {
			dd := 1 - equity/peak
			if dd > maxDD {
				maxDD = dd
				peakIdx = currentPeakIdx
				troughIdx = i
			}
		}
	}
	points := []broadPositionPoint{}
	for _, idx := range uniqueInts([]int{peakIdx, (peakIdx + troughIdx) / 2, troughIdx}) {
		if idx >= 0 && idx < len(metrics.EquityCurve) {
			pos := 0.0
			if idx < len(metrics.PositionCurve) {
				pos = metrics.PositionCurve[idx]
			}
			points = append(points, broadPositionPoint{
				Date:     time.UnixMilli(metrics.EquityTimestamps[idx]).UTC().Format("2006-01-02"),
				Position: pos,
				Equity:   metrics.EquityCurve[idx],
			})
		}
	}
	return time.UnixMilli(metrics.EquityTimestamps[peakIdx]).UTC().Format("2006-01-02"),
		time.UnixMilli(metrics.EquityTimestamps[troughIdx]).UTC().Format("2006-01-02"),
		points
}

func writeBroadExplorationArtifacts(outDir string, rep broadExplorationReport) (map[string]string, error) {
	if err := os.MkdirAll(outDir, 0o755); err != nil {
		return nil, err
	}
	artifacts := map[string]string{
		"report_json":        filepath.Join(outDir, "cyclepivot_broad_exploration_report.json"),
		"summary_csv":        filepath.Join(outDir, "cyclepivot_broad_exploration_summary.csv"),
		"top20_csv":          filepath.Join(outDir, "cyclepivot_broad_exploration_top20.csv"),
		"multistart_csv":     filepath.Join(outDir, "cyclepivot_broad_exploration_multistart.csv"),
		"family_summary_csv": filepath.Join(outDir, "cyclepivot_broad_exploration_family_summary.csv"),
	}
	reportCopy := rep
	reportCopy.Artifacts = map[string]string{}
	for key, path := range artifacts {
		reportCopy.Artifacts[key] = filepath.ToSlash(path)
	}
	if err := writeJSON(artifacts["report_json"], reportCopy); err != nil {
		return nil, err
	}
	if err := writeBroadSummaryCSV(artifacts["summary_csv"], rep.Rows); err != nil {
		return nil, err
	}
	if err := writeBroadSummaryCSV(artifacts["top20_csv"], rep.Top20); err != nil {
		return nil, err
	}
	if err := writeBroadMultiStartCSV(artifacts["multistart_csv"], rep.MultiStart.Rows, rep.MultiStart.Summaries); err != nil {
		return nil, err
	}
	if err := writeBroadFamilySummaryCSV(artifacts["family_summary_csv"], rep.FamilySummary); err != nil {
		return nil, err
	}
	for key, path := range artifacts {
		artifacts[key] = filepath.ToSlash(path)
	}
	return artifacts, nil
}

func writeBroadSummaryCSV(path string, rows []broadRunRow) error {
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	header := []string{"rank", "family", "preset_name", "base_strategy", "research_only", "parameters", "ROI", "CAGR", "MaxDD", "MAR", "Sharpe", "Sortino", "Turnover", "Trades", "TimeInMarket", "AveragePosition", "AverageHoldingPeriod", "WinRate", "ProfitFactor", "FeeImpact", "SlippageImpact", "MaxMissedRally", "2024 ROI", "2024 MAR", "2024 MaxDD", "2022 Bear ROI", "2022 Bear MaxDD", "2022 Bear MAR", "ROI retention vs MA", "ROI retention vs alpha", "Turnover reduction vs MA", "Turnover reduction vs alpha", "MaxDD delta vs MA", "MaxDD delta vs alpha", "MAR delta vs MA", "MAR delta vs alpha", "buy_filtered_count", "sell_bypass_trigger_count", "ordinary_rebalance_filtered_count", "directional_buy_allowed_count", "missed_rally_vs_base", "avoided_drawdown_vs_base", "whipsaw_trade_count", "small_rebalance_trade_count", "passed_basic_gate", "passed_strong_gate", "research_score", "verdict", "passed_gates", "failed_gates"}
	if err := w.Write(header); err != nil {
		return err
	}
	for _, row := range rows {
		if err := w.Write([]string{
			strconv.Itoa(row.Rank),
			row.Family,
			row.PresetName,
			row.BaseStrategy,
			strconv.FormatBool(row.ResearchOnly),
			paramMapString(row.Parameters),
			floatString(row.ROI),
			floatString(row.CAGR),
			floatString(row.MaxDD),
			floatString(row.MAR),
			floatString(row.Sharpe),
			floatString(row.Sortino),
			floatString(row.Turnover),
			strconv.Itoa(row.Trades),
			floatString(row.TimeInMarket),
			floatString(row.AveragePosition),
			floatString(row.AverageHoldingPeriod),
			floatString(row.WinRate),
			floatString(row.ProfitFactor),
			floatString(row.FeeImpact),
			floatString(row.SlippageImpact),
			floatString(row.MaxMissedRally),
			floatString(row.ROI20240420),
			floatString(row.MAR2024),
			floatString(row.MaxDD2024),
			floatString(row.Bear2022ROI),
			floatString(row.Bear2022MaxDD),
			floatString(row.Bear2022MAR),
			floatString(row.ROIRetentionVsMA),
			floatString(row.ROIRetentionVsAlpha),
			floatString(row.TurnoverReductionVsMA),
			floatString(row.TurnoverReductionVsAlpha),
			floatString(row.MaxDDDeltaVsMA),
			floatString(row.MaxDDDeltaVsAlpha),
			floatString(row.MARDeltaVsMA),
			floatString(row.MARDeltaVsAlpha),
			strconv.Itoa(row.BuyFilteredCount),
			strconv.Itoa(row.SellBypassTriggerCount),
			strconv.Itoa(row.OrdinaryRebalanceFilteredCount),
			strconv.Itoa(row.DirectionalBuyAllowedCount),
			floatString(row.MissedRallyVsBase),
			floatString(row.AvoidedDrawdownVsBase),
			strconv.Itoa(row.WhipsawTradeCount),
			strconv.Itoa(row.SmallRebalanceTradeCount),
			strconv.FormatBool(row.PassedBasicGate),
			strconv.FormatBool(row.PassedStrongGate),
			floatString(row.ResearchScore),
			row.Verdict,
			strings.Join(row.PassedGates, "|"),
			strings.Join(row.FailedGates, "|"),
		}); err != nil {
			return err
		}
	}
	return w.Error()
}

func writeBroadMultiStartCSV(path string, rows []broadMultiStartRow, summaries []broadMultiStartSummary) error {
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	header := []string{"section", "start_date", "family", "preset_name", "ROI", "CAGR", "MaxDD", "MAR", "Turnover", "Trades", "mean_ROI", "median_ROI", "mean_MAR", "median_MAR", "worst_MaxDD", "positive_ROI_count", "MAR_above_legacy_count", "MaxDD_below_MA_count", "Turnover_reduction_vs_MA_count", "2024_ROI", "2024_MAR", "evaluation_count"}
	if err := w.Write(header); err != nil {
		return err
	}
	for _, row := range rows {
		if err := w.Write([]string{"row", row.StartDate, row.Family, row.PresetName, floatString(row.ROI), floatString(row.CAGR), floatString(row.MaxDD), floatString(row.MAR), floatString(row.Turnover), strconv.Itoa(row.Trades), "", "", "", "", "", "", "", "", "", "", "", ""}); err != nil {
			return err
		}
	}
	for _, summary := range summaries {
		if err := w.Write([]string{"summary", "", summary.Family, summary.PresetName, "", "", "", "", "", "", floatString(summary.MeanROI), floatString(summary.MedianROI), floatString(summary.MeanMAR), floatString(summary.MedianMAR), floatString(summary.WorstMaxDD), strconv.Itoa(summary.PositiveROICount), strconv.Itoa(summary.MARAboveLegacyCount), strconv.Itoa(summary.MaxDDBelowMACount), strconv.Itoa(summary.TurnoverReductionVsMACount), floatString(summary.ROI20240420), floatString(summary.MAR2024), strconv.Itoa(summary.EvaluationCount)}); err != nil {
			return err
		}
	}
	return w.Error()
}

func writeBroadFamilySummaryCSV(path string, rows []broadFamilySummary) error {
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	if err := w.Write([]string{"family", "run_count", "best_run", "mean_score", "best_score", "passed_basic_count", "passed_strong_count", "notes"}); err != nil {
		return err
	}
	for _, row := range rows {
		if err := w.Write([]string{row.Family, strconv.Itoa(row.RunCount), row.BestRun, floatString(row.MeanScore), floatString(row.BestScore), strconv.Itoa(row.PassedBasicCount), strconv.Itoa(row.PassedStrongCount), row.Notes}); err != nil {
			return err
		}
	}
	return w.Error()
}

func broadAverageTradeSize(events []backtest.RebalanceEvent) float64 {
	if len(events) == 0 {
		return 0
	}
	sum := 0.0
	count := 0
	for _, event := range events {
		for _, order := range event.Orders {
			sum += broadOrderNotional(order, event.Price)
			count++
		}
	}
	return safeRatio(sum, float64(count))
}

func broadPositionChangeDistribution(positions []float64) map[string]int {
	out := map[string]int{"small_lt_3pct": 0, "medium_3_10pct": 0, "large_gte_10pct": 0}
	for i := 1; i < len(positions); i++ {
		delta := math.Abs(positions[i] - positions[i-1])
		switch {
		case delta < 0.03:
			out["small_lt_3pct"]++
		case delta < 0.10:
			out["medium_3_10pct"]++
		default:
			out["large_gte_10pct"]++
		}
	}
	return out
}

func broadPNLByPositionBucket(metrics backtest.Metrics) map[string]float64 {
	out := map[string]float64{}
	n := minInt(len(metrics.EquityCurve), len(metrics.PositionCurve))
	for i := 1; i < n; i++ {
		out[broadPositionBucket(metrics.PositionCurve[i-1])] += metrics.EquityCurve[i] - metrics.EquityCurve[i-1]
	}
	return out
}

func broadPNLByCycleState(metrics backtest.Metrics) map[string]float64 {
	if metrics.AdaptiveDiagnostics != nil && len(metrics.AdaptiveDiagnostics.PnLByState) > 0 {
		return cloneFloatMap(metrics.AdaptiveDiagnostics.PnLByState)
	}
	return map[string]float64{"unknown": lastMinusFirst(metrics.EquityCurve)}
}

func broadPNLByTrendState(metrics backtest.Metrics, bars []quant.Bar) map[string]float64 {
	out := map[string]float64{}
	barByTime := map[int64]int{}
	for i, bar := range bars {
		barByTime[bar.OpenTime] = i
	}
	for i := 1; i < len(metrics.EquityCurve) && i < len(metrics.EquityTimestamps); i++ {
		idx, ok := barByTime[metrics.EquityTimestamps[i-1]]
		if !ok {
			out["unknown"] += metrics.EquityCurve[i] - metrics.EquityCurve[i-1]
			continue
		}
		closes := make([]float64, 0, idx+1)
		for _, bar := range bars[:idx+1] {
			closes = append(closes, bar.Close)
		}
		out[broadTrendState(broadFeatures(closes))] += metrics.EquityCurve[i] - metrics.EquityCurve[i-1]
	}
	return out
}

func broadPNLByDrawdownBucket(metrics backtest.Metrics) map[string]float64 {
	out := map[string]float64{}
	peak := 0.0
	for i := 1; i < len(metrics.EquityCurve); i++ {
		if metrics.EquityCurve[i-1] > peak {
			peak = metrics.EquityCurve[i-1]
		}
		dd := 0.0
		if peak > 0 {
			dd = 1 - metrics.EquityCurve[i-1]/peak
		}
		out[broadDrawdownBucket(dd)] += metrics.EquityCurve[i] - metrics.EquityCurve[i-1]
	}
	return out
}

func broadPNLByYear(metrics backtest.Metrics) map[string]float64 {
	out := map[string]float64{}
	for i := 1; i < len(metrics.EquityCurve) && i < len(metrics.EquityTimestamps); i++ {
		year := time.UnixMilli(metrics.EquityTimestamps[i]).UTC().Format("2006")
		out[year] += metrics.EquityCurve[i] - metrics.EquityCurve[i-1]
	}
	return out
}

func broadDrawdownByYear(metrics backtest.Metrics) map[string]float64 {
	byYear := map[string][]float64{}
	for i, equity := range metrics.EquityCurve {
		if i >= len(metrics.EquityTimestamps) {
			break
		}
		year := time.UnixMilli(metrics.EquityTimestamps[i]).UTC().Format("2006")
		byYear[year] = append(byYear[year], equity)
	}
	out := map[string]float64{}
	for year, values := range byYear {
		out[year] = maxDrawdownFromCurve(values)
	}
	return out
}

func broadTurnoverByYear(events []backtest.RebalanceEvent) map[string]float64 {
	out := map[string]float64{}
	for _, event := range events {
		year := time.UnixMilli(event.TimestampMS).UTC().Format("2006")
		for _, order := range event.Orders {
			out[year] += broadOrderNotional(order, event.Price)
		}
	}
	return out
}

func broadTurnoverByState(events []backtest.RebalanceEvent) map[string]float64 {
	out := map[string]float64{}
	for _, event := range events {
		state := comboStateKey(event.Diagnostics)
		if state == "" {
			state = "unknown"
		}
		for _, order := range event.Orders {
			out[state] += broadOrderNotional(order, event.Price)
		}
	}
	return out
}

func broadReduceOutcome(events []backtest.RebalanceEvent, bars []quant.Bar, missed bool) float64 {
	barByTime := map[int64]int{}
	for i, bar := range bars {
		barByTime[bar.OpenTime] = i
	}
	out := 0.0
	for _, event := range events {
		if !hasOrderAction(event.Orders, "SELL") {
			continue
		}
		idx, ok := barByTime[event.TimestampMS]
		if !ok || idx+30 >= len(bars) || event.Price <= 0 {
			continue
		}
		ret := bars[idx+30].Close/event.Price - 1
		reduction := math.Max(0, broadEventPosition(event.PortfolioBefore, event.Price)-broadEventPosition(event.PortfolioAfter, event.Price))
		if missed && ret > 0 {
			out += ret * reduction
		}
		if !missed && ret < 0 {
			out += -ret * reduction
		}
	}
	return out
}

func broadLateEntryCount(events []backtest.RebalanceEvent, bars []quant.Bar) int {
	barByTime := map[int64]int{}
	for i, bar := range bars {
		barByTime[bar.OpenTime] = i
	}
	count := 0
	for _, event := range events {
		if !hasOrderAction(event.Orders, "BUY") {
			continue
		}
		idx, ok := barByTime[event.TimestampMS]
		if !ok || idx < 90 {
			continue
		}
		if bars[idx].Close/bars[idx-90].Close-1 > 0.25 {
			count++
		}
	}
	return count
}

func broadEarlyExitCount(events []backtest.RebalanceEvent) int {
	count := 0
	for _, event := range events {
		if hasOrderAction(event.Orders, "SELL") {
			if state, ok := stringFromAny(event.Diagnostics["broad_trend_state"]); ok && state == "strong_trend" {
				count++
			}
		}
	}
	return count
}

func broadWhipsawTradeCount(events []backtest.RebalanceEvent) int {
	count := 0
	lastAction := ""
	lastMS := int64(0)
	for _, event := range events {
		action := broadFirstOrderAction(event.Orders)
		if action == "" {
			continue
		}
		if lastAction != "" && action != lastAction && comboBarsElapsed(lastMS, event.TimestampMS) <= 14 {
			count++
		}
		lastAction = action
		lastMS = event.TimestampMS
	}
	return count
}

func broadSmallRebalanceTradeCount(events []backtest.RebalanceEvent) int {
	count := 0
	for _, event := range events {
		before := broadEventPosition(event.PortfolioBefore, event.Price)
		after := broadEventPosition(event.PortfolioAfter, event.Price)
		if len(event.Orders) > 0 && math.Abs(after-before) < 0.03 {
			count += len(event.Orders)
		}
	}
	return count
}

func broadEventPosition(portfolio quant.PortfolioSnapshot, price float64) float64 {
	equity := portfolio.USDTBalance + portfolio.FloatBTC*price
	if equity <= 0 || price <= 0 {
		return 0
	}
	return quant.ClipFloat64(portfolio.FloatBTC*price/equity, 0, 1)
}

func broadOrderNotional(order quant.TradeIntent, price float64) float64 {
	if strings.EqualFold(order.Action, "BUY") {
		return math.Abs(order.AmountUSDT)
	}
	return math.Abs(order.QtyAsset * price)
}

func broadFirstOrderAction(orders []quant.TradeIntent) string {
	for _, order := range orders {
		if strings.EqualFold(order.Action, "BUY") || strings.EqualFold(order.Action, "SELL") {
			return strings.ToUpper(order.Action)
		}
	}
	return ""
}

func broadPositionBucket(position float64) string {
	switch {
	case position < 0.25:
		return "0_25"
	case position < 0.50:
		return "25_50"
	case position < 0.75:
		return "50_75"
	default:
		return "75_100"
	}
}

func broadDrawdownBucket(dd float64) string {
	switch {
	case dd < 0.15:
		return "dd_0_15"
	case dd < 0.35:
		return "dd_15_35"
	case dd < 0.55:
		return "dd_35_55"
	default:
		return "dd_55_plus"
	}
}

func broadRealizedVol(closes []float64, n int) float64 {
	if len(closes) < n+1 {
		return 0
	}
	start := len(closes) - n
	var returns []float64
	for i := start; i < len(closes); i++ {
		if closes[i-1] > 0 && closes[i] > 0 {
			returns = append(returns, math.Log(closes[i]/closes[i-1]))
		}
	}
	return stdDev(returns)
}

func safeLogRatio(a, b float64) float64 {
	if a <= 0 || b <= 0 {
		return 0
	}
	return math.Log(a / b)
}

func stdDev(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	mean := avgFloat64(values)
	var sum float64
	for _, value := range values {
		d := value - mean
		sum += d * d
	}
	return math.Sqrt(sum / float64(len(values)))
}

func avgFloat64(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sum := 0.0
	for _, value := range values {
		sum += value
	}
	return sum / float64(len(values))
}

func maxFloat64(values []float64) float64 {
	maxValue := 0.0
	for i, value := range values {
		if i == 0 || value > maxValue {
			maxValue = value
		}
	}
	return maxValue
}

func lastMinusFirst(values []float64) float64 {
	if len(values) < 2 {
		return 0
	}
	return values[len(values)-1] - values[0]
}

func maxDrawdownFromCurve(values []float64) float64 {
	peak := 0.0
	maxDD := 0.0
	for _, value := range values {
		if value > peak {
			peak = value
		}
		if peak > 0 {
			dd := 1 - value/peak
			if dd > maxDD {
				maxDD = dd
			}
		}
	}
	return maxDD
}

func cloneFloatMap(values map[string]float64) map[string]float64 {
	out := map[string]float64{}
	for key, value := range values {
		out[key] = value
	}
	return out
}

func cloneParamMap(values map[string]any) map[string]any {
	out := map[string]any{}
	for key, value := range values {
		out[key] = value
	}
	return out
}

func paramFloat(values map[string]any, key string, fallback float64) float64 {
	if value, ok := floatFromAny(values[key]); ok {
		return value
	}
	return fallback
}

func paramInt(values map[string]any, key string, fallback int) int {
	if value, ok := int64FromAny(values[key]); ok {
		return int(value)
	}
	return fallback
}

func paramString(values map[string]any, key, fallback string) string {
	if value, ok := stringFromAny(values[key]); ok {
		return value
	}
	return fallback
}

func paramMapString(values map[string]any) string {
	if len(values) == 0 {
		return ""
	}
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	parts := make([]string, 0, len(keys))
	for _, key := range keys {
		parts = append(parts, fmt.Sprintf("%s=%v", key, values[key]))
	}
	return strings.Join(parts, ";")
}

func uniqueInts(values []int) []int {
	seen := map[int]bool{}
	out := []int{}
	for _, value := range values {
		if !seen[value] {
			seen[value] = true
			out = append(out, value)
		}
	}
	return out
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}
