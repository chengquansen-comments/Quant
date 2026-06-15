package shorttcnlab

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"
)

const (
	ValidationCompareReportName   = "short_validation_compare_report.json"
	ValidationCompareManifestName = "short_validation_compare_manifest.json"
	MultiSymbolValidationName     = "short_multisymbol_validation_report.json"
)

func ValidationCompareReportPath(rootDir string) string {
	return filepath.Join(rootDir, ValidationCompareReportName)
}

func ValidationCompareManifestPath(rootDir string) string {
	return filepath.Join(rootDir, ValidationCompareManifestName)
}

func MultiSymbolValidationReportPath(outDir string) string {
	return filepath.Join(outDir, MultiSymbolValidationName)
}

func BuildValidationReport(bars []PriceBar, result PipelineResult) (ValidationReport, error) {
	cfg := result.Config.Normalize()
	generated := time.Now().UTC().Format(time.RFC3339)
	baseline, err := BuildFrozenBaseline(result, generated)
	if err != nil {
		return ValidationReport{}, err
	}
	baselineHash, err := jsonValueSHA256(baseline)
	if err != nil {
		return ValidationReport{}, err
	}
	oos := BuildOOSHoldoutReport(bars, result, baselineHash, generated)
	split := BuildSplitRobustnessReport(bars, result, baselineHash, generated)
	delay := BuildExecutionDelayReport(bars, result, baselineHash, generated)
	temporal := BuildTemporalIntegrityReport(bars, result, baselineHash, generated)
	threshold := BuildThresholdPerturbationReport(bars, result, baselineHash, generated)
	joint := BuildJointStressReport(bars, result, baselineHash, generated)
	riskAudit := BuildRiskFilterAuditReport(bars, result, baselineHash, generated)
	blockers := validationBlockers(result, oos, split, delay, temporal, threshold, joint, riskAudit)
	return ValidationReport{
		Module:                "shorttcn_model_lab",
		Symbol:                cfg.Symbol,
		Interval:              cfg.Timeframe,
		GeneratedAt:           generated,
		ProductionEnabled:     false,
		PromoteAllowed:        false,
		ShadowOnly:            true,
		IsDeepModel:           false,
		DiagnosticsOnly:       true,
		ValidationOnly:        true,
		Verdict:               "research",
		FrozenBaseline:        baseline,
		OOSHoldout:            oos,
		SplitRobustness:       split,
		ExecutionDelay:        delay,
		TemporalIntegrity:     temporal,
		ThresholdPerturbation: threshold,
		JointStress:           joint,
		RiskFilterAudit:       riskAudit,
		ValidationBlockers:    blockers,
	}, nil
}

func BuildFrozenBaseline(result PipelineResult, generated string) (FrozenBaseline, error) {
	configHash, err := jsonValueSHA256(result.Config)
	if err != nil {
		return FrozenBaseline{}, err
	}
	featureHash, err := jsonValueSHA256(result.ModelBundle.FeatureSchema)
	if err != nil {
		return FrozenBaseline{}, err
	}
	modelHash, err := jsonValueSHA256(result.ModelBundle)
	if err != nil {
		return FrozenBaseline{}, err
	}
	return FrozenBaseline{
		Module:                "shorttcn_model_lab",
		Symbol:                result.Config.Symbol,
		Interval:              result.Config.Timeframe,
		GeneratedAt:           generated,
		FrozenBaselineVersion: 1,
		ConfigSource:          "config_snapshot.json",
		FeatureSchemaSource:   "feature_schema.json",
		ModelSnapshotSource:   "short_model_bundle.json",
		ConfigSHA256:          configHash,
		FeatureSchemaSHA256:   featureHash,
		ModelSnapshotSHA256:   modelHash,
		FrozenPolicy:          frozenPolicy(),
		ProductionEnabled:     false,
		PromoteAllowed:        false,
		ShadowOnly:            true,
		IsDeepModel:           false,
		DiagnosticsOnly:       true,
		ValidationOnly:        true,
		Verdict:               "research",
	}, nil
}

func BuildOOSHoldoutReport(bars []PriceBar, result PipelineResult, baselineHash, generated string) OOSHoldoutReport {
	cfg := result.Config.Normalize()
	bars = normalizeBars(cfg.Symbol, cfg.Timeframe, bars)
	report := OOSHoldoutReport{
		Module:                "shorttcn_model_lab",
		Symbol:                cfg.Symbol,
		Interval:              cfg.Timeframe,
		GeneratedAt:           generated,
		FrozenBaselineSHA256:  baselineHash,
		ValidationModelPolicy: "frozen_config_time_order_train_split_refit_not_written",
		ProductionEnabled:     false,
		PromoteAllowed:        false,
		ShadowOnly:            true,
		IsDeepModel:           false,
		DiagnosticsOnly:       true,
		ValidationOnly:        true,
		Verdict:               "research",
		Blockers:              make([]string, 0),
	}
	if len(bars) < cfg.InputLength+cfg.MaxHoldBars+20 {
		report.HoldoutPassHint = "unknown"
		report.Blockers = append(report.Blockers, "insufficient_holdout_trades")
		return report
	}
	splitIdx := int(float64(len(bars)) * 0.80)
	if splitIdx < cfg.InputLength+cfg.MaxHoldBars+2 {
		splitIdx = cfg.InputLength + cfg.MaxHoldBars + 2
	}
	if splitIdx >= len(bars)-3 {
		splitIdx = len(bars) - 3
	}
	trainBars := append([]PriceBar(nil), bars[:splitIdx]...)
	holdoutBars := append([]PriceBar(nil), bars[splitIdx:]...)
	report.TrainStart = formatUnixMilli(trainBars[0].OpenTime)
	report.TrainEnd = formatUnixMilli(trainBars[len(trainBars)-1].OpenTime)
	report.HoldoutStart = formatUnixMilli(holdoutBars[0].OpenTime)
	report.HoldoutEnd = formatUnixMilli(holdoutBars[len(holdoutBars)-1].OpenTime)
	report.TrainRows = len(trainBars)
	report.HoldoutRows = len(holdoutBars)
	run, baselines, controls, cost, ok := evaluateTrainTestSplit(bars, trainBars, holdoutBars, cfg, splitIdx, len(bars)-1)
	if !ok {
		report.HoldoutPassHint = "unknown"
		report.Blockers = append(report.Blockers, "weak_oos_holdout")
		return report
	}
	report.HoldoutROI = run.Metrics.ROI
	report.MaxDrawdown = run.Metrics.MaxDD
	report.MAR = run.Metrics.MAR
	report.Trades = run.Metrics.Trades
	report.WinRate = run.Metrics.WinRate
	report.AvgTradeROI = run.Metrics.AverageTradeReturn
	report.ROIDeltaVsFlat = run.Metrics.ROI - baselines.Runs["flat"].ROI
	report.ROIDeltaVsBuyAndHold = run.Metrics.ROI - baselines.Runs["buy_and_hold"].ROI
	report.CostX2ROI = cost.Runs["fee_slippage_x2"].Metrics.ROI
	report.CostX3ROI = cost.Runs["fee_slippage_x3"].Metrics.ROI
	report.RandomControlROI = controls.RandomOverlay.Metrics.ROI
	report.ShuffledMeanROI = controls.ShuffledShortScores.MeanROI
	report.NeutralControlROI = controls.NeutralShortScores.Metrics.ROI
	report.HoldoutPassHint = assessOOS(report)
	if report.HoldoutPassHint == "weak" || report.HoldoutPassHint == "fail" {
		report.Blockers = appendUnique(report.Blockers, "weak_oos_holdout")
	}
	if report.Trades < 5 {
		report.Blockers = appendUnique(report.Blockers, "insufficient_holdout_trades")
	}
	if equityReturnConcentration(run.EquityCurve) > 0.80 {
		report.Blockers = appendUnique(report.Blockers, "concentrated_holdout_pnl")
	}
	return report
}

