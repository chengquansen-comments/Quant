package ga

import (
	"context"
	"fmt"
	"math"
	"math/rand"
	"time"

	"quantsaas/internal/quant"
)

type walkForwardFoldPlan struct {
	fold        int
	trainPlan   EvaluablePlan
	forwardPlan EvaluablePlan
	result      WalkForwardFoldResult
}

func (e *EvolutionEngine) selectWalkForwardCandidate(ctx context.Context, cfg EpochConfig, basePlan EvaluablePlan, candidates []Gene, baseFitnesses []FitnessResult) (Gene, FitnessResult, error) {
	if len(candidates) == 0 {
		return nil, FitnessResult{}, fmt.Errorf("walk-forward selection requires at least one candidate")
	}

	foldPlans, err := e.buildWalkForwardPlans(cfg, basePlan)
	if err != nil {
		baseFitness, fitnessErr := e.baseFitnessForCandidate(ctx, candidates[0], basePlan, baseFitnesses, 0)
		if fitnessErr != nil {
			return nil, FitnessResult{}, fitnessErr
		}
		report := rejectWalkForwardReport(fmt.Sprintf("reject: %v", err))
		report.SelectionCandidateCount = len(candidates)
		report.SelectedCandidateRank = 1
		report.SelectedBaseScore = finiteOrZero(baseFitness.ScoreTotal)
		report.SelectedAdjustedScore = FatalScore
		baseFitness.ScoreTotal = FatalScore
		baseFitness.OverfitReport = nil
		return candidates[0], attachWalkForwardReport(baseFitness, report), nil
	}

	bestIdx := -1
	bestAdjustedScore := math.Inf(-1)
	var bestFitness FitnessResult
	var bestReport WalkForwardReport
	for i, candidate := range candidates {
		select {
		case <-ctx.Done():
			return nil, FitnessResult{}, ctx.Err()
		default:
		}

		baseFitness, err := e.baseFitnessForCandidate(ctx, candidate, basePlan, baseFitnesses, i)
		if err != nil {
			return nil, FitnessResult{}, err
		}
		report, err := e.evaluateWalkForwardCandidate(ctx, foldPlans, candidate)
		if err != nil {
			return nil, FitnessResult{}, err
		}
		adjustedScore := walkForwardAdjustedScore(baseFitness.ScoreTotal, report)
		report.SelectionCandidateCount = len(candidates)
		report.SelectedCandidateRank = i + 1
		report.SelectedBaseScore = finiteOrZero(baseFitness.ScoreTotal)
		report.SelectedAdjustedScore = finiteOrZero(adjustedScore)
		report.Summary = fmt.Sprintf("%s, selected rank %d/%d, base %.4f, adjusted %.4f",
			report.Summary,
			report.SelectedCandidateRank,
			report.SelectionCandidateCount,
			report.SelectedBaseScore,
			report.SelectedAdjustedScore,
		)

		if adjustedScore > bestAdjustedScore {
			bestIdx = i
			bestAdjustedScore = adjustedScore
			bestFitness = baseFitness
			bestReport = report
		}
	}
	if bestIdx == -1 {
		return nil, FitnessResult{}, fmt.Errorf("walk-forward selection produced no candidate")
	}

	bestFitness.ScoreTotal = finiteOrZero(bestAdjustedScore)
	bestFitness.OverfitReport = nil
	bestFitness = attachWalkForwardReport(bestFitness, bestReport)
	return candidates[bestIdx], bestFitness, nil
}

