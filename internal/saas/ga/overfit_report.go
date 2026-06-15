package ga

import (
	"fmt"
	"math"
)

const (
	OverfitStatusPass    = "pass"
	OverfitStatusWatch   = "watch"
	OverfitStatusReject  = "reject"
	OverfitStatusNotRun  = "not_run"
	OverfitStatusBlocked = "blocked"

	AutoPromoteLevelManualOnly = "level_0_manual_only"

	overfitEpsilon = 1e-9
)

func finalizeFitness(fitness FitnessResult) FitnessResult {
	if fitness.OverfitReport != nil {
		return fitness
	}
	report := BuildOverfitReport(fitness)
	fitness.OverfitReport = &report
	return fitness
}

func BuildOverfitReport(fitness FitnessResult) OverfitReport {
	report := OverfitReport{
		Status:               OverfitStatusPass,
		CanPromote:           true,
		ManualReviewRequired: true,
		AutoPromoteLevel:     AutoPromoteLevelManualOnly,
		ValidationStages: []OverfitValidationStage{
			{
				Name:   "walk_forward_optimization",
				Status: OverfitStatusNotRun,
				Reason: "planned guardrail; current epoch stores the slot but does not run WFO yet",
			},
			{
				Name:   "nested_replay",
				Status: OverfitStatusNotRun,
				Reason: "planned guardrail; current epoch stores the slot but does not run nested replay yet",
			},
			{
				Name:   "monte_carlo_async",
				Status: OverfitStatusNotRun,
				Reason: "planned guardrail; current epoch stores the slot but does not enqueue Monte Carlo audit yet",
			},
			{
				Name:   "auto_promote",
				Status: OverfitStatusBlocked,
				Reason: "automatic promotion remains disabled until all upstream robustness gates pass",
			},
		},
	}

	if len(fitness.Windows) == 0 {
		report.Status = OverfitStatusReject
		report.CanPromote = false
		report.Summary = "reject: no crucible windows were evaluated"
		report.Warnings = append(report.Warnings, "no_windows")
		report.ValidationStages = appendCrucibleStage(report.ValidationStages, report.Status, report.Summary)
		return report
	}

	scores := make([]float64, 0, len(fitness.Windows))
	best := fitness.Windows[0]
	worst := fitness.Windows[0]
	excessDrawdownSum := 0.0
	warnings := make([]string, 0, 4)

	for _, window := range fitness.Windows {
		score := finiteOrZero(window.Score)
		scores = append(scores, score)
		if report.ScoringProfile == "" && window.ScoringProfile != "" {
			report.ScoringProfile = window.ScoringProfile
		}
		if score > best.Score {
			best = window
		}
		if score < worst.Score {
			worst = window
		}
		if window.Fatal || score <= FatalScore/2 {
			report.FatalWindowCount++
		}
		if score < -overfitEpsilon {
			report.NegativeWindowCount++
		}
		if window.Alpha < -overfitEpsilon {
			report.DCAUnderperformWindowCount++
		}
		if window.MaxDD > report.MaxAbsoluteDrawdown {
			report.MaxAbsoluteDrawdown = finiteOrZero(window.MaxDD)
		}
		if isRecentCrucibleWindow(window.Window) && window.ROI < -overfitEpsilon {
			report.RecentNegativeWindowCount++
		}
		excessDrawdown := finiteOrZero(window.ExcessDrawdown)
		excessDrawdownSum += excessDrawdown
		if excessDrawdown > report.MaxExcessDrawdown {
			report.MaxExcessDrawdown = excessDrawdown
		}
		if window.AbsoluteDrawdownPenalty > overfitEpsilon {
			warnings = append(warnings, "absolute_drawdown_penalty")
		}
		if window.RecentLossPenalty > overfitEpsilon {
			warnings = append(warnings, "recent_loss_penalty")
		}
	}

	report.WindowCount = len(scores)
	report.BestWindow = best.Window
	report.BestSliceScore = finiteOrZero(best.Score)
	report.WorstWindow = worst.Window
	report.WorstSliceScore = finiteOrZero(worst.Score)
	report.ScoreMean = mean(scores)
	report.ScoreStdDev = stddev(scores, report.ScoreMean)
	report.ScoreRange = finiteOrZero(report.BestSliceScore - report.WorstSliceScore)
	report.AverageExcessDrawdown = finiteOrZero(excessDrawdownSum / float64(len(scores)))

	switch {
	case fitness.ScoreTotal <= FatalScore/2 || report.FatalWindowCount > 0:
		report.Status = OverfitStatusReject
		report.CanPromote = false
		warnings = append(warnings, "fatal_window")
	case report.NegativeWindowCount == report.WindowCount:
		report.Status = OverfitStatusReject
		report.CanPromote = false
		warnings = append(warnings, "all_windows_negative")
	case report.NegativeWindowCount > 0 || report.DCAUnderperformWindowCount > 0 || report.MaxExcessDrawdown > overfitEpsilon || hasRiskUtilityWarning(warnings):
		report.Status = OverfitStatusWatch
	case report.ScoreStdDev > math.Max(0.05, math.Abs(report.ScoreMean)*2):
		report.Status = OverfitStatusWatch
		warnings = append(warnings, "high_window_score_dispersion")
	default:
		report.Status = OverfitStatusPass
	}

	if report.NegativeWindowCount > 0 {
		warnings = append(warnings, "negative_window_score")
	}
	if report.DCAUnderperformWindowCount > 0 {
		warnings = append(warnings, "underperformed_ghost_dca")
	}
	if report.MaxExcessDrawdown > overfitEpsilon {
		warnings = append(warnings, "excess_drawdown_vs_ghost_dca")
	}
	if report.RecentNegativeWindowCount > 0 {
		warnings = append(warnings, "recent_negative_window")
	}

	report.Warnings = dedupeWarnings(warnings)
	report.Summary = fmt.Sprintf("%s: worst %s %.4f, %d/%d negative windows, max excess DD %.4f, max abs DD %.4f",
		report.Status,
		report.WorstWindow,
		report.WorstSliceScore,
		report.NegativeWindowCount,
		report.WindowCount,
		report.MaxExcessDrawdown,
		report.MaxAbsoluteDrawdown,
	)
	report.ValidationStages = appendCrucibleStage(report.ValidationStages, report.Status, report.Summary)
	return report
}

