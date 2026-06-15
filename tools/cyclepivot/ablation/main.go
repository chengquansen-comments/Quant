package main

import (
	"bytes"
	"context"
	"encoding/csv"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"math"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"text/tabwriter"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivot"
)

const (
	defaultSymbol           = "BTCUSDT"
	defaultInterval         = "1d"
	defaultOutDir           = "data/local/cyclepivot/research"
	defaultServiceURL       = "http://127.0.0.1:8080"
	defaultExplorerEmail    = "cyclepivot-explorer@example.local"
	defaultExplorerPassword = "cyclepivot-local-explorer"
	defaultLotStep          = 0.000001
	defaultLotMin           = 0.000001

	dataSourceKLineTable  = "kline_table"
	dataSourceDatasetJSON = "dataset_json"

	legacyRunName     = "cyclepivot_legacy"
	sellBypassRunName = "legacy_low_turnover_sell_bypass"
)

var defaultMultiStartDates = []string{
	"2014-06-12",
	"2015-01-01",
	"2017-01-01",
	"2018-12-15",
	"2020-05-11",
	"2021-11-10",
	"2022-11-21",
	"2024-04-20",
}

var defaultSegments = []segmentSpec{
	{Name: "2015_2017_bull", Start: "2015-01-01", End: "2017-12-31"},
	{Name: "2018_bear", Start: "2018-01-01", End: "2018-12-31"},
	{Name: "2019_recovery", Start: "2019-01-01", End: "2019-12-31"},
	{Name: "2020_2021_bull", Start: "2020-01-01", End: "2021-12-31"},
	{Name: "2022_bear", Start: "2022-01-01", End: "2022-12-31"},
	{Name: "2023_recovery", Start: "2023-01-01", End: "2023-12-31"},
	{Name: "2024_2026_current_post_halving", Start: "2024-04-20", End: "2026-12-31"},
}

type report struct {
	StrategyID                      string                  `json:"strategy_id"`
	Symbol                          string                  `json:"symbol"`
	Interval                        string                  `json:"interval"`
	EvalStart                       string                  `json:"eval_start"`
	EvalEnd                         string                  `json:"eval_end,omitempty"`
	DataSource                      string                  `json:"data_source"`
	DataQuality                     string                  `json:"data_quality"`
	CloseOnlyWarning                bool                    `json:"close_only_warning"`
	CloseOnlyNotice                 string                  `json:"close_only_notice,omitempty"`
	ATHMode                         string                  `json:"ath_mode"`
	DrawdownMode                    string                  `json:"drawdown_mode"`
	Execution                       string                  `json:"execution"`
	NoLookaheadPolicy               string                  `json:"no_lookahead_policy"`
	OutputDir                       string                  `json:"output_dir"`
	Runs                            []runReport             `json:"runs"`
	BestByMAR                       string                  `json:"best_by_mar"`
	BestByROI                       string                  `json:"best_by_roi"`
	BestByMaxDD                     string                  `json:"best_by_maxdd"`
	BestByTurnover                  string                  `json:"best_by_turnover"`
	BestBalancedCandidate           string                  `json:"best_balanced_candidate"`
	RecommendedNextCandidateDefault string                  `json:"recommended_next_candidate_default"`
	RecommendationReason            string                  `json:"recommendation_reason"`
	MultiStart                      multiStartReport        `json:"multi_start"`
	StageSegments                   stageSegmentReport      `json:"stage_segments"`
	LowTurnoverComparisons          []lowTurnoverComparison `json:"low_turnover_variants"`
	AdaptiveGASpace                 adaptiveGASpaceReport   `json:"adaptive_ga_space"`
	AdaptiveRecommendation          adaptiveRecommendation  `json:"adaptive_recommendation"`
	Artifacts                       map[string]string       `json:"artifacts"`
	KnownLimits                     []string                `json:"known_limits"`
}

type runReport struct {
	Name                           string                        `json:"name"`
	ROI                            float64                       `json:"roi"`
	CAGR                           float64                       `json:"cagr"`
	MaxDD                          float64                       `json:"max_dd"`
	MAR                            float64                       `json:"mar"`
	Sharpe                         float64                       `json:"sharpe"`
	Sortino                        float64                       `json:"sortino"`
	Turnover                       float64                       `json:"turnover"`
	Trades                         int                           `json:"trades"`
	AverageHoldingPeriod           float64                       `json:"average_holding_period"`
	TimeInMarket                   float64                       `json:"time_in_market"`
	WinRate                        float64                       `json:"win_rate"`
	ProfitFactor                   float64                       `json:"profit_factor"`
	FeeImpact                      float64                       `json:"fee_impact"`
	SlippageImpact                 float64                       `json:"slippage_impact"`
	MaxMissedRally                 float64                       `json:"max_missed_rally"`
	FalseTopExitCount              int                           `json:"false_top_exit_count"`
	FalseBottomEntryCount          int                           `json:"false_bottom_entry_count"`
	CandidateTopCount              int                           `json:"candidate_top_count"`
	ConfirmedTopCount              int                           `json:"confirmed_top_count"`
	NewATHResetCount               int                           `json:"new_ath_reset_count"`
	ReclaimReentryCount            int                           `json:"reclaim_reentry_count"`
	ReclaimReentrySuccessRate      float64                       `json:"reclaim_reentry_success_rate"`
	RetainedRunnerBenefit          float64                       `json:"retained_runner_benefit"`
	MissedRallyAfterSell           float64                       `json:"missed_rally_after_sell"`
	AvoidedDrawdownAfterSell       float64                       `json:"avoided_drawdown_after_sell"`
	BottomWatchCount               int                           `json:"bottom_watch_count"`
	BottomReclaimCount             int                           `json:"bottom_reclaim_count"`
	FailedBottomCount              int                           `json:"failed_bottom_count"`
	TurnoverByState                map[string]float64            `json:"turnover_by_state,omitempty"`
	TradesByState                  map[string]int                `json:"trades_by_state,omitempty"`
	PnLByState                     map[string]float64            `json:"pnl_by_state,omitempty"`
	DataQuality                    string                        `json:"data_quality"`
	CloseOnlyWarning               bool                          `json:"close_only_warning"`
	IntradayDiagnosticsApproximate bool                          `json:"intraday_diagnostics_approximate"`
	AdaptiveDiagnostics            *backtest.AdaptiveDiagnostics `json:"adaptive_diagnostics,omitempty"`
}

type explorationReport struct {
	DataQuality                  explorationDataQuality         `json:"data_quality"`
	RankTable                    []runReport                    `json:"rank_table"`
	KeyDiagnostics               map[string]keyDiagnostics      `json:"key_diagnostics"`
	OverlayDiagnostics           map[string]overlayDiagnostics  `json:"overlay_diagnostics,omitempty"`
	DrawdownAttribution          map[string]drawdownAttribution `json:"drawdown_attribution,omitempty"`
	ExplorationConclusion        explorationConclusion          `json:"exploration_conclusion"`
	OverlayExplorationConclusion overlayExplorationConclusion   `json:"overlay_exploration_conclusion"`
	LowTurnoverRepairConclusion  lowTurnoverRepairConclusion    `json:"low_turnover_repair_conclusion"`
	SellBypassMultiStart         sellBypassMultiStartReport     `json:"sell_bypass_multistart"`
	SellBypassStageSegments      sellBypassStageSegmentReport   `json:"sell_bypass_stage_segments"`
	SellBypassSensitivity        sellBypassSensitivityReport    `json:"sell_bypass_sensitivity"`
	SellBypassCandidateReview    sellBypassCandidateReview      `json:"sell_bypass_candidate_review"`
	ComboResearch                comboResearchReport            `json:"combo_research"`
	ComboRefine                  comboRefineReport              `json:"combo_refine"`
	BroadExploration             broadExplorationReport         `json:"broad_exploration"`
	Artifacts                    map[string]string              `json:"artifacts"`
	KnownLimits                  []string                       `json:"known_limits"`
}

type explorationDataQuality struct {
	DataSource  string   `json:"data_source"`
	ServiceURL  string   `json:"service_url,omitempty"`
	Symbol      string   `json:"symbol"`
	Interval    string   `json:"interval"`
	DataQuality string   `json:"data_quality"`
	RowCount    int      `json:"row_count"`
	StartTime   string   `json:"start_time"`
	EndTime     string   `json:"end_time"`
	Warnings    []string `json:"warnings"`
}

type keyDiagnostics struct {
	AdaptiveDiagnosticsAvailable bool               `json:"adaptive_diagnostics_available"`
	CandidateTopCount            int                `json:"candidate_top_count"`
	ConfirmedTopCount            int                `json:"confirmed_top_count"`
	FalseTopExitCount            int                `json:"false_top_exit_count"`
	NewATHResetCount             int                `json:"new_ath_reset_count"`
	ReclaimReentryCount          int                `json:"reclaim_reentry_count"`
	MissedRallyAfterSell         float64            `json:"missed_rally_after_sell"`
	RetainedRunnerBenefit        float64            `json:"retained_runner_benefit"`
	BottomWatchCount             int                `json:"bottom_watch_count"`
	BottomReclaimCount           int                `json:"bottom_reclaim_count"`
	FailedBottomCount            int                `json:"failed_bottom_count"`
	FalseBottomEntryCount        int                `json:"false_bottom_entry_count"`
	TurnoverByState              map[string]float64 `json:"turnover_by_state,omitempty"`
	TradesByState                map[string]int     `json:"trades_by_state,omitempty"`
}

type explorationConclusion struct {
	KeepDefaultLegacy      bool     `json:"keep_default_legacy"`
	BestByMAR              string   `json:"best_by_mar"`
	BestByROI              string   `json:"best_by_roi"`
	BestByMaxDD            string   `json:"best_by_maxdd"`
	BestByTurnover         string   `json:"best_by_turnover"`
	MostPromisingCandidate string   `json:"most_promising_candidate"`
	ShouldEnterGASearch    bool     `json:"should_enter_ga_search"`
	Reason                 string   `json:"reason"`
	NextParameterFocus     []string `json:"next_parameter_focus"`
}

type overlayDiagnostics struct {
	AvgPositionDeltaVsLegacy     float64            `json:"avg_position_delta_vs_legacy"`
	DaysBelowLegacyPosition      int                `json:"days_below_legacy_position"`
	DaysAboveLegacyPosition      int                `json:"days_above_legacy_position"`
	MaxPositionReductionVsLegacy float64            `json:"max_position_reduction_vs_legacy"`
	MaxPositionIncreaseVsLegacy  float64            `json:"max_position_increase_vs_legacy"`
	PNLDeltaVsLegacy             float64            `json:"pnl_delta_vs_legacy"`
	PNLDeltaByState              map[string]float64 `json:"pnl_delta_by_state,omitempty"`
	TurnoverDeltaVsLegacy        float64            `json:"turnover_delta_vs_legacy"`
	TradesDeltaVsLegacy          int                `json:"trades_delta_vs_legacy"`
	AvoidedDrawdownVsLegacy      float64            `json:"avoided_drawdown_vs_legacy"`
	MissedRallyVsLegacy          float64            `json:"missed_rally_vs_legacy"`
}

type drawdownAttribution struct {
	MaxDrawdownStart            string  `json:"max_drawdown_start"`
	MaxDrawdownEnd              string  `json:"max_drawdown_end"`
	MaxDrawdownDepth            float64 `json:"max_drawdown_depth"`
	LegacyPositionDuringMaxDD   float64 `json:"legacy_position_during_maxdd"`
	OverlayPositionDuringMaxDD  float64 `json:"overlay_position_during_maxdd"`
	AvgPositionDeltaDuringMaxDD float64 `json:"avg_position_delta_during_maxdd"`
	MissedDeleveragingEvents    int     `json:"missed_deleveraging_events"`
	CooldownBlockedReductions   int     `json:"cooldown_blocked_reductions"`
	MinDeltaBlockedReductions   int     `json:"min_delta_blocked_reductions"`
	RiskBypassTriggerCount      int     `json:"risk_bypass_trigger_count"`
	SellBypassTriggerCount      int     `json:"sell_bypass_trigger_count"`
	DrawdownCapTriggerCount     int     `json:"drawdown_cap_trigger_count"`
}

type overlayExplorationConclusion struct {
	BestByMAR                     string   `json:"best_by_mar"`
	BestByROI                     string   `json:"best_by_roi"`
	BestByMaxDD                   string   `json:"best_by_maxdd"`
	BestByTurnover                string   `json:"best_by_turnover"`
	MostPromisingOverlay          string   `json:"most_promising_overlay"`
	ShouldContinueOverlayResearch bool     `json:"should_continue_overlay_research"`
	ShouldEnterGASearch           bool     `json:"should_enter_ga_search"`
	KeepDefaultLegacy             bool     `json:"keep_default_legacy"`
	Reason                        string   `json:"reason"`
	NextParameterFocus            []string `json:"next_parameter_focus"`
}

type lowTurnoverRepairConclusion struct {
	BestByMAR                    string   `json:"best_by_mar"`
	BestByROI                    string   `json:"best_by_roi"`
	BestByMaxDD                  string   `json:"best_by_maxdd"`
	BestByTurnover               string   `json:"best_by_turnover"`
	MostPromisingVariant         string   `json:"most_promising_variant"`
	KeepDefaultLegacy            bool     `json:"keep_default_legacy"`
	ShouldContinueRepairResearch bool     `json:"should_continue_repair_research"`
	ShouldEnterGASearch          bool     `json:"should_enter_ga_search"`
	Reason                       string   `json:"reason"`
	NextParameterFocus           []string `json:"next_parameter_focus"`
}

type sellBypassMultiStartReport struct {
	Rows        []sellBypassMultiStartRow     `json:"rows"`
	Skipped     []skipRecord                  `json:"skipped"`
	Summary     sellBypassMultiStartSummary   `json:"summary"`
	Comparisons []sellBypassMultiStartSummary `json:"comparisons,omitempty"`
	Verdict     string                        `json:"sell_bypass_multi_start_verdict"`
}

type sellBypassMultiStartRow struct {
	StartDate                 string  `json:"start_date"`
	Name                      string  `json:"name"`
	ROI                       float64 `json:"roi"`
	CAGR                      float64 `json:"cagr"`
	MaxDD                     float64 `json:"max_dd"`
	MAR                       float64 `json:"mar"`
	Sharpe                    float64 `json:"sharpe"`
	Sortino                   float64 `json:"sortino"`
	Turnover                  float64 `json:"turnover"`
	Trades                    int     `json:"trades"`
	TimeInMarket              float64 `json:"time_in_market"`
	MaxMissedRally            float64 `json:"max_missed_rally"`
	ROIRetentionVsLegacy      float64 `json:"roi_retention_vs_legacy"`
	MaxDDDeltaVsLegacy        float64 `json:"maxdd_delta_vs_legacy"`
	MARDeltaVsLegacy          float64 `json:"mar_delta_vs_legacy"`
	TurnoverReductionVsLegacy float64 `json:"turnover_reduction_vs_legacy"`
	TradesReductionVsLegacy   int     `json:"trades_reduction_vs_legacy"`
	ValidationGatePassed      bool    `json:"validation_gate_passed"`
}

type sellBypassMultiStartSummary struct {
	Name                          string  `json:"name"`
	EvaluationCount               int     `json:"evaluation_count"`
	MeanROIRetentionVsLegacy      float64 `json:"mean_roi_retention_vs_legacy"`
	MedianROIRetentionVsLegacy    float64 `json:"median_roi_retention_vs_legacy"`
	MeanMaxDDDeltaVsLegacy        float64 `json:"mean_maxdd_delta_vs_legacy"`
	MedianMaxDDDeltaVsLegacy      float64 `json:"median_maxdd_delta_vs_legacy"`
	MeanMARDeltaVsLegacy          float64 `json:"mean_mar_delta_vs_legacy"`
	MedianMARDeltaVsLegacy        float64 `json:"median_mar_delta_vs_legacy"`
	StartsMARAboveLegacy          int     `json:"starts_with_mar_above_legacy"`
	StartsMaxDDBelowLegacy        int     `json:"starts_with_maxdd_below_legacy"`
	StartsROIRetentionAbove85     int     `json:"starts_with_roi_retention_above_85pct"`
	StartsWithTurnoverReduction   int     `json:"starts_with_turnover_reduction"`
	StartsPassingValidationGate   int     `json:"starts_passing_validation_gate"`
	StartsWithTradesReduction     int     `json:"starts_with_trades_reduction"`
	MeanTurnoverReductionVsLegacy float64 `json:"mean_turnover_reduction_vs_legacy"`
}

type sellBypassStageSegmentReport struct {
	Rows                        []sellBypassStageSegmentRow `json:"rows"`
	Skipped                     []skipRecord                `json:"skipped"`
	Verdict                     string                      `json:"stage_segment_verdict"`
	BullRecoverySegmentsChecked int                         `json:"bull_recovery_segments_checked"`
	BullRecoverySegmentsPassed  int                         `json:"bull_recovery_segments_passed"`
	BearSegmentsChecked         int                         `json:"bear_segments_checked"`
	BearSegmentsPassed          int                         `json:"bear_segments_passed"`
}

