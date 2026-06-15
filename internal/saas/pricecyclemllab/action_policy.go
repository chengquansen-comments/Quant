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
	actionPolicyDefault             = "action_edge_bins_balanced"
	actionPolicyMinActiveBinSamples = 20
	actionPolicyMinActiveCoverage   = 0.05
)

type actionPolicySpec struct {
	name        string
	description string
	bins        map[int]actionPolicyBinConfig
}

type actionPolicyBinConfig struct {
	buy        float64
	sell       float64
	trend      float64
	risk       float64
	confidence float64
	available  bool
}

type actionPolicySample struct {
	point      ScorePoint
	edge       float64
	confidence float64
	bin        int
	binName    string
}

func actionPolicySpecs() []actionPolicySpec {
	return []actionPolicySpec{
		{
			name:        actionPolicyDefault,
			description: "as-of edge quintiles: q5/q4 add exposure, q3 neutral, q2/q1 trim risk",
			bins: map[int]actionPolicyBinConfig{
				1: {buy: 24, sell: 78, trend: 30, risk: 82, confidence: 0.85, available: true},
				2: {buy: 40, sell: 62, trend: 42, risk: 64, confidence: 0.65, available: true},
				3: {buy: 50, sell: 50, trend: 50, risk: 50, confidence: 0.00, available: true},
				4: {buy: 64, sell: 36, trend: 60, risk: 40, confidence: 0.65, available: true},
				5: {buy: 82, sell: 18, trend: 74, risk: 26, confidence: 0.85, available: true},
			},
		},
		{
			name:        "action_edge_bins_long_only",
			description: "as-of edge quintiles: q5/q4 can add exposure; q1-q3 are neutral",
			bins: map[int]actionPolicyBinConfig{
				1: {buy: 50, sell: 50, trend: 50, risk: 50, confidence: 0.00, available: true},
				2: {buy: 50, sell: 50, trend: 50, risk: 50, confidence: 0.00, available: true},
				3: {buy: 50, sell: 50, trend: 50, risk: 50, confidence: 0.00, available: true},
				4: {buy: 62, sell: 38, trend: 58, risk: 42, confidence: 0.55, available: true},
				5: {buy: 78, sell: 24, trend: 72, risk: 30, confidence: 0.75, available: true},
			},
		},
		{
			name:        "action_edge_bins_risk_trim",
			description: "as-of edge quintiles: q1/q2 trim risk; q3-q5 are neutral",
			bins: map[int]actionPolicyBinConfig{
				1: {buy: 30, sell: 78, trend: 34, risk: 84, confidence: 0.85, available: true},
				2: {buy: 42, sell: 64, trend: 44, risk: 68, confidence: 0.65, available: true},
				3: {buy: 50, sell: 50, trend: 50, risk: 50, confidence: 0.00, available: true},
				4: {buy: 50, sell: 50, trend: 50, risk: 50, confidence: 0.00, available: true},
				5: {buy: 50, sell: 50, trend: 50, risk: 50, confidence: 0.00, available: true},
			},
		},
		{
			name:        "action_edge_bins_top_only",
			description: "as-of edge quintiles: only q5 can add exposure; all other bins are neutral",
			bins: map[int]actionPolicyBinConfig{
				1: {buy: 50, sell: 50, trend: 50, risk: 50, confidence: 0.00, available: true},
				2: {buy: 50, sell: 50, trend: 50, risk: 50, confidence: 0.00, available: true},
				3: {buy: 50, sell: 50, trend: 50, risk: 50, confidence: 0.00, available: true},
				4: {buy: 50, sell: 50, trend: 50, risk: 50, confidence: 0.00, available: true},
				5: {buy: 86, sell: 18, trend: 78, risk: 22, confidence: 0.85, available: true},
			},
		},
	}
}

func actionPolicyCandidateNames() []string {
	specs := actionPolicySpecs()
	out := make([]string, 0, len(specs))
	for _, spec := range specs {
		out = append(out, spec.name)
	}
	return out
}

