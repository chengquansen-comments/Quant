package cyclepivot

import (
	"math"
	"time"

	"quantsaas/internal/quant"
)

const dayMillis int64 = 86_400_000

type adaptiveFeatures struct {
	Price                    float64
	PreviousClose            float64
	PreviousATH              float64
	CurrentATH               float64
	DaysSinceATH             int
	DrawdownFromATH          float64
	RollingLow               float64
	DaysSinceRollingLow      int
	ReboundFromRollingLow    float64
	NewATH                   bool
	NewRollingLow            bool
	SMA200D                  float64
	SMA20W                   float64
	SMA50W                   float64
	SMA200DSlope             float64
	SMA20WSlope              float64
	SMA50WSlope              float64
	CrossedAboveSMA20W       bool
	CrossedAboveSMA50W       bool
	CrossedAboveSMA200D      bool
	CrossedBelowSMA20W       bool
	CrossedBelowSMA50W       bool
	CrossedBelowSMA200D      bool
	Return90D                float64
	Return180D               float64
	DaysSinceHalving         int
	EstimatedDaysToHalving   int
	TopPreheatWindow         bool
	TopCoreWindow            bool
	TopLateWindow            bool
	TopInvalidWindow         bool
	BottomPreheatWindow      bool
	BottomCoreWindow         bool
	BottomLateWindow         bool
	BottomInvalidWindow      bool
	PreHalvingBottomWide     bool
	PreHalvingBottomCore     bool
	LowerHigh                bool
	HigherLow                bool
	RapidDropFromATH         bool
	TrendConstructive        bool
	LongTermTrendBroken      bool
	AllMajorMAsDownAndBelow  bool
	PriceBelowAllMajorMAs    bool
	PriceAbove20WOr200D      bool
	Recovered20WOr200D       bool
	ReboundFailedBeforePrior bool
}

type adaptiveDecision struct {
	TargetWeight            float64
	Reason                  string
	TopTimeScore            float64
	BottomTimeScore         float64
	TopConfirmationScore    float64
	BottomConfirmationScore float64
	TopConfirmationSignals  int
	NewATHReset             bool
	ReclaimTriggered        bool
	FailedRebound           bool
	PositionCap             float64
}

