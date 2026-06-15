package pricecyclemllab

import (
	"context"
	"math"
	"sort"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/pricecycleml"
)

const walkForwardModeExpanding = "expanding_yearly"

func BuildWalkForwardReplay(ctx context.Context, rows []store.KLine, params pricecycleml.Params, datasetCfg DatasetConfig, trainerCfg TrainerConfig) (*WalkForwardReplay, error) {
	datasetCfg = normalizeDatasetConfig(datasetCfg)
	trainerCfg = normalizeTrainerConfig(trainerCfg)
	years := klineYears(rows)
	if len(years) < 2 {
		return &WalkForwardReplay{Mode: walkForwardModeExpanding, AggregateVerdict: PromoteStatusWatchlist}, nil
	}

	folds := make([]WalkForwardFoldResult, 0, len(years)-1)
	foldFailures := make([]FoldFailureResult, 0, len(years)-1)
	candidateOrder := append([]string{
		"rule_only",
		"teacher_blend_current",
		"residual_override",
		"residual_conservative_v2",
		"low_model",
		"medium_model",
		"current_model",
		"high_model",
		"tcn_only_guarded",
		"shuffled_control",
		"lagged_control",
		"neutral_control",
	}, actionPolicyCandidateNames()...)
	candidateFolds := make(map[string][]WFOCandidateFoldResult, len(candidateOrder))
	decisionAttributionOrder := []string{"teacher_blend_current", "residual_override", "residual_conservative_v2"}
	decisionAttributionFolds := make(map[string][]WFODecisionAttributionFold, len(decisionAttributionOrder))
	labelAudit := &LabelPurgeAudit{
		Passed:              true,
		MaxLabelHorizonDays: maxInt(datasetCfg.Horizons.ShortBars, datasetCfg.Horizons.MediumBars, datasetCfg.Horizons.LongBars),
	}
	for _, testYear := range years[1:] {
		trainRows := rowsBeforeYear(rows, testYear)
		testRows := rowsInYear(rows, testYear)
		if len(testRows) == 0 {
			continue
		}
		purgedTrainRows := purgeTrainRowsForLabelHorizon(trainRows, testRows[0].OpenTime, labelAudit.MaxLabelHorizonDays)
		minTrainRows := datasetCfg.WarmupBars + maxInt(datasetCfg.Horizons.ShortBars, datasetCfg.Horizons.MediumBars, datasetCfg.Horizons.LongBars) + 20
		if len(purgedTrainRows) < minTrainRows {
			continue
		}
		allRows := rowsThroughTime(rows, testRows[len(testRows)-1].OpenTime)
		dataset, err := BuildDatasetFromKLines("BTCUSDT", "1d", purgedTrainRows, pricecycleml.DefaultConfig(), datasetCfg)
		if err != nil {
			continue
		}
		foldAudit := buildLabelPurgeFoldAudit(foldID(testYear), trainRows, purgedTrainRows, testRows, dataset, labelAudit.MaxLabelHorizonDays)
		labelAudit.Folds = append(labelAudit.Folds, foldAudit)
		if !foldAudit.LabelPurgePassed {
			labelAudit.Passed = false
			labelAudit.FailedFolds = append(labelAudit.FailedFolds, foldAudit.FoldID)
		}
		bundle, err := TrainBundle(dataset, trainerCfg)
		if err != nil {
			continue
		}
		points, err := BuildFeaturePointsFromKLines(allRows, pricecycleml.DefaultConfig(), datasetCfg)
		if err != nil {
			continue
		}
		series, err := PredictScoreSeries(bundle, points)
		if err != nil {
			continue
		}
		for i := range series.Points {
			series.Points[i].AsOf.FoldID = foldID(testYear)
		}
		bars := barsFromKLines(allRows)
		testStartMS := testRows[0].OpenTime
		ruleOnly, err := backtest.RunPriceCycleMLBacktest(ctx, bars, testStartMS, params, defaultReplayLotStep, defaultReplayLotMin)
		if err != nil {
			return nil, err
		}
		modelReplay, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, testStartMS, params, defaultReplayLotStep, defaultReplayLotMin, runtimeScoresByDecisionOpenTime(series, testStartMS))
		if err != nil {
			return nil, err
		}
		schedule := rebalanceScheduleFromMetrics(modelReplay)
		shuffledScores := shuffledRuntimeScoresByDecisionOpenTime(series, testStartMS, int64(1000+testYear))
		laggedScores := laggedRuntimeScoresByDecisionOpenTime(series, testStartMS, 30)
		neutralScores := neutralRuntimeScoresByDecisionOpenTime(series, testStartMS)
		shuffledReplay, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, testStartMS, params, defaultReplayLotStep, defaultReplayLotMin, scheduleMatchedRuntimeScoresByDecisionOpenTime(shuffledScores, schedule))
		if err != nil {
			return nil, err
		}
		laggedReplay, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, testStartMS, params, defaultReplayLotStep, defaultReplayLotMin, scheduleMatchedRuntimeScoresByDecisionOpenTime(laggedScores, schedule))
		if err != nil {
			return nil, err
		}
		neutralReplay, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, testStartMS, params, defaultReplayLotStep, defaultReplayLotMin, scheduleMatchedRuntimeScoresByDecisionOpenTime(neutralScores, schedule))
		if err != nil {
			return nil, err
		}
		residualReplay, err := backtest.RunPriceCycleMLResidualOverrideBacktest(ctx, bars, testStartMS, params, defaultReplayLotStep, defaultReplayLotMin, residualsByDecisionOpenTime(series, testStartMS))
		if err != nil {
			return nil, err
		}
		conservativeResidualReplay, err := backtest.RunPriceCycleMLResidualOverrideBacktest(ctx, bars, testStartMS, params, defaultReplayLotStep, defaultReplayLotMin, conservativeResidualsByDecisionOpenTime(series, testStartMS, bars, pricecycleml.ClampConfig(params.Config)))
		if err != nil {
			return nil, err
		}
		weightedViews := map[string]ReplayMetricView{}
		for _, spec := range wfoAblationSpecs() {
			runParams := params
			runParams.Config.RuleWeight = spec.ruleWeight
			runParams.Config.TCNWeight = spec.tcnWeight
			runParams.Config.PatchTSTWeight = spec.patchWeight
			runParams.Config = pricecycleml.ClampConfig(runParams.Config)
			metrics, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, testStartMS, runParams, defaultReplayLotStep, defaultReplayLotMin, runtimeScoresByDecisionOpenTime(series, testStartMS))
			if err != nil {
				return nil, err
			}
			weightedViews[spec.name] = replayMetricView(metrics)
		}
		ruleView := replayMetricView(ruleOnly)
		modelView := replayMetricView(modelReplay)
		shuffledView := replayMetricView(shuffledReplay)
		laggedView := replayMetricView(laggedReplay)
		neutralView := replayMetricView(neutralReplay)
		residualView := replayMetricView(residualReplay)
		conservativeResidualView := replayMetricView(conservativeResidualReplay)
		controls := []ReplayMetricView{shuffledView, laggedView, neutralView}
		testStart := time.UnixMilli(testRows[0].OpenTime).UTC().Format("2006-01-02")
		testEnd := time.UnixMilli(testRows[len(testRows)-1].OpenTime).UTC().Format("2006-01-02")
		candidateViews := map[string]ReplayMetricView{
			"rule_only":                ruleView,
			"teacher_blend_current":    modelView,
			"residual_override":        residualView,
			"residual_conservative_v2": conservativeResidualView,
			"current_model":            modelView,
			"shuffled_control":         shuffledView,
			"lagged_control":           laggedView,
			"neutral_control":          neutralView,
		}
		for name, view := range weightedViews {
			candidateViews[name] = view
		}
		for _, name := range candidateOrder {
			if view, ok := candidateViews[name]; ok {
				candidateFolds[name] = append(candidateFolds[name], wfoCandidateFold(foldID(testYear), testStart, testEnd, view, ruleView, controls))
			}
		}
		for i, spec := range actionPolicySpecs() {
			policyReplay, policyControls, err := runActionPolicyWFOCandidate(ctx, bars, testStartMS, params, series, spec, int64(3000+testYear*10+i))
			if err != nil {
				return nil, err
			}
			candidateFolds[spec.name] = append(candidateFolds[spec.name], wfoCandidateFold(foldID(testYear), testStart, testEnd, replayMetricView(policyReplay), ruleView, policyControls))
		}
		decisionMetrics := map[string]backtest.Metrics{
			"teacher_blend_current":    modelReplay,
			"residual_override":        residualReplay,
			"residual_conservative_v2": conservativeResidualReplay,
		}
		for _, name := range decisionAttributionOrder {
			if metrics, ok := decisionMetrics[name]; ok {
				decisionAttributionFolds[name] = append(decisionAttributionFolds[name], buildWFODecisionAttributionFold(name, foldID(testYear), testStart, testEnd, bars, testStartMS, ruleOnly, metrics))
			}
		}
		folds = append(folds, WalkForwardFoldResult{
			FoldID:             foldID(testYear),
			Mode:               walkForwardModeExpanding,
			TrainStart:         time.UnixMilli(purgedTrainRows[0].OpenTime).UTC().Format("2006-01-02"),
			TrainEnd:           time.UnixMilli(purgedTrainRows[len(purgedTrainRows)-1].OpenTime).UTC().Format("2006-01-02"),
			TestStart:          time.UnixMilli(testRows[0].OpenTime).UTC().Format("2006-01-02"),
			TestEnd:            time.UnixMilli(testRows[len(testRows)-1].OpenTime).UTC().Format("2006-01-02"),
			TrainSamples:       len(dataset.Rows),
			TestSamples:        len(testRows),
			RuleROI:            ruleView.ROI,
			ModelROI:           modelView.ROI,
			ROIDelta:           modelView.ROI - ruleView.ROI,
			RuleMaxDD:          ruleView.MaxDrawdown,
			ModelMaxDD:         modelView.MaxDrawdown,
			MaxDDDelta:         modelView.MaxDrawdown - ruleView.MaxDrawdown,
			RuleMAR:            ruleView.MAR,
			ModelMAR:           modelView.MAR,
			MARDelta:           modelView.MAR - ruleView.MAR,
			RuleTurnover:       ruleView.Turnover,
			ModelTurnover:      modelView.Turnover,
			TurnoverDelta:      modelView.Turnover - ruleView.Turnover,
			ModelBeatsRuleROI:  modelView.ROI > ruleView.ROI,
			ModelBeatsRuleMAR:  modelView.MAR > ruleView.MAR,
			ModelNotWorseDD:    modelView.MaxDrawdown <= ruleView.MaxDrawdown*1.10+1e-9,
			AsOfTrainEndTimeMS: bundle.TrainEndMS,
		})
		foldFailures = append(foldFailures, buildFoldFailureResult(foldID(testYear), testRows, ruleView, modelView, residualView, shuffledView, laggedView, neutralView))
	}

	report := &WalkForwardReplay{
		Mode:                 walkForwardModeExpanding,
		Folds:                folds,
		Leaderboard:          buildWFOLeaderboard(candidateOrder, candidateFolds),
		LabelPurgeAudit:      labelAudit,
		FoldFailureDiagnosis: buildFoldFailureDiagnosis(foldFailures),
		DecisionAttribution:  buildWFODecisionAttributions(decisionAttributionOrder, decisionAttributionFolds),
		AggregateVerdict:     PromoteStatusWatchlist,
	}
	attachWalkForwardAggregates(report)
	return report, nil
}

