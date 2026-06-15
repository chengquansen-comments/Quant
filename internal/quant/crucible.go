package quant

import (
	"errors"
	"time"
)

type CrucibleWindow struct {
	Label        string    `json:"label"`
	Weight       float64   `json:"weight"`
	Bars         []Bar     `json:"bars"`
	EvalStartMS  int64     `json:"eval_start_ms"`
	EvalStartIdx int       `json:"eval_start_idx"`
	Closes       []float64 `json:"closes,omitempty"`
	Timestamps   []int64   `json:"timestamps,omitempty"`
}

type CrucibleResult struct {
	Window                  string  `json:"window"`
	Score                   float64 `json:"score"`
	ROI                     float64 `json:"roi"`
	MaxDD                   float64 `json:"max_dd"`
	Alpha                   float64 `json:"alpha"`
	DCAROI                  float64 `json:"dca_roi,omitempty"`
	DCAMaxDD                float64 `json:"dca_max_dd,omitempty"`
	ExcessDrawdown          float64 `json:"excess_drawdown,omitempty"`
	DrawdownPenalty         float64 `json:"drawdown_penalty,omitempty"`
	LogAlpha                float64 `json:"log_alpha,omitempty"`
	AbsoluteDrawdownPenalty float64 `json:"absolute_drawdown_penalty,omitempty"`
	RecentLossPenalty       float64 `json:"recent_loss_penalty,omitempty"`
	ScoreScale              float64 `json:"score_scale,omitempty"`
	ScoringProfile          string  `json:"scoring_profile,omitempty"`
	Fatal                   bool    `json:"fatal,omitempty"`
}

func BuildCrucibleWindows(bars []Bar, warmupDays int) ([]CrucibleWindow, error) {
	if len(bars) == 0 {
		return nil, errors.New("cannot build crucible windows from empty bars")
	}

	latest := time.UnixMilli(bars[len(bars)-1].OpenTime).UTC()
	specs := []struct {
		label  string
		days   int
		weight float64
		full   bool
	}{
		{label: "6m", days: 183, weight: 0.10},
		{label: "2y", days: 730, weight: 0.20},
		{label: "5y", days: 1825, weight: 0.30},
		{label: "full", weight: 0.40, full: true},
	}

	windows := make([]CrucibleWindow, 0, len(specs))
	for _, spec := range specs {
		if spec.full {
			windows = append(windows, CrucibleWindow{
				Label:        spec.label,
				Weight:       spec.weight,
				Bars:         cloneBars(bars),
				EvalStartMS:  bars[0].OpenTime,
				EvalStartIdx: 0,
			})
			continue
		}

		evalStartTime := latest.AddDate(0, 0, -spec.days)
		startIdx := firstBarIndexAtOrAfter(bars, evalStartTime.UnixMilli())
		if startIdx == -1 {
			startIdx = 0
		}

		warmupStartTime := evalStartTime.AddDate(0, 0, -warmupDays)
		warmupIdx := firstBarIndexAtOrAfter(bars, warmupStartTime.UnixMilli())
		if warmupIdx == -1 || warmupIdx > startIdx {
			warmupIdx = 0
		}

		windowBars := cloneBars(bars[warmupIdx:])
		if len(windowBars) == 0 {
			continue
		}
		windows = append(windows, CrucibleWindow{
			Label:        spec.label,
			Weight:       spec.weight,
			Bars:         windowBars,
			EvalStartMS:  bars[startIdx].OpenTime,
			EvalStartIdx: startIdx - warmupIdx,
		})
	}

	for i := range windows {
		windows[i].prepareSeries()
	}

	return windows, nil
}

func firstBarIndexAtOrAfter(bars []Bar, targetMS int64) int {
	for i, bar := range bars {
		if bar.OpenTime >= targetMS {
			return i
		}
	}
	return -1
}

func cloneBars(bars []Bar) []Bar {
	out := make([]Bar, len(bars))
	copy(out, bars)
	return out
}

func (w *CrucibleWindow) prepareSeries() {
	if w == nil {
		return
	}
	if w.EvalStartIdx < 0 || w.EvalStartIdx >= len(w.Bars) {
		w.EvalStartIdx = firstBarIndexAtOrAfter(w.Bars, w.EvalStartMS)
	}
	w.Closes = ExtractCloses(w.Bars)
	w.Timestamps = ExtractTimestamps(w.Bars)
}