func stepAdaptive(input quant.StrategyInput, params Params, config Config, runtimeState RuntimeState) quant.StrategyOutput {
	if len(input.Closes) < requiredAdaptiveBars(config) || len(input.Timestamps) == 0 || len(input.Closes) != len(input.Timestamps) {
		return quant.StrategyOutput{RuntimeStateNext: runtimeState.ToMap()}
	}

	price := input.Closes[len(input.Closes)-1]
	nowMS := input.NowMS
	if nowMS == 0 {
		nowMS = input.Timestamps[len(input.Timestamps)-1]
	}
	if price <= 0 {
		return quant.StrategyOutput{RuntimeStateNext: runtimeState.ToMap()}
	}

	totalEquity := input.Portfolio.USDTBalance +
		(input.Portfolio.DeadBTC+input.Portfolio.FloatBTC+input.Portfolio.ColdSealedBTC)*price
	if totalEquity <= 0 {
		return quant.StrategyOutput{RuntimeStateNext: runtimeState.ToMap()}
	}

	currentWeight := quant.ClipFloat64((input.Portfolio.FloatBTC*price)/totalEquity, 0, 1)
	features := buildAdaptiveFeatures(input.Closes, input.Timestamps, input.PriceBars, nowMS, config)
	prevTopState := runtimeState.TopState
	prevBottomState := runtimeState.BottomState
	decision := evaluateAdaptiveCycle(features, config, &runtimeState, currentWeight, nowMS)

	targetWeight := quant.ClipFloat64(decision.TargetWeight, 0, config.MaxWeightCap)
	stateChanged := adaptiveStateChanged(prevTopState, prevBottomState, runtimeState.TopState, runtimeState.BottomState)
	cooldownApplied := false
	cooldownReason := ""
	targetWeight, cooldownApplied, cooldownReason = applyAdaptiveTradeCooldown(targetWeight, currentWeight, config, &runtimeState, nowMS, stateChanged)
	monthlyLimitApplied := false
	monthlyLimitReason := ""
	targetWeight, monthlyLimitApplied, monthlyLimitReason = applyAdaptiveMonthlyLimits(targetWeight, currentWeight, config, &runtimeState, nowMS)
	orders, orderUSD, actualOrderUSD := buildOrders(input.Portfolio, price, totalEquity, currentWeight, targetWeight, config, params.SpawnPoint, decision.Reason)
	if stateChanged {
		runtimeState.LastStateChangeBarMS = nowMS
	}
	if len(orders) > 0 {
		runtimeState.LastTradeDirection = tradeDirectionFromOrders(orders)
		runtimeState.LastTradeBarMS = nowMS
		recordAdaptiveMonthlyTrade(&runtimeState, nowMS, actualOrderUSD, totalEquity)
	}
	runtimeState.LastProcessedBarMS = nowMS
	runtimeState.LastTargetWeight = targetWeight
	runtimeState.CyclePhase = CycleExpansionHold
	runtimeState.DecisionCount++
	runtimeState.LastRollingLow = features.RollingLow

	return quant.StrategyOutput{
		Orders:           orders,
		RuntimeStateNext: runtimeState.ToMap(),
		Diagnostics: map[string]any{
			"mode":                       ModeAdaptive,
			"ath_mode":                   config.ATHMode,
			"drawdown_mode":              config.DrawdownMode,
			"total_equity":               totalEquity,
			"price":                      price,
			"current_weight":             currentWeight,
			"target_weight":              targetWeight,
			"target_position":            targetWeight,
			"action":                     decision.Reason,
			"top_state":                  runtimeState.TopState,
			"bottom_state":               runtimeState.BottomState,
			"top_time_score":             decision.TopTimeScore,
			"bottom_time_score":          decision.BottomTimeScore,
			"top_confirmation_score":     decision.TopConfirmationScore,
			"bottom_confirmation_score":  decision.BottomConfirmationScore,
			"top_confirmation_signals":   decision.TopConfirmationSignals,
			"candidate_top":              runtimeState.CandidateTop,
			"confirmed_top":              runtimeState.ConfirmedTop,
			"new_ath_reset":              decision.NewATHReset,
			"reclaim_triggered":          decision.ReclaimTriggered,
			"failed_rebound":             decision.FailedRebound,
			"position_cap":               decision.PositionCap,
			"current_ath":                features.CurrentATH,
			"previous_ath":               features.PreviousATH,
			"drawdown_from_current_ath":  features.DrawdownFromATH,
			"rolling_low":                features.RollingLow,
			"rebound_from_rolling_low":   features.ReboundFromRollingLow,
			"days_since_ath":             features.DaysSinceATH,
			"days_since_halving":         features.DaysSinceHalving,
			"estimated_days_to_halving":  features.EstimatedDaysToHalving,
			"sma_200d":                   features.SMA200D,
			"sma_20w":                    features.SMA20W,
			"sma_50w":                    features.SMA50W,
			"sma_200d_slope":             features.SMA200DSlope,
			"sma_20w_slope":              features.SMA20WSlope,
			"sma_50w_slope":              features.SMA50WSlope,
			"lower_high":                 features.LowerHigh,
			"higher_low":                 features.HigherLow,
			"new_ath":                    features.NewATH,
			"new_rolling_low":            features.NewRollingLow,
			"candidate_top_count":        runtimeState.CandidateTopCount,
			"confirmed_top_count":        runtimeState.ConfirmedTopCount,
			"new_ath_reset_count":        runtimeState.NewATHResetCount,
			"reclaim_reentry_count":      runtimeState.ReclaimReentryCount,
			"failed_bottom_count":        runtimeState.FailedBottomCount,
			"confirmed_bottom_count":     runtimeState.ConfirmedBottomCount,
			"bottom_watch_count":         runtimeState.BottomWatchCount,
			"bottom_reclaim_count":       runtimeState.BottomReclaimCount,
			"top_sold_weight":            runtimeState.TopSoldWeight,
			"order_usd":                  quant.RoundToUSDT(orderUSD),
			"actual_order_usd":           quant.RoundToUSDT(actualOrderUSD),
			"trade_cooldown_applied":     cooldownApplied,
			"trade_cooldown_reason":      cooldownReason,
			"monthly_limit_applied":      monthlyLimitApplied,
			"monthly_limit_reason":       monthlyLimitReason,
			"trade_count_this_month":     runtimeState.TradeCountThisMonth,
			"turnover_this_month":        runtimeState.TurnoverThisMonth,
			"decision_count":             runtimeState.DecisionCount,
			"soft_top_preheat_window":    features.TopPreheatWindow,
			"soft_top_core_window":       features.TopCoreWindow,
			"soft_top_late_window":       features.TopLateWindow,
			"soft_bottom_preheat_window": features.BottomPreheatWindow,
			"soft_bottom_core_window":    features.BottomCoreWindow,
			"soft_bottom_late_window":    features.BottomLateWindow,
			"pre_halving_bottom_wide":    features.PreHalvingBottomWide,
			"pre_halving_bottom_core":    features.PreHalvingBottomCore,
		},
	}
}