func wfoAblationSpecs() []ablationSpec {
	return []ablationSpec{
		{name: "low_model", ruleWeight: 0.80, tcnWeight: 0.15, patchWeight: 0.05},
		{name: "medium_model", ruleWeight: 0.65, tcnWeight: 0.25, patchWeight: 0.10},
		{name: "high_model", ruleWeight: 0.40, tcnWeight: 0.45, patchWeight: 0.15},
		{name: "tcn_only_guarded", ruleWeight: 0.00, tcnWeight: 1.00, patchWeight: 0.00},
	}
}

func wfoCandidateFold(foldID, testStart, testEnd string, view, rule ReplayMetricView, controls []ReplayMetricView) WFOCandidateFoldResult {
	out := WFOCandidateFoldResult{
		FoldID:        foldID,
		TestStart:     testStart,
		TestEnd:       testEnd,
		ROI:           view.ROI,
		MAR:           view.MAR,
		MaxDrawdown:   view.MaxDrawdown,
		Turnover:      view.Turnover,
		AvgPosition:   view.AvgPosition,
		TimeInMarket:  view.TimeInMarket,
		ROIDelta:      view.ROI - rule.ROI,
		MARDelta:      view.MAR - rule.MAR,
		DDDelta:       view.MaxDrawdown - rule.MaxDrawdown,
		TurnoverDelta: view.Turnover - rule.Turnover,
		BeatsRule:     view.ROI > rule.ROI && view.MAR > rule.MAR,
	}
	if len(controls) >= 3 {
		out.BeatsShuffledControl = view.ROI > controls[0].ROI && view.MAR > controls[0].MAR
		out.BeatsLaggedControl = view.ROI > controls[1].ROI && view.MAR > controls[1].MAR
		out.BeatsNeutralControl = view.ROI > controls[2].ROI && view.MAR > controls[2].MAR
		out.BeatsAllControls = out.BeatsShuffledControl && out.BeatsLaggedControl && out.BeatsNeutralControl
	}
	return out
}