func (e *EvolutionEngine) runWalkForwardOptimization(ctx context.Context, cfg EpochConfig, basePlan EvaluablePlan, _ *EpochStats) (WalkForwardReport, error) {
	foldPlans, err := e.buildWalkForwardPlans(cfg, basePlan)
	if err != nil {
		return rejectWalkForwardReport(fmt.Sprintf("reject: %v", err)), nil
	}
	if len(foldPlans) == 0 {
		return rejectWalkForwardReport("reject: no walk-forward folds could be built"), nil
	}

	rng := rand.New(rand.NewSource(time.Now().UnixNano()))
	results := make([]WalkForwardFoldResult, 0, len(foldPlans))
	for _, foldPlan := range foldPlans {
		select {
		case <-ctx.Done():
			return WalkForwardReport{}, ctx.Err()
		default:
		}

		trainCfg := cfg
		trainCfg.PopSize = cfg.WalkForwardPopSize
		trainCfg.MaxGenerations = cfg.WalkForwardGenerations
		trainCfg.OnProgress = nil
		foldStats := NewEpochStats(trainCfg.PopSize, "walk_forward")

		trainPlan := foldPlan.trainPlan
		trainPlan.WindowCache = newWindowFitnessCache(foldStats)
		trainPlan.Stats = foldStats
		population := e.initializeWalkForwardPopulation(trainCfg.PopSize, rng)
		population = e.dedupeAndFillPopulation(population, trainCfg.PopSize, rng, foldStats)
		searchResult, err := e.runSearch(ctx, trainCfg, trainPlan, population, newFitnessCache(foldStats), foldStats, rng, fmt.Sprintf("walk_forward_train_%d", foldPlan.fold))
		if err != nil {
			return WalkForwardReport{}, fmt.Errorf("walk-forward fold %d train search: %w", foldPlan.fold, err)
		}

		forwardPlan := foldPlan.forwardPlan
		forwardPlan.WindowCache = newWindowFitnessCache(foldStats)
		forwardPlan.Stats = foldStats
		forwardFitnesses, err := e.evaluatePopulationWithCache(ctx, []Gene{searchResult.bestGene}, forwardPlan, newFitnessCache(foldStats))
		if err != nil {
			return WalkForwardReport{}, fmt.Errorf("walk-forward fold %d forward replay: %w", foldPlan.fold, err)
		}
		if len(forwardFitnesses) == 0 {
			return WalkForwardReport{}, fmt.Errorf("walk-forward fold %d produced no forward fitness", foldPlan.fold)
		}

		forwardFitness := finalizeFitness(forwardFitnesses[0])
		foldResult := foldPlan.result
		foldResult.TrainScore = finiteOrZero(searchResult.bestFitness.ScoreTotal)
		foldResult.ForwardScore = finiteOrZero(forwardFitness.ScoreTotal)
		foldResult.GeneralizationGap = finiteOrZero(foldResult.TrainScore - foldResult.ForwardScore)
		foldResult.ForwardMaxDrawdown = finiteOrZero(forwardFitness.MaxDrawdown)
		foldResult.ForwardWindows = forwardFitness.Windows
		foldResult.Status = OverfitStatusPass
		if foldFailsWalkForward(foldResult) {
			foldResult.Status = OverfitStatusReject
		}
		results = append(results, foldResult)
	}

	return summarizeWalkForwardResults(results), nil
}

func (e *EvolutionEngine) initializeWalkForwardPopulation(popSize int, rng *rand.Rand) []Gene {
	population := make([]Gene, 0, popSize)
	population = append(population, e.evolvable.DecodeElite(nil))
	for len(population) < popSize {
		population = append(population, e.evolvable.Sample(rng))
	}
	return population
}

func (e *EvolutionEngine) baseFitnessForCandidate(ctx context.Context, candidate Gene, basePlan EvaluablePlan, baseFitnesses []FitnessResult, index int) (FitnessResult, error) {
	if index >= 0 && index < len(baseFitnesses) {
		return finalizeFitness(baseFitnesses[index]), nil
	}
	fitnesses, err := e.evaluatePopulationWithCache(ctx, []Gene{candidate}, basePlan, newFitnessCache())
	if err != nil {
		return FitnessResult{}, err
	}
	if len(fitnesses) == 0 {
		return FitnessResult{}, fmt.Errorf("candidate base evaluation produced no fitness")
	}
	return finalizeFitness(fitnesses[0]), nil
}

