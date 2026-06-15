package pricecyclemllab

import (
	"context"
	"math"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/cyclepivot"
	"quantsaas/internal/strategies/cyclepivotalpha"
	"quantsaas/internal/strategies/cyclepivotflex"
	"quantsaas/internal/strategies/cyclepivotflexv2"
	"quantsaas/internal/strategies/cyclepivotma"
	"quantsaas/internal/strategies/cyclepivotplus"
	"quantsaas/internal/strategies/pricecycleml"
)

const (
	ruleAlphaBaselineStrategyID         = cyclepivot.StrategyID
	ruleAlphaModeExistingTemplateReplay = "existing_strategy_template_forward_replay"
	ruleAlphaRequiredFoldRatio          = 0.60
	ruleAlphaMaxAllowedDDWorsening      = 0.10
)

type ruleAlphaSpec struct {
	name       string
	strategyID string
	family     string
	run        func(context.Context, []quant.Bar, int64) (backtest.Metrics, error)
}

func buildRuleAlphaMatrix(ctx context.Context, rows []store.KLine, evalStartMS int64, priceParams pricecycleml.Params) (*RuleAlphaMatrix, error) {
	bars := barsFromKLines(rows)
	specs := ruleAlphaSpecs(priceParams)
	if len(specs) == 0 {
		return nil, nil
	}
	baseline := specs[0]
	baselineMetrics, err := baseline.run(ctx, bars, evalStartMS)
	if err != nil {
		return nil, err
	}
	baselineView := replayMetricView(baselineMetrics)
	out := &RuleAlphaMatrix{
		BaselineStrategyID: ruleAlphaBaselineStrategyID,
		Mode:               ruleAlphaModeExistingTemplateReplay,
		ExecutionMode:      ExecutionModeNextBarOpen,
		DataPolicy:         DataPolicyBTCOHLCCycleOnly,
		NoLookaheadPassed:  true,
		Verdict:            PromoteStatusReject,
		Notes: []string{
			"diagnostic-only rule alpha replay; no strategy Step or gene library mutation",
			"candidate set uses existing documented BTC spot templates only",
			"adapter passes bars only through the current decision bar; default execution remains t+1",
			"single replay is a smoke test; status is driven by yearly forward replay versus cyclepivot baseline",
		},
	}
	for _, spec := range specs {
		metrics := baselineMetrics
		if spec.strategyID != baseline.strategyID {
			metrics, err = spec.run(ctx, bars, evalStartMS)
			if err != nil {
				return nil, err
			}
		}
		view := replayMetricView(metrics)
		wfo, err := buildRuleAlphaWalkForward(ctx, rows, baseline, spec)
		if err != nil {
			return nil, err
		}
		run := RuleAlphaRun{
			Name:            spec.name,
			StrategyID:      spec.strategyID,
			Family:          spec.family,
			Replay:          view,
			DeltaVsBaseline: ruleAlphaDelta(view, baselineView),
			WalkForward:     wfo,
		}
		run.Status, run.FailureReason = ruleAlphaStatus(spec, run)
		out.Runs = append(out.Runs, run)
	}
	attachRuleAlphaSummary(out)
	return out, nil
}