func buildWFODecisionAttributionFold(candidateName, foldID, testStart, testEnd string, bars []quant.Bar, evalStartMS int64, ruleOnly, candidate backtest.Metrics) WFODecisionAttributionFold {
	limit := minInt(len(ruleOnly.PositionCurve), len(candidate.PositionCurve), len(ruleOnly.EquityCurve), len(candidate.EquityCurve))
	out := WFODecisionAttributionFold{
		FoldID:         foldID,
		TestStart:      testStart,
		TestEnd:        testEnd,
		CandidateName:  candidateName,
		TurnoverEvents: len(candidate.RebalanceEvents),
		TurnoverDelta:  candidate.Turnover - ruleOnly.Turnover,
		ROIDelta:       candidate.ROI - ruleOnly.ROI,
		MARDelta:       mar(candidate.ROI, candidate.MaxDrawdown) - mar(ruleOnly.ROI, ruleOnly.MaxDrawdown),
		DDDelta:        candidate.MaxDrawdown - ruleOnly.MaxDrawdown,
	}
	if limit == 0 {
		return out
	}
	startIdx := firstQuantBarIndexAtOrAfter(bars, evalStartMS)
	if startIdx < 0 {
		startIdx = 0
	}
	positionPoints := make([]PositionDeltaPoint, 0, limit)
	for i := 0; i < limit; i++ {
		positionDelta := candidate.PositionCurve[i] - ruleOnly.PositionCurve[i]
		out.AvgPositionDelta += positionDelta
		if math.Abs(positionDelta) > math.Abs(out.MaxPositionDelta) {
			out.MaxPositionDelta = positionDelta
		}
		barIdx := startIdx + i
		nextReturn := 0.0
		closePrice := 0.0
		date := ""
		if barIdx >= 0 && barIdx < len(bars) {
			closePrice = bars[barIdx].Close
			date = dayString(bars[barIdx].OpenTime)
			if barIdx+1 < len(bars) {
				nextReturn = safeReturn(bars[barIdx].Close, bars[barIdx+1].Close)
			}
		}
		pnlDelta := candidate.EquityCurve[i] - ruleOnly.EquityCurve[i]
		if i > 0 {
			pnlDelta = (candidate.EquityCurve[i] - candidate.EquityCurve[i-1]) - (ruleOnly.EquityCurve[i] - ruleOnly.EquityCurve[i-1])
		}
		if positionDelta > 1e-6 {
			out.DaysIncreasedExposure++
			out.PnLDeltaFromIncreasedExposureDays += pnlDelta
		}
		if positionDelta < -1e-6 {
			out.DaysReducedExposure++
			out.PnLDeltaFromReducedExposureDays += pnlDelta
			if nextReturn > 0 {
				out.MissedRallyDays++
			}
			if nextReturn < 0 {
				out.RiskTrimDays++
			}
		}
		positionPoints = append(positionPoints, PositionDeltaPoint{
			Date:          date,
			RulePosition:  ruleOnly.PositionCurve[i],
			ModelPosition: candidate.PositionCurve[i],
			PositionDelta: positionDelta,
			Close:         closePrice,
		})
	}
	out.AvgPositionDelta /= float64(limit)
	sort.Slice(positionPoints, func(i, j int) bool {
		return math.Abs(positionPoints[i].PositionDelta) > math.Abs(positionPoints[j].PositionDelta)
	})
	out.TopPositionDeltaDates = positionPoints[:minInt(len(positionPoints), 10)]
	return out
}

