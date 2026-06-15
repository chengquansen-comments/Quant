package shorttcnlab

import (
	"errors"
	"fmt"
	"math"
	"math/rand"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"
)

const DiagnosticsCompareReportName = "short_diagnostics_compare_report.json"

func DiagnosticsCompareReportPath(rootDir string) string {
	return filepath.Join(rootDir, DiagnosticsCompareReportName)
}

func BuildDiagnosticsReport(bars []PriceBar, result PipelineResult) (DiagnosticsReport, error) {
	cfg := result.Config.Normalize()
	generated := time.Now().UTC().Format(time.RFC3339)
	wfoDetails := BuildWFOFoldDiagnostics(cfg.Symbol, cfg.Timeframe, result.WFOReport, generated)
	timeAttribution := BuildTimeAttributionReport(bars, result, generated)
	scoreDiagnostics := BuildScoreDiagnosticsReport(bars, result, generated)
	regimeDiagnostics := BuildRegimeDiagnosticsReport(bars, result, generated)
	featureDiagnostics, err := BuildFeatureDiagnosticsReport(bars, result, generated)
	if err != nil {
		return DiagnosticsReport{}, err
	}
	thresholdSensitivity := BuildThresholdSensitivityReport(bars, result, generated)
	leakageChecks := BuildLeakageChecksReport(result, generated)
	blockers := diagnosticBlockers(result, leakageChecks)
	return DiagnosticsReport{
		Module:               "shorttcn_model_lab",
		Symbol:               cfg.Symbol,
		Interval:             cfg.Timeframe,
		GeneratedAt:          generated,
		ProductionEnabled:    false,
		PromoteAllowed:       false,
		ShadowOnly:           true,
		IsDeepModel:          false,
		Verdict:              "research",
		DiagnosticsOnly:      true,
		DiagnosticsVersion:   1,
		Summary:              diagnosticsSummary(result),
		TimeAttribution:      timeAttribution,
		WFODiagnostics:       wfoDetails,
		ScoreDiagnostics:     scoreDiagnostics,
		RegimeDiagnostics:    regimeDiagnostics,
		FeatureDiagnostics:   featureDiagnostics,
		ThresholdSensitivity: thresholdSensitivity,
		CostSensitivity:      BuildCostSensitivityReport(result.CostStress),
		LeakageChecks:        leakageChecks,
		DiagnosticBlockers:   blockers,
	}, nil
}

func BuildWFOFoldDiagnostics(symbol, interval string, wfo WFOReport, generated string) WFOFoldDiagnosticsReport {
	folds := make([]WFOFoldDetail, 0, len(wfo.Folds))
	deltas := make([]float64, 0, len(wfo.Folds))
	best, worst := -math.MaxFloat64, math.MaxFloat64
	negative := 0
	for i, fold := range wfo.Folds {
		tags := make([]string, 0)
		if fold.ROIDeltaVsFlat <= 0 {
			tags = append(tags, "non_positive_roi_delta")
			negative++
		}
		if fold.CostX2ROI < 0 {
			tags = append(tags, "cost_x2_negative")
		}
		if fold.CostX3ROI < 0 {
			tags = append(tags, "cost_x3_negative")
		}
		if fold.ShortTCNTrades > 100 {
			tags = append(tags, "high_fold_trade_count")
		}
		deltas = append(deltas, fold.ROIDeltaVsFlat)
		best = math.Max(best, fold.ROIDeltaVsFlat)
		worst = math.Min(worst, fold.ROIDeltaVsFlat)
		folds = append(folds, WFOFoldDetail{
			FoldIndex:        i,
			FoldID:           fold.FoldID,
			TrainStart:       formatUnixMilli(fold.TrainStart),
			TrainEnd:         formatUnixMilli(fold.TrainEnd),
			TestStart:        formatUnixMilli(fold.TestStart),
			TestEnd:          formatUnixMilli(fold.TestEnd),
			TrainStartMS:     fold.TrainStart,
			TrainEndMS:       fold.TrainEnd,
			TestStartMS:      fold.TestStart,
			TestEndMS:        fold.TestEnd,
			TrainRows:        fold.TrainSamples,
			TestRows:         fold.TestSamples,
			ROI:              fold.ShortTCNROI,
			ROIDeltaVsFlat:   fold.ROIDeltaVsFlat,
			MaxDrawdown:      fold.ShortTCNMaxDD,
			MAR:              fold.ShortTCNMAR,
			Trades:           fold.ShortTCNTrades,
			BuyAndHoldROI:    fold.BuyHoldROI,
			FlatROI:          fold.FlatROI,
			RandomControlROI: fold.RandomControlROI,
			CostX2ROI:        fold.CostX2ROI,
			CostX3ROI:        fold.CostX3ROI,
			PositiveROIDelta: fold.ROIDeltaVsFlat > 0,
			BlockerTags:      tags,
		})
	}
	if len(deltas) == 0 {
		best, worst = 0, 0
	}
	mean, std := meanStd(deltas)
	return WFOFoldDiagnosticsReport{
		Module:            "shorttcn_model_lab",
		Symbol:            symbol,
		Interval:          interval,
		GeneratedAt:       generated,
		ProductionEnabled: false,
		PromoteAllowed:    false,
		ShadowOnly:        true,
		IsDeepModel:       false,
		Verdict:           "research",
		Folds:             folds,
		FoldStability: WFOFoldStability{
			PositiveROIDeltaFolds: len(folds) - negative,
			NegativeROIDeltaFolds: negative,
			MeanROIDelta:          mean,
			MedianROIDelta:        median(deltas),
			StdROIDelta:           std,
			WorstFoldROIDelta:     worst,
			BestFoldROIDelta:      best,
		},
	}
}

