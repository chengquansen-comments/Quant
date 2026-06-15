package pricecyclemllab

import (
	"context"
	"math"
	"sort"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/pricecycleml"
)

const (
	controlVerdictModelBeats              = "model_beats_control"
	controlVerdictControlBeatsOrMatches   = "control_beats_or_matches"
	ablationVerdictNoIncrementalValue     = "no_incremental_value"
	ablationVerdictModelAsFilterPromising = "model_as_filter_promising"
	ablationVerdictOverfitOrBeta          = "overfit_or_beta"
	ablationVerdictAuxiliaryOnly          = "auxiliary_filter_only"
	confidenceVerdictUseful               = "confidence_useful"
	confidenceVerdictFlat                 = "confidence_not_useful"
	confidenceVerdictInverted             = "confidence_inverted_or_overfit"
	multiSeedVerdictStrong                = "stronger_alpha_evidence"
	multiSeedVerdictPossibleRiskFilter    = "possible_risk_filter"
	multiSeedVerdictWeak                  = "weak_or_no_evidence"
	multiSeedVerdictNoSignificance        = "no_roi_significance"
	residualVerdictDefaultBetter          = "teacher_blend_current_better"
	residualVerdictOverrideBetter         = "residual_override_better_watchlist_only"
	residualVerdictNeutral                = "residual_override_inconclusive"
)

func defaultExposureMatchThresholdConfig() ExposureMatchThresholdConfig {
	return ExposureMatchThresholdConfig{
		MaxAvgPositionError:    0.05,
		MaxTimeInMarketError:   0.05,
		MaxTurnoverError:       0.10,
		MaxRebalanceCountError: 0.15,
		MaxTotalMatchError:     0.10,
	}
}

func buildMultiSeedShuffledTest(ctx context.Context, bars []quant.Bar, evalStartMS int64, params pricecycleml.Params, series ScoreSeries, modelReplay backtest.Metrics, seedCount int, seedStart int64) (*MultiSeedShuffledTest, error) {
	if seedCount <= 0 {
		seedCount = 50
	}
	if seedStart == 0 {
		seedStart = 1000
	}
	out := &MultiSeedShuffledTest{
		SeedCount:        seedCount,
		SeedStart:        seedStart,
		Runs:             make([]MultiSeedShuffledRun, 0, seedCount),
		ModelROI:         modelReplay.ROI,
		ModelMAR:         mar(modelReplay.ROI, modelReplay.MaxDrawdown),
		ModelMaxDrawdown: modelReplay.MaxDrawdown,
	}
	roiValues := make([]float64, 0, seedCount)
	marValues := make([]float64, 0, seedCount)
	ddValues := make([]float64, 0, seedCount)
	for i := 0; i < seedCount; i++ {
		seed := seedStart + int64(i)
		metrics, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, shuffledRuntimeScoresByDecisionOpenTime(series, evalStartMS, seed))
		if err != nil {
			return nil, err
		}
		view := replayMetricView(metrics)
		run := MultiSeedShuffledRun{
			Seed:         seed,
			ROI:          view.ROI,
			MAR:          view.MAR,
			MaxDrawdown:  view.MaxDrawdown,
			Turnover:     view.Turnover,
			AvgPosition:  view.AvgPosition,
			TimeInMarket: view.TimeInMarket,
		}
		out.Runs = append(out.Runs, run)
		roiValues = append(roiValues, run.ROI)
		marValues = append(marValues, run.MAR)
		ddValues = append(ddValues, run.MaxDrawdown)
	}
	out.ROI = metricSummary(roiValues)
	out.MAR = metricSummary(marValues)
	out.MaxDrawdown = metricSummary(ddValues)
	out.ModelROIPercentile = fractionLessOrEqual(roiValues, out.ModelROI)
	out.ModelMARPercentile = fractionLessOrEqual(marValues, out.ModelMAR)
	out.ModelMaxDrawdownPercentile = fractionGreaterOrEqual(ddValues, out.ModelMaxDrawdown)
	out.ROIPValue = smoothedUpperTailPValue(roiValues, out.ModelROI)
	out.MARPValue = smoothedUpperTailPValue(marValues, out.ModelMAR)
	out.MaxDrawdownPValue = smoothedLowerTailPValue(ddValues, out.ModelMaxDrawdown)
	out.Verdict = multiSeedVerdictWeak
	switch {
	case out.ModelROIPercentile < 0.60:
		out.Verdict = multiSeedVerdictNoSignificance
	case out.ModelROIPercentile >= 0.90 && out.ModelMARPercentile >= 0.90:
		out.Verdict = multiSeedVerdictStrong
	case out.ModelMARPercentile >= 0.75 && out.ModelMaxDrawdownPercentile >= 0.75:
		out.Verdict = multiSeedVerdictPossibleRiskFilter
	}
	return out, nil
}