func buildWFODecisionAttributions(order []string, foldsByCandidate map[string][]WFODecisionAttributionFold) []WFODecisionAttribution {
	out := make([]WFODecisionAttribution, 0, len(order))
	for _, name := range order {
		folds := foldsByCandidate[name]
		if len(folds) == 0 {
			continue
		}
		summary := WFODecisionAttribution{
			CandidateName: name,
			Folds:         folds,
			WorstFold:     folds[0].FoldID,
			BestFold:      folds[0].FoldID,
		}
		worstROI := folds[0].ROIDelta
		bestROI := folds[0].ROIDelta
		for _, fold := range folds {
			summary.AvgPositionDelta += fold.AvgPositionDelta
			if math.Abs(fold.MaxPositionDelta) > math.Abs(summary.MaxPositionDelta) {
				summary.MaxPositionDelta = fold.MaxPositionDelta
			}
			summary.DaysIncreasedExposure += fold.DaysIncreasedExposure
			summary.DaysReducedExposure += fold.DaysReducedExposure
			summary.MissedRallyDays += fold.MissedRallyDays
			summary.RiskTrimDays += fold.RiskTrimDays
			summary.TurnoverEvents += fold.TurnoverEvents
			summary.TurnoverDelta += fold.TurnoverDelta
			summary.PnLDeltaFromIncreasedExposureDays += fold.PnLDeltaFromIncreasedExposureDays
			summary.PnLDeltaFromReducedExposureDays += fold.PnLDeltaFromReducedExposureDays
			summary.MeanROIDelta += fold.ROIDelta
			summary.MeanMARDelta += fold.MARDelta
			summary.MeanDDDelta += fold.DDDelta
			if fold.ROIDelta < worstROI {
				worstROI = fold.ROIDelta
				summary.WorstFold = fold.FoldID
			}
			if fold.ROIDelta > bestROI {
				bestROI = fold.ROIDelta
				summary.BestFold = fold.FoldID
			}
		}
		count := float64(len(folds))
		summary.AvgPositionDelta /= count
		summary.TurnoverDelta /= count
		summary.MeanROIDelta /= count
		summary.MeanMARDelta /= count
		summary.MeanDDDelta /= count
		out = append(out, summary)
	}
	return out
}

func buildWFOLeaderboard(order []string, candidateFolds map[string][]WFOCandidateFoldResult) *WFOLeaderboard {
	out := &WFOLeaderboard{
		SourceOfTruth:              "walk_forward_leaderboard",
		SingleReplaySmokeOnly:      true,
		SelectedCandidate:          "none",
		ControlScheduleMatchMethod: scheduleMatchMethodModelRebalance,
		RequiredFolds:              5,
		RequiredRuleBeatRatio:      0.60,
		RequiredControlsBeatRatio:  0.50,
		RequiredPositiveMARRatio:   0.60,
		MaxAllowedDDWorseningRatio: 0.10,
		MaxAllowedTurnoverDelta:    1.00,
	}
	bestMAR := math.Inf(-1)
	for _, name := range order {
		folds := candidateFolds[name]
		if len(folds) == 0 {
			continue
		}
		result := summarizeWFOCandidate(name, folds, out)
		out.Candidates = append(out.Candidates, result)
		if len(folds) > out.FoldCount {
			out.FoldCount = len(folds)
		}
		if (name == "teacher_blend_current" || name == "residual_override" || name == "residual_conservative_v2") && result.Verdict != PromoteStatusReject && result.MeanMARDelta > bestMAR {
			bestMAR = result.MeanMARDelta
			out.SelectedCandidate = name
		}
	}
	return out
}