func evaluateAdaptiveCycle(feature adaptiveFeatures, config Config, state *RuntimeState, currentWeight float64, nowMS int64) adaptiveDecision {
	if state.TopState == "" {
		state.TopState = TopStateBullAdvance
	}
	if state.BottomState == "" {
		state.BottomState = BottomStateBearDecline
	}
	if state.TopAnchorATH <= 0 {
		state.TopAnchorATH = feature.CurrentATH
	}

	failedRebound := isFailedTopRebound(feature, config, state)
	topTimeScore := adaptiveTopTimeScore(feature, config, failedRebound)
	bottomTimeScore := adaptiveBottomTimeScore(feature, config)
	topConfirmationScore := adaptiveTopConfirmationScore(feature, config, failedRebound)
	bottomConfirmationScore := adaptiveBottomConfirmationScore(feature, config)
	topSignals := adaptiveTopConfirmationSignals(feature, config, failedRebound)
	decision := adaptiveDecision{
		TargetWeight:            holdAdaptiveTarget(config),
		Reason:                  "cyclepivot_adaptive_hold",
		TopTimeScore:            topTimeScore,
		BottomTimeScore:         bottomTimeScore,
		TopConfirmationScore:    topConfirmationScore,
		BottomConfirmationScore: bottomConfirmationScore,
		TopConfirmationSignals:  topSignals,
		FailedRebound:           failedRebound,
	}

	if shouldResetTopOnNewATH(feature, state) {
		state.CandidateTop = false
		state.ConfirmedTop = false
		state.CandidateTopTimeMS = 0
		state.CandidateTopAnchorATH = feature.CurrentATH
		state.TopAnchorATH = feature.CurrentATH
		state.TopDrawdownLow = 0
		state.TopState = TopStateBullAdvance
		state.NewATHResetCount++
		reentry := state.TopSoldWeight * config.ReclaimReentryPct
		state.TopSoldWeight = math.Max(0, state.TopSoldWeight-reentry)
		if reentry > 0 {
			state.ReclaimReentryCount++
		}
		decision.TargetWeight = math.Max(currentWeight, currentWeight+reentry)
		decision.Reason = "cyclepivot_adaptive_new_ath_reset"
		decision.NewATHReset = true
		decision.ReclaimTriggered = reentry > 0
		decision.PositionCap = config.BullAdvanceMaxPosition
		decision.TargetWeight = finalizeAdaptiveTarget(decision.TargetWeight, decision.PositionCap, config, state, currentWeight)
		return decision
	}

	reclaimTriggered := shouldReclaimTop(feature, config, state)
	if reclaimTriggered {
		reentry := state.TopSoldWeight * config.ReclaimReentryPct
		state.TopSoldWeight = math.Max(0, state.TopSoldWeight-reentry)
		state.CandidateTop = false
		state.ConfirmedTop = false
		state.TopState = TopStateTopWatch
		state.LastReclaimPrice = feature.Price
		state.ReclaimReentryCount++
		decision.TargetWeight = math.Max(currentWeight, currentWeight+reentry)
		decision.Reason = "cyclepivot_adaptive_reclaim_reentry"
		decision.ReclaimTriggered = true
		decision.PositionCap = config.TopWatchMaxPosition
		decision.TargetWeight = finalizeAdaptiveTarget(decision.TargetWeight, decision.PositionCap, config, state, currentWeight)
		return decision
	}

	if state.CandidateTop {
		if state.TopDrawdownLow <= 0 || feature.Price < state.TopDrawdownLow {
			state.TopDrawdownLow = feature.Price
		}
	}

	topAction := false
	topWindowContext := feature.TopPreheatWindow || feature.TopCoreWindow || feature.TopLateWindow
	switch {
	case state.CandidateTop && topConfirmationScore >= config.ConfirmedTopScoreThreshold && topSignals >= config.ConfirmedTopMinSignals:
		if !state.ConfirmedTop {
			state.ConfirmedTopCount++
		}
		state.ConfirmedTop = true
		state.TopState = TopStateConfirmedDistributionTop
		decision.TargetWeight = stagedSellTarget(currentWeight, config.TrendBreakSellPct, config.ConfirmedTopPositionMax, config.ConfirmedTopPositionMin)
		decision.Reason = "cyclepivot_adaptive_confirmed_top"
		decision.PositionCap = config.ConfirmedTopPositionMax
		topAction = true
	case state.CandidateTop && feature.DrawdownFromATH >= config.TopShakeoutDrawdownPct && !feature.LongTermTrendBroken:
		state.TopState = TopStateTopShakeout
		decision.TargetWeight = stagedSellTarget(currentWeight, config.TopShakeoutSellPct, config.TopShakeoutMaxPosition, config.RunnerPositionMinBeforeTop)
		decision.Reason = "cyclepivot_adaptive_top_shakeout"
		decision.PositionCap = config.TopShakeoutMaxPosition
		topAction = true
	case topWindowContext && topTimeScore >= config.CandidateTopScoreThreshold && feature.DrawdownFromATH >= config.CandidateTopDrawdownPct:
		if !state.CandidateTop {
			state.CandidateTopCount++
			state.CandidateTopTimeMS = nowMS
			state.CandidateTopAnchorATH = feature.CurrentATH
			state.TopDrawdownLow = feature.Price
		}
		state.CandidateTop = true
		state.TopState = TopStateCandidateTop
		decision.TargetWeight = stagedSellTarget(currentWeight, config.CandidateTopSellPct, config.CandidateTopMaxPosition, config.RunnerPositionMinBeforeTop)
		decision.Reason = "cyclepivot_adaptive_candidate_top"
		decision.PositionCap = config.CandidateTopMaxPosition
		topAction = true
	case topTimeScore >= config.CandidateTopScoreThreshold && (feature.TopPreheatWindow || feature.TopCoreWindow || feature.TopLateWindow):
		state.TopState = TopStateTopWatch
		decision.TargetWeight = stagedSellTarget(currentWeight, config.TopWatchSellPct, config.TopWatchMaxPosition, config.RunnerPositionMinBeforeTop)
		decision.Reason = "cyclepivot_adaptive_top_watch"
		decision.PositionCap = config.TopWatchMaxPosition
		topAction = true
	case state.ConfirmedTop && feature.LongTermTrendBroken:
		state.TopState = TopStateConfirmedBear
		decision.TargetWeight = stagedSellTarget(currentWeight, config.TrendBreakSellPct, config.ConfirmedBearMaxPosition, config.CorePosition)
		decision.Reason = "cyclepivot_adaptive_confirmed_bear"
		decision.PositionCap = config.ConfirmedBearMaxPosition
		topAction = true
	default:
		state.TopState = TopStateBullAdvance
	}

	if topAction {
		decision.TargetWeight = finalizeAdaptiveTarget(decision.TargetWeight, decision.PositionCap, config, state, currentWeight)
		if decision.TargetWeight < currentWeight {
			state.TopSoldWeight += currentWeight - decision.TargetWeight
		}
		return decision
	}

	bottomAction := evaluateAdaptiveBottom(feature, config, state, currentWeight, &decision)
	if bottomAction {
		decision.TargetWeight = finalizeAdaptiveTarget(decision.TargetWeight, decision.PositionCap, config, state, currentWeight)
		return decision
	}

	state.BottomState = BottomStateBearDecline
	decision.PositionCap = config.BullAdvanceMaxPosition
	decision.TargetWeight = finalizeAdaptiveTarget(decision.TargetWeight, decision.PositionCap, config, state, currentWeight)
	return decision
}