func BuildSplitRobustnessReport(bars []PriceBar, result PipelineResult, baselineHash, generated string) SplitRobustnessReport {
	cfg := result.Config.Normalize()
	bars = normalizeBars(cfg.Symbol, cfg.Timeframe, bars)
	splits := []SplitValidationSummary{
		buildSplitSummary("anchored_expanding", anchoredSplitWindows(len(bars)), bars, cfg),
		buildSplitSummary("rolling_fixed_window", rollingSplitWindows(len(bars)), bars, cfg),
		buildSplitSummary("recent_only", recentOnlySplitWindows(len(bars)), bars, cfg),
	}
	blockers := make([]string, 0)
	assessments := map[string]bool{}
	for _, split := range splits {
		assessments[split.Assessment] = true
		if split.Assessment == "fail" || split.Assessment == "unknown" {
			blockers = appendUnique(blockers, "split_instability")
		}
	}
	if assessments["pass"] && assessments["fail"] {
		blockers = appendUnique(blockers, "split_instability")
	}
	return SplitRobustnessReport{
		Module:               "shorttcn_model_lab",
		Symbol:               cfg.Symbol,
		Interval:             cfg.Timeframe,
		GeneratedAt:          generated,
		FrozenBaselineSHA256: baselineHash,
		Splits:               splits,
		Blockers:             blockers,
		ProductionEnabled:    false,
		PromoteAllowed:       false,
		ShadowOnly:           true,
		IsDeepModel:          false,
		DiagnosticsOnly:      true,
		ValidationOnly:       true,
		Verdict:              "research",
	}
}

func BuildExecutionDelayReport(bars []PriceBar, result PipelineResult, baselineHash, generated string) ExecutionDelayReport {
	cfg := result.Config.Normalize()
	baseROI := 0.0
	baseMAR := 0.0
	grid := make([]ExecutionDelayPoint, 0, 4)
	blockers := make([]string, 0)
	for _, delay := range []int{0, 1, 2, 3} {
		run := replayWithDelayAndCost(bars, result.ScoreSeries, cfg, delay, 1, 1)
		costX2 := replayWithDelayAndCost(bars, result.ScoreSeries, cfg, delay, 2, 2)
		costX3 := replayWithDelayAndCost(bars, result.ScoreSeries, cfg, delay, 3, 3)
		if delay == 0 {
			baseROI = run.Metrics.ROI
			baseMAR = run.Metrics.MAR
		}
		point := ExecutionDelayPoint{
			DelayBars:        delay,
			ReplayROI:        run.Metrics.ROI,
			MaxDrawdown:      run.Metrics.MaxDD,
			MAR:              run.Metrics.MAR,
			Trades:           run.Metrics.Trades,
			AvgTradeROI:      run.Metrics.AverageTradeReturn,
			CostX2ROI:        costX2.Metrics.ROI,
			CostX3ROI:        costX3.Metrics.ROI,
			ROIDeltaVsDelay0: run.Metrics.ROI - baseROI,
			Assessment:       assessMetric(run.Metrics.ROI, run.Metrics.MAR),
		}
		if delay == 1 && (point.ReplayROI < baseROI-0.20 || (baseMAR > 0 && point.MAR < baseMAR*0.5)) {
			blockers = appendUnique(blockers, "execution_delay_fragility")
		}
		grid = append(grid, point)
	}
	return ExecutionDelayReport{
		Module:               "shorttcn_model_lab",
		Symbol:               cfg.Symbol,
		Interval:             cfg.Timeframe,
		GeneratedAt:          generated,
		FrozenBaselineSHA256: baselineHash,
		Note:                 "Validation-only fixed delay grid. Not used for parameter selection.",
		Grid:                 grid,
		Blockers:             blockers,
		ProductionEnabled:    false,
		PromoteAllowed:       false,
		ShadowOnly:           true,
		IsDeepModel:          false,
		DiagnosticsOnly:      true,
		ValidationOnly:       true,
		Verdict:              "research",
	}
}

func BuildTemporalIntegrityReport(bars []PriceBar, result PipelineResult, baselineHash, generated string) TemporalIntegrityReport {
	cfg := result.Config.Normalize()
	items := make([]TemporalIntegrityItem, 0)
	warnings := make([]string, 0)
	blockers := make([]string, 0)
	add := func(name, status, reason string) {
		items = append(items, TemporalIntegrityItem{Name: name, Status: status, Reason: reason})
		if status == "fail" {
			warnings = appendUnique(warnings, name)
			blockers = appendUnique(blockers, temporalBlockerFor(name))
		}
		if status == "unknown" {
			blockers = appendUnique(blockers, "temporal_integrity_unknown")
		}
	}
	add("feature_timestamp_lte_label_timestamp", checkFeatureLabelTiming(result.Dataset.Rows, bars), "")
	add("label_forward_horizon_not_in_input_window", checkLabelHorizon(result.Dataset.Rows, bars, cfg), "")
	add("wfo_train_end_before_test_start", checkWFOTemporalOrder(result.WFOReport), "")
	add("wfo_embargo_gap", checkWFOEmbargo(result.WFOReport), "")
	add("score_series_timestamp_order", checkScoreTimestampOrder(result.ScoreSeries), "")
	add("replay_execution_timestamp_order", checkReplayExecutionOrder(result.ScoreSeries), "")
	duplicate, monotonic := checkBarTimeOrder(bars)
	if duplicate {
		add("duplicate_timestamps", "fail", "duplicate bar timestamps detected after normalization")
	} else {
		add("duplicate_timestamps", "pass", "")
	}
	if !monotonic {
		add("non_monotonic_timestamps", "fail", "bar timestamps are not strictly increasing")
	} else {
		add("non_monotonic_timestamps", "pass", "")
	}
	gaps := missingGapSummary(bars)
	if gaps.LargeGaps > 0 {
		warnings = appendUnique(warnings, "missing_timestamp_gaps_detected")
	}
	failed, unknown := splitTemporalItems(items)
	status := "pass"
	if len(failed) > 0 {
		status = "fail"
	} else if len(unknown) > 0 {
		status = "unknown"
	}
	return TemporalIntegrityReport{
		Module:               "shorttcn_model_lab",
		Symbol:               cfg.Symbol,
		Interval:             cfg.Timeframe,
		GeneratedAt:          generated,
		FrozenBaselineSHA256: baselineHash,
		Status:               status,
		CheckedItems:         items,
		FailedItems:          failed,
		UnknownItems:         unknown,
		MissingGapsSummary:   gaps,
		Warnings:             warnings,
		BlockersToAdd:        blockers,
		ProductionEnabled:    false,
		PromoteAllowed:       false,
		ShadowOnly:           true,
		IsDeepModel:          false,
		DiagnosticsOnly:      true,
		ValidationOnly:       true,
		Verdict:              "research",
	}
}

