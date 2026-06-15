package backtest

import (
	"math"
	"strings"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivot"
)

const (
	dataQualityOHLC      = "ohlc"
	dataQualityCloseOnly = "close_only"
)

type AdaptiveDiagnosticsOptions struct {
	LookaheadBars              int
	FalseTopRallyPct           float64
	FalseBottomDrawdownPct     float64
	ReclaimReentrySuccessPct   float64
	RunnerPositionMinBeforeTop float64
	ATHMode                    string
	DrawdownMode               string
}

type AdaptiveDiagnostics struct {
	CandidateTopCount               int                `json:"candidate_top_count"`
	ConfirmedTopCount               int                `json:"confirmed_top_count"`
	TopWatchCount                   int                `json:"top_watch_count"`
	TopShakeoutCount                int                `json:"top_shakeout_count"`
	ConfirmedBearCount              int                `json:"confirmed_bear_count"`
	NewATHResetCount                int                `json:"new_ath_reset_count"`
	ReclaimReentryCount             int                `json:"reclaim_reentry_count"`
	BottomWatchCount                int                `json:"bottom_watch_count"`
	BottomCapitulationCount         int                `json:"bottom_capitulation_count"`
	BottomReclaimCount              int                `json:"bottom_reclaim_count"`
	ConfirmedBottomCount            int                `json:"confirmed_bottom_count"`
	FailedBottomCount               int                `json:"failed_bottom_count"`
	FalseTopExitCount               int                `json:"false_top_exit_count"`
	FalseBottomEntryCount           int                `json:"false_bottom_entry_count"`
	CandidateTopToNewATHCount       int                `json:"candidate_top_to_new_ath_count"`
	CandidateTopToConfirmedTopCount int                `json:"candidate_top_to_confirmed_top_count"`
	ReclaimReentrySuccessRate       float64            `json:"reclaim_reentry_success_rate"`
	RetainedRunnerBenefit           float64            `json:"retained_runner_benefit"`
	MissedRallyAfterSell            float64            `json:"missed_rally_after_sell"`
	AvoidedDrawdownAfterSell        float64            `json:"avoided_drawdown_after_sell"`
	AverageStateDuration            map[string]float64 `json:"average_state_duration"`
	StateTransitionCount            int                `json:"state_transition_count"`
	AverageHoldingPeriod            float64            `json:"average_holding_period"`
	MaxMissedRally                  float64            `json:"max_missed_rally"`
	TurnoverByState                 map[string]float64 `json:"turnover_by_state"`
	TradesByState                   map[string]int     `json:"trades_by_state"`
	PnLByState                      map[string]float64 `json:"pnl_by_state"`
	DataQuality                     string             `json:"data_quality"`
	CloseOnlyWarning                bool               `json:"close_only_warning"`
	IntradayDiagnosticsApproximate  bool               `json:"intraday_diagnostics_approximate"`
	ATHMode                         string             `json:"ath_mode"`
	DrawdownMode                    string             `json:"drawdown_mode"`
}

type adaptiveStateTradeStats struct {
	turnoverNotional map[string]float64
	trades           map[string]int
	pnl              map[string]float64
}

func newAdaptiveStateTradeStats() *adaptiveStateTradeStats {
	return &adaptiveStateTradeStats{
		turnoverNotional: map[string]float64{},
		trades:           map[string]int{},
		pnl:              map[string]float64{},
	}
}

func (s *adaptiveStateTradeStats) add(diagnostics map[string]any, notional float64, trades int, pnl float64) {
	if s == nil || trades == 0 {
		return
	}
	state := adaptiveStateKeyFromDiagnostics(diagnostics)
	s.turnoverNotional[state] += math.Max(0, notional)
	s.trades[state] += trades
	s.pnl[state] += pnl
}

