package cyclepivot

import (
	"math"
	"strings"

	"quantsaas/internal/quant"
)

func Step(input quant.StrategyInput, params Params) quant.StrategyOutput {
	config := ClampConfig(params.Config)
	runtimeState := DecodeRuntimeState(input.RuntimeState)
	if config.Mode == ModeAdaptive {
		return stepAdaptive(input, params, config, runtimeState)
	}
	return stepLegacy(input, params, config, runtimeState)
}

func stepLegacy(input quant.StrategyInput, params Params, config Config, runtimeState RuntimeState) quant.StrategyOutput {
	if len(input.Closes) < requiredBars(config) || len(input.Timestamps) == 0 || len(input.Closes) != len(input.Timestamps) {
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
	bottomLow := lowestPrevious(input.Closes, config.BottomLookbackN)
	bottomReversalChannel := highestPrevious(input.Closes, config.BottomReversalN)
	topExitChannel := lowestPrevious(input.Closes, config.TopExitN)
	floatBreakoutChannel := highestPrevious(input.Closes, config.FloatBreakoutN)
	sigma := math.Max(stdDevLogReturns(input.Closes, config.VolN), config.SigmaFloor)
	bottomDiscountZ := safeLogRatio(price, quant.EMA(input.Closes, config.SlowEMAN)) / math.Max(sigma, 1e-9)
	bottomReversalZ := safeLogRatio(price, bottomReversalChannel) / math.Max(sigma, 1e-9)
	topExitLog := safeLogRatio(price, topExitChannel)
	floatBreakoutZ := safeLogRatio(price, floatBreakoutChannel) / math.Max(sigma, 1e-9)

	fastEMA := quant.EMA(input.Closes, config.FastEMAN)
	prevFastEMA := quant.EMA(input.Closes[:len(input.Closes)-1], config.FastEMAN)
	slowEMA := quant.EMA(input.Closes, config.SlowEMAN)
	prevSlowEMA := quant.EMA(input.Closes[:len(input.Closes)-1], config.SlowEMAN)
	fastSlope := safeLogRatio(fastEMA, prevFastEMA)
	slowSlope := safeLogRatio(slowEMA, prevSlowEMA)
	priceToFastZ := safeLogRatio(price, fastEMA) / math.Max(sigma, 1e-9)

	cycleDay := positiveModulo(int((nowMS-config.CycleAnchorBottomMS)/86_400_000), config.CycleLengthDays)
	topScore := cycleScore(cycleDay, config.TopCenterDay, config.TopBandDays, config.CycleLengthDays)
	bottomScore := cycleScore(cycleDay, config.BottomCenterDay, config.BottomBandDays, config.CycleLengthDays)
	cyclePhase := classifyCyclePhase(cycleDay, topScore, bottomScore, config)

	if runtimeState.BottomCooldownRemaining > 0 {
		runtimeState.BottomCooldownRemaining--
	}
	if runtimeState.TopCooldownRemaining > 0 {
		runtimeState.TopCooldownRemaining--
	}
	if input.Portfolio.FloatBTC <= 0 || currentWeight <= 0 {
		runtimeState.PositionState = PositionFlat
		runtimeState.HighestClose = 0
		runtimeState.BottomEntryPrice = 0
	}
	if runtimeState.PositionState != PositionFlat && runtimeState.PositionState != PositionTopEscaped {
		runtimeState.HighestClose = math.Max(runtimeState.HighestClose, price)
	} else if runtimeState.HighestClose <= 0 {
		runtimeState.HighestClose = price
	}

	drawdownFromHigh := 0.0
	if runtimeState.HighestClose > 0 {
		drawdownFromHigh = 1 - price/runtimeState.HighestClose
	}

	strongTrend := fastEMA > slowEMA && slowSlope > 0
	earlyRecovery := price > fastEMA && fastSlope > 0
	floatStrength := strongTrend && floatBreakoutZ > config.FloatBreakoutZ
	floatWeakness := (priceToFastZ < -config.FloatWeaknessZ) || (price < fastEMA && fastSlope < 0)
	bottomProbeSignal := cyclePhase == CycleBottomHunt &&
		runtimeState.BottomCooldownRemaining == 0 &&
		(bottomDiscountZ <= -config.BottomDiscountZ || bottomReversalZ > config.BottomReversalZ) &&
		topScore < config.TopScoreThreshold
	bottomConfirmSignal := cyclePhase == CycleBottomHunt &&
		runtimeState.BottomCooldownRemaining == 0 &&
		bottomReversalZ > config.BottomReversalZ &&
		earlyRecovery
	bottomFailure := isBottomPosition(runtimeState.PositionState) &&
		runtimeState.BottomEntryPrice > 0 &&
		(safeLogRatio(price, runtimeState.BottomEntryPrice) <= math.Log1p(-config.BottomFailPct) ||
			(safeLogRatio(price, bottomLow) < 0 && fastSlope < 0))
	topEscapeSignal := cyclePhase == CycleTopEscape &&
		runtimeState.TopCooldownRemaining == 0 &&
		(drawdownFromHigh >= config.TopDrawdownPct || (price < fastEMA && fastSlope < 0) || topExitLog < 0)
	topEscapeFailed := runtimeState.PositionState == PositionTopEscaped &&
		runtimeState.TopEscapePrice > 0 &&
		safeLogRatio(price, runtimeState.TopEscapePrice) >= math.Log1p(config.TopReentryPct) &&
		(earlyRecovery || floatBreakoutZ > config.FloatBreakoutZ)
	postBottomReentry := runtimeState.PositionState == PositionTopEscaped &&
		cyclePhase == CycleExpansionHold &&
		price > fastEMA &&
		fastSlope > 0 &&
		slowSlope >= 0

	targetWeight := 0.0
	reason := "cyclepivot_hold"

	switch {
	case bottomFailure:
		targetWeight = config.BottomRetryWeight
		runtimeState.PositionState = PositionFlat
		runtimeState.BottomEntryPrice = 0
		runtimeState.BottomCooldownRemaining = config.BottomCooldownBars
		runtimeState.BottomConfirmCount = 0
		runtimeState.BottomRetryCount++
		reason = "cyclepivot_bottom_failed_retry"
	case topEscapeFailed:
		targetWeight = config.TopReentryWeight
		runtimeState.PositionState = PositionCoreLong
		runtimeState.TopEscapePrice = 0
		runtimeState.TopCooldownRemaining = config.TopCooldownBars
		runtimeState.TopConfirmCount = 0
		runtimeState.TopRetryCount++
		runtimeState.HighestClose = price
		reason = "cyclepivot_escape_failed_reenter"
	case postBottomReentry:
		targetWeight = holdTarget(config, floatStrength, false)
		runtimeState.PositionState = PositionCoreLong
		runtimeState.TopEscapePrice = 0
		runtimeState.HighestClose = price
		reason = "cyclepivot_post_bottom_reenter"
	default:
		targetWeight, reason = targetForPhase(cyclePhase, price, config, &runtimeState, bottomProbeSignal, bottomConfirmSignal, topEscapeSignal, floatStrength, floatWeakness)
	}

	legacyTargetWeight := quant.ClipFloat64(targetWeight, 0, config.MaxWeightCap)
	legacyReason := reason
	targetWeight = legacyTargetWeight
	overlayApplied := config.Mode == ModeLegacyOverlay
	overlayFeaturesAvailable := false
	overlayPositionDelta := 0.0
	overlayPositionCap := 0.0
	overlayStateChanged := false
	cooldownApplied := false
	cooldownReason := ""
	monthlyLimitApplied := false
	monthlyLimitReason := ""
	preFilterTargetWeight := targetWeight
	sellBypassTriggered := false
	riskBypassTriggered := false
	riskBypassReasons := []string(nil)
	drawdownCapTriggered := false
	cooldownBlockedReduction := false
	minDeltaBlockedReduction := false
	lowTurnoverReductionBlocked := false
	orderConfig := config
	features := adaptiveFeatures{}
	decision := adaptiveDecision{
		TargetWeight: legacyTargetWeight,
		Reason:       legacyReason,
		PositionCap:  config.MaxWeightCap,
	}
	if overlayApplied {
		if len(input.Closes) >= requiredAdaptiveBars(config) {
			overlayFeaturesAvailable = true
			features = buildAdaptiveFeatures(input.Closes, input.Timestamps, input.PriceBars, nowMS, config)
			prevTopState := runtimeState.TopState
			prevBottomState := runtimeState.BottomState
			decision = evaluateAdaptiveCycle(features, config, &runtimeState, currentWeight, nowMS)
			overlayStateChanged = adaptiveStateChanged(prevTopState, prevBottomState, runtimeState.TopState, runtimeState.BottomState)
			runtimeState.LastRollingLow = features.RollingLow
		}
		targetWeight, reason, overlayPositionCap = applyLegacyOverlayTarget(legacyTargetWeight, currentWeight, config, runtimeState, decision, features)
		targetWeight = quant.ClipFloat64(targetWeight, 0, config.MaxWeightCap)
		preFilterTargetWeight = targetWeight
		drawdownCapTriggered = legacyDrawdownGuardTriggered(config, features, overlayFeaturesAvailable)
		bypass := legacyLowTurnoverBypass(config, currentWeight, targetWeight, features, runtimeState, decision, overlayFeaturesAvailable, drawdownCapTriggered)
		sellBypassTriggered = bypass.SellBypassTriggered
		riskBypassTriggered = bypass.RiskBypassTriggered
		riskBypassReasons = bypass.RiskReasons
		if bypass.BypassReductionFilters {
			orderConfig.MinRebalanceDelta = 0
		} else if legacyOverlayUsesLowTurnoverFilters(config.LegacyOverlayMode) {
			targetWeight, cooldownApplied, cooldownReason = applyAdaptiveTradeCooldown(targetWeight, currentWeight, config, &runtimeState, nowMS, overlayStateChanged)
			targetWeight, monthlyLimitApplied, monthlyLimitReason = applyAdaptiveMonthlyLimits(targetWeight, currentWeight, config, &runtimeState, nowMS)
		}
		overlayPositionDelta = targetWeight - legacyTargetWeight
	}
	orders, orderUSD, actualOrderUSD := buildOrders(input.Portfolio, price, totalEquity, currentWeight, targetWeight, orderConfig, params.SpawnPoint, reason)
	reductionWantedBeforeFilters := preFilterTargetWeight < currentWeight-1e-12
	if overlayApplied && reductionWantedBeforeFilters {
		cooldownBlockedReduction = cooldownApplied
		rebalanceBand := math.Max(orderConfig.RebalanceBand, orderConfig.MinRebalanceDelta)
		minDeltaBlockedReduction = !cooldownApplied && len(orders) == 0 && math.Abs(targetWeight-currentWeight) > 1e-12 && math.Abs(targetWeight-currentWeight) < rebalanceBand
		lowTurnoverReductionBlocked = cooldownBlockedReduction || minDeltaBlockedReduction
	}
	if overlayApplied && overlayStateChanged {
		runtimeState.LastStateChangeBarMS = nowMS
	}
	if overlayApplied && legacyOverlayUsesLowTurnoverFilters(config.LegacyOverlayMode) && len(orders) > 0 {
		runtimeState.LastTradeDirection = tradeDirectionFromOrders(orders)
		runtimeState.LastTradeBarMS = nowMS
		recordAdaptiveMonthlyTrade(&runtimeState, nowMS, actualOrderUSD, totalEquity)
	}
	runtimeState.LastProcessedBarMS = nowMS
	runtimeState.LastTargetWeight = targetWeight
	runtimeState.CyclePhase = cyclePhase
	runtimeState.DecisionCount++

	diagnostics := map[string]any{
		"mode":                    config.Mode,
		"total_equity":            totalEquity,
		"current_weight":          currentWeight,
		"target_weight":           targetWeight,
		"cycle_day":               cycleDay,
		"cycle_phase":             cyclePhase,
		"cycle_top_score":         topScore,
		"cycle_bottom_score":      bottomScore,
		"bottom_low":              bottomLow,
		"bottom_reversal_channel": bottomReversalChannel,
		"top_exit_channel":        topExitChannel,
		"float_breakout_channel":  floatBreakoutChannel,
		"sigma":                   sigma,
		"bottom_discount_z":       bottomDiscountZ,
		"bottom_reversal_z":       bottomReversalZ,
		"top_exit_log":            topExitLog,
		"float_breakout_z":        floatBreakoutZ,
		"fast_ema":                fastEMA,
		"slow_ema":                slowEMA,
		"fast_slope":              fastSlope,
		"slow_slope":              slowSlope,
		"price_to_fast_z":         priceToFastZ,
		"drawdown_from_high":      drawdownFromHigh,
		"bottom_probe_signal":     bottomProbeSignal,
		"bottom_confirm_signal":   bottomConfirmSignal,
		"bottom_failure":          bottomFailure,
		"top_escape_signal":       topEscapeSignal,
		"top_escape_failed":       topEscapeFailed,
		"post_bottom_reentry":     postBottomReentry,
		"float_strength":          floatStrength,
		"float_weakness":          floatWeakness,
		"bottom_retry_count":      runtimeState.BottomRetryCount,
		"top_retry_count":         runtimeState.TopRetryCount,
		"order_usd":               quant.RoundToUSDT(orderUSD),
		"actual_order_usd":        quant.RoundToUSDT(actualOrderUSD),
		"decision_count":          runtimeState.DecisionCount,
	}
	if overlayApplied {
		diagnostics["legacy_overlay_mode"] = config.LegacyOverlayMode
		diagnostics["legacy_overlay_base"] = ModeLegacy
		diagnostics["legacy_target_weight"] = legacyTargetWeight
		diagnostics["legacy_reason"] = legacyReason
		diagnostics["overlay_position_delta"] = overlayPositionDelta
		diagnostics["overlay_features_available"] = overlayFeaturesAvailable
		diagnostics["pre_filter_target_weight"] = preFilterTargetWeight
		diagnostics["target_position"] = targetWeight
		diagnostics["action"] = reason
		diagnostics["top_state"] = runtimeState.TopState
		diagnostics["bottom_state"] = runtimeState.BottomState
		diagnostics["top_time_score"] = decision.TopTimeScore
		diagnostics["bottom_time_score"] = decision.BottomTimeScore
		diagnostics["top_confirmation_score"] = decision.TopConfirmationScore
		diagnostics["bottom_confirmation_score"] = decision.BottomConfirmationScore
		diagnostics["top_confirmation_signals"] = decision.TopConfirmationSignals
		diagnostics["candidate_top"] = runtimeState.CandidateTop
		diagnostics["confirmed_top"] = runtimeState.ConfirmedTop
		diagnostics["new_ath_reset"] = decision.NewATHReset
		diagnostics["reclaim_triggered"] = decision.ReclaimTriggered
		diagnostics["failed_rebound"] = decision.FailedRebound
		diagnostics["position_cap"] = overlayPositionCap
		diagnostics["current_ath"] = features.CurrentATH
		diagnostics["previous_ath"] = features.PreviousATH
		diagnostics["drawdown_from_current_ath"] = features.DrawdownFromATH
		diagnostics["rolling_low"] = features.RollingLow
		diagnostics["rebound_from_rolling_low"] = features.ReboundFromRollingLow
		diagnostics["days_since_ath"] = features.DaysSinceATH
		diagnostics["days_since_halving"] = features.DaysSinceHalving
		diagnostics["estimated_days_to_halving"] = features.EstimatedDaysToHalving
		diagnostics["candidate_top_count"] = runtimeState.CandidateTopCount
		diagnostics["confirmed_top_count"] = runtimeState.ConfirmedTopCount
		diagnostics["new_ath_reset_count"] = runtimeState.NewATHResetCount
		diagnostics["reclaim_reentry_count"] = runtimeState.ReclaimReentryCount
		diagnostics["failed_bottom_count"] = runtimeState.FailedBottomCount
		diagnostics["confirmed_bottom_count"] = runtimeState.ConfirmedBottomCount
		diagnostics["bottom_watch_count"] = runtimeState.BottomWatchCount
		diagnostics["bottom_reclaim_count"] = runtimeState.BottomReclaimCount
		diagnostics["top_sold_weight"] = runtimeState.TopSoldWeight
		diagnostics["trade_cooldown_applied"] = cooldownApplied
		diagnostics["trade_cooldown_reason"] = cooldownReason
		diagnostics["monthly_limit_applied"] = monthlyLimitApplied
		diagnostics["monthly_limit_reason"] = monthlyLimitReason
		diagnostics["trade_count_this_month"] = runtimeState.TradeCountThisMonth
		diagnostics["turnover_this_month"] = runtimeState.TurnoverThisMonth
		diagnostics["sell_bypass_triggered"] = sellBypassTriggered
		diagnostics["risk_bypass_triggered"] = riskBypassTriggered
		diagnostics["risk_bypass_reasons"] = strings.Join(riskBypassReasons, ",")
		diagnostics["drawdown_cap_triggered"] = drawdownCapTriggered
		diagnostics["cooldown_blocked_reduction"] = cooldownBlockedReduction
		diagnostics["min_delta_blocked_reduction"] = minDeltaBlockedReduction
		diagnostics["low_turnover_reduction_blocked"] = lowTurnoverReductionBlocked
	}

	return quant.StrategyOutput{
		Orders:           orders,
		RuntimeStateNext: runtimeState.ToMap(),
		Diagnostics:      diagnostics,
	}
}

type legacyLowTurnoverBypassDecision struct {
	BypassReductionFilters bool
	SellBypassTriggered    bool
	RiskBypassTriggered    bool
	RiskReasons            []string
}

func applyLegacyOverlayTarget(legacyTarget, currentWeight float64, config Config, state RuntimeState, decision adaptiveDecision, features adaptiveFeatures) (float64, string, float64) {
	switch config.LegacyOverlayMode {
	case LegacyOverlayConfirmedRisk:
		switch state.TopState {
		case TopStateConfirmedDistributionTop:
			return math.Min(legacyTarget, 0.35), "cyclepivot_legacy_overlay_confirmed_distribution_top", 0.35
		case TopStateConfirmedBear:
			return math.Min(legacyTarget, 0.25), "cyclepivot_legacy_overlay_confirmed_bear", 0.25
		}
		if state.BottomState == BottomStateFailedBottom {
			return capLegacyAddOnly(legacyTarget, currentWeight, 0.35), "cyclepivot_legacy_overlay_failed_bottom_add_cap", 0.35
		}
		return legacyTarget, "cyclepivot_legacy_overlay_confirmed_risk_hold", config.MaxWeightCap
	case LegacyOverlaySoftTop:
		delta := 0.0
		switch state.TopState {
		case TopStateCandidateTop:
			delta = -0.05
		case TopStateTopShakeout:
			delta = -0.10
		case TopStateConfirmedDistributionTop:
			delta = -0.20
		case TopStateConfirmedBear:
			delta = -0.30
		}
		if decision.NewATHReset {
			delta = 0
		}
		floor := math.Min(config.CorePosition, legacyTarget)
		return quant.ClipFloat64(legacyTarget+delta, floor, legacyTarget), "cyclepivot_legacy_overlay_soft_top", legacyTarget
	case LegacyOverlayBottomThrottle:
		switch state.BottomState {
		case BottomStateBearDecline:
			return capLegacyAddOnly(legacyTarget, currentWeight, 0.30), "cyclepivot_legacy_overlay_bear_decline_add_cap", 0.30
		case BottomStateBottomWatch:
			return capLegacyAddOnly(legacyTarget, currentWeight, 0.35), "cyclepivot_legacy_overlay_bottom_watch_add_cap", 0.35
		case BottomStateFailedBottom:
			return capLegacyAddOnly(legacyTarget, currentWeight, 0.25), "cyclepivot_legacy_overlay_failed_bottom_add_cap", 0.25
		default:
			return legacyTarget, "cyclepivot_legacy_overlay_bottom_throttle_hold", config.MaxWeightCap
		}
	case LegacyOverlayLowTurnover:
		return legacyTarget, "cyclepivot_legacy_overlay_low_turnover", config.MaxWeightCap
	case LegacyOverlayLowTurnoverSellBypass:
		return legacyTarget, "cyclepivot_legacy_low_turnover_sell_bypass", config.MaxWeightCap
	case LegacyOverlayLowTurnoverRiskBypass:
		return legacyTarget, "cyclepivot_legacy_low_turnover_risk_bypass", config.MaxWeightCap
	case LegacyOverlayLowTurnoverDrawdownGuard:
		if capWeight, ok := legacyDrawdownGuardCap(features.DrawdownFromATH, config); ok {
			return math.Min(legacyTarget, capWeight), "cyclepivot_legacy_low_turnover_drawdown_guard", capWeight
		}
		return legacyTarget, "cyclepivot_legacy_low_turnover_drawdown_guard_hold", config.MaxWeightCap
	case LegacyOverlayLowTurnoverHybrid:
		return legacyTarget, "cyclepivot_legacy_low_turnover_hybrid", config.MaxWeightCap
	default:
		return legacyTarget, "cyclepivot_legacy_overlay_hold", config.MaxWeightCap
	}
}

func legacyOverlayUsesLowTurnoverFilters(mode string) bool {
	switch mode {
	case LegacyOverlayLowTurnover,
		LegacyOverlayLowTurnoverSellBypass,
		LegacyOverlayLowTurnoverRiskBypass,
		LegacyOverlayLowTurnoverDrawdownGuard,
		LegacyOverlayLowTurnoverHybrid:
		return true
	default:
		return false
	}
}

func legacyLowTurnoverBypass(config Config, currentWeight, targetWeight float64, features adaptiveFeatures, state RuntimeState, decision adaptiveDecision, featuresAvailable bool, drawdownCapTriggered bool) legacyLowTurnoverBypassDecision {
	if !legacyOverlayUsesLowTurnoverFilters(config.LegacyOverlayMode) || targetWeight >= currentWeight-1e-12 {
		return legacyLowTurnoverBypassDecision{}
	}
	out := legacyLowTurnoverBypassDecision{}
	switch config.LegacyOverlayMode {
	case LegacyOverlayLowTurnoverSellBypass, LegacyOverlayLowTurnoverHybrid:
		out.SellBypassTriggered = true
	}
	switch config.LegacyOverlayMode {
	case LegacyOverlayLowTurnoverRiskBypass, LegacyOverlayLowTurnoverHybrid:
		if featuresAvailable {
			out.RiskReasons = legacyRiskBypassReasons(features, state, decision)
			out.RiskBypassTriggered = len(out.RiskReasons) > 0
		}
	}
	if config.LegacyOverlayMode == LegacyOverlayLowTurnoverDrawdownGuard && drawdownCapTriggered {
		out.RiskBypassTriggered = true
		out.RiskReasons = append(out.RiskReasons, "drawdown_guard")
	}
	out.BypassReductionFilters = out.SellBypassTriggered || out.RiskBypassTriggered
	return out
}

func legacyRiskBypassReasons(features adaptiveFeatures, state RuntimeState, decision adaptiveDecision) []string {
	reasons := []string{}
	if decision.TopConfirmationScore >= 70 {
		reasons = append(reasons, "top_confirmation_score")
	}
	if state.TopState == TopStateConfirmedDistributionTop {
		reasons = append(reasons, TopStateConfirmedDistributionTop)
	}
	if state.TopState == TopStateConfirmedBear {
		reasons = append(reasons, TopStateConfirmedBear)
	}
	if features.SMA20W > 0 && features.Price < features.SMA20W {
		reasons = append(reasons, "close_below_20w")
	}
	if features.SMA50W > 0 && features.Price < features.SMA50W {
		reasons = append(reasons, "close_below_50w")
	}
	if features.SMA200D > 0 && features.Price < features.SMA200D {
		reasons = append(reasons, "close_below_200d")
	}
	if features.DrawdownFromATH >= 0.30 {
		reasons = append(reasons, "drawdown_from_ath")
	}
	if features.Return90D < 0 {
		reasons = append(reasons, "momentum_90d_negative")
	}
	return reasons
}

func legacyDrawdownGuardTriggered(config Config, features adaptiveFeatures, featuresAvailable bool) bool {
	if config.LegacyOverlayMode != LegacyOverlayLowTurnoverDrawdownGuard || !featuresAvailable {
		return false
	}
	_, ok := legacyDrawdownGuardCap(features.DrawdownFromATH, config)
	return ok
}

func legacyDrawdownGuardCap(drawdownFromATH float64, config Config) (float64, bool) {
	capWeight := 0.0
	switch {
	case drawdownFromATH >= 0.50:
		capWeight = 0.25
	case drawdownFromATH >= 0.40:
		capWeight = 0.35
	case drawdownFromATH >= 0.30:
		capWeight = 0.50
	default:
		return 0, false
	}
	return math.Max(capWeight, config.CorePosition), true
}

func capLegacyAddOnly(legacyTarget, currentWeight, capWeight float64) float64 {
	if legacyTarget <= currentWeight {
		return legacyTarget
	}
	capped := math.Min(legacyTarget, capWeight)
	if capped < currentWeight {
		return currentWeight
	}
	return capped
}

func classifyCyclePhase(day int, topScore float64, bottomScore float64, config Config) string {
	if bottomScore >= config.BottomScoreThreshold {
		return CycleBottomHunt
	}
	if topScore >= config.TopScoreThreshold {
		return CycleTopEscape
	}
	if inForwardArc(day, config.TopCenterDay, config.BottomCenterDay, config.CycleLengthDays) {
		return CyclePostTopDefense
	}
	return CycleExpansionHold
}

func targetForPhase(
	cyclePhase string,
	price float64,
	config Config,
	state *RuntimeState,
	bottomProbeSignal bool,
	bottomConfirmSignal bool,
	topEscapeSignal bool,
	floatStrength bool,
	floatWeakness bool,
) (float64, string) {
	switch cyclePhase {
	case CycleBottomHunt:
		state.TopEscapePrice = 0
		state.TopConfirmCount = 0
		if bottomConfirmSignal {
			state.BottomConfirmCount++
			if state.BottomConfirmCount >= config.ConfirmBars {
				state.PositionState = PositionBottomConfirmed
				if state.BottomEntryPrice <= 0 {
					state.BottomEntryPrice = price
				}
				state.HighestClose = math.Max(state.HighestClose, price)
				return config.BottomConfirmWeight, "cyclepivot_bottom_confirmed"
			}
		} else if bottomProbeSignal {
			state.BottomConfirmCount++
			if state.BottomConfirmCount >= config.ConfirmBars {
				state.PositionState = PositionBottomProbe
				if state.BottomEntryPrice <= 0 {
					state.BottomEntryPrice = price
				}
				state.HighestClose = math.Max(state.HighestClose, price)
				return config.BottomProbeWeight, "cyclepivot_bottom_probe"
			}
		} else {
			state.BottomConfirmCount = 0
		}
		if state.PositionState == PositionBottomConfirmed {
			return config.BottomConfirmWeight, "cyclepivot_bottom_hold_confirmed"
		}
		if state.PositionState == PositionBottomProbe {
			return config.BottomProbeWeight, "cyclepivot_bottom_hold_probe"
		}
		return config.BottomRetryWeight, "cyclepivot_bottom_wait"
	case CycleTopEscape:
		state.BottomEntryPrice = 0
		state.BottomConfirmCount = 0
		if topEscapeSignal {
			state.TopConfirmCount++
			if state.TopConfirmCount >= config.ConfirmBars {
				state.PositionState = PositionTopEscaped
				state.TopEscapePrice = price
				return config.TopEscapeWeight, "cyclepivot_top_escape"
			}
		} else {
			state.TopConfirmCount = 0
		}
		if state.PositionState == PositionTopEscaped {
			return config.TopEscapeWeight, "cyclepivot_top_defensive"
		}
		return holdTarget(config, false, floatWeakness), "cyclepivot_top_watch"
	case CyclePostTopDefense:
		state.BottomEntryPrice = 0
		state.BottomConfirmCount = 0
		if state.PositionState == PositionTopEscaped {
			return config.TopEscapeWeight, "cyclepivot_post_top_defensive"
		}
		return holdTarget(config, false, true), "cyclepivot_post_top_soft_defense"
	default:
		state.BottomConfirmCount = 0
		state.TopConfirmCount = 0
		if state.PositionState != PositionTopEscaped {
			state.PositionState = PositionCoreLong
			state.BottomEntryPrice = 0
		}
		if state.PositionState == PositionTopEscaped {
			return config.TopEscapeWeight, "cyclepivot_wait_after_escape"
		}
		return holdTarget(config, floatStrength, floatWeakness), "cyclepivot_expansion_hold"
	}
}

func holdTarget(config Config, floatStrength bool, floatWeakness bool) float64 {
	target := config.HoldWeight
	if floatStrength {
		target += config.FloatOverlayWeight
	}
	if floatWeakness {
		target -= config.FloatOverlayWeight
	}
	return quant.ClipFloat64(target, 0, config.MaxWeightCap)
}

func isBottomPosition(position string) bool {
	return position == PositionBottomProbe || position == PositionBottomConfirmed
}

func buildOrders(
	portfolio quant.PortfolioSnapshot,
	price float64,
	totalEquity float64,
	currentWeight float64,
	targetWeight float64,
	config Config,
	spawn quant.SpawnPoint,
	reason string,
) ([]quant.TradeIntent, float64, float64) {
	minOrder := spawn.Risk.MinOrderUSDT
	if minOrder <= 0 {
		minOrder = quant.DefaultMinOrderUSDT
	}
	deltaWeight := targetWeight - currentWeight
	orderUSD := deltaWeight * totalEquity
	actualOrderUSD := 0.0
	rebalanceBand := math.Max(config.RebalanceBand, config.MinRebalanceDelta)
	if math.Abs(deltaWeight) < rebalanceBand {
		return nil, orderUSD, actualOrderUSD
	}
	orders := make([]quant.TradeIntent, 0, 1)
	switch {
	case orderUSD > 0:
		stepOrderUSD := math.Min(orderUSD, config.MaxWeightStep*totalEquity)
		buyUSDT := math.Min(stepOrderUSD, portfolio.USDTBalance)
		buyUSDT = quant.RoundToUSDT(buyUSDT)
		if buyUSDT >= minOrder {
			actualOrderUSD = buyUSDT
			orders = append(orders, quant.TradeIntent{
				Engine:     "MICRO",
				Action:     "BUY",
				LotType:    quant.SpotLotTypeFloating,
				AmountUSDT: buyUSDT,
				Reason:     reason,
			})
		}
	case orderUSD < 0:
		stepOrderUSD := math.Max(orderUSD, -config.MaxWeightStep*totalEquity)
		desiredSellBTC := math.Abs(stepOrderUSD) / price
		sellQty := math.Min(desiredSellBTC, portfolio.FloatBTC)
		sellQty = roundToAsset(sellQty)
		if sellQty > 0 && sellQty*price >= minOrder {
			actualOrderUSD = -(sellQty * price)
			orders = append(orders, quant.TradeIntent{
				Engine:   "MICRO",
				Action:   "SELL",
				LotType:  quant.SpotLotTypeFloating,
				QtyAsset: sellQty,
				Reason:   reason,
			})
		}
	}
	return orders, orderUSD, actualOrderUSD
}

func requiredBars(config Config) int {
	return maxPeriod(config.BottomLookbackN, config.BottomReversalN, config.TopExitN, config.FloatBreakoutN, config.VolN, config.SlowEMAN) + 2
}