func summarizeWFOCandidate(name string, folds []WFOCandidateFoldResult, gate *WFOLeaderboard) WFOCandidateResult {
	out := WFOCandidateResult{Name: name, Folds: folds, Verdict: PromoteStatusReject}
	roiDeltas := make([]float64, 0, len(folds))
	if len(folds) > 0 {
		out.WorstFoldROIDelta = folds[0].ROIDelta
		out.WorstFoldDDDelta = folds[0].DDDelta
	}
	for _, fold := range folds {
		roiDeltas = append(roiDeltas, fold.ROIDelta)
		out.MeanROIDelta += fold.ROIDelta
		out.MeanMARDelta += fold.MARDelta
		out.MeanDDDelta += fold.DDDelta
		out.MeanTurnoverDelta += fold.TurnoverDelta
		if fold.ROIDelta > 0 {
			out.PositiveROIDeltaFolds++
		}
		if fold.MARDelta > 0 {
			out.PositiveMARDeltaFolds++
		}
		if fold.DDDelta > 0 {
			out.FoldsWithWorseDD++
		}
		if fold.ROIDelta < out.WorstFoldROIDelta {
			out.WorstFoldROIDelta = fold.ROIDelta
		}
		if fold.DDDelta > out.WorstFoldDDDelta {
			out.WorstFoldDDDelta = fold.DDDelta
		}
		if fold.BeatsRule {
			out.FoldsBeatingRule++
		}
		if fold.BeatsAllControls {
			out.FoldsBeatingAllControls++
		}
	}
	count := float64(len(folds))
	if count <= 0 {
		return out
	}
	out.MeanROIDelta /= count
	out.MeanMARDelta /= count
	out.MeanDDDelta /= count
	out.MeanTurnoverDelta /= count
	out.MedianROIDelta = median(roiDeltas)
	out.PositiveROIDeltaFoldRatio = float64(out.PositiveROIDeltaFolds) / count
	out.PositiveMARDeltaFoldRatio = float64(out.PositiveMARDeltaFolds) / count
	ruleBeatRatio := float64(out.FoldsBeatingRule) / count
	controlBeatRatio := float64(out.FoldsBeatingAllControls) / count
	if name == "rule_only" {
		out.Verdict = PromoteStatusWatchlist
		return out
	}
	if len(folds) >= gate.RequiredFolds &&
		ruleBeatRatio >= gate.RequiredRuleBeatRatio &&
		controlBeatRatio >= gate.RequiredControlsBeatRatio &&
		out.PositiveMARDeltaFoldRatio >= gate.RequiredPositiveMARRatio &&
		out.WorstFoldDDDelta <= gate.MaxAllowedDDWorseningRatio &&
		out.MeanTurnoverDelta <= gate.MaxAllowedTurnoverDelta {
		out.Verdict = PromoteStatusPromote
		return out
	}
	if ruleBeatRatio >= 0.40 || controlBeatRatio >= 0.30 || out.PositiveMARDeltaFoldRatio >= 0.40 {
		out.Verdict = PromoteStatusWatchlist
	}
	return out
}