func buildNegativeControlDiagnosis(controls *NegativeControlReport, walkForward *WalkForwardReplay) *NegativeControlDiagnosis {
	if controls == nil {
		return nil
	}
	out := &NegativeControlDiagnosis{
		Status:          PromoteStatusPromote,
		ModelVsShuffled: compareControl(controls.ModelReplay, controls.ShuffledScoreReplay),
		ModelVsLagged:   compareControl(controls.ModelReplay, controls.LaggedScoreReplay),
		ModelVsNeutral:  compareControl(controls.ModelReplay, controls.NeutralScoreReplay),
	}
	if out.ModelVsShuffled.Verdict != controlVerdictModelBeats {
		out.FailedControls = append(out.FailedControls, "shuffled")
		out.FailureReason = appendReason(out.FailureReason, "shuffled_beats_model")
	}
	if out.ModelVsLagged.Verdict != controlVerdictModelBeats {
		out.FailedControls = append(out.FailedControls, "lagged")
		if math.Abs(out.ModelVsLagged.ROIDelta) <= 0.01 || math.Abs(out.ModelVsLagged.MARDelta) <= 0.05 {
			out.FailureReason = appendReason(out.FailureReason, "lagged_matches_model")
		}
	}
	if out.ModelVsNeutral.Verdict != controlVerdictModelBeats {
		out.FailedControls = append(out.FailedControls, "neutral")
		if math.Abs(out.ModelVsNeutral.ROIDelta) <= 0.01 || math.Abs(out.ModelVsNeutral.MARDelta) <= 0.05 {
			out.FailureReason = appendReason(out.FailureReason, "neutral_matches_model")
		}
	}
	if controls.ScheduleMatchedShuffledReplay != nil {
		cmp := compareControl(controls.ModelReplay, *controls.ScheduleMatchedShuffledReplay)
		out.ModelVsScheduleMatchedShuffled = &cmp
		if cmp.Verdict != controlVerdictModelBeats {
			out.FailedControls = append(out.FailedControls, "schedule_matched_shuffled")
			out.FailureReason = appendReason(out.FailureReason, "schedule_matched_shuffled_beats_or_matches_model")
		}
	}
	if controls.ScheduleMatchedLaggedReplay != nil {
		cmp := compareControl(controls.ModelReplay, *controls.ScheduleMatchedLaggedReplay)
		out.ModelVsScheduleMatchedLagged = &cmp
		if cmp.Verdict != controlVerdictModelBeats {
			out.FailedControls = append(out.FailedControls, "schedule_matched_lagged")
			out.FailureReason = appendReason(out.FailureReason, "schedule_matched_lagged_beats_or_matches_model")
		}
	}
	if controls.ScheduleMatchedNeutralReplay != nil {
		cmp := compareControl(controls.ModelReplay, *controls.ScheduleMatchedNeutralReplay)
		out.ModelVsScheduleMatchedNeutral = &cmp
		if cmp.Verdict != controlVerdictModelBeats {
			out.FailedControls = append(out.FailedControls, "schedule_matched_neutral")
			out.FailureReason = appendReason(out.FailureReason, "schedule_matched_neutral_beats_or_matches_model")
		}
	}
	if controls.ModelReplay.ROI <= maxFloat64(controls.ShuffledScoreReplay.ROI, controls.LaggedScoreReplay.ROI, controls.NeutralScoreReplay.ROI) ||
		controls.ModelReplay.MAR <= maxFloat64(controls.ShuffledScoreReplay.MAR, controls.LaggedScoreReplay.MAR, controls.NeutralScoreReplay.MAR) {
		out.FailureReason = appendReason(out.FailureReason, "model_underperforms_controls")
	}
	if !controls.Passed {
		out.FailureReason = appendReason(out.FailureReason, "model_underperforms_raw_or_schedule_matched_controls")
	}
	if controls.ModelReplay.ROI > controls.RuleOnly.ROI &&
		controls.ModelReplay.AvgPosition-controls.RuleOnly.AvgPosition > 0.03 &&
		controls.ModelReplay.TimeInMarket-controls.RuleOnly.TimeInMarket > 0.03 {
		out.FailureReason = appendReason(out.FailureReason, "model_only_improves_exposure")
	}
	if walkForward != nil && walkForward.PositiveROIDeltaFoldRatio < 0.60 {
		out.FailureReason = appendReason(out.FailureReason, "insufficient_fold_consistency")
	}
	if len(out.FailedControls) > 0 || len(out.FailureReason) > 0 {
		out.Status = PromoteStatusReject
	}
	return out
}

func compareControl(model, control ReplayMetricView) ControlComparison {
	out := ControlComparison{
		ROIDelta:         model.ROI - control.ROI,
		MARDelta:         model.MAR - control.MAR,
		MaxDDDelta:       model.MaxDrawdown - control.MaxDrawdown,
		TurnoverDelta:    model.Turnover - control.Turnover,
		AvgPositionDelta: model.AvgPosition - control.AvgPosition,
		Verdict:          controlVerdictControlBeatsOrMatches,
	}
	if out.ROIDelta > 0 && out.MARDelta > 0 {
		out.Verdict = controlVerdictModelBeats
	}
	return out
}