func BuildThresholdPerturbationReport(bars []PriceBar, result PipelineResult, baselineHash, generated string) ThresholdPerturbationReport {
	cfg := result.Config.Normalize()
	current := cfg.Replay.MinTradeDelta
	grid := make([]ThresholdPerturbationPoint, 0, 5)
	blockers := make([]string, 0)
	currentTrades := result.ReplayReport.ReplaySummary.Trades
	currentROI := result.ReplayReport.ReplaySummary.ROI
	neighborsWorse := 0
	for _, perturbation := range []float64{-0.20, -0.10, 0, 0.10, 0.20} {
		testCfg := cfg
		testCfg.Replay.MinTradeDelta = current * (1 + perturbation)
		run, _ := runReplay(bars, result.ScoreSeries, testCfg)
		cost := BuildCostStress(bars, result.ScoreSeries, testCfg)
		point := ThresholdPerturbationPoint{
			Perturbation: perturbation,
			Threshold:    testCfg.Replay.MinTradeDelta,
			ReplayROI:    run.Metrics.ROI,
			MaxDrawdown:  run.Metrics.MaxDD,
			MAR:          run.Metrics.MAR,
			Trades:       run.Metrics.Trades,
			CostX2ROI:    cost.Runs["fee_slippage_x2"].Metrics.ROI,
			CostX3ROI:    cost.Runs["fee_slippage_x3"].Metrics.ROI,
			WFOMeanDelta: result.WFOReport.MeanROIDelta,
			Assessment:   assessMetric(run.Metrics.ROI, run.Metrics.MAR),
		}
		if perturbation != 0 && currentROI > 0 && point.ReplayROI < currentROI-0.15 {
			neighborsWorse++
		}
		if perturbation < 0 && point.ReplayROI > currentROI && point.Trades > int(float64(currentTrades)*1.4) && point.CostX2ROI < 0 {
			blockers = appendUnique(blockers, "trade_count_cost_fragility")
		}
		grid = append(grid, point)
	}
	if neighborsWorse >= 3 {
		blockers = appendUnique(blockers, "threshold_point_instability")
	}
	return ThresholdPerturbationReport{
		Module:                  "shorttcn_model_lab",
		Symbol:                  cfg.Symbol,
		Interval:                cfg.Timeframe,
		GeneratedAt:             generated,
		FrozenBaselineSHA256:    baselineHash,
		Note:                    "Frozen threshold perturbation grid. This is validation-only and is not used for parameter selection.",
		CurrentThreshold:        current,
		SelectedThresholdPolicy: "existing_config_only",
		Grid:                    grid,
		Blockers:                blockers,
		ProductionEnabled:       false,
		PromoteAllowed:          false,
		ShadowOnly:              true,
		IsDeepModel:             false,
		DiagnosticsOnly:         true,
		ValidationOnly:          true,
		Verdict:                 "research",
	}
}

func BuildJointStressReport(bars []PriceBar, result PipelineResult, baselineHash, generated string) JointStressReport {
	cfg := result.Config.Normalize()
	grid := make([]JointStressPoint, 0, 18)
	summary := JointStressSummary{WorstCaseROI: math.MaxFloat64, WorstCaseMAR: math.MaxFloat64}
	for _, costMultiplier := range []float64{1, 2, 3} {
		for _, slippageMultiplier := range []float64{1, 2} {
			for _, delay := range []int{0, 1, 2} {
				run := replayWithDelayAndCost(bars, result.ScoreSeries, cfg, delay, costMultiplier, slippageMultiplier)
				assessment := assessMetric(run.Metrics.ROI, run.Metrics.MAR)
				if assessment == "pass" {
					summary.PassCount++
					summary.RobustRegionCount++
				} else if assessment == "fail" {
					summary.FailCount++
					summary.FragileRegionCount++
				}
				summary.WorstCaseROI = math.Min(summary.WorstCaseROI, run.Metrics.ROI)
				summary.WorstCaseMAR = math.Min(summary.WorstCaseMAR, run.Metrics.MAR)
				grid = append(grid, JointStressPoint{
					CostMultiplier:     costMultiplier,
					SlippageMultiplier: slippageMultiplier,
					ExecutionDelayBars: delay,
					ROI:                run.Metrics.ROI,
					MaxDrawdown:        run.Metrics.MaxDD,
					MAR:                run.Metrics.MAR,
					Trades:             run.Metrics.Trades,
					Assessment:         assessment,
				})
			}
		}
	}
	if summary.WorstCaseROI == math.MaxFloat64 {
		summary.WorstCaseROI = 0
		summary.WorstCaseMAR = 0
	}
	summary.BreakevenBoundaryHint = "no robust positive region under fixed joint grid"
	if summary.RobustRegionCount > 0 {
		summary.BreakevenBoundaryHint = "some fixed grid points remain non-negative; no parameter selection performed"
	}
	blockers := make([]string, 0)
	if summary.FailCount > len(grid)/2 {
		blockers = append(blockers, "joint_cost_latency_fragility")
	}
	return JointStressReport{
		Module:               "shorttcn_model_lab",
		Symbol:               cfg.Symbol,
		Interval:             cfg.Timeframe,
		GeneratedAt:          generated,
		FrozenBaselineSHA256: baselineHash,
		Grid:                 grid,
		Summary:              summary,
		Blockers:             blockers,
		ProductionEnabled:    false,
		PromoteAllowed:       false,
		ShadowOnly:           true,
		IsDeepModel:          false,
		DiagnosticsOnly:      true,
		ValidationOnly:       true,
		Verdict:              "research",
	}
}

func BuildRiskFilterAuditReport(bars []PriceBar, result PipelineResult, baselineHash, generated string) RiskFilterAuditReport {
	cfg := result.Config.Normalize()
	groups := featureGroups(result.ModelBundle.FeatureSchema)
	var riskGroup FeatureGroup
	for _, group := range groups {
		if group.Name == "risk_filter_features" {
			riskGroup = group
			break
		}
	}
	report := RiskFilterAuditReport{
		Module:               "shorttcn_model_lab",
		Symbol:               cfg.Symbol,
		Interval:             cfg.Timeframe,
		GeneratedAt:          generated,
		FrozenBaselineSHA256: baselineHash,
		RiskFilterFeatures:   append([]string(nil), riskGroup.Features...),
		Status:               "pass",
		ProductionEnabled:    false,
		PromoteAllowed:       false,
		ShadowOnly:           true,
		IsDeepModel:          false,
		DiagnosticsOnly:      true,
		ValidationOnly:       true,
		Verdict:              "research",
		Blockers:             make([]string, 0),
	}
	if len(riskGroup.Features) == 0 {
		report.Status = "unknown"
		report.UnknownReason = "feature_schema contains no risk_filter_features group"
		return report
	}
	points, _, err := BuildFeaturePoints(cfg.Symbol, cfg.Timeframe, bars)
	if err != nil {
		report.Status = "unknown"
		report.UnknownReason = err.Error()
		return report
	}
	indexes := featureGroupIndexes(result.ModelBundle.FeatureSchema, riskGroup)
	values := riskGroupValues(points, indexes)
	report.MissingRate = invalidValueRate(values)
	cleanValues := finiteValues(values)
	sort.Float64s(cleanValues)
	report.Distribution = ScoreDistribution{
		Min:    percentile(cleanValues, 0),
		P05:    percentile(cleanValues, 0.05),
		P25:    percentile(cleanValues, 0.25),
		Median: percentile(cleanValues, 0.50),
		P75:    percentile(cleanValues, 0.75),
		P95:    percentile(cleanValues, 0.95),
		Max:    percentile(cleanValues, 1),
	}
	report.FutureReturnBuckets = riskFilterBuckets(bars, points, values)
	report.TradeTriggerDependency = riskFilterTradeDependency(bars, result, values)
	report.Baselines = riskFilterBaselines(bars, result, riskGroup, values)
	report.Assessment = assessRiskFilter(result.ReplayReport.ReplaySummary.ROI, report.Baselines)
	if report.Assessment.PossibleRuleDominance {
		report.Blockers = appendUnique(report.Blockers, "risk_filter_rule_dominance")
	}
	if containsString(report.Assessment.Notes, "shuffled risk filter retains material replay ROI") {
		report.Blockers = appendUnique(report.Blockers, "weak_feature_specificity")
	}
	if report.Assessment.PossibleRuleDominance || report.Assessment.PossibleOverfit {
		report.Status = "weak"
	}
	return report
}