func buildFoldFailureResult(foldID string, testRows []store.KLine, ruleView, modelView, residualView, shuffledView, laggedView, neutralView ReplayMetricView) FoldFailureResult {
	regime := foldRegimeStats(testRows)
	out := FoldFailureResult{
		FoldID:             foldID,
		MarketRegimeHint:   regime.hint,
		RegimeHint:         regime.hint,
		TrendReturn:        regime.trendReturn,
		MaxDrawdown:        regime.maxDrawdown,
		RealizedVol:        regime.realizedVol,
		RuleROI:            ruleView.ROI,
		ModelROI:           modelView.ROI,
		ResidualROI:        residualView.ROI,
		ROIDelta:           modelView.ROI - ruleView.ROI,
		RuleMAR:            ruleView.MAR,
		ModelMAR:           modelView.MAR,
		ResidualMAR:        residualView.MAR,
		MARDelta:           modelView.MAR - ruleView.MAR,
		RuleMaxDD:          ruleView.MaxDrawdown,
		ModelMaxDD:         modelView.MaxDrawdown,
		ResidualMaxDD:      residualView.MaxDrawdown,
		MaxDDDelta:         modelView.MaxDrawdown - ruleView.MaxDrawdown,
		ShuffledROI:        shuffledView.ROI,
		LaggedROI:          laggedView.ROI,
		NeutralROI:         neutralView.ROI,
		ModelBeatsRule:     modelView.ROI > ruleView.ROI && modelView.MAR > ruleView.MAR,
		ModelBeatsShuffled: modelView.ROI > shuffledView.ROI && modelView.MAR > shuffledView.MAR,
		ModelBeatsLagged:   modelView.ROI > laggedView.ROI && modelView.MAR > laggedView.MAR,
		ModelBeatsNeutral:  modelView.ROI > neutralView.ROI && modelView.MAR > neutralView.MAR,
		ResidualBeatsRule:  residualView.ROI > ruleView.ROI && residualView.MAR > ruleView.MAR,
		ModelReducesDD:     modelView.MaxDrawdown < ruleView.MaxDrawdown,
		ModelImprovesMAR:   modelView.MAR > ruleView.MAR,
	}
	if len(testRows) > 0 {
		out.TestStart = dayString(testRows[0].OpenTime)
		out.TestEnd = dayString(testRows[len(testRows)-1].OpenTime)
	}
	out.ModelBeatsAllControls = out.ModelBeatsShuffled && out.ModelBeatsLagged && out.ModelBeatsNeutral
	out.ResidualBeatsAllControls = residualView.ROI > shuffledView.ROI && residualView.MAR > shuffledView.MAR &&
		residualView.ROI > laggedView.ROI && residualView.MAR > laggedView.MAR &&
		residualView.ROI > neutralView.ROI && residualView.MAR > neutralView.MAR
	if !out.ModelBeatsRule {
		out.ModelFailureReason = appendReason(out.ModelFailureReason, "model_loses_to_rule")
	}
	if !out.ModelBeatsShuffled {
		out.ModelFailureReason = appendReason(out.ModelFailureReason, "model_loses_to_shuffled")
	}
	if !out.ModelBeatsLagged {
		out.ModelFailureReason = appendReason(out.ModelFailureReason, "model_loses_to_lagged")
	}
	if !out.ModelBeatsNeutral {
		out.ModelFailureReason = appendReason(out.ModelFailureReason, "model_loses_to_neutral")
	}
	if out.ROIDelta > 0 && out.MaxDDDelta > 0 {
		out.ModelFailureReason = appendReason(out.ModelFailureReason, "model_improves_roi_but_worsens_dd")
	}
	if out.ModelReducesDD && modelView.ROI < ruleView.ROI && ruleView.ROI > 0.10 {
		out.ModelFailureReason = appendReason(out.ModelFailureReason, "model_reduces_dd_but_misses_rally")
	}
	if ruleView.Turnover > 0 && modelView.Turnover > ruleView.Turnover*1.50 {
		out.ModelFailureReason = appendReason(out.ModelFailureReason, "model_turnover_too_high")
	}
	if !out.ResidualBeatsRule {
		out.ResidualFailureReason = appendReason(out.ResidualFailureReason, "residual_loses_to_rule")
	}
	if !out.ResidualBeatsAllControls {
		out.ResidualFailureReason = appendReason(out.ResidualFailureReason, "residual_loses_to_control")
	}
	if residualView.MaxDrawdown > ruleView.MaxDrawdown*1.10 {
		out.ResidualFailureReason = appendReason(out.ResidualFailureReason, "residual_worsens_dd")
	}
	if ruleView.Turnover > 0 && residualView.Turnover > ruleView.Turnover*1.50 {
		out.ResidualFailureReason = appendReason(out.ResidualFailureReason, "residual_turnover_too_high")
	}
	out.FailureReason = append([]string(nil), out.ModelFailureReason...)
	return out
}

func buildFoldFailureDiagnosis(folds []FoldFailureResult) *FoldFailureDiagnosis {
	out := &FoldFailureDiagnosis{
		Folds:                   folds,
		ModelSuccessByRegime:    map[string]int{},
		ResidualSuccessByRegime: map[string]int{},
	}
	if len(folds) == 0 {
		return out
	}
	worstIdx := 0
	bestIdx := 0
	regimeScore := map[string]float64{}
	regimeCount := map[string]int{}
	for i, fold := range folds {
		if fold.ModelBeatsRule {
			out.FoldsModelBeatsRule++
		}
		if fold.ModelBeatsAllControls {
			out.FoldsModelBeatsAllControls++
			out.ModelSuccessByRegime[fold.RegimeHint]++
		}
		if fold.ModelReducesDD {
			out.FoldsModelReducesDD++
		}
		if fold.ModelImprovesMAR {
			out.FoldsModelImprovesMAR++
		}
		if fold.ResidualBeatsRule {
			out.FoldsResidualBeatsRule++
		}
		if fold.ResidualBeatsAllControls {
			out.FoldsResidualBeatsAllControls++
			out.ResidualSuccessByRegime[fold.RegimeHint]++
		}
		if fold.ROIDelta < folds[worstIdx].ROIDelta {
			worstIdx = i
		}
		if fold.ROIDelta > folds[bestIdx].ROIDelta {
			bestIdx = i
		}
		regimeScore[fold.RegimeHint] += fold.ROIDelta
		regimeCount[fold.RegimeHint]++
	}
	out.WorstFailureFold = folds[worstIdx].FoldID
	out.BestSuccessFold = folds[bestIdx].FoldID
	worstScore := math.Inf(1)
	bestScore := math.Inf(-1)
	for regime, score := range regimeScore {
		avg := score / float64(regimeCount[regime])
		if avg < worstScore {
			worstScore = avg
			out.WorstRegime = regime
		}
		if avg > bestScore {
			bestScore = avg
			out.BestRegime = regime
		}
	}
	return out
}

