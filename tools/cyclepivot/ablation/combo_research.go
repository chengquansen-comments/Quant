package main

import (
	"context"
	"encoding/csv"
	"errors"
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
	"quantsaas/internal/strategies/donchian"
)

const (
	alphaRunName                       = "cyclepivot-alpha"
	maRunName                          = "cyclepivot-ma"
	donchianRunName                    = "donchian-vol"
	maCoreSellBypassExitRunName        = "ma_core_sell_bypass_exit"
	maCoreSellBypassLowTurnoverRunName = "ma_core_sell_bypass_exit_low_turnover_buy"
	maLowTurnoverRelaxedTrendRunName   = "ma_low_turnover_buy_relaxed_trend"
	maLowTurnoverRebalanceOnlyRunName  = "ma_low_turnover_rebalance_only_filter"
	maSellBypassDrawdownCapRunName     = "ma_sell_bypass_drawdown_cap_light"
	alphaCoreSellBypassExitRunName     = "alpha_core_sell_bypass_exit"
	comboResearchMaxStartGapMillis     = int64(36 * time.Hour / time.Millisecond)
	comboResearchExecutionLagBars      = 1
	comboLowTurnoverMinRebalanceDelta  = 0.05
	comboLowTurnoverStateCooldownBars  = 5
	comboLowTurnoverSameTradeCooldown  = 14
	comboBuyFilterSimple               = "simple"
	comboBuyFilterRelaxedTrend         = "relaxed_trend"
	comboBuyFilterRebalanceOnly        = "rebalance_only"
	comboRuntimeLastStateKey           = "combo_last_state_key"
	comboRuntimeLastStateChangeMSKey   = "combo_last_state_change_ms"
	comboRuntimeLastTradeDirectionKey  = "combo_last_trade_direction"
	comboRuntimeLastTradeMSKey         = "combo_last_trade_ms"
)

type comboResearchReport struct {
	DataQuality             explorationDataQuality             `json:"data_quality"`
	FullRows                []comboMetricsRow                  `json:"full_rows"`
	MultiStart              comboMultiStartReport              `json:"multi_start"`
	OverlayDiagnostics      map[string]comboOverlayDiagnostics `json:"overlay_diagnostics"`
	GateResults             []comboGateResult                  `json:"gate_results"`
	ComboResearchConclusion comboResearchConclusion            `json:"combo_research_conclusion"`
	Artifacts               map[string]string                  `json:"artifacts,omitempty"`
	KnownLimits             []string                           `json:"known_limits"`
}

type comboMetricsRow struct {
	Name           string  `json:"name"`
	ROI            float64 `json:"roi"`
	CAGR           float64 `json:"cagr"`
	MaxDD          float64 `json:"max_dd"`
	MAR            float64 `json:"mar"`
	Sharpe         float64 `json:"sharpe"`
	Sortino        float64 `json:"sortino"`
	Turnover       float64 `json:"turnover"`
	Trades         int     `json:"trades"`
	TimeInMarket   float64 `json:"time_in_market"`
	MaxMissedRally float64 `json:"max_missed_rally"`
	ROI20240420    float64 `json:"roi_2024_04_20"`
	MAR2024        float64 `json:"mar_2024"`
	Bear2022MaxDD  float64 `json:"bear_2022_max_dd"`
	FeeImpact      float64 `json:"fee_impact"`
	SlippageImpact float64 `json:"slippage_impact"`
}

type comboMultiStartReport struct {
	Rows      []comboMultiStartRow     `json:"rows"`
	Skipped   []skipRecord             `json:"skipped"`
	Summaries []comboMultiStartSummary `json:"summaries"`
}

type comboMultiStartRow struct {
	StartDate      string  `json:"start_date"`
	Name           string  `json:"name"`
	ROI            float64 `json:"roi"`
	CAGR           float64 `json:"cagr"`
	MaxDD          float64 `json:"max_dd"`
	MAR            float64 `json:"mar"`
	Sharpe         float64 `json:"sharpe"`
	Sortino        float64 `json:"sortino"`
	Turnover       float64 `json:"turnover"`
	Trades         int     `json:"trades"`
	TimeInMarket   float64 `json:"time_in_market"`
	MaxMissedRally float64 `json:"max_missed_rally"`
}

type comboMultiStartSummary struct {
	Name                  string  `json:"name"`
	MeanROI               float64 `json:"mean_roi"`
	MedianROI             float64 `json:"median_roi"`
	MeanMAR               float64 `json:"mean_mar"`
	MedianMAR             float64 `json:"median_mar"`
	WorstMaxDD            float64 `json:"worst_max_dd"`
	MeanTurnover          float64 `json:"mean_turnover"`
	MeanTrades            float64 `json:"mean_trades"`
	PositiveROICount      int     `json:"positive_roi_count"`
	MARAboveLegacyCount   int     `json:"mar_above_legacy_count"`
	MaxDDBelowLegacyCount int     `json:"maxdd_below_legacy_count"`
	ROIRetentionVsMA      float64 `json:"roi_retention_vs_ma"`
	TurnoverReductionVsMA float64 `json:"turnover_reduction_vs_ma"`
	ROI20240420           float64 `json:"roi_2024_04_20"`
	MAR2024               float64 `json:"mar_2024"`
	EvaluationCount       int     `json:"evaluation_count"`
}

type comboOverlayDiagnostics struct {
	BaseStrategy                   string             `json:"base_strategy"`
	AvgPositionDeltaVsBase         float64            `json:"avg_position_delta_vs_base"`
	DaysBelowBasePosition          int                `json:"days_below_base_position"`
	DaysAboveBasePosition          int                `json:"days_above_base_position"`
	MaxPositionReductionVsBase     float64            `json:"max_position_reduction_vs_base"`
	PNLDeltaVsBase                 float64            `json:"pnl_delta_vs_base"`
	PNLDeltaByState                map[string]float64 `json:"pnl_delta_by_state"`
	TurnoverDeltaVsBase            float64            `json:"turnover_delta_vs_base"`
	TradesDeltaVsBase              int                `json:"trades_delta_vs_base"`
	AvoidedDrawdownVsBase          float64            `json:"avoided_drawdown_vs_base"`
	MissedRallyVsBase              float64            `json:"missed_rally_vs_base"`
	SellBypassTriggerCount         int                `json:"sell_bypass_trigger_count"`
	CooldownBypassedSellCount      int                `json:"cooldown_bypassed_sell_count"`
	BuyFilteredCount               int                `json:"buy_filtered_count"`
	OrdinaryRebalanceFilteredCount int                `json:"ordinary_rebalance_filtered_count"`
	DirectionalBuyAllowedCount     int                `json:"directional_buy_allowed_count"`
	DrawdownCapTriggerCount        int                `json:"drawdown_cap_trigger_count"`
}

type comboGateResult struct {
	Name           string   `json:"name"`
	PassedGates    []string `json:"passed_gates"`
	FailedGates    []string `json:"failed_gates"`
	TotalPassCount int      `json:"total_pass_count"`
	Verdict        string   `json:"verdict"`
}

type comboResearchConclusion struct {
	BestByROI                   string   `json:"best_by_roi"`
	BestByMAR                   string   `json:"best_by_mar"`
	BestByMaxDD                 string   `json:"best_by_maxdd"`
	BestByTurnover              string   `json:"best_by_turnover"`
	BestRecent2024              string   `json:"best_recent_2024"`
	MostPromisingCombo          string   `json:"most_promising_combo"`
	KeepDefaultLegacy           bool     `json:"keep_default_legacy"`
	ShouldEnterGASearch         bool     `json:"should_enter_ga_search"`
	ShouldContinueComboResearch bool     `json:"should_continue_combo_research"`
	Reason                      string   `json:"reason"`
	NextParameterFocus          []string `json:"next_parameter_focus"`
}

type comboRefineReport struct {
	DataQuality           explorationDataQuality             `json:"data_quality"`
	Rows                  []comboRefineRow                   `json:"rows"`
	OverlayDiagnostics    map[string]comboOverlayDiagnostics `json:"overlay_diagnostics"`
	GateResults           []comboRefineGateResult            `json:"gate_results"`
	ComboRefineConclusion comboRefineConclusion              `json:"combo_refine_conclusion"`
	Artifacts             map[string]string                  `json:"artifacts,omitempty"`
	KnownLimits           []string                           `json:"known_limits"`
}

type comboRefineRow struct {
	Name                           string  `json:"name"`
	ROI                            float64 `json:"roi"`
	CAGR                           float64 `json:"cagr"`
	MaxDD                          float64 `json:"max_dd"`
	MAR                            float64 `json:"mar"`
	Sharpe                         float64 `json:"sharpe"`
	Sortino                        float64 `json:"sortino"`
	Turnover                       float64 `json:"turnover"`
	Trades                         int     `json:"trades"`
	ROI20240420                    float64 `json:"roi_2024_04_20"`
	MAR2024                        float64 `json:"mar_2024"`
	Bear2022MaxDD                  float64 `json:"bear_2022_max_dd"`
	MaxMissedRally                 float64 `json:"max_missed_rally"`
	BuyFilteredCount               int     `json:"buy_filtered_count"`
	OrdinaryRebalanceFilteredCount int     `json:"ordinary_rebalance_filtered_count"`
	DirectionalBuyAllowedCount     int     `json:"directional_buy_allowed_count"`
	SellBypassTriggerCount         int     `json:"sell_bypass_trigger_count"`
	MissedRallyVsBase              float64 `json:"missed_rally_vs_base"`
	AvoidedDrawdownVsBase          float64 `json:"avoided_drawdown_vs_base"`
	ROIRetentionVsMA               float64 `json:"roi_retention_vs_ma"`
}

type comboRefineGateResult struct {
	Name              string   `json:"name"`
	PassedRequired    []string `json:"passed_required_gates"`
	FailedRequired    []string `json:"failed_required_gates"`
	PassedIdeal       []string `json:"passed_ideal_gates"`
	FailedIdeal       []string `json:"failed_ideal_gates"`
	RequiredPassCount int      `json:"required_pass_count"`
	IdealPassCount    int      `json:"ideal_pass_count"`
	Verdict           string   `json:"verdict"`
}

type comboRefineConclusion struct {
	BestByMAR            string   `json:"best_by_mar"`
	BestByROI            string   `json:"best_by_roi"`
	BestByMaxDD          string   `json:"best_by_maxdd"`
	BestByTurnover       string   `json:"best_by_turnover"`
	MostPromisingVariant string   `json:"most_promising_variant"`
	PassedRequiredGates  []string `json:"passed_required_gates"`
	KeepDefaultLegacy    bool     `json:"keep_default_legacy"`
	ShouldEnterGASearch  bool     `json:"should_enter_ga_search"`
	ShouldContinueRefine bool     `json:"should_continue_refine"`
	Reason               string   `json:"reason"`
	NextParameterFocus   []string `json:"next_parameter_focus"`
}