func evaluateAdaptiveBottom(feature adaptiveFeatures, config Config, state *RuntimeState, currentWeight float64, decision *adaptiveDecision) bool {
	bottomContext := decision.BottomTimeScore >= config.BottomWatchScoreThreshold ||
		feature.BottomPreheatWindow || feature.BottomCoreWindow || feature.BottomLateWindow ||
		feature.PreHalvingBottomWide || feature.PreHalvingBottomCore ||
		feature.DrawdownFromATH >= config.DeepDrawdown50Pct
	continuingBreakdown := feature.NewRollingLow || feature.AllMajorMAsDownAndBelow ||
		(feature.BottomInvalidWindow && !feature.TrendConstructive)

	switch {
	case bottomContext && continuingBreakdown:
		if state.BottomState != BottomStateFailedBottom {
			state.FailedBottomCount++
		}
		state.BottomState = BottomStateFailedBottom
		decision.TargetWeight = math.Min(currentWeight, config.FailedBottomMaxPosition)
		decision.Reason = "cyclepivot_adaptive_failed_bottom"
		decision.PositionCap = config.FailedBottomMaxPosition
		return true
	case decision.BottomConfirmationScore >= config.ConfirmedBottomScoreThreshold && !feature.NewRollingLow && feature.TrendConstructive:
		if state.BottomState != BottomStateConfirmedBottom {
			state.ConfirmedBottomCount++
		}
		state.BottomState = BottomStateConfirmedBottom
		decision.TargetWeight = stagedBuyTarget(currentWeight, config.ConfirmedBottomBuyPct, config.ConfirmedBottomMaxPosition)
		decision.Reason = "cyclepivot_adaptive_confirmed_bottom"
		decision.PositionCap = config.ConfirmedBottomMaxPosition
		return true
	case decision.BottomConfirmationScore >= config.BottomReclaimScoreThreshold && !feature.NewRollingLow && feature.PriceAbove20WOr200D:
		if state.BottomState != BottomStateBottomReclaim {
			state.BottomReclaimCount++
		}
		state.BottomState = BottomStateBottomReclaim
		decision.TargetWeight = stagedBuyTarget(currentWeight, config.ReclaimBuyPct, config.BottomReclaimMaxPosition)
		decision.Reason = "cyclepivot_adaptive_bottom_reclaim"
		decision.PositionCap = config.BottomReclaimMaxPosition
		return true
	case bottomContext && feature.DrawdownFromATH >= config.DeepDrawdown60Pct:
		state.BottomState = BottomStateBottomCapitulation
		decision.TargetWeight = stagedBuyTarget(currentWeight, config.CapitulationBuyPct, config.BottomCapitulationMaxPosition)
		decision.Reason = "cyclepivot_adaptive_bottom_capitulation"
		decision.PositionCap = config.BottomCapitulationMaxPosition
		return true
	case bottomContext:
		if state.BottomState != BottomStateBottomWatch {
			state.BottomWatchCount++
		}
		state.BottomState = BottomStateBottomWatch
		capPosition := config.BottomWatchMaxPosition
		if feature.DrawdownFromATH >= config.DeepDrawdown50Pct && !feature.TrendConstructive {
			capPosition = config.BottomCoreNoTrendMaxPosition
		}
		decision.TargetWeight = stagedBuyTarget(currentWeight, config.BottomWatchBuyPct, capPosition)
		decision.Reason = "cyclepivot_adaptive_bottom_watch"
		decision.PositionCap = capPosition
		return true
	default:
		return false
	}
}