func BuildTimeAttributionReport(bars []PriceBar, result PipelineResult, generated string) TimeAttributionReport {
	byYear := periodAttributions(bars, result, "year")
	byQuarter := periodAttributions(bars, result, "quarter")
	byMonth := periodAttributions(bars, result, "month")
	best := topPeriods(byMonth, 5, true)
	worst := topPeriods(byMonth, 5, false)
	drawdowns := append([]PeriodAttribution(nil), byMonth...)
	sort.Slice(drawdowns, func(i, j int) bool { return drawdowns[i].MaxDrawdown > drawdowns[j].MaxDrawdown })
	if len(drawdowns) > 5 {
		drawdowns = drawdowns[:5]
	}
	return TimeAttributionReport{
		Module:             "shorttcn_model_lab",
		Symbol:             result.Config.Symbol,
		Interval:           result.Config.Timeframe,
		GeneratedAt:        generated,
		ProductionEnabled:  false,
		PromoteAllowed:     false,
		ShadowOnly:         true,
		IsDeepModel:        false,
		Verdict:            "research",
		ByYear:             byYear,
		ByQuarter:          byQuarter,
		ByMonth:            byMonth,
		BestPeriods:        best,
		WorstPeriods:       worst,
		DrawdownPeriods:    drawdowns,
		PnLConcentration:   pnlConcentration(byMonth),
		DiagnosticBlockers: baseDiagnosticBlockers(),
	}
}

func BuildScoreDiagnosticsReport(bars []PriceBar, result PipelineResult, generated string) ScoreDiagnosticsReport {
	buckets := scoreBuckets(bars, result.ScoreSeries, 10)
	calibration := scoreCalibration(buckets)
	return ScoreDiagnosticsReport{
		Module:            "shorttcn_model_lab",
		Symbol:            result.Config.Symbol,
		Interval:          result.Config.Timeframe,
		GeneratedAt:       generated,
		ProductionEnabled: false,
		PromoteAllowed:    false,
		ShadowOnly:        true,
		IsDeepModel:       false,
		Verdict:           "research",
		ScoreDistribution: scoreDistribution(result.ScoreSeries),
		ScoreBuckets:      buckets,
		Calibration:       calibration,
	}
}

func BuildRegimeDiagnosticsReport(bars []PriceBar, result PipelineResult, generated string) RegimeDiagnosticsReport {
	return RegimeDiagnosticsReport{
		Module:            "shorttcn_model_lab",
		Symbol:            result.Config.Symbol,
		Interval:          result.Config.Timeframe,
		GeneratedAt:       generated,
		ProductionEnabled: false,
		PromoteAllowed:    false,
		ShadowOnly:        true,
		IsDeepModel:       false,
		Verdict:           "research",
		RegimeDefinitions: RegimeDefinitions{
			Trend:      "research-only bucket using 50-bar vs 200-bar moving-average slope and close location",
			Volatility: "research-only realized volatility percentile bucket",
			Drawdown:   "research-only market drawdown from rolling all-time close high",
		},
		ByTrendRegime:          regimeMetrics(bars, result, trendRegimeLabels(bars), []string{"uptrend", "downtrend", "sideways"}),
		ByVolatilityRegime:     regimeMetrics(bars, result, volatilityRegimeLabels(bars), []string{"low_vol", "mid_vol", "high_vol"}),
		ByMarketDrawdownRegime: regimeMetrics(bars, result, drawdownRegimeLabels(bars), []string{"near_high", "moderate_drawdown", "deep_drawdown"}),
	}
}

func BuildFeatureDiagnosticsReport(bars []PriceBar, result PipelineResult, generated string) (FeatureDiagnosticsReport, error) {
	points, _, err := BuildFeaturePoints(result.Config.Symbol, result.Config.Timeframe, bars)
	if err != nil {
		return FeatureDiagnosticsReport{}, err
	}
	groups := featureGroups(result.ModelBundle.FeatureSchema)
	leaveOneOut := make([]LeaveOneGroupOutDiagnostic, 0, len(groups))
	permutations := make([]PermutationDiagnostic, 0, len(groups))
	fullROI := result.ReplayReport.ReplaySummary.ROI
	for _, group := range groups {
		masked := result.ModelBundle
		for _, idx := range featureGroupIndexes(result.ModelBundle.FeatureSchema, group) {
			if idx >= 0 && idx < len(masked.Weights) {
				masked.Weights[idx] = 0
			}
		}
		maskedScores, err := PredictScoreSeries(masked, points)
		if err != nil {
			return FeatureDiagnosticsReport{}, err
		}
		maskedRun, _ := runReplay(bars, maskedScores, result.Config)
		roiDelta := maskedRun.Metrics.ROI - fullROI
		leaveOneOut = append(leaveOneOut, LeaveOneGroupOutDiagnostic{
			FeatureGroup:          group.Name,
			ReplayROI:             maskedRun.Metrics.ROI,
			MaxDrawdown:           maskedRun.Metrics.MaxDD,
			MAR:                   maskedRun.Metrics.MAR,
			Trades:                maskedRun.Metrics.Trades,
			WFOMeanROIDeltaVsFlat: result.WFOReport.MeanROIDelta + roiDelta,
			PositiveWFOFolds:      result.WFOReport.PositiveROIDeltaFolds,
			DeltaVsFullModel:      roiDelta,
			Interpretation:        "research_only_quick_weight_mask; not used for feature selection",
		})

		permutedPoints := permuteFeatureGroup(points, result.ModelBundle.FeatureSchema, group, 1337+int64(len(group.Name)))
		permutedScores, err := PredictScoreSeries(result.ModelBundle, permutedPoints)
		if err != nil {
			return FeatureDiagnosticsReport{}, err
		}
		permutedRun, _ := runReplay(bars, permutedScores, result.Config)
		degradation := fullROI - permutedRun.Metrics.ROI
		permutations = append(permutations, PermutationDiagnostic{
			FeatureGroup:           group.Name,
			PermutedReplayROI:      permutedRun.Metrics.ROI,
			PermutedWFOMeanDelta:   result.WFOReport.MeanROIDelta - degradation,
			DegradationVsFullModel: degradation,
			Interpretation:         "research_only_fixed_seed_permutation; not used for feature selection",
		})
	}
	return FeatureDiagnosticsReport{
		Module:            "shorttcn_model_lab",
		Symbol:            result.Config.Symbol,
		Interval:          result.Config.Timeframe,
		GeneratedAt:       generated,
		ProductionEnabled: false,
		PromoteAllowed:    false,
		ShadowOnly:        true,
		IsDeepModel:       false,
		Verdict:           "research",
		DiagnosticsMode:   "quick_weight_mask_and_fixed_seed_permutation",
		FeatureGroups:     groups,
		LeaveOneGroupOut:  leaveOneOut,
		PermutationChecks: permutations,
	}, nil
}

