package ga

import (
	"context"
	"fmt"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
)

type windowBacktestFunc func(context.Context, quant.CrucibleWindow, *backtest.Scratch) (backtest.Metrics, error)

func evaluatePlanWindows(ctx context.Context, strategyID, fingerprint string, plan EvaluablePlan, run windowBacktestFunc) (FitnessResult, error) {
	return evaluatePlanWindowsWithProfile(ctx, strategyID, fingerprint, plan, defaultWindowScoringProfile(), run)
}

func evaluatePlanWindowsWithProfile(ctx context.Context, strategyID, fingerprint string, plan EvaluablePlan, profile windowScoringProfile, run windowBacktestFunc) (FitnessResult, error) {
	profile = normalizeWindowScoringProfile(profile)
	results := make([]quant.CrucibleResult, 0, len(plan.Windows))
	scoreTotal := 0.0
	maxDrawdown := 0.0
	scratch := backtest.NewScratch()

	for i, window := range plan.Windows {
		if i >= len(plan.DCABaselines) {
			return FitnessResult{}, fmt.Errorf("missing DCA baseline for window %s", window.Label)
		}
		baseline := plan.DCABaselines[i]
		cacheKey := windowCacheKey(strategyID, fingerprint, window.Label, plan.SpawnFingerprint, profile.Name)
		fitness, err := plan.WindowCache.getOrEvaluate(ctx, cacheKey, func() (windowFitness, error) {
			start := time.Now()
			metrics, err := run(ctx, window, scratch)
			if plan.Stats != nil {
				plan.Stats.recordWindowEvaluation(window.Label, time.Since(start))
			}
			if err != nil {
				return windowFitness{}, err
			}

			result := scoreWindowResult(window.Label, metrics, baseline, profile)
			fatal := metrics.MaxDrawdown >= fatalMaxDrawdown
			if fatal {
				result.Score = FatalScore
				result.Fatal = true
			}
			return windowFitness{
				result:      result,
				maxDrawdown: metrics.MaxDrawdown,
				fatal:       fatal,
			}, nil
		})
		if err != nil {
			return FitnessResult{}, err
		}

		results = append(results, fitness.result)
		if fitness.maxDrawdown > maxDrawdown {
			maxDrawdown = fitness.maxDrawdown
		}
		if fitness.fatal {
			if plan.Stats != nil {
				plan.Stats.recordFatalShortcut()
			}
			return finalizeFitness(FitnessResult{
				ScoreTotal:  FatalScore,
				MaxDrawdown: maxDrawdown,
				Windows:     results,
			}), nil
		}

		scoreTotal += windowWeight(window, profile) * fitness.result.Score
	}

	return finalizeFitness(FitnessResult{
		ScoreTotal:  scoreTotal,
		MaxDrawdown: maxDrawdown,
		Windows:     results,
	}), nil
}

func windowCacheKey(strategyID, fingerprint, windowLabel, spawnFingerprint, scoringProfile string) string {
	return strategyID + "\x00" + fingerprint + "\x00" + windowLabel + "\x00" + spawnFingerprint + "\x00" + scoringProfile
}