type sellBypassStageSegmentRow struct {
	Segment                   string  `json:"segment"`
	Name                      string  `json:"name"`
	StartDate                 string  `json:"start_date"`
	EndDate                   string  `json:"end_date"`
	ROI                       float64 `json:"roi"`
	MaxDD                     float64 `json:"max_dd"`
	MAR                       float64 `json:"mar"`
	Turnover                  float64 `json:"turnover"`
	Trades                    int     `json:"trades"`
	AveragePosition           float64 `json:"avg_position"`
	ROIRetentionVsLegacy      float64 `json:"roi_retention_vs_legacy"`
	PNLDeltaVsLegacy          float64 `json:"pnl_delta_vs_legacy"`
	DrawdownDeltaVsLegacy     float64 `json:"drawdown_delta_vs_legacy"`
	TurnoverDeltaVsLegacy     float64 `json:"turnover_delta_vs_legacy"`
	MissedRallyVsLegacy       float64 `json:"missed_rally_vs_legacy"`
	SellBypassTriggerCount    int     `json:"sell_bypass_trigger_count"`
	CooldownBlockedReductions int     `json:"cooldown_blocked_reductions"`
	MinDeltaBlockedReductions int     `json:"min_delta_blocked_reductions"`
}

type sellBypassSensitivityReport struct {
	Rows                     []sellBypassSensitivityRow `json:"rows"`
	BestSensitivityCandidate string                     `json:"best_sensitivity_candidate"`
	StableParameterRegion    []string                   `json:"stable_parameter_region"`
	OverfilteredRegion       []string                   `json:"overfiltered_region"`
	UnderfilteredRegion      []string                   `json:"underfiltered_region"`
	Verdict                  string                     `json:"sensitivity_verdict"`
}

type sellBypassSensitivityRow struct {
	Name                           string  `json:"name"`
	MinRebalanceDelta              float64 `json:"min_rebalance_delta"`
	StateChangeCooldownBars        int     `json:"state_change_cooldown_bars"`
	SameDirectionTradeCooldownBars int     `json:"same_direction_trade_cooldown_bars"`
	ROI                            float64 `json:"roi"`
	CAGR                           float64 `json:"cagr"`
	MaxDD                          float64 `json:"max_dd"`
	MAR                            float64 `json:"mar"`
	Turnover                       float64 `json:"turnover"`
	Trades                         int     `json:"trades"`
	ROIRetentionVsLegacy           float64 `json:"roi_retention_vs_legacy"`
	MaxDDDeltaVsLegacy             float64 `json:"maxdd_delta_vs_legacy"`
	MARDeltaVsLegacy               float64 `json:"mar_delta_vs_legacy"`
	TurnoverReductionVsLegacy      float64 `json:"turnover_reduction_vs_legacy"`
	TradesReductionVsLegacy        int     `json:"trades_reduction_vs_legacy"`
	BlockedReductions              int     `json:"blocked_reductions"`
	BypassedReductions             int     `json:"bypassed_reductions"`
	ValidationGatePassed           bool    `json:"validation_gate_passed"`
}

type sellBypassCandidateReview struct {
	CandidateName             string  `json:"candidate_name"`
	ROIRetentionVsLegacy      float64 `json:"roi_retention_vs_legacy"`
	MaxDDDeltaVsLegacy        float64 `json:"maxdd_delta_vs_legacy"`
	MARDeltaVsLegacy          float64 `json:"mar_delta_vs_legacy"`
	TurnoverReductionVsLegacy float64 `json:"turnover_reduction_vs_legacy"`
	TradesReductionVsLegacy   int     `json:"trades_reduction_vs_legacy"`
	FullSamplePassed          bool    `json:"full_sample_passed"`
	MultiStartPassed          bool    `json:"multi_start_passed"`
	StageSegmentPassed        bool    `json:"stage_segment_passed"`
	SensitivityPassed         bool    `json:"sensitivity_passed"`
	ShouldEnterGASearch       bool    `json:"should_enter_ga_search"`
	ShouldBeCandidateDefault  string  `json:"should_be_candidate_default"`
	KeepDefaultLegacy         bool    `json:"keep_default_legacy"`
	Reason                    string  `json:"reason"`
	NextAction                string  `json:"next_action"`
}

type stateFlagCounts struct {
	SellBypassTriggered         int
	CooldownBlockedReductions   int
	MinDeltaBlockedReductions   int
	LowTurnoverReductionBlocked int
}

type closeOnlyDataset struct {
	Symbol   string             `json:"symbol"`
	Interval string             `json:"interval"`
	Rows     []closeOnlyDataRow `json:"rows"`
}

type closeOnlyDataRow struct {
	OpenTimeMS int64   `json:"open_time_ms"`
	Close      float64 `json:"close"`
}

type runResult struct {
	Name     string
	Metrics  backtest.Metrics
	Window   serviceBacktestWindow
	Response serviceBacktestResponse
}

type skipRecord struct {
	StartDate string `json:"start_date"`
	Reason    string `json:"reason"`
}

type serviceBacktestWindow struct {
	FromMS         int64
	ToMS           int64
	EvalStartLabel string
	EndLabel       string
}

type serviceBacktestRequest struct {
	StrategyID string          `json:"strategy_id"`
	Symbol     string          `json:"symbol"`
	Interval   string          `json:"interval"`
	FromMS     int64           `json:"from_ms,omitempty"`
	ToMS       int64           `json:"to_ms,omitempty"`
	ParamPack  json.RawMessage `json:"param_pack"`
}

type serviceBacktestResponse struct {
	Status      string            `json:"status"`
	StrategyID  string            `json:"strategy_id"`
	Symbol      string            `json:"symbol"`
	Interval    string            `json:"interval"`
	RowCount    int               `json:"row_count"`
	EvalStartMS int64             `json:"eval_start_ms"`
	StartTime   string            `json:"start_time"`
	EndTime     string            `json:"end_time"`
	Error       string            `json:"error,omitempty"`
	Result      *backtest.Metrics `json:"result,omitempty"`
}

type serviceAuthRequest struct {
	Email    string `json:"email"`
	Password string `json:"password"`
}

type serviceAuthResponse struct {
	Token string `json:"token"`
}

type serviceHTTPError struct {
	StatusCode int
	Body       string
}

func (e *serviceHTTPError) Error() string {
	return fmt.Sprintf("service returned HTTP %d: %s", e.StatusCode, strings.TrimSpace(e.Body))
}

type multiStartReport struct {
	Rows                    []multiStartRow     `json:"rows"`
	Skipped                 []skipRecord        `json:"skipped"`
	MultiStartRankTable     []multiStartSummary `json:"multi_start_rank_table"`
	BestMultiStartCandidate string              `json:"best_multi_start_candidate"`
	UnstableCandidates      []string            `json:"unstable_candidates"`
}

type multiStartRow struct {
	StartDate             string  `json:"start_date"`
	Name                  string  `json:"name"`
	ROI                   float64 `json:"roi"`
	CAGR                  float64 `json:"cagr"`
	MaxDD                 float64 `json:"max_dd"`
	MAR                   float64 `json:"mar"`
	Sharpe                float64 `json:"sharpe"`
	Sortino               float64 `json:"sortino"`
	Turnover              float64 `json:"turnover"`
	Trades                int     `json:"trades"`
	MaxMissedRally        float64 `json:"max_missed_rally"`
	FalseTopExitCount     int     `json:"false_top_exit_count"`
	FalseBottomEntryCount int     `json:"false_bottom_entry_count"`
}

type multiStartSummary struct {
	Name                       string  `json:"name"`
	MeanMAR                    float64 `json:"mean_MAR"`
	MedianMAR                  float64 `json:"median_MAR"`
	MeanROI                    float64 `json:"mean_ROI"`
	MedianROI                  float64 `json:"median_ROI"`
	MeanMaxDD                  float64 `json:"mean_MaxDD"`
	WorstMaxDD                 float64 `json:"worst_MaxDD"`
	MeanTurnover               float64 `json:"mean_Turnover"`
	MeanTrades                 float64 `json:"mean_Trades"`
	PositiveMARVsLegacyCount   int     `json:"positive_MAR_vs_legacy_count"`
	PositiveROIVsLegacyCount   int     `json:"positive_ROI_vs_legacy_count"`
	LowerMaxDDVsLegacyCount    int     `json:"lower_MaxDD_vs_legacy_count"`
	LowerTurnoverVsLegacyCount int     `json:"lower_Turnover_vs_legacy_count"`
	CandidateScore             float64 `json:"candidate_score"`
	EvaluationCount            int     `json:"evaluation_count"`
}

type segmentSpec struct {
	Name  string
	Start string
	End   string
}

type stageSegmentReport struct {
	Rows    []stageSegmentRow `json:"rows"`
	Skipped []skipRecord      `json:"skipped"`
}

type stageSegmentRow struct {
	Segment                  string             `json:"segment"`
	Name                     string             `json:"name"`
	StartDate                string             `json:"start_date"`
	EndDate                  string             `json:"end_date"`
	ROI                      float64            `json:"roi"`
	MaxDD                    float64            `json:"max_dd"`
	MAR                      float64            `json:"mar"`
	Turnover                 float64            `json:"turnover"`
	Trades                   int                `json:"trades"`
	TopStateCounts           map[string]int     `json:"top_state_counts,omitempty"`
	BottomStateCounts        map[string]int     `json:"bottom_state_counts,omitempty"`
	PnLByState               map[string]float64 `json:"pnl_by_state,omitempty"`
	FalseTopExits            int                `json:"false_top_exits"`
	FalseBottomEntries       int                `json:"false_bottom_entries"`
	MissedRallyAfterSell     float64            `json:"missed_rally_after_sell"`
	AvoidedDrawdownAfterSell float64            `json:"avoided_drawdown_after_sell"`
}

type lowTurnoverComparison struct {
	Name                          string  `json:"name"`
	ROIRetentionVsAdaptiveDefault float64 `json:"roi_retention_vs_adaptive_default"`
	MaxDDChange                   float64 `json:"maxdd_change"`
	MARChange                     float64 `json:"mar_change"`
	TurnoverReduction             float64 `json:"turnover_reduction"`
	TradesReduction               int     `json:"trades_reduction"`
	MissedRallyChange             float64 `json:"missed_rally_change"`
	BottomSideFalseEntryReduction int     `json:"bottom_side_false_entry_reduction"`
	BottomSidePnLChange           float64 `json:"bottom_side_pnl_change"`
}

type adaptiveGASpaceReport struct {
	Prepared bool     `json:"prepared"`
	Enabled  bool     `json:"enabled"`
	Fields   []string `json:"fields"`
}

type adaptiveRecommendation struct {
	KeepDefaultUnchanged            bool    `json:"keep_default_unchanged"`
	RecommendedCandidate            string  `json:"recommended_candidate"`
	Reason                          string  `json:"reason"`
	OHLCRequiredBeforeDefaultChange bool    `json:"ohlc_required_before_default_change"`
	MultiStartPassed                bool    `json:"multi_start_passed"`
	StageSegmentPassed              bool    `json:"stage_segment_passed"`
	TurnoverAcceptable              bool    `json:"turnover_acceptable"`
	ROIRetentionVsLegacy            float64 `json:"roi_retention_vs_legacy"`
	MaxDDReductionVsLegacy          float64 `json:"maxdd_reduction_vs_legacy"`
	MARDeltaVsLegacy                float64 `json:"mar_delta_vs_legacy"`
	NextAction                      string  `json:"next_action"`
}

func main() {
	var (
		configPath   = flag.String("config", "config.yaml", "path to SaaS config")
		dataSource   = flag.String("data-source", dataSourceKLineTable, "must be kline_table; close-only dataset_json is rejected")
		dataset      = flag.String("dataset", "data/local/pricecycleml/dataset.json", "deprecated close-only dataset path; rejected in exploration mode")
		serviceURL   = flag.String("service-url", envDefault("QUANTSAAS_SERVICE_URL", defaultServiceURL), "local SaaS service URL")
		authToken    = flag.String("auth-token", os.Getenv("QUANTSAAS_TOKEN"), "SaaS bearer token; defaults to QUANTSAAS_TOKEN")
		authEmail    = flag.String("auth-email", envDefault("QUANTSAAS_EMAIL", defaultExplorerEmail), "local SaaS explorer login email")
		authPassword = flag.String("auth-password", envDefault("QUANTSAAS_PASSWORD", defaultExplorerPassword), "local SaaS explorer login password")
		symbol       = flag.String("symbol", defaultSymbol, "spot trading pair")
		interval     = flag.String("interval", defaultInterval, "kline interval label")
		start        = flag.String("start", "", "evaluation start date, YYYY-MM-DD; defaults to first loaded bar")
		evalStart    = flag.String("eval-start", "", "deprecated alias for -start")
		end          = flag.String("end", "", "optional inclusive evaluation end date, YYYY-MM-DD")
		athMode      = flag.String("ath-mode", cyclepivot.ATHModeHigh, "one of high, close")
		drawdownMode = flag.String("drawdown-mode", cyclepivot.DrawdownModeHighToClose, "one of high_to_close, high_to_low, close_to_close")
		outDir       = flag.String("out", defaultOutDir, "research artifact output directory")
		jsonOutput   = flag.Bool("json", false, "print JSON report to stdout")
	)
	flag.Parse()

	if *start == "" && *evalStart != "" {
		*start = *evalStart
	}
	rep, err := run(context.Background(), runOptions{
		ConfigPath:     *configPath,
		DataSource:     *dataSource,
		DatasetPath:    *dataset,
		ServiceURL:     *serviceURL,
		AuthToken:      *authToken,
		AuthEmail:      *authEmail,
		AuthPassword:   *authPassword,
		Symbol:         *symbol,
		Interval:       *interval,
		Start:          *start,
		End:            *end,
		ATHMode:        *athMode,
		DrawdownMode:   *drawdownMode,
		OutDir:         *outDir,
		WriteArtifacts: true,
	})
	if err != nil {
		fmt.Fprintf(os.Stderr, "cyclepivot ablation: %v\n", err)
		os.Exit(1)
	}
	if *jsonOutput {
		enc := json.NewEncoder(os.Stdout)
		enc.SetIndent("", "  ")
		if err := enc.Encode(rep); err != nil {
			fmt.Fprintf(os.Stderr, "cyclepivot ablation: encode report: %v\n", err)
			os.Exit(1)
		}
		return
	}
	printReport(rep)
}

type runOptions struct {
	ConfigPath     string
	DataSource     string
	DatasetPath    string
	ServiceURL     string
	AuthToken      string
	AuthEmail      string
	AuthPassword   string
	Symbol         string
	Interval       string
	Start          string
	End            string
	ATHMode        string
	DrawdownMode   string
	OutDir         string
	WriteArtifacts bool
}

func run(ctx context.Context, options runOptions) (explorationReport, error) {
	if err := validateModes(options.DataSource, options.ATHMode, options.DrawdownMode); err != nil {
		return explorationReport{}, err
	}
	if strings.TrimSpace(options.Interval) != defaultInterval {
		return explorationReport{}, fmt.Errorf("8080 backtest service currently supports cyclepivot exploration on %s only, got %q", defaultInterval, options.Interval)
	}
	window, err := serviceBacktestWindowFromOptions(options)
	if err != nil {
		return explorationReport{}, err
	}
	client := &http.Client{Timeout: 5 * time.Minute}
	token, err := ensureServiceToken(ctx, client, options)
	if err != nil {
		return explorationReport{}, err
	}
	presets := presetsWithResearchModes(options.ATHMode, options.DrawdownMode)
	fullRuns, err := runPresetSetViaService(ctx, client, options, token, window, presets)
	if err != nil {
		return explorationReport{}, err
	}
	runRows := make([]runReport, 0, len(fullRuns))
	for _, result := range fullRuns {
		runRows = append(runRows, runReportFromMetrics(result.Name, result.Metrics))
	}
	sort.SliceStable(runRows, func(i, j int) bool {
		return betterRun(runRows[i], runRows[j])
	})
	dataQuality := buildExplorationDataQuality(options, fullRuns, window)
	if dataQuality.DataQuality != "ohlc" {
		return explorationReport{}, fmt.Errorf("8080 service did not return valid OHLC data for %s %s: data_quality=%s warnings=%s", options.Symbol, options.Interval, dataQuality.DataQuality, strings.Join(dataQuality.Warnings, "; "))
	}
	rep := buildExplorationReport(dataQuality, runRows)
	rep.OverlayDiagnostics = buildOverlayDiagnostics(fullRuns)
	rep.DrawdownAttribution = buildDrawdownAttribution(fullRuns)
	rep.OverlayExplorationConclusion = buildOverlayExplorationConclusion(runRows, rep.OverlayDiagnostics)
	rep.LowTurnoverRepairConclusion = buildLowTurnoverRepairConclusion(runRows, rep.DrawdownAttribution)
	rep.ExplorationConclusion = explorationConclusionFromRepair(rep.LowTurnoverRepairConclusion)
	rep.SellBypassMultiStart, err = evaluateSellBypassMultiStartViaService(ctx, client, options, token, presets)
	if err != nil {
		return explorationReport{}, err
	}
	rep.SellBypassStageSegments, err = evaluateSellBypassStageSegmentsViaService(ctx, client, options, token, sellBypassCorePresets(options.ATHMode, options.DrawdownMode))
	if err != nil {
		return explorationReport{}, err
	}
	rep.SellBypassSensitivity, err = evaluateSellBypassSensitivityViaService(ctx, client, options, token, window)
	if err != nil {
		return explorationReport{}, err
	}
	rep.SellBypassCandidateReview = buildSellBypassCandidateReview(runRows, rep.SellBypassMultiStart, rep.SellBypassStageSegments, rep.SellBypassSensitivity)
	rep.ExplorationConclusion = explorationConclusionFromSellBypassReview(rep.SellBypassCandidateReview, rep.LowTurnoverRepairConclusion)
	rep.ComboResearch, err = evaluateComboResearch(ctx, options, window, client, token)
	if err != nil {
		return explorationReport{}, err
	}
	rep.ComboRefine, err = evaluateComboRefineResearch(ctx, options, window, client, token)
	if err != nil {
		return explorationReport{}, err
	}
	rep.BroadExploration, err = evaluateBroadExploration(ctx, options, window, client, token)
	if err != nil {
		return explorationReport{}, err
	}
	rep.KnownLimits = []string{
		"This is an exploration report, not a production recommendation.",
		"DefaultConfig remains legacy and is not changed by this tool.",
		"Data source is the local SaaS service on port 8080; the research endpoint selects only KLine OHLC fields and leaves volume unset.",
		"Step receives bars only through the current decision bar; the cyclepivot research endpoint uses the t+1 backtest adapter.",
		"Low-turnover repair presets use the legacy target as their base and apply only price/cycle-derived state filters.",
		"Combo research is isolated in the ablation tool and does not overwrite historical strategy packages.",
		"No GA search is run by this validation tool; should_enter_ga_search is only a downstream research gate.",
	}
	if options.WriteArtifacts {
		artifacts, err := writeExplorationArtifacts(options.OutDir, rep)
		if err != nil {
			return explorationReport{}, err
		}
		rep.Artifacts = artifacts
		if err := writeJSON(artifacts["report_json"], rep); err != nil {
			return explorationReport{}, err
		}
	}
	return rep, nil
}