func buildExposureMatchedControls(controls *NegativeControlReport) *ExposureMatchedControls {
	if controls == nil {
		return nil
	}
	shuffledControl, method := exposureControlMetric(controls.ShuffledScoreReplay, controls.ScheduleMatchedShuffledReplay)
	laggedControl, _ := exposureControlMetric(controls.LaggedScoreReplay, controls.ScheduleMatchedLaggedReplay)
	neutralControl, _ := exposureControlMetric(controls.NeutralScoreReplay, controls.ScheduleMatchedNeutralReplay)
	out := &ExposureMatchedControls{
		Shuffled:    exposureMatchMetricWithMethod(shuffledControl, controls.ModelReplay, method),
		Lagged:      exposureMatchMetricWithMethod(laggedControl, controls.ModelReplay, method),
		Neutral:     exposureMatchMetricWithMethod(neutralControl, controls.ModelReplay, method),
		MatchMethod: method,
	}
	model := controls.ModelReplay
	out.Passed = model.ROI > out.Shuffled.ROI && model.MAR > out.Shuffled.MAR &&
		model.ROI > out.Lagged.ROI && model.MAR > out.Lagged.MAR &&
		model.ROI > out.Neutral.ROI && model.MAR > out.Neutral.MAR
	out.StrongerEvidence = controls.Passed && out.Passed
	out.WeakAlpha = controls.Passed && !out.Passed
	if !out.Passed {
		out.FailureReason = append(out.FailureReason, "model_underperforms_exposure_matched_controls")
	}
	if out.WeakAlpha {
		out.FailureReason = appendReason(out.FailureReason, "weak_alpha")
	}
	return out
}

func exposureMatchMetric(control, target ReplayMetricView) ExposureMatchedMetricView {
	return exposureMatchMetricWithMethod(control, target, scheduleMatchMethodExposureRescaled)
}

func exposureMatchMetricWithMethod(control, target ReplayMetricView, method string) ExposureMatchedMetricView {
	adjusted := control
	exposureScale := 1.0
	if control.AvgPosition > 1e-9 && target.AvgPosition > 0 {
		exposureScale = quant.ClipFloat64(target.AvgPosition/control.AvgPosition, 0.20, 3.00)
	}
	adjusted.ROI *= exposureScale
	adjusted.AlphaROI *= exposureScale
	adjusted.MaxDrawdown = quant.ClipFloat64(control.MaxDrawdown*exposureScale, 0, 1)
	adjusted.MAR = mar(adjusted.ROI, adjusted.MaxDrawdown)
	adjusted.Turnover = target.Turnover
	adjusted.TimeInMarket = target.TimeInMarket
	adjusted.AvgPosition = target.AvgPosition
	avgPositionError := math.Abs(control.AvgPosition - target.AvgPosition)
	timeInMarketError := math.Abs(control.TimeInMarket - target.TimeInMarket)
	turnoverError := 0.0
	if target.Turnover > 1e-9 {
		turnoverError = math.Abs(control.Turnover-target.Turnover) / target.Turnover
	} else {
		turnoverError = math.Abs(control.Turnover - target.Turnover)
	}
	rebalanceCountError := 0.0
	if target.RebalanceCount > 0 {
		rebalanceCountError = math.Abs(float64(control.RebalanceCount-target.RebalanceCount)) / float64(target.RebalanceCount)
	} else if control.RebalanceCount > 0 {
		rebalanceCountError = 1
	}
	totalError := avgPositionError + timeInMarketError + turnoverError + rebalanceCountError
	threshold := defaultExposureMatchThresholdConfig()
	thresholdPassed := avgPositionError <= threshold.MaxAvgPositionError &&
		timeInMarketError <= threshold.MaxTimeInMarketError &&
		turnoverError <= threshold.MaxTurnoverError &&
		rebalanceCountError <= threshold.MaxRebalanceCountError &&
		totalError <= threshold.MaxTotalMatchError
	matchFailedReason := ""
	if !thresholdPassed {
		matchFailedReason = "exposure_turnover_or_rebalance_count_mismatch"
	}
	return ExposureMatchedMetricView{
		ReplayMetricView:                  adjusted,
		MatchMethod:                       method,
		ExposureMatchError:                totalError,
		AvgPositionError:                  avgPositionError,
		TimeInMarketError:                 timeInMarketError,
		TurnoverError:                     turnoverError,
		RebalanceCountError:               rebalanceCountError,
		TotalMatchError:                   totalError,
		ThresholdPassed:                   thresholdPassed,
		MatchFailedReason:                 matchFailedReason,
		ControlExcludedFromStrongEvidence: !thresholdPassed,
	}
}

func exposureControlMetric(raw ReplayMetricView, scheduleMatched *ReplayMetricView) (ReplayMetricView, string) {
	if scheduleMatched != nil {
		return *scheduleMatched, scheduleMatchMethodModelRebalance
	}
	return raw, scheduleMatchMethodUnavailableFallback
}

func buildExposureMatchThresholdAudit(controls *ExposureMatchedControls) *ExposureMatchThresholdAudit {
	if controls == nil {
		return nil
	}
	out := &ExposureMatchThresholdAudit{
		Config:      defaultExposureMatchThresholdConfig(),
		Shuffled:    controls.Shuffled,
		Lagged:      controls.Lagged,
		Neutral:     controls.Neutral,
		MatchMethod: controls.MatchMethod,
		Verdict:     PromoteStatusPromote,
	}
	if !out.Shuffled.ThresholdPassed {
		out.FailedControls = append(out.FailedControls, "shuffled")
	}
	if !out.Lagged.ThresholdPassed {
		out.FailedControls = append(out.FailedControls, "lagged")
	}
	if !out.Neutral.ThresholdPassed {
		out.FailedControls = append(out.FailedControls, "neutral")
	}
	out.AllControlsThresholdPassed = len(out.FailedControls) == 0
	if !out.AllControlsThresholdPassed {
		out.Verdict = PromoteStatusReject
	}
	return out
}