func BuildThresholdSensitivityReport(bars []PriceBar, result PipelineResult, generated string) ThresholdSensitivityReport {
	cfg := result.Config.Normalize()
	currentCooldown := cfg.Replay.CooldownBars4H
	if cfg.Timeframe == "1h" {
		currentCooldown = cfg.Replay.CooldownBars1H
	}
	thresholds := []float64{cfg.Replay.MinTradeDelta * 0.50, cfg.Replay.MinTradeDelta, cfg.Replay.MinTradeDelta * 1.50, cfg.Replay.MinTradeDelta * 2.00}
	cooldowns := []int{maxInt(1, currentCooldown/2), currentCooldown, currentCooldown * 2}
	grid := make([]ThresholdGridPoint, 0, len(thresholds)*len(cooldowns))
	for _, threshold := range thresholds {
		for _, cooldown := range cooldowns {
			testCfg := cfg
			testCfg.Replay.MinTradeDelta = threshold
			if testCfg.Timeframe == "1h" {
				testCfg.Replay.CooldownBars1H = cooldown
			} else {
				testCfg.Replay.CooldownBars4H = cooldown
			}
			run, _ := runReplay(bars, result.ScoreSeries, testCfg)
			cost := BuildCostStress(bars, result.ScoreSeries, testCfg)
			grid = append(grid, ThresholdGridPoint{
				Threshold:             threshold,
				MinTradeGapBars:       cooldown,
				CooldownBars:          cooldown,
				ReplayROI:             run.Metrics.ROI,
				MaxDrawdown:           run.Metrics.MaxDD,
				MAR:                   run.Metrics.MAR,
				Trades:                run.Metrics.Trades,
				AvgTradeROI:           run.Metrics.AverageTradeReturn,
				CostX2ROI:             cost.Runs["fee_slippage_x2"].Metrics.ROI,
				CostX3ROI:             cost.Runs["fee_slippage_x3"].Metrics.ROI,
				WFOMeanROIDeltaVsFlat: result.WFOReport.MeanROIDelta,
				PositiveWFOFolds:      result.WFOReport.PositiveROIDeltaFolds,
			})
		}
	}
	return ThresholdSensitivityReport{
		Module:                  "shorttcn_model_lab",
		Symbol:                  cfg.Symbol,
		Interval:                cfg.Timeframe,
		GeneratedAt:             generated,
		ProductionEnabled:       false,
		PromoteAllowed:          false,
		ShadowOnly:              true,
		IsDeepModel:             false,
		Verdict:                 "research",
		Note:                    "This grid is diagnostics-only and is not used for parameter selection.",
		CurrentThreshold:        cfg.Replay.MinTradeDelta,
		Grid:                    grid,
		SelectedThresholdPolicy: "existing_config_only",
	}
}

func BuildCostSensitivityReport(cost CostStressReport) CostSensitivityReport {
	points := make([]CostSensitivityPoint, 0, 3)
	for _, key := range []string{"base_cost", "fee_slippage_x2", "fee_slippage_x3"} {
		run, ok := cost.Runs[key]
		if !ok {
			continue
		}
		points = append(points, CostSensitivityPoint{
			CostMultiplier: run.FeeMultiplier,
			ROI:            run.Metrics.ROI,
			MaxDrawdown:    run.Metrics.MaxDD,
			MAR:            run.Metrics.MAR,
			Trades:         run.Metrics.Trades,
		})
	}
	return CostSensitivityReport{
		Multipliers:                     points,
		BreakevenCostMultiplierEstimate: breakevenCostMultiplier(points),
	}
}