func adaptiveDiagnosticsOptionsFromCyclePivotConfig(config cyclepivot.Config) *AdaptiveDiagnosticsOptions {
	if config.Mode != cyclepivot.ModeAdaptive && config.Mode != cyclepivot.ModeLegacyOverlay {
		return nil
	}
	config = cyclepivot.ClampConfig(config)
	return &AdaptiveDiagnosticsOptions{
		LookaheadBars:              config.DiagnosticsLookaheadBars,
		FalseTopRallyPct:           config.FalseTopRallyPct,
		FalseBottomDrawdownPct:     config.FalseBottomDrawdownPct,
		ReclaimReentrySuccessPct:   config.ReclaimReentrySuccessPct,
		RunnerPositionMinBeforeTop: config.RunnerPositionMinBeforeTop,
		ATHMode:                    config.ATHMode,
		DrawdownMode:               config.DrawdownMode,
	}
}

func buildAdaptiveDiagnostics(
	bars []quant.Bar,
	evalStartIdx int,
	events []RebalanceEvent,
	series []AdaptiveCycleStatePoint,
	options AdaptiveDiagnosticsOptions,
	stateTrades *adaptiveStateTradeStats,
	averageHoldingPeriod float64,
	beginningEquity float64,
	dataQuality string,
) AdaptiveDiagnostics {
	if options.LookaheadBars <= 0 {
		options.LookaheadBars = 60
	}
	if options.FalseTopRallyPct <= 0 {
		options.FalseTopRallyPct = 0.10
	}
	if options.FalseBottomDrawdownPct <= 0 {
		options.FalseBottomDrawdownPct = 0.10
	}
	if options.ReclaimReentrySuccessPct <= 0 {
		options.ReclaimReentrySuccessPct = 0.10
	}
	if options.ATHMode == "" {
		options.ATHMode = cyclepivot.ATHModeClose
	}
	if options.DrawdownMode == "" {
		options.DrawdownMode = cyclepivot.DrawdownModeCloseToClose
	}
	out := AdaptiveDiagnostics{
		AverageStateDuration:           map[string]float64{},
		TurnoverByState:                map[string]float64{},
		TradesByState:                  map[string]int{},
		PnLByState:                     map[string]float64{},
		AverageHoldingPeriod:           averageHoldingPeriod,
		DataQuality:                    dataQuality,
		CloseOnlyWarning:               dataQuality == dataQualityCloseOnly,
		IntradayDiagnosticsApproximate: dataQuality == dataQualityCloseOnly,
		ATHMode:                        options.ATHMode,
		DrawdownMode:                   options.DrawdownMode,
	}
	attachStateSeriesDiagnostics(&out, bars, series, options)
	attachEventDiagnostics(&out, bars, evalStartIdx, events, series, options)
	if stateTrades != nil {
		for state, notional := range stateTrades.turnoverNotional {
			if beginningEquity > 0 {
				out.TurnoverByState[state] = notional / beginningEquity
			} else {
				out.TurnoverByState[state] = 0
			}
		}
		for state, trades := range stateTrades.trades {
			out.TradesByState[state] = trades
		}
		for state, pnl := range stateTrades.pnl {
			out.PnLByState[state] = pnl
		}
	}
	return out
}