func WriteValidationArtifacts(outDir string, result PipelineResult) (map[string]string, error) {
	if err := os.MkdirAll(outDir, 0755); err != nil {
		return nil, err
	}
	if result.Validation.Module == "" {
		return nil, errors.New("validation report is required before writing validation artifacts")
	}
	paths := ArtifactPaths(outDir)
	if err := verifyFrozenSources(paths, result.Validation.FrozenBaseline); err != nil {
		return nil, err
	}
	if err := writeValidationFiles(paths, result.Validation); err != nil {
		return nil, err
	}
	if result.Decomposition.Module == "" {
		return nil, errors.New("alpha decomposition report is required before writing validation artifacts")
	}
	if err := writeJSON(paths["alpha_decomposition"], result.Decomposition); err != nil {
		return nil, err
	}
	if result.GoNoGo.Module == "" {
		return nil, errors.New("research go/no-go report is required before writing validation artifacts")
	}
	if err := writeJSON(paths["go_no_go"], result.GoNoGo); err != nil {
		return nil, err
	}
	manifest, err := buildArtifactManifest(paths, result)
	if err != nil {
		return nil, err
	}
	if err := writeJSON(paths["manifest"], manifest); err != nil {
		return nil, err
	}
	out := make(map[string]string, len(paths))
	for key, value := range paths {
		out[key] = filepath.ToSlash(value)
	}
	return out, nil
}

func WriteValidationCompareReport(rootDir, symbol string, intervals []string) (ValidationCompareReport, error) {
	if err := os.MkdirAll(rootDir, 0755); err != nil {
		return ValidationCompareReport{}, err
	}
	report, err := BuildValidationCompareReport(rootDir, symbol, intervals)
	if err != nil {
		return ValidationCompareReport{}, err
	}
	if err := writeJSON(ValidationCompareReportPath(rootDir), report); err != nil {
		return ValidationCompareReport{}, err
	}
	if err := writeValidationCompareManifest(rootDir, report); err != nil {
		return ValidationCompareReport{}, err
	}
	return report, nil
}

func BuildValidationCompareReport(rootDir, symbol string, intervals []string) (ValidationCompareReport, error) {
	if len(intervals) == 0 {
		intervals = []string{"1h", "4h"}
	}
	reports := make(map[string]ValidationReport, len(intervals))
	missing := make([]string, 0)
	for _, interval := range intervals {
		var report ValidationReport
		path := filepath.Join(rootDir, interval, "short_validation_report.json")
		if err := ReadJSON(path, &report); err != nil {
			if errors.Is(err, os.ErrNotExist) {
				missing = append(missing, filepath.ToSlash(path))
				continue
			}
			return ValidationCompareReport{}, err
		}
		reports[interval] = report
	}
	blockers := BasePromotionBlockers()
	for _, report := range reports {
		for _, blocker := range report.ValidationBlockers {
			blockers = appendUnique(blockers, blocker)
		}
	}
	if len(missing) > 0 {
		blockers = appendUnique(blockers, "validation_partial_missing_data")
	}
	comparison := ValidationComparison{
		BetterOOSHoldout:               compareValidationMetric(reports, func(r ValidationReport) float64 { return r.OOSHoldout.ROIDeltaVsFlat }, true),
		BetterSplitRobustness:          compareValidationMetric(reports, splitRobustnessScore, true),
		BetterExecutionDelayRobustness: compareValidationMetric(reports, executionDelayScore, true),
		BetterThresholdStability:       compareValidationMetric(reports, thresholdStabilityScore, true),
		BetterJointStressResilience: compareValidationMetric(reports, func(r ValidationReport) float64 {
			return float64(r.JointStress.Summary.RobustRegionCount - r.JointStress.Summary.FragileRegionCount)
		}, true),
		LowerRiskFilterDependency: compareValidationMetric(reports, riskFilterDependencyScore, false),
		FewerTemporalIntegrityWarnings: compareValidationMetric(reports, func(r ValidationReport) float64 {
			return float64(len(r.TemporalIntegrity.Warnings) + len(r.TemporalIntegrity.UnknownItems))
		}, false),
	}
	return ValidationCompareReport{
		Module:            "shorttcn_model_lab",
		Symbol:            symbol,
		Intervals:         append([]string(nil), intervals...),
		GeneratedAt:       time.Now().UTC().Format(time.RFC3339),
		ProductionEnabled: false,
		PromoteAllowed:    false,
		ShadowOnly:        true,
		IsDeepModel:       false,
		DiagnosticsOnly:   true,
		ValidationOnly:    true,
		Verdict:           "research",
		MissingArtifacts:  missing,
		Comparison:        comparison,
		ResearchConclusion: ValidationResearchConclusion{
			PrimaryResearchSubject:   "4h",
			OneHourRole:              "weak_or_negative_evidence",
			ProductionRecommendation: "do_not_produce",
			NextResearchFocus:        []string{"risk_filter_dependency_audit", "execution_delay_sensitivity", "cross_symbol_shadow_evidence"},
		},
		PromotionBlockers: blockers,
	}, nil
}

func BuildMultiSymbolValidationReport(requested []string, interval string, barsBySymbol map[string][]PriceBar, minRows int) MultiSymbolValidationReport {
	interval = strings.ToLower(strings.TrimSpace(interval))
	if interval == "" {
		interval = "4h"
	}
	metrics := make([]MultiSymbolMetric, 0, len(requested))
	available := make([]string, 0, len(requested))
	missing := make([]string, 0)
	blockers := BasePromotionBlockers()
	for _, raw := range requested {
		symbol := strings.ToUpper(strings.TrimSpace(raw))
		if symbol == "" {
			continue
		}
		bars := normalizeBars(symbol, interval, barsBySymbol[symbol])
		if len(bars) < minRows {
			missing = append(missing, symbol)
			continue
		}
		cfg := DefaultConfig(interval)
		cfg.Symbol = symbol
		result, err := RunPipeline(symbol, interval, bars, cfg)
		if err != nil {
			missing = append(missing, symbol)
			continue
		}
		available = append(available, symbol)
		metrics = append(metrics, MultiSymbolMetric{
			Symbol:            symbol,
			Rows:              len(bars),
			ReplayROI:         result.ReplayReport.ReplaySummary.ROI,
			MaxDrawdown:       result.ReplayReport.ReplaySummary.MaxDD,
			MAR:               result.ReplayReport.ReplaySummary.MAR,
			Trades:            result.ReplayReport.ReplaySummary.Trades,
			WFOMeanDelta:      result.WFOReport.MeanROIDelta,
			CostX2ROI:         result.CostStress.Runs["fee_slippage_x2"].Metrics.ROI,
			CostX3ROI:         result.CostStress.Runs["fee_slippage_x3"].Metrics.ROI,
			ScoreMonotonicity: result.Diagnostics.ScoreDiagnostics.Calibration.MonotonicityHint,
			Verdict:           "research",
		})
	}
	aggregate := aggregateMultiSymbol(metrics)
	status := "complete"
	if len(missing) > 0 {
		status = "partial_missing_data"
		blockers = appendUnique(blockers, "validation_partial_missing_data")
	}
	if len(metrics) > 1 && aggregate.NegativeSymbols > aggregate.PositiveSymbols {
		blockers = appendUnique(blockers, "weak_cross_symbol_generalization")
	}
	return MultiSymbolValidationReport{
		Module:            "shorttcn_model_lab",
		GeneratedAt:       time.Now().UTC().Format(time.RFC3339),
		RequestedSymbols:  append([]string(nil), requested...),
		AvailableSymbols:  available,
		MissingSymbols:    missing,
		Interval:          interval,
		Status:            status,
		FrozenPolicy:      frozenPolicy(),
		PerSymbolMetrics:  metrics,
		Aggregate:         aggregate,
		Blockers:          blockers,
		ProductionEnabled: false,
		PromoteAllowed:    false,
		ShadowOnly:        true,
		IsDeepModel:       false,
		DiagnosticsOnly:   true,
		ValidationOnly:    true,
		Verdict:           "research",
	}
}