type foldRegime struct {
	hint        string
	trendReturn float64
	maxDrawdown float64
	realizedVol float64
}

func foldRegimeStats(testRows []store.KLine) foldRegime {
	if len(testRows) < 2 || testRows[0].Close <= 0 {
		return foldRegime{hint: "unknown"}
	}
	start := testRows[0].Close
	end := testRows[len(testRows)-1].Close
	ret := end/start - 1
	peak := start
	maxDD := 0.0
	returns := make([]float64, 0, len(testRows)-1)
	for _, row := range testRows {
		if row.Close > peak {
			peak = row.Close
		}
		if peak > 0 {
			maxDD = math.Max(maxDD, 1-row.Close/peak)
		}
	}
	for i := 1; i < len(testRows); i++ {
		if testRows[i-1].Close > 0 && testRows[i].Close > 0 {
			returns = append(returns, math.Log(testRows[i].Close/testRows[i-1].Close))
		}
	}
	vol := realizedVolFromReturns(returns)
	config := pricecycleml.DefaultConfig()
	daysSince := int((testRows[0].OpenTime - latestHalvingBefore(config.HalvingDatesMS, testRows[0].OpenTime)) / int64(24*time.Hour/time.Millisecond))
	hint := "sideways"
	switch {
	case daysSince >= 0 && daysSince <= 540:
		hint = "post_halving_window"
	case daysSince >= 900 && ret > 0.20:
		hint = "late_cycle_distribution"
	case maxDD > 0.35 && ret > -0.10:
		hint = "drawdown_recovery"
	case vol > 0.055:
		hint = "high_volatility"
	case ret > 0.25:
		hint = "bull_trend"
	case ret < -0.25:
		hint = "bear_trend"
	case math.Abs(ret) <= 0.25:
		hint = "sideways"
	default:
		hint = "unknown"
	}
	return foldRegime{hint: hint, trendReturn: ret, maxDrawdown: maxDD, realizedVol: vol}
}

func realizedVolFromReturns(values []float64) float64 {
	if len(values) < 2 {
		return 0
	}
	avg := mean(values)
	var variance float64
	for _, value := range values {
		diff := value - avg
		variance += diff * diff
	}
	return math.Sqrt(variance / float64(len(values)-1))
}

func latestHalvingBefore(halvings []int64, nowMS int64) int64 {
	latest := int64(0)
	for _, halving := range halvings {
		if halving <= nowMS && halving > latest {
			latest = halving
		}
	}
	return latest
}

func residualsByDecisionOpenTime(series ScoreSeries, evalStartMS int64) map[int64]float64 {
	points := eligibleScorePoints(series, evalStartMS)
	out := make(map[int64]float64, len(points))
	for _, point := range points {
		out[point.AsOf.DecisionForOpenTimeMS] = point.PredPositionResidual
	}
	return out
}

func buildLabelPurgeFoldAudit(foldID string, rawTrainRows, purgedTrainRows, testRows []store.KLine, dataset Dataset, maxHorizonDays int) LabelPurgeFoldAudit {
	audit := LabelPurgeFoldAudit{
		FoldID:                  foldID,
		MaxLabelHorizonDays:     maxHorizonDays,
		PurgedTrainTailDays:     maxHorizonDays,
		TrainSamplesBeforePurge: len(rawTrainRows),
		TrainSamplesAfterPurge:  len(dataset.Rows),
	}
	if len(rawTrainRows) > 0 {
		audit.TrainRawStart = dayString(rawTrainRows[0].OpenTime)
		audit.TrainRawEnd = dayString(rawTrainRows[len(rawTrainRows)-1].OpenTime)
	}
	if len(purgedTrainRows) > 0 {
		audit.TrainEffectiveStart = dayString(purgedTrainRows[0].OpenTime)
		audit.TrainEffectiveEnd = dayString(purgedTrainRows[len(purgedTrainRows)-1].OpenTime)
	}
	if len(dataset.Rows) > 0 {
		audit.TrainEffectiveStart = dayString(dataset.Rows[0].OpenTimeMS)
		audit.TrainEffectiveEnd = dayString(dataset.Rows[len(dataset.Rows)-1].OpenTimeMS)
	}
	if len(testRows) > 0 {
		audit.TestStart = dayString(testRows[0].OpenTime)
		audit.TestEnd = dayString(testRows[len(testRows)-1].OpenTime)
	}
	if len(dataset.Rows) == 0 || len(testRows) == 0 {
		audit.LabelPurgePassed = false
		return audit
	}
	effectiveEnd := time.UnixMilli(dataset.Rows[len(dataset.Rows)-1].OpenTimeMS).UTC()
	testStart := time.UnixMilli(testRows[0].OpenTime).UTC()
	audit.LabelPurgePassed = !effectiveEnd.AddDate(0, 0, maxHorizonDays).After(testStart)
	return audit
}