func buildActionPolicyMatrix(ctx context.Context, bars []quant.Bar, evalStartMS int64, params pricecycleml.Params, series ScoreSeries, ruleOnly backtest.Metrics, walkForward *WalkForwardReplay) (*ActionPolicyMatrix, error) {
	out := &ActionPolicyMatrix{
		DefaultPolicy: actionPolicyDefault,
		Verdict:       PromoteStatusReject,
		Notes: []string{
			"diagnostic-only action policy replay; no strategy Step or gene library mutation",
			"TCN/PatchTST scores are Go surrogate score patches, not PyTorch deep models",
			"edge quintiles are assigned with expanding as-of history and execute on t+1",
		},
	}
	ruleView := replayMetricView(ruleOnly)
	for _, spec := range actionPolicySpecs() {
		runtimeScores := actionPolicyRuntimeScoresByDecisionOpenTime(series, evalStartMS, spec)
		metrics, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, runtimeScores)
		if err != nil {
			return nil, err
		}
		policySeries := scoreSeriesWithRuntimePatches(series, runtimeScores)
		controls, err := buildNegativeControls(ctx, bars, evalStartMS, params, policySeries, ruleOnly, metrics)
		if err != nil {
			return nil, err
		}
		view := replayMetricView(metrics)
		controlsBeaten, controlsTotal, primaryFailure := actionPolicyControlsBeaten(controls)
		wfo := actionPolicyWFOSummary(findWFOCandidate(walkForward, spec.name))
		binAttribution := buildActionPolicyBinAttribution(bars, evalStartMS, series, ruleOnly, metrics)
		activeSamples, activeCoverage, smallestActiveBin, sampleGatePassed, sampleFailure := actionPolicyActivationAudit(spec, binAttribution)
		failureReason := append([]string(nil), sampleFailure...)
		if primaryFailure != "" {
			failureReason = appendReason(failureReason, primaryFailure)
		}
		run := ActionPolicyRun{
			Name:                   spec.name,
			Description:            spec.description,
			Replay:                 view,
			ROIDelta:               view.ROI - ruleView.ROI,
			MARDelta:               view.MAR - ruleView.MAR,
			MaxDDDelta:             view.MaxDrawdown - ruleView.MaxDrawdown,
			TurnoverDelta:          view.Turnover - ruleView.Turnover,
			AvgPositionDelta:       view.AvgPosition - ruleView.AvgPosition,
			NegativeControlsPassed: controls.Passed,
			ControlsBeaten:         controlsBeaten,
			ControlsTotal:          controlsTotal,
			ActiveSampleCount:      activeSamples,
			ActiveCoverage:         activeCoverage,
			MinActiveBinSamples:    actionPolicyMinActiveBinSamples,
			SmallestActiveBin:      smallestActiveBin,
			SampleGatePassed:       sampleGatePassed,
			PrimaryFailure:         primaryFailure,
			FailureReason:          failureReason,
			WalkForward:            wfo,
			BinAttribution:         binAttribution,
		}
		if run.PrimaryFailure == "" && len(run.FailureReason) > 0 {
			run.PrimaryFailure = run.FailureReason[0]
		}
		run.Status = actionPolicyRunStatus(run)
		out.Runs = append(out.Runs, run)
	}
	attachActionPolicyMatrixSummary(out)
	return out, nil
}