type comboRunStats struct {
	SellBypassTriggerCount         int
	CooldownBypassedSellCount      int
	BuyFilteredCount               int
	OrdinaryRebalanceFilteredCount int
	DirectionalBuyAllowedCount     int
	DrawdownCapTriggerCount        int
	WhipsawTradeCount              int
	SmallRebalanceTradeCount       int
}

type comboRunResult struct {
	Name         string
	BaseStrategy string
	Metrics      backtest.Metrics
	Stats        comboRunStats
}

type comboResearchSpec struct {
	Name         string
	BaseStrategy string
	Run          func(context.Context, []quant.Bar, int64) (backtest.Metrics, comboRunStats, error)
}

type comboStepOptions struct {
	Name                           string
	BaseStrategy                   string
	Spawn                          quant.SpawnPoint
	RebalanceBand                  float64
	MaxWeightStep                  float64
	SellBypassExit                 bool
	LowTurnoverBuy                 bool
	BuyFilterMode                  string
	MinRebalanceDelta              float64
	StateChangeCooldownBars        int
	SameDirectionTradeCooldownBars int
	NormalMinRebalanceDelta        float64
	NormalStateCooldownBars        int
	NormalSameTradeCooldownBars    int
	StrongTrendMinRebalanceDelta   float64
	StrongTrendStateCooldownBars   int
	StrongTrendSameTradeCooldown   int
	DirectionalMinDelta            float64
	OrdinaryMinDelta               float64
	DirectionalCooldownBars        int
	OrdinaryCooldownBars           int
	DrawdownCapLight               bool
	DrawdownCoreFloor              float64
}

type comboResearchBarsRequest struct {
	Symbol   string `json:"symbol"`
	Interval string `json:"interval"`
	FromMS   int64  `json:"from_ms,omitempty"`
	ToMS     int64  `json:"to_ms,omitempty"`
}

type comboResearchServiceBar struct {
	OpenTime int64   `json:"open_time"`
	Open     float64 `json:"open"`
	High     float64 `json:"high"`
	Low      float64 `json:"low"`
	Close    float64 `json:"close"`
}

type comboResearchBarsResponse struct {
	Status    string                    `json:"status"`
	Symbol    string                    `json:"symbol"`
	Interval  string                    `json:"interval"`
	RowCount  int                       `json:"row_count"`
	StartTime string                    `json:"start_time,omitempty"`
	EndTime   string                    `json:"end_time,omitempty"`
	Error     string                    `json:"error,omitempty"`
	Bars      []comboResearchServiceBar `json:"bars,omitempty"`
}

func evaluateComboResearch(ctx context.Context, options runOptions, window serviceBacktestWindow, client *http.Client, token string) (comboResearchReport, error) {
	bars, dataQuality, err := loadComboResearchBars(ctx, options, window, client, token)
	if err != nil {
		return comboResearchReport{}, err
	}
	specs := comboResearchSpecs(options.ATHMode, options.DrawdownMode)
	evalStartMS := comboEvalStartMS(bars, window.FromMS)
	fullRuns, err := runComboResearchSpecs(ctx, bars, evalStartMS, specs)
	if err != nil {
		return comboResearchReport{}, err
	}
	fullRows, err := buildComboFullRows(ctx, bars, fullRuns, specs)
	if err != nil {
		return comboResearchReport{}, err
	}
	multiStart, err := evaluateComboMultiStart(ctx, bars, specs)
	if err != nil {
		return comboResearchReport{}, err
	}
	overlayDiagnostics := buildComboOverlayDiagnostics(fullRuns)
	gates := buildComboGateResults(fullRows, multiStart.Summaries)
	conclusion := buildComboResearchConclusion(fullRows, gates)
	return comboResearchReport{
		DataQuality:             dataQuality,
		FullRows:                fullRows,
		MultiStart:              multiStart,
		OverlayDiagnostics:      overlayDiagnostics,
		GateResults:             gates,
		ComboResearchConclusion: conclusion,
		KnownLimits: []string{
			"Research-only combo wrapper; no historical strategy implementation is overwritten.",
			"DefaultConfig remains legacy and is not changed by this report.",
			"Bars are read from the same local SaaS KLine table used by the 8080 research service, selecting OHLC only and leaving volume unset.",
			"All combo and baseline rows in this combo report run with explicit t+1 execution lag.",
			"Sell-bypass logic only affects reductions; it never creates an add when the base target is above current position.",
			"No GA search is run; should_enter_ga_search remains false.",
		},
	}, nil
}

func loadComboResearchBars(ctx context.Context, options runOptions, window serviceBacktestWindow, client *http.Client, token string) ([]quant.Bar, explorationDataQuality, error) {
	payload := comboResearchBarsRequest{
		Symbol:   options.Symbol,
		Interval: options.Interval,
		FromMS:   window.FromMS,
		ToMS:     window.ToMS,
	}
	var response comboResearchBarsResponse
	if err := postServiceJSON(ctx, client, options.ServiceURL, "/api/v1/research/cyclepivot/ohlc-bars", token, payload, &response); err != nil {
		return nil, explorationDataQuality{}, fmt.Errorf("load combo research OHLC bars from 8080 service: %w", err)
	}
	if response.Status != "succeeded" {
		if response.Error == "" {
			response.Error = "service did not return OHLC bars"
		}
		return nil, explorationDataQuality{}, errors.New(response.Error)
	}
	bars := make([]quant.Bar, 0, len(response.Bars))
	for _, row := range response.Bars {
		bars = append(bars, quant.Bar{
			OpenTime: row.OpenTime,
			Open:     row.Open,
			High:     row.High,
			Low:      row.Low,
			Close:    row.Close,
		})
	}
	if err := validateComboBarCoverage(bars, window); err != nil {
		return nil, explorationDataQuality{}, err
	}
	quality, warnings := validateOHLCBars(bars)
	if quality != "ohlc" {
		return nil, explorationDataQuality{}, fmt.Errorf("combo research requires formal OHLC bars, got data_quality=%s warnings=%s", quality, strings.Join(warnings, "; "))
	}
	data := explorationDataQuality{
		DataSource:  options.DataSource,
		ServiceURL:  strings.TrimRight(options.ServiceURL, "/"),
		Symbol:      response.Symbol,
		Interval:    response.Interval,
		DataQuality: quality,
		RowCount:    len(bars),
		StartTime:   response.StartTime,
		EndTime:     response.EndTime,
		Warnings:    warnings,
	}
	if len(bars) > 0 && data.StartTime == "" {
		data.StartTime = time.UnixMilli(bars[0].OpenTime).UTC().Format(time.RFC3339)
	}
	if len(bars) > 0 && data.EndTime == "" {
		data.EndTime = time.UnixMilli(bars[len(bars)-1].OpenTime).UTC().Format(time.RFC3339)
	}
	if window.FromMS > 0 {
		data.Warnings = append(data.Warnings, "combo evaluation starts at "+time.UnixMilli(window.FromMS).UTC().Format("2006-01-02")+" after warmup")
	}
	return bars, data, nil
}

func validateComboBarCoverage(bars []quant.Bar, window serviceBacktestWindow) error {
	if len(bars) == 0 {
		return errors.New("no KLine rows loaded for combo research")
	}
	if window.FromMS <= 0 {
		return nil
	}
	for _, bar := range bars {
		if bar.OpenTime >= window.FromMS {
			if bar.OpenTime-window.FromMS > comboResearchMaxStartGapMillis {
				return fmt.Errorf("insufficient combo research data: requested start=%s actual first bar=%s",
					time.UnixMilli(window.FromMS).UTC().Format("2006-01-02"),
					time.UnixMilli(bar.OpenTime).UTC().Format("2006-01-02"),
				)
			}
			return nil
		}
	}
	return fmt.Errorf("insufficient combo research data: requested start=%s no bar at or after start",
		time.UnixMilli(window.FromMS).UTC().Format("2006-01-02"))
}

func comboEvalStartMS(bars []quant.Bar, requestedStartMS int64) int64 {
	if requestedStartMS > 0 {
		return requestedStartMS
	}
	if len(bars) == 0 {
		return 0
	}
	return bars[0].OpenTime
}