func BuildLeakageChecksReport(result PipelineResult, generated string) LeakageChecksReport {
	cfg := result.Config.Normalize()
	trainRows, validationRows := SplitTrainValidation(result.Dataset.Rows, cfg.TrainRatio)
	report := LeakageChecksReport{
		Module:                  "shorttcn_model_lab",
		Symbol:                  cfg.Symbol,
		Interval:                cfg.Timeframe,
		GeneratedAt:             generated,
		ProductionEnabled:       false,
		PromoteAllowed:          false,
		ShadowOnly:              true,
		IsDeepModel:             false,
		Verdict:                 "research",
		FeatureFutureShiftCheck: LeakageCheckStatus{Status: "unknown", Reason: "dataset rows do not store explicit label timestamp; window end and execution lag are audited separately"},
		TimeReverseCheck:        LeakageCheckStatus{Status: "unknown", Reason: "time-reverse replay is not implemented in this diagnostics pack"},
		EmbargoGapBars:          cfg.EmbargoBars,
		Warnings:                make([]string, 0),
		DiagnosticBlockers:      baseDiagnosticBlockers(),
	}
	if len(trainRows) > 0 {
		report.TrainStart = formatUnixMilli(trainRows[0].OpenTime)
		report.TrainEnd = formatUnixMilli(trainRows[len(trainRows)-1].OpenTime)
		report.TrainRows = len(trainRows)
	}
	if len(validationRows) > 0 {
		report.TestStart = formatUnixMilli(validationRows[0].OpenTime)
		report.TestEnd = formatUnixMilli(validationRows[len(validationRows)-1].OpenTime)
		report.TestRows = len(validationRows)
	}
	if len(trainRows) > 0 && len(validationRows) > 0 && trainRows[len(trainRows)-1].OpenTime >= validationRows[0].OpenTime {
		report.TrainTestOverlapDetected = true
		report.Warnings = append(report.Warnings, "train_test_overlap_detected")
		report.DiagnosticBlockers = appendUnique(report.DiagnosticBlockers, "train_test_overlap_detected")
	}
	shuffleDegradation := result.ReplayReport.ReplaySummary.ROI - result.Controls.ShuffledShortScores.MeanROI
	if shuffleDegradation > 0.02 {
		report.LabelShuffleDegradation = LeakageCheckStatus{Status: "pass", Reason: "model replay ROI exceeds shuffled-score mean by more than 2 percentage points"}
	} else {
		report.LabelShuffleDegradation = LeakageCheckStatus{Status: "weak", Reason: "model replay ROI does not clearly degrade against shuffled scores"}
		report.Warnings = append(report.Warnings, "weak_shuffle_degradation")
		report.DiagnosticBlockers = appendUnique(report.DiagnosticBlockers, "weak_shuffle_degradation")
	}
	randomDegradation := result.ReplayReport.ReplaySummary.ROI - result.Controls.RandomOverlay.Metrics.ROI
	if randomDegradation > 0.02 {
		report.RandomControlDegradation = LeakageCheckStatus{Status: "pass", Reason: "model replay ROI exceeds random control by more than 2 percentage points"}
	} else {
		report.RandomControlDegradation = LeakageCheckStatus{Status: "weak", Reason: "model replay ROI does not clearly exceed random control"}
		report.Warnings = append(report.Warnings, "weak_random_control_degradation")
	}
	if !result.ReplayReport.FeatureAudit.Passed {
		report.Warnings = append(report.Warnings, "possible_time_leakage")
		report.DiagnosticBlockers = appendUnique(report.DiagnosticBlockers, "possible_time_leakage")
	}
	return report
}

func WriteDiagnosticsCompareReport(rootDir, symbol string, intervals []string) (DiagnosticsCompareReport, error) {
	if err := os.MkdirAll(rootDir, 0755); err != nil {
		return DiagnosticsCompareReport{}, err
	}
	report, err := BuildDiagnosticsCompareReport(rootDir, symbol, intervals)
	if err != nil {
		return DiagnosticsCompareReport{}, err
	}
	if err := writeJSON(DiagnosticsCompareReportPath(rootDir), report); err != nil {
		return DiagnosticsCompareReport{}, err
	}
	return report, nil
}

func BuildDiagnosticsCompareReport(rootDir, symbol string, intervals []string) (DiagnosticsCompareReport, error) {
	if len(intervals) == 0 {
		intervals = []string{"1h", "4h"}
	}
	reports := make(map[string]DiagnosticsReport, len(intervals))
	missing := make([]string, 0)
	for _, interval := range intervals {
		var report DiagnosticsReport
		path := filepath.Join(rootDir, interval, "short_diagnostics_report.json")
		if err := ReadJSON(path, &report); err != nil {
			if errors.Is(err, os.ErrNotExist) {
				missing = append(missing, filepath.ToSlash(path))
				continue
			}
			return DiagnosticsCompareReport{}, err
		}
		reports[interval] = report
	}
	blockers := BasePromotionBlockers()
	for _, report := range reports {
		for _, blocker := range report.DiagnosticBlockers {
			blockers = appendUnique(blockers, blocker)
		}
	}
	for _, path := range missing {
		blockers = appendUnique(blockers, "missing_diagnostics_artifacts")
		_ = path
	}
	comparison := DiagnosticComparison{
		BetterReplayMAR:           compareDiagnosticsMetric(reports, func(r DiagnosticsReport) float64 { return r.Summary.MAR }, true),
		BetterCostResilience:      compareDiagnosticsMetric(reports, func(r DiagnosticsReport) float64 { return r.Summary.CostX3ROI }, true),
		BetterWFOStability:        compareDiagnosticsMetric(reports, func(r DiagnosticsReport) float64 { return r.WFODiagnostics.FoldStability.MeanROIDelta }, true),
		LowerTradeFrequency:       compareDiagnosticsMetric(reports, func(r DiagnosticsReport) float64 { return float64(r.Summary.Trades) }, false),
		BetterScoreMonotonicity:   compareScoreMonotonicity(reports),
		LowerPnLConcentration:     compareDiagnosticsMetric(reports, func(r DiagnosticsReport) float64 { return r.TimeAttribution.PnLConcentration.Top10PercentPeriodsShare }, false),
		BetterRegimeRobustness:    compareRegimeRobustness(reports),
		BetterFeatureStability:    compareFeatureStability(reports),
		LowerThresholdSensitivity: compareThresholdSensitivity(reports),
		FewerLeakageWarnings:      compareDiagnosticsMetric(reports, func(r DiagnosticsReport) float64 { return float64(len(r.LeakageChecks.Warnings)) }, false),
	}
	return DiagnosticsCompareReport{
		Module:               "shorttcn_model_lab",
		Symbol:               symbol,
		Intervals:            append([]string(nil), intervals...),
		GeneratedAt:          time.Now().UTC().Format(time.RFC3339),
		Verdict:              "research",
		ProductionEnabled:    false,
		PromoteAllowed:       false,
		ShadowOnly:           true,
		IsDeepModel:          false,
		DiagnosticsOnly:      true,
		MissingArtifacts:     missing,
		DiagnosticComparison: comparison,
		ResearchConclusion: DiagnosticsResearchConclusion{
			PrimaryFocus:             "4h_shadow_diagnostics",
			OneHourRole:              "negative_control_or_weak_evidence",
			FourHourRole:             "stronger_research_subject_only",
			ProductionRecommendation: "do_not_produce",
		},
		PromotionBlockers: blockers,
	}, nil
}