func runActionPolicyWFOCandidate(ctx context.Context, bars []quant.Bar, evalStartMS int64, params pricecycleml.Params, series ScoreSeries, spec actionPolicySpec, seed int64) (backtest.Metrics, []ReplayMetricView, error) {
	runtimeScores := actionPolicyRuntimeScoresByDecisionOpenTime(series, evalStartMS, spec)
	policyReplay, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, runtimeScores)
	if err != nil {
		return backtest.Metrics{}, nil, err
	}
	policySeries := scoreSeriesWithRuntimePatches(series, runtimeScores)
	schedule := rebalanceScheduleFromMetrics(policyReplay)
	shuffledScores := shuffledRuntimeScoresByDecisionOpenTime(policySeries, evalStartMS, seed)
	laggedScores := laggedRuntimeScoresByDecisionOpenTime(policySeries, evalStartMS, 30)
	neutralScores := neutralRuntimeScoresByDecisionOpenTime(policySeries, evalStartMS)
	shuffledReplay, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, scheduleMatchedRuntimeScoresByDecisionOpenTime(shuffledScores, schedule))
	if err != nil {
		return backtest.Metrics{}, nil, err
	}
	laggedReplay, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, scheduleMatchedRuntimeScoresByDecisionOpenTime(laggedScores, schedule))
	if err != nil {
		return backtest.Metrics{}, nil, err
	}
	neutralReplay, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, scheduleMatchedRuntimeScoresByDecisionOpenTime(neutralScores, schedule))
	if err != nil {
		return backtest.Metrics{}, nil, err
	}
	return policyReplay, []ReplayMetricView{replayMetricView(shuffledReplay), replayMetricView(laggedReplay), replayMetricView(neutralReplay)}, nil
}

func actionPolicyRuntimeScoresByDecisionOpenTime(series ScoreSeries, evalStartMS int64, spec actionPolicySpec) map[int64]map[string]any {
	samples := actionPolicySamples(series, evalStartMS)
	out := make(map[int64]map[string]any, len(samples))
	for _, sample := range samples {
		cfg, ok := spec.bins[sample.bin]
		if !ok {
			cfg = spec.bins[3]
		}
		out[sample.point.AsOf.DecisionForOpenTimeMS] = actionPolicyRuntimePatch(cfg, sample.confidence)
	}
	return out
}

func actionPolicySamples(series ScoreSeries, evalStartMS int64) []actionPolicySample {
	points := append([]ScorePoint(nil), series.Points...)
	sort.Slice(points, func(i, j int) bool {
		left := points[i].AsOf.AsOfOpenTimeMS
		if left == 0 {
			left = points[i].OpenTimeMS
		}
		right := points[j].AsOf.AsOfOpenTimeMS
		if right == 0 {
			right = points[j].OpenTimeMS
		}
		return left < right
	})
	history := make([]float64, 0, len(points))
	out := make([]actionPolicySample, 0, len(points))
	for _, point := range points {
		decisionOpenTime := point.AsOf.DecisionForOpenTimeMS
		if decisionOpenTime == 0 {
			continue
		}
		asOfOpenTime := point.AsOf.AsOfOpenTimeMS
		if asOfOpenTime == 0 {
			asOfOpenTime = point.OpenTimeMS
		}
		if decisionOpenTime <= asOfOpenTime {
			continue
		}
		edge, _, confidence := researchScoreEdge(point)
		if !isFiniteFloat(edge) {
			continue
		}
		if decisionOpenTime < evalStartMS {
			history = append(history, edge)
			continue
		}
		if point.AsOf.AsOfTrainEndTimeMS > 0 && asOfOpenTime < point.AsOf.AsOfTrainEndTimeMS {
			continue
		}
		bin := actionPolicyBinFromHistory(history, edge)
		out = append(out, actionPolicySample{
			point:      point,
			edge:       edge,
			confidence: confidence,
			bin:        bin,
			binName:    actionPolicyBinName(bin),
		})
		history = append(history, edge)
	}
	return out
}

func actionPolicyBinFromHistory(history []float64, edge float64) int {
	if len(history) < 80 {
		return 3
	}
	lessOrEqual := 0
	for _, value := range history {
		if value <= edge {
			lessOrEqual++
		}
	}
	pct := float64(lessOrEqual+1) / float64(len(history)+1)
	switch {
	case pct <= 0.20:
		return 1
	case pct <= 0.40:
		return 2
	case pct <= 0.60:
		return 3
	case pct <= 0.80:
		return 4
	default:
		return 5
	}
}

func actionPolicyBinName(bin int) string {
	switch bin {
	case 1:
		return "q1_low_edge"
	case 2:
		return "q2"
	case 3:
		return "q3"
	case 4:
		return "q4"
	case 5:
		return "q5_high_edge"
	default:
		return "unknown"
	}
}