func ruleAlphaSpecs(priceParams pricecycleml.Params) []ruleAlphaSpec {
	return []ruleAlphaSpec{
		{
			name:       "cyclepivot_baseline",
			strategyID: cyclepivot.StrategyID,
			family:     "baseline",
			run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, error) {
				return backtest.RunCyclePivotBacktest(ctx, bars, evalStartMS, cyclepivot.DefaultParams(), defaultReplayLotStep, defaultReplayLotMin)
			},
		},
		{
			name:       "cyclepivot_plus",
			strategyID: cyclepivotplus.StrategyID,
			family:     "cyclepivot_variant",
			run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, error) {
				return backtest.RunCyclePivotPlusBacktest(ctx, bars, evalStartMS, cyclepivotplus.DefaultParams(), defaultReplayLotStep, defaultReplayLotMin)
			},
		},
		{
			name:       "cyclepivot_alpha",
			strategyID: cyclepivotalpha.StrategyID,
			family:     "cyclepivot_variant",
			run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, error) {
				return backtest.RunCyclePivotAlphaBacktest(ctx, bars, evalStartMS, cyclepivotalpha.DefaultParams(), defaultReplayLotStep, defaultReplayLotMin)
			},
		},
		{
			name:       "cyclepivot_ma",
			strategyID: cyclepivotma.StrategyID,
			family:     "cyclepivot_variant",
			run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, error) {
				return backtest.RunCyclePivotMABacktest(ctx, bars, evalStartMS, cyclepivotma.DefaultParams(), defaultReplayLotStep, defaultReplayLotMin)
			},
		},
		{
			name:       "cyclepivot_flex",
			strategyID: cyclepivotflex.StrategyID,
			family:     "cyclepivot_variant",
			run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, error) {
				return backtest.RunCyclePivotFlexBacktest(ctx, bars, evalStartMS, cyclepivotflex.DefaultParams(), defaultReplayLotStep, defaultReplayLotMin)
			},
		},
		{
			name:       "cyclepivot_flex_v2",
			strategyID: cyclepivotflexv2.StrategyID,
			family:     "cyclepivot_variant",
			run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, error) {
				return backtest.RunCyclePivotFlexV2Backtest(ctx, bars, evalStartMS, cyclepivotflexv2.DefaultParams(), defaultReplayLotStep, defaultReplayLotMin)
			},
		},
		{
			name:       "pricecycleml_rule_only",
			strategyID: pricecycleml.StrategyID,
			family:     "pricecycleml_rule_layer",
			run: func(ctx context.Context, bars []quant.Bar, evalStartMS int64) (backtest.Metrics, error) {
				return backtest.RunPriceCycleMLBacktest(ctx, bars, evalStartMS, priceParams, defaultReplayLotStep, defaultReplayLotMin)
			},
		},
	}
}

func buildRuleAlphaWalkForward(ctx context.Context, rows []store.KLine, baseline, candidate ruleAlphaSpec) (*RuleAlphaWalkForward, error) {
	years := klineYears(rows)
	out := &RuleAlphaWalkForward{
		MaxAllowedDDWorseningRatio: ruleAlphaMaxAllowedDDWorsening,
		RequiredPositiveFoldRatio:  ruleAlphaRequiredFoldRatio,
		RequiredBaselineBeatRatio:  ruleAlphaRequiredFoldRatio,
		Verdict:                    PromoteStatusReject,
	}
	if len(years) < 2 {
		return out, nil
	}
	for _, testYear := range years[1:] {
		testRows := rowsInYear(rows, testYear)
		if len(testRows) == 0 {
			continue
		}
		allRows := rowsThroughTime(rows, testRows[len(testRows)-1].OpenTime)
		bars := barsFromKLines(allRows)
		testStartMS := testRows[0].OpenTime
		baselineMetrics, err := baseline.run(ctx, bars, testStartMS)
		if err != nil {
			return nil, err
		}
		candidateMetrics := baselineMetrics
		if candidate.strategyID != baseline.strategyID {
			candidateMetrics, err = candidate.run(ctx, bars, testStartMS)
			if err != nil {
				return nil, err
			}
		}
		out.Folds = append(out.Folds, ruleAlphaFoldResult(foldID(testYear), testRows, replayMetricView(baselineMetrics), replayMetricView(candidateMetrics)))
	}
	attachRuleAlphaWalkForwardSummary(out)
	return out, nil
}