func buildExplorationDataQuality(options runOptions, runs []runResult, window serviceBacktestWindow) explorationDataQuality {
	data := explorationDataQuality{
		DataSource:  options.DataSource,
		ServiceURL:  strings.TrimRight(options.ServiceURL, "/"),
		Symbol:      options.Symbol,
		Interval:    options.Interval,
		DataQuality: "unknown",
	}
	if len(runs) == 0 {
		data.Warnings = append(data.Warnings, "no service backtest runs returned")
		return data
	}
	first := runs[0]
	data.Symbol = first.Response.Symbol
	data.Interval = first.Response.Interval
	data.RowCount = first.Response.RowCount
	data.StartTime = first.Response.StartTime
	data.EndTime = first.Response.EndTime
	if first.Metrics.DataQuality != "" {
		data.DataQuality = first.Metrics.DataQuality
	}
	if first.Metrics.CloseOnlyWarning {
		data.Warnings = append(data.Warnings, "service backtest detected close-only data")
	}
	if window.EvalStartLabel != "" {
		data.Warnings = append(data.Warnings, "evaluation starts at "+window.EvalStartLabel+" after service warmup")
	}
	if window.EndLabel != "" {
		data.Warnings = append(data.Warnings, "evaluation ends at "+window.EndLabel)
	}
	missingDiagnostics := 0
	for _, run := range runs {
		if run.Metrics.DataQuality != "" && run.Metrics.DataQuality != data.DataQuality {
			data.Warnings = append(data.Warnings, fmt.Sprintf("%s returned data_quality=%s", run.Name, run.Metrics.DataQuality))
		}
		if run.Metrics.AdaptiveDiagnostics == nil {
			missingDiagnostics++
		}
	}
	if missingDiagnostics > 0 {
		data.Warnings = append(data.Warnings, fmt.Sprintf("%d/%d runs returned no adaptive diagnostics", missingDiagnostics, len(runs)))
	}
	return data
}

func buildExplorationReport(data explorationDataQuality, runRows []runReport) explorationReport {
	return explorationReport{
		DataQuality:           data,
		RankTable:             runRows,
		KeyDiagnostics:        buildKeyDiagnostics(runRows),
		ExplorationConclusion: buildExplorationConclusion(runRows),
	}
}

func buildKeyDiagnostics(rows []runReport) map[string]keyDiagnostics {
	out := make(map[string]keyDiagnostics, len(rows))
	for _, row := range rows {
		out[row.Name] = keyDiagnostics{
			AdaptiveDiagnosticsAvailable: row.AdaptiveDiagnostics != nil,
			CandidateTopCount:            row.CandidateTopCount,
			ConfirmedTopCount:            row.ConfirmedTopCount,
			FalseTopExitCount:            row.FalseTopExitCount,
			NewATHResetCount:             row.NewATHResetCount,
			ReclaimReentryCount:          row.ReclaimReentryCount,
			MissedRallyAfterSell:         row.MissedRallyAfterSell,
			RetainedRunnerBenefit:        row.RetainedRunnerBenefit,
			BottomWatchCount:             row.BottomWatchCount,
			BottomReclaimCount:           row.BottomReclaimCount,
			FailedBottomCount:            row.FailedBottomCount,
			FalseBottomEntryCount:        row.FalseBottomEntryCount,
			TurnoverByState:              row.TurnoverByState,
			TradesByState:                row.TradesByState,
		}
	}
	return out
}

func buildExplorationConclusion(rows []runReport) explorationConclusion {
	legacy, hasLegacy := runByName(rows, "cyclepivot_legacy")
	bestByMAR := bestBy(rows, func(a, b runReport) bool { return a.MAR > b.MAR })
	bestByROI := bestBy(rows, func(a, b runReport) bool { return a.ROI > b.ROI })
	bestByMaxDD := bestBy(rows, func(a, b runReport) bool { return a.MaxDD < b.MaxDD })
	bestByTurnover := bestBy(rows, func(a, b runReport) bool { return a.Turnover < b.Turnover })
	candidate := mostPromisingAdaptive(rows, legacy, hasLegacy)
	reason := "legacy default remains unchanged; this run only explores adaptive direction on formal OHLC data"
	shouldEnterGA := false
	if hasLegacy && candidate != "none" {
		candidateRow, _ := runByName(rows, candidate)
		roiRetention := safeRatio(candidateRow.ROI, legacy.ROI)
		ddImproved := candidateRow.MaxDD < legacy.MaxDD
		turnoverReduced := candidateRow.Turnover < legacy.Turnover
		reason = fmt.Sprintf("%s keeps %.2f%% of legacy ROI, maxDD change %.2fpp, turnover change %.4f", candidate, roiRetention*100, (candidateRow.MaxDD-legacy.MaxDD)*100, candidateRow.Turnover-legacy.Turnover)
		shouldEnterGA = ddImproved || (turnoverReduced && roiRetention >= 0.50)
	}
	return explorationConclusion{
		KeepDefaultLegacy:      true,
		BestByMAR:              bestByMAR,
		BestByROI:              bestByROI,
		BestByMaxDD:            bestByMaxDD,
		BestByTurnover:         bestByTurnover,
		MostPromisingCandidate: candidate,
		ShouldEnterGASearch:    shouldEnterGA,
		Reason:                 reason,
		NextParameterFocus: []string{
			"min_rebalance_delta",
			"bottom_reclaim_cooldown",
			"reclaim_buyback_pct",
			"runner_position_min_before_confirmed_top",
			"candidate_top_sell_pct",
		},
	}
}

func explorationConclusionFromOverlay(conclusion overlayExplorationConclusion) explorationConclusion {
	return explorationConclusion{
		KeepDefaultLegacy:      conclusion.KeepDefaultLegacy,
		BestByMAR:              conclusion.BestByMAR,
		BestByROI:              conclusion.BestByROI,
		BestByMaxDD:            conclusion.BestByMaxDD,
		BestByTurnover:         conclusion.BestByTurnover,
		MostPromisingCandidate: conclusion.MostPromisingOverlay,
		ShouldEnterGASearch:    conclusion.ShouldEnterGASearch,
		Reason:                 conclusion.Reason,
		NextParameterFocus:     conclusion.NextParameterFocus,
	}
}

func explorationConclusionFromRepair(conclusion lowTurnoverRepairConclusion) explorationConclusion {
	return explorationConclusion{
		KeepDefaultLegacy:      conclusion.KeepDefaultLegacy,
		BestByMAR:              conclusion.BestByMAR,
		BestByROI:              conclusion.BestByROI,
		BestByMaxDD:            conclusion.BestByMaxDD,
		BestByTurnover:         conclusion.BestByTurnover,
		MostPromisingCandidate: conclusion.MostPromisingVariant,
		ShouldEnterGASearch:    conclusion.ShouldEnterGASearch,
		Reason:                 conclusion.Reason,
		NextParameterFocus:     conclusion.NextParameterFocus,
	}
}

func buildLowTurnoverRepairConclusion(rows []runReport, attribution map[string]drawdownAttribution) lowTurnoverRepairConclusion {
	legacy, hasLegacy := runByName(rows, "cyclepivot_legacy")
	out := lowTurnoverRepairConclusion{
		BestByMAR:            bestBy(rows, func(a, b runReport) bool { return a.MAR > b.MAR }),
		BestByROI:            bestBy(rows, func(a, b runReport) bool { return a.ROI > b.ROI }),
		BestByMaxDD:          bestBy(rows, func(a, b runReport) bool { return a.MaxDD < b.MaxDD }),
		BestByTurnover:       bestBy(rows, func(a, b runReport) bool { return a.Turnover < b.Turnover }),
		MostPromisingVariant: "none",
		KeepDefaultLegacy:    true,
		ShouldEnterGASearch:  false,
		Reason:               "no comparable legacy baseline; keep legacy default",
		NextParameterFocus: []string{
			"sell_bypass_scope",
			"risk_bypass_thresholds",
			"drawdown_guard_caps",
			"min_rebalance_delta",
			"same_direction_trade_cooldown_bars",
		},
	}
	if !hasLegacy {
		return out
	}
	bestScore := math.Inf(-1)
	allRepairMaxDDClearlyHigher := true
	var repairCount int
	for _, row := range rows {
		if !isLowTurnoverRepairVariant(row.Name) {
			continue
		}
		repairCount++
		roiRetention := safeRatio(row.ROI, legacy.ROI)
		maxDDWithinGate := row.MaxDD <= legacy.MaxDD+0.02
		strong := row.MAR >= legacy.MAR
		promising := roiRetention >= 0.90 && maxDDWithinGate
		if row.MaxDD <= legacy.MaxDD+0.02 {
			allRepairMaxDDClearlyHigher = false
		}
		score := roiRetention + safeRatio(legacy.Turnover-row.Turnover, math.Max(legacy.Turnover, 1e-9))*0.20 - math.Max(0, row.MaxDD-legacy.MaxDD)*2
		if strong {
			score += 10
		}
		if promising {
			score += 5
		}
		if score > bestScore {
			bestScore = score
			if promising || strong {
				out.MostPromisingVariant = row.Name
				out.ShouldContinueRepairResearch = true
			}
			dd := attribution[row.Name]
			out.Reason = fmt.Sprintf("%s keeps %.2f%% of legacy ROI, maxDD change %.2fpp, MAR change %.4f, blocked reductions during maxDD=%d",
				row.Name,
				roiRetention*100,
				(row.MaxDD-legacy.MaxDD)*100,
				row.MAR-legacy.MAR,
				dd.MissedDeleveragingEvents,
			)
		}
	}
	if repairCount == 0 {
		out.Reason = "no low-turnover repair variants were included"
		return out
	}
	if allRepairMaxDDClearlyHigher {
		out.MostPromisingVariant = "none"
		out.ShouldContinueRepairResearch = false
		out.Reason = "all repair variants still have MaxDD above legacy + 2pp; keep legacy and do not enter GA"
	}
	return out
}

func buildOverlayExplorationConclusion(rows []runReport, diagnostics map[string]overlayDiagnostics) overlayExplorationConclusion {
	legacy, hasLegacy := runByName(rows, "cyclepivot_legacy")
	bestByMAR := bestBy(rows, func(a, b runReport) bool { return a.MAR > b.MAR })
	bestByROI := bestBy(rows, func(a, b runReport) bool { return a.ROI > b.ROI })
	bestByMaxDD := bestBy(rows, func(a, b runReport) bool { return a.MaxDD < b.MaxDD })
	bestByTurnover := bestBy(rows, func(a, b runReport) bool { return a.Turnover < b.Turnover })
	out := overlayExplorationConclusion{
		BestByMAR:            bestByMAR,
		BestByROI:            bestByROI,
		BestByMaxDD:          bestByMaxDD,
		BestByTurnover:       bestByTurnover,
		MostPromisingOverlay: "none",
		KeepDefaultLegacy:    true,
		ShouldEnterGASearch:  false,
		Reason:               "no comparable legacy baseline; keep legacy default",
		NextParameterFocus: []string{
			"confirmed_distribution_top_cap",
			"confirmed_bear_cap",
			"failed_bottom_add_cap",
			"min_rebalance_delta",
			"state_change_cooldown_bars",
			"same_direction_trade_cooldown_bars",
		},
	}
	if !hasLegacy {
		return out
	}

	bestScore := math.Inf(-1)
	bestReason := "all overlays are worse than legacy by the configured gates; keep legacy and freeze adaptive"
	for _, row := range rows {
		if !isOverlayRun(row.Name) {
			continue
		}
		diag := diagnostics[row.Name]
		roiRetention := safeRatio(row.ROI, legacy.ROI)
		maxDDImproved := row.MaxDD < legacy.MaxDD
		turnoverReduced := row.Turnover < legacy.Turnover
		marImproved := row.MAR > legacy.MAR
		watchlist := roiRetention >= 0.80 && (maxDDImproved || turnoverReduced)
		strong := marImproved
		rejected := roiRetention < 0.80 && !maxDDImproved
		score := -10.0
		if strong {
			score = 100 + row.MAR
		} else if watchlist {
			score = 50 + roiRetention + safeRatio(legacy.MaxDD-row.MaxDD, math.Max(legacy.MaxDD, 1e-9)) + safeRatio(legacy.Turnover-row.Turnover, math.Max(legacy.Turnover, 1e-9))
		} else if !rejected {
			score = roiRetention + safeRatio(legacy.MaxDD-row.MaxDD, math.Max(legacy.MaxDD, 1e-9)) + 0.5*safeRatio(legacy.Turnover-row.Turnover, math.Max(legacy.Turnover, 1e-9))
		}
		if score > bestScore {
			bestScore = score
			out.MostPromisingOverlay = row.Name
			out.ShouldContinueOverlayResearch = strong || watchlist
			bestReason = fmt.Sprintf("%s keeps %.2f%% of legacy ROI, maxDD change %.2fpp, turnover change %.4f, avg position delta %.4f",
				row.Name,
				roiRetention*100,
				(row.MaxDD-legacy.MaxDD)*100,
				row.Turnover-legacy.Turnover,
				diag.AvgPositionDeltaVsLegacy,
			)
		}
	}
	if bestScore < 0 {
		out.MostPromisingOverlay = "none"
		out.ShouldContinueOverlayResearch = false
	}
	out.Reason = bestReason
	return out
}

func isOverlayRun(name string) bool {
	return strings.HasPrefix(name, "legacy_") && name != "cyclepivot_legacy"
}

func isLowTurnoverRepairVariant(name string) bool {
	switch name {
	case "legacy_low_turnover_sell_bypass",
		"legacy_low_turnover_risk_bypass",
		"legacy_low_turnover_drawdown_guard",
		"legacy_low_turnover_hybrid":
		return true
	default:
		return false
	}
}

func buildOverlayDiagnostics(runs []runResult) map[string]overlayDiagnostics {
	legacy, ok := runResultByName(runs, "cyclepivot_legacy")
	if !ok {
		return nil
	}
	out := map[string]overlayDiagnostics{}
	for _, run := range runs {
		if run.Name == "cyclepivot_legacy" {
			continue
		}
		out[run.Name] = overlayDiagnosticsFromMetrics(legacy.Metrics, run.Metrics)
	}
	return out
}

func buildDrawdownAttribution(runs []runResult) map[string]drawdownAttribution {
	legacy, ok := runResultByName(runs, "cyclepivot_legacy")
	if !ok {
		return nil
	}
	out := map[string]drawdownAttribution{}
	for _, run := range runs {
		if run.Name == "cyclepivot_legacy" {
			continue
		}
		out[run.Name] = drawdownAttributionFromMetrics(legacy.Metrics, run.Metrics)
	}
	return out
}

func drawdownAttributionFromMetrics(legacy, candidate backtest.Metrics) drawdownAttribution {
	startIdx, endIdx, depth := maxDrawdownRange(candidate)
	out := drawdownAttribution{MaxDrawdownDepth: depth}
	if startIdx >= 0 && startIdx < len(candidate.EquityTimestamps) {
		out.MaxDrawdownStart = time.UnixMilli(candidate.EquityTimestamps[startIdx]).UTC().Format("2006-01-02")
	}
	if endIdx >= 0 && endIdx < len(candidate.EquityTimestamps) {
		out.MaxDrawdownEnd = time.UnixMilli(candidate.EquityTimestamps[endIdx]).UTC().Format("2006-01-02")
	}
	out.LegacyPositionDuringMaxDD = avgPositionInRange(legacy.PositionCurve, startIdx, endIdx)
	out.OverlayPositionDuringMaxDD = avgPositionInRange(candidate.PositionCurve, startIdx, endIdx)
	out.AvgPositionDeltaDuringMaxDD = out.OverlayPositionDuringMaxDD - out.LegacyPositionDuringMaxDD
	if startIdx < 0 || endIdx < startIdx || endIdx >= len(candidate.EquityTimestamps) {
		return out
	}
	startMS := candidate.EquityTimestamps[startIdx]
	endMS := candidate.EquityTimestamps[endIdx]
	for _, point := range candidate.AdaptiveCycleStateSeries {
		if point.TimestampMS < startMS || point.TimestampMS > endMS {
			continue
		}
		if point.LowTurnoverReductionBlocked {
			out.MissedDeleveragingEvents++
		}
		if point.CooldownBlockedReduction {
			out.CooldownBlockedReductions++
		}
		if point.MinDeltaBlockedReduction {
			out.MinDeltaBlockedReductions++
		}
		if point.RiskBypassTriggered {
			out.RiskBypassTriggerCount++
		}
		if point.SellBypassTriggered {
			out.SellBypassTriggerCount++
		}
		if point.DrawdownCapTriggered {
			out.DrawdownCapTriggerCount++
		}
	}
	return out
}