func actionPolicyRuntimePatch(cfg actionPolicyBinConfig, confidence float64) map[string]any {
	layer := ScoreLayer{
		BuyScore:          quant.ClipFloat64(cfg.buy, 0, 100),
		SellScore:         quant.ClipFloat64(cfg.sell, 0, 100),
		TrendScore:        quant.ClipFloat64(cfg.trend, 0, 100),
		DrawdownRiskScore: quant.ClipFloat64(cfg.risk, 0, 100),
		Confidence:        quant.ClipFloat64(cfg.confidence*(0.50+0.50*confidence), 0, 0.95),
		Available:         cfg.available,
	}
	return map[string]any{
		"tcn_scores":      scoreLayerMap(layer),
		"patchtst_scores": scoreLayerMap(layer),
	}
}

func scoreSeriesWithRuntimePatches(series ScoreSeries, patches map[int64]map[string]any) ScoreSeries {
	out := series
	out.Points = append([]ScorePoint(nil), series.Points...)
	for i := range out.Points {
		decisionOpenTime := out.Points[i].AsOf.DecisionForOpenTimeMS
		if patch, ok := patches[decisionOpenTime]; ok {
			out.Points[i].RuntimeStatePatch = patch
			continue
		}
		out.Points[i].RuntimeStatePatch = neutralRuntimePatch()
	}
	return out
}

func buildActionPolicyBinAttribution(bars []quant.Bar, evalStartMS int64, series ScoreSeries, ruleOnly, policyReplay backtest.Metrics) []ActionPolicyBinAttribution {
	bins := make([]ActionPolicyBinAttribution, 5)
	for i := range bins {
		bins[i].Bin = actionPolicyBinName(i + 1)
	}
	samples := actionPolicySamples(series, evalStartMS)
	if len(samples) == 0 {
		return bins
	}
	startIdx := firstQuantBarIndexAtOrAfter(bars, evalStartMS)
	if startIdx < 0 {
		return bins
	}
	byOpen := make(map[int64]int, len(bars))
	for i, bar := range bars {
		byOpen[bar.OpenTime] = i
	}
	winCounts := make([]int, len(bins))
	for _, sample := range samples {
		if sample.bin < 1 || sample.bin > len(bins) {
			continue
		}
		barIdx, ok := byOpen[sample.point.AsOf.DecisionForOpenTimeMS]
		if !ok {
			continue
		}
		curveIdx := barIdx - startIdx
		if curveIdx <= 0 || curveIdx >= len(ruleOnly.EquityCurve) || curveIdx >= len(policyReplay.EquityCurve) {
			continue
		}
		bin := &bins[sample.bin-1]
		bin.SampleCount++
		bin.AvgEdge += sample.edge
		bin.AvgConfidence += sample.confidence
		if curveIdx < len(ruleOnly.PositionCurve) && curveIdx < len(policyReplay.PositionCurve) {
			bin.AvgPositionDelta += policyReplay.PositionCurve[curveIdx] - ruleOnly.PositionCurve[curveIdx]
		}
		ruleRet := safeReturn(ruleOnly.EquityCurve[curveIdx-1], ruleOnly.EquityCurve[curveIdx])
		policyRet := safeReturn(policyReplay.EquityCurve[curveIdx-1], policyReplay.EquityCurve[curveIdx])
		delta := policyRet - ruleRet
		bin.RealizedROIDelta += delta
		if delta > 0 {
			winCounts[sample.bin-1]++
		}
		if barIdx+90 < len(bars) {
			bin.AvgNext90DReturn += safeReturn(bars[barIdx].Close, bars[barIdx+90].Close)
			bin.AvgForwardDD90 += forwardDrawdown(bars, barIdx, 90)
		}
	}
	for i := range bins {
		if bins[i].SampleCount == 0 {
			continue
		}
		scale := float64(bins[i].SampleCount)
		bins[i].AvgEdge /= scale
		bins[i].AvgConfidence /= scale
		bins[i].AvgPositionDelta /= scale
		bins[i].RealizedROIDelta /= scale
		bins[i].WinRateVsRule = float64(winCounts[i]) / scale
		bins[i].AvgNext90DReturn /= scale
		bins[i].AvgForwardDD90 /= scale
	}
	return bins
}