func purgeTrainRowsForLabelHorizon(trainRows []store.KLine, testStartMS int64, maxHorizonDays int) []store.KLine {
	if len(trainRows) == 0 || testStartMS <= 0 || maxHorizonDays <= 0 {
		return trainRows
	}
	cutoff := time.UnixMilli(testStartMS).UTC().AddDate(0, 0, -maxHorizonDays).UnixMilli()
	out := make([]store.KLine, 0, len(trainRows))
	for _, row := range trainRows {
		if row.OpenTime <= cutoff {
			out = append(out, row)
		}
	}
	return out
}

func dayString(openTimeMS int64) string {
	if openTimeMS <= 0 {
		return ""
	}
	return time.UnixMilli(openTimeMS).UTC().Format("2006-01-02")
}

func attachWalkForwardAggregates(report *WalkForwardReplay) {
	if report == nil || len(report.Folds) == 0 {
		if report != nil {
			report.AggregateVerdict = PromoteStatusWatchlist
		}
		return
	}
	roiDeltas := make([]float64, 0, len(report.Folds))
	marDeltas := make([]float64, 0, len(report.Folds))
	worstROI := report.Folds[0].ROIDelta
	worstDD := report.Folds[0].MaxDDDelta
	for _, fold := range report.Folds {
		roiDeltas = append(roiDeltas, fold.ROIDelta)
		marDeltas = append(marDeltas, fold.MARDelta)
		report.MeanROIDelta += fold.ROIDelta
		report.MeanMARDelta += fold.MARDelta
		report.MeanMaxDDDelta += fold.MaxDDDelta
		if fold.ROIDelta > 0 {
			report.PositiveROIDeltaFolds++
		}
		if fold.MARDelta > 0 {
			report.PositiveMARDeltaFolds++
		}
		if fold.MaxDDDelta > 0 {
			report.FoldsWithWorseDD++
		}
		if fold.ROIDelta < worstROI {
			worstROI = fold.ROIDelta
		}
		if fold.MaxDDDelta > worstDD {
			worstDD = fold.MaxDDDelta
		}
	}
	count := float64(len(report.Folds))
	report.MeanROIDelta /= count
	report.MeanMARDelta /= count
	report.MeanMaxDDDelta /= count
	report.PositiveROIDeltaFoldRatio = float64(report.PositiveROIDeltaFolds) / count
	report.PositiveMARDeltaFoldRatio = float64(report.PositiveMARDeltaFolds) / count
	report.MedianROIDelta = median(roiDeltas)
	report.WorstFoldROIDelta = worstROI
	report.WorstFoldDDDelta = worstDD
	switch {
	case report.PositiveROIDeltaFoldRatio >= 0.60 && report.PositiveMARDeltaFoldRatio >= 0.60 && report.WorstFoldDDDelta <= 0.10:
		report.AggregateVerdict = PromoteStatusPromote
	case report.PositiveROIDeltaFoldRatio >= 0.40 || report.PositiveMARDeltaFoldRatio >= 0.40:
		report.AggregateVerdict = PromoteStatusWatchlist
	default:
		report.AggregateVerdict = PromoteStatusReject
	}
	_ = marDeltas
}

func walkForwardNoLookaheadPassed(report *WalkForwardReplay) bool {
	if report == nil {
		return false
	}
	if len(report.Folds) == 0 {
		return true
	}
	for _, fold := range report.Folds {
		testStart, err := time.Parse("2006-01-02", fold.TestStart)
		if err != nil {
			return false
		}
		if fold.AsOfTrainEndTimeMS >= testStart.UnixMilli() {
			return false
		}
	}
	return true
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

func klineYears(rows []store.KLine) []int {
	seen := map[int]bool{}
	years := make([]int, 0)
	for _, row := range rows {
		year := time.UnixMilli(row.OpenTime).UTC().Year()
		if !seen[year] {
			seen[year] = true
			years = append(years, year)
		}
	}
	sort.Ints(years)
	return years
}

func rowsBeforeYear(rows []store.KLine, year int) []store.KLine {
	out := make([]store.KLine, 0, len(rows))
	for _, row := range rows {
		if time.UnixMilli(row.OpenTime).UTC().Year() < year {
			out = append(out, row)
		}
	}
	return out
}

func rowsInYear(rows []store.KLine, year int) []store.KLine {
	out := make([]store.KLine, 0, 366)
	for _, row := range rows {
		if time.UnixMilli(row.OpenTime).UTC().Year() == year {
			out = append(out, row)
		}
	}
	return out
}

func rowsThroughTime(rows []store.KLine, endMS int64) []store.KLine {
	out := make([]store.KLine, 0, len(rows))
	for _, row := range rows {
		if row.OpenTime <= endMS {
			out = append(out, row)
		}
	}
	return out
}

func foldID(testYear int) string {
	return "wf_" + time.Date(testYear, time.January, 1, 0, 0, 0, 0, time.UTC).Format("2006")
}

func finiteOrZero(value float64) float64 {
	if math.IsNaN(value) || math.IsInf(value, 0) {
		return 0
	}
	return value
}