func maxDrawdownRange(metrics backtest.Metrics) (int, int, float64) {
	if len(metrics.EquityCurve) == 0 {
		return -1, -1, 0
	}
	peakIdx := 0
	bestPeakIdx := 0
	bestTroughIdx := 0
	peak := metrics.EquityCurve[0]
	maxDD := 0.0
	for i, equity := range metrics.EquityCurve {
		if equity > peak {
			peak = equity
			peakIdx = i
		}
		if peak <= 0 {
			continue
		}
		dd := 1 - equity/peak
		if dd > maxDD {
			maxDD = dd
			bestPeakIdx = peakIdx
			bestTroughIdx = i
		}
	}
	return bestPeakIdx, bestTroughIdx, maxDD
}

func avgPositionInRange(values []float64, startIdx, endIdx int) float64 {
	if len(values) == 0 || startIdx < 0 || endIdx < startIdx {
		return 0
	}
	if startIdx >= len(values) {
		return 0
	}
	if endIdx >= len(values) {
		endIdx = len(values) - 1
	}
	var sum float64
	var count int
	for i := startIdx; i <= endIdx; i++ {
		sum += values[i]
		count++
	}
	if count == 0 {
		return 0
	}
	return sum / float64(count)
}

func overlayDiagnosticsFromMetrics(legacy, candidate backtest.Metrics) overlayDiagnostics {
	out := overlayDiagnostics{
		PNLDeltaVsLegacy:        candidate.FinalEquity - legacy.FinalEquity,
		TurnoverDeltaVsLegacy:   candidate.Turnover - legacy.Turnover,
		TradesDeltaVsLegacy:     candidate.Trades - legacy.Trades,
		AvoidedDrawdownVsLegacy: legacy.MaxDrawdown - candidate.MaxDrawdown,
		MissedRallyVsLegacy:     candidate.MaxMissedRally - legacy.MaxMissedRally,
	}
	if candidate.AdaptiveDiagnostics != nil {
		out.PNLDeltaByState = deltaFloatMap(candidate.AdaptiveDiagnostics.PnLByState, nil)
	}
	if legacy.AdaptiveDiagnostics != nil && candidate.AdaptiveDiagnostics != nil {
		out.PNLDeltaByState = deltaFloatMap(candidate.AdaptiveDiagnostics.PnLByState, legacy.AdaptiveDiagnostics.PnLByState)
	}
	n := len(legacy.PositionCurve)
	if len(candidate.PositionCurve) < n {
		n = len(candidate.PositionCurve)
	}
	if n == 0 {
		return out
	}
	for i := 0; i < n; i++ {
		delta := candidate.PositionCurve[i] - legacy.PositionCurve[i]
		out.AvgPositionDeltaVsLegacy += delta
		if delta < -1e-9 {
			out.DaysBelowLegacyPosition++
			if -delta > out.MaxPositionReductionVsLegacy {
				out.MaxPositionReductionVsLegacy = -delta
			}
		}
		if delta > 1e-9 {
			out.DaysAboveLegacyPosition++
			if delta > out.MaxPositionIncreaseVsLegacy {
				out.MaxPositionIncreaseVsLegacy = delta
			}
		}
	}
	out.AvgPositionDeltaVsLegacy /= float64(n)
	return out
}

func runResultByName(runs []runResult, name string) (runResult, bool) {
	for _, run := range runs {
		if run.Name == name {
			return run, true
		}
	}
	return runResult{}, false
}

func deltaFloatMap(candidate map[string]float64, legacy map[string]float64) map[string]float64 {
	if len(candidate) == 0 && len(legacy) == 0 {
		return nil
	}
	keys := map[string]struct{}{}
	for key := range candidate {
		keys[key] = struct{}{}
	}
	for key := range legacy {
		keys[key] = struct{}{}
	}
	out := make(map[string]float64, len(keys))
	for key := range keys {
		out[key] = candidate[key] - legacy[key]
	}
	return out
}

func mostPromisingAdaptive(rows []runReport, legacy runReport, hasLegacy bool) string {
	best := runReport{Name: "none"}
	bestScore := math.Inf(-1)
	for _, row := range rows {
		if row.Name == "cyclepivot_legacy" {
			continue
		}
		score := row.MAR
		if hasLegacy {
			score += 0.35 * safeRatio(legacy.MaxDD-row.MaxDD, math.Max(legacy.MaxDD, 1e-9))
			score += 0.15 * safeRatio(legacy.Turnover-row.Turnover, math.Max(legacy.Turnover, 1e-9))
			score += 0.20 * safeRatio(row.ROI, math.Max(math.Abs(legacy.ROI), 1e-9))
		}
		score -= 0.05 * float64(row.FalseTopExitCount+row.FalseBottomEntryCount)
		if score > bestScore {
			bestScore = score
			best = row
		}
	}
	if best.Name == "" {
		return "none"
	}
	return best.Name
}

func runByName(rows []runReport, name string) (runReport, bool) {
	for _, row := range rows {
		if row.Name == name {
			return row, true
		}
	}
	return runReport{}, false
}

func validateModes(dataSource, athMode, drawdownMode string) error {
	if dataSource != dataSourceKLineTable {
		return fmt.Errorf("unsupported data-source %q for this exploration run; use kline_table and do not fall back to close-only", dataSource)
	}
	if athMode != cyclepivot.ATHModeHigh && athMode != cyclepivot.ATHModeClose {
		return fmt.Errorf("unsupported ath-mode %q", athMode)
	}
	switch drawdownMode {
	case cyclepivot.DrawdownModeHighToClose, cyclepivot.DrawdownModeHighToLow, cyclepivot.DrawdownModeCloseToClose:
		return nil
	default:
		return fmt.Errorf("unsupported drawdown-mode %q", drawdownMode)
	}
}

func presetsWithResearchModes(athMode, drawdownMode string) []cyclepivot.AblationPreset {
	requested := []string{
		legacyRunName,
		"legacy_low_turnover_overlay",
		sellBypassRunName,
		"legacy_low_turnover_risk_bypass",
		"legacy_low_turnover_drawdown_guard",
	}
	byName := map[string]cyclepivot.AblationPreset{}
	for _, preset := range cyclepivot.AblationPresets() {
		preset.Params.Config.ATHMode = athMode
		preset.Params.Config.DrawdownMode = drawdownMode
		preset.Params.Config = cyclepivot.ClampConfig(preset.Params.Config)
		byName[preset.Name] = preset
	}
	out := make([]cyclepivot.AblationPreset, 0, len(requested))
	for _, name := range requested {
		if preset, ok := byName[name]; ok {
			out = append(out, preset)
		}
	}
	return out
}

func sellBypassCorePresets(athMode, drawdownMode string) []cyclepivot.AblationPreset {
	requested := map[string]struct{}{
		legacyRunName:     {},
		sellBypassRunName: {},
	}
	out := make([]cyclepivot.AblationPreset, 0, len(requested))
	for _, preset := range presetsWithResearchModes(athMode, drawdownMode) {
		if _, ok := requested[preset.Name]; ok {
			out = append(out, preset)
		}
	}
	return out
}

func sellBypassSensitivityPresets(athMode, drawdownMode string) []cyclepivot.AblationPreset {
	minDeltas := []float64{0.05, 0.07, 0.10}
	stateCooldowns := []int{5, 7, 10}
	sameDirectionCooldowns := []int{7, 10, 14}
	out := make([]cyclepivot.AblationPreset, 0, len(minDeltas)*len(stateCooldowns)*len(sameDirectionCooldowns))
	for _, minDelta := range minDeltas {
		for _, stateCooldown := range stateCooldowns {
			for _, sameCooldown := range sameDirectionCooldowns {
				params := cyclepivot.DefaultParams()
				params.Config.Mode = cyclepivot.ModeLegacyOverlay
				params.Config.LegacyOverlayMode = cyclepivot.LegacyOverlayLowTurnoverSellBypass
				params.Config.MinRebalanceDelta = minDelta
				params.Config.StateChangeCooldownBars = stateCooldown
				params.Config.SameDirectionTradeCooldownBars = sameCooldown
				params.Config.ATHMode = athMode
				params.Config.DrawdownMode = drawdownMode
				params.Config = cyclepivot.ClampConfig(params.Config)
				out = append(out, cyclepivot.AblationPreset{
					Name:   fmt.Sprintf("sell_bypass_delta_%s_state_%d_same_%d", sensitivityFloatToken(minDelta), stateCooldown, sameCooldown),
					Params: params,
				})
			}
		}
	}
	return out
}

func sensitivityFloatToken(value float64) string {
	return strings.ReplaceAll(strconv.FormatFloat(value, 'f', 2, 64), ".", "_")
}

func validateOHLCBars(bars []quant.Bar) (string, []string) {
	warnings := []string{}
	if len(bars) == 0 {
		return "empty", []string{"no kline rows loaded"}
	}
	hasRange := false
	seen := map[int64]struct{}{}
	for i, bar := range bars {
		if bar.OpenTime <= 0 {
			warnings = append(warnings, fmt.Sprintf("row %d has empty open_time", i))
			continue
		}
		if _, ok := seen[bar.OpenTime]; ok {
			warnings = append(warnings, fmt.Sprintf("duplicate open_time %d", bar.OpenTime))
		}
		seen[bar.OpenTime] = struct{}{}
		if bar.Open <= 0 || bar.High <= 0 || bar.Low <= 0 || bar.Close <= 0 {
			warnings = append(warnings, fmt.Sprintf("row %d has non-positive OHLC", i))
			continue
		}
		if bar.High < math.Max(bar.Open, bar.Close) || bar.Low > math.Min(bar.Open, bar.Close) {
			warnings = append(warnings, fmt.Sprintf("row %d has inconsistent OHLC range", i))
			continue
		}
		if bar.Open != bar.Close || bar.High != bar.Close || bar.Low != bar.Close {
			hasRange = true
		}
	}
	if len(warnings) > 0 {
		return "invalid", warnings
	}
	if !hasRange {
		return "close_only", []string{"all OHLC fields equal close; this is close-only data"}
	}
	return "ohlc", nil
}

func validateModesLegacy(dataSource, athMode, drawdownMode string) error {
	if dataSource != dataSourceKLineTable && dataSource != dataSourceDatasetJSON {
		return fmt.Errorf("unsupported data-source %q", dataSource)
	}
	if athMode != cyclepivot.ATHModeHigh && athMode != cyclepivot.ATHModeClose {
		return fmt.Errorf("unsupported ath-mode %q", athMode)
	}
	switch drawdownMode {
	case cyclepivot.DrawdownModeHighToClose, cyclepivot.DrawdownModeHighToLow, cyclepivot.DrawdownModeCloseToClose:
		return nil
	default:
		return fmt.Errorf("unsupported drawdown-mode %q", drawdownMode)
	}
}

func presetsWithResearchModesLegacy(athMode, drawdownMode string) []cyclepivot.AblationPreset {
	presets := cyclepivot.AblationPresets()
	out := make([]cyclepivot.AblationPreset, 0, len(presets))
	for _, preset := range presets {
		preset.Params.Config.ATHMode = athMode
		preset.Params.Config.DrawdownMode = drawdownMode
		preset.Params.Config = cyclepivot.ClampConfig(preset.Params.Config)
		out = append(out, preset)
	}
	return out
}

func legacyReportFromExploration(options runOptions, runRows []runReport) report {
	return report{
		StrategyID:     cyclepivot.StrategyID,
		Symbol:         options.Symbol,
		Interval:       options.Interval,
		DataSource:     options.DataSource,
		ATHMode:        options.ATHMode,
		DrawdownMode:   options.DrawdownMode,
		Runs:           runRows,
		BestByMAR:      bestBy(runRows, func(a, b runReport) bool { return a.MAR > b.MAR }),
		BestByROI:      bestBy(runRows, func(a, b runReport) bool { return a.ROI > b.ROI }),
		BestByMaxDD:    bestBy(runRows, func(a, b runReport) bool { return a.MaxDD < b.MaxDD }),
		BestByTurnover: bestBy(runRows, func(a, b runReport) bool { return a.Turnover < b.Turnover }),
		KnownLimits: []string{
			"Research diagnostics that look ahead are labels only and are not available to Step.",
			"Recommendation does not replace DefaultConfig; default mode remains legacy.",
		},
	}
}

func serviceBacktestWindowFromOptions(options runOptions) (serviceBacktestWindow, error) {
	var window serviceBacktestWindow
	if strings.TrimSpace(options.Start) != "" {
		startMS, err := parseDate(options.Start)
		if err != nil {
			return window, fmt.Errorf("parse start date: %w", err)
		}
		window.FromMS = startMS
		window.EvalStartLabel = options.Start
	}
	if strings.TrimSpace(options.End) != "" {
		endMS, err := parseEndDate(options.End)
		if err != nil {
			return window, fmt.Errorf("parse end date: %w", err)
		}
		window.ToMS = endMS
		window.EndLabel = options.End
	}
	if window.FromMS > 0 && window.ToMS > 0 && window.ToMS < window.FromMS {
		return window, errors.New("invalid backtest date range")
	}
	return window, nil
}

func runPresetSetViaService(ctx context.Context, client *http.Client, options runOptions, token string, window serviceBacktestWindow, presets []cyclepivot.AblationPreset) ([]runResult, error) {
	runs := make([]runResult, 0, len(presets))
	for _, preset := range presets {
		rawParams, err := cyclepivot.EncodeParams(preset.Params)
		if err != nil {
			return nil, fmt.Errorf("%s: encode params: %w", preset.Name, err)
		}
		payload := serviceBacktestRequest{
			StrategyID: cyclepivot.StrategyID,
			Symbol:     options.Symbol,
			Interval:   options.Interval,
			FromMS:     window.FromMS,
			ToMS:       window.ToMS,
			ParamPack:  rawParams,
		}
		var response serviceBacktestResponse
		if err := postServiceJSON(ctx, client, options.ServiceURL, "/api/v1/research/cyclepivot/backtests", token, payload, &response); err != nil {
			return nil, fmt.Errorf("%s: %w", preset.Name, err)
		}
		if response.Status != "succeeded" || response.Result == nil {
			if response.Error == "" {
				response.Error = "service did not return metrics"
			}
			return nil, fmt.Errorf("%s: %s", preset.Name, response.Error)
		}
		runs = append(runs, runResult{
			Name:     preset.Name,
			Metrics:  *response.Result,
			Window:   window,
			Response: response,
		})
	}
	return runs, nil
}

func ensureServiceToken(ctx context.Context, client *http.Client, options runOptions) (string, error) {
	if token := strings.TrimSpace(options.AuthToken); token != "" {
		return token, nil
	}
	email := strings.TrimSpace(options.AuthEmail)
	password := strings.TrimSpace(options.AuthPassword)
	if email == "" || password == "" {
		return "", errors.New("QUANTSAAS_TOKEN or auth email/password is required for the 8080 service")
	}
	loginToken, err := requestServiceToken(ctx, client, options.ServiceURL, "/api/v1/auth/login", email, password)
	if err == nil {
		return loginToken, nil
	}
	var httpErr *serviceHTTPError
	if !errors.As(err, &httpErr) || httpErr.StatusCode != http.StatusUnauthorized {
		return "", fmt.Errorf("login to 8080 service: %w", err)
	}
	registerToken, registerErr := requestServiceToken(ctx, client, options.ServiceURL, "/api/v1/auth/register", email, password)
	if registerErr == nil {
		return registerToken, nil
	}
	return "", fmt.Errorf("login/register to 8080 service failed: login=%v register=%v", err, registerErr)
}

func requestServiceToken(ctx context.Context, client *http.Client, serviceURL, path, email, password string) (string, error) {
	var response serviceAuthResponse
	if err := postServiceJSON(ctx, client, serviceURL, path, "", serviceAuthRequest{Email: email, Password: password}, &response); err != nil {
		return "", err
	}
	if strings.TrimSpace(response.Token) == "" {
		return "", errors.New("service returned empty auth token")
	}
	return response.Token, nil
}

func postServiceJSON(ctx context.Context, client *http.Client, serviceURL, path, token string, payload any, target any) error {
	endpoint, err := serviceEndpoint(serviceURL, path)
	if err != nil {
		return err
	}
	raw, err := json.Marshal(payload)
	if err != nil {
		return err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, endpoint, bytes.NewReader(raw))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	if strings.TrimSpace(token) != "" {
		req.Header.Set("Authorization", "Bearer "+strings.TrimSpace(token))
	}
	resp, err := client.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	body, readErr := io.ReadAll(io.LimitReader(resp.Body, 10<<20))
	if readErr != nil {
		return readErr
	}
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return &serviceHTTPError{StatusCode: resp.StatusCode, Body: string(body)}
	}
	if target == nil {
		return nil
	}
	if err := json.Unmarshal(body, target); err != nil {
		return fmt.Errorf("decode service response: %w", err)
	}
	return nil
}