func actionPolicyActivationAudit(spec actionPolicySpec, bins []ActionPolicyBinAttribution) (int, float64, int, bool, []string) {
	totalSamples := 0
	activeSamples := 0
	maxIntValue := int(^uint(0) >> 1)
	smallestActiveBin := maxIntValue
	reasons := []string{}
	for i, bin := range bins {
		totalSamples += bin.SampleCount
		cfg, ok := spec.bins[i+1]
		if !ok || cfg.confidence <= 0 {
			continue
		}
		activeSamples += bin.SampleCount
		if bin.SampleCount < smallestActiveBin {
			smallestActiveBin = bin.SampleCount
		}
		if bin.SampleCount < actionPolicyMinActiveBinSamples {
			reasons = appendReason(reasons, "active_bin_sample_too_small_"+bin.Bin)
		}
	}
	if smallestActiveBin == maxIntValue {
		smallestActiveBin = 0
	}
	coverage := 0.0
	if totalSamples > 0 {
		coverage = float64(activeSamples) / float64(totalSamples)
	}
	if activeSamples == 0 {
		reasons = appendReason(reasons, "no_active_policy_samples")
	}
	if coverage < actionPolicyMinActiveCoverage {
		reasons = appendReason(reasons, "active_coverage_too_low")
	}
	return activeSamples, coverage, smallestActiveBin, len(reasons) == 0, reasons
}

func actionPolicyControlsBeaten(controls *NegativeControlReport) (int, int, string) {
	if controls == nil {
		return 0, 0, "negative_controls_missing"
	}
	model := controls.ModelReplay
	candidates := []struct {
		name string
		view ReplayMetricView
	}{
		{name: "shuffled", view: controls.ShuffledScoreReplay},
		{name: "lagged", view: controls.LaggedScoreReplay},
		{name: "neutral", view: controls.NeutralScoreReplay},
	}
	if controls.ScheduleMatchedShuffledReplay != nil {
		candidates = append(candidates, struct {
			name string
			view ReplayMetricView
		}{name: "schedule_matched_shuffled", view: *controls.ScheduleMatchedShuffledReplay})
	}
	if controls.ScheduleMatchedLaggedReplay != nil {
		candidates = append(candidates, struct {
			name string
			view ReplayMetricView
		}{name: "schedule_matched_lagged", view: *controls.ScheduleMatchedLaggedReplay})
	}
	if controls.ScheduleMatchedNeutralReplay != nil {
		candidates = append(candidates, struct {
			name string
			view ReplayMetricView
		}{name: "schedule_matched_neutral", view: *controls.ScheduleMatchedNeutralReplay})
	}
	beaten := 0
	primaryFailure := ""
	for _, candidate := range candidates {
		if model.ROI > candidate.view.ROI && model.MAR > candidate.view.MAR {
			beaten++
			continue
		}
		if primaryFailure == "" {
			primaryFailure = "loses_to_" + candidate.name
		}
	}
	return beaten, len(candidates), primaryFailure
}