func attachStateSeriesDiagnostics(out *AdaptiveDiagnostics, bars []quant.Bar, series []AdaptiveCycleStatePoint, options AdaptiveDiagnosticsOptions) {
	if len(series) == 0 {
		return
	}
	priceByTime := make(map[int64]float64, len(bars))
	for _, bar := range bars {
		priceByTime[bar.OpenTime] = bar.Close
	}
	type durationAcc struct {
		total    int
		segments int
	}
	durations := map[string]durationAcc{}
	prevKey := ""
	runLen := 0
	prevTop := ""
	prevBottom := ""
	candidateActive := false

	flushRun := func() {
		if prevKey == "" || runLen == 0 {
			return
		}
		acc := durations[prevKey]
		acc.total += runLen
		acc.segments++
		durations[prevKey] = acc
	}

	for i, point := range series {
		key := adaptiveStateKeyFromPoint(point)
		if i == 0 {
			prevKey = key
			runLen = 1
		} else if key == prevKey {
			runLen++
		} else {
			flushRun()
			out.StateTransitionCount++
			prevKey = key
			runLen = 1
		}

		if point.TopState != prevTop {
			switch point.TopState {
			case cyclepivot.TopStateTopWatch:
				out.TopWatchCount++
			case cyclepivot.TopStateCandidateTop:
				out.CandidateTopCount++
				candidateActive = true
			case cyclepivot.TopStateConfirmedDistributionTop:
				out.ConfirmedTopCount++
				if candidateActive {
					out.CandidateTopToConfirmedTopCount++
				}
				candidateActive = false
			case cyclepivot.TopStateTopShakeout:
				out.TopShakeoutCount++
			case cyclepivot.TopStateConfirmedBear:
				out.ConfirmedBearCount++
			}
			prevTop = point.TopState
		}
		if point.BottomState != prevBottom {
			switch point.BottomState {
			case cyclepivot.BottomStateBottomWatch:
				out.BottomWatchCount++
			case cyclepivot.BottomStateBottomCapitulation:
				out.BottomCapitulationCount++
			case cyclepivot.BottomStateBottomReclaim:
				out.BottomReclaimCount++
			case cyclepivot.BottomStateConfirmedBottom:
				out.ConfirmedBottomCount++
			case cyclepivot.BottomStateFailedBottom:
				out.FailedBottomCount++
			}
			prevBottom = point.BottomState
		}
		if point.NewATHReset {
			out.NewATHResetCount++
			if candidateActive || point.TopState == cyclepivot.TopStateBullAdvance {
				out.CandidateTopToNewATHCount++
			}
			candidateActive = false
		}
		if point.ReclaimTriggered {
			out.ReclaimReentryCount++
		}
		if i > 0 {
			prev := series[i-1]
			prevPrice := priceByTime[prev.TimestampMS]
			price := priceByTime[point.TimestampMS]
			if prevPrice > 0 && price > 0 && isPreConfirmedTopState(prev.TopState) && !prev.ConfirmedTop {
				runner := math.Min(prev.TargetPosition, options.RunnerPositionMinBeforeTop)
				if runner <= 0 {
					runner = options.RunnerPositionMinBeforeTop
				}
				out.RetainedRunnerBenefit += runner * (price/prevPrice - 1)
			}
		}
	}
	flushRun()
	for state, acc := range durations {
		if acc.segments > 0 {
			out.AverageStateDuration[state] = float64(acc.total) / float64(acc.segments)
		}
	}
}

func attachEventDiagnostics(out *AdaptiveDiagnostics, bars []quant.Bar, evalStartIdx int, events []RebalanceEvent, series []AdaptiveCycleStatePoint, options AdaptiveDiagnosticsOptions) {
	if len(bars) == 0 || len(events) == 0 {
		return
	}
	reentryByTime := map[int64]bool{}
	for _, point := range series {
		if point.ReclaimTriggered || point.NewATHReset {
			reentryByTime[point.TimestampMS] = true
		}
	}
	var topSellCount int
	var missedRallySum, avoidedDrawdownSum float64
	var reclaimAttempts, reclaimSuccesses int
	for _, event := range events {
		idx := firstBarIndexAtOrAfter(bars, event.TimestampMS)
		if idx < 0 || idx < evalStartIdx || event.Price <= 0 {
			continue
		}
		if isTopExitEvent(event) {
			if falseTopExitTriggered(bars, idx, event.Price, options) {
				out.FalseTopExitCount++
			}
			rally, drawdown := sellAftermath(bars, idx, event.Price, options, reentryByTime)
			missedRallySum += rally
			avoidedDrawdownSum += drawdown
			if rally > out.MaxMissedRally {
				out.MaxMissedRally = rally
			}
			topSellCount++
		}
		if isBottomEntryEvent(event) && falseBottomEntryTriggered(bars, idx, event.Price, options) {
			out.FalseBottomEntryCount++
		}
		if diagnosticBool(event.Diagnostics, "reclaim_triggered") {
			reclaimAttempts++
			if futureMaxReturn(bars, idx, event.Price, options) >= options.ReclaimReentrySuccessPct {
				reclaimSuccesses++
			}
		}
	}
	if topSellCount > 0 {
		out.MissedRallyAfterSell = missedRallySum / float64(topSellCount)
		out.AvoidedDrawdownAfterSell = avoidedDrawdownSum / float64(topSellCount)
	}
	if reclaimAttempts > 0 {
		out.ReclaimReentrySuccessRate = float64(reclaimSuccesses) / float64(reclaimAttempts)
	}
}