func WriteMultiSymbolValidationReport(outDir string, report MultiSymbolValidationReport) error {
	if err := os.MkdirAll(outDir, 0755); err != nil {
		return err
	}
	if err := writeJSON(MultiSymbolValidationReportPath(outDir), report); err != nil {
		return err
	}
	hash, err := fileSHA256(MultiSymbolValidationReportPath(outDir))
	if err != nil {
		return fmt.Errorf("hash artifact %s: %w", filepath.ToSlash(MultiSymbolValidationReportPath(outDir)), err)
	}
	manifest := ArtifactManifest{
		Module:      "shorttcn_model_lab",
		Symbol:      strings.Join(report.RequestedSymbols, ","),
		Interval:    "multisymbol_" + report.Interval,
		GeneratedAt: report.GeneratedAt,
		Artifacts: []ArtifactManifestItem{{
			Name:   MultiSymbolValidationName,
			Path:   filepath.ToSlash(MultiSymbolValidationReportPath(outDir)),
			SHA256: hash,
		}},
		ProductionEnabled: false,
		PromoteAllowed:    false,
		ShadowOnly:        true,
		IsDeepModel:       false,
		Verdict:           "research",
		PromotionBlockers: report.Blockers,
	}
	return writeJSON(filepath.Join(outDir, "artifact_manifest.json"), manifest)
}

func writeValidationFiles(paths map[string]string, validation ValidationReport) error {
	writes := map[string]any{
		"validation":             validation,
		"frozen_baseline":        validation.FrozenBaseline,
		"oos_holdout":            validation.OOSHoldout,
		"split_robustness":       validation.SplitRobustness,
		"execution_delay":        validation.ExecutionDelay,
		"temporal_integrity":     validation.TemporalIntegrity,
		"threshold_perturbation": validation.ThresholdPerturbation,
		"joint_stress":           validation.JointStress,
		"risk_filter_audit":      validation.RiskFilterAudit,
	}
	for key, value := range writes {
		if err := writeJSON(paths[key], value); err != nil {
			return err
		}
	}
	return nil
}

func verifyFrozenSources(paths map[string]string, baseline FrozenBaseline) error {
	required := map[string]string{
		"config_snapshot": baseline.ConfigSHA256,
		"feature_schema":  baseline.FeatureSchemaSHA256,
		"model_bundle":    baseline.ModelSnapshotSHA256,
	}
	for key, expected := range required {
		hash, err := fileSHA256(paths[key])
		if err != nil {
			return fmt.Errorf("frozen source artifact %s: %w", filepath.ToSlash(paths[key]), err)
		}
		if hash != expected {
			return fmt.Errorf("frozen source hash mismatch for %s: got %s want %s", filepath.ToSlash(paths[key]), hash, expected)
		}
	}
	var existing FrozenBaseline
	if err := ReadJSON(paths["frozen_baseline"], &existing); err == nil {
		if existing.ConfigSHA256 != baseline.ConfigSHA256 || existing.FeatureSchemaSHA256 != baseline.FeatureSchemaSHA256 || existing.ModelSnapshotSHA256 != baseline.ModelSnapshotSHA256 {
			return fmt.Errorf("existing frozen baseline hash mismatch at %s", filepath.ToSlash(paths["frozen_baseline"]))
		}
	} else if err != nil && !errors.Is(err, os.ErrNotExist) {
		return err
	}
	return nil
}

func verifyExistingFrozenBaseline(path string, baseline FrozenBaseline) error {
	var existing FrozenBaseline
	if err := ReadJSON(path, &existing); err == nil {
		if existing.ConfigSHA256 != baseline.ConfigSHA256 || existing.FeatureSchemaSHA256 != baseline.FeatureSchemaSHA256 || existing.ModelSnapshotSHA256 != baseline.ModelSnapshotSHA256 {
			return fmt.Errorf("existing frozen baseline hash mismatch at %s", filepath.ToSlash(path))
		}
		return nil
	} else if err != nil && !errors.Is(err, os.ErrNotExist) {
		return err
	}
	return nil
}

func jsonValueSHA256(value any) (string, error) {
	raw, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return "", err
	}
	sum := sha256.Sum256(append(raw, '\n'))
	return hex.EncodeToString(sum[:]), nil
}

func frozenPolicy() FrozenPolicy {
	return FrozenPolicy{
		NoParameterSelection: true,
		NoAutoTuning:         true,
		NoConfigWriteback:    true,
		ExistingConfigOnly:   true,
	}
}

func evaluateTrainTestSplit(allBars, trainBars, testBars []PriceBar, cfg Config, testStartIdx, testEndIdx int) (replayRun, BaselineReport, ControlsReport, CostStressReport, bool) {
	dataset, err := BuildDataset(cfg.Symbol, cfg.Timeframe, trainBars, cfg)
	if err != nil || len(dataset.Rows) < 2 {
		return replayRun{}, BaselineReport{}, ControlsReport{}, CostStressReport{}, false
	}
	bundle, err := TrainBundle(dataset, TrainerConfig{TrainRatio: cfg.TrainRatio})
	if err != nil {
		return replayRun{}, BaselineReport{}, ControlsReport{}, CostStressReport{}, false
	}
	contextStart := testStartIdx - cfg.InputLength + 1
	if contextStart < 0 {
		contextStart = 0
	}
	contextBars := append([]PriceBar(nil), allBars[contextStart:testEndIdx+1]...)
	_, points, err := BuildInferenceDataset(cfg.Symbol, cfg.Timeframe, contextBars, cfg)
	if err != nil {
		return replayRun{}, BaselineReport{}, ControlsReport{}, CostStressReport{}, false
	}
	scores, err := PredictScoreSeries(bundle, points)
	if err != nil {
		return replayRun{}, BaselineReport{}, ControlsReport{}, CostStressReport{}, false
	}
	testScores := filterScoresByExecution(scores, testBars[0].OpenTime, testBars[len(testBars)-1].OpenTime)
	run, _ := runReplay(testBars, testScores, cfg)
	baselines := BuildBaselines(testBars, cfg)
	controls := BuildControls(testBars, testScores, run.Metrics, cfg)
	cost := BuildCostStress(testBars, testScores, cfg)
	return run, baselines, controls, cost, true
}

type splitWindow struct {
	trainStart int
	trainEnd   int
	testStart  int
	testEnd    int
}

func anchoredSplitWindows(n int) []splitWindow {
	out := make([]splitWindow, 0)
	testSize := maxInt(12, n/12)
	for trainEnd := n / 2; trainEnd+testSize < n; trainEnd += testSize {
		out = append(out, splitWindow{trainStart: 0, trainEnd: trainEnd, testStart: trainEnd + 1, testEnd: trainEnd + testSize})
		if len(out) >= 8 {
			break
		}
	}
	return out
}