func comboResearchSpecs(athMode, drawdownMode string) []comboResearchSpec {
	cyclePivotPresets := map[string]cyclepivot.AblationPreset{}
	for _, preset := range sellBypassCorePresets(athMode, drawdownMode) {
		cyclePivotPresets[preset.Name] = preset
	}
	legacyPreset := cyclePivotPresets[legacyRunName]
	sellBypassPreset := cyclePivotPresets[sellBypassRunName]

	maParams := cyclepivotma.DefaultParams()
	maConfig := cyclepivotma.ClampConfig(maParams.Config)
	alphaParams := cyclepivotalpha.DefaultParams()
	alphaConfig := cyclepivotalpha.ClampConfig(alphaParams.Config)
	donchianParams := donchian.DefaultParams()

	specs := []comboResearchSpec{
		{
			Name:         legacyRunName,
			BaseStrategy: legacyRunName,
			Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
				metrics, err := backtest.RunCyclePivotBacktest(ctx, bars, evalStartMS, legacyPreset.Params, defaultLotStep, defaultLotMin)
				return metrics, comboRunStats{}, err
			},
		},
		{
			Name:         sellBypassRunName,
			BaseStrategy: legacyRunName,
			Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
				metrics, err := backtest.RunCyclePivotBacktest(ctx, bars, evalStartMS, sellBypassPreset.Params, defaultLotStep, defaultLotMin)
				return metrics, comboRunStats{}, err
			},
		},
		{
			Name:         alphaRunName,
			BaseStrategy: alphaRunName,
			Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
				metrics, err := backtest.RunSpotStrategyBacktestWithExecutionLag(ctx, bars, evalStartMS, alphaParams.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
					return cyclepivotalpha.Step(input, alphaParams)
				}, defaultLotStep, defaultLotMin, comboResearchExecutionLagBars)
				return metrics, comboRunStats{}, err
			},
		},
		{
			Name:         maRunName,
			BaseStrategy: maRunName,
			Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
				metrics, err := backtest.RunSpotStrategyBacktestWithExecutionLag(ctx, bars, evalStartMS, maParams.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
					return cyclepivotma.Step(input, maParams)
				}, defaultLotStep, defaultLotMin, comboResearchExecutionLagBars)
				return metrics, comboRunStats{}, err
			},
		},
		{
			Name:         maCoreSellBypassExitRunName,
			BaseStrategy: maRunName,
			Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
				stats := &comboRunStats{}
				step := newComboResearchStep(comboStepOptions{
					Name:           maCoreSellBypassExitRunName,
					BaseStrategy:   maRunName,
					Spawn:          maParams.SpawnPoint,
					RebalanceBand:  maConfig.RebalanceBand,
					MaxWeightStep:  maConfig.MaxWeightStep,
					SellBypassExit: true,
					LowTurnoverBuy: false,
				}, stats, func(input quant.StrategyInput) quant.StrategyOutput {
					return cyclepivotma.Step(input, maParams)
				})
				metrics, err := backtest.RunSpotStrategyBacktestWithExecutionLag(ctx, bars, evalStartMS, maParams.SpawnPoint, step, defaultLotStep, defaultLotMin, comboResearchExecutionLagBars)
				return metrics, *stats, err
			},
		},
		{
			Name:         maCoreSellBypassLowTurnoverRunName,
			BaseStrategy: maRunName,
			Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
				stats := &comboRunStats{}
				step := newComboResearchStep(comboStepOptions{
					Name:                           maCoreSellBypassLowTurnoverRunName,
					BaseStrategy:                   maRunName,
					Spawn:                          maParams.SpawnPoint,
					RebalanceBand:                  maConfig.RebalanceBand,
					MaxWeightStep:                  maConfig.MaxWeightStep,
					SellBypassExit:                 true,
					LowTurnoverBuy:                 true,
					MinRebalanceDelta:              comboLowTurnoverMinRebalanceDelta,
					StateChangeCooldownBars:        comboLowTurnoverStateCooldownBars,
					SameDirectionTradeCooldownBars: comboLowTurnoverSameTradeCooldown,
				}, stats, func(input quant.StrategyInput) quant.StrategyOutput {
					return cyclepivotma.Step(input, maParams)
				})
				metrics, err := backtest.RunSpotStrategyBacktestWithExecutionLag(ctx, bars, evalStartMS, maParams.SpawnPoint, step, defaultLotStep, defaultLotMin, comboResearchExecutionLagBars)
				return metrics, *stats, err
			},
		},
		{
			Name:         alphaCoreSellBypassExitRunName,
			BaseStrategy: alphaRunName,
			Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
				stats := &comboRunStats{}
				step := newComboResearchStep(comboStepOptions{
					Name:           alphaCoreSellBypassExitRunName,
					BaseStrategy:   alphaRunName,
					Spawn:          alphaParams.SpawnPoint,
					RebalanceBand:  alphaConfig.RebalanceBand,
					MaxWeightStep:  alphaConfig.MaxWeightStep,
					SellBypassExit: true,
					LowTurnoverBuy: false,
				}, stats, func(input quant.StrategyInput) quant.StrategyOutput {
					return cyclepivotalpha.Step(input, alphaParams)
				})
				metrics, err := backtest.RunSpotStrategyBacktestWithExecutionLag(ctx, bars, evalStartMS, alphaParams.SpawnPoint, step, defaultLotStep, defaultLotMin, comboResearchExecutionLagBars)
				return metrics, *stats, err
			},
		},
		{
			Name:         donchianRunName,
			BaseStrategy: donchianRunName,
			Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
				metrics, err := backtest.RunSpotStrategyBacktestWithExecutionLag(ctx, bars, evalStartMS, donchianParams.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
					return donchian.Step(input, donchianParams)
				}, defaultLotStep, defaultLotMin, comboResearchExecutionLagBars)
				return metrics, comboRunStats{}, err
			},
		},
	}
	return specs
}

func evaluateComboRefineResearch(ctx context.Context, options runOptions, window serviceBacktestWindow, client *http.Client, token string) (comboRefineReport, error) {
	bars, dataQuality, err := loadComboResearchBars(ctx, options, window, client, token)
	if err != nil {
		return comboRefineReport{}, err
	}
	specs := comboRefineSpecs(options.ATHMode, options.DrawdownMode)
	evalStartMS := comboEvalStartMS(bars, window.FromMS)
	fullRuns, err := runComboResearchSpecs(ctx, bars, evalStartMS, specs)
	if err != nil {
		return comboRefineReport{}, err
	}
	fullRows, err := buildComboFullRows(ctx, bars, fullRuns, specs)
	if err != nil {
		return comboRefineReport{}, err
	}
	overlayDiagnostics := buildComboOverlayDiagnostics(fullRuns)
	rows := buildComboRefineRows(fullRows, fullRuns, overlayDiagnostics)
	gates := buildComboRefineGateResults(rows)
	conclusion := buildComboRefineConclusion(rows, gates)
	return comboRefineReport{
		DataQuality:           dataQuality,
		Rows:                  rows,
		OverlayDiagnostics:    overlayDiagnostics,
		GateResults:           gates,
		ComboRefineConclusion: conclusion,
		KnownLimits: []string{
			"Research-only refine wrapper; no historical strategy implementation is overwritten.",
			"DefaultConfig remains legacy and is not changed by this report.",
			"Bars are read from the local 8080 OHLC KLine endpoint; volume and external data are not used.",
			"All refine rows run through the t+1 execution path.",
			"Three new variants are manual repair experiments only; a passing result is watchlist, not production default.",
			"No GA search is run; should_enter_ga_search remains false.",
		},
	}, nil
}

func comboRefineSpecs(athMode, drawdownMode string) []comboResearchSpec {
	cyclePivotPresets := map[string]cyclepivot.AblationPreset{}
	for _, preset := range sellBypassCorePresets(athMode, drawdownMode) {
		cyclePivotPresets[preset.Name] = preset
	}
	legacyPreset := cyclePivotPresets[legacyRunName]
	maParams := cyclepivotma.DefaultParams()
	maConfig := cyclepivotma.ClampConfig(maParams.Config)

	maWrapperSpec := func(name string, opts comboStepOptions) comboResearchSpec {
		return comboResearchSpec{
			Name:         name,
			BaseStrategy: maRunName,
			Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
				stats := &comboRunStats{}
				stepOpts := opts
				stepOpts.Name = name
				stepOpts.BaseStrategy = maRunName
				stepOpts.Spawn = maParams.SpawnPoint
				stepOpts.RebalanceBand = maConfig.RebalanceBand
				stepOpts.MaxWeightStep = maConfig.MaxWeightStep
				step := newComboResearchStep(stepOpts, stats, func(input quant.StrategyInput) quant.StrategyOutput {
					return cyclepivotma.Step(input, maParams)
				})
				metrics, err := backtest.RunSpotStrategyBacktestWithExecutionLag(ctx, bars, evalStartMS, maParams.SpawnPoint, step, defaultLotStep, defaultLotMin, comboResearchExecutionLagBars)
				return metrics, *stats, err
			},
		}
	}

	return []comboResearchSpec{
		{
			Name:         legacyRunName,
			BaseStrategy: legacyRunName,
			Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
				metrics, err := backtest.RunCyclePivotBacktest(ctx, bars, evalStartMS, legacyPreset.Params, defaultLotStep, defaultLotMin)
				return metrics, comboRunStats{}, err
			},
		},
		{
			Name:         maRunName,
			BaseStrategy: maRunName,
			Run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, comboRunStats, error) {
				metrics, err := backtest.RunSpotStrategyBacktestWithExecutionLag(ctx, bars, evalStartMS, maParams.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
					return cyclepivotma.Step(input, maParams)
				}, defaultLotStep, defaultLotMin, comboResearchExecutionLagBars)
				return metrics, comboRunStats{}, err
			},
		},
		maWrapperSpec(maCoreSellBypassLowTurnoverRunName, comboStepOptions{
			SellBypassExit:                 true,
			LowTurnoverBuy:                 true,
			BuyFilterMode:                  comboBuyFilterSimple,
			MinRebalanceDelta:              comboLowTurnoverMinRebalanceDelta,
			StateChangeCooldownBars:        comboLowTurnoverStateCooldownBars,
			SameDirectionTradeCooldownBars: comboLowTurnoverSameTradeCooldown,
		}),
		maWrapperSpec(maLowTurnoverRelaxedTrendRunName, comboStepOptions{
			SellBypassExit:               true,
			LowTurnoverBuy:               true,
			BuyFilterMode:                comboBuyFilterRelaxedTrend,
			NormalMinRebalanceDelta:      0.07,
			NormalStateCooldownBars:      7,
			NormalSameTradeCooldownBars:  14,
			StrongTrendMinRebalanceDelta: 0.03,
			StrongTrendStateCooldownBars: 3,
			StrongTrendSameTradeCooldown: 5,
		}),
		maWrapperSpec(maLowTurnoverRebalanceOnlyRunName, comboStepOptions{
			SellBypassExit:          true,
			LowTurnoverBuy:          true,
			BuyFilterMode:           comboBuyFilterRebalanceOnly,
			DirectionalMinDelta:     0.03,
			OrdinaryMinDelta:        0.08,
			DirectionalCooldownBars: 5,
			OrdinaryCooldownBars:    14,
		}),
		maWrapperSpec(maSellBypassDrawdownCapRunName, comboStepOptions{
			SellBypassExit:                 true,
			LowTurnoverBuy:                 true,
			BuyFilterMode:                  comboBuyFilterSimple,
			MinRebalanceDelta:              comboLowTurnoverMinRebalanceDelta,
			StateChangeCooldownBars:        comboLowTurnoverStateCooldownBars,
			SameDirectionTradeCooldownBars: comboLowTurnoverSameTradeCooldown,
			DrawdownCapLight:               true,
			DrawdownCoreFloor:              0.25,
		}),
	}
}

func runComboResearchSpecs(ctx context.Context, bars []quant.Bar, evalStartMS int64, specs []comboResearchSpec) ([]comboRunResult, error) {
	runs := make([]comboRunResult, 0, len(specs))
	for _, spec := range specs {
		metrics, stats, err := spec.Run(ctx, bars, evalStartMS)
		if err != nil {
			return nil, fmt.Errorf("%s: %w", spec.Name, err)
		}
		runs = append(runs, comboRunResult{
			Name:         spec.Name,
			BaseStrategy: spec.BaseStrategy,
			Metrics:      metrics,
			Stats:        stats,
		})
	}
	return runs, nil
}