func serviceEndpoint(serviceURL, path string) (string, error) {
	base := strings.TrimSpace(serviceURL)
	if base == "" {
		base = defaultServiceURL
	}
	parsed, err := url.Parse(base)
	if err != nil {
		return "", err
	}
	if parsed.Scheme == "" || parsed.Host == "" {
		return "", fmt.Errorf("invalid service URL %q", serviceURL)
	}
	parsed.Path = strings.TrimRight(parsed.Path, "/") + path
	parsed.RawQuery = ""
	parsed.Fragment = ""
	return parsed.String(), nil
}

func runPresetSet(ctx context.Context, bars []quant.Bar, evalStartMS int64, presets []cyclepivot.AblationPreset) ([]runResult, error) {
	runs := make([]runResult, 0, len(presets))
	for _, preset := range presets {
		metrics, err := backtest.RunCyclePivotBacktest(ctx, bars, evalStartMS, preset.Params, defaultLotStep, defaultLotMin)
		if err != nil {
			return nil, fmt.Errorf("%s: %w", preset.Name, err)
		}
		runs = append(runs, runResult{Name: preset.Name, Metrics: metrics})
	}
	return runs, nil
}

func runReportFromMetrics(name string, metrics backtest.Metrics) runReport {
	row := runReport{
		Name:                           name,
		ROI:                            metrics.ROI,
		CAGR:                           metrics.CAGR,
		MaxDD:                          metrics.MaxDrawdown,
		MAR:                            metrics.MAR,
		Sharpe:                         metrics.Sharpe,
		Sortino:                        metrics.Sortino,
		Turnover:                       metrics.Turnover,
		Trades:                         metrics.Trades,
		AverageHoldingPeriod:           metrics.AverageHoldingPeriod,
		TimeInMarket:                   metrics.TimeInMarket,
		WinRate:                        metrics.WinRate,
		ProfitFactor:                   metrics.ProfitFactor,
		FeeImpact:                      metrics.FeeImpact,
		SlippageImpact:                 metrics.SlippageImpact,
		DataQuality:                    metrics.DataQuality,
		CloseOnlyWarning:               metrics.CloseOnlyWarning,
		IntradayDiagnosticsApproximate: metrics.IntradayDiagnosticsApprox,
		AdaptiveDiagnostics:            metrics.AdaptiveDiagnostics,
	}
	if metrics.AdaptiveDiagnostics != nil {
		diag := metrics.AdaptiveDiagnostics
		row.MaxMissedRally = diag.MaxMissedRally
		row.FalseTopExitCount = diag.FalseTopExitCount
		row.FalseBottomEntryCount = diag.FalseBottomEntryCount
		row.CandidateTopCount = diag.CandidateTopCount
		row.ConfirmedTopCount = diag.ConfirmedTopCount
		row.NewATHResetCount = diag.NewATHResetCount
		row.ReclaimReentryCount = diag.ReclaimReentryCount
		row.ReclaimReentrySuccessRate = diag.ReclaimReentrySuccessRate
		row.RetainedRunnerBenefit = diag.RetainedRunnerBenefit
		row.MissedRallyAfterSell = diag.MissedRallyAfterSell
		row.AvoidedDrawdownAfterSell = diag.AvoidedDrawdownAfterSell
		row.BottomWatchCount = diag.BottomWatchCount
		row.BottomReclaimCount = diag.BottomReclaimCount
		row.FailedBottomCount = diag.FailedBottomCount
		row.TurnoverByState = diag.TurnoverByState
		row.TradesByState = diag.TradesByState
		row.PnLByState = diag.PnLByState
	}
	return row
}

func betterRun(a, b runReport) bool {
	const eps = 1e-12
	if math.Abs(a.MAR-b.MAR) > eps {
		return a.MAR > b.MAR
	}
	if math.Abs(a.MaxDD-b.MaxDD) > eps {
		return a.MaxDD < b.MaxDD
	}
	if math.Abs(a.ROI-b.ROI) > eps {
		return a.ROI > b.ROI
	}
	if math.Abs(a.Turnover-b.Turnover) > eps {
		return a.Turnover < b.Turnover
	}
	if a.FalseTopExitCount != b.FalseTopExitCount {
		return a.FalseTopExitCount < b.FalseTopExitCount
	}
	return a.MaxMissedRally < b.MaxMissedRally
}

func bestAdaptiveRunName(runs []runReport) string {
	for _, run := range runs {
		if run.Name != "cyclepivot_legacy" {
			return run.Name
		}
	}
	return "none"
}

func bestBy(runs []runReport, better func(a, b runReport) bool) string {
	if len(runs) == 0 {
		return ""
	}
	best := runs[0]
	for _, run := range runs[1:] {
		if better(run, best) {
			best = run
		}
	}
	return best.Name
}

func evaluateMultiStart(ctx context.Context, bars []quant.Bar, presets []cyclepivot.AblationPreset) (multiStartReport, error) {
	var out multiStartReport
	first := bars[0].OpenTime
	last := bars[len(bars)-1].OpenTime
	byStart := map[string]map[string]multiStartRow{}
	for _, startDate := range defaultMultiStartDates {
		startMS, err := parseDate(startDate)
		if err != nil {
			return out, err
		}
		if startMS < first {
			out.Skipped = append(out.Skipped, skipRecord{StartDate: startDate, Reason: "start before first local bar"})
			continue
		}
		if startMS >= last {
			out.Skipped = append(out.Skipped, skipRecord{StartDate: startDate, Reason: "start is after available local history"})
			continue
		}
		runs, err := runPresetSet(ctx, bars, startMS, presets)
		if err != nil {
			return out, err
		}
		byStart[startDate] = map[string]multiStartRow{}
		for _, result := range runs {
			row := multiStartRowFromMetrics(startDate, result.Name, result.Metrics)
			out.Rows = append(out.Rows, row)
			byStart[startDate][result.Name] = row
		}
	}
	out.MultiStartRankTable = summarizeMultiStart(out.Rows, byStart)
	sort.SliceStable(out.MultiStartRankTable, func(i, j int) bool {
		return out.MultiStartRankTable[i].CandidateScore > out.MultiStartRankTable[j].CandidateScore
	})
	for _, row := range out.MultiStartRankTable {
		if row.Name != "cyclepivot_legacy" {
			out.BestMultiStartCandidate = row.Name
			break
		}
	}
	if out.BestMultiStartCandidate == "" {
		out.BestMultiStartCandidate = "none"
	}
	for _, row := range out.MultiStartRankTable {
		if row.Name == "cyclepivot_legacy" {
			continue
		}
		if row.EvaluationCount > 0 && (row.MeanMAR <= 0 || row.PositiveMARVsLegacyCount*2 < row.EvaluationCount || row.WorstMaxDD > 0.70) {
			out.UnstableCandidates = append(out.UnstableCandidates, row.Name)
		}
	}
	return out, nil
}

func multiStartRowFromMetrics(startDate, name string, metrics backtest.Metrics) multiStartRow {
	row := multiStartRow{
		StartDate:      startDate,
		Name:           name,
		ROI:            metrics.ROI,
		CAGR:           metrics.CAGR,
		MaxDD:          metrics.MaxDrawdown,
		MAR:            metrics.MAR,
		Sharpe:         metrics.Sharpe,
		Sortino:        metrics.Sortino,
		Turnover:       metrics.Turnover,
		Trades:         metrics.Trades,
		MaxMissedRally: metrics.MaxMissedRally,
	}
	if metrics.AdaptiveDiagnostics != nil {
		row.MaxMissedRally = metrics.AdaptiveDiagnostics.MaxMissedRally
		row.FalseTopExitCount = metrics.AdaptiveDiagnostics.FalseTopExitCount
		row.FalseBottomEntryCount = metrics.AdaptiveDiagnostics.FalseBottomEntryCount
	}
	return row
}

func summarizeMultiStart(rows []multiStartRow, byStart map[string]map[string]multiStartRow) []multiStartSummary {
	grouped := map[string][]multiStartRow{}
	for _, row := range rows {
		grouped[row.Name] = append(grouped[row.Name], row)
	}
	summaries := make([]multiStartSummary, 0, len(grouped))
	for name, values := range grouped {
		summary := multiStartSummary{Name: name, EvaluationCount: len(values)}
		mars := make([]float64, 0, len(values))
		rois := make([]float64, 0, len(values))
		maxdds := make([]float64, 0, len(values))
		for _, row := range values {
			mars = append(mars, row.MAR)
			rois = append(rois, row.ROI)
			maxdds = append(maxdds, row.MaxDD)
			summary.MeanMAR += row.MAR
			summary.MeanROI += row.ROI
			summary.MeanMaxDD += row.MaxDD
			summary.MeanTurnover += row.Turnover
			summary.MeanTrades += float64(row.Trades)
			if row.MaxDD > summary.WorstMaxDD {
				summary.WorstMaxDD = row.MaxDD
			}
			if legacy, ok := byStart[row.StartDate]["cyclepivot_legacy"]; ok && name != "cyclepivot_legacy" {
				if row.MAR > legacy.MAR {
					summary.PositiveMARVsLegacyCount++
				}
				if row.ROI > legacy.ROI {
					summary.PositiveROIVsLegacyCount++
				}
				if row.MaxDD < legacy.MaxDD {
					summary.LowerMaxDDVsLegacyCount++
				}
				if row.Turnover < legacy.Turnover {
					summary.LowerTurnoverVsLegacyCount++
				}
			}
		}
		n := float64(len(values))
		if n > 0 {
			summary.MeanMAR /= n
			summary.MeanROI /= n
			summary.MeanMaxDD /= n
			summary.MeanTurnover /= n
			summary.MeanTrades /= n
		}
		summary.MedianMAR = median(mars)
		summary.MedianROI = median(rois)
		summary.CandidateScore = candidateScore(name, values, byStart)
		summaries = append(summaries, summary)
	}
	return summaries
}

func candidateScore(name string, values []multiStartRow, byStart map[string]map[string]multiStartRow) float64 {
	if name == "cyclepivot_legacy" || len(values) == 0 {
		return 0
	}
	var marComponent, ddComponent, roiComponent, turnoverComponent float64
	var compared float64
	for _, row := range values {
		legacy, ok := byStart[row.StartDate]["cyclepivot_legacy"]
		if !ok {
			continue
		}
		compared++
		marComponent += safeRatio(row.MAR-legacy.MAR, math.Max(math.Abs(legacy.MAR), 1e-9))
		ddComponent += safeRatio(legacy.MaxDD-row.MaxDD, math.Max(legacy.MaxDD, 1e-9))
		roiComponent += safeRatio(row.ROI, math.Max(math.Abs(legacy.ROI), 1e-9))
		turnoverComponent += safeRatio(legacy.Turnover-row.Turnover, math.Max(legacy.Turnover, 1e-9))
	}
	if compared == 0 {
		return 0
	}
	return 0.40*(marComponent/compared) + 0.25*(ddComponent/compared) + 0.20*(roiComponent/compared) + 0.15*(turnoverComponent/compared)
}

func evaluateSegments(ctx context.Context, bars []quant.Bar, presets []cyclepivot.AblationPreset) (stageSegmentReport, error) {
	var out stageSegmentReport
	first := bars[0].OpenTime
	last := bars[len(bars)-1].OpenTime
	for _, segment := range defaultSegments {
		startMS, err := parseDate(segment.Start)
		if err != nil {
			return out, err
		}
		endMS, err := parseEndDate(segment.End)
		if err != nil {
			return out, err
		}
		if startMS < first {
			out.Skipped = append(out.Skipped, skipRecord{StartDate: segment.Start, Reason: segment.Name + ": segment starts before first local bar"})
			continue
		}
		if startMS >= last || endMS <= first {
			out.Skipped = append(out.Skipped, skipRecord{StartDate: segment.Start, Reason: segment.Name + ": segment outside local history"})
			continue
		}
		segmentBars := barsThrough(bars, minInt64(endMS, last))
		if len(segmentBars) == 0 || segmentBars[len(segmentBars)-1].OpenTime <= startMS {
			out.Skipped = append(out.Skipped, skipRecord{StartDate: segment.Start, Reason: segment.Name + ": insufficient bars"})
			continue
		}
		runs, err := runPresetSet(ctx, segmentBars, startMS, presets)
		if err != nil {
			return out, err
		}
		for _, result := range runs {
			out.Rows = append(out.Rows, stageSegmentRowFromMetrics(segment, result.Name, result.Metrics))
		}
	}
	return out, nil
}

func stageSegmentRowFromMetrics(segment segmentSpec, name string, metrics backtest.Metrics) stageSegmentRow {
	row := stageSegmentRow{
		Segment:   segment.Name,
		Name:      name,
		StartDate: segment.Start,
		EndDate:   segment.End,
		ROI:       metrics.ROI,
		MaxDD:     metrics.MaxDrawdown,
		MAR:       metrics.MAR,
		Turnover:  metrics.Turnover,
		Trades:    metrics.Trades,
	}
	if metrics.AdaptiveDiagnostics != nil {
		diag := metrics.AdaptiveDiagnostics
		row.TopStateCounts = map[string]int{
			cyclepivot.TopStateTopWatch:                 diag.TopWatchCount,
			cyclepivot.TopStateCandidateTop:             diag.CandidateTopCount,
			cyclepivot.TopStateTopShakeout:              diag.TopShakeoutCount,
			cyclepivot.TopStateConfirmedDistributionTop: diag.ConfirmedTopCount,
			cyclepivot.TopStateConfirmedBear:            diag.ConfirmedBearCount,
		}
		row.BottomStateCounts = map[string]int{
			cyclepivot.BottomStateBottomWatch:        diag.BottomWatchCount,
			cyclepivot.BottomStateBottomCapitulation: diag.BottomCapitulationCount,
			cyclepivot.BottomStateBottomReclaim:      diag.BottomReclaimCount,
			cyclepivot.BottomStateConfirmedBottom:    diag.ConfirmedBottomCount,
			cyclepivot.BottomStateFailedBottom:       diag.FailedBottomCount,
		}
		row.PnLByState = diag.PnLByState
		row.FalseTopExits = diag.FalseTopExitCount
		row.FalseBottomEntries = diag.FalseBottomEntryCount
		row.MissedRallyAfterSell = diag.MissedRallyAfterSell
		row.AvoidedDrawdownAfterSell = diag.AvoidedDrawdownAfterSell
	}
	return row
}

func compareLowTurnover(runs []runReport) []lowTurnoverComparison {
	byName := map[string]runReport{}
	for _, run := range runs {
		byName[run.Name] = run
	}
	base, ok := byName["adaptive_default"]
	if !ok {
		return nil
	}
	names := []string{"adaptive_low_turnover", "adaptive_low_turnover_v1", "adaptive_low_turnover_v2", "adaptive_low_turnover_bottom_only"}
	out := make([]lowTurnoverComparison, 0, len(names))
	for _, name := range names {
		run, ok := byName[name]
		if !ok {
			continue
		}
		out = append(out, lowTurnoverComparison{
			Name:                          name,
			ROIRetentionVsAdaptiveDefault: safeRatio(run.ROI, base.ROI),
			MaxDDChange:                   run.MaxDD - base.MaxDD,
			MARChange:                     run.MAR - base.MAR,
			TurnoverReduction:             base.Turnover - run.Turnover,
			TradesReduction:               base.Trades - run.Trades,
			MissedRallyChange:             run.MaxMissedRally - base.MaxMissedRally,
			BottomSideFalseEntryReduction: base.FalseBottomEntryCount - run.FalseBottomEntryCount,
			BottomSidePnLChange:           bottomSidePnL(run.PnLByState) - bottomSidePnL(base.PnLByState),
		})
	}
	return out
}

func bottomSidePnL(values map[string]float64) float64 {
	var total float64
	for _, state := range []string{
		cyclepivot.BottomStateBottomWatch,
		cyclepivot.BottomStateBottomCapitulation,
		cyclepivot.BottomStateBottomReclaim,
		cyclepivot.BottomStateConfirmedBottom,
		cyclepivot.BottomStateFailedBottom,
	} {
		total += values[state]
	}
	return total
}

func buildRecommendation(runs []runReport, multi multiStartReport, segments stageSegmentReport) adaptiveRecommendation {
	rec := adaptiveRecommendation{
		KeepDefaultUnchanged:            true,
		RecommendedCandidate:            "none",
		OHLCRequiredBeforeDefaultChange: true,
		NextAction:                      "keep legacy default; review OHLC candidate before any DefaultConfig change",
	}
	byName := map[string]runReport{}
	for _, run := range runs {
		byName[run.Name] = run
	}
	legacy, hasLegacy := byName["cyclepivot_legacy"]
	candidateName := bestAdaptiveRunName(runs)
	if candidateName == "" {
		candidateName = "none"
	}
	candidate, hasCandidate := byName[candidateName]
	if !hasLegacy || !hasCandidate || candidateName == "none" {
		rec.Reason = "no comparable adaptive candidate"
		return rec
	}
	rec.ROIRetentionVsLegacy = safeRatio(candidate.ROI, legacy.ROI)
	rec.MaxDDReductionVsLegacy = legacy.MaxDD - candidate.MaxDD
	rec.MARDeltaVsLegacy = candidate.MAR - legacy.MAR
	rec.TurnoverAcceptable = candidate.Turnover <= legacy.Turnover*1.10
	rec.MultiStartPassed = multi.BestMultiStartCandidate == candidateName && !containsString(multi.UnstableCandidates, candidateName)
	rec.StageSegmentPassed = segmentPasses(candidateName, segments)
	if candidate.DataQuality == "ohlc" && rec.MultiStartPassed && rec.StageSegmentPassed && rec.TurnoverAcceptable &&
		candidate.MaxDD < legacy.MaxDD && candidate.MAR >= legacy.MAR*0.95 && rec.ROIRetentionVsLegacy >= 0.90 {
		rec.RecommendedCandidate = candidateName
		rec.OHLCRequiredBeforeDefaultChange = false
		rec.Reason = candidateName + " passed OHLC, multi-start, segment, drawdown, and turnover candidate gates; keep as next candidate default only"
		rec.NextAction = "manual review candidate parameters; do not replace DefaultConfig without explicit approval"
		return rec
	}
	rec.RecommendedCandidate = candidateName
	rec.Reason = candidateName + " is the best current adaptive candidate by ranking, but gates are not strong enough to replace the legacy default"
	return rec
}