func rollingSplitWindows(n int) []splitWindow {
	out := make([]splitWindow, 0)
	trainSize := maxInt(24, n/2)
	testSize := maxInt(12, n/10)
	for start := 0; start+trainSize+testSize < n; start += testSize {
		out = append(out, splitWindow{trainStart: start, trainEnd: start + trainSize - 1, testStart: start + trainSize, testEnd: start + trainSize + testSize - 1})
		if len(out) >= 8 {
			break
		}
	}
	return out
}

func recentOnlySplitWindows(n int) []splitWindow {
	out := make([]splitWindow, 0)
	start := n * 55 / 100
	trainSize := maxInt(24, n/5)
	testSize := maxInt(12, n/15)
	for cursor := start; cursor+trainSize+testSize < n; cursor += testSize {
		out = append(out, splitWindow{trainStart: cursor, trainEnd: cursor + trainSize - 1, testStart: cursor + trainSize, testEnd: cursor + trainSize + testSize - 1})
		if len(out) >= 5 {
			break
		}
	}
	return out
}

func buildSplitSummary(name string, windows []splitWindow, bars []PriceBar, cfg Config) SplitValidationSummary {
	deltas := make([]float64, 0, len(windows))
	trades := make([]float64, 0, len(windows))
	x2 := make([]float64, 0, len(windows))
	x3 := make([]float64, 0, len(windows))
	positive := 0
	worstTrades := math.MaxInt
	for _, window := range windows {
		if window.trainEnd <= window.trainStart || window.testEnd <= window.testStart || window.testEnd >= len(bars) {
			continue
		}
		trainBars := append([]PriceBar(nil), bars[window.trainStart:window.trainEnd+1]...)
		testBars := append([]PriceBar(nil), bars[window.testStart:window.testEnd+1]...)
		if len(trainBars) < cfg.InputLength+cfg.MaxHoldBars+2 || len(testBars) < 3 {
			continue
		}
		run, baselines, _, cost, ok := evaluateTrainTestSplit(bars, trainBars, testBars, cfg, window.testStart, window.testEnd)
		if !ok {
			continue
		}
		delta := run.Metrics.ROI - baselines.Runs["flat"].ROI
		deltas = append(deltas, delta)
		trades = append(trades, float64(run.Metrics.Trades))
		x2 = append(x2, cost.Runs["fee_slippage_x2"].Metrics.ROI)
		x3 = append(x3, cost.Runs["fee_slippage_x3"].Metrics.ROI)
		if delta > 0 {
			positive++
		}
		if run.Metrics.Trades < worstTrades {
			worstTrades = run.Metrics.Trades
		}
	}
	if worstTrades == math.MaxInt {
		worstTrades = 0
	}
	mean, std := meanStd(deltas)
	best, worst := 0.0, 0.0
	if len(deltas) > 0 {
		best, worst = deltas[0], deltas[0]
		for _, value := range deltas {
			best = math.Max(best, value)
			worst = math.Min(worst, value)
		}
	}
	assessment := "unknown"
	if len(deltas) > 0 {
		ratio := safeDiv(float64(positive), float64(len(deltas)))
		if ratio >= 0.60 && mean > 0 && average(x2) >= 0 {
			assessment = "pass"
		} else if ratio >= 0.45 || mean > 0 {
			assessment = "weak"
		} else {
			assessment = "fail"
		}
	}
	return SplitValidationSummary{
		SplitName:            name,
		FoldCount:            len(deltas),
		PositiveFolds:        positive,
		NegativeFolds:        len(deltas) - positive,
		MeanROIDeltaVsFlat:   mean,
		MedianROIDeltaVsFlat: median(deltas),
		StdROIDelta:          std,
		WorstFoldDelta:       worst,
		BestFoldDelta:        best,
		MeanTrades:           average(trades),
		WorstFoldTrades:      worstTrades,
		CostX2MeanROI:        average(x2),
		CostX3MeanROI:        average(x3),
		Assessment:           assessment,
	}
}

func replayWithDelayAndCost(bars []PriceBar, scores []ScorePoint, cfg Config, delay int, feeMultiplier, slippageMultiplier float64) replayRun {
	stressed := cfg.Normalize()
	stressed.Replay.FeeRate *= feeMultiplier
	stressed.Replay.Slippage *= slippageMultiplier
	delayed := applyExecutionDelay(scores, bars, delay)
	run, _ := runReplay(bars, delayed, stressed)
	return run
}

func applyExecutionDelay(scores []ScorePoint, bars []PriceBar, delay int) []ScorePoint {
	if delay <= 0 {
		return append([]ScorePoint(nil), scores...)
	}
	indexByTime := make(map[int64]int, len(bars))
	for i, bar := range bars {
		indexByTime[bar.OpenTime] = i
	}
	out := make([]ScorePoint, 0, len(scores))
	for _, score := range scores {
		idx, ok := indexByTime[score.ExecutionBarTime]
		if !ok {
			continue
		}
		idx += delay
		if idx >= len(bars) {
			continue
		}
		score.ExecutionBarTime = bars[idx].OpenTime
		score.ExecutionLagBars += delay
		out = append(out, score)
	}
	return out
}

func riskGroupValues(points []FeaturePoint, indexes []int) []float64 {
	values := make([]float64, len(points))
	for i, point := range points {
		sum := 0.0
		count := 0
		for _, idx := range indexes {
			if idx >= 0 && idx < len(point.Values) {
				value := point.Values[idx]
				if !math.IsNaN(value) && !math.IsInf(value, 0) {
					sum += value
					count++
				}
			}
		}
		if count == 0 {
			values[i] = math.NaN()
		} else {
			values[i] = sum / float64(count)
		}
	}
	return values
}

func riskFilterBuckets(bars []PriceBar, points []FeaturePoint, values []float64) []RiskFilterBucket {
	rows := make([]struct {
		value float64
		ret   float64
	}, 0, len(values))
	indexByTime := make(map[int64]int, len(bars))
	for i, bar := range bars {
		indexByTime[bar.OpenTime] = i
	}
	for i, value := range values {
		if math.IsNaN(value) || math.IsInf(value, 0) || i >= len(points) {
			continue
		}
		idx, ok := indexByTime[points[i].OpenTime]
		if !ok || idx+1 >= len(bars) {
			continue
		}
		rows = append(rows, struct {
			value float64
			ret   float64
		}{value: value, ret: safeDiv(bars[idx+1].Open, bars[idx].Open) - 1})
	}
	sort.Slice(rows, func(i, j int) bool { return rows[i].value < rows[j].value })
	out := make([]RiskFilterBucket, 0, 5)
	for b := 0; b < 5; b++ {
		start := b * len(rows) / 5
		end := (b + 1) * len(rows) / 5
		if start >= end {
			continue
		}
		returns := make([]float64, 0, end-start)
		hits := 0
		for _, row := range rows[start:end] {
			returns = append(returns, row.ret)
			if row.ret > 0 {
				hits++
			}
		}
		out = append(out, RiskFilterBucket{
			Bucket:            fmt.Sprintf("p%02d_p%02d", b*20, (b+1)*20),
			Count:             len(returns),
			ValueMin:          rows[start].value,
			ValueMax:          rows[end-1].value,
			MeanForwardReturn: average(returns),
			HitRate:           safeDiv(float64(hits), float64(len(returns))),
		})
	}
	return out
}