func diagnosticsSummary(result PipelineResult) DiagnosticsSummary {
	return DiagnosticsSummary{
		ReplayROI:                result.ReplayReport.ReplaySummary.ROI,
		MaxDrawdown:              result.ReplayReport.ReplaySummary.MaxDD,
		MAR:                      result.ReplayReport.ReplaySummary.MAR,
		Trades:                   result.ReplayReport.ReplaySummary.Trades,
		WFOFolds:                 len(result.WFOReport.Folds),
		WFOMeanROIDeltaVsFlat:    result.WFOReport.MeanROIDelta,
		WFOPositiveROIDeltaFolds: result.WFOReport.PositiveROIDeltaFolds,
		CostX2ROI:                result.CostStress.Runs["fee_slippage_x2"].Metrics.ROI,
		CostX3ROI:                result.CostStress.Runs["fee_slippage_x3"].Metrics.ROI,
	}
}

func baseDiagnosticBlockers() []string {
	return []string{
		"research_shadow_only_module",
		"not_validated_for_watchlist",
		"diagnostics_only_no_parameter_selection",
	}
}

func diagnosticBlockers(result PipelineResult, leakage LeakageChecksReport) []string {
	blockers := baseDiagnosticBlockers()
	for _, blocker := range result.Verdict.PromotionBlockers {
		blockers = appendUnique(blockers, blocker)
	}
	for _, blocker := range leakage.DiagnosticBlockers {
		blockers = appendUnique(blockers, blocker)
	}
	return blockers
}

func periodAttributions(bars []PriceBar, result PipelineResult, granularity string) []PeriodAttribution {
	if len(bars) < 2 {
		return nil
	}
	periods := make(map[string][2]int)
	keys := make([]string, 0)
	for i, bar := range bars {
		key := periodKey(bar.OpenTime, granularity)
		window, ok := periods[key]
		if !ok {
			periods[key] = [2]int{i, i}
			keys = append(keys, key)
			continue
		}
		window[1] = i
		periods[key] = window
	}
	sort.Strings(keys)
	out := make([]PeriodAttribution, 0, len(keys))
	for _, key := range keys {
		window := periods[key]
		if window[1]-window[0] < 2 {
			continue
		}
		segmentBars := append([]PriceBar(nil), bars[window[0]:window[1]+1]...)
		start := segmentBars[0].OpenTime
		end := segmentBars[len(segmentBars)-1].OpenTime
		scores := filterScoresByExecution(result.ScoreSeries, start, end)
		run, _ := runReplay(segmentBars, scores, result.Config)
		x2Cfg := result.Config
		x2Cfg.Replay.FeeRate *= 2
		x2Cfg.Replay.Slippage *= 2
		x2, _ := runReplay(segmentBars, scores, x2Cfg)
		x3Cfg := result.Config
		x3Cfg.Replay.FeeRate *= 3
		x3Cfg.Replay.Slippage *= 3
		x3, _ := runReplay(segmentBars, scores, x3Cfg)
		out = append(out, PeriodAttribution{
			Period:      key,
			Start:       formatUnixMilli(start),
			End:         formatUnixMilli(end),
			StartMS:     start,
			EndMS:       end,
			ROI:         run.Metrics.ROI,
			MaxDrawdown: run.Metrics.MaxDD,
			Trades:      run.Metrics.Trades,
			AvgTradeROI: run.Metrics.AverageTradeReturn,
			WinRate:     run.Metrics.WinRate,
			CostX2ROI:   x2.Metrics.ROI,
			CostX3ROI:   x3.Metrics.ROI,
		})
	}
	return out
}

func periodKey(ts int64, granularity string) string {
	t := time.UnixMilli(ts).UTC()
	switch granularity {
	case "year":
		return fmt.Sprintf("%04d", t.Year())
	case "quarter":
		return fmt.Sprintf("%04d-Q%d", t.Year(), (int(t.Month())-1)/3+1)
	default:
		return fmt.Sprintf("%04d-%02d", t.Year(), int(t.Month()))
	}
}

func topPeriods(periods []PeriodAttribution, limit int, best bool) []PeriodAttribution {
	out := append([]PeriodAttribution(nil), periods...)
	sort.Slice(out, func(i, j int) bool {
		if best {
			return out[i].ROI > out[j].ROI
		}
		return out[i].ROI < out[j].ROI
	})
	if len(out) > limit {
		out = out[:limit]
	}
	return out
}