type ablationSpec struct {
	name        string
	ruleWeight  float64
	tcnWeight   float64
	patchWeight float64
}

func buildModelWeightAblation(ctx context.Context, bars []quant.Bar, evalStartMS int64, params pricecycleml.Params, series ScoreSeries, ruleOnly ReplayMetricView) (*ModelWeightAblation, error) {
	specs := []ablationSpec{
		{name: "rule_only", ruleWeight: 1.00, tcnWeight: 0.00, patchWeight: 0.00},
		{name: "low_model", ruleWeight: 0.80, tcnWeight: 0.15, patchWeight: 0.05},
		{name: "medium_model", ruleWeight: 0.65, tcnWeight: 0.25, patchWeight: 0.10},
		{name: "current_model", ruleWeight: 0.55, tcnWeight: 0.35, patchWeight: 0.10},
		{name: "high_model", ruleWeight: 0.40, tcnWeight: 0.45, patchWeight: 0.15},
		{name: "tcn_only_guarded", ruleWeight: 0.00, tcnWeight: 1.00, patchWeight: 0.00},
	}
	report := &ModelWeightAblation{Runs: make([]ModelWeightAblationRun, 0, len(specs))}
	bestMAR := math.Inf(-1)
	bestDD := math.Inf(1)
	bestStableMAR := math.Inf(-1)
	for _, spec := range specs {
		runParams := params
		runParams.Config.RuleWeight = spec.ruleWeight
		runParams.Config.TCNWeight = spec.tcnWeight
		runParams.Config.PatchTSTWeight = spec.patchWeight
		runParams.Config = pricecycleml.ClampConfig(runParams.Config)
		var metrics backtest.Metrics
		var err error
		if spec.name == "rule_only" {
			metrics, err = backtest.RunPriceCycleMLBacktest(ctx, bars, evalStartMS, runParams, defaultReplayLotStep, defaultReplayLotMin)
		} else {
			metrics, err = backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, runParams, defaultReplayLotStep, defaultReplayLotMin, runtimeScoresByDecisionOpenTime(series, evalStartMS))
		}
		if err != nil {
			return nil, err
		}
		view := replayMetricView(metrics)
		run := ModelWeightAblationRun{
			Name:                  spec.name,
			RuleWeight:            spec.ruleWeight,
			TCNWeight:             spec.tcnWeight,
			PatchWeight:           spec.patchWeight,
			ROI:                   view.ROI,
			MaxDrawdown:           view.MaxDrawdown,
			MAR:                   view.MAR,
			Sharpe:                view.Sharpe,
			Turnover:              view.Turnover,
			TimeInMarket:          view.TimeInMarket,
			AvgPosition:           view.AvgPosition,
			PositiveROIDeltaFolds: boolInt(view.ROI > ruleOnly.ROI),
			PositiveMARDeltaFolds: boolInt(view.MAR > ruleOnly.MAR),
			Verdict:               "watchlist",
		}
		if view.ROI > ruleOnly.ROI && view.MAR > ruleOnly.MAR && view.MaxDrawdown <= ruleOnly.MaxDrawdown*1.10+1e-9 {
			run.Verdict = "improves_rule"
		}
		if spec.name == "tcn_only_guarded" && view.MAR < ruleOnly.MAR {
			run.Verdict = "auxiliary_only"
		}
		report.Runs = append(report.Runs, run)
		if view.MAR > bestMAR {
			bestMAR = view.MAR
			report.BestByMAR = spec.name
		}
		if view.MaxDrawdown < bestDD {
			bestDD = view.MaxDrawdown
			report.BestByDrawdown = spec.name
		}
		if view.MAR > bestStableMAR && view.ROI > ruleOnly.ROI && view.MaxDrawdown <= ruleOnly.MaxDrawdown*1.10+1e-9 {
			bestStableMAR = view.MAR
			report.BestStableRun = spec.name
		}
	}
	if report.BestStableRun == "" {
		report.BestStableRun = "none"
	}
	report.Verdict = ablationVerdictNoIncrementalValue
	low := findAblationRun(report.Runs, "low_model")
	medium := findAblationRun(report.Runs, "medium_model")
	high := findAblationRun(report.Runs, "high_model")
	tcnOnly := findAblationRun(report.Runs, "tcn_only_guarded")
	if (low != nil && low.MAR > ruleOnly.MAR && low.MaxDrawdown <= ruleOnly.MaxDrawdown*1.10+1e-9) ||
		(medium != nil && medium.MAR > ruleOnly.MAR && medium.MaxDrawdown <= ruleOnly.MaxDrawdown*1.10+1e-9) {
		report.Verdict = ablationVerdictModelAsFilterPromising
	}
	if high != nil && high.MAR > ruleOnly.MAR && (high.MaxDrawdown > ruleOnly.MaxDrawdown*1.10 || high.Turnover > ruleOnly.Turnover*1.50) {
		report.Verdict = ablationVerdictOverfitOrBeta
	}
	if tcnOnly != nil && tcnOnly.MAR < ruleOnly.MAR && report.Verdict == ablationVerdictModelAsFilterPromising {
		report.Verdict = ablationVerdictAuxiliaryOnly
	}
	return report, nil
}