func buildComboFullRows(ctx context.Context, bars []quant.Bar, fullRuns []comboRunResult, specs []comboResearchSpec) ([]comboMetricsRow, error) {
	recentMetrics := map[string]backtest.Metrics{}
	if startMS, err := parseDate("2024-04-20"); err == nil && startMS < bars[len(bars)-1].OpenTime {
		recentRuns, err := runComboResearchSpecs(ctx, bars, startMS, specs)
		if err != nil {
			return nil, fmt.Errorf("2024-04-20 window: %w", err)
		}
		for _, run := range recentRuns {
			recentMetrics[run.Name] = run.Metrics
		}
	}
	bearMetrics := map[string]backtest.Metrics{}
	if startMS, err := parseDate("2022-01-01"); err == nil {
		endMS, _ := parseEndDate("2022-12-31")
		bearBars := barsThrough(bars, endMS)
		if len(bearBars) > 0 && startMS < bearBars[len(bearBars)-1].OpenTime {
			bearRuns, err := runComboResearchSpecs(ctx, bearBars, startMS, specs)
			if err != nil {
				return nil, fmt.Errorf("2022 bear window: %w", err)
			}
			for _, run := range bearRuns {
				bearMetrics[run.Name] = run.Metrics
			}
		}
	}

	rows := make([]comboMetricsRow, 0, len(fullRuns))
	for _, run := range fullRuns {
		row := comboMetricsRowFromMetrics(run.Name, run.Metrics)
		if recent, ok := recentMetrics[run.Name]; ok {
			row.ROI20240420 = recent.ROI
			row.MAR2024 = recent.MAR
		}
		if bear, ok := bearMetrics[run.Name]; ok {
			row.Bear2022MaxDD = bear.MaxDrawdown
		}
		rows = append(rows, row)
	}
	return rows, nil
}

func comboMetricsRowFromMetrics(name string, metrics backtest.Metrics) comboMetricsRow {
	return comboMetricsRow{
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
		FeeImpact:      metrics.FeeImpact,
		SlippageImpact: metrics.SlippageImpact,
	}
}

func evaluateComboMultiStart(ctx context.Context, bars []quant.Bar, specs []comboResearchSpec) (comboMultiStartReport, error) {
	report := comboMultiStartReport{}
	for _, startDate := range defaultMultiStartDates {
		startMS, err := parseDate(startDate)
		if err != nil {
			return report, fmt.Errorf("parse multi-start %s: %w", startDate, err)
		}
		if !comboStartAvailable(bars, startMS) {
			report.Skipped = append(report.Skipped, skipRecord{StartDate: startDate, Reason: "start date unavailable in KLine table"})
			continue
		}
		runs, err := runComboResearchSpecs(ctx, bars, startMS, specs)
		if err != nil {
			return report, fmt.Errorf("multi-start %s: %w", startDate, err)
		}
		for _, run := range runs {
			report.Rows = append(report.Rows, comboMultiStartRowFromMetrics(startDate, run.Name, run.Metrics))
		}
	}
	report.Summaries = summarizeComboMultiStart(report.Rows)
	return report, nil
}

func comboStartAvailable(bars []quant.Bar, startMS int64) bool {
	if len(bars) == 0 || startMS < bars[0].OpenTime || startMS >= bars[len(bars)-1].OpenTime {
		return false
	}
	idx := sort.Search(len(bars), func(i int) bool { return bars[i].OpenTime >= startMS })
	return idx < len(bars) && bars[idx].OpenTime-startMS <= comboResearchMaxStartGapMillis
}