func actionPolicyWFOSummary(candidate *WFOCandidateResult) *ActionPolicyWalkForwardSummary {
	if candidate == nil {
		return nil
	}
	out := &ActionPolicyWalkForwardSummary{
		FoldCount:                 len(candidate.Folds),
		MeanROIDelta:              candidate.MeanROIDelta,
		MedianROIDelta:            candidate.MedianROIDelta,
		PositiveROIDeltaFoldRatio: candidate.PositiveROIDeltaFoldRatio,
		MeanMARDelta:              candidate.MeanMARDelta,
		PositiveMARDeltaFoldRatio: candidate.PositiveMARDeltaFoldRatio,
		MeanDDDelta:               candidate.MeanDDDelta,
		WorstFoldROIDelta:         candidate.WorstFoldROIDelta,
		WorstFoldDDDelta:          candidate.WorstFoldDDDelta,
		FoldsBeatingRule:          candidate.FoldsBeatingRule,
		FoldsBeatingAllControls:   candidate.FoldsBeatingAllControls,
		Folds:                     append([]WFOCandidateFoldResult(nil), candidate.Folds...),
	}
	if out.FoldCount > 0 {
		out.FoldsBeatingAllControlsRatio = float64(out.FoldsBeatingAllControls) / float64(out.FoldCount)
		out.WorstFold = out.Folds[0].FoldID
		for _, fold := range out.Folds {
			if fold.ROIDelta < out.WorstFoldROIDelta {
				out.WorstFoldROIDelta = fold.ROIDelta
				out.WorstFold = fold.FoldID
			}
		}
	}
	out.Verdict = PromoteStatusReject
	switch {
	case out.FoldCount >= 5 &&
		out.MeanROIDelta > 0 &&
		out.MeanMARDelta > 0 &&
		out.PositiveROIDeltaFoldRatio >= 0.60 &&
		out.PositiveMARDeltaFoldRatio >= 0.60 &&
		out.FoldsBeatingAllControlsRatio >= 0.60 &&
		out.WorstFoldDDDelta <= 0.10:
		out.Verdict = PromoteStatusPromote
	case out.PositiveROIDeltaFoldRatio >= 0.40 || out.PositiveMARDeltaFoldRatio >= 0.40 || out.FoldsBeatingAllControlsRatio >= 0.40:
		out.Verdict = PromoteStatusWatchlist
	}
	return out
}

func actionPolicyRunStatus(run ActionPolicyRun) string {
	if !run.SampleGatePassed {
		return PromoteStatusReject
	}
	if run.WalkForward == nil {
		if run.ROIDelta > 0 && run.MARDelta > 0 && run.NegativeControlsPassed {
			return PromoteStatusWatchlist
		}
		return PromoteStatusReject
	}
	if run.WalkForward.Verdict == PromoteStatusPromote && run.NegativeControlsPassed {
		return PromoteStatusPromote
	}
	wfoPositive := run.WalkForward.MeanROIDelta > 0 && run.WalkForward.MeanMARDelta > 0
	if (run.WalkForward.Verdict == PromoteStatusWatchlist && wfoPositive) || (run.ROIDelta > 0 && run.MARDelta > 0 && run.NegativeControlsPassed) {
		return PromoteStatusWatchlist
	}
	return PromoteStatusReject
}

func attachActionPolicyMatrixSummary(matrix *ActionPolicyMatrix) {
	if matrix == nil || len(matrix.Runs) == 0 {
		return
	}
	bestIdx := 0
	for i := range matrix.Runs {
		if actionPolicyRunRankScore(matrix.Runs[i]) > actionPolicyRunRankScore(matrix.Runs[bestIdx]) {
			bestIdx = i
		}
	}
	matrix.BestPolicy = matrix.Runs[bestIdx].Name
	matrix.Verdict = matrix.Runs[bestIdx].Status
}

func actionPolicyRunRankScore(run ActionPolicyRun) float64 {
	if !run.SampleGatePassed {
		return -1000 + run.MARDelta + run.ROIDelta
	}
	statusScore := 0.0
	switch run.Status {
	case PromoteStatusPromote:
		statusScore = 3
	case PromoteStatusWatchlist:
		statusScore = 2
	default:
		statusScore = 1
	}
	wfoROI := run.ROIDelta
	wfoMAR := run.MARDelta
	controlRatio := 0.0
	if run.ControlsTotal > 0 {
		controlRatio = float64(run.ControlsBeaten) / float64(run.ControlsTotal)
	}
	if run.WalkForward != nil {
		wfoROI = run.WalkForward.MeanROIDelta
		wfoMAR = run.WalkForward.MeanMARDelta
		controlRatio = run.WalkForward.FoldsBeatingAllControlsRatio
	}
	return statusScore*1000 + wfoMAR*100 + wfoROI*20 + controlRatio
}

func isFiniteFloat(value float64) bool {
	return !math.IsNaN(value) && !math.IsInf(value, 0)
}