func buildConfidenceBinAnalysis(bars []quant.Bar, evalStartMS int64, series ScoreSeries, ruleOnly, modelReplay backtest.Metrics) *ConfidenceBinAnalysis {
	bounds := []struct {
		label string
		min   float64
		max   float64
	}{
		{label: "0.0-0.2", min: 0.0, max: 0.2},
		{label: "0.2-0.4", min: 0.2, max: 0.4},
		{label: "0.4-0.6", min: 0.4, max: 0.6},
		{label: "0.6-0.8", min: 0.6, max: 0.8},
		{label: "0.8-1.0", min: 0.8, max: 1.0000001},
	}
	out := &ConfidenceBinAnalysis{Bins: make([]ConfidenceBin, len(bounds))}
	for i, b := range bounds {
		out.Bins[i].Range = b.label
	}
	startIdx := firstQuantBarIndexAtOrAfter(bars, evalStartMS)
	if startIdx < 0 {
		out.Verdict = confidenceVerdictFlat
		return out
	}
	byOpen := make(map[int64]int, len(bars))
	for i, bar := range bars {
		byOpen[bar.OpenTime] = i
	}
	winCounts := make([]int, len(bounds))
	for _, point := range eligibleScorePoints(series, evalStartMS) {
		conf := quant.ClipFloat64(point.CalibratedConfidence, 0, 1)
		binIdx := confidenceBinIndex(conf)
		if binIdx < 0 {
			continue
		}
		barIdx, ok := byOpen[point.AsOf.DecisionForOpenTimeMS]
		if !ok {
			continue
		}
		curveIdx := barIdx - startIdx
		if curveIdx <= 0 || curveIdx >= len(ruleOnly.EquityCurve) || curveIdx >= len(modelReplay.EquityCurve) {
			continue
		}
		bin := &out.Bins[binIdx]
		bin.SampleCount++
		bin.BinCount++
		bin.AvgConfidence += conf
		bin.AvgCalibratedConfidence += conf
		if curveIdx < len(ruleOnly.PositionCurve) && curveIdx < len(modelReplay.PositionCurve) {
			bin.AvgPositionDelta += modelReplay.PositionCurve[curveIdx] - ruleOnly.PositionCurve[curveIdx]
		}
		ruleRet := safeReturn(ruleOnly.EquityCurve[curveIdx-1], ruleOnly.EquityCurve[curveIdx])
		modelRet := safeReturn(modelReplay.EquityCurve[curveIdx-1], modelReplay.EquityCurve[curveIdx])
		delta := modelRet - ruleRet
		bin.RealizedROIDelta += delta
		bin.RealizedMARDelta += delta
		if delta > 0 {
			winCounts[binIdx]++
		}
		if barIdx+30 < len(bars) {
			bin.AvgNext30DReturn += safeReturn(bars[barIdx].Close, bars[barIdx+30].Close)
		}
		if barIdx+90 < len(bars) {
			bin.AvgNext90DReturn += safeReturn(bars[barIdx].Close, bars[barIdx+90].Close)
			bin.AvgDrawdownNext90D += forwardDrawdown(bars, barIdx, 90)
		}
	}
	for i := range out.Bins {
		count := out.Bins[i].SampleCount
		if count == 0 {
			continue
		}
		scale := float64(count)
		out.Bins[i].AvgConfidence /= scale
		out.Bins[i].AvgCalibratedConfidence /= scale
		out.Bins[i].AvgPositionDelta /= scale
		out.Bins[i].RealizedROIDelta /= scale
		out.Bins[i].RealizedMARDelta /= scale
		out.Bins[i].WinRateVsRule = float64(winCounts[i]) / scale
		out.Bins[i].AvgNext30DReturn /= scale
		out.Bins[i].AvgNext90DReturn /= scale
		out.Bins[i].AvgDrawdownNext90D /= scale
	}
	out.Verdict = confidenceVerdictFlat
	lowScore := confidenceBucketScore(out.Bins[:3])
	highScore := confidenceBucketScore(out.Bins[3:])
	switch {
	case highScore > lowScore+0.001:
		out.Verdict = confidenceVerdictUseful
	case highScore < lowScore-0.001:
		out.Verdict = confidenceVerdictInverted
	}
	return out
}