func buildAdaptiveFeatures(closes []float64, timestamps []int64, priceBars []quant.PriceBar, nowMS int64, config Config) adaptiveFeatures {
	price := closes[len(closes)-1]
	hasOHLC := hasCompleteOHLC(priceBars, len(closes))
	athSeries := closes
	if hasOHLC && config.ATHMode == ATHModeHigh {
		athSeries = highSeries(priceBars)
	}
	rollingSeries := closes
	if hasOHLC && config.DrawdownMode == DrawdownModeHighToLow {
		rollingSeries = lowSeries(priceBars)
	}
	previousATH, _ := highestClose(athSeries[:len(athSeries)-1])
	currentATH, athIndex := highestClose(athSeries)
	rolling := rollingWindow(rollingSeries, config.RollingLowLookbackN)
	rollingLow, rollingLowIndex := lowestClose(rolling)
	prevRollingLow, _ := lowestClose(rollingWindow(rollingSeries[:len(rollingSeries)-1], config.RollingLowLookbackN))
	drawdownPrice := price
	if hasOHLC && config.DrawdownMode == DrawdownModeHighToLow {
		drawdownPrice = priceBars[len(closes)-1].Low
	}
	daysSinceHalving, daysToHalving := cycleDistances(nowMS, config)
	feature := adaptiveFeatures{
		Price:                  price,
		PreviousClose:          closes[len(closes)-2],
		PreviousATH:            previousATH,
		CurrentATH:             currentATH,
		DaysSinceATH:           len(closes) - 1 - athIndex,
		DrawdownFromATH:        drawdownFrom(drawdownPrice, currentATH),
		RollingLow:             rollingLow,
		DaysSinceRollingLow:    len(rolling) - 1 - rollingLowIndex,
		ReboundFromRollingLow:  reboundFrom(price, rollingLow),
		NewATH:                 previousATH > 0 && currentATH > previousATH,
		NewRollingLow:          prevRollingLow > 0 && rollingSeries[len(rollingSeries)-1] <= prevRollingLow,
		SMA200D:                simpleMovingAverage(closes, config.SMA200D),
		SMA20W:                 simpleMovingAverage(closes, config.SMA20W),
		SMA50W:                 simpleMovingAverage(closes, config.SMA50W),
		SMA200DSlope:           smaSlope(closes, config.SMA200D),
		SMA20WSlope:            smaSlope(closes, config.SMA20W),
		SMA50WSlope:            smaSlope(closes, config.SMA50W),
		CrossedAboveSMA20W:     crossedAbove(closes, config.SMA20W),
		CrossedAboveSMA50W:     crossedAbove(closes, config.SMA50W),
		CrossedAboveSMA200D:    crossedAbove(closes, config.SMA200D),
		CrossedBelowSMA20W:     crossedBelow(closes, config.SMA20W),
		CrossedBelowSMA50W:     crossedBelow(closes, config.SMA50W),
		CrossedBelowSMA200D:    crossedBelow(closes, config.SMA200D),
		Return90D:              simpleReturn(closes, 90),
		Return180D:             simpleReturn(closes, 180),
		DaysSinceHalving:       daysSinceHalving,
		EstimatedDaysToHalving: daysToHalving,
		LowerHigh:              hasConfirmedLowerHigh(closes, config.PivotConfirmBars, 0.03),
		HigherLow:              hasConfirmedHigherLow(closes, config.PivotConfirmBars, 0.03),
	}
	feature.TopPreheatWindow = inRange(feature.DaysSinceHalving, config.TopPreheatStartDaysAfterHalving, config.TopPreheatEndDaysAfterHalving)
	feature.TopCoreWindow = inRange(feature.DaysSinceHalving, config.TopCoreStartDaysAfterHalving, config.TopCoreEndDaysAfterHalving)
	feature.TopLateWindow = inRange(feature.DaysSinceHalving, config.TopLateStartDaysAfterHalving, config.TopLateEndDaysAfterHalving)
	feature.TopInvalidWindow = feature.DaysSinceHalving > config.TopInvalidAfterHalvingDays
	feature.BottomPreheatWindow = inRange(feature.DaysSinceATH, config.BottomPreheatStartDaysSinceATH, config.BottomPreheatEndDaysSinceATH)
	feature.BottomCoreWindow = inRange(feature.DaysSinceATH, config.BottomCoreStartDaysSinceATH, config.BottomCoreEndDaysSinceATH)
	feature.BottomLateWindow = inRange(feature.DaysSinceATH, config.BottomLateStartDaysSinceATH, config.BottomLateEndDaysSinceATH)
	feature.BottomInvalidWindow = feature.DaysSinceATH > config.BottomInvalidAfterATHDays
	feature.PreHalvingBottomWide = inRange(feature.EstimatedDaysToHalving, config.PreHalvingBottomWideStartDays, config.PreHalvingBottomWideEndDays)
	feature.PreHalvingBottomCore = inRange(feature.EstimatedDaysToHalving, config.PreHalvingBottomCoreStartDays, config.PreHalvingBottomCoreEndDays)
	feature.RapidDropFromATH = feature.DaysSinceATH <= config.TopQuickDropDays && feature.DrawdownFromATH >= config.RapidDropDrawdownPct
	feature.PriceBelowAllMajorMAs = priceBelowMA(price, feature.SMA20W) && priceBelowMA(price, feature.SMA50W) && priceBelowMA(price, feature.SMA200D)
	feature.PriceAbove20WOr200D = priceAboveMA(price, feature.SMA20W) || priceAboveMA(price, feature.SMA200D)
	feature.Recovered20WOr200D = feature.CrossedAboveSMA20W || feature.CrossedAboveSMA200D
	feature.TrendConstructive = (priceAboveMA(price, feature.SMA20W) && feature.SMA20WSlope > 0) ||
		(priceAboveMA(price, feature.SMA200D) && feature.SMA200DSlope >= 0)
	feature.LongTermTrendBroken = (priceBelowMA(price, feature.SMA50W) || priceBelowMA(price, feature.SMA200D)) &&
		(feature.SMA50WSlope < 0 || feature.SMA200DSlope < 0)
	feature.AllMajorMAsDownAndBelow = feature.PriceBelowAllMajorMAs &&
		feature.SMA20WSlope < 0 && feature.SMA50WSlope < 0 && feature.SMA200DSlope < 0
	return feature
}

func adaptiveTopTimeScore(feature adaptiveFeatures, config Config, failedRebound bool) float64 {
	score := 0.0
	if feature.TopPreheatWindow {
		score += 15
	}
	if feature.TopCoreWindow {
		score += 25
	}
	if feature.TopLateWindow {
		score += 15
	}
	if feature.DaysSinceHalving > config.TopCoreEndDaysAfterHalving && feature.DrawdownFromATH < config.CandidateTopDrawdownPct {
		score += 10
	}
	if feature.SMA200D > 0 && feature.Price/feature.SMA200D-1 >= config.SMA200ExtensionPct {
		score += 10
	}
	if feature.Return90D >= config.ExtremeReturn90D || feature.Return180D >= config.ExtremeReturn180D {
		score += 10
	}
	if feature.DrawdownFromATH >= config.CandidateTopDrawdownPct {
		score += 10
	}
	if feature.DrawdownFromATH >= config.TopShakeoutDrawdownPct {
		score += 10
	}
	if feature.CrossedBelowSMA20W || priceBelowMA(feature.Price, feature.SMA20W) {
		score += 10
	}
	if feature.CrossedBelowSMA50W || feature.CrossedBelowSMA200D || priceBelowMA(feature.Price, feature.SMA50W) || priceBelowMA(feature.Price, feature.SMA200D) {
		score += 15
	}
	if failedRebound {
		score += 15
	}
	if feature.LowerHigh {
		score += 10
	}
	if feature.Return90D < 0 {
		score += 10
	}
	if feature.RapidDropFromATH {
		score += 10
	}
	if feature.NewATH {
		score -= 25
	}
	if feature.CrossedAboveSMA20W {
		score -= 10
	}
	if feature.CrossedAboveSMA50W {
		score -= 15
	}
	if feature.ReboundFromRollingLow >= config.RollingLowRebound30Pct && feature.TrendConstructive {
		score -= 10
	}
	if feature.TopPreheatWindow || feature.TopCoreWindow || feature.TopLateWindow {
		if feature.NewATH {
			score -= 10
		}
	}
	if priceAboveMA(feature.Price, feature.SMA20W) && feature.SMA20WSlope > 0 {
		score -= 10
	}
	return quant.ClipFloat64(score, 0, 100)
}