func segmentPasses(candidateName string, segments stageSegmentReport) bool {
	if candidateName == "none" {
		return false
	}
	bySegment := map[string]map[string]stageSegmentRow{}
	for _, row := range segments.Rows {
		if bySegment[row.Segment] == nil {
			bySegment[row.Segment] = map[string]stageSegmentRow{}
		}
		bySegment[row.Segment][row.Name] = row
	}
	var compared, lowerDD int
	for _, rows := range bySegment {
		legacy, okLegacy := rows["cyclepivot_legacy"]
		candidate, okCandidate := rows[candidateName]
		if !okLegacy || !okCandidate {
			continue
		}
		compared++
		if candidate.MaxDD <= legacy.MaxDD {
			lowerDD++
		}
	}
	return compared > 0 && lowerDD*2 >= compared
}

func evaluateSellBypassMultiStartViaService(ctx context.Context, client *http.Client, options runOptions, token string, presets []cyclepivot.AblationPreset) (sellBypassMultiStartReport, error) {
	var out sellBypassMultiStartReport
	baseWindow, err := serviceBacktestWindowFromOptions(options)
	if err != nil {
		return out, err
	}
	for _, startDate := range defaultMultiStartDates {
		startMS, err := parseDate(startDate)
		if err != nil {
			return out, err
		}
		window := serviceBacktestWindow{
			FromMS:         startMS,
			ToMS:           baseWindow.ToMS,
			EvalStartLabel: startDate,
			EndLabel:       baseWindow.EndLabel,
		}
		if window.ToMS > 0 && window.ToMS <= window.FromMS {
			out.Skipped = append(out.Skipped, skipRecord{StartDate: startDate, Reason: "start is after requested end date"})
			continue
		}
		runs, err := runPresetSetViaService(ctx, client, options, token, window, presets)
		if err != nil {
			out.Skipped = append(out.Skipped, skipRecord{StartDate: startDate, Reason: err.Error()})
			continue
		}
		legacy, hasLegacy := runResultByName(runs, legacyRunName)
		if !hasLegacy {
			out.Skipped = append(out.Skipped, skipRecord{StartDate: startDate, Reason: "missing legacy baseline"})
			continue
		}
		for _, result := range runs {
			row := sellBypassMultiStartRowFromMetrics(startDate, result.Name, result.Metrics)
			row = compareMultiStartRowToLegacy(row, legacy.Metrics)
			out.Rows = append(out.Rows, row)
		}
	}
	out.Comparisons = summarizeSellBypassMultiStart(out.Rows)
	for _, summary := range out.Comparisons {
		if summary.Name == sellBypassRunName {
			out.Summary = summary
			break
		}
	}
	out.Verdict = sellBypassMultiStartVerdict(out.Summary)
	return out, nil
}

func sellBypassMultiStartRowFromMetrics(startDate, name string, metrics backtest.Metrics) sellBypassMultiStartRow {
	row := sellBypassMultiStartRow{
		StartDate:      startDate,
		Name:           name,
		ROI:            metrics.ROI,
		CAGR:           metrics.CAGR,
		MaxDD:          metrics.MaxDrawdown,
		MAR:            metrics.MAR,
		Sharpe:         metrics.Sharpe,
		Sortino:        metrics.Sortino,
		Turnover:       metrics.Turnover,
		Trades:         metrics.Trades,
		TimeInMarket:   metrics.TimeInMarket,
		MaxMissedRally: metrics.MaxMissedRally,
	}
	if metrics.AdaptiveDiagnostics != nil {
		row.MaxMissedRally = metrics.AdaptiveDiagnostics.MaxMissedRally
	}
	return row
}

func compareMultiStartRowToLegacy(row sellBypassMultiStartRow, legacy backtest.Metrics) sellBypassMultiStartRow {
	if row.Name == legacyRunName {
		row.ROIRetentionVsLegacy = 1
		row.ValidationGatePassed = true
		return row
	}
	row.ROIRetentionVsLegacy = roiRetentionVsLegacy(row.ROI, legacy.ROI)
	row.MaxDDDeltaVsLegacy = row.MaxDD - legacy.MaxDrawdown
	row.MARDeltaVsLegacy = row.MAR - legacy.MAR
	row.TurnoverReductionVsLegacy = legacy.Turnover - row.Turnover
	row.TradesReductionVsLegacy = legacy.Trades - row.Trades
	row.ValidationGatePassed = validationGatePassedValues(row.ROI, row.MaxDD, row.MAR, row.Turnover, legacy.ROI, legacy.MaxDrawdown, legacy.MAR, legacy.Turnover)
	return row
}

func summarizeSellBypassMultiStart(rows []sellBypassMultiStartRow) []sellBypassMultiStartSummary {
	grouped := map[string][]sellBypassMultiStartRow{}
	for _, row := range rows {
		if row.Name == legacyRunName {
			continue
		}
		grouped[row.Name] = append(grouped[row.Name], row)
	}
	summaries := make([]sellBypassMultiStartSummary, 0, len(grouped))
	for name, values := range grouped {
		summary := sellBypassMultiStartSummary{Name: name, EvaluationCount: len(values)}
		roiRetentions := make([]float64, 0, len(values))
		maxDDDeltas := make([]float64, 0, len(values))
		marDeltas := make([]float64, 0, len(values))
		for _, row := range values {
			roiRetentions = append(roiRetentions, row.ROIRetentionVsLegacy)
			maxDDDeltas = append(maxDDDeltas, row.MaxDDDeltaVsLegacy)
			marDeltas = append(marDeltas, row.MARDeltaVsLegacy)
			summary.MeanROIRetentionVsLegacy += row.ROIRetentionVsLegacy
			summary.MeanMaxDDDeltaVsLegacy += row.MaxDDDeltaVsLegacy
			summary.MeanMARDeltaVsLegacy += row.MARDeltaVsLegacy
			summary.MeanTurnoverReductionVsLegacy += row.TurnoverReductionVsLegacy
			if row.MARDeltaVsLegacy >= 0 {
				summary.StartsMARAboveLegacy++
			}
			if row.MaxDDDeltaVsLegacy <= 0 {
				summary.StartsMaxDDBelowLegacy++
			}
			if row.ROIRetentionVsLegacy >= 0.85 {
				summary.StartsROIRetentionAbove85++
			}
			if row.TurnoverReductionVsLegacy > 0 {
				summary.StartsWithTurnoverReduction++
			}
			if row.TradesReductionVsLegacy > 0 {
				summary.StartsWithTradesReduction++
			}
			if row.ValidationGatePassed {
				summary.StartsPassingValidationGate++
			}
		}
		if summary.EvaluationCount > 0 {
			n := float64(summary.EvaluationCount)
			summary.MeanROIRetentionVsLegacy /= n
			summary.MeanMaxDDDeltaVsLegacy /= n
			summary.MeanMARDeltaVsLegacy /= n
			summary.MeanTurnoverReductionVsLegacy /= n
		}
		summary.MedianROIRetentionVsLegacy = median(roiRetentions)
		summary.MedianMaxDDDeltaVsLegacy = median(maxDDDeltas)
		summary.MedianMARDeltaVsLegacy = median(marDeltas)
		summaries = append(summaries, summary)
	}
	sort.SliceStable(summaries, func(i, j int) bool {
		if summaries[i].StartsPassingValidationGate != summaries[j].StartsPassingValidationGate {
			return summaries[i].StartsPassingValidationGate > summaries[j].StartsPassingValidationGate
		}
		if math.Abs(summaries[i].MedianMARDeltaVsLegacy-summaries[j].MedianMARDeltaVsLegacy) > 1e-12 {
			return summaries[i].MedianMARDeltaVsLegacy > summaries[j].MedianMARDeltaVsLegacy
		}
		return summaries[i].MedianMaxDDDeltaVsLegacy < summaries[j].MedianMaxDDDeltaVsLegacy
	})
	return summaries
}

func sellBypassMultiStartVerdict(summary sellBypassMultiStartSummary) string {
	if summary.EvaluationCount == 0 {
		return "no sell_bypass multi-start evaluations completed"
	}
	if summary.StartsPassingValidationGate*2 > summary.EvaluationCount {
		return fmt.Sprintf("passed majority gate: %d/%d starts satisfy ROI retention, MaxDD, MAR, and turnover gates", summary.StartsPassingValidationGate, summary.EvaluationCount)
	}
	return fmt.Sprintf("not passed: %d/%d starts satisfy all validation gates", summary.StartsPassingValidationGate, summary.EvaluationCount)
}

func evaluateSellBypassStageSegmentsViaService(ctx context.Context, client *http.Client, options runOptions, token string, presets []cyclepivot.AblationPreset) (sellBypassStageSegmentReport, error) {
	var out sellBypassStageSegmentReport
	baseWindow, err := serviceBacktestWindowFromOptions(options)
	if err != nil {
		return out, err
	}
	for _, segment := range defaultSegments {
		startMS, err := parseDate(segment.Start)
		if err != nil {
			return out, err
		}
		endMS, err := parseEndDate(segment.End)
		if err != nil {
			return out, err
		}
		endLabel := segment.End
		if baseWindow.ToMS > 0 && baseWindow.ToMS < endMS {
			endMS = baseWindow.ToMS
			endLabel = baseWindow.EndLabel
		}
		if endMS <= startMS {
			out.Skipped = append(out.Skipped, skipRecord{StartDate: segment.Start, Reason: segment.Name + ": segment outside requested range"})
			continue
		}
		window := serviceBacktestWindow{
			FromMS:         startMS,
			ToMS:           endMS,
			EvalStartLabel: segment.Start,
			EndLabel:       endLabel,
		}
		runs, err := runPresetSetViaService(ctx, client, options, token, window, presets)
		if err != nil {
			out.Skipped = append(out.Skipped, skipRecord{StartDate: segment.Start, Reason: segment.Name + ": " + err.Error()})
			continue
		}
		legacy, hasLegacy := runResultByName(runs, legacyRunName)
		candidate, hasCandidate := runResultByName(runs, sellBypassRunName)
		if !hasLegacy || !hasCandidate {
			out.Skipped = append(out.Skipped, skipRecord{StartDate: segment.Start, Reason: segment.Name + ": missing legacy or sell_bypass result"})
			continue
		}
		for _, result := range runs {
			row := sellBypassStageSegmentRowFromMetrics(segment, result.Name, result.Metrics)
			row.EndDate = endLabel
			row = compareStageSegmentRowToLegacy(row, result.Metrics, legacy.Metrics)
			out.Rows = append(out.Rows, row)
		}
		if isBearSegment(segment.Name) {
			out.BearSegmentsChecked++
			if candidate.Metrics.MaxDrawdown <= legacy.Metrics.MaxDrawdown+0.01 {
				out.BearSegmentsPassed++
			}
		} else {
			out.BullRecoverySegmentsChecked++
			if roiRetentionVsLegacy(candidate.Metrics.ROI, legacy.Metrics.ROI) >= 0.75 {
				out.BullRecoverySegmentsPassed++
			}
		}
	}
	out.Verdict = sellBypassStageSegmentVerdict(out)
	return out, nil
}

func sellBypassStageSegmentRowFromMetrics(segment segmentSpec, name string, metrics backtest.Metrics) sellBypassStageSegmentRow {
	flags := stateFlagCountsFromMetrics(metrics)
	return sellBypassStageSegmentRow{
		Segment:                   segment.Name,
		Name:                      name,
		StartDate:                 segment.Start,
		EndDate:                   segment.End,
		ROI:                       metrics.ROI,
		MaxDD:                     metrics.MaxDrawdown,
		MAR:                       metrics.MAR,
		Turnover:                  metrics.Turnover,
		Trades:                    metrics.Trades,
		AveragePosition:           avgPosition(metrics.PositionCurve),
		SellBypassTriggerCount:    flags.SellBypassTriggered,
		CooldownBlockedReductions: flags.CooldownBlockedReductions,
		MinDeltaBlockedReductions: flags.MinDeltaBlockedReductions,
	}
}

func compareStageSegmentRowToLegacy(row sellBypassStageSegmentRow, metrics, legacy backtest.Metrics) sellBypassStageSegmentRow {
	if row.Name == legacyRunName {
		row.ROIRetentionVsLegacy = 1
		return row
	}
	row.ROIRetentionVsLegacy = roiRetentionVsLegacy(row.ROI, legacy.ROI)
	row.PNLDeltaVsLegacy = metrics.FinalEquity - legacy.FinalEquity
	row.DrawdownDeltaVsLegacy = row.MaxDD - legacy.MaxDrawdown
	row.TurnoverDeltaVsLegacy = row.Turnover - legacy.Turnover
	row.MissedRallyVsLegacy = metricsMaxMissedRally(metrics) - metricsMaxMissedRally(legacy)
	return row
}

func metricsMaxMissedRally(metrics backtest.Metrics) float64 {
	if metrics.AdaptiveDiagnostics != nil {
		return metrics.AdaptiveDiagnostics.MaxMissedRally
	}
	return metrics.MaxMissedRally
}

func isBearSegment(name string) bool {
	return strings.Contains(name, "bear")
}

func sellBypassStageSegmentVerdict(report sellBypassStageSegmentReport) string {
	if report.BearSegmentsChecked == 0 && report.BullRecoverySegmentsChecked == 0 {
		return "no stage segments completed"
	}
	bearPassed := report.BearSegmentsChecked == 0 || report.BearSegmentsPassed == report.BearSegmentsChecked
	bullPassed := report.BullRecoverySegmentsChecked == 0 || report.BullRecoverySegmentsPassed*2 >= report.BullRecoverySegmentsChecked
	if bearPassed && bullPassed {
		return fmt.Sprintf("passed: bear DD gate %d/%d, bull/recovery ROI-retention gate %d/%d", report.BearSegmentsPassed, report.BearSegmentsChecked, report.BullRecoverySegmentsPassed, report.BullRecoverySegmentsChecked)
	}
	return fmt.Sprintf("not passed: bear DD gate %d/%d, bull/recovery ROI-retention gate %d/%d", report.BearSegmentsPassed, report.BearSegmentsChecked, report.BullRecoverySegmentsPassed, report.BullRecoverySegmentsChecked)
}

func evaluateSellBypassSensitivityViaService(ctx context.Context, client *http.Client, options runOptions, token string, window serviceBacktestWindow) (sellBypassSensitivityReport, error) {
	var out sellBypassSensitivityReport
	core := sellBypassCorePresets(options.ATHMode, options.DrawdownMode)
	if len(core) == 0 {
		return out, errors.New("sensitivity run missing legacy preset")
	}
	presets := append([]cyclepivot.AblationPreset{core[0]}, sellBypassSensitivityPresets(options.ATHMode, options.DrawdownMode)...)
	runs, err := runPresetSetViaService(ctx, client, options, token, window, presets)
	if err != nil {
		return out, err
	}
	legacy, hasLegacy := runResultByName(runs, legacyRunName)
	if !hasLegacy {
		return out, errors.New("sensitivity run missing legacy baseline")
	}
	presetByName := map[string]cyclepivot.AblationPreset{}
	for _, preset := range presets {
		presetByName[preset.Name] = preset
	}
	for _, result := range runs {
		if result.Name == legacyRunName {
			continue
		}
		preset := presetByName[result.Name]
		row := sellBypassSensitivityRowFromMetrics(result.Name, preset.Params.Config, result.Metrics, legacy.Metrics)
		out.Rows = append(out.Rows, row)
	}
	sort.SliceStable(out.Rows, func(i, j int) bool {
		if math.Abs(out.Rows[i].MAR-out.Rows[j].MAR) > 1e-12 {
			return out.Rows[i].MAR > out.Rows[j].MAR
		}
		if math.Abs(out.Rows[i].MaxDD-out.Rows[j].MaxDD) > 1e-12 {
			return out.Rows[i].MaxDD < out.Rows[j].MaxDD
		}
		if math.Abs(out.Rows[i].ROIRetentionVsLegacy-out.Rows[j].ROIRetentionVsLegacy) > 1e-12 {
			return out.Rows[i].ROIRetentionVsLegacy > out.Rows[j].ROIRetentionVsLegacy
		}
		if math.Abs(out.Rows[i].TurnoverReductionVsLegacy-out.Rows[j].TurnoverReductionVsLegacy) > 1e-12 {
			return out.Rows[i].TurnoverReductionVsLegacy > out.Rows[j].TurnoverReductionVsLegacy
		}
		return out.Rows[i].TradesReductionVsLegacy > out.Rows[j].TradesReductionVsLegacy
	})
	if len(out.Rows) > 0 {
		out.BestSensitivityCandidate = out.Rows[0].Name
	}
	out.StableParameterRegion, out.OverfilteredRegion, out.UnderfilteredRegion = classifySensitivityRegions(out.Rows)
	out.Verdict = sellBypassSensitivityVerdict(out.Rows)
	return out, nil
}

