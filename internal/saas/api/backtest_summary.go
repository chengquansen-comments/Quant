package api

import (
	"math"
	"time"

	"quantsaas/internal/saas/store"
)

func instanceBacktestSummaryToView(row store.InstanceBacktestSummary) backtestSummaryView {
	return backtestSummaryView{
		Source:               row.Source,
		StrategyID:           row.StrategyID,
		Symbol:               row.Symbol,
		RunID:                row.RunID,
		FinalEquity:          row.FinalEquity,
		TotalInjected:        row.TotalInjected,
		ROI:                  row.ROI,
		AnnualizedROI:        row.AnnualizedROI,
		MaxDrawdown:          row.MaxDrawdown,
		AlphaROI:             row.AlphaROI,
		DCAROI:               row.DCAROI,
		DCAMaxDrawdown:       row.DCAMaxDrawdown,
		AverageMonthlyROI:    row.AverageMonthlyROI,
		WorstMonthlyROI:      row.WorstMonthlyROI,
		MonthlyTargetHitRate: row.MonthlyTargetHitRate,
		DecisionCount:        row.DecisionCount,
		MonthCount:           row.MonthCount,
		EvaluatedFromMS:      row.EvaluatedFromMS,
		EvaluatedToMS:        row.EvaluatedToMS,
		UpdatedAt:            row.UpdatedAt,
	}
}

func annualizeROIByTime(roi float64, fromMS, toMS int64) float64 {
	if fromMS <= 0 || toMS <= fromMS {
		return roi
	}
	years := time.UnixMilli(toMS).UTC().Sub(time.UnixMilli(fromMS).UTC()).Hours() / (24 * 365.2425)
	return annualizeROIForYears(roi, years)
}

func annualizeROIForYears(roi float64, years float64) float64 {
	if years <= 0 {
		return roi
	}
	if roi <= -1 {
		return -1
	}
	return math.Pow(1+roi, 1/years) - 1
}