func riskFilterTradeDependency(bars []PriceBar, result PipelineResult, values []float64) RiskFilterTriggerDependency {
	clean := finiteValues(values)
	sort.Float64s(clean)
	threshold := percentile(clean, 0.5)
	valueByTime := riskValueByTime(bars, values)
	onTrades, offTrades := 0, 0
	for _, trade := range result.ReplayReport.Trades {
		if valueByTime[trade.Time] >= threshold {
			onTrades++
		} else {
			offTrades++
		}
	}
	onROI, offROI := segmentedReplayROIByRisk(bars, result, valueByTime, threshold)
	return RiskFilterTriggerDependency{
		TradesWhenFilterOn:  onTrades,
		TradesWhenFilterOff: offTrades,
		ROIWhenFilterOn:     onROI,
		ROIWhenFilterOff:    offROI,
	}
}

func riskFilterBaselines(bars []PriceBar, result PipelineResult, group FeatureGroup, values []float64) RiskFilterBaselines {
	clean := finiteValues(values)
	sort.Float64s(clean)
	threshold := percentile(clean, 0.5)
	valueByTime := riskValueByTime(bars, values)
	riskOnlyScores := make([]ScorePoint, 0, len(result.ScoreSeries))
	for _, score := range result.ScoreSeries {
		if valueByTime[score.ExecutionBarTime] < threshold {
			score.ShortTargetPosition = 0
			score.ShortAction = ActionFlat
			score.ShortRiskScore = 90
		}
		riskOnlyScores = append(riskOnlyScores, score)
	}
	riskOnly, _ := runReplay(bars, riskOnlyScores, result.Config)
	points, _, err := BuildFeaturePoints(result.Config.Symbol, result.Config.Timeframe, bars)
	if err != nil {
		return RiskFilterBaselines{RiskFilterOnlyROI: riskOnly.Metrics.ROI}
	}
	masked := result.ModelBundle
	for _, idx := range featureGroupIndexes(result.ModelBundle.FeatureSchema, group) {
		if idx >= 0 && idx < len(masked.Weights) {
			masked.Weights[idx] = 0
		}
	}
	maskedScores, err := PredictScoreSeries(masked, points)
	if err != nil {
		return RiskFilterBaselines{RiskFilterOnlyROI: riskOnly.Metrics.ROI}
	}
	noRisk, _ := runReplay(bars, maskedScores, result.Config)
	permuted := permuteFeatureGroup(points, result.ModelBundle.FeatureSchema, group, 4242)
	permutedScores, err := PredictScoreSeries(result.ModelBundle, permuted)
	if err != nil {
		return RiskFilterBaselines{RiskFilterOnlyROI: riskOnly.Metrics.ROI, NoRiskFilterROI: noRisk.Metrics.ROI}
	}
	shuffled, _ := runReplay(bars, permutedScores, result.Config)
	return RiskFilterBaselines{
		RiskFilterOnlyROI:     riskOnly.Metrics.ROI,
		NoRiskFilterROI:       noRisk.Metrics.ROI,
		ShuffledRiskFilterROI: shuffled.Metrics.ROI,
	}
}

func assessRiskFilter(fullROI float64, baselines RiskFilterBaselines) RiskFilterAssessment {
	notes := make([]string, 0)
	dependency := "low"
	possibleRuleDominance := false
	possibleOverfit := false
	if fullROI > 0 && baselines.NoRiskFilterROI < fullROI*0.40 {
		dependency = "high"
		possibleOverfit = true
		notes = append(notes, "no-risk-filter baseline loses most replay ROI")
	}
	if fullROI > 0 && baselines.RiskFilterOnlyROI > fullROI*0.60 {
		dependency = "high"
		possibleRuleDominance = true
		notes = append(notes, "risk-filter-only baseline retains material replay ROI")
	}
	if fullROI > 0 && baselines.ShuffledRiskFilterROI > fullROI*0.50 {
		possibleOverfit = true
		notes = append(notes, "shuffled risk filter retains material replay ROI")
	}
	if dependency != "high" && math.Abs(fullROI-baselines.NoRiskFilterROI) > 0.10 {
		dependency = "medium"
	}
	if len(notes) == 0 {
		notes = append(notes, "risk filter dependency is observable but not dominant under this quick audit")
	}
	return RiskFilterAssessment{
		DependencyLevel:       dependency,
		PossibleRuleDominance: possibleRuleDominance,
		PossibleOverfit:       possibleOverfit,
		Notes:                 notes,
	}
}

func validationBlockers(result PipelineResult, oos OOSHoldoutReport, split SplitRobustnessReport, delay ExecutionDelayReport, temporal TemporalIntegrityReport, threshold ThresholdPerturbationReport, joint JointStressReport, risk RiskFilterAuditReport) []string {
	blockers := BasePromotionBlockers()
	blockers = appendUnique(blockers, "validation_only_no_parameter_selection")
	blockers = appendUnique(blockers, "frozen_baseline_no_config_writeback")
	for _, source := range [][]string{result.Verdict.PromotionBlockers, oos.Blockers, split.Blockers, delay.Blockers, temporal.BlockersToAdd, threshold.Blockers, joint.Blockers, risk.Blockers} {
		for _, blocker := range source {
			blockers = appendUnique(blockers, blocker)
		}
	}
	return blockers
}

func writeValidationCompareManifest(rootDir string, report ValidationCompareReport) error {
	hash, err := fileSHA256(ValidationCompareReportPath(rootDir))
	if err != nil {
		return fmt.Errorf("hash artifact %s: %w", filepath.ToSlash(ValidationCompareReportPath(rootDir)), err)
	}
	manifest := ArtifactManifest{
		Module:      "shorttcn_model_lab",
		Symbol:      report.Symbol,
		Interval:    "compare",
		GeneratedAt: report.GeneratedAt,
		Artifacts: []ArtifactManifestItem{{
			Name:   ValidationCompareReportName,
			Path:   filepath.ToSlash(ValidationCompareReportPath(rootDir)),
			SHA256: hash,
		}},
		ProductionEnabled: false,
		PromoteAllowed:    false,
		ShadowOnly:        true,
		IsDeepModel:       false,
		Verdict:           "research",
		PromotionBlockers: report.PromotionBlockers,
	}
	return writeJSON(ValidationCompareManifestPath(rootDir), manifest)
}

func assessOOS(report OOSHoldoutReport) string {
	if report.HoldoutRows == 0 {
		return "unknown"
	}
	if report.Trades < 5 {
		return "weak"
	}
	if report.ROIDeltaVsFlat > 0 && report.CostX2ROI >= 0 {
		return "pass"
	}
	if report.HoldoutROI > -0.02 || report.ROIDeltaVsFlat > 0 {
		return "weak"
	}
	return "fail"
}

func assessMetric(roi, mar float64) string {
	if roi >= 0 && mar >= 0 {
		return "pass"
	}
	if roi > -0.05 {
		return "weak"
	}
	return "fail"
}

func equityReturnConcentration(curve []EquityPoint) float64 {
	returns := equityReturns(curve)
	positive := make([]float64, 0, len(returns))
	total := 0.0
	for _, ret := range returns {
		if ret > 0 {
			positive = append(positive, ret)
			total += ret
		}
	}
	sort.Slice(positive, func(i, j int) bool { return positive[i] > positive[j] })
	return topShare(positive, total, 0.10)
}

func checkFeatureLabelTiming(rows []DatasetRow, bars []PriceBar) string {
	for _, row := range rows {
		if row.WindowEndIndex < 0 || row.WindowEndIndex >= len(bars) {
			return "fail"
		}
		if bars[row.WindowEndIndex].OpenTime > row.OpenTime {
			return "fail"
		}
	}
	return "pass"
}

