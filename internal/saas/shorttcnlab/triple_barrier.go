package shorttcnlab

import "math"

func BuildTripleBarrierLabel(bars []PriceBar, index int, cfg Config) (Label, bool) {
	cfg = cfg.Normalize()
	if index < 0 || index+cfg.MaxHoldBars >= len(bars) {
		return Label{}, false
	}
	entry := bars[index].Close
	if entry <= 0 {
		return Label{}, false
	}
	atrValue := atrRaw(index, cfg.ATRWindow, bars)
	if atrValue <= 0 {
		atrValue = math.Max(entry*0.005, 1e-9)
	}
	takeProfit := entry + cfg.TakeProfitATR*atrValue
	stopLoss := entry - cfg.StopLossATR*atrValue

	label := Label{LabelNeutral: 1}
	for j := index + 1; j <= index+cfg.MaxHoldBars && j < len(bars); j++ {
		tpHit := bars[j].High >= takeProfit
		slHit := bars[j].Low <= stopLoss
		if tpHit && slHit {
			label.LabelNeutral = 0
			label.LabelLongLoss = 1
			break
		}
		if tpHit {
			label.LabelNeutral = 0
			label.LabelLongWin = 1
			break
		}
		if slHit {
			label.LabelNeutral = 0
			label.LabelLongLoss = 1
			break
		}
	}

	label.FwdReturn1 = forwardReturn(index, 1, bars)
	label.FwdReturn3 = forwardReturn(index, 3, bars)
	label.FwdReturn5 = forwardReturn(index, 5, bars)
	label.FwdReturn10 = forwardReturn(index, 10, bars)
	label.FwdMaxDrawdown, label.FwdMaxRunup = forwardExtremes(index, cfg.MaxHoldBars, bars)
	label.LabelShortRisk = clamp(math.Abs(math.Min(0, label.FwdMaxDrawdown))*100, 0, 100)
	label.ExpectedEdgeAfterCost = forwardReturn(index, cfg.MaxHoldBars, bars) - 2*(cfg.Replay.FeeRate+cfg.Replay.Slippage)
	if label.LabelLongWin == 1 {
		label.ExpectedEdgeAfterCost = math.Max(label.ExpectedEdgeAfterCost, safeLogRatio(takeProfit, entry)-2*(cfg.Replay.FeeRate+cfg.Replay.Slippage))
	}
	if label.LabelLongLoss == 1 {
		label.ExpectedEdgeAfterCost = math.Min(label.ExpectedEdgeAfterCost, safeLogRatio(stopLoss, entry)-2*(cfg.Replay.FeeRate+cfg.Replay.Slippage))
	}
	return label, true
}

func forwardReturn(index, horizon int, bars []PriceBar) float64 {
	if index < 0 || index+horizon >= len(bars) {
		return 0
	}
	return safeLogRatio(bars[index+horizon].Close, bars[index].Close)
}

func forwardExtremes(index, horizon int, bars []PriceBar) (float64, float64) {
	if index < 0 || index+1 >= len(bars) || bars[index].Close <= 0 {
		return 0, 0
	}
	end := index + horizon
	if end >= len(bars) {
		end = len(bars) - 1
	}
	entry := bars[index].Close
	maxDD := 0.0
	maxRunup := 0.0
	for j := index + 1; j <= end; j++ {
		maxDD = math.Min(maxDD, safeDiv(bars[j].Low, entry)-1)
		maxRunup = math.Max(maxRunup, safeDiv(bars[j].High, entry)-1)
	}
	return maxDD, maxRunup
}

func atrRaw(i, n int, bars []PriceBar) float64 {
	if i < 0 {
		return 0
	}
	start := i - n + 1
	if start < 0 {
		start = 0
	}
	var sum float64
	count := 0
	for j := start; j <= i; j++ {
		sum += trueRange(j, bars)
		count++
	}
	return safeDiv(sum, float64(count))
}