func adaptiveBottomTimeScore(feature adaptiveFeatures, config Config) float64 {
	score := 0.0
	if feature.BottomPreheatWindow {
		score += 15
	}
	if feature.BottomCoreWindow {
		score += 25
	}
	if feature.BottomLateWindow {
		score += 15
	}
	if inRange(feature.DaysSinceATH, 320, 450) {
		score += 20
	}
	if feature.PreHalvingBottomWide {
		score += 10
	}
	if feature.PreHalvingBottomCore {
		score += 10
	}
	if feature.DrawdownFromATH >= config.DeepDrawdown50Pct {
		score += 10
	}
	if feature.DrawdownFromATH >= config.DeepDrawdown60Pct {
		score += 10
	}
	if feature.DrawdownFromATH >= config.DeepDrawdown70Pct {
		score += 10
	}
	if feature.ReboundFromRollingLow >= config.RollingLowRebound20Pct {
		score += 5
	}
	if feature.ReboundFromRollingLow >= config.RollingLowRebound30Pct {
		score += 10
	}
	if priceAboveMA(feature.Price, feature.SMA20W) || feature.CrossedAboveSMA20W {
		score += 10
	}
	if priceAboveMA(feature.Price, feature.SMA200D) || feature.CrossedAboveSMA200D {
		score += 15
	}
	if feature.SMA20WSlope > 0 {
		score += 10
	}
	if feature.HigherLow {
		score += 10
	}
	if feature.NewRollingLow {
		score -= 20
	}
	if feature.AllMajorMAsDownAndBelow {
		score -= 15
	}
	if (feature.BottomPreheatWindow || feature.BottomCoreWindow || feature.BottomLateWindow) && feature.AllMajorMAsDownAndBelow {
		score -= 15
	}
	if feature.NewRollingLow && feature.Return90D < 0 {
		score -= 20
	}
	if feature.BottomInvalidWindow && !feature.TrendConstructive {
		score -= 10
	}
	return quant.ClipFloat64(score, 0, 100)
}

func adaptiveTopConfirmationScore(feature adaptiveFeatures, config Config, failedRebound bool) float64 {
	score := 0.0
	if feature.TopCoreWindow {
		score += 15
	}
	if feature.DrawdownFromATH >= config.CandidateTopDrawdownPct {
		score += 10
	}
	if feature.DrawdownFromATH >= config.TopShakeoutDrawdownPct {
		score += 10
	}
	if feature.CrossedBelowSMA20W || priceBelowMA(feature.Price, feature.SMA20W) {
		score += 10
	}
	if feature.CrossedBelowSMA50W || priceBelowMA(feature.Price, feature.SMA50W) {
		score += 15
	}
	if failedRebound {
		score += 15
	}
	if feature.LowerHigh {
		score += 10
	}
	if feature.Return90D < 0 {
		score += 10
	}
	if feature.RapidDropFromATH {
		score += 10
	}
	if feature.CrossedAboveSMA20W {
		score -= 10
	}
	if feature.CrossedAboveSMA50W {
		score -= 15
	}
	if feature.NewATH {
		score -= 25
	}
	if feature.ReboundFromRollingLow >= config.RollingLowRebound30Pct && feature.TrendConstructive {
		score -= 10
	}
	return quant.ClipFloat64(score, 0, 100)
}

func adaptiveBottomConfirmationScore(feature adaptiveFeatures, config Config) float64 {
	score := 0.0
	if feature.BottomCoreWindow {
		score += 20
	}
	if inRange(feature.DaysSinceATH, config.BottomCoreStartDaysSinceATH, config.BottomCoreEndDaysSinceATH) {
		score += 15
	}
	if feature.PreHalvingBottomCore {
		score += 10
	}
	if feature.DrawdownFromATH >= config.DeepDrawdown50Pct {
		score += 10
	}
	if feature.DrawdownFromATH >= config.DeepDrawdown60Pct {
		score += 10
	}
	if feature.DrawdownFromATH >= config.DeepDrawdown70Pct {
		score += 10
	}
	if feature.ReboundFromRollingLow >= config.RollingLowRebound30Pct {
		score += 10
	}
	if priceAboveMA(feature.Price, feature.SMA20W) || feature.CrossedAboveSMA20W {
		score += 10
	}
	if priceAboveMA(feature.Price, feature.SMA200D) || feature.CrossedAboveSMA200D {
		score += 15
	}
	if feature.HigherLow {
		score += 10
	}
	if feature.SMA20WSlope > 0 {
		score += 10
	}
	if feature.NewRollingLow {
		score -= 20
	}
	if feature.PriceBelowAllMajorMAs {
		score -= 15
	}
	if feature.BottomInvalidWindow && !feature.TrendConstructive {
		score -= 10
	}
	return quant.ClipFloat64(score, 0, 100)
}