func checkLabelHorizon(rows []DatasetRow, bars []PriceBar, cfg Config) string {
	for _, row := range rows {
		if row.WindowEndIndex+cfg.MaxHoldBars >= len(bars) {
			return "fail"
		}
	}
	return "pass"
}

func checkWFOTemporalOrder(wfo WFOReport) string {
	if len(wfo.Folds) == 0 {
		return "unknown"
	}
	for _, fold := range wfo.Folds {
		if fold.TrainEnd >= fold.TestStart {
			return "fail"
		}
	}
	return "pass"
}

func checkWFOEmbargo(wfo WFOReport) string {
	if len(wfo.Folds) == 0 {
		return "unknown"
	}
	for _, fold := range wfo.Folds {
		if fold.TrainEffectiveEndAfterPurge >= fold.TestStart {
			return "fail"
		}
	}
	return "pass"
}

func checkScoreTimestampOrder(scores []ScorePoint) string {
	if len(scores) == 0 {
		return "unknown"
	}
	for _, score := range scores {
		if score.AsOfBarTime > score.BarTime || score.BarTime > score.ExecutionBarTime {
			return "fail"
		}
	}
	return "pass"
}

func checkReplayExecutionOrder(scores []ScorePoint) string {
	if len(scores) == 0 {
		return "unknown"
	}
	for _, score := range scores {
		if score.ExecutionLagBars < 1 || score.ExecutionBarTime < score.BarTime {
			return "fail"
		}
	}
	return "pass"
}

func checkBarTimeOrder(bars []PriceBar) (bool, bool) {
	seen := make(map[int64]struct{}, len(bars))
	duplicate := false
	monotonic := true
	for i, bar := range bars {
		if _, ok := seen[bar.OpenTime]; ok {
			duplicate = true
		}
		seen[bar.OpenTime] = struct{}{}
		if i > 0 && bar.OpenTime <= bars[i-1].OpenTime {
			monotonic = false
		}
	}
	return duplicate, monotonic
}

func missingGapSummary(bars []PriceBar) MissingGapSummary {
	if len(bars) < 3 {
		return MissingGapSummary{}
	}
	gaps := make([]float64, 0, len(bars)-1)
	for i := 1; i < len(bars); i++ {
		gaps = append(gaps, float64(bars[i].OpenTime-bars[i-1].OpenTime))
	}
	sort.Float64s(gaps)
	expected := int64(percentile(gaps, 0.5))
	summary := MissingGapSummary{ExpectedGapMS: expected}
	for i := 1; i < len(bars); i++ {
		gap := bars[i].OpenTime - bars[i-1].OpenTime
		if gap == 0 {
			summary.ZeroGaps++
		}
		if expected > 0 && gap > expected*3/2 {
			summary.LargeGaps++
		}
	}
	return summary
}

func splitTemporalItems(items []TemporalIntegrityItem) ([]TemporalIntegrityItem, []TemporalIntegrityItem) {
	failed := make([]TemporalIntegrityItem, 0)
	unknown := make([]TemporalIntegrityItem, 0)
	for _, item := range items {
		switch item.Status {
		case "fail":
			failed = append(failed, item)
		case "unknown":
			unknown = append(unknown, item)
		}
	}
	return failed, unknown
}

func temporalBlockerFor(name string) string {
	switch name {
	case "duplicate_timestamps":
		return "duplicate_timestamps_detected"
	case "non_monotonic_timestamps":
		return "non_monotonic_timestamps"
	case "wfo_embargo_gap":
		return "insufficient_embargo_gap"
	case "wfo_train_end_before_test_start":
		return "train_test_overlap_detected"
	default:
		return "possible_time_leakage"
	}
}

func invalidValueRate(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	invalid := 0
	for _, value := range values {
		if math.IsNaN(value) || math.IsInf(value, 0) {
			invalid++
		}
	}
	return safeDiv(float64(invalid), float64(len(values)))
}

func finiteValues(values []float64) []float64 {
	out := make([]float64, 0, len(values))
	for _, value := range values {
		if !math.IsNaN(value) && !math.IsInf(value, 0) {
			out = append(out, value)
		}
	}
	return out
}

func riskValueByTime(bars []PriceBar, values []float64) map[int64]float64 {
	out := make(map[int64]float64, len(values))
	for i, value := range values {
		if i < len(bars) {
			out[bars[i].OpenTime] = value
		}
	}
	return out
}

func segmentedReplayROIByRisk(bars []PriceBar, result PipelineResult, valueByTime map[int64]float64, threshold float64) (float64, float64) {
	returns := equityReturns(result.ReplayReport.EquityCurve)
	onEquity, offEquity := 1.0, 1.0
	for i, ret := range returns {
		if i >= len(bars) {
			continue
		}
		if valueByTime[bars[i].OpenTime] >= threshold {
			onEquity *= 1 + ret
		} else {
			offEquity *= 1 + ret
		}
	}
	return onEquity - 1, offEquity - 1
}

func containsString(values []string, needle string) bool {
	for _, value := range values {
		if value == needle {
			return true
		}
	}
	return false
}

func compareValidationMetric(reports map[string]ValidationReport, metric func(ValidationReport) float64, higherBetter bool) string {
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

func splitRobustnessScore(report ValidationReport) float64 {
	score := 0.0
	for _, split := range report.SplitRobustness.Splits {
		score += split.MeanROIDeltaVsFlat - split.StdROIDelta
	}
	return safeDiv(score, float64(len(report.SplitRobustness.Splits)))
}

func executionDelayScore(report ValidationReport) float64 {
	if len(report.ExecutionDelay.Grid) == 0 {
		return 0
	}
	worst := math.MaxFloat64
	for _, point := range report.ExecutionDelay.Grid {
		worst = math.Min(worst, point.ReplayROI)
	}
	return worst
}

func thresholdStabilityScore(report ValidationReport) float64 {
	values := make([]float64, 0, len(report.ThresholdPerturbation.Grid))
	for _, point := range report.ThresholdPerturbation.Grid {
		values = append(values, point.ReplayROI)
	}
	_, std := meanStd(values)
	return -std
}

func riskFilterDependencyScore(report ValidationReport) float64 {
	switch report.RiskFilterAudit.Assessment.DependencyLevel {
	case "high":
		return 3
	case "medium":
		return 2
	case "low":
		return 1
	default:
		return 4
	}
}

func aggregateMultiSymbol(metrics []MultiSymbolMetric) MultiSymbolAggregate {
	rois := make([]float64, 0, len(metrics))
	aggregate := MultiSymbolAggregate{}
	bestROI := -math.MaxFloat64
	worstROI := math.MaxFloat64
	for _, metric := range metrics {
		rois = append(rois, metric.ReplayROI)
		if metric.ReplayROI >= 0 {
			aggregate.PositiveSymbols++
		} else {
			aggregate.NegativeSymbols++
		}
		if metric.ReplayROI > bestROI {
			bestROI = metric.ReplayROI
			aggregate.BestSymbol = metric.Symbol
		}
		if metric.ReplayROI < worstROI {
			worstROI = metric.ReplayROI
			aggregate.WorstSymbol = metric.Symbol
		}
	}
	aggregate.MeanROI = average(rois)
	aggregate.MedianROI = median(rois)
	aggregate.CrossSymbolStabilityHint = "unknown"
	if len(metrics) > 0 {
		if aggregate.PositiveSymbols >= aggregate.NegativeSymbols {
			aggregate.CrossSymbolStabilityHint = "weak"
		} else {
			aggregate.CrossSymbolStabilityHint = "fail"
		}
	}
	return aggregate
}