func isRecentCrucibleWindow(label string) bool {
	return label == "6m" || label == "2y"
}

func hasRiskUtilityWarning(warnings []string) bool {
	for _, warning := range warnings {
		if warning == "absolute_drawdown_penalty" || warning == "recent_loss_penalty" {
			return true
		}
	}
	return false
}

func appendCrucibleStage(stages []OverfitValidationStage, status, reason string) []OverfitValidationStage {
	return append([]OverfitValidationStage{{
		Name:   "multi_window_crucible",
		Status: status,
		Reason: reason,
	}}, stages...)
}

func mean(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sum := 0.0
	for _, value := range values {
		sum += finiteOrZero(value)
	}
	return finiteOrZero(sum / float64(len(values)))
}

func stddev(values []float64, avg float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sum := 0.0
	for _, value := range values {
		diff := finiteOrZero(value) - avg
		sum += diff * diff
	}
	return finiteOrZero(math.Sqrt(sum / float64(len(values))))
}

func finiteOrZero(value float64) float64 {
	if math.IsNaN(value) || math.IsInf(value, 0) {
		return 0
	}
	return value
}

func dedupeWarnings(warnings []string) []string {
	if len(warnings) == 0 {
		return nil
	}
	out := make([]string, 0, len(warnings))
	seen := make(map[string]struct{}, len(warnings))
	for _, warning := range warnings {
		if warning == "" {
			continue
		}
		if _, exists := seen[warning]; exists {
			continue
		}
		seen[warning] = struct{}{}
		out = append(out, warning)
	}
	return out
}