func (e *EvolutionEngine) evaluateWalkForwardCandidate(ctx context.Context, foldPlans []walkForwardFoldPlan, candidate Gene) (WalkForwardReport, error) {
	results := make([]WalkForwardFoldResult, 0, len(foldPlans))
	for _, foldPlan := range foldPlans {
		trainPlan := foldPlan.trainPlan
		trainPlan.WindowCache = newWindowFitnessCache(nil)
		trainFitnesses, err := e.evaluatePopulationWithCache(ctx, []Gene{candidate}, trainPlan, newFitnessCache())
		if err != nil {
			return WalkForwardReport{}, fmt.Errorf("walk-forward fold %d candidate train replay: %w", foldPlan.fold, err)
		}
		if len(trainFitnesses) == 0 {
			return WalkForwardReport{}, fmt.Errorf("walk-forward fold %d produced no train fitness", foldPlan.fold)
		}

		forwardPlan := foldPlan.forwardPlan
		forwardPlan.WindowCache = newWindowFitnessCache(nil)
		forwardFitnesses, err := e.evaluatePopulationWithCache(ctx, []Gene{candidate}, forwardPlan, newFitnessCache())
		if err != nil {
			return WalkForwardReport{}, fmt.Errorf("walk-forward fold %d candidate forward replay: %w", foldPlan.fold, err)
		}
		if len(forwardFitnesses) == 0 {
			return WalkForwardReport{}, fmt.Errorf("walk-forward fold %d produced no forward fitness", foldPlan.fold)
		}

		trainFitness := finalizeFitness(trainFitnesses[0])
		forwardFitness := finalizeFitness(forwardFitnesses[0])
		foldResult := foldPlan.result
		foldResult.TrainScore = finiteOrZero(trainFitness.ScoreTotal)
		foldResult.ForwardScore = finiteOrZero(forwardFitness.ScoreTotal)
		foldResult.GeneralizationGap = finiteOrZero(foldResult.TrainScore - foldResult.ForwardScore)
		foldResult.ForwardMaxDrawdown = finiteOrZero(forwardFitness.MaxDrawdown)
		foldResult.ForwardWindows = forwardFitness.Windows
		foldResult.Status = OverfitStatusPass
		if foldFailsWalkForward(foldResult) {
			foldResult.Status = OverfitStatusReject
		}
		results = append(results, foldResult)
	}
	return summarizeWalkForwardResults(results), nil
}

func (e *EvolutionEngine) buildWalkForwardPlans(cfg EpochConfig, basePlan EvaluablePlan) ([]walkForwardFoldPlan, error) {
	if len(basePlan.Bars) == 0 {
		return nil, fmt.Errorf("base plan does not contain historical bars")
	}
	if cfg.WalkForwardFolds <= 0 {
		return nil, fmt.Errorf("walk-forward folds must be positive")
	}

	bars := basePlan.Bars
	latestEnd := time.UnixMilli(bars[len(bars)-1].OpenTime).UTC().AddDate(0, 0, 1)
	folds := make([]walkForwardFoldPlan, 0, cfg.WalkForwardFolds)
	for i := 0; i < cfg.WalkForwardFolds; i++ {
		fold := i + 1
		remainingForwardWindows := cfg.WalkForwardFolds - fold
		forwardEnd := latestEnd.AddDate(0, 0, -cfg.WalkForwardForwardDays*remainingForwardWindows)
		forwardStart := forwardEnd.AddDate(0, 0, -cfg.WalkForwardForwardDays)
		trainEnd := forwardStart
		trainStart := trainEnd.AddDate(0, 0, -cfg.WalkForwardTrainDays)

		trainBars := barsBetween(bars, trainStart.UnixMilli(), trainEnd.UnixMilli())
		if len(trainBars) == 0 {
			return nil, fmt.Errorf("fold %d has no train bars between %s and %s", fold, trainStart.Format(time.DateOnly), trainEnd.Format(time.DateOnly))
		}
		trainPlan, err := e.buildPlanFromBars(trainBars, cfg, basePlan.Spawn, fmt.Sprintf("wfo_train_%d_%d_%d", fold, trainStart.UnixMilli(), trainEnd.UnixMilli()))
		if err != nil {
			return nil, fmt.Errorf("fold %d train plan: %w", fold, err)
		}

		warmupStart := forwardStart.AddDate(0, 0, -defaultWarmupDays)
		forwardBars := barsBetween(bars, warmupStart.UnixMilli(), forwardEnd.UnixMilli())
		if len(forwardBars) == 0 {
			return nil, fmt.Errorf("fold %d has no forward bars between %s and %s", fold, forwardStart.Format(time.DateOnly), forwardEnd.Format(time.DateOnly))
		}
		forwardPlan, err := buildWalkForwardReplayPlan(basePlan, cfg, forwardBars, forwardStart.UnixMilli(), fmt.Sprintf("wf_%d_forward", fold))
		if err != nil {
			return nil, fmt.Errorf("fold %d forward plan: %w", fold, err)
		}

		folds = append(folds, walkForwardFoldPlan{
			fold:        fold,
			trainPlan:   trainPlan,
			forwardPlan: forwardPlan,
			result: WalkForwardFoldResult{
				Fold:           fold,
				TrainStartMS:   trainStart.UnixMilli(),
				TrainEndMS:     trainEnd.UnixMilli(),
				ForwardStartMS: forwardStart.UnixMilli(),
				ForwardEndMS:   forwardEnd.UnixMilli(),
			},
		})
	}
	return folds, nil
}