func sellBypassSensitivityRowFromMetrics(name string, config cyclepivot.Config, metrics, legacy backtest.Metrics) sellBypassSensitivityRow {
	flags := stateFlagCountsFromMetrics(metrics)
	row := sellBypassSensitivityRow{
		Name:                           name,
		MinRebalanceDelta:              config.MinRebalanceDelta,
		StateChangeCooldownBars:        config.StateChangeCooldownBars,
		SameDirectionTradeCooldownBars: config.SameDirectionTradeCooldownBars,
		ROI:                            metrics.ROI,
		CAGR:                           metrics.CAGR,
		MaxDD:                          metrics.MaxDrawdown,
		MAR:                            metrics.MAR,
		Turnover:                       metrics.Turnover,
		Trades:                         metrics.Trades,
		ROIRetentionVsLegacy:           roiRetentionVsLegacy(metrics.ROI, legacy.ROI),
		MaxDDDeltaVsLegacy:             metrics.MaxDrawdown - legacy.MaxDrawdown,
		MARDeltaVsLegacy:               metrics.MAR - legacy.MAR,
		TurnoverReductionVsLegacy:      legacy.Turnover - metrics.Turnover,
		TradesReductionVsLegacy:        legacy.Trades - metrics.Trades,
		BlockedReductions:              flags.LowTurnoverReductionBlocked,
		BypassedReductions:             flags.SellBypassTriggered,
	}
	row.ValidationGatePassed = validationGatePassedValues(row.ROI, row.MaxDD, row.MAR, row.Turnover, legacy.ROI, legacy.MaxDrawdown, legacy.MAR, legacy.Turnover)
	return row
}

func classifySensitivityRegions(rows []sellBypassSensitivityRow) ([]string, []string, []string) {
	var stable, overfiltered, underfiltered []string
	for _, row := range rows {
		if row.ValidationGatePassed {
			stable = append(stable, row.Name)
		}
		if row.ROIRetentionVsLegacy < 0.85 && row.TurnoverReductionVsLegacy > 0 {
			overfiltered = append(overfiltered, row.Name)
		}
		if row.MaxDDDeltaVsLegacy > 0.01 || row.MARDeltaVsLegacy < 0 || row.TurnoverReductionVsLegacy <= 0 {
			underfiltered = append(underfiltered, row.Name)
		}
	}
	return stable, overfiltered, underfiltered
}

func sellBypassSensitivityVerdict(rows []sellBypassSensitivityRow) string {
	coveredDeltas := map[float64]struct{}{}
	for _, row := range rows {
		if row.ValidationGatePassed {
			coveredDeltas[row.MinRebalanceDelta] = struct{}{}
		}
	}
	if len(coveredDeltas) == 3 {
		return "passed: validation gates have at least one stable combo for each min_rebalance_delta in 0.05, 0.07, 0.10"
	}
	return fmt.Sprintf("not passed: stable combos cover %d/3 min_rebalance_delta values", len(coveredDeltas))
}

func buildSellBypassCandidateReview(rows []runReport, multi sellBypassMultiStartReport, segments sellBypassStageSegmentReport, sensitivity sellBypassSensitivityReport) sellBypassCandidateReview {
	out := sellBypassCandidateReview{
		CandidateName:            sellBypassRunName,
		ShouldBeCandidateDefault: "no",
		KeepDefaultLegacy:        true,
		Reason:                   "missing full-sample legacy or sell_bypass comparison",
		NextAction:               "keep legacy default and inspect missing research inputs",
	}
	legacy, hasLegacy := runByName(rows, legacyRunName)
	candidate, hasCandidate := runByName(rows, sellBypassRunName)
	if !hasLegacy || !hasCandidate {
		return out
	}
	out.ROIRetentionVsLegacy = roiRetentionVsLegacy(candidate.ROI, legacy.ROI)
	out.MaxDDDeltaVsLegacy = candidate.MaxDD - legacy.MaxDD
	out.MARDeltaVsLegacy = candidate.MAR - legacy.MAR
	out.TurnoverReductionVsLegacy = legacy.Turnover - candidate.Turnover
	out.TradesReductionVsLegacy = legacy.Trades - candidate.Trades
	out.FullSamplePassed = validationGatePassedValues(candidate.ROI, candidate.MaxDD, candidate.MAR, candidate.Turnover, legacy.ROI, legacy.MaxDD, legacy.MAR, legacy.Turnover)
	out.MultiStartPassed = multi.Summary.EvaluationCount > 0 && multi.Summary.StartsPassingValidationGate*2 > multi.Summary.EvaluationCount
	out.StageSegmentPassed = sellBypassStageSegmentPassed(segments)
	out.SensitivityPassed = sellBypassSensitivityPassed(sensitivity.Rows)
	out.ShouldEnterGASearch = out.FullSamplePassed && out.MultiStartPassed && out.StageSegmentPassed && out.SensitivityPassed
	if out.ShouldEnterGASearch {
		out.ShouldBeCandidateDefault = "watchlist"
		out.Reason = fmt.Sprintf("%s passed full-sample, multi-start, stage-segment, and sensitivity gates; this is a research watchlist candidate, not a default replacement", sellBypassRunName)
		out.NextAction = "allow a downstream GA search or manual review queue while keeping DefaultConfig legacy until explicit approval"
		return out
	}
	out.Reason = fmt.Sprintf("%s full_sample_passed=%t multi_start_passed=%t stage_segment_passed=%t sensitivity_passed=%t; keep legacy as default",
		sellBypassRunName,
		out.FullSamplePassed,
		out.MultiStartPassed,
		out.StageSegmentPassed,
		out.SensitivityPassed,
	)
	out.NextAction = "use this validation report to decide whether to narrow sell_bypass thresholds or stop the repair branch; do not enter GA in this run"
	return out
}

func sellBypassStageSegmentPassed(report sellBypassStageSegmentReport) bool {
	if report.BearSegmentsChecked == 0 && report.BullRecoverySegmentsChecked == 0 {
		return false
	}
	bearPassed := report.BearSegmentsChecked == 0 || report.BearSegmentsPassed == report.BearSegmentsChecked
	bullPassed := report.BullRecoverySegmentsChecked == 0 || report.BullRecoverySegmentsPassed*2 >= report.BullRecoverySegmentsChecked
	return bearPassed && bullPassed
}

func sellBypassSensitivityPassed(rows []sellBypassSensitivityRow) bool {
	coveredDeltas := map[float64]struct{}{}
	for _, row := range rows {
		if row.ValidationGatePassed {
			coveredDeltas[row.MinRebalanceDelta] = struct{}{}
		}
	}
	return len(coveredDeltas) == 3
}

func explorationConclusionFromSellBypassReview(review sellBypassCandidateReview, fallback lowTurnoverRepairConclusion) explorationConclusion {
	if review.CandidateName == "" {
		return explorationConclusionFromRepair(fallback)
	}
	return explorationConclusion{
		KeepDefaultLegacy:      true,
		BestByMAR:              fallback.BestByMAR,
		BestByROI:              fallback.BestByROI,
		BestByMaxDD:            fallback.BestByMaxDD,
		BestByTurnover:         fallback.BestByTurnover,
		MostPromisingCandidate: review.CandidateName,
		ShouldEnterGASearch:    review.ShouldEnterGASearch,
		Reason:                 review.Reason,
		NextParameterFocus: []string{
			"min_rebalance_delta",
			"state_change_cooldown_bars",
			"same_direction_trade_cooldown_bars",
			"sell_bypass_scope",
		},
	}
}

func validationGatePassedValues(candidateROI, candidateMaxDD, candidateMAR, candidateTurnover, legacyROI, legacyMaxDD, legacyMAR, legacyTurnover float64) bool {
	roiOK := roiRetentionVsLegacy(candidateROI, legacyROI) >= 0.85
	if legacyROI <= 0 {
		roiOK = candidateROI >= legacyROI
	}
	turnoverOK := candidateTurnover <= legacyTurnover*0.80
	if legacyTurnover <= 0 {
		turnoverOK = candidateTurnover <= legacyTurnover
	}
	return roiOK && candidateMaxDD <= legacyMaxDD+0.01 && candidateMAR >= legacyMAR && turnoverOK
}

func roiRetentionVsLegacy(candidateROI, legacyROI float64) float64 {
	return safeRatio(candidateROI, legacyROI)
}

func avgPosition(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	var sum float64
	for _, value := range values {
		sum += value
	}
	return sum / float64(len(values))
}

func stateFlagCountsFromMetrics(metrics backtest.Metrics) stateFlagCounts {
	var out stateFlagCounts
	for _, point := range metrics.AdaptiveCycleStateSeries {
		if point.SellBypassTriggered {
			out.SellBypassTriggered++
		}
		if point.CooldownBlockedReduction {
			out.CooldownBlockedReductions++
		}
		if point.MinDeltaBlockedReduction {
			out.MinDeltaBlockedReductions++
		}
		if point.LowTurnoverReductionBlocked {
			out.LowTurnoverReductionBlocked++
		}
	}
	return out
}

func writeArtifacts(outDir string, rep report, runs []runResult) (map[string]string, error) {
	if err := os.MkdirAll(outDir, 0o755); err != nil {
		return nil, err
	}
	artifacts := map[string]string{
		"report_json":       filepath.Join(outDir, "cyclepivot_ohlc_ablation_report.json"),
		"summary_json":      filepath.Join(outDir, "cyclepivot_ohlc_summary.json"),
		"summary_csv":       filepath.Join(outDir, "cyclepivot_ohlc_summary.csv"),
		"state_series_json": filepath.Join(outDir, "cyclepivot_ohlc_state_series.json"),
		"state_series_csv":  filepath.Join(outDir, "cyclepivot_ohlc_state_series.csv"),
		"trades_json":       filepath.Join(outDir, "cyclepivot_ohlc_trades.json"),
		"trades_csv":        filepath.Join(outDir, "cyclepivot_ohlc_trades.csv"),
	}
	if err := writeJSON(artifacts["summary_json"], rep.Runs); err != nil {
		return nil, err
	}
	if err := writeSummaryCSV(artifacts["summary_csv"], rep.Runs); err != nil {
		return nil, err
	}
	if err := writeStateSeries(artifacts["state_series_json"], artifacts["state_series_csv"], runs); err != nil {
		return nil, err
	}
	if err := writeTrades(artifacts["trades_json"], artifacts["trades_csv"], runs); err != nil {
		return nil, err
	}
	for key, path := range artifacts {
		artifacts[key] = filepath.ToSlash(path)
	}
	return artifacts, nil
}

func writeExplorationArtifacts(outDir string, rep explorationReport) (map[string]string, error) {
	if err := os.MkdirAll(outDir, 0o755); err != nil {
		return nil, err
	}
	artifacts := map[string]string{
		"report_json":        filepath.Join(outDir, "cyclepivot_sell_bypass_validation_report.json"),
		"multistart_csv":     filepath.Join(outDir, "cyclepivot_sell_bypass_multistart.csv"),
		"stage_segments_csv": filepath.Join(outDir, "cyclepivot_sell_bypass_stage_segments.csv"),
		"sensitivity_csv":    filepath.Join(outDir, "cyclepivot_sell_bypass_sensitivity.csv"),
	}
	if err := writeSellBypassMultiStartCSV(artifacts["multistart_csv"], rep.SellBypassMultiStart.Rows); err != nil {
		return nil, err
	}
	if err := writeSellBypassStageSegmentsCSV(artifacts["stage_segments_csv"], rep.SellBypassStageSegments.Rows); err != nil {
		return nil, err
	}
	if err := writeSellBypassSensitivityCSV(artifacts["sensitivity_csv"], rep.SellBypassSensitivity.Rows); err != nil {
		return nil, err
	}
	if len(rep.ComboResearch.FullRows) > 0 {
		comboArtifacts, err := writeComboResearchArtifacts(outDir, rep.ComboResearch)
		if err != nil {
			return nil, err
		}
		for key, path := range comboArtifacts {
			artifacts["combo_"+key] = path
		}
		rep.ComboResearch.Artifacts = comboArtifacts
	}
	if len(rep.ComboRefine.Rows) > 0 {
		refineArtifacts, err := writeComboRefineArtifacts(outDir, rep.ComboRefine)
		if err != nil {
			return nil, err
		}
		for key, path := range refineArtifacts {
			artifacts["combo_refine_"+key] = path
		}
		rep.ComboRefine.Artifacts = refineArtifacts
	}
	if len(rep.BroadExploration.Rows) > 0 {
		broadArtifacts, err := writeBroadExplorationArtifacts(outDir, rep.BroadExploration)
		if err != nil {
			return nil, err
		}
		for key, path := range broadArtifacts {
			artifacts["broad_"+key] = path
		}
		rep.BroadExploration.Artifacts = broadArtifacts
	}
	for key, path := range artifacts {
		artifacts[key] = filepath.ToSlash(path)
	}
	return artifacts, nil
}

func writeJSON(path string, value any) error {
	raw, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	raw = append(raw, '\n')
	return os.WriteFile(path, raw, 0o644)
}

func writeExplorationSummaryCSV(path string, rows []runReport, diagnostics map[string]overlayDiagnostics, attribution map[string]drawdownAttribution) error {
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	header := []string{"strategy", "ROI", "CAGR", "MaxDD", "MAR", "Sharpe", "Sortino", "Turnover", "Trades", "TimeInMarket", "MaxMissedRally", "CandidateTopCount", "ConfirmedTopCount", "FalseTopExitCount", "BottomWatchCount", "BottomReclaimCount", "FailedBottomCount", "FalseBottomEntryCount", "AvgPositionDeltaVsLegacy", "DaysBelowLegacyPosition", "DaysAboveLegacyPosition", "MaxPositionReductionVsLegacy", "MaxPositionIncreaseVsLegacy", "PNLDeltaVsLegacy", "TurnoverDeltaVsLegacy", "TradesDeltaVsLegacy", "AvoidedDrawdownVsLegacy", "MissedRallyVsLegacy", "MaxDrawdownStart", "MaxDrawdownEnd", "AvgPositionDeltaDuringMaxDD", "MissedDeleveragingEvents", "CooldownBlockedReductions", "MinDeltaBlockedReductions", "RiskBypassTriggerCount", "SellBypassTriggerCount", "DrawdownCapTriggerCount"}
	if err := w.Write(header); err != nil {
		return err
	}
	for _, row := range rows {
		diag := diagnostics[row.Name]
		dd := attribution[row.Name]
		if err := w.Write([]string{
			row.Name,
			floatString(row.ROI),
			floatString(row.CAGR),
			floatString(row.MaxDD),
			floatString(row.MAR),
			floatString(row.Sharpe),
			floatString(row.Sortino),
			floatString(row.Turnover),
			strconv.Itoa(row.Trades),
			floatString(row.TimeInMarket),
			floatString(row.MaxMissedRally),
			strconv.Itoa(row.CandidateTopCount),
			strconv.Itoa(row.ConfirmedTopCount),
			strconv.Itoa(row.FalseTopExitCount),
			strconv.Itoa(row.BottomWatchCount),
			strconv.Itoa(row.BottomReclaimCount),
			strconv.Itoa(row.FailedBottomCount),
			strconv.Itoa(row.FalseBottomEntryCount),
			floatString(diag.AvgPositionDeltaVsLegacy),
			strconv.Itoa(diag.DaysBelowLegacyPosition),
			strconv.Itoa(diag.DaysAboveLegacyPosition),
			floatString(diag.MaxPositionReductionVsLegacy),
			floatString(diag.MaxPositionIncreaseVsLegacy),
			floatString(diag.PNLDeltaVsLegacy),
			floatString(diag.TurnoverDeltaVsLegacy),
			strconv.Itoa(diag.TradesDeltaVsLegacy),
			floatString(diag.AvoidedDrawdownVsLegacy),
			floatString(diag.MissedRallyVsLegacy),
			dd.MaxDrawdownStart,
			dd.MaxDrawdownEnd,
			floatString(dd.AvgPositionDeltaDuringMaxDD),
			strconv.Itoa(dd.MissedDeleveragingEvents),
			strconv.Itoa(dd.CooldownBlockedReductions),
			strconv.Itoa(dd.MinDeltaBlockedReductions),
			strconv.Itoa(dd.RiskBypassTriggerCount),
			strconv.Itoa(dd.SellBypassTriggerCount),
			strconv.Itoa(dd.DrawdownCapTriggerCount),
		}); err != nil {
			return err
		}
	}
	return w.Error()
}

func writeSellBypassMultiStartCSV(path string, rows []sellBypassMultiStartRow) error {
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	header := []string{"start_date", "strategy", "ROI", "CAGR", "MaxDD", "MAR", "Sharpe", "Sortino", "Turnover", "Trades", "TimeInMarket", "MaxMissedRally", "ROIRetentionVsLegacy", "MaxDDDeltaVsLegacy", "MARDeltaVsLegacy", "TurnoverReductionVsLegacy", "TradesReductionVsLegacy", "ValidationGatePassed"}
	if err := w.Write(header); err != nil {
		return err
	}
	for _, row := range rows {
		if err := w.Write([]string{
			row.StartDate,
			row.Name,
			floatString(row.ROI),
			floatString(row.CAGR),
			floatString(row.MaxDD),
			floatString(row.MAR),
			floatString(row.Sharpe),
			floatString(row.Sortino),
			floatString(row.Turnover),
			strconv.Itoa(row.Trades),
			floatString(row.TimeInMarket),
			floatString(row.MaxMissedRally),
			floatString(row.ROIRetentionVsLegacy),
			floatString(row.MaxDDDeltaVsLegacy),
			floatString(row.MARDeltaVsLegacy),
			floatString(row.TurnoverReductionVsLegacy),
			strconv.Itoa(row.TradesReductionVsLegacy),
			boolString(row.ValidationGatePassed),
		}); err != nil {
			return err
		}
	}
	return w.Error()
}