func isTopExitEvent(event RebalanceEvent) bool {
	if !hasOrderAction(event.Orders, "SELL") {
		return false
	}
	action, _ := diagnosticString(event.Diagnostics, "action")
	topState, _ := diagnosticString(event.Diagnostics, "top_state")
	return strings.Contains(action, "candidate_top") ||
		strings.Contains(action, "top_shakeout") ||
		topState == cyclepivot.TopStateCandidateTop ||
		topState == cyclepivot.TopStateTopShakeout
}

func isBottomEntryEvent(event RebalanceEvent) bool {
	if !hasOrderAction(event.Orders, "BUY") {
		return false
	}
	action, _ := diagnosticString(event.Diagnostics, "action")
	bottomState, _ := diagnosticString(event.Diagnostics, "bottom_state")
	return strings.Contains(action, "bottom_watch") ||
		strings.Contains(action, "bottom_capitulation") ||
		strings.Contains(action, "bottom_core") ||
		bottomState == cyclepivot.BottomStateBottomWatch ||
		bottomState == cyclepivot.BottomStateBottomCapitulation
}

func hasOrderAction(orders []quant.TradeIntent, action string) bool {
	for _, order := range orders {
		if order.Action == action {
			return true
		}
	}
	return false
}

func falseTopExitTriggered(bars []quant.Bar, idx int, price float64, options AdaptiveDiagnosticsOptions) bool {
	if idx < 0 || idx >= len(bars)-1 || price <= 0 {
		return false
	}
	priorATH := highestValueThrough(bars, idx, options.ATHMode)
	maxFuture := highestValueInRange(bars, idx+1, minIntLocal(len(bars)-1, idx+options.LookaheadBars), options.ATHMode)
	if priorATH > 0 && maxFuture > priorATH {
		return true
	}
	return maxFuture/price-1 >= options.FalseTopRallyPct
}

func falseBottomEntryTriggered(bars []quant.Bar, idx int, price float64, options AdaptiveDiagnosticsOptions) bool {
	if idx < 0 || idx >= len(bars)-1 || price <= 0 {
		return false
	}
	priorLow := lowestValueThrough(bars, idx, options.DrawdownMode)
	minFuture := lowestValueInRange(bars, idx+1, minIntLocal(len(bars)-1, idx+options.LookaheadBars), options.DrawdownMode)
	if priorLow > 0 && minFuture < priorLow {
		return true
	}
	return 1-minFuture/price >= options.FalseBottomDrawdownPct
}

func sellAftermath(bars []quant.Bar, idx int, price float64, options AdaptiveDiagnosticsOptions, stopByTime map[int64]bool) (float64, float64) {
	if idx < 0 || idx >= len(bars)-1 || price <= 0 {
		return 0, 0
	}
	end := minIntLocal(len(bars)-1, idx+options.LookaheadBars)
	maxPrice := price
	minPrice := price
	for i := idx + 1; i <= end; i++ {
		high := barHighValue(bars[i], options.ATHMode)
		low := barLowValue(bars[i], options.DrawdownMode)
		if high > maxPrice {
			maxPrice = high
		}
		if low > 0 && low < minPrice {
			minPrice = low
		}
		if stopByTime[bars[i].OpenTime] {
			break
		}
	}
	return math.Max(0, maxPrice/price-1), math.Max(0, 1-minPrice/price)
}