func buildWalkForwardReplayPlan(basePlan EvaluablePlan, cfg EpochConfig, bars []quant.Bar, evalStartMS int64, label string) (EvaluablePlan, error) {
	evalStartIdx := firstPlanBarIndexAtOrAfter(bars, evalStartMS)
	if evalStartIdx == -1 || evalStartIdx >= len(bars) {
		return EvaluablePlan{}, fmt.Errorf("no forward evaluation bar at or after %d", evalStartMS)
	}

	windowBars := clonePlanBars(bars)
	window := quant.CrucibleWindow{
		Label:        label,
		Weight:       1,
		Bars:         windowBars,
		EvalStartMS:  windowBars[evalStartIdx].OpenTime,
		EvalStartIdx: evalStartIdx,
		Closes:       quant.ExtractCloses(windowBars),
		Timestamps:   quant.ExtractTimestamps(windowBars),
	}
	baselines, err := buildDCABaselines([]quant.CrucibleWindow{window}, basePlan.Spawn)
	if err != nil {
		return EvaluablePlan{}, err
	}

	spawnFingerprint := fingerprintSpawn(basePlan.Spawn, cfg.LotStepSize, cfg.LotMinQty) + "\x00" + label
	return EvaluablePlan{
		Pair:             basePlan.Pair,
		TemplateName:     basePlan.TemplateName,
		Spawn:            basePlan.Spawn,
		LotStep:          cfg.LotStepSize,
		LotMin:           cfg.LotMinQty,
		Windows:          []quant.CrucibleWindow{window},
		DCABaselines:     baselines,
		SpawnFingerprint: spawnFingerprint,
		Bars:             clonePlanBars(bars),
		AggregateCache: map[string]any{
			"total_bars": len(bars),
			"wfo_label":  label,
		},
	}, nil
}

func summarizeWalkForwardResults(folds []WalkForwardFoldResult) WalkForwardReport {
	report := WalkForwardReport{
		Enabled:           true,
		Status:            OverfitStatusPass,
		FoldCount:         len(folds),
		WorstForwardScore: math.Inf(1),
		Folds:             folds,
	}

	if len(folds) == 0 {
		return rejectWalkForwardReport("reject: no walk-forward folds were evaluated")
	}

	trainScores := make([]float64, 0, len(folds))
	forwardScores := make([]float64, 0, len(folds))
	gaps := make([]float64, 0, len(folds))
	for _, fold := range folds {
		trainScores = append(trainScores, fold.TrainScore)
		forwardScores = append(forwardScores, fold.ForwardScore)
		gaps = append(gaps, fold.GeneralizationGap)
		if fold.Status == OverfitStatusPass {
			report.PassedFoldCount++
		}
		if fold.Status == OverfitStatusReject {
			report.FailureCount++
		}
		if fold.ForwardScore < report.WorstForwardScore {
			report.WorstForwardScore = finiteOrZero(fold.ForwardScore)
			report.WorstForwardFold = fold.Fold
		}
		if fold.ForwardMaxDrawdown > report.MaxForwardDrawdown {
			report.MaxForwardDrawdown = finiteOrZero(fold.ForwardMaxDrawdown)
		}
	}

	report.ForwardWinRate = finiteOrZero(float64(report.PassedFoldCount) / float64(len(folds)))
	report.AverageTrainScore = mean(trainScores)
	report.AverageForwardScore = mean(forwardScores)
	report.AverageGeneralizationGap = mean(gaps)
	gapWatchThreshold := math.Max(0.05, math.Abs(report.AverageTrainScore)*0.75)

	switch {
	case report.PassedFoldCount == 0 || report.WorstForwardScore <= FatalScore/2:
		report.Status = OverfitStatusReject
	case report.ForwardWinRate < 0.5:
		report.Status = OverfitStatusReject
	case report.ForwardWinRate < 0.67:
		report.Status = OverfitStatusWatch
	case report.FailureCount > 0:
		report.Status = OverfitStatusWatch
	case report.AverageForwardScore < -overfitEpsilon:
		report.Status = OverfitStatusWatch
	case report.AverageGeneralizationGap > gapWatchThreshold && report.AverageForwardScore < report.AverageTrainScore:
		report.Status = OverfitStatusWatch
	default:
		report.Status = OverfitStatusPass
	}

	report.Summary = fmt.Sprintf("%s: %d/%d folds passed, forward win rate %.2f, worst fold %d score %.4f, avg gap %.4f",
		report.Status,
		report.PassedFoldCount,
		report.FoldCount,
		report.ForwardWinRate,
		report.WorstForwardFold,
		report.WorstForwardScore,
		report.AverageGeneralizationGap,
	)
	return report
}

