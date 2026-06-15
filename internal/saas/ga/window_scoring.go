package ga

import (
	"math"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
)

const (
	defaultScoringProfileName     = "roi_alpha_v1"
	cyclePivotMALogUtilityProfile = "cyclepivot_ma_log_utility_v1"
)

type windowScoringProfile struct {
	Name                          string
	UseLogAlpha                   bool
	ScoreScale                    float64
	WindowWeights                 map[string]float64
	AbsoluteDrawdownSoft          float64
	AbsoluteDrawdownPenaltyWeight float64
	RecentLossPenaltyWeight       float64
	RecentWindowLabels            map[string]bool
}

func defaultWindowScoringProfile() windowScoringProfile {
	return windowScoringProfile{
		Name:       defaultScoringProfileName,
		ScoreScale: 1,
	}
}

func cyclePivotMALogUtilityScoringProfile() windowScoringProfile {
	return windowScoringProfile{
		Name:                 cyclePivotMALogUtilityProfile,
		UseLogAlpha:          true,
		ScoreScale:           2000,
		WindowWeights:        map[string]float64{"6m": 0.20, "2y": 0.35, "5y": 0.30, "full": 0.15},
		AbsoluteDrawdownSoft: 0.35,
		// Applied to max drawdown above the soft threshold before ScoreScale.
		AbsoluteDrawdownPenaltyWeight: 1.25,
		RecentLossPenaltyWeight:       0.75,
		RecentWindowLabels:            map[string]bool{"6m": true, "2y": true},
	}
}

func normalizeWindowScoringProfile(profile windowScoringProfile) windowScoringProfile {
	if profile.Name == "" {
		profile.Name = defaultScoringProfileName
	}
	if profile.ScoreScale <= 0 {
		profile.ScoreScale = 1
	}
	return profile
}

func scoreWindowResult(label string, metrics backtest.Metrics, baseline DCABaseline, profile windowScoringProfile) quant.CrucibleResult {
	profile = normalizeWindowScoringProfile(profile)
	alpha := metrics.ROI - baseline.ROI
	excessDrawdown := metrics.MaxDrawdown - baseline.MaxDrawdown
	drawdownPenalty := 1.5 * math.Max(0, excessDrawdown)
	logAlpha := 0.0

	scoreBase := alpha
	if profile.UseLogAlpha {
		logAlpha = logUtilityAlpha(metrics.ROI, baseline.ROI)
		scoreBase = logAlpha
	}

	absoluteDrawdownPenalty := 0.0
	if profile.AbsoluteDrawdownPenaltyWeight > 0 && profile.AbsoluteDrawdownSoft > 0 {
		absoluteDrawdownPenalty = profile.AbsoluteDrawdownPenaltyWeight * math.Max(0, metrics.MaxDrawdown-profile.AbsoluteDrawdownSoft)
	}

	recentLossPenalty := 0.0
	if profile.RecentLossPenaltyWeight > 0 && profile.RecentWindowLabels[label] && metrics.ROI < 0 {
		recentLossPenalty = profile.RecentLossPenaltyWeight * math.Abs(metrics.ROI)
	}

	score := profile.ScoreScale * (scoreBase - drawdownPenalty - absoluteDrawdownPenalty - recentLossPenalty)
	result := quant.CrucibleResult{
		Window:                  label,
		Score:                   finiteOrZero(score),
		ROI:                     metrics.ROI,
		MaxDD:                   metrics.MaxDrawdown,
		Alpha:                   alpha,
		DCAROI:                  baseline.ROI,
		DCAMaxDD:                baseline.MaxDrawdown,
		ExcessDrawdown:          excessDrawdown,
		DrawdownPenalty:         drawdownPenalty,
		LogAlpha:                logAlpha,
		AbsoluteDrawdownPenalty: absoluteDrawdownPenalty,
		RecentLossPenalty:       recentLossPenalty,
	}
	if profile.Name != defaultScoringProfileName {
		result.ScoringProfile = profile.Name
		result.ScoreScale = profile.ScoreScale
	}
	return result
}

func windowWeight(window quant.CrucibleWindow, profile windowScoringProfile) float64 {
	profile = normalizeWindowScoringProfile(profile)
	if weight, ok := profile.WindowWeights[window.Label]; ok {
		return weight
	}
	return window.Weight
}

func logUtilityAlpha(strategyROI, baselineROI float64) float64 {
	return math.Log1p(clampROIForLog(strategyROI)) - math.Log1p(clampROIForLog(baselineROI))
}

func clampROIForLog(value float64) float64 {
	if math.IsNaN(value) || math.IsInf(value, 0) {
		return -0.999999
	}
	return math.Max(value, -0.999999)
}