func ruleAlphaFoldResult(foldID string, testRows []store.KLine, baseline, candidate ReplayMetricView) RuleAlphaFoldResult {
	out := RuleAlphaFoldResult{
		FoldID:               foldID,
		BaselineROI:          baseline.ROI,
		CandidateROI:         candidate.ROI,
		ROIDelta:             candidate.ROI - baseline.ROI,
		BaselineMAR:          baseline.MAR,
		CandidateMAR:         candidate.MAR,
		MARDelta:             candidate.MAR - baseline.MAR,
		BaselineMaxDD:        baseline.MaxDrawdown,
		CandidateMaxDD:       candidate.MaxDrawdown,
		MaxDDDelta:           candidate.MaxDrawdown - baseline.MaxDrawdown,
		BaselineTurnover:     baseline.Turnover,
		CandidateTurnover:    candidate.Turnover,
		TurnoverDelta:        candidate.Turnover - baseline.Turnover,
		BaselineAvgPosition:  baseline.AvgPosition,
		CandidateAvgPosition: candidate.AvgPosition,
		AvgPositionDelta:     candidate.AvgPosition - baseline.AvgPosition,
	}
	if len(testRows) > 0 {
		out.TestStart = dayString(testRows[0].OpenTime)
		out.TestEnd = dayString(testRows[len(testRows)-1].OpenTime)
	}
	out.BeatsBaseline = out.ROIDelta > 0 && out.MARDelta > 0
	return out
}

func attachRuleAlphaWalkForwardSummary(out *RuleAlphaWalkForward) {
	if out == nil || len(out.Folds) == 0 {
		return
	}
	roiDeltas := make([]float64, 0, len(out.Folds))
	out.WorstFoldROIDelta = out.Folds[0].ROIDelta
	out.WorstFoldDDDelta = out.Folds[0].MaxDDDelta
	for _, fold := range out.Folds {
		roiDeltas = append(roiDeltas, fold.ROIDelta)
		out.MeanROIDelta += fold.ROIDelta
		out.MeanMARDelta += fold.MARDelta
		out.MeanDDDelta += fold.MaxDDDelta
		if fold.ROIDelta > 0 {
			out.PositiveROIDeltaFolds++
		}
		if fold.MARDelta > 0 {
			out.PositiveMARDeltaFolds++
		}
		if fold.BeatsBaseline {
			out.FoldsBeatingBaseline++
		}
		if fold.ROIDelta < out.WorstFoldROIDelta {
			out.WorstFoldROIDelta = fold.ROIDelta
		}
		if fold.MaxDDDelta > out.WorstFoldDDDelta {
			out.WorstFoldDDDelta = fold.MaxDDDelta
		}
	}
	count := float64(len(out.Folds))
	out.FoldCount = len(out.Folds)
	out.MeanROIDelta /= count
	out.MeanMARDelta /= count
	out.MeanDDDelta /= count
	out.MedianROIDelta = median(roiDeltas)
	out.PositiveROIDeltaFoldRatio = float64(out.PositiveROIDeltaFolds) / count
	out.PositiveMARDeltaFoldRatio = float64(out.PositiveMARDeltaFolds) / count
	out.FoldsBeatingBaselineRatio = float64(out.FoldsBeatingBaseline) / count
	switch {
	case out.FoldCount >= 5 &&
		out.MeanROIDelta > 0 &&
		out.MeanMARDelta > 0 &&
		out.PositiveROIDeltaFoldRatio >= ruleAlphaRequiredFoldRatio &&
		out.PositiveMARDeltaFoldRatio >= ruleAlphaRequiredFoldRatio &&
		out.FoldsBeatingBaselineRatio >= ruleAlphaRequiredFoldRatio &&
		out.WorstFoldDDDelta <= ruleAlphaMaxAllowedDDWorsening:
		out.Verdict = PromoteStatusPromote
	case out.MeanROIDelta > 0 ||
		out.MeanMARDelta > 0 ||
		out.PositiveROIDeltaFoldRatio >= 0.40 ||
		out.PositiveMARDeltaFoldRatio >= 0.40 ||
		out.FoldsBeatingBaselineRatio >= 0.40:
		out.Verdict = PromoteStatusWatchlist
	default:
		out.Verdict = PromoteStatusReject
	}
}

func ruleAlphaDelta(candidate, baseline ReplayMetricView) RuleAlphaDelta {
	return RuleAlphaDelta{
		ROIDelta:         candidate.ROI - baseline.ROI,
		MARDelta:         candidate.MAR - baseline.MAR,
		MaxDDDelta:       candidate.MaxDrawdown - baseline.MaxDrawdown,
		TurnoverDelta:    candidate.Turnover - baseline.Turnover,
		AvgPositionDelta: candidate.AvgPosition - baseline.AvgPosition,
		AlphaROIDelta:    candidate.AlphaROI - baseline.AlphaROI,
	}
}