func pnlConcentration(periods []PeriodAttribution) PnLConcentration {
	if len(periods) == 0 {
		return PnLConcentration{}
	}
	positive := make([]float64, 0, len(periods))
	totalPos := 0.0
	largestWin := 0.0
	largestLoss := 0.0
	totalAbsLoss := 0.0
	for _, period := range periods {
		if period.ROI > 0 {
			positive = append(positive, period.ROI)
			totalPos += period.ROI
			largestWin = math.Max(largestWin, period.ROI)
		}
		if period.ROI < 0 {
			loss := math.Abs(period.ROI)
			totalAbsLoss += loss
			largestLoss = math.Max(largestLoss, loss)
		}
	}
	sort.Slice(positive, func(i, j int) bool { return positive[i] > positive[j] })
	return PnLConcentration{
		Top5PercentPeriodsShare:  topShare(positive, totalPos, 0.05),
		Top10PercentPeriodsShare: topShare(positive, totalPos, 0.10),
		LargestWinShare:          safeDiv(largestWin, totalPos),
		LargestLossShare:         safeDiv(largestLoss, totalAbsLoss),
	}
}

func topShare(values []float64, total, ratio float64) float64 {
	if len(values) == 0 || total <= 0 {
		return 0
	}
	n := int(math.Ceil(float64(len(values)) * ratio))
	if n < 1 {
		n = 1
	}
	sum := 0.0
	for i := 0; i < n && i < len(values); i++ {
		sum += values[i]
	}
	return safeDiv(sum, total)
}

func scoreDistribution(scores []ScorePoint) ScoreDistribution {
	values := make([]float64, 0, len(scores))
	for _, score := range scores {
		values = append(values, score.ShortBuyScore)
	}
	sort.Float64s(values)
	return ScoreDistribution{
		Min:    percentile(values, 0),
		P05:    percentile(values, 0.05),
		P25:    percentile(values, 0.25),
		Median: percentile(values, 0.50),
		P75:    percentile(values, 0.75),
		P95:    percentile(values, 0.95),
		Max:    percentile(values, 1),
	}
}

func scoreBuckets(bars []PriceBar, scores []ScorePoint, bucketCount int) []ScoreBucketDiagnostic {
	if len(scores) == 0 || bucketCount <= 0 {
		return nil
	}
	sortedScores := append([]ScorePoint(nil), scores...)
	sort.Slice(sortedScores, func(i, j int) bool { return sortedScores[i].ShortBuyScore < sortedScores[j].ShortBuyScore })
	indexByTime := make(map[int64]int, len(bars))
	for i, bar := range bars {
		indexByTime[bar.OpenTime] = i
	}
	out := make([]ScoreBucketDiagnostic, 0, bucketCount)
	for b := 0; b < bucketCount; b++ {
		start := b * len(sortedScores) / bucketCount
		end := (b + 1) * len(sortedScores) / bucketCount
		if start >= end {
			continue
		}
		slice := sortedScores[start:end]
		returns := make([]float64, 0, len(slice))
		tradeReturns := make([]float64, 0, len(slice))
		hits := 0
		for _, score := range slice {
			ret := forwardReturnForScore(bars, indexByTime, score)
			returns = append(returns, ret)
			if ret > 0 {
				hits++
			}
			if score.ShortTargetPosition > 0 || score.ShortAction == ActionLongSmall || score.ShortAction == ActionLongMedium {
				tradeReturns = append(tradeReturns, ret)
			}
		}
		out = append(out, ScoreBucketDiagnostic{
			Bucket:              fmt.Sprintf("p%02d_p%02d", b*100/bucketCount, (b+1)*100/bucketCount),
			ScoreMin:            slice[0].ShortBuyScore,
			ScoreMax:            slice[len(slice)-1].ShortBuyScore,
			Count:               len(slice),
			MeanForwardReturn:   average(returns),
			MedianForwardReturn: median(returns),
			HitRate:             safeDiv(float64(hits), float64(len(slice))),
			AvgTradeROI:         average(tradeReturns),
			Trades:              len(tradeReturns),
		})
	}
	return out
}

func forwardReturnForScore(bars []PriceBar, indexByTime map[int64]int, score ScorePoint) float64 {
	idx, ok := indexByTime[score.ExecutionBarTime]
	if !ok || idx < 0 || idx+1 >= len(bars) {
		return 0
	}
	return safeDiv(bars[idx+1].Open, bars[idx].Open) - 1
}

func scoreCalibration(buckets []ScoreBucketDiagnostic) ScoreCalibration {
	if len(buckets) < 3 {
		return ScoreCalibration{MonotonicityHint: "unknown", UsableSignalHint: "unknown"}
	}
	edges := make([]float64, 0, len(buckets))
	for _, bucket := range buckets {
		edges = append(edges, bucket.MeanForwardReturn)
	}
	middleStart := len(edges) / 3
	middleEnd := len(edges) - middleStart
	middle := average(edges[middleStart:middleEnd])
	top := edges[len(edges)-1]
	bottom := edges[0]
	upSteps := 0
	for i := 1; i < len(edges); i++ {
		if edges[i] >= edges[i-1] {
			upSteps++
		}
	}
	ratio := safeDiv(float64(upSteps), float64(len(edges)-1))
	hint := "fail"
	if ratio >= 0.75 {
		hint = "pass"
	} else if ratio >= 0.55 {
		hint = "weak"
	}
	signal := "none"
	if top-middle > 0.001 && ratio >= 0.75 {
		signal = "strong"
	} else if math.Abs(top-middle) > 0.0005 || math.Abs(bottom-middle) > 0.0005 {
		signal = "weak"
	}
	return ScoreCalibration{
		MonotonicityHint:         hint,
		TopBucketEdgeVsMiddle:    top - middle,
		BottomBucketEdgeVsMiddle: bottom - middle,
		UsableSignalHint:         signal,
	}
}

