package main

import (
	"context"
	"encoding/csv"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"text/tabwriter"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/cyclepivot"
)

const (
	defaultSymbol   = "BTCUSDT"
	defaultInterval = "1d"
	defaultOutDir   = "data/local/cyclepivot/research"
	defaultLotStep  = 0.000001
	defaultLotMin   = 0.000001

	dataSourceKLineTable  = "kline_table"
	dataSourceDatasetJSON = "dataset_json"
)

var defaultMultiStartDates = []string{
	"2013-01-01",
	"2015-01-01",
	"2017-01-01",
	"2018-12-15",
	"2020-05-11",
	"2021-11-10",
	"2022-11-21",
	"2024-04-20",
}

var defaultSegments = []segmentSpec{
	{Name: "2013_bull_bear", Start: "2013-01-01", End: "2014-12-31"},
	{Name: "2015_2017_bull", Start: "2015-01-01", End: "2017-12-31"},
	{Name: "2018_bear", Start: "2018-01-01", End: "2018-12-31"},
	{Name: "2019_recovery", Start: "2019-01-01", End: "2019-12-31"},
	{Name: "2020_2021_bull", Start: "2020-01-01", End: "2021-12-31"},
	{Name: "2022_bear", Start: "2022-01-01", End: "2022-12-31"},
	{Name: "2023_recovery", Start: "2023-01-01", End: "2023-12-31"},
	{Name: "2024_2025_post_halving_trend", Start: "2024-01-01", End: "2025-12-31"},
	{Name: "2026_ytd", Start: "2026-01-01", End: "2026-12-31"},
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
	Name    string
	Metrics backtest.Metrics
}

type skipRecord struct {
	StartDate string `json:"start_date"`
	Reason    string `json:"reason"`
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
		dataSource   = flag.String("data-source", dataSourceKLineTable, "one of kline_table, dataset_json")
		dataset      = flag.String("dataset", "data/local/pricecycleml/dataset.json", "close-only dataset.json when -data-source=dataset_json")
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
	Symbol         string
	Interval       string
	Start          string
	End            string
	ATHMode        string
	DrawdownMode   string
	OutDir         string
	WriteArtifacts bool
}

func run(ctx context.Context, options runOptions) (report, error) {
	if err := validateModes(options.DataSource, options.ATHMode, options.DrawdownMode); err != nil {
		return report{}, err
	}
	bars, loadedSymbol, loadedInterval, err := loadBars(ctx, options)
	if err != nil {
		return report{}, err
	}
	if loadedSymbol != "" {
		options.Symbol = loadedSymbol
	}
	if loadedInterval != "" {
		options.Interval = loadedInterval
	}
	if len(bars) == 0 {
		return report{}, fmt.Errorf("no bars for %s %s", options.Symbol, options.Interval)
	}
	if options.End != "" {
		endMS, err := parseEndDate(options.End)
		if err != nil {
			return report{}, fmt.Errorf("parse end date: %w", err)
		}
		bars = barsThrough(bars, endMS)
		if len(bars) == 0 {
			return report{}, fmt.Errorf("no bars before end date %s", options.End)
		}
	}
	evalStartMS, evalStartLabel, err := evaluationStart(bars, options.Start)
	if err != nil {
		return report{}, err
	}
	presets := presetsWithResearchModes(options.ATHMode, options.DrawdownMode)
	fullRuns, err := runPresetSet(ctx, bars, evalStartMS, presets)
	if err != nil {
		return report{}, err
	}
	runRows := make([]runReport, 0, len(fullRuns))
	for _, result := range fullRuns {
		runRows = append(runRows, runReportFromMetrics(result.Name, result.Metrics))
	}
	sort.SliceStable(runRows, func(i, j int) bool {
		return betterRun(runRows[i], runRows[j])
	})
	multiStart, err := evaluateMultiStart(ctx, bars, presets)
	if err != nil {
		return report{}, err
	}
	segments, err := evaluateSegments(ctx, bars, presets)
	if err != nil {
		return report{}, err
	}
	lowTurnover := compareLowTurnover(runRows)
	rec := buildRecommendation(runRows, multiStart, segments)
	rep := report{
		StrategyID:                      cyclepivot.StrategyID,
		Symbol:                          options.Symbol,
		Interval:                        options.Interval,
		EvalStart:                       evalStartLabel,
		EvalEnd:                         options.End,
		DataSource:                      options.DataSource,
		ATHMode:                         options.ATHMode,
		DrawdownMode:                    options.DrawdownMode,
		Execution:                       "t_signal_t_plus_1_execution",
		NoLookaheadPolicy:               "Step receives bars only through the current decision bar; research labels such as false exits are computed after replay and never feed Step.",
		OutputDir:                       filepath.ToSlash(options.OutDir),
		Runs:                            runRows,
		BestByMAR:                       bestBy(runRows, func(a, b runReport) bool { return a.MAR > b.MAR }),
		BestByROI:                       bestBy(runRows, func(a, b runReport) bool { return a.ROI > b.ROI }),
		BestByMaxDD:                     bestBy(runRows, func(a, b runReport) bool { return a.MaxDD < b.MaxDD }),
		BestByTurnover:                  bestBy(runRows, func(a, b runReport) bool { return a.Turnover < b.Turnover }),
		BestBalancedCandidate:           bestAdaptiveRunName(runRows),
		RecommendedNextCandidateDefault: rec.RecommendedCandidate,
		RecommendationReason:            rec.Reason,
		MultiStart:                      multiStart,
		StageSegments:                   segments,
		LowTurnoverComparisons:          lowTurnover,
		AdaptiveGASpace: adaptiveGASpaceReport{
			Prepared: true,
			Enabled:  false,
			Fields: []string{
				"candidate_top_score_threshold_range",
				"confirmed_top_score_threshold_range",
				"top_watch_sell_pct_range",
				"candidate_top_sell_pct_range",
				"runner_position_min_before_confirmed_top_range",
				"reclaim_buyback_pct_range",
				"min_rebalance_delta_range",
				"state_change_cooldown_bars_range",
				"bottom_reclaim_buy_pct_range",
				"bottom_watch_max_position_range",
				"bottom_reclaim_max_position_range",
			},
		},
		AdaptiveRecommendation: rec,
		KnownLimits: []string{
			"Research diagnostics that look ahead are labels only and are not available to Step.",
			"Recommendation does not replace DefaultConfig; default mode remains legacy.",
		},
	}
	if len(runRows) > 0 {
		rep.DataQuality = runRows[0].DataQuality
		rep.CloseOnlyWarning = runRows[0].CloseOnlyWarning
	}
	if rep.CloseOnlyWarning {
		rep.CloseOnlyNotice = "close-only replay: ATH/drawdown fall back to close-only behavior; this is not a formal OHLC research result."
		rep.RecommendedNextCandidateDefault = "none"
		rep.AdaptiveRecommendation.RecommendedCandidate = "none"
		rep.AdaptiveRecommendation.KeepDefaultUnchanged = true
		rep.AdaptiveRecommendation.OHLCRequiredBeforeDefaultChange = true
	}
	if options.WriteArtifacts {
		artifacts, err := writeArtifacts(options.OutDir, rep, fullRuns)
		if err != nil {
			return report{}, err
		}
		rep.Artifacts = artifacts
		if err := writeJSON(artifacts["report_json"], rep); err != nil {
			return report{}, err
		}
	}
	return rep, nil
}