func comboMultiStartRowFromMetrics(startDate, name string, metrics backtest.Metrics) comboMultiStartRow {
	return comboMultiStartRow{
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
}

func summarizeComboMultiStart(rows []comboMultiStartRow) []comboMultiStartSummary {
	byName := map[string][]comboMultiStartRow{}
	byStartName := map[string]comboMultiStartRow{}
	for _, row := range rows {
		byName[row.Name] = append(byName[row.Name], row)
		byStartName[row.StartDate+"|"+row.Name] = row
	}
	names := make([]string, 0, len(byName))
	for name := range byName {
		names = append(names, name)
	}
	sort.Strings(names)
	out := make([]comboMultiStartSummary, 0, len(names))
	for _, name := range names {
		group := byName[name]
		summary := comboMultiStartSummary{Name: name, EvaluationCount: len(group)}
		var rois, mars []float64
		var sumROI, sumMAR, sumTurnover, sumTrades float64
		var worstMaxDD float64
		var roiRetentionVsMASum, turnoverReductionVsMASum float64
		var comparableMACount int
		for _, row := range group {
			rois = append(rois, row.ROI)
			mars = append(mars, row.MAR)
			sumROI += row.ROI
			sumMAR += row.MAR
			sumTurnover += row.Turnover
			sumTrades += float64(row.Trades)
			if row.MaxDD > worstMaxDD {
				worstMaxDD = row.MaxDD
			}
			if row.ROI > 0 {
				summary.PositiveROICount++
			}
			if legacy, ok := byStartName[row.StartDate+"|"+legacyRunName]; ok {
				if row.MAR > legacy.MAR {
					summary.MARAboveLegacyCount++
				}
				if row.MaxDD < legacy.MaxDD {
					summary.MaxDDBelowLegacyCount++
				}
			}
			if ma, ok := byStartName[row.StartDate+"|"+maRunName]; ok {
				roiRetentionVsMASum += safeRatio(row.ROI, ma.ROI)
				turnoverReductionVsMASum += safeRatio(ma.Turnover-row.Turnover, math.Max(ma.Turnover, 1e-9))
				comparableMACount++
			}
			if row.StartDate == "2024-04-20" {
				summary.ROI20240420 = row.ROI
				summary.MAR2024 = row.MAR
			}
		}
		if len(group) > 0 {
			summary.MeanROI = sumROI / float64(len(group))
			summary.MeanMAR = sumMAR / float64(len(group))
			summary.MeanTurnover = sumTurnover / float64(len(group))
			summary.MeanTrades = sumTrades / float64(len(group))
			summary.MedianROI = median(rois)
			summary.MedianMAR = median(mars)
			summary.WorstMaxDD = worstMaxDD
		}
		if comparableMACount > 0 {
			summary.ROIRetentionVsMA = roiRetentionVsMASum / float64(comparableMACount)
			summary.TurnoverReductionVsMA = turnoverReductionVsMASum / float64(comparableMACount)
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

func buildComboOverlayDiagnostics(runs []comboRunResult) map[string]comboOverlayDiagnostics {
	byName := map[string]comboRunResult{}
	for _, run := range runs {
		byName[run.Name] = run
	}
	out := map[string]comboOverlayDiagnostics{}
	for _, run := range runs {
		if !isComboResearchRun(run.Name) {
			continue
		}
		base, ok := byName[run.BaseStrategy]
		if !ok {
			continue
		}
		out[run.Name] = comboOverlayDiagnosticsFromMetrics(base.Metrics, run.Metrics, run.BaseStrategy, run.Stats)
	}
	return out
}

func comboOverlayDiagnosticsFromMetrics(base, candidate backtest.Metrics, baseName string, stats comboRunStats) comboOverlayDiagnostics {
	out := comboOverlayDiagnostics{
		BaseStrategy:                   baseName,
		PNLDeltaVsBase:                 candidate.FinalEquity - base.FinalEquity,
		PNLDeltaByState:                map[string]float64{"all": candidate.FinalEquity - base.FinalEquity},
		TurnoverDeltaVsBase:            candidate.Turnover - base.Turnover,
		TradesDeltaVsBase:              candidate.Trades - base.Trades,
		AvoidedDrawdownVsBase:          base.MaxDrawdown - candidate.MaxDrawdown,
		MissedRallyVsBase:              approximateMissedRallyVsBase(base, candidate),
		SellBypassTriggerCount:         stats.SellBypassTriggerCount,
		CooldownBypassedSellCount:      stats.CooldownBypassedSellCount,
		BuyFilteredCount:               stats.BuyFilteredCount,
		OrdinaryRebalanceFilteredCount: stats.OrdinaryRebalanceFilteredCount,
		DirectionalBuyAllowedCount:     stats.DirectionalBuyAllowedCount,
		DrawdownCapTriggerCount:        stats.DrawdownCapTriggerCount,
	}
	n := len(base.PositionCurve)
	if len(candidate.PositionCurve) < n {
		n = len(candidate.PositionCurve)
	}
	if n == 0 {
		return out
	}
	for i := 0; i < n; i++ {
		delta := candidate.PositionCurve[i] - base.PositionCurve[i]
		out.AvgPositionDeltaVsBase += delta
		if delta < -1e-9 {
			out.DaysBelowBasePosition++
			if -delta > out.MaxPositionReductionVsBase {
				out.MaxPositionReductionVsBase = -delta
			}
		}
		if delta > 1e-9 {
			out.DaysAboveBasePosition++
		}
	}
	out.AvgPositionDeltaVsBase /= float64(n)
	return out
}

func approximateMissedRallyVsBase(base, candidate backtest.Metrics) float64 {
	n := len(base.BTCPriceCurve)
	if len(candidate.BTCPriceCurve) < n {
		n = len(candidate.BTCPriceCurve)
	}
	if len(base.PositionCurve) < n {
		n = len(base.PositionCurve)
	}
	if len(candidate.PositionCurve) < n {
		n = len(candidate.PositionCurve)
	}
	if n < 2 {
		return 0
	}
	missed := 0.0
	for i := 1; i < n; i++ {
		prev := base.BTCPriceCurve[i-1]
		if prev <= 0 {
			continue
		}
		ret := base.BTCPriceCurve[i]/prev - 1
		if ret <= 0 {
			continue
		}
		exposureGap := base.PositionCurve[i-1] - candidate.PositionCurve[i-1]
		if exposureGap > 0 {
			missed += ret * exposureGap
		}
	}
	return missed
}

func buildComboGateResults(rows []comboMetricsRow, summaries []comboMultiStartSummary) []comboGateResult {
	ma, hasMA := comboRowByName(rows, maRunName)
	summaryByName := map[string]comboMultiStartSummary{}
	for _, summary := range summaries {
		summaryByName[summary.Name] = summary
	}
	out := make([]comboGateResult, 0, len(rows))
	for _, row := range rows {
		summary := summaryByName[row.Name]
		result := comboGateResult{Name: row.Name}
		addGate := func(name string, passed bool) {
			if passed {
				result.PassedGates = append(result.PassedGates, name)
				return
			}
			result.FailedGates = append(result.FailedGates, name)
		}
		addGate("ROI >= 311", row.ROI >= 311)
		addGate("MAR >= 1.25", row.MAR >= 1.25)
		addGate("MaxDD <= 0.48", row.MaxDD <= 0.48)
		addGate("Turnover <= 5000", row.Turnover <= 5000)
		addGate("positive ROI 8/8", summary.PositiveROICount >= 8)
		addGate("2024-04-20 ROI >= 0.12", row.ROI20240420 >= 0.12)
		addGate("2024 MAR >= 0.24", row.MAR2024 >= 0.24)
		addGate("2022 bear MaxDD <= 0.25", row.Bear2022MaxDD > 0 && row.Bear2022MaxDD <= 0.25)
		if hasMA {
			addGate("ROI >= 70% of cyclepivot-ma ROI", row.ROI >= 0.70*ma.ROI)
			addGate("Turnover <= 60% of cyclepivot-ma Turnover", row.Turnover <= 0.60*ma.Turnover)
		} else {
			addGate("ROI >= 70% of cyclepivot-ma ROI", false)
			addGate("Turnover <= 60% of cyclepivot-ma Turnover", false)
		}
		result.TotalPassCount = len(result.PassedGates)
		switch {
		case len(result.FailedGates) == 0:
			result.Verdict = "watchlist"
		case result.TotalPassCount >= 6:
			result.Verdict = "research"
		default:
			result.Verdict = "reject"
		}
		out = append(out, result)
	}
	return out
}

func buildComboRefineRows(rows []comboMetricsRow, runs []comboRunResult, diagnostics map[string]comboOverlayDiagnostics) []comboRefineRow {
	runByName := map[string]comboRunResult{}
	for _, run := range runs {
		runByName[run.Name] = run
	}
	ma, hasMA := comboRowByName(rows, maRunName)
	out := make([]comboRefineRow, 0, len(rows))
	for _, row := range rows {
		run := runByName[row.Name]
		diag := diagnostics[row.Name]
		refine := comboRefineRow{
			Name:                           row.Name,
			ROI:                            row.ROI,
			CAGR:                           row.CAGR,
			MaxDD:                          row.MaxDD,
			MAR:                            row.MAR,
			Sharpe:                         row.Sharpe,
			Sortino:                        row.Sortino,
			Turnover:                       row.Turnover,
			Trades:                         row.Trades,
			ROI20240420:                    row.ROI20240420,
			MAR2024:                        row.MAR2024,
			Bear2022MaxDD:                  row.Bear2022MaxDD,
			MaxMissedRally:                 row.MaxMissedRally,
			BuyFilteredCount:               run.Stats.BuyFilteredCount,
			OrdinaryRebalanceFilteredCount: run.Stats.OrdinaryRebalanceFilteredCount,
			DirectionalBuyAllowedCount:     run.Stats.DirectionalBuyAllowedCount,
			SellBypassTriggerCount:         run.Stats.SellBypassTriggerCount,
			MissedRallyVsBase:              diag.MissedRallyVsBase,
			AvoidedDrawdownVsBase:          diag.AvoidedDrawdownVsBase,
		}
		if hasMA {
			refine.ROIRetentionVsMA = safeRatio(row.ROI, ma.ROI)
		}
		out = append(out, refine)
	}
	return out
}

func buildComboRefineGateResults(rows []comboRefineRow) []comboRefineGateResult {
	legacy, hasLegacy := comboRefineRowByName(rows, legacyRunName)
	ma, hasMA := comboRefineRowByName(rows, maRunName)
	out := []comboRefineGateResult{}
	for _, row := range rows {
		if !isComboRefineCandidate(row.Name) {
			continue
		}
		result := comboRefineGateResult{Name: row.Name}
		addRequired := func(name string, passed bool) {
			if passed {
				result.PassedRequired = append(result.PassedRequired, name)
				return
			}
			result.FailedRequired = append(result.FailedRequired, name)
		}
		addIdeal := func(name string, passed bool) {
			if passed {
				result.PassedIdeal = append(result.PassedIdeal, name)
				return
			}
			result.FailedIdeal = append(result.FailedIdeal, name)
		}
		addRequired("ROI >= 311", row.ROI >= 311)
		addRequired("MAR >= 1.25", row.MAR >= 1.25)
		addRequired("MaxDD <= 0.48", row.MaxDD <= 0.48)
		addRequired("Turnover <= 6500", row.Turnover <= 6500)
		addRequired("2024-04-20 ROI >= 0.12", row.ROI20240420 >= 0.12)
		addRequired("2024 MAR >= 0.24", row.MAR2024 >= 0.24)
		addRequired("2022 bear MaxDD <= 0.25", row.Bear2022MaxDD > 0 && row.Bear2022MaxDD <= 0.25)
		addIdeal("Turnover <= 5500", row.Turnover <= 5500)
		if hasMA {
			addIdeal("ROI retention vs cyclepivot-ma >= 0.80", row.ROI >= 0.80*ma.ROI)
			addIdeal("MAR >= cyclepivot-ma", row.MAR >= ma.MAR)
		} else {
			addIdeal("ROI retention vs cyclepivot-ma >= 0.80", false)
			addIdeal("MAR >= cyclepivot-ma", false)
		}
		if hasLegacy {
			addIdeal("MaxDD <= cyclepivot_legacy", row.MaxDD <= legacy.MaxDD)
		} else {
			addIdeal("MaxDD <= cyclepivot_legacy", false)
		}
		result.RequiredPassCount = len(result.PassedRequired)
		result.IdealPassCount = len(result.PassedIdeal)
		switch {
		case len(result.FailedRequired) == 0:
			result.Verdict = "watchlist"
		case result.RequiredPassCount >= 5:
			result.Verdict = "research"
		default:
			result.Verdict = "reject"
		}
		out = append(out, result)
	}
	return out
}

func buildComboRefineConclusion(rows []comboRefineRow, gates []comboRefineGateResult) comboRefineConclusion {
	out := comboRefineConclusion{
		BestByROI:            bestComboRefineMetricBy(rows, func(a, b comboRefineRow) bool { return a.ROI > b.ROI }),
		BestByMAR:            bestComboRefineMetricBy(rows, func(a, b comboRefineRow) bool { return a.MAR > b.MAR }),
		BestByMaxDD:          bestComboRefineMetricBy(rows, func(a, b comboRefineRow) bool { return a.MaxDD < b.MaxDD }),
		BestByTurnover:       bestComboRefineMetricBy(rows, func(a, b comboRefineRow) bool { return a.Turnover < b.Turnover }),
		MostPromisingVariant: "none",
		PassedRequiredGates:  []string{},
		KeepDefaultLegacy:    true,
		ShouldEnterGASearch:  false,
		Reason:               "no refine variant passed the required gate set; keep default legacy and do not enter GA",
		NextParameterFocus: []string{
			"strong_trend_buy_min_delta",
			"directional_vs_ordinary_rebalance_bucket",
			"drawdown_cap_thresholds_35_45_55",
			"turnover_vs_2024_MAR_tradeoff",
		},
	}
	rowByName := map[string]comboRefineRow{}
	for _, row := range rows {
		rowByName[row.Name] = row
	}
	bestScore := math.Inf(-1)
	var bestGate comboRefineGateResult
	for _, gate := range gates {
		row := rowByName[gate.Name]
		if len(gate.FailedRequired) == 0 {
			out.PassedRequiredGates = append(out.PassedRequiredGates, gate.Name)
		}
		score := comboRefineCandidateScore(row, gate)
		if score > bestScore {
			bestScore = score
			bestGate = gate
			out.MostPromisingVariant = gate.Name
		}
	}
	if out.MostPromisingVariant != "none" {
		row := rowByName[out.MostPromisingVariant]
		out.ShouldContinueRefine = bestGate.Verdict != "reject" || bestGate.RequiredPassCount >= 5
		out.Reason = fmt.Sprintf("%s passed required=%d/%d ideal=%d/%d verdict=%s ROI=%.6f MAR=%.6f MaxDD=%.6f Turnover=%.6f; keep default legacy and do not enter GA",
			out.MostPromisingVariant,
			bestGate.RequiredPassCount,
			bestGate.RequiredPassCount+len(bestGate.FailedRequired),
			bestGate.IdealPassCount,
			bestGate.IdealPassCount+len(bestGate.FailedIdeal),
			bestGate.Verdict,
			row.ROI,
			row.MAR,
			row.MaxDD,
			row.Turnover,
		)
	}
	return out
}

func comboRefineCandidateScore(row comboRefineRow, gate comboRefineGateResult) float64 {
	penalty := 0.0
	if row.ROI < 311 {
		penalty += (311 - row.ROI) * 2
	}
	if row.MAR < 1.25 {
		penalty += (1.25 - row.MAR) * 100
	}
	if row.MaxDD > 0.48 {
		penalty += (row.MaxDD - 0.48) * 100
	}
	if row.Turnover > 6500 {
		penalty += (row.Turnover - 6500) / 10
	}
	if row.ROI20240420 < 0.12 {
		penalty += (0.12 - row.ROI20240420) * 100
	}
	if row.MAR2024 < 0.24 {
		penalty += (0.24 - row.MAR2024) * 100
	}
	if row.Bear2022MaxDD <= 0 || row.Bear2022MaxDD > 0.25 {
		penalty += math.Max(row.Bear2022MaxDD-0.25, 0) * 100
	}
	return float64(gate.RequiredPassCount)*1000 +
		float64(gate.IdealPassCount)*100 +
		row.ROIRetentionVsMA*50 +
		row.MAR*20 +
		row.ROI/10 -
		penalty
}

func buildComboResearchConclusion(rows []comboMetricsRow, gates []comboGateResult) comboResearchConclusion {
	out := comboResearchConclusion{
		BestByROI:           bestComboMetricBy(rows, func(a, b comboMetricsRow) bool { return a.ROI > b.ROI }),
		BestByMAR:           bestComboMetricBy(rows, func(a, b comboMetricsRow) bool { return a.MAR > b.MAR }),
		BestByMaxDD:         bestComboMetricBy(rows, func(a, b comboMetricsRow) bool { return a.MaxDD < b.MaxDD }),
		BestByTurnover:      bestComboMetricBy(rows, func(a, b comboMetricsRow) bool { return a.Turnover < b.Turnover }),
		BestRecent2024:      bestComboMetricBy(rows, func(a, b comboMetricsRow) bool { return a.MAR2024 > b.MAR2024 }),
		MostPromisingCombo:  "none",
		KeepDefaultLegacy:   true,
		ShouldEnterGASearch: false,
		Reason:              "no combo passed enough gates; keep default legacy and continue manual research only if diagnostics justify it",
		NextParameterFocus: []string{
			"min_rebalance_delta",
			"same_direction_trade_cooldown_bars",
			"sell_bypass_exit_scope",
			"state_change_cooldown_bars",
		},
	}
	gateByName := map[string]comboGateResult{}
	for _, gate := range gates {
		gateByName[gate.Name] = gate
	}
	bestScore := math.Inf(-1)
	for _, row := range rows {
		if !isComboResearchRun(row.Name) {
			continue
		}
		gate := gateByName[row.Name]
		score := float64(gate.TotalPassCount)*100 + row.MAR + safeRatio(row.ROI, 1000) - row.MaxDD
		if score > bestScore {
			bestScore = score
			out.MostPromisingCombo = row.Name
			out.ShouldContinueComboResearch = gate.Verdict == "watchlist" || gate.Verdict == "research"
			out.Reason = fmt.Sprintf("%s passed %d/%d gates with verdict=%s; keep default legacy and do not enter GA",
				row.Name, gate.TotalPassCount, len(gate.PassedGates)+len(gate.FailedGates), gate.Verdict)
		}
	}
	return out
}

func bestComboMetricBy(rows []comboMetricsRow, better func(comboMetricsRow, comboMetricsRow) bool) string {
	if len(rows) == 0 {
		return ""
	}
	best := rows[0]
	for _, row := range rows[1:] {
		if better(row, best) {
			best = row
		}
	}
	return best.Name
}

func bestComboRefineMetricBy(rows []comboRefineRow, better func(comboRefineRow, comboRefineRow) bool) string {
	if len(rows) == 0 {
		return ""
	}
	best := rows[0]
	for _, row := range rows[1:] {
		if better(row, best) {
			best = row
		}
	}
	return best.Name
}

func comboRowByName(rows []comboMetricsRow, name string) (comboMetricsRow, bool) {
	for _, row := range rows {
		if row.Name == name {
			return row, true
		}
	}
	return comboMetricsRow{}, false
}

func comboRefineRowByName(rows []comboRefineRow, name string) (comboRefineRow, bool) {
	for _, row := range rows {
		if row.Name == name {
			return row, true
		}
	}
	return comboRefineRow{}, false
}

func isComboRefineCandidate(name string) bool {
	switch name {
	case maLowTurnoverRelaxedTrendRunName, maLowTurnoverRebalanceOnlyRunName, maSellBypassDrawdownCapRunName:
		return true
	default:
		return false
	}
}

func isComboResearchRun(name string) bool {
	switch name {
	case maCoreSellBypassExitRunName,
		maCoreSellBypassLowTurnoverRunName,
		maLowTurnoverRelaxedTrendRunName,
		maLowTurnoverRebalanceOnlyRunName,
		maSellBypassDrawdownCapRunName,
		alphaCoreSellBypassExitRunName:
		return true
	default:
		return false
	}
}

func newComboResearchStep(opts comboStepOptions, stats *comboRunStats, baseStep func(quant.StrategyInput) quant.StrategyOutput) func(quant.StrategyInput) quant.StrategyOutput {
	return func(input quant.StrategyInput) quant.StrategyOutput {
		base := baseStep(input)
		return applyComboOrderPolicy(input, base, opts, stats)
	}
}

func applyComboOrderPolicy(input quant.StrategyInput, base quant.StrategyOutput, opts comboStepOptions, stats *comboRunStats) quant.StrategyOutput {
	out := base
	diagnostics := cloneAnyMap(base.Diagnostics)
	nextState := cloneAnyMap(base.RuntimeStateNext)
	targetWeight, ok := floatFromAny(diagnostics["target_weight"])
	if !ok {
		targetWeight, ok = floatFromAny(diagnostics["target_position"])
	}
	if !ok {
		out.Diagnostics = diagnostics
		out.RuntimeStateNext = nextState
		return out
	}
	baseTargetWeight := targetWeight
	price := comboCurrentPrice(input)
	totalEquity := input.Portfolio.USDTBalance + input.Portfolio.FloatBTC*price
	currentWeight, ok := floatFromAny(diagnostics["current_weight"])
	if !ok && totalEquity > 0 {
		currentWeight = quant.ClipFloat64((input.Portfolio.FloatBTC*price)/totalEquity, 0, 1)
	}
	if totalEquity <= 0 || price <= 0 {
		out.Diagnostics = diagnostics
		out.RuntimeStateNext = nextState
		return out
	}
	drawdownCapTriggered := false
	drawdownCapWeight := 0.0
	drawdownFromATH := 0.0
	targetWeight, drawdownCapTriggered, drawdownCapWeight, drawdownFromATH = comboApplyDrawdownCapLight(input, targetWeight, opts)
	deltaWeight := targetWeight - currentWeight
	orders := append([]quant.TradeIntent(nil), base.Orders...)
	orderUSD := deltaWeight * totalEquity
	actualOrderUSD := floatFromAnyDefault(diagnostics["actual_order_usd"], 0)
	sellBypassTriggered := false
	cooldownBypassedSell := false
	buyFiltered := false
	ordinaryFiltered := false
	directionalBuyAllowed := false
	strongTrendBuyRelaxed := false

	if opts.SellBypassExit && deltaWeight < -1e-9 {
		orders, orderUSD, actualOrderUSD = comboBuildOrders(input.Portfolio, price, totalEquity, currentWeight, targetWeight, opts, comboSellBypassReason(opts))
		sellBypassTriggered = len(orders) > 0
		cooldownBypassedSell = !hasOrderAction(base.Orders, "SELL") && len(orders) > 0
		if stats != nil && sellBypassTriggered {
			stats.SellBypassTriggerCount++
			if cooldownBypassedSell {
				stats.CooldownBypassedSellCount++
			}
		}
	} else if opts.LowTurnoverBuy && deltaWeight > 1e-9 && hasOrderAction(base.Orders, "BUY") {
		decision := comboBuyFilterDecision(input, diagnostics, currentWeight, targetWeight, opts, nextState)
		strongTrendBuyRelaxed = decision.StrongTrendRelaxed
		directionalBuyAllowed = decision.DirectionalBuyAllowed
		if decision.Filter {
			orders = nil
			actualOrderUSD = 0
			buyFiltered = true
			ordinaryFiltered = decision.OrdinaryFiltered
			if stats != nil {
				stats.BuyFilteredCount++
				if ordinaryFiltered {
					stats.OrdinaryRebalanceFilteredCount++
				}
			}
		} else if stats != nil && directionalBuyAllowed {
			stats.DirectionalBuyAllowedCount++
		}
	}
	if stats != nil && drawdownCapTriggered {
		stats.DrawdownCapTriggerCount++
	}
	if drawdownCapTriggered && len(orders) > 0 {
		for i := range orders {
			if orders[i].Metadata == nil {
				orders[i].Metadata = map[string]any{}
			}
			orders[i].Metadata["drawdown_cap_light_triggered"] = true
		}
	}

	updateComboRuntimeState(input, orders, diagnostics, nextState)
	diagnostics["base_strategy"] = opts.BaseStrategy
	diagnostics["combo_strategy"] = opts.Name
	diagnostics["base_target_weight"] = baseTargetWeight
	diagnostics["target_weight"] = targetWeight
	diagnostics["current_weight"] = currentWeight
	diagnostics["order_usd"] = quant.RoundToUSDT(orderUSD)
	diagnostics["actual_order_usd"] = quant.RoundToUSDT(actualOrderUSD)
	diagnostics["sell_bypass_triggered"] = sellBypassTriggered
	diagnostics["cooldown_bypassed_sell"] = cooldownBypassedSell
	diagnostics["buy_filtered"] = buyFiltered
	diagnostics["ordinary_rebalance_filtered"] = ordinaryFiltered
	diagnostics["directional_buy_allowed"] = directionalBuyAllowed
	diagnostics["strong_trend_buy_relaxed"] = strongTrendBuyRelaxed
	diagnostics["drawdown_cap_light_triggered"] = drawdownCapTriggered
	diagnostics["drawdown_cap_weight"] = drawdownCapWeight
	diagnostics["drawdown_from_ath"] = drawdownFromATH
	diagnostics["execution_lag_bars"] = comboResearchExecutionLagBars
	diagnostics["signal_timestamp_ms"] = input.NowMS

	out.Orders = orders
	out.Diagnostics = diagnostics
	out.RuntimeStateNext = nextState
	return out
}

type comboBuyFilterResult struct {
	Filter                bool
	OrdinaryFiltered      bool
	DirectionalBuyAllowed bool
	StrongTrendRelaxed    bool
}

type comboBuyFilterParams struct {
	MinDelta       float64
	StateCooldown  int
	TradeCooldown  int
	OrdinaryFilter bool
}

func comboBuyFilterDecision(input quant.StrategyInput, diagnostics map[string]any, currentWeight, targetWeight float64, opts comboStepOptions, nextState map[string]any) comboBuyFilterResult {
	mode := opts.BuyFilterMode
	if mode == "" {
		mode = comboBuyFilterSimple
	}
	switch mode {
	case comboBuyFilterRelaxedTrend:
		params := comboBuyFilterParams{
			MinDelta:       firstPositive(opts.NormalMinRebalanceDelta, opts.MinRebalanceDelta),
			StateCooldown:  firstPositiveInt(opts.NormalStateCooldownBars, opts.StateChangeCooldownBars),
			TradeCooldown:  firstPositiveInt(opts.NormalSameTradeCooldownBars, opts.SameDirectionTradeCooldownBars),
			OrdinaryFilter: true,
		}
		strongTrend := comboStrongTrend(input.Closes)
		if strongTrend {
			params.MinDelta = firstPositive(opts.StrongTrendMinRebalanceDelta, params.MinDelta)
			params.StateCooldown = firstPositiveInt(opts.StrongTrendStateCooldownBars, params.StateCooldown)
			params.TradeCooldown = firstPositiveInt(opts.StrongTrendSameTradeCooldown, params.TradeCooldown)
		}
		filter := comboShouldFilterBuyWithParams(input, diagnostics, currentWeight, targetWeight, params, nextState)
		return comboBuyFilterResult{Filter: filter, OrdinaryFiltered: filter, StrongTrendRelaxed: strongTrend}
	case comboBuyFilterRebalanceOnly:
		directional := comboDirectionalBuy(currentWeight, targetWeight)
		params := comboBuyFilterParams{}
		if directional {
			params.MinDelta = firstPositive(opts.DirectionalMinDelta, opts.MinRebalanceDelta)
			params.StateCooldown = firstPositiveInt(opts.DirectionalCooldownBars, opts.StateChangeCooldownBars)
			params.TradeCooldown = firstPositiveInt(opts.DirectionalCooldownBars, opts.SameDirectionTradeCooldownBars)
		} else {
			params.MinDelta = firstPositive(opts.OrdinaryMinDelta, opts.MinRebalanceDelta)
			params.StateCooldown = firstPositiveInt(opts.OrdinaryCooldownBars, opts.StateChangeCooldownBars)
			params.TradeCooldown = firstPositiveInt(opts.OrdinaryCooldownBars, opts.SameDirectionTradeCooldownBars)
			params.OrdinaryFilter = true
		}
		filter := comboShouldFilterBuyWithParams(input, diagnostics, currentWeight, targetWeight, params, nextState)
		return comboBuyFilterResult{
			Filter:                filter,
			OrdinaryFiltered:      !directional && filter,
			DirectionalBuyAllowed: directional && !filter,
		}
	default:
		params := comboBuyFilterParams{
			MinDelta:       opts.MinRebalanceDelta,
			StateCooldown:  opts.StateChangeCooldownBars,
			TradeCooldown:  opts.SameDirectionTradeCooldownBars,
			OrdinaryFilter: true,
		}
		filter := comboShouldFilterBuyWithParams(input, diagnostics, currentWeight, targetWeight, params, nextState)
		return comboBuyFilterResult{Filter: filter, OrdinaryFiltered: filter}
	}
}

func comboShouldFilterBuyWithParams(input quant.StrategyInput, diagnostics map[string]any, currentWeight, targetWeight float64, params comboBuyFilterParams, nextState map[string]any) bool {
	delta := targetWeight - currentWeight
	if params.MinDelta > 0 && math.Abs(delta) < params.MinDelta {
		return true
	}
	stateKey := comboStateKey(diagnostics)
	lastState, _ := stringFromAny(input.RuntimeState[comboRuntimeLastStateKey])
	lastStateChangeMS, _ := int64FromAny(input.RuntimeState[comboRuntimeLastStateChangeMSKey])
	if stateKey != "" && stateKey != lastState {
		nextState[comboRuntimeLastStateKey] = stateKey
		if lastState != "" {
			lastStateChangeMS = input.NowMS
			nextState[comboRuntimeLastStateChangeMSKey] = lastStateChangeMS
		}
	}
	if params.StateCooldown > 0 && lastStateChangeMS > 0 && comboBarsElapsed(lastStateChangeMS, input.NowMS) < params.StateCooldown {
		return true
	}
	lastDirection, _ := stringFromAny(input.RuntimeState[comboRuntimeLastTradeDirectionKey])
	lastTradeMS, _ := int64FromAny(input.RuntimeState[comboRuntimeLastTradeMSKey])
	if params.TradeCooldown > 0 && lastDirection == "buy" && lastTradeMS > 0 && comboBarsElapsed(lastTradeMS, input.NowMS) < params.TradeCooldown {
		return true
	}
	return false
}

func updateComboRuntimeState(input quant.StrategyInput, orders []quant.TradeIntent, diagnostics map[string]any, nextState map[string]any) {
	stateKey := comboStateKey(diagnostics)
	lastState, _ := stringFromAny(input.RuntimeState[comboRuntimeLastStateKey])
	if stateKey != "" {
		nextState[comboRuntimeLastStateKey] = stateKey
		if lastState != "" && stateKey != lastState {
			nextState[comboRuntimeLastStateChangeMSKey] = input.NowMS
		} else if value, ok := input.RuntimeState[comboRuntimeLastStateChangeMSKey]; ok {
			nextState[comboRuntimeLastStateChangeMSKey] = value
		}
	}
	for _, order := range orders {
		switch strings.ToUpper(order.Action) {
		case "BUY":
			nextState[comboRuntimeLastTradeDirectionKey] = "buy"
			nextState[comboRuntimeLastTradeMSKey] = input.NowMS
			return
		case "SELL":
			nextState[comboRuntimeLastTradeDirectionKey] = "sell"
			nextState[comboRuntimeLastTradeMSKey] = input.NowMS
			return
		}
	}
	if value, ok := input.RuntimeState[comboRuntimeLastTradeDirectionKey]; ok {
		nextState[comboRuntimeLastTradeDirectionKey] = value
	}
	if value, ok := input.RuntimeState[comboRuntimeLastTradeMSKey]; ok {
		nextState[comboRuntimeLastTradeMSKey] = value
	}
}

func comboBuildOrders(portfolio quant.PortfolioSnapshot, price, totalEquity, currentWeight, targetWeight float64, opts comboStepOptions, reason string) ([]quant.TradeIntent, float64, float64) {
	minOrder := opts.Spawn.Risk.MinOrderUSDT
	if minOrder <= 0 {
		minOrder = quant.DefaultMinOrderUSDT
	}
	deltaWeight := targetWeight - currentWeight
	orderUSD := deltaWeight * totalEquity
	actualOrderUSD := 0.0
	if math.Abs(deltaWeight) < 1e-12 {
		return nil, orderUSD, actualOrderUSD
	}
	switch {
	case orderUSD > 0:
		stepOrderUSD := math.Min(orderUSD, opts.MaxWeightStep*totalEquity)
		buyUSDT := math.Min(stepOrderUSD, portfolio.USDTBalance)
		buyUSDT = quant.RoundToUSDT(buyUSDT)
		if buyUSDT < minOrder {
			return nil, orderUSD, actualOrderUSD
		}
		actualOrderUSD = buyUSDT
		return []quant.TradeIntent{{
			Engine:     "MICRO",
			Action:     "BUY",
			LotType:    quant.SpotLotTypeFloating,
			AmountUSDT: buyUSDT,
			Reason:     reason,
			Metadata:   map[string]any{"combo_strategy": opts.Name, "base_strategy": opts.BaseStrategy},
		}}, orderUSD, actualOrderUSD
	case orderUSD < 0:
		stepOrderUSD := math.Max(orderUSD, -opts.MaxWeightStep*totalEquity)
		desiredSellBTC := math.Abs(stepOrderUSD) / price
		sellQty := math.Min(desiredSellBTC, portfolio.FloatBTC)
		if defaultLotStep > 0 {
			sellQty = math.Floor(sellQty/defaultLotStep) * defaultLotStep
		}
		if sellQty <= 0 || sellQty < defaultLotMin || sellQty*price < minOrder {
			return nil, orderUSD, actualOrderUSD
		}
		actualOrderUSD = -(sellQty * price)
		return []quant.TradeIntent{{
			Engine:   "MICRO",
			Action:   "SELL",
			LotType:  quant.SpotLotTypeFloating,
			QtyAsset: sellQty,
			Reason:   reason,
			Metadata: map[string]any{"combo_strategy": opts.Name, "base_strategy": opts.BaseStrategy},
		}}, orderUSD, actualOrderUSD
	default:
		return nil, orderUSD, actualOrderUSD
	}
}

func comboSellBypassReason(opts comboStepOptions) string {
	return strings.ReplaceAll(opts.Name, "-", "_") + "_sell_bypass_exit"
}

func comboCurrentPrice(input quant.StrategyInput) float64 {
	if len(input.Closes) > 0 {
		return input.Closes[len(input.Closes)-1]
	}
	if len(input.PriceBars) > 0 {
		return input.PriceBars[len(input.PriceBars)-1].Close
	}
	return 0
}

func comboApplyDrawdownCapLight(input quant.StrategyInput, targetWeight float64, opts comboStepOptions) (float64, bool, float64, float64) {
	if !opts.DrawdownCapLight {
		return targetWeight, false, 0, 0
	}
	drawdown := comboDrawdownFromCloseATH(input.Closes)
	capWeight := 1.0
	switch {
	case drawdown >= 0.55:
		capWeight = 0.35
	case drawdown >= 0.45:
		capWeight = 0.50
	case drawdown >= 0.35:
		capWeight = 0.65
	default:
		return targetWeight, false, capWeight, drawdown
	}
	if targetWeight <= capWeight+1e-9 {
		return targetWeight, false, capWeight, drawdown
	}
	cappedTarget := capWeight
	if opts.DrawdownCoreFloor > 0 && cappedTarget < opts.DrawdownCoreFloor {
		cappedTarget = opts.DrawdownCoreFloor
	}
	if cappedTarget >= targetWeight {
		return targetWeight, false, capWeight, drawdown
	}
	return cappedTarget, true, cappedTarget, drawdown
}

func comboDrawdownFromCloseATH(closes []float64) float64 {
	if len(closes) == 0 {
		return 0
	}
	ath := 0.0
	for _, close := range closes {
		if close > ath {
			ath = close
		}
	}
	current := closes[len(closes)-1]
	if ath <= 0 || current <= 0 || current >= ath {
		return 0
	}
	return 1 - current/ath
}

func comboStrongTrend(closes []float64) bool {
	if len(closes) < 201 {
		return false
	}
	price := closes[len(closes)-1]
	ma20w := comboSMA(closes, 140)
	prev20w := comboSMA(closes[:len(closes)-1], 140)
	ma200d := comboSMA(closes, 200)
	momentumBase := closes[len(closes)-91]
	return price > 0 &&
		ma20w > 0 &&
		prev20w > 0 &&
		ma200d > 0 &&
		momentumBase > 0 &&
		price > ma20w &&
		price > ma200d &&
		ma20w > prev20w &&
		price > momentumBase
}

func comboSMA(values []float64, n int) float64 {
	if n <= 0 || len(values) < n {
		return 0
	}
	start := len(values) - n
	sum := 0.0
	for _, value := range values[start:] {
		sum += value
	}
	return sum / float64(n)
}

func comboDirectionalBuy(currentWeight, targetWeight float64) bool {
	if targetWeight <= currentWeight+1e-9 {
		return false
	}
	return comboPositionBucket(targetWeight) > comboPositionBucket(currentWeight)
}

func comboPositionBucket(weight float64) int {
	weight = quant.ClipFloat64(weight, 0, 1)
	return int(math.Floor((weight + 1e-9) / 0.25))
}

func firstPositive(values ...float64) float64 {
	for _, value := range values {
		if value > 0 {
			return value
		}
	}
	return 0
}

func firstPositiveInt(values ...int) int {
	for _, value := range values {
		if value > 0 {
			return value
		}
	}
	return 0
}

func comboStateKey(diagnostics map[string]any) string {
	if value, ok := stringFromAny(diagnostics["cycle_phase"]); ok && value != "" {
		return value
	}
	if value, ok := stringFromAny(diagnostics["action"]); ok && value != "" {
		return value
	}
	if value, ok := stringFromAny(diagnostics["position_state"]); ok && value != "" {
		return value
	}
	return ""
}

func comboBarsElapsed(fromMS, toMS int64) int {
	if toMS <= fromMS {
		return 0
	}
	return int((toMS - fromMS) / int64(24*time.Hour/time.Millisecond))
}

func hasOrderAction(orders []quant.TradeIntent, action string) bool {
	for _, order := range orders {
		if strings.EqualFold(order.Action, action) {
			return true
		}
	}
	return false
}

func cloneAnyMap(values map[string]any) map[string]any {
	if len(values) == 0 {
		return map[string]any{}
	}
	out := make(map[string]any, len(values)+8)
	for key, value := range values {
		out[key] = value
	}
	return out
}

func floatFromAnyDefault(value any, fallback float64) float64 {
	if out, ok := floatFromAny(value); ok {
		return out
	}
	return fallback
}

func floatFromAny(value any) (float64, bool) {
	switch v := value.(type) {
	case float64:
		return v, true
	case float32:
		return float64(v), true
	case int:
		return float64(v), true
	case int64:
		return float64(v), true
	default:
		return 0, false
	}
}

func stringFromAny(value any) (string, bool) {
	switch v := value.(type) {
	case string:
		return v, true
	default:
		return "", false
	}
}

func int64FromAny(value any) (int64, bool) {
	switch v := value.(type) {
	case int64:
		return v, true
	case int:
		return int64(v), true
	case float64:
		return int64(v), true
	case float32:
		return int64(v), true
	default:
		return 0, false
	}
}

func writeComboResearchArtifacts(outDir string, rep comboResearchReport) (map[string]string, error) {
	if err := os.MkdirAll(outDir, 0o755); err != nil {
		return nil, err
	}
	artifacts := map[string]string{
		"report_json":    filepath.Join(outDir, "strategy_combo_ma_sell_bypass_report.json"),
		"summary_csv":    filepath.Join(outDir, "strategy_combo_ma_sell_bypass_summary.csv"),
		"multistart_csv": filepath.Join(outDir, "strategy_combo_ma_sell_bypass_multistart.csv"),
	}
	reportCopy := rep
	reportCopy.Artifacts = map[string]string{}
	for key, path := range artifacts {
		reportCopy.Artifacts[key] = filepath.ToSlash(path)
	}
	if err := writeJSON(artifacts["report_json"], reportCopy); err != nil {
		return nil, err
	}
	if err := writeComboSummaryCSV(artifacts["summary_csv"], rep.FullRows, rep.GateResults, rep.OverlayDiagnostics); err != nil {
		return nil, err
	}
	if err := writeComboMultiStartCSV(artifacts["multistart_csv"], rep.MultiStart.Rows, rep.MultiStart.Summaries); err != nil {
		return nil, err
	}
	for key, path := range artifacts {
		artifacts[key] = filepath.ToSlash(path)
	}
	return artifacts, nil
}

func writeComboRefineArtifacts(outDir string, rep comboRefineReport) (map[string]string, error) {
	if err := os.MkdirAll(outDir, 0o755); err != nil {
		return nil, err
	}
	artifacts := map[string]string{
		"report_json": filepath.Join(outDir, "strategy_combo_ma_sell_bypass_refine_report.json"),
		"summary_csv": filepath.Join(outDir, "strategy_combo_ma_sell_bypass_refine_summary.csv"),
	}
	reportCopy := rep
	reportCopy.Artifacts = map[string]string{}
	for key, path := range artifacts {
		reportCopy.Artifacts[key] = filepath.ToSlash(path)
	}
	if err := writeJSON(artifacts["report_json"], reportCopy); err != nil {
		return nil, err
	}
	if err := writeComboRefineSummaryCSV(artifacts["summary_csv"], rep.Rows, rep.GateResults); err != nil {
		return nil, err
	}
	for key, path := range artifacts {
		artifacts[key] = filepath.ToSlash(path)
	}
	return artifacts, nil
}

func writeComboSummaryCSV(path string, rows []comboMetricsRow, gates []comboGateResult, diagnostics map[string]comboOverlayDiagnostics) error {
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	header := []string{"strategy", "ROI", "CAGR", "MaxDD", "MAR", "Sharpe", "Sortino", "Turnover", "Trades", "TimeInMarket", "MaxMissedRally", "2024-04-20 ROI", "2024 MAR", "2022 bear MaxDD", "FeeImpact", "SlippageImpact", "passed_gates", "failed_gates", "total_pass_count", "verdict", "base_strategy", "avg_position_delta_vs_base", "days_below_base_position", "days_above_base_position", "max_position_reduction_vs_base", "pnl_delta_vs_base", "turnover_delta_vs_base", "trades_delta_vs_base", "avoided_drawdown_vs_base", "missed_rally_vs_base", "sell_bypass_trigger_count", "cooldown_bypassed_sell_count", "buy_filtered_count", "ordinary_rebalance_filtered_count", "directional_buy_allowed_count", "drawdown_cap_trigger_count"}
	if err := w.Write(header); err != nil {
		return err
	}
	gateByName := map[string]comboGateResult{}
	for _, gate := range gates {
		gateByName[gate.Name] = gate
	}
	for _, row := range rows {
		gate := gateByName[row.Name]
		diag := diagnostics[row.Name]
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
			floatString(row.ROI20240420),
			floatString(row.MAR2024),
			floatString(row.Bear2022MaxDD),
			floatString(row.FeeImpact),
			floatString(row.SlippageImpact),
			strings.Join(gate.PassedGates, "|"),
			strings.Join(gate.FailedGates, "|"),
			strconv.Itoa(gate.TotalPassCount),
			gate.Verdict,
			diag.BaseStrategy,
			floatString(diag.AvgPositionDeltaVsBase),
			strconv.Itoa(diag.DaysBelowBasePosition),
			strconv.Itoa(diag.DaysAboveBasePosition),
			floatString(diag.MaxPositionReductionVsBase),
			floatString(diag.PNLDeltaVsBase),
			floatString(diag.TurnoverDeltaVsBase),
			strconv.Itoa(diag.TradesDeltaVsBase),
			floatString(diag.AvoidedDrawdownVsBase),
			floatString(diag.MissedRallyVsBase),
			strconv.Itoa(diag.SellBypassTriggerCount),
			strconv.Itoa(diag.CooldownBypassedSellCount),
			strconv.Itoa(diag.BuyFilteredCount),
			strconv.Itoa(diag.OrdinaryRebalanceFilteredCount),
			strconv.Itoa(diag.DirectionalBuyAllowedCount),
			strconv.Itoa(diag.DrawdownCapTriggerCount),
		}); err != nil {
			return err
		}
	}
	return w.Error()
}

func writeComboRefineSummaryCSV(path string, rows []comboRefineRow, gates []comboRefineGateResult) error {
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	header := []string{
		"strategy",
		"ROI",
		"CAGR",
		"MaxDD",
		"MAR",
		"Sharpe",
		"Sortino",
		"Turnover",
		"Trades",
		"2024 ROI",
		"2024 MAR",
		"2022 Bear MaxDD",
		"MaxMissedRally",
		"buy_filtered_count",
		"ordinary_rebalance_filtered_count",
		"directional_buy_allowed_count",
		"sell_bypass_trigger_count",
		"missed_rally_vs_base",
		"avoided_drawdown_vs_base",
		"roi_retention_vs_ma",
		"passed_required_gates",
		"failed_required_gates",
		"passed_ideal_gates",
		"failed_ideal_gates",
		"required_pass_count",
		"ideal_pass_count",
		"verdict",
	}
	if err := w.Write(header); err != nil {
		return err
	}
	gateByName := map[string]comboRefineGateResult{}
	for _, gate := range gates {
		gateByName[gate.Name] = gate
	}
	for _, row := range rows {
		gate := gateByName[row.Name]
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
			floatString(row.ROI20240420),
			floatString(row.MAR2024),
			floatString(row.Bear2022MaxDD),
			floatString(row.MaxMissedRally),
			strconv.Itoa(row.BuyFilteredCount),
			strconv.Itoa(row.OrdinaryRebalanceFilteredCount),
			strconv.Itoa(row.DirectionalBuyAllowedCount),
			strconv.Itoa(row.SellBypassTriggerCount),
			floatString(row.MissedRallyVsBase),
			floatString(row.AvoidedDrawdownVsBase),
			floatString(row.ROIRetentionVsMA),
			strings.Join(gate.PassedRequired, "|"),
			strings.Join(gate.FailedRequired, "|"),
			strings.Join(gate.PassedIdeal, "|"),
			strings.Join(gate.FailedIdeal, "|"),
			strconv.Itoa(gate.RequiredPassCount),
			strconv.Itoa(gate.IdealPassCount),
			gate.Verdict,
		}); err != nil {
			return err
		}
	}
	return w.Error()
}