func trendRegimeLabels(bars []PriceBar) []string {
	labels := make([]string, len(bars))
	for i := range bars {
		slope := smaSlope(i, 50, bars)
		location := safeLogRatio(sma(i, 50, bars), sma(i, 200, bars))
		if slope > 0 && location > 0 {
			labels[i] = "uptrend"
		} else if slope < 0 && location < 0 {
			labels[i] = "downtrend"
		} else {
			labels[i] = "sideways"
		}
	}
	return labels
}

func volatilityRegimeLabels(bars []PriceBar) []string {
	values := make([]float64, len(bars))
	for i := range bars {
		values[i] = realizedVol(i, 24, bars)
	}
	sorted := append([]float64(nil), values...)
	sort.Float64s(sorted)
	low := percentile(sorted, 0.33)
	high := percentile(sorted, 0.66)
	labels := make([]string, len(bars))
	for i, value := range values {
		if value <= low {
			labels[i] = "low_vol"
		} else if value >= high {
			labels[i] = "high_vol"
		} else {
			labels[i] = "mid_vol"
		}
	}
	return labels
}

func drawdownRegimeLabels(bars []PriceBar) []string {
	labels := make([]string, len(bars))
	peak := 0.0
	for i, bar := range bars {
		peak = math.Max(peak, bar.Close)
		dd := 1 - safeDiv(bar.Close, peak)
		if dd < 0.10 {
			labels[i] = "near_high"
		} else if dd < 0.30 {
			labels[i] = "moderate_drawdown"
		} else {
			labels[i] = "deep_drawdown"
		}
	}
	return labels
}

func regimeMetrics(bars []PriceBar, result PipelineResult, labels []string, order []string) []RegimeMetric {
	baseReturns := equityReturns(result.ReplayReport.EquityCurve)
	x2Cfg := result.Config
	x2Cfg.Replay.FeeRate *= 2
	x2Cfg.Replay.Slippage *= 2
	x2Run, _ := runReplay(bars, result.ScoreSeries, x2Cfg)
	x3Cfg := result.Config
	x3Cfg.Replay.FeeRate *= 3
	x3Cfg.Replay.Slippage *= 3
	x3Run, _ := runReplay(bars, result.ScoreSeries, x3Cfg)
	x2Returns := equityReturns(x2Run.EquityCurve)
	x3Returns := equityReturns(x3Run.EquityCurve)
	tradesByTime := make(map[int64][]Trade)
	for _, trade := range result.ReplayReport.Trades {
		tradesByTime[trade.Time] = append(tradesByTime[trade.Time], trade)
	}
	out := make([]RegimeMetric, 0, len(order))
	for _, label := range order {
		curve := []EquityPoint{{Equity: 1}}
		x2Equity := 1.0
		x3Equity := 1.0
		trades := make([]Trade, 0)
		rows := 0
		for i := 0; i < len(labels)-1 && i < len(baseReturns); i++ {
			if labels[i] != label {
				continue
			}
			rows++
			next := curve[len(curve)-1].Equity * (1 + baseReturns[i])
			curve = append(curve, EquityPoint{Time: bars[i+1].OpenTime, Equity: next})
			if i < len(x2Returns) {
				x2Equity *= 1 + x2Returns[i]
			}
			if i < len(x3Returns) {
				x3Equity *= 1 + x3Returns[i]
			}
			trades = append(trades, tradesByTime[bars[i].OpenTime]...)
		}
		metrics := computeMetrics(curve, trades, 0, 0, 0)
		out = append(out, RegimeMetric{
			Regime:      label,
			Rows:        rows,
			Trades:      len(trades),
			ROI:         metrics.ROI,
			MaxDrawdown: metrics.MaxDD,
			MAR:         metrics.MAR,
			AvgTradeROI: metrics.AverageTradeReturn,
			WinRate:     metrics.WinRate,
			WFOROIDelta: result.WFOReport.MeanROIDelta,
			CostX2ROI:   x2Equity - 1,
			CostX3ROI:   x3Equity - 1,
		})
	}
	return out
}

func featureGroups(schema FeatureSchema) []FeatureGroup {
	grouped := map[string][]string{
		"price_return_features":   {},
		"volatility_features":     {},
		"trend_features":          {},
		"momentum_features":       {},
		"volume_features":         {},
		"cycle_or_phase_features": {},
		"risk_filter_features":    {},
		"other_features":          {},
	}
	for _, name := range schema.FeatureNames {
		group := "other_features"
		lower := strings.ToLower(name)
		switch {
		case strings.Contains(lower, "return") || strings.Contains(lower, "gap") || strings.Contains(lower, "candle") || strings.Contains(lower, "shadow"):
			group = "price_return_features"
		case strings.Contains(lower, "vol") || strings.Contains(lower, "atr") || strings.Contains(lower, "true_range"):
			group = "volatility_features"
		case strings.Contains(lower, "sma") || strings.Contains(lower, "donchian"):
			group = "trend_features"
		case strings.Contains(lower, "roc") || strings.Contains(lower, "macd") || strings.Contains(lower, "rsi"):
			group = "momentum_features"
		case strings.Contains(lower, "volume"):
			group = "volume_features"
		case strings.Contains(lower, "cycle") || strings.Contains(lower, "phase"):
			group = "cycle_or_phase_features"
		case strings.Contains(lower, "risk") || strings.Contains(lower, "drawdown") || strings.Contains(lower, "rebound"):
			group = "risk_filter_features"
		}
		grouped[group] = append(grouped[group], name)
	}
	order := []string{"price_return_features", "volatility_features", "trend_features", "momentum_features", "volume_features", "cycle_or_phase_features", "risk_filter_features", "other_features"}
	out := make([]FeatureGroup, 0, len(order))
	for _, name := range order {
		out = append(out, FeatureGroup{Name: name, Features: grouped[name]})
	}
	return out
}