func walkForwardAdjustedScore(baseScore float64, report WalkForwardReport) float64 {
	if report.Status == OverfitStatusReject || report.FoldCount == 0 {
		return FatalScore
	}
	adjusted := 0.25*finiteOrZero(baseScore) + 0.75*finiteOrZero(report.AverageForwardScore)
	if report.AverageGeneralizationGap > 0 {
		adjusted -= 0.25 * finiteOrZero(report.AverageGeneralizationGap)
	}
	if report.FailureCount > 0 {
		adjusted -= math.Abs(adjusted) * 0.25
	}
	return finiteOrZero(adjusted)
}

func foldFailsWalkForward(fold WalkForwardFoldResult) bool {
	return fold.ForwardScore <= FatalScore/2 ||
		fold.ForwardScore < -overfitEpsilon ||
		fold.ForwardMaxDrawdown >= fatalMaxDrawdown
}

func rejectWalkForwardReport(summary string) WalkForwardReport {
	return WalkForwardReport{
		Enabled:           true,
		Status:            OverfitStatusReject,
		Summary:           summary,
		WorstForwardScore: FatalScore,
		FailureCount:      1,
	}
}

func attachWalkForwardReport(fitness FitnessResult, report WalkForwardReport) FitnessResult {
	fitness = finalizeFitness(fitness)
	if fitness.OverfitReport == nil {
		return fitness
	}

	overfitReport := *fitness.OverfitReport
	overfitReport.WalkForwardReport = &report
	overfitReport.ValidationStages = replaceValidationStage(overfitReport.ValidationStages, "walk_forward_optimization", report.Status, report.Summary)
	switch report.Status {
	case OverfitStatusReject:
		overfitReport.Status = OverfitStatusReject
		overfitReport.CanPromote = false
		overfitReport.Warnings = append(overfitReport.Warnings, "walk_forward_reject")
	case OverfitStatusWatch:
		if overfitReport.Status == OverfitStatusPass {
			overfitReport.Status = OverfitStatusWatch
		}
		overfitReport.Warnings = append(overfitReport.Warnings, "walk_forward_watch")
	case OverfitStatusPass:
	default:
		overfitReport.Warnings = append(overfitReport.Warnings, "walk_forward_unknown")
		if overfitReport.Status == OverfitStatusPass {
			overfitReport.Status = OverfitStatusWatch
		}
	}
	overfitReport.Warnings = dedupeWarnings(overfitReport.Warnings)
	if report.Summary != "" {
		overfitReport.Summary = overfitReport.Summary + "; WFO " + report.Summary
	}
	fitness.OverfitReport = &overfitReport
	return fitness
}

func replaceValidationStage(stages []OverfitValidationStage, name, status, reason string) []OverfitValidationStage {
	out := make([]OverfitValidationStage, len(stages))
	copy(out, stages)
	for i := range out {
		if out[i].Name == name {
			out[i].Status = status
			out[i].Reason = reason
			return out
		}
	}
	return append(out, OverfitValidationStage{Name: name, Status: status, Reason: reason})
}

func barsBetween(bars []quant.Bar, startMS, endMS int64) []quant.Bar {
	if endMS <= startMS || len(bars) == 0 {
		return nil
	}
	startIdx := firstPlanBarIndexAtOrAfter(bars, startMS)
	if startIdx == -1 {
		return nil
	}
	endIdx := firstPlanBarIndexAtOrAfter(bars, endMS)
	if endIdx == -1 {
		endIdx = len(bars)
	}
	if endIdx <= startIdx {
		return nil
	}
	return clonePlanBars(bars[startIdx:endIdx])
}

func firstPlanBarIndexAtOrAfter(bars []quant.Bar, targetMS int64) int {
	for i, bar := range bars {
		if bar.OpenTime >= targetMS {
			return i
		}
	}
	return -1
}