func buildResidualOverrideExperiment(ctx context.Context, bars []quant.Bar, evalStartMS int64, params pricecycleml.Params, series ScoreSeries, ruleOnly, modelReplay backtest.Metrics, walkForward *WalkForwardReplay) (*ResidualOverrideExperiment, error) {
	residualReplay, err := backtest.RunPriceCycleMLResidualOverrideBacktest(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, residualsByDecisionOpenTime(series, evalStartMS))
	if err != nil {
		return nil, err
	}
	conservativeReplay, err := backtest.RunPriceCycleMLResidualOverrideBacktest(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, conservativeResidualsByDecisionOpenTime(series, evalStartMS, bars, pricecycleml.ClampConfig(params.Config)))
	if err != nil {
		return nil, err
	}
	ruleView := replayMetricView(ruleOnly)
	modelView := replayMetricView(modelReplay)
	residualView := replayMetricView(residualReplay)
	conservativeView := replayMetricView(conservativeReplay)
	currentWFO := findWFOCandidate(walkForward, "teacher_blend_current")
	residualWFO := findWFOCandidate(walkForward, "residual_override")
	conservativeWFO := findWFOCandidate(walkForward, "residual_conservative_v2")
	currentRun := ResidualOverrideRun{
		Name:                    "teacher_blend_current",
		SurrogateMode:           ModelTypeGoLinearSurrogate,
		ResidualClipMin:         -0.15,
		ResidualClipMax:         0.15,
		ROI:                     modelView.ROI,
		MaxDrawdown:             modelView.MaxDrawdown,
		MAR:                     modelView.MAR,
		Turnover:                modelView.Turnover,
		AvgPosition:             modelView.AvgPosition,
		ReplayROIDelta:          modelView.ROI - ruleView.ROI,
		ReplayMARDelta:          modelView.MAR - ruleView.MAR,
		WalkForwardMeanROIDelta: wfoMeanROIDelta(currentWFO, walkForward),
		WalkForwardMeanMARDelta: wfoMeanMARDelta(currentWFO, walkForward),
		FoldsBeatingControls:    wfoFoldsBeatingControls(currentWFO),
		PromoteStatus:           PromoteStatusWatchlist,
	}
	residualRun := ResidualOverrideRun{
		Name:                    "residual_override",
		SurrogateMode:           "trained_residual_go_surrogate_lab_only",
		ResidualClipMin:         -0.15,
		ResidualClipMax:         0.15,
		ROI:                     residualView.ROI,
		MaxDrawdown:             residualView.MaxDrawdown,
		MAR:                     residualView.MAR,
		Turnover:                residualView.Turnover,
		AvgPosition:             residualView.AvgPosition,
		ReplayROIDelta:          residualView.ROI - ruleView.ROI,
		ReplayMARDelta:          residualView.MAR - ruleView.MAR,
		WalkForwardMeanROIDelta: wfoMeanROIDelta(residualWFO, walkForward),
		WalkForwardMeanMARDelta: wfoMeanMARDelta(residualWFO, walkForward),
		FoldsBeatingControls:    wfoFoldsBeatingControls(residualWFO),
		PromoteStatus:           PromoteStatusReject,
	}
	conservativeStatus := PromoteStatusReject
	if conservativeWFO != nil && currentWFO != nil &&
		conservativeWFO.MeanMARDelta >= currentWFO.MeanMARDelta &&
		conservativeWFO.FoldsBeatingRule >= currentWFO.FoldsBeatingRule &&
		conservativeWFO.WorstFoldDDDelta <= currentWFO.WorstFoldDDDelta+0.02 {
		conservativeStatus = PromoteStatusWatchlist
	}
	conservativeRun := ResidualOverrideRun{
		Name:                    "residual_conservative_v2",
		SurrogateMode:           "conservative_residual_go_surrogate_lab_only",
		ResidualClipMin:         -0.05,
		ResidualClipMax:         0.05,
		ROI:                     conservativeView.ROI,
		MaxDrawdown:             conservativeView.MaxDrawdown,
		MAR:                     conservativeView.MAR,
		Turnover:                conservativeView.Turnover,
		AvgPosition:             conservativeView.AvgPosition,
		ReplayROIDelta:          conservativeView.ROI - ruleView.ROI,
		ReplayMARDelta:          conservativeView.MAR - ruleView.MAR,
		WalkForwardMeanROIDelta: wfoMeanROIDelta(conservativeWFO, walkForward),
		WalkForwardMeanMARDelta: wfoMeanMARDelta(conservativeWFO, walkForward),
		FoldsBeatingControls:    wfoFoldsBeatingControls(conservativeWFO),
		PromoteStatus:           conservativeStatus,
	}
	out := &ResidualOverrideExperiment{
		DefaultRun:                           "teacher_blend_current",
		Runs:                                 []ResidualOverrideRun{currentRun, residualRun, conservativeRun},
		ResidualOverrideMeanROIDelta:         wfoMeanROIDelta(residualWFO, walkForward),
		ResidualOverrideMeanMARDelta:         wfoMeanMARDelta(residualWFO, walkForward),
		ResidualOverrideFoldsBeatingRule:     wfoFoldsBeatingRule(residualWFO),
		ResidualOverrideFoldsBeatingControls: wfoFoldsBeatingControls(residualWFO),
		ResidualOverrideWorstFold:            wfoWorstFold(residualWFO),
		ResidualOverrideVerdict:              residualVerdictDefaultBetter,
		Verdict:                              residualVerdictDefaultBetter,
		Notes: []string{
			"residual_override is a trained Go surrogate lab-only WFO candidate, not a production deep model",
			"residual is clipped to [-0.15,+0.15]; confidence shrink is disabled because confidence_not_useful",
			"residual_conservative_v2 clips raw residual to [-0.05,+0.05], shrinks exposure adds, and suppresses most bull-window reductions",
		},
	}
	if residualWFO != nil && currentWFO != nil && residualWFO.MeanMARDelta > currentWFO.MeanMARDelta && residualWFO.FoldsBeatingRule > currentWFO.FoldsBeatingRule {
		out.Verdict = residualVerdictOverrideBetter
		out.ResidualOverrideVerdict = residualVerdictOverrideBetter
		residualRun.PromoteStatus = PromoteStatusWatchlist
		out.Runs[1] = residualRun
	} else if residualWFO != nil && math.Abs(residualWFO.MeanMARDelta) <= 0.02 && math.Abs(residualWFO.MeanROIDelta) <= 0.005 {
		out.Verdict = residualVerdictNeutral
		out.ResidualOverrideVerdict = residualVerdictNeutral
	}
	if conservativeStatus == PromoteStatusWatchlist && out.Verdict == residualVerdictDefaultBetter {
		out.Verdict = residualVerdictOverrideBetter
		out.ResidualOverrideVerdict = residualVerdictOverrideBetter
	}
	return out, nil
}