func futureMaxReturn(bars []quant.Bar, idx int, price float64, options AdaptiveDiagnosticsOptions) float64 {
	if idx < 0 || idx >= len(bars)-1 || price <= 0 {
		return 0
	}
	maxValue := highestValueInRange(bars, idx+1, minIntLocal(len(bars)-1, idx+options.LookaheadBars), options.ATHMode)
	return math.Max(0, maxValue/price-1)
}

func adaptiveStateKeyFromDiagnostics(diagnostics map[string]any) string {
	action, _ := diagnosticString(diagnostics, "action")
	topState, _ := diagnosticString(diagnostics, "top_state")
	bottomState, _ := diagnosticString(diagnostics, "bottom_state")
	if strings.Contains(action, "bottom") && bottomState != "" {
		return bottomState
	}
	if strings.Contains(action, "top") && topState != "" {
		return topState
	}
	if topState != "" && topState != cyclepivot.TopStateBullAdvance {
		return topState
	}
	if bottomState != "" && bottomState != cyclepivot.BottomStateBearDecline {
		return bottomState
	}
	if topState != "" {
		return topState
	}
	if bottomState != "" {
		return bottomState
	}
	return "unknown"
}

func adaptiveStateKeyFromPoint(point AdaptiveCycleStatePoint) string {
	if point.TopState != "" && point.TopState != cyclepivot.TopStateBullAdvance {
		return point.TopState
	}
	if point.BottomState != "" && point.BottomState != cyclepivot.BottomStateBearDecline {
		return point.BottomState
	}
	if point.TopState != "" {
		return point.TopState
	}
	if point.BottomState != "" {
		return point.BottomState
	}
	return "unknown"
}

func isPreConfirmedTopState(state string) bool {
	return state == cyclepivot.TopStateTopWatch ||
		state == cyclepivot.TopStateCandidateTop ||
		state == cyclepivot.TopStateTopShakeout
}

func detectDataQuality(bars []quant.Bar) string {
	if len(bars) == 0 {
		return dataQualityCloseOnly
	}
	hasRange := false
	for _, bar := range bars {
		validOHLC := bar.Open > 0 && bar.High > 0 && bar.Low > 0 && bar.Close > 0 &&
			bar.High >= math.Max(bar.Open, bar.Close) &&
			bar.Low <= math.Min(bar.Open, bar.Close)
		if !validOHLC {
			return dataQualityCloseOnly
		}
		if bar.Open != bar.Close || bar.High != bar.Close || bar.Low != bar.Close {
			hasRange = true
		}
	}
	if hasRange {
		return dataQualityOHLC
	}
	return dataQualityCloseOnly
}

func highestValueThrough(bars []quant.Bar, idx int, athMode string) float64 {
	if idx >= len(bars) {
		idx = len(bars) - 1
	}
	maxValue := 0.0
	for i := 0; i <= idx; i++ {
		value := barHighValue(bars[i], athMode)
		if value > maxValue {
			maxValue = value
		}
	}
	return maxValue
}

func lowestValueThrough(bars []quant.Bar, idx int, drawdownMode string) float64 {
	if idx >= len(bars) {
		idx = len(bars) - 1
	}
	minValue := math.MaxFloat64
	for i := 0; i <= idx; i++ {
		value := barLowValue(bars[i], drawdownMode)
		if value > 0 && value < minValue {
			minValue = value
		}
	}
	if minValue == math.MaxFloat64 {
		return 0
	}
	return minValue
}