func writeComboMultiStartCSV(path string, rows []comboMultiStartRow, summaries []comboMultiStartSummary) error {
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	w := csv.NewWriter(file)
	defer w.Flush()
	header := []string{"section", "start_date", "strategy", "ROI", "CAGR", "MaxDD", "MAR", "Sharpe", "Sortino", "Turnover", "Trades", "TimeInMarket", "MaxMissedRally", "mean_ROI", "median_ROI", "mean_MAR", "median_MAR", "worst_MaxDD", "mean_Turnover", "mean_Trades", "positive_ROI_count", "MAR_above_legacy_count", "MaxDD_below_legacy_count", "ROI_retention_vs_MA", "Turnover_reduction_vs_MA", "2024_ROI", "2024_MAR", "evaluation_count"}
	if err := w.Write(header); err != nil {
		return err
	}
	for _, row := range rows {
		if err := w.Write([]string{
			"row",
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
			"", "", "", "", "", "", "", "", "", "", "", "", "", "", "",
		}); err != nil {
			return err
		}
	}
	for _, summary := range summaries {
		if err := w.Write([]string{
			"summary",
			"",
			summary.Name,
			"", "", "", "", "", "", "", "", "", "",
			floatString(summary.MeanROI),
			floatString(summary.MedianROI),
			floatString(summary.MeanMAR),
			floatString(summary.MedianMAR),
			floatString(summary.WorstMaxDD),
			floatString(summary.MeanTurnover),
			floatString(summary.MeanTrades),
			strconv.Itoa(summary.PositiveROICount),
			strconv.Itoa(summary.MARAboveLegacyCount),
			strconv.Itoa(summary.MaxDDBelowLegacyCount),
			floatString(summary.ROIRetentionVsMA),
			floatString(summary.TurnoverReductionVsMA),
			floatString(summary.ROI20240420),
			floatString(summary.MAR2024),
			strconv.Itoa(summary.EvaluationCount),
		}); err != nil {
			return err
		}
	}
	return w.Error()
}