func residualRuntimeScoresByDecisionOpenTime(series ScoreSeries, evalStartMS int64) map[int64]map[string]any {
	points := eligibleScorePoints(series, evalStartMS)
	out := make(map[int64]map[string]any, len(points))
	for _, point := range points {
		residual := quant.ClipFloat64(point.PredPositionResidual, -0.15, 0.15)
		buy := 50.0
		sell := 50.0
		if residual > 0 {
			buy += residual / 0.15 * 35
			sell -= residual / 0.15 * 10
		} else if residual < 0 {
			sell += math.Abs(residual) / 0.15 * 35
			buy -= math.Abs(residual) / 0.15 * 10
		}
		layer := ScoreLayer{
			BuyScore:          quant.ClipFloat64(buy, 0, 100),
			SellScore:         quant.ClipFloat64(sell, 0, 100),
			TrendScore:        quant.ClipFloat64(50+math.Abs(residual)/0.15*20, 0, 100),
			DrawdownRiskScore: quant.ClipFloat64(50+math.Max(0, -residual)/0.15*25, 0, 100),
			Confidence:        point.CalibratedConfidence,
			Available:         true,
		}
		out[point.AsOf.DecisionForOpenTimeMS] = map[string]any{
			"tcn_scores":      scoreLayerMap(layer),
			"patchtst_scores": scoreLayerMap(layer),
		}
	}
	return out
}

func conservativeResidualsByDecisionOpenTime(series ScoreSeries, evalStartMS int64, bars []quant.Bar, config pricecycleml.Config) map[int64]float64 {
	points := eligibleScorePoints(series, evalStartMS)
	out := make(map[int64]float64, len(points))
	features := pricecycleml.BuildFeatureSeries(priceBarsFromQuantBars(bars), config)
	featureByOpenTime := make(map[int64]pricecycleml.FeatureSnapshot, minInt(len(features), len(bars)))
	for i := 0; i < len(features) && i < len(bars); i++ {
		featureByOpenTime[bars[i].OpenTime] = features[i]
	}
	for _, point := range points {
		asOfOpenTime := point.AsOf.AsOfOpenTimeMS
		if asOfOpenTime == 0 {
			asOfOpenTime = point.OpenTimeMS
		}
		out[point.AsOf.DecisionForOpenTimeMS] = conservativeResidualV2Value(point, featureByOpenTime[asOfOpenTime])
	}
	return out
}

func conservativeResidualV2Value(point ScorePoint, feature pricecycleml.FeatureSnapshot) float64 {
	residual := quant.ClipFloat64(point.PredPositionResidual, -0.05, 0.05) * 0.50
	bullWindow := feature.Return90D > 0.20 || (feature.DaysSinceHalving >= 0 && feature.DaysSinceHalving <= 540 && feature.Return180D > 0)
	lateCycleRisk := feature.DaysSinceHalving >= 900 && feature.Return365D > 0.20
	drawdownRisk := feature.DrawdownFromCumulativeATH > 0.35 || feature.DrawdownFromRollingATH365D > 0.25 || feature.TopCoreWindowFlag
	if residual < 0 {
		switch {
		case bullWindow && !lateCycleRisk:
			residual = 0
		case !lateCycleRisk && !drawdownRisk:
			residual *= 0.25
		}
	}
	if residual > 0 {
		residual *= 0.50
	}
	return quant.ClipFloat64(residual, -0.05, 0.05)
}

func priceBarsFromQuantBars(bars []quant.Bar) []quant.PriceBar {
	out := make([]quant.PriceBar, 0, len(bars))
	for _, bar := range bars {
		out = append(out, quant.PriceBar{
			OpenTime: bar.OpenTime,
			Open:     bar.Open,
			High:     bar.High,
			Low:      bar.Low,
			Close:    bar.Close,
		})
	}
	return out
}

func walkForwardMeanROIDelta(walkForward *WalkForwardReplay) float64 {
	if walkForward == nil {
		return 0
	}
	return walkForward.MeanROIDelta
}

func walkForwardMeanMARDelta(walkForward *WalkForwardReplay) float64 {
	if walkForward == nil {
		return 0
	}
	return walkForward.MeanMARDelta
}