func validateModes(dataSource, athMode, drawdownMode string) error {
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

func presetsWithResearchModes(athMode, drawdownMode string) []cyclepivot.AblationPreset {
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

func writeJSON(path string, value any) error {
	raw, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	raw = append(raw, '\n')
	return os.WriteFile(path, raw, 0o644)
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

func loadBars(ctx context.Context, options runOptions) ([]quant.Bar, string, string, error) {
	switch options.DataSource {
	case dataSourceDatasetJSON:
		return loadCloseOnlyDataset(options.DatasetPath)
	case dataSourceKLineTable:
		return loadKLineBars(ctx, options.ConfigPath, options.Symbol, options.Interval)
	default:
		return nil, "", "", fmt.Errorf("unsupported data-source %q", options.DataSource)
	}
}

func loadKLineBars(ctx context.Context, configPath, symbol, interval string) ([]quant.Bar, string, string, error) {
	if os.Getenv("JWT_SECRET") == "" {
		if err := os.Setenv("JWT_SECRET", "local-cyclepivot-ablation-not-used"); err != nil {
			return nil, "", "", err
		}
	}
	cfg, err := saasconfig.Load(configPath)
	if err != nil {
		return nil, "", "", err
	}
	db, err := store.NewDB(cfg.Database)
	if err != nil {
		return nil, "", "", err
	}
	defer func() { _ = db.Close() }()
	var rows []store.KLine
	if err := db.WithContext(ctx).
		Select("symbol", "interval", "open_time", "open", "high", "low", "close").
		Where("symbol = ? AND interval = ?", symbol, interval).
		Order("open_time asc").
		Find(&rows).Error; err != nil {
		return nil, "", "", err
	}
	bars := make([]quant.Bar, 0, len(rows))
	for _, row := range rows {
		bars = append(bars, quant.Bar{
			OpenTime: row.OpenTime,
			Open:     row.Open,
			High:     row.High,
			Low:      row.Low,
			Close:    row.Close,
		})
	}
	return bars, symbol, interval, nil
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

func printReport(rep report) {
	fmt.Printf("strategy=%s symbol=%s interval=%s start=%s data_source=%s data_quality=%s close_only_warning=%t ath_mode=%s drawdown_mode=%s\n",
		rep.StrategyID, rep.Symbol, rep.Interval, rep.EvalStart, rep.DataSource, rep.DataQuality, rep.CloseOnlyWarning, rep.ATHMode, rep.DrawdownMode)
	if rep.CloseOnlyNotice != "" {
		fmt.Println(rep.CloseOnlyNotice)
	}
	writer := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', 0)
	fmt.Fprintln(writer, "rank\tname\troi\tcagr\tmax_dd\tmar\tsharpe\tsortino\tturnover\ttrades\tmax_missed_rally\tfalse_top\tfalse_bottom\treclaim_success\tretained_runner\tavg_hold_days")
	for i, row := range rep.Runs {
		fmt.Fprintf(writer, "%d\t%s\t%.2f%%\t%.2f%%\t%.2f%%\t%.4f\t%.4f\t%.4f\t%.4f\t%d\t%.2f%%\t%d\t%d\t%.2f%%\t%.4f\t%.2f\n",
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
			row.FalseTopExitCount,
			row.FalseBottomEntryCount,
			row.ReclaimReentrySuccessRate*100,
			row.RetainedRunnerBenefit,
			row.AverageHoldingPeriod,
		)
	}
	_ = writer.Flush()
	fmt.Printf("best_by_mar=%s best_by_roi=%s best_by_maxdd=%s best_by_turnover=%s best_balanced_candidate=%s recommended_next_candidate_default=%s\n",
		rep.BestByMAR, rep.BestByROI, rep.BestByMaxDD, rep.BestByTurnover, rep.BestBalancedCandidate, rep.RecommendedNextCandidateDefault)
	fmt.Printf("recommendation_reason=%s\n", rep.RecommendationReason)
	if len(rep.Artifacts) > 0 {
		fmt.Printf("report=%s\n", rep.Artifacts["report_json"])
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
