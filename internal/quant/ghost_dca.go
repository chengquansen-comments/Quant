package quant

import "time"

type GhostDCAConfig struct {
	InitialCapitalUSDT float64 `json:"initial_capital_usdt"`
	MonthlyInjectUSDT  float64 `json:"monthly_inject_usdt"`
}

type GhostDCAResult struct {
	FinalEquity   float64   `json:"final_equity"`
	TotalInjected float64   `json:"total_injected"`
	MaxDrawdown   float64   `json:"max_drawdown"`
	ROI           float64   `json:"roi"`
	EquityCurve   []float64 `json:"equity_curve,omitempty"`
}

type cashFlow struct {
	At     time.Time
	Amount float64
}

func SimulateGhostDCA(bars []Bar, cfg GhostDCAConfig) GhostDCAResult {
	if len(bars) == 0 || bars[0].Close <= 0 || cfg.InitialCapitalUSDT <= 0 {
		return GhostDCAResult{}
	}

	holdingsBTC := cfg.InitialCapitalUSDT / bars[0].Close
	totalInjected := cfg.InitialCapitalUSDT
	startTime := time.UnixMilli(bars[0].OpenTime).UTC()
	lastInjectionYear, lastInjectionMonth := startTime.Year(), startTime.Month()
	cashFlows := make([]cashFlow, 0)
	nav := make([]float64, 0, len(bars))

	for _, bar := range bars {
		if bar.Close <= 0 {
			continue
		}

		barTime := time.UnixMilli(bar.OpenTime).UTC()
		if cfg.MonthlyInjectUSDT > 0 &&
			(barTime.Year() != lastInjectionYear || barTime.Month() != lastInjectionMonth) {
			holdingsBTC += cfg.MonthlyInjectUSDT / bar.Close
			totalInjected += cfg.MonthlyInjectUSDT
			cashFlows = append(cashFlows, cashFlow{At: barTime, Amount: cfg.MonthlyInjectUSDT})
			lastInjectionYear, lastInjectionMonth = barTime.Year(), barTime.Month()
		}

		nav = append(nav, holdingsBTC*bar.Close)
	}

	if len(nav) == 0 {
		return GhostDCAResult{}
	}

	finalEquity := nav[len(nav)-1]
	endTime := time.UnixMilli(bars[len(bars)-1].OpenTime).UTC()
	roi := modifiedDietzROI(cfg.InitialCapitalUSDT, finalEquity, cashFlows, startTime, endTime)

	return GhostDCAResult{
		FinalEquity:   finalEquity,
		TotalInjected: totalInjected,
		MaxDrawdown:   MaxDrawdown(nav),
		ROI:           roi,
		EquityCurve:   nav,
	}
}

func MaxDrawdown(nav []float64) float64 {
	if len(nav) == 0 {
		return 0
	}

	peak := nav[0]
	maxDD := 0.0
	for _, value := range nav {
		if value > peak {
			peak = value
		}
		if peak <= 0 {
			continue
		}
		drawdown := (peak - value) / peak
		if drawdown > maxDD {
			maxDD = drawdown
		}
	}
	return maxDD
}

func modifiedDietzROI(beginningEquity, endingEquity float64, flows []cashFlow, startTime, endTime time.Time) float64 {
	if beginningEquity <= 0 {
		return 0
	}

	var flowSum float64
	weightedSum := beginningEquity
	totalDuration := endTime.Sub(startTime)

	for _, flow := range flows {
		flowSum += flow.Amount
		if totalDuration <= 0 {
			continue
		}
		remaining := endTime.Sub(flow.At)
		weight := ClipFloat64(remaining.Seconds()/totalDuration.Seconds(), 0, 1)
		weightedSum += flow.Amount * weight
	}

	if weightedSum == 0 {
		return 0
	}
	return (endingEquity - beginningEquity - flowSum) / weightedSum
}