func writeSellBypassStageSegmentsCSV(path string, rows []sellBypassStageSegmentRow) error {
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	header := []string{"segment", "strategy", "start_date", "end_date", "ROI", "MaxDD", "MAR", "Turnover", "Trades", "AvgPosition", "ROIRetentionVsLegacy", "PNLDeltaVsLegacy", "DrawdownDeltaVsLegacy", "TurnoverDeltaVsLegacy", "MissedRallyVsLegacy", "SellBypassTriggerCount", "CooldownBlockedReductions", "MinDeltaBlockedReductions"}
	if err := w.Write(header); err != nil {
		return err
	}
	for _, row := range rows {
		if err := w.Write([]string{
			row.Segment,
			row.Name,
			row.StartDate,
			row.EndDate,
			floatString(row.ROI),
			floatString(row.MaxDD),
			floatString(row.MAR),
			floatString(row.Turnover),
			strconv.Itoa(row.Trades),
			floatString(row.AveragePosition),
			floatString(row.ROIRetentionVsLegacy),
			floatString(row.PNLDeltaVsLegacy),
			floatString(row.DrawdownDeltaVsLegacy),
			floatString(row.TurnoverDeltaVsLegacy),
			floatString(row.MissedRallyVsLegacy),
			strconv.Itoa(row.SellBypassTriggerCount),
			strconv.Itoa(row.CooldownBlockedReductions),
			strconv.Itoa(row.MinDeltaBlockedReductions),
		}); err != nil {
			return err
		}
	}
	return w.Error()
}

func writeSellBypassSensitivityCSV(path string, rows []sellBypassSensitivityRow) error {
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	header := []string{"strategy", "min_rebalance_delta", "state_change_cooldown_bars", "same_direction_trade_cooldown_bars", "ROI", "CAGR", "MaxDD", "MAR", "Turnover", "Trades", "ROIRetentionVsLegacy", "MaxDDDeltaVsLegacy", "MARDeltaVsLegacy", "TurnoverReductionVsLegacy", "TradesReductionVsLegacy", "BlockedReductions", "BypassedReductions", "ValidationGatePassed"}
	if err := w.Write(header); err != nil {
		return err
	}
	for _, row := range rows {
		if err := w.Write([]string{
			row.Name,
			floatString(row.MinRebalanceDelta),
			strconv.Itoa(row.StateChangeCooldownBars),
			strconv.Itoa(row.SameDirectionTradeCooldownBars),
			floatString(row.ROI),
			floatString(row.CAGR),
			floatString(row.MaxDD),
			floatString(row.MAR),
			floatString(row.Turnover),
			strconv.Itoa(row.Trades),
			floatString(row.ROIRetentionVsLegacy),
			floatString(row.MaxDDDeltaVsLegacy),
			floatString(row.MARDeltaVsLegacy),
			floatString(row.TurnoverReductionVsLegacy),
			strconv.Itoa(row.TradesReductionVsLegacy),
			strconv.Itoa(row.BlockedReductions),
			strconv.Itoa(row.BypassedReductions),
			boolString(row.ValidationGatePassed),
		}); err != nil {
			return err
		}
	}
	return w.Error()
}

func writeSummaryCSV(path string, rows []runReport) error {
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	header := []string{"rank", "name", "roi", "cagr", "max_dd", "mar", "sharpe", "sortino", "turnover", "trades", "avg_holding_period", "time_in_market", "win_rate", "profit_factor", "fee_impact", "slippage_impact", "max_missed_rally", "false_top_exit_count", "false_bottom_entry_count", "candidate_top_count", "confirmed_top_count", "new_ath_reset_count", "reclaim_reentry_count", "bottom_watch_count", "bottom_reclaim_count", "failed_bottom_count", "turnover_by_state", "trades_by_state", "pnl_by_state"}
	if err := w.Write(header); err != nil {
		return err
	}
	for i, row := range rows {
		if err := w.Write([]string{
			strconv.Itoa(i + 1),
			row.Name,
			floatString(row.ROI),
			floatString(row.CAGR),
			floatString(row.MaxDD),
			floatString(row.MAR),
			floatString(row.Sharpe),
			floatString(row.Sortino),
			floatString(row.Turnover),
			strconv.Itoa(row.Trades),
			floatString(row.AverageHoldingPeriod),
			floatString(row.TimeInMarket),
			floatString(row.WinRate),
			floatString(row.ProfitFactor),
			floatString(row.FeeImpact),
			floatString(row.SlippageImpact),
			floatString(row.MaxMissedRally),
			strconv.Itoa(row.FalseTopExitCount),
			strconv.Itoa(row.FalseBottomEntryCount),
			strconv.Itoa(row.CandidateTopCount),
			strconv.Itoa(row.ConfirmedTopCount),
			strconv.Itoa(row.NewATHResetCount),
			strconv.Itoa(row.ReclaimReentryCount),
			strconv.Itoa(row.BottomWatchCount),
			strconv.Itoa(row.BottomReclaimCount),
			strconv.Itoa(row.FailedBottomCount),
			jsonString(row.TurnoverByState),
			jsonString(row.TradesByState),
			jsonString(row.PnLByState),
		}); err != nil {
			return err
		}
	}
	return w.Error()
}

func writeStateSeries(jsonPath, csvPath string, runs []runResult) error {
	type stateRow struct {
		Run string `json:"run"`
		backtest.AdaptiveCycleStatePoint
	}
	var rows []stateRow
	for _, run := range runs {
		for _, point := range run.Metrics.AdaptiveCycleStateSeries {
			rows = append(rows, stateRow{Run: run.Name, AdaptiveCycleStatePoint: point})
		}
	}
	if err := writeJSON(jsonPath, rows); err != nil {
		return err
	}
	file, err := os.Create(csvPath)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	if err := w.Write([]string{"run", "date", "timestamp_ms", "top_state", "bottom_state", "top_time_score", "bottom_time_score", "top_confirmation_score", "bottom_confirmation_score", "candidate_top", "confirmed_top", "new_ath_reset", "reclaim_triggered", "position_cap", "target_position", "action"}); err != nil {
		return err
	}
	for _, row := range rows {
		point := row.AdaptiveCycleStatePoint
		if err := w.Write([]string{
			row.Run,
			point.Date,
			strconv.FormatInt(point.TimestampMS, 10),
			point.TopState,
			point.BottomState,
			floatString(point.TopTimeScore),
			floatString(point.BottomTimeScore),
			floatString(point.TopConfirmationScore),
			floatString(point.BottomConfirmationScore),
			boolString(point.CandidateTop),
			boolString(point.ConfirmedTop),
			boolString(point.NewATHReset),
			boolString(point.ReclaimTriggered),
			floatString(point.PositionCap),
			floatString(point.TargetPosition),
			point.Action,
		}); err != nil {
			return err
		}
	}
	return w.Error()
}

func writeTrades(jsonPath, csvPath string, runs []runResult) error {
	type tradeRow struct {
		Run   string                  `json:"run"`
		Event backtest.RebalanceEvent `json:"event"`
	}
	var rows []tradeRow
	for _, run := range runs {
		for _, event := range run.Metrics.RebalanceEvents {
			rows = append(rows, tradeRow{Run: run.Name, Event: event})
		}
	}
	if err := writeJSON(jsonPath, rows); err != nil {
		return err
	}
	file, err := os.Create(csvPath)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	if err := w.Write([]string{"run", "date", "timestamp_ms", "price", "orders", "lot_transitions", "action", "top_state", "bottom_state", "signal_timestamp_ms", "execution_lag_bars"}); err != nil {
		return err
	}
	for _, row := range rows {
		event := row.Event
		action, _ := event.Diagnostics["action"].(string)
		topState, _ := event.Diagnostics["top_state"].(string)
		bottomState, _ := event.Diagnostics["bottom_state"].(string)
		if err := w.Write([]string{
			row.Run,
			time.UnixMilli(event.TimestampMS).UTC().Format("2006-01-02"),
			strconv.FormatInt(event.TimestampMS, 10),
			floatString(event.Price),
			jsonString(event.Orders),
			jsonString(event.LotTransitions),
			action,
			topState,
			bottomState,
			anyString(event.Diagnostics["signal_timestamp_ms"]),
			anyString(event.Diagnostics["execution_lag_bars"]),
		}); err != nil {
			return err
		}
	}
	return w.Error()
}

func loadCloseOnlyDataset(path string) ([]quant.Bar, string, string, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, "", "", err
	}
	var dataset closeOnlyDataset
	if err := json.Unmarshal(raw, &dataset); err != nil {
		return nil, "", "", err
	}
	bars := make([]quant.Bar, 0, len(dataset.Rows))
	for _, row := range dataset.Rows {
		if row.OpenTimeMS <= 0 || row.Close <= 0 {
			continue
		}
		bars = append(bars, quant.Bar{
			OpenTime: row.OpenTimeMS,
			Open:     row.Close,
			High:     row.Close,
			Low:      row.Close,
			Close:    row.Close,
		})
	}
	return bars, dataset.Symbol, dataset.Interval, nil
}

func evaluationStart(bars []quant.Bar, value string) (int64, string, error) {
	if len(bars) == 0 {
		return 0, "", errors.New("no bars")
	}
	if value == "" {
		return bars[0].OpenTime, time.UnixMilli(bars[0].OpenTime).UTC().Format("2006-01-02"), nil
	}
	ms, err := parseDate(value)
	if err != nil {
		return 0, "", err
	}
	if ms < bars[0].OpenTime {
		return 0, "", fmt.Errorf("start %s is before first local bar %s", value, time.UnixMilli(bars[0].OpenTime).UTC().Format("2006-01-02"))
	}
	if ms >= bars[len(bars)-1].OpenTime {
		return 0, "", fmt.Errorf("start %s is after available local history", value)
	}
	return ms, value, nil
}

func parseDate(value string) (int64, error) {
	t, err := time.Parse("2006-01-02", value)
	if err != nil {
		return 0, err
	}
	return t.UTC().UnixMilli(), nil
}

func parseEndDate(value string) (int64, error) {
	startMS, err := parseDate(value)
	if err != nil {
		return 0, err
	}
	return time.UnixMilli(startMS).UTC().AddDate(0, 0, 1).Add(-time.Millisecond).UnixMilli(), nil
}

func barsThrough(bars []quant.Bar, endMS int64) []quant.Bar {
	idx := sort.Search(len(bars), func(i int) bool { return bars[i].OpenTime > endMS })
	return bars[:idx]
}

func printReport(rep explorationReport) {
	fmt.Printf("cyclepivot exploration symbol=%s interval=%s data_source=%s data_quality=%s rows=%d start=%s end=%s\n",
		rep.DataQuality.Symbol,
		rep.DataQuality.Interval,
		rep.DataQuality.DataSource,
		rep.DataQuality.DataQuality,
		rep.DataQuality.RowCount,
		rep.DataQuality.StartTime,
		rep.DataQuality.EndTime,
	)
	for _, warning := range rep.DataQuality.Warnings {
		fmt.Printf("warning=%s\n", warning)
	}
	writer := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', 0)
	fmt.Fprintln(writer, "rank\tstrategy\troi\tcagr\tmax_dd\tmar\tsharpe\tsortino\tturnover\ttrades\tmax_missed_rally\tcandidate_top\tconfirmed_top\tfalse_top\tbottom_watch\tbottom_reclaim\tfalse_bottom")
	for i, row := range rep.RankTable {
		fmt.Fprintf(writer, "%d\t%s\t%.2f%%\t%.2f%%\t%.2f%%\t%.4f\t%.4f\t%.4f\t%.4f\t%d\t%.2f%%\t%d\t%d\t%d\t%d\t%d\t%d\n",
			i+1,
			row.Name,
			row.ROI*100,
			row.CAGR*100,
			row.MaxDD*100,
			row.MAR,
			row.Sharpe,
			row.Sortino,
			row.Turnover,
			row.Trades,
			row.MaxMissedRally*100,
			row.CandidateTopCount,
			row.ConfirmedTopCount,
			row.FalseTopExitCount,
			row.BottomWatchCount,
			row.BottomReclaimCount,
			row.FalseBottomEntryCount,
		)
	}
	_ = writer.Flush()
	review := rep.SellBypassCandidateReview
	fmt.Printf("candidate=%s full_sample_passed=%t multi_start_passed=%t stage_segment_passed=%t sensitivity_passed=%t should_enter_ga_search=%t should_be_candidate_default=%s keep_default_legacy=%t\n",
		review.CandidateName,
		review.FullSamplePassed,
		review.MultiStartPassed,
		review.StageSegmentPassed,
		review.SensitivityPassed,
		review.ShouldEnterGASearch,
		review.ShouldBeCandidateDefault,
		review.KeepDefaultLegacy,
	)
	fmt.Printf("reason=%s\n", review.Reason)
	comboConclusion := rep.ComboResearch.ComboResearchConclusion
	if comboConclusion.MostPromisingCombo != "" {
		fmt.Printf("combo_most_promising=%s combo_continue=%t combo_ga=%t combo_reason=%s\n",
			comboConclusion.MostPromisingCombo,
			comboConclusion.ShouldContinueComboResearch,
			comboConclusion.ShouldEnterGASearch,
			comboConclusion.Reason,
		)
	}
	refineConclusion := rep.ComboRefine.ComboRefineConclusion
	if refineConclusion.MostPromisingVariant != "" {
		fmt.Printf("combo_refine_most_promising=%s combo_refine_continue=%t combo_refine_ga=%t combo_refine_reason=%s\n",
			refineConclusion.MostPromisingVariant,
			refineConclusion.ShouldContinueRefine,
			refineConclusion.ShouldEnterGASearch,
			refineConclusion.Reason,
		)
	}
	broadConclusion := rep.BroadExploration.BroadExplorationConclusion
	if broadConclusion.MostPromisingRun != "" {
		fmt.Printf("broad_most_promising=%s broad_continue=%t broad_ga=%t broad_keep_default_legacy=%t broad_reason=%s\n",
			broadConclusion.MostPromisingRun,
			broadConclusion.ShouldContinueResearch,
			broadConclusion.ShouldEnterGASearch,
			broadConclusion.KeepDefaultLegacy,
			broadConclusion.Reason,
		)
	}
	if len(rep.Artifacts) > 0 {
		fmt.Printf("report=%s\n", rep.Artifacts["report_json"])
		fmt.Printf("multistart=%s\n", rep.Artifacts["multistart_csv"])
		fmt.Printf("stage_segments=%s\n", rep.Artifacts["stage_segments_csv"])
		fmt.Printf("sensitivity=%s\n", rep.Artifacts["sensitivity_csv"])
		if comboReport := rep.Artifacts["combo_report_json"]; comboReport != "" {
			fmt.Printf("combo_report=%s\n", comboReport)
			fmt.Printf("combo_summary=%s\n", rep.Artifacts["combo_summary_csv"])
			fmt.Printf("combo_multistart=%s\n", rep.Artifacts["combo_multistart_csv"])
		}
		if refineReport := rep.Artifacts["combo_refine_report_json"]; refineReport != "" {
			fmt.Printf("combo_refine_report=%s\n", refineReport)
			fmt.Printf("combo_refine_summary=%s\n", rep.Artifacts["combo_refine_summary_csv"])
		}
		if broadReport := rep.Artifacts["broad_report_json"]; broadReport != "" {
			fmt.Printf("broad_report=%s\n", broadReport)
			fmt.Printf("broad_summary=%s\n", rep.Artifacts["broad_summary_csv"])
			fmt.Printf("broad_top20=%s\n", rep.Artifacts["broad_top20_csv"])
			fmt.Printf("broad_multistart=%s\n", rep.Artifacts["broad_multistart_csv"])
			fmt.Printf("broad_family_summary=%s\n", rep.Artifacts["broad_family_summary_csv"])
		}
	}
}

func median(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sorted := append([]float64(nil), values...)
	sort.Float64s(sorted)
	mid := len(sorted) / 2
	if len(sorted)%2 == 1 {
		return sorted[mid]
	}
	return (sorted[mid-1] + sorted[mid]) / 2
}

func safeRatio(numerator, denominator float64) float64 {
	if math.Abs(denominator) <= 1e-12 {
		return 0
	}
	return numerator / denominator
}

func envDefault(name, fallback string) string {
	value := strings.TrimSpace(os.Getenv(name))
	if value == "" {
		return fallback
	}
	return value
}

func containsString(values []string, target string) bool {
	for _, value := range values {
		if value == target {
			return true
		}
	}
	return false
}

func minInt64(a, b int64) int64 {
	if a < b {
		return a
	}
	return b
}

func floatString(value float64) string {
	return strconv.FormatFloat(value, 'f', 10, 64)
}

func boolString(value bool) string {
	if value {
		return "true"
	}
	return "false"
}

func anyString(value any) string {
	switch v := value.(type) {
	case nil:
		return ""
	case string:
		return v
	case int:
		return strconv.Itoa(v)
	case int64:
		return strconv.FormatInt(v, 10)
	case float64:
		return floatString(v)
	case bool:
		return boolString(v)
	default:
		return fmt.Sprintf("%v", v)
	}
}

func jsonString(value any) string {
	if value == nil {
		return ""
	}
	raw, err := json.Marshal(value)
	if err != nil {
		return ""
	}
	return string(raw)
}