func ruleAlphaStatus(spec ruleAlphaSpec, run RuleAlphaRun) (string, []string) {
	if spec.strategyID == ruleAlphaBaselineStrategyID {
		return PromoteStatusWatchlist, []string{"baseline_reference"}
	}
	reasons := []string{}
	if run.WalkForward == nil || run.WalkForward.FoldCount == 0 {
		reasons = appendReason(reasons, "forward_replay_missing")
		return PromoteStatusReject, reasons
	}
	if run.WalkForward.FoldCount < 5 {
		reasons = appendReason(reasons, "insufficient_forward_folds")
	}
	if run.WalkForward.MeanROIDelta <= 0 {
		reasons = appendReason(reasons, "mean_roi_delta_not_positive")
	}
	if run.WalkForward.MeanMARDelta <= 0 {
		reasons = appendReason(reasons, "mean_mar_delta_not_positive")
	}
	if run.WalkForward.PositiveROIDeltaFoldRatio < ruleAlphaRequiredFoldRatio {
		reasons = appendReason(reasons, "insufficient_roi_hit_ratio")
	}
	if run.WalkForward.PositiveMARDeltaFoldRatio < ruleAlphaRequiredFoldRatio {
		reasons = appendReason(reasons, "insufficient_mar_hit_ratio")
	}
	if run.WalkForward.FoldsBeatingBaselineRatio < ruleAlphaRequiredFoldRatio {
		reasons = appendReason(reasons, "insufficient_baseline_win_ratio")
	}
	if run.WalkForward.WorstFoldDDDelta > ruleAlphaMaxAllowedDDWorsening {
		reasons = appendReason(reasons, "worst_fold_dd_worsens_too_much")
	}
	if len(reasons) == 0 {
		return PromoteStatusPromote, nil
	}
	if run.WalkForward.Verdict == PromoteStatusWatchlist &&
		(run.WalkForward.MeanROIDelta > 0 || run.WalkForward.MeanMARDelta > 0) {
		return PromoteStatusWatchlist, reasons
	}
	return PromoteStatusReject, reasons
}

func attachRuleAlphaSummary(matrix *RuleAlphaMatrix) {
	if matrix == nil || len(matrix.Runs) == 0 {
		return
	}
	bestIdx := -1
	for i := range matrix.Runs {
		if matrix.Runs[i].StrategyID == ruleAlphaBaselineStrategyID {
			continue
		}
		if bestIdx == -1 || ruleAlphaRankScore(matrix.Runs[i]) > ruleAlphaRankScore(matrix.Runs[bestIdx]) {
			bestIdx = i
		}
	}
	if bestIdx == -1 {
		matrix.BestCandidate = ruleAlphaBaselineStrategyID
		matrix.Verdict = PromoteStatusReject
		return
	}
	matrix.BestCandidate = matrix.Runs[bestIdx].StrategyID
	matrix.Verdict = matrix.Runs[bestIdx].Status
}

func ruleAlphaRankScore(run RuleAlphaRun) float64 {
	statusScore := 0.0
	switch run.Status {
	case PromoteStatusPromote:
		statusScore = 3
	case PromoteStatusWatchlist:
		statusScore = 2
	default:
		statusScore = 1
	}
	roi := run.DeltaVsBaseline.ROIDelta
	marValue := run.DeltaVsBaseline.MARDelta
	dd := run.DeltaVsBaseline.MaxDDDelta
	hit := 0.0
	if run.WalkForward != nil {
		roi = run.WalkForward.MeanROIDelta
		marValue = run.WalkForward.MeanMARDelta
		dd = run.WalkForward.WorstFoldDDDelta
		hit = run.WalkForward.FoldsBeatingBaselineRatio
	}
	return statusScore*1000 + marValue*100 + roi*20 + hit*10 - math.Max(dd, 0)*10
}