func adaptiveTopConfirmationSignals(feature adaptiveFeatures, config Config, failedRebound bool) int {
	count := 0
	for _, ok := range []bool{
		feature.DrawdownFromATH >= config.ConfirmTopDrawdownPct,
		feature.CrossedBelowSMA20W || priceBelowMA(feature.Price, feature.SMA20W),
		feature.CrossedBelowSMA50W || feature.CrossedBelowSMA200D || priceBelowMA(feature.Price, feature.SMA50W) || priceBelowMA(feature.Price, feature.SMA200D),
		failedRebound,
		feature.LowerHigh,
		feature.Return90D < 0,
		feature.TopInvalidWindow && !feature.NewATH,
		feature.Price < feature.RollingLow && feature.RollingLow > 0,
		feature.SMA20WSlope < 0,
		feature.SMA50WSlope < 0,
	} {
		if ok {
			count++
		}
	}
	return count
}

func isFailedTopRebound(feature adaptiveFeatures, config Config, state *RuntimeState) bool {
	if !state.CandidateTop || state.TopAnchorATH <= 0 || state.TopDrawdownLow <= 0 {
		return false
	}
	retrace := state.TopDrawdownLow + (state.TopAnchorATH-state.TopDrawdownLow)*config.FailedReboundRetracementPct
	return feature.Price < retrace && (feature.LowerHigh || feature.Return90D < 0 || feature.LongTermTrendBroken)
}

func shouldResetTopOnNewATH(feature adaptiveFeatures, state *RuntimeState) bool {
	return feature.NewATH && (state.CandidateTop || state.ConfirmedTop ||
		state.TopState == TopStateCandidateTop || state.TopState == TopStateTopShakeout)
}

func shouldReclaimTop(feature adaptiveFeatures, config Config, state *RuntimeState) bool {
	if !state.CandidateTop || state.ConfirmedTop {
		return false
	}
	if config.ReclaimRequiredHoldBars > 0 && state.CandidateTopTimeMS > 0 {
		heldBars := int((featureTimestampMS(feature, state) - state.CandidateTopTimeMS) / dayMillis)
		if heldBars < config.ReclaimRequiredHoldBars {
			return false
		}
	}
	if state.TopDrawdownLow <= 0 || state.TopAnchorATH <= 0 {
		return feature.CrossedAboveSMA20W || feature.CrossedAboveSMA50W
	}
	retrace := state.TopDrawdownLow + (state.TopAnchorATH-state.TopDrawdownLow)*config.FailedReboundRetracementPct
	return feature.CrossedAboveSMA20W || feature.CrossedAboveSMA50W || feature.Price >= retrace
}

func featureTimestampMS(_ adaptiveFeatures, state *RuntimeState) int64 {
	if state.LastProcessedBarMS > 0 {
		return state.LastProcessedBarMS + dayMillis
	}
	return state.CandidateTopTimeMS
}

func adaptiveStateChanged(prevTop, prevBottom, nextTop, nextBottom string) bool {
	if prevTop == "" && prevBottom == "" {
		return false
	}
	return prevTop != nextTop || prevBottom != nextBottom
}

func applyAdaptiveTradeCooldown(targetWeight, currentWeight float64, config Config, state *RuntimeState, nowMS int64, stateChanged bool) (float64, bool, string) {
	direction := tradeDirectionFromDelta(targetWeight - currentWeight)
	if direction == "" {
		return targetWeight, false, ""
	}
	if stateChanged && config.StateChangeCooldownBars > 0 && state.LastStateChangeBarMS > 0 {
		barsSinceChange := int((nowMS - state.LastStateChangeBarMS) / dayMillis)
		if barsSinceChange < config.StateChangeCooldownBars {
			return currentWeight, true, "state_change_cooldown"
		}
	}
	if config.SameDirectionTradeCooldownBars > 0 && state.LastTradeBarMS > 0 && state.LastTradeDirection == direction {
		barsSinceTrade := int((nowMS - state.LastTradeBarMS) / dayMillis)
		if barsSinceTrade < config.SameDirectionTradeCooldownBars {
			return currentWeight, true, "same_direction_trade_cooldown"
		}
	}
	if direction == "buy" && state.LastTradeBarMS > 0 {
		barsSinceTrade := int((nowMS - state.LastTradeBarMS) / dayMillis)
		switch {
		case state.BottomState == BottomStateBottomWatch && config.BottomWatchRebalanceCooldown > 0 && barsSinceTrade < config.BottomWatchRebalanceCooldown:
			return currentWeight, true, "bottom_watch_rebalance_cooldown"
		case state.BottomState == BottomStateBottomReclaim && config.BottomReclaimRebalanceCooldown > 0 && barsSinceTrade < config.BottomReclaimRebalanceCooldown:
			return currentWeight, true, "bottom_reclaim_rebalance_cooldown"
		}
	}
	return targetWeight, false, ""
}

func applyAdaptiveMonthlyLimits(targetWeight, currentWeight float64, config Config, state *RuntimeState, nowMS int64) (float64, bool, string) {
	delta := math.Abs(targetWeight - currentWeight)
	if delta <= 1e-12 {
		ensureAdaptiveTradeMonth(state, nowMS)
		return targetWeight, false, ""
	}
	ensureAdaptiveTradeMonth(state, nowMS)
	if config.MaxTradesPerMonth > 0 && state.TradeCountThisMonth >= config.MaxTradesPerMonth {
		return currentWeight, true, "max_trades_per_month"
	}
	if config.MaxTurnoverPerMonth > 0 && state.TurnoverThisMonth+delta > config.MaxTurnoverPerMonth {
		return currentWeight, true, "max_turnover_per_month"
	}
	return targetWeight, false, ""
}