func highestValueInRange(bars []quant.Bar, start, end int, athMode string) float64 {
	if start < 0 {
		start = 0
	}
	if end >= len(bars) {
		end = len(bars) - 1
	}
	maxValue := 0.0
	for i := start; i <= end; i++ {
		value := barHighValue(bars[i], athMode)
		if value > maxValue {
			maxValue = value
		}
	}
	return maxValue
}

func lowestValueInRange(bars []quant.Bar, start, end int, drawdownMode string) float64 {
	if start < 0 {
		start = 0
	}
	if end >= len(bars) {
		end = len(bars) - 1
	}
	minValue := math.MaxFloat64
	for i := start; i <= end; i++ {
		value := barLowValue(bars[i], drawdownMode)
		if value > 0 && value < minValue {
			minValue = value
		}
	}
	if minValue == math.MaxFloat64 {
		return 0
	}
	return minValue
}

func barHighValue(bar quant.Bar, athMode string) float64 {
	if athMode == cyclepivot.ATHModeHigh && bar.High > 0 {
		return bar.High
	}
	return bar.Close
}

func barLowValue(bar quant.Bar, drawdownMode string) float64 {
	if drawdownMode == cyclepivot.DrawdownModeHighToLow && bar.Low > 0 {
		return bar.Low
	}
	return bar.Close
}

func equityCurveReturns(curve []float64) []float64 {
	if len(curve) < 2 {
		return nil
	}
	out := make([]float64, 0, len(curve)-1)
	for i := 1; i < len(curve); i++ {
		if curve[i-1] <= 0 {
			out = append(out, 0)
			continue
		}
		out = append(out, curve[i]/curve[i-1]-1)
	}
	return out
}

func annualizedSharpe(returns []float64, periods float64) float64 {
	mean, std := meanStd(returns)
	if std <= 1e-9 {
		return 0
	}
	return mean / std * math.Sqrt(periods)
}

func annualizedSortino(returns []float64, periods float64) float64 {
	if len(returns) == 0 {
		return 0
	}
	var sum, downside float64
	var downN int
	for _, ret := range returns {
		sum += ret
		if ret < 0 {
			downside += ret * ret
			downN++
		}
	}
	if downN == 0 {
		return 0
	}
	downStd := math.Sqrt(downside / float64(downN))
	if downStd <= 1e-9 {
		return 0
	}
	return (sum / float64(len(returns))) / downStd * math.Sqrt(periods)
}

func meanStd(values []float64) (float64, float64) {
	if len(values) == 0 {
		return 0, 0
	}
	var sum float64
	for _, value := range values {
		sum += value
	}
	mean := sum / float64(len(values))
	var ss float64
	for _, value := range values {
		delta := value - mean
		ss += delta * delta
	}
	return mean, math.Sqrt(ss / float64(len(values)))
}

func periodsPerYearFromTimestamps(timestamps []int64) float64 {
	if len(timestamps) < 2 {
		return 365
	}
	years := backtestYears(timestamps)
	if years <= 0 {
		return 365
	}
	return float64(len(timestamps)-1) / years
}

func backtestYears(timestamps []int64) float64 {
	if len(timestamps) < 2 {
		return 0
	}
	duration := timestamps[len(timestamps)-1] - timestamps[0]
	if duration <= 0 {
		return 0
	}
	return float64(duration) / (365.25 * 24 * 60 * 60 * 1000)
}

func annualizedReturnFromROI(roi, years float64) float64 {
	if years <= 0 || roi <= -1 {
		return 0
	}
	return math.Pow(1+roi, 1/years) - 1
}

func safeRatio(numerator, denominator float64) float64 {
	if math.Abs(denominator) <= 1e-12 {
		return 0
	}
	return numerator / denominator
}

func timeInMarket(positionCurve []float64) float64 {
	if len(positionCurve) == 0 {
		return 0
	}
	var count int
	for _, position := range positionCurve {
		if position > 1e-9 {
			count++
		}
	}
	return float64(count) / float64(len(positionCurve))
}

func minIntLocal(a, b int) int {
	if a < b {
		return a
	}
	return b
}