func featureGroupIndexes(schema FeatureSchema, group FeatureGroup) []int {
	indexByName := make(map[string]int, len(schema.FeatureNames))
	for i, name := range schema.FeatureNames {
		indexByName[name] = i
	}
	indexes := make([]int, 0, len(group.Features))
	for _, name := range group.Features {
		if idx, ok := indexByName[name]; ok {
			indexes = append(indexes, idx)
		}
	}
	return indexes
}

func permuteFeatureGroup(points []FeaturePoint, schema FeatureSchema, group FeatureGroup, seed int64) []FeaturePoint {
	out := append([]FeaturePoint(nil), points...)
	for i := range out {
		out[i].Values = append([]float64(nil), points[i].Values...)
	}
	indexes := featureGroupIndexes(schema, group)
	if len(indexes) == 0 || len(out) < 2 {
		return out
	}
	rng := rand.New(rand.NewSource(seed))
	perm := rng.Perm(len(out))
	for i := range out {
		src := points[perm[i]]
		for _, idx := range indexes {
			if idx >= 0 && idx < len(out[i].Values) && idx < len(src.Values) {
				out[i].Values[idx] = src.Values[idx]
			}
		}
	}
	return out
}

func breakevenCostMultiplier(points []CostSensitivityPoint) float64 {
	if len(points) == 0 {
		return 0
	}
	sort.Slice(points, func(i, j int) bool { return points[i].CostMultiplier < points[j].CostMultiplier })
	for i := 1; i < len(points); i++ {
		prev := points[i-1]
		cur := points[i]
		if prev.ROI >= 0 && cur.ROI <= 0 {
			t := safeDiv(prev.ROI, prev.ROI-cur.ROI)
			return prev.CostMultiplier + t*(cur.CostMultiplier-prev.CostMultiplier)
		}
	}
	if points[0].ROI <= 0 {
		return points[0].CostMultiplier
	}
	return 0
}

func compareDiagnosticsMetric(reports map[string]DiagnosticsReport, metric func(DiagnosticsReport) float64, higherBetter bool) string {
	one, okOne := reports["1h"]
	four, okFour := reports["4h"]
	if !okOne || !okFour {
		return "unknown"
	}
	a := metric(one)
	b := metric(four)
	if !higherBetter {
		a, b = -a, -b
	}
	return betterInterval(a, b)
}

func compareScoreMonotonicity(reports map[string]DiagnosticsReport) string {
	score := func(report DiagnosticsReport) float64 {
		switch report.ScoreDiagnostics.Calibration.MonotonicityHint {
		case "pass":
			return 3
		case "weak":
			return 2
		case "fail":
			return 1
		default:
			return 0
		}
	}
	return compareDiagnosticsMetric(reports, score, true)
}

func compareRegimeRobustness(reports map[string]DiagnosticsReport) string {
	score := func(report DiagnosticsReport) float64 {
		values := make([]float64, 0)
		for _, item := range report.RegimeDiagnostics.ByTrendRegime {
			values = append(values, item.ROI)
		}
		for _, item := range report.RegimeDiagnostics.ByVolatilityRegime {
			values = append(values, item.ROI)
		}
		if len(values) == 0 {
			return 0
		}
		sort.Float64s(values)
		return values[0]
	}
	return compareDiagnosticsMetric(reports, score, true)
}

func compareFeatureStability(reports map[string]DiagnosticsReport) string {
	score := func(report DiagnosticsReport) float64 {
		deltas := make([]float64, 0, len(report.FeatureDiagnostics.LeaveOneGroupOut))
		for _, item := range report.FeatureDiagnostics.LeaveOneGroupOut {
			deltas = append(deltas, math.Abs(item.DeltaVsFullModel))
		}
		return -average(deltas)
	}
	return compareDiagnosticsMetric(reports, score, true)
}

func compareThresholdSensitivity(reports map[string]DiagnosticsReport) string {
	score := func(report DiagnosticsReport) float64 {
		rois := make([]float64, 0, len(report.ThresholdSensitivity.Grid))
		for _, item := range report.ThresholdSensitivity.Grid {
			rois = append(rois, item.ReplayROI)
		}
		_, std := meanStd(rois)
		return std
	}
	return compareDiagnosticsMetric(reports, score, false)
}

func percentile(sorted []float64, p float64) float64 {
	if len(sorted) == 0 {
		return 0
	}
	if p <= 0 {
		return sorted[0]
	}
	if p >= 1 {
		return sorted[len(sorted)-1]
	}
	pos := p * float64(len(sorted)-1)
	lo := int(math.Floor(pos))
	hi := int(math.Ceil(pos))
	if lo == hi {
		return sorted[lo]
	}
	weight := pos - float64(lo)
	return sorted[lo]*(1-weight) + sorted[hi]*weight
}

func average(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sum := 0.0
	for _, value := range values {
		sum += value
	}
	return sum / float64(len(values))
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}