func recordAdaptiveMonthlyTrade(state *RuntimeState, nowMS int64, actualOrderUSD float64, totalEquity float64) {
	if state == nil || actualOrderUSD == 0 || totalEquity <= 0 {
		return
	}
	ensureAdaptiveTradeMonth(state, nowMS)
	state.TradeCountThisMonth++
	state.TurnoverThisMonth += math.Abs(actualOrderUSD) / totalEquity
}

func ensureAdaptiveTradeMonth(state *RuntimeState, nowMS int64) {
	if state == nil || nowMS <= 0 {
		return
	}
	key := time.UnixMilli(nowMS).UTC().Format("2006-01")
	if state.TradeMonthKey != key {
		state.TradeMonthKey = key
		state.TradeCountThisMonth = 0
		state.TurnoverThisMonth = 0
	}
}

func tradeDirectionFromDelta(delta float64) string {
	switch {
	case delta > 1e-12:
		return "buy"
	case delta < -1e-12:
		return "sell"
	default:
		return ""
	}
}

func tradeDirectionFromOrders(orders []quant.TradeIntent) string {
	for _, order := range orders {
		switch order.Action {
		case "BUY":
			return "buy"
		case "SELL":
			return "sell"
		}
	}
	return ""
}

func stagedSellTarget(currentWeight, sellPct, capPosition, floorPosition float64) float64 {
	target := currentWeight
	if currentWeight > floorPosition {
		target = math.Max(currentWeight-sellPct, floorPosition)
	}
	target = math.Min(target, capPosition)
	if target > currentWeight {
		target = currentWeight
	}
	return target
}

func stagedBuyTarget(currentWeight, buyPct, capPosition float64) float64 {
	target := currentWeight + buyPct
	if target > capPosition {
		target = capPosition
	}
	if target < currentWeight {
		return currentWeight
	}
	return target
}

func holdAdaptiveTarget(config Config) float64 {
	return quant.ClipFloat64(config.HoldWeight, config.CorePosition, config.BullAdvanceMaxPosition)
}

func finalizeAdaptiveTarget(target float64, positionCap float64, config Config, state *RuntimeState, currentWeight float64) float64 {
	if positionCap <= 0 {
		positionCap = config.MaxWeightCap
	}
	maxPosition := math.Min(positionCap, config.MaxWeightCap)
	if config.MinCash > 0 {
		maxPosition = math.Min(maxPosition, 1-config.MinCash)
	}
	target = quant.ClipFloat64(target, 0, maxPosition)
	if !state.ConfirmedTop && (state.TopState == TopStateCandidateTop || state.TopState == TopStateTopShakeout || state.TopState == TopStateTopWatch) && currentWeight >= config.RunnerPositionMinBeforeTop {
		target = math.Max(target, config.RunnerPositionMinBeforeTop)
	}
	if state.BottomState != BottomStateFailedBottom && target > 0 && currentWeight >= config.CorePosition {
		target = math.Max(target, math.Min(config.CorePosition, maxPosition))
	}
	return quant.ClipFloat64(target, 0, maxPosition)
}

func requiredAdaptiveBars(config Config) int {
	return maxPeriod(requiredBars(config), config.SMA50W, config.SMA200D, config.RollingLowLookbackN, 180, config.PivotConfirmBars*2+3) + 2
}

func cycleDistances(nowMS int64, config Config) (int, int) {
	latest := int64(0)
	for _, halvingMS := range config.HalvingDatesMS {
		if halvingMS <= nowMS && halvingMS > latest {
			latest = halvingMS
		}
	}
	if latest == 0 {
		return 0, config.AverageHalvingCycleDays
	}
	daysSince := int((nowMS - latest) / dayMillis)
	nextEstimated := latest + int64(config.AverageHalvingCycleDays)*dayMillis
	daysToNext := int((nextEstimated - nowMS) / dayMillis)
	if daysToNext < 0 {
		daysToNext = 0
	}
	return daysSince, daysToNext
}

func inRange(value, start, end int) bool {
	return value >= start && value <= end
}

func priceBelowMA(price float64, ma float64) bool {
	return price > 0 && ma > 0 && price < ma
}

func priceAboveMA(price float64, ma float64) bool {
	return price > 0 && ma > 0 && price > ma
}

func hasCompleteOHLC(priceBars []quant.PriceBar, expectedLen int) bool {
	if len(priceBars) != expectedLen || expectedLen == 0 {
		return false
	}
	hasRange := false
	for _, bar := range priceBars {
		if bar.Open <= 0 || bar.High <= 0 || bar.Low <= 0 || bar.Close <= 0 {
			return false
		}
		if bar.High < math.Max(bar.Open, bar.Close) || bar.Low > math.Min(bar.Open, bar.Close) {
			return false
		}
		if bar.Open != bar.Close || bar.High != bar.Close || bar.Low != bar.Close {
			hasRange = true
		}
	}
	return hasRange
}

func highSeries(priceBars []quant.PriceBar) []float64 {
	out := make([]float64, len(priceBars))
	for i, bar := range priceBars {
		out[i] = bar.High
	}
	return out
}

func lowSeries(priceBars []quant.PriceBar) []float64 {
	out := make([]float64, len(priceBars))
	for i, bar := range priceBars {
		out[i] = bar.Low
	}
	return out
}