func findWFOCandidate(walkForward *WalkForwardReplay, name string) *WFOCandidateResult {
	if walkForward == nil || walkForward.Leaderboard == nil {
		return nil
	}
	for i := range walkForward.Leaderboard.Candidates {
		if walkForward.Leaderboard.Candidates[i].Name == name {
			return &walkForward.Leaderboard.Candidates[i]
		}
	}
	return nil
}

func wfoMeanROIDelta(candidate *WFOCandidateResult, fallback *WalkForwardReplay) float64 {
	if candidate != nil {
		return candidate.MeanROIDelta
	}
	return walkForwardMeanROIDelta(fallback)
}

func wfoMeanMARDelta(candidate *WFOCandidateResult, fallback *WalkForwardReplay) float64 {
	if candidate != nil {
		return candidate.MeanMARDelta
	}
	return walkForwardMeanMARDelta(fallback)
}

func wfoFoldsBeatingControls(candidate *WFOCandidateResult) int {
	if candidate == nil {
		return 0
	}
	return candidate.FoldsBeatingAllControls
}

func wfoFoldsBeatingRule(candidate *WFOCandidateResult) int {
	if candidate == nil {
		return 0
	}
	return candidate.FoldsBeatingRule
}

func wfoWorstFold(candidate *WFOCandidateResult) string {
	if candidate == nil || len(candidate.Folds) == 0 {
		return ""
	}
	worst := candidate.Folds[0]
	for _, fold := range candidate.Folds[1:] {
		if fold.ROIDelta < worst.ROIDelta {
			worst = fold
		}
	}
	return worst.FoldID
}

func confidenceBinIndex(conf float64) int {
	switch {
	case conf < 0.2:
		return 0
	case conf < 0.4:
		return 1
	case conf < 0.6:
		return 2
	case conf < 0.8:
		return 3
	default:
		return 4
	}
}

func confidenceBucketScore(bins []ConfidenceBin) float64 {
	total := 0.0
	count := 0
	for _, bin := range bins {
		if bin.SampleCount == 0 {
			continue
		}
		total += bin.RealizedROIDelta
		count++
	}
	if count == 0 {
		return 0
	}
	return total / float64(count)
}

func findAblationRun(runs []ModelWeightAblationRun, name string) *ModelWeightAblationRun {
	for i := range runs {
		if runs[i].Name == name {
			return &runs[i]
		}
	}
	return nil
}

func appendReason(values []string, reason string) []string {
	for _, value := range values {
		if value == reason {
			return values
		}
	}
	return append(values, reason)
}

func maxFloat64(values ...float64) float64 {
	out := math.Inf(-1)
	for _, value := range values {
		if value > out {
			out = value
		}
	}
	return out
}

func boolInt(value bool) int {
	if value {
		return 1
	}
	return 0
}

func metricSummary(values []float64) MultiSeedMetricSummary {
	return MultiSeedMetricSummary{
		P25:    sortedQuantile(values, 0.25),
		Median: sortedQuantile(values, 0.50),
		P75:    sortedQuantile(values, 0.75),
		P90:    sortedQuantile(values, 0.90),
	}
}

func sortedQuantile(values []float64, q float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sorted := append([]float64(nil), values...)
	sort.Float64s(sorted)
	q = quant.ClipFloat64(q, 0, 1)
	idx := q * float64(len(sorted)-1)
	lo := int(math.Floor(idx))
	hi := int(math.Ceil(idx))
	if lo == hi {
		return sorted[lo]
	}
	weight := idx - float64(lo)
	return sorted[lo]*(1-weight) + sorted[hi]*weight
}

func fractionLessOrEqual(values []float64, target float64) float64 {
	if len(values) == 0 {
		return 0
	}
	count := 0
	for _, value := range values {
		if value <= target {
			count++
		}
	}
	return float64(count) / float64(len(values))
}

func fractionGreaterOrEqual(values []float64, target float64) float64 {
	if len(values) == 0 {
		return 0
	}
	count := 0
	for _, value := range values {
		if value >= target {
			count++
		}
	}
	return float64(count) / float64(len(values))
}

func smoothedUpperTailPValue(values []float64, target float64) float64 {
	count := 0
	for _, value := range values {
		if value >= target {
			count++
		}
	}
	return float64(count+1) / float64(len(values)+1)
}

func smoothedLowerTailPValue(values []float64, target float64) float64 {
	count := 0
	for _, value := range values {
		if value <= target {
			count++
		}
	}
	return float64(count+1) / float64(len(values)+1)
}

func safeReturn(from, to float64) float64 {
	if from <= 0 {
		return 0
	}
	return to/from - 1
}

func forwardDrawdown(bars []quant.Bar, startIdx int, horizon int) float64 {
	if startIdx < 0 || startIdx >= len(bars) || bars[startIdx].Close <= 0 {
		return 0
	}
	low := bars[startIdx].Close
	for i := startIdx + 1; i <= startIdx+horizon && i < len(bars); i++ {
		if bars[i].Close > 0 && bars[i].Close < low {
			low = bars[i].Close
		}
	}
	return quant.ClipFloat64(1-low/bars[startIdx].Close, 0, 1)
}
