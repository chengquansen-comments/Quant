package cyclepivotflexv2

import (
	"math"

	"quantsaas/internal/quant"
)

func Step(input quant.StrategyInput, params Params) quant.StrategyOutput {
	config := ClampConfig(params.Config)
	runtimeState := DecodeRuntimeState(input.RuntimeState)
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
	topRisk := cycleScore(cycleDay, config.TopCenterDay, config.TopRiskBandDays, config.CycleLengthDays)
	topMissionScore := cycleScore(cycleDay, config.TopCenterDay, config.TopEscapeBandDays, config.CycleLengthDays)
	bottomScore := cycleScore(cycleDay, config.BottomCenterDay, config.BottomBandDays, config.CycleLengthDays)
	cyclePhase := classifyCyclePhase(cycleDay, topMissionScore, bottomScore, config)

	if runtimeState.BottomCooldownRemaining > 0 {
		runtimeState.BottomCooldownRemaining--
	}
	if runtimeState.TopCooldownRemaining > 0 {
		runtimeState.TopCooldownRemaining--
	}
	if currentWeight <= 0 || input.Portfolio.FloatBTC <= 0 {
		runtimeState.PositionState = PositionFlat
		runtimeState.HighestClose = 0
		runtimeState.BottomEntryPrice = 0
	} else if runtimeState.PositionState == PositionFlat {
		runtimeState.PositionState = PositionCoreLong
	}
	if runtimeState.PositionState != PositionTopEscaped {
		runtimeState.HighestClose = math.Max(runtimeState.HighestClose, price)
	} else if runtimeState.HighestClose <= 0 {
		runtimeState.HighestClose = price
	}

	drawdownFromHigh := 0.0
	if runtimeState.HighestClose > 0 {
		drawdownFromHigh = 1 - price/runtimeState.HighestClose
	}
	drawdownRisk := quant.ClipFloat64(
		(drawdownFromHigh-config.DangerSoftDrawdownPct)/math.Max(config.DangerHardDrawdownPct-config.DangerSoftDrawdownPct, 1e-9),
		0,
		1,
	)
	channelBreakRisk := quant.ClipFloat64(-topExitLog/math.Max(config.DangerChannelLog, 1e-9), 0, 1)
	trendBreakRisk := trendWeaknessScore(price, fastEMA, slowEMA, fastSlope, slowSlope)
	dangerScore := math.Max(drawdownRisk, math.Max(channelBreakRisk, trendBreakRisk))
	escapePressure := 1 - (1-topRisk)*(1-dangerScore)
	priceDangerBypass := drawdownRisk >= 0.50 || channelBreakRisk >= 0.50
	effectiveTopRisk := topRisk * topRisk * dangerScore
	riskCap := topRiskCap(config, effectiveTopRisk)

	strongTrend := fastEMA > slowEMA && slowSlope > 0
	earlyRecovery := price > fastEMA && fastSlope > 0
	floatStrength := strongTrend && floatBreakoutZ > config.FloatBreakoutZ
	floatWeakness := (priceToFastZ < -config.FloatWeaknessZ) || (price < fastEMA && fastSlope < 0)
	topWatchSignal := topRisk >= config.TopScoreThreshold && !priceDangerBypass
	topTrimSignal := escapePressure >= config.TopTrimPressure &&
		(topRisk >= config.TopScoreThreshold || topMissionScore >= config.TopScoreThreshold || priceDangerBypass) &&
		(drawdownRisk >= 0.20 || channelBreakRisk >= 0.20 || trendBreakRisk >= 0.75) &&
		(!strongTrend || priceDangerBypass || trendBreakRisk >= 1)
	topEscapeSignal := runtimeState.TopCooldownRemaining == 0 &&
		escapePressure >= config.TopEscapePressure &&
		(topMissionScore >= config.TopScoreThreshold || priceDangerBypass) &&
		(drawdownRisk >= 0.65 || channelBreakRisk >= 0.65 || trendBreakRisk >= 1)
	bottomProbeSignal := cyclePhase == CycleBottomHunt &&
		runtimeState.BottomCooldownRemaining == 0 &&
		(bottomDiscountZ <= -config.BottomDiscountZ || bottomReversalZ > config.BottomReversalZ) &&
		topMissionScore < config.TopScoreThreshold
	bottomConfirmSignal := cyclePhase == CycleBottomHunt &&
		runtimeState.BottomCooldownRemaining == 0 &&
		bottomReversalZ > config.BottomReversalZ &&
		earlyRecovery
	bottomFailure := isBottomPosition(runtimeState.PositionState) &&
		runtimeState.BottomEntryPrice > 0 &&
		(safeLogRatio(price, runtimeState.BottomEntryPrice) <= math.Log1p(-config.BottomFailPct) ||
			(safeLogRatio(price, bottomLow) < 0 && fastSlope < 0))
	topEscapeFailed := runtimeState.PositionState == PositionTopEscaped &&
		runtimeState.TopEscapePrice > 0 &&
		safeLogRatio(price, runtimeState.TopEscapePrice) >= math.Log1p(config.TopReentryPct) &&
		(earlyRecovery || floatBreakoutZ > config.FloatBreakoutZ)
	topBounceSignal := runtimeState.PositionState == PositionTopEscaped &&
		!topEscapeSignal &&
		(earlyRecovery || floatBreakoutZ > config.FloatBreakoutZ) &&
		trendBreakRisk < 1
	postTopRecovery := runtimeState.PositionState == PositionTopEscaped &&
		cyclePhase == CycleExpansionHold &&
		topRisk < config.TopHighRiskThreshold &&
		earlyRecovery &&
		slowSlope >= 0

	targetWeight := 0.0
	reason := "cyclepivotflexv2_hold"

	switch {
	case bottomFailure:
		targetWeight = config.BottomRetryWeight
		runtimeState.PositionState = PositionFlat
		runtimeState.BottomEntryPrice = 0
		runtimeState.BottomCooldownRemaining = config.BottomCooldownBars
		runtimeState.BottomConfirmCount = 0
		runtimeState.BottomRetryCount++
		reason = "cyclepivotflexv2_bottom_failed_retry"
	case topEscapeFailed:
		targetWeight = reentryTarget(config, topRisk, riskCap)
		runtimeState.PositionState = reentryPosition(config, topRisk)
		runtimeState.TopEscapePrice = 0
		runtimeState.TopCooldownRemaining = config.TopCooldownBars
		runtimeState.TopConfirmCount = 0
		runtimeState.TopRetryCount++
		runtimeState.HighestClose = price
		reason = "cyclepivotflexv2_escape_failed_rebound"
	case topBounceSignal:
		targetWeight = reboundTarget(config, topRisk, riskCap)
		runtimeState.PositionState = reentryPosition(config, topRisk)
		runtimeState.TopConfirmCount = 0
		reason = "cyclepivotflexv2_tactical_rebound"
	case postTopRecovery:
		targetWeight = reentryTarget(config, topRisk, riskCap)
		runtimeState.PositionState = reentryPosition(config, topRisk)
		runtimeState.TopEscapePrice = 0
		runtimeState.HighestClose = price
		reason = "cyclepivotflexv2_post_top_recover"
	default:
		targetWeight, reason = targetForState(
			cyclePhase,
			price,
			config,
			&runtimeState,
			bottomProbeSignal,
			bottomConfirmSignal,
			topWatchSignal,
			topTrimSignal,
			topEscapeSignal,
			floatStrength,
			floatWeakness,
			riskCap,
		)
	}

	targetWeight = quant.ClipFloat64(targetWeight, 0, config.MaxWeightCap)
	orders, orderUSD, actualOrderUSD := buildOrders(input.Portfolio, price, totalEquity, currentWeight, targetWeight, config, params.SpawnPoint, reason)
	runtimeState.LastProcessedBarMS = nowMS
	runtimeState.LastTargetWeight = targetWeight
	runtimeState.CyclePhase = cyclePhase
	runtimeState.DecisionCount++

	return quant.StrategyOutput{
		Orders:           orders,
		RuntimeStateNext: runtimeState.ToMap(),
		Diagnostics: map[string]any{
			"total_equity":            totalEquity,
			"current_weight":          currentWeight,
			"target_weight":           targetWeight,
			"risk_cap":                riskCap,
			"cycle_day":               cycleDay,
			"cycle_phase":             cyclePhase,
			"cycle_top_risk":          topRisk,
			"cycle_top_mission_score": topMissionScore,
			"cycle_bottom_score":      bottomScore,
			"effective_top_risk":      effectiveTopRisk,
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
			"drawdown_risk":           drawdownRisk,
			"channel_break_risk":      channelBreakRisk,
			"trend_break_risk":        trendBreakRisk,
			"danger_score":            dangerScore,
			"escape_pressure":         escapePressure,
			"top_watch_signal":        topWatchSignal,
			"top_trim_signal":         topTrimSignal,
			"top_escape_signal":       topEscapeSignal,
			"bottom_probe_signal":     bottomProbeSignal,
			"bottom_confirm_signal":   bottomConfirmSignal,
			"bottom_failure":          bottomFailure,
			"top_escape_failed":       topEscapeFailed,
			"top_bounce_signal":       topBounceSignal,
			"post_top_recovery":       postTopRecovery,
			"float_strength":          floatStrength,
			"float_weakness":          floatWeakness,
			"bottom_retry_count":      runtimeState.BottomRetryCount,
			"top_retry_count":         runtimeState.TopRetryCount,
			"order_usd":               quant.RoundToUSDT(orderUSD),
			"actual_order_usd":        quant.RoundToUSDT(actualOrderUSD),
			"decision_count":          runtimeState.DecisionCount,
		},
	}
}

func classifyCyclePhase(day int, topMissionScore float64, bottomScore float64, config Config) string {
	if bottomScore >= config.BottomScoreThreshold {
		return CycleBottomHunt
	}
	if topMissionScore >= config.TopScoreThreshold {
		return CycleTopEscape
	}
	if inForwardArc(day, config.TopCenterDay, config.BottomCenterDay, config.CycleLengthDays) {
		return CyclePostTopDefense
	}
	return CycleExpansionHold
}

func targetForState(
	cyclePhase string,
	price float64,
	config Config,
	state *RuntimeState,
	bottomProbeSignal bool,
	bottomConfirmSignal bool,
	topWatchSignal bool,
	topTrimSignal bool,
	topEscapeSignal bool,
	floatStrength bool,
	floatWeakness bool,
	riskCap float64,
) (float64, string) {
	if topEscapeSignal {
		state.TopConfirmCount++
		if state.TopConfirmCount >= config.ConfirmBars {
			if state.PositionState != PositionTopEscaped || state.TopEscapePrice <= 0 {
				state.TopEscapePrice = price
			}
			state.PositionState = PositionTopEscaped
			state.BottomEntryPrice = 0
			state.BottomConfirmCount = 0
			return config.TopEscapeWeight, "cyclepivotflexv2_top_escape"
		}
	} else {
		state.TopConfirmCount = 0
	}
	if state.PositionState == PositionTopEscaped {
		return config.TopEscapeWeight, "cyclepivotflexv2_top_defensive"
	}
	if topTrimSignal {
		state.PositionState = PositionTopTrim
		state.BottomEntryPrice = 0
		state.BottomConfirmCount = 0
		return math.Min(config.TopTrimWeight, riskCap), "cyclepivotflexv2_top_trim"
	}
	if topWatchSignal && state.PositionState == PositionCoreLong {
		state.PositionState = PositionTopWatch
	}

	switch cyclePhase {
	case CycleBottomHunt:
		if state.PositionState != PositionTopEscaped {
			state.TopEscapePrice = 0
		}
		if bottomConfirmSignal {
			state.BottomConfirmCount++
			if state.BottomConfirmCount >= config.ConfirmBars {
				state.PositionState = PositionBottomConfirmed
				if state.BottomEntryPrice <= 0 {
					state.BottomEntryPrice = price
				}
				state.HighestClose = math.Max(state.HighestClose, price)
				return config.BottomConfirmWeight, "cyclepivotflexv2_bottom_confirmed"
			}
		} else if bottomProbeSignal {
			state.BottomConfirmCount++
			if state.BottomConfirmCount >= config.ConfirmBars {
				state.PositionState = PositionBottomProbe
				if state.BottomEntryPrice <= 0 {
					state.BottomEntryPrice = price
				}
				state.HighestClose = math.Max(state.HighestClose, price)
				return config.BottomProbeWeight, "cyclepivotflexv2_bottom_probe"
			}
		} else {
			state.BottomConfirmCount = 0
		}
		if state.PositionState == PositionBottomConfirmed {
			return config.BottomConfirmWeight, "cyclepivotflexv2_bottom_hold_confirmed"
		}
		if state.PositionState == PositionBottomProbe {
			return config.BottomProbeWeight, "cyclepivotflexv2_bottom_hold_probe"
		}
		state.PositionState = PositionFlat
		return 0, "cyclepivotflexv2_bottom_watch"
	case CyclePostTopDefense:
		state.BottomEntryPrice = 0
		state.BottomConfirmCount = 0
		if state.PositionState == PositionTopBounceLong {
			return reboundTarget(config, config.TopHighRiskThreshold, riskCap), "cyclepivotflexv2_post_top_bounce"
		}
		if topWatchSignal {
			state.PositionState = PositionTopWatch
		}
		return holdTarget(config, false, floatWeakness, riskCap), "cyclepivotflexv2_post_top_watch"
	default:
		state.BottomConfirmCount = 0
		state.BottomEntryPrice = 0
		if state.PositionState == PositionTopBounceLong && riskCap < config.TopReentryWeight {
			return reboundTarget(config, config.TopHighRiskThreshold, riskCap), "cyclepivotflexv2_top_bounce_hold"
		}
		state.PositionState = PositionCoreLong
		state.TopEscapePrice = 0
		return holdTarget(config, floatStrength, floatWeakness, riskCap), "cyclepivotflexv2_expansion_hold"
	}
}

func holdTarget(config Config, floatStrength bool, floatWeakness bool, riskCap float64) float64 {
	target := config.HoldWeight
	if floatStrength {
		target += config.FloatOverlayWeight
	}
	if floatWeakness {
		target -= config.FloatOverlayWeight
	}
	return quant.ClipFloat64(math.Min(target, riskCap), 0, config.MaxWeightCap)
}

func topRiskCap(config Config, effectiveTopRisk float64) float64 {
	cap := config.MaxWeightCap * (1 - config.TopRiskWeight*effectiveTopRisk)
	return quant.ClipFloat64(cap, config.TopEscapeWeight, config.MaxWeightCap)
}

func trendWeaknessScore(price float64, fastEMA float64, slowEMA float64, fastSlope float64, slowSlope float64) float64 {
	score := 0.0
	if price < fastEMA {
		score = math.Max(score, 0.40)
	}
	if fastSlope < 0 {
		score = math.Max(score, 0.50)
	}
	if price < fastEMA && fastSlope < 0 {
		score = math.Max(score, 1.0)
	}
	if fastEMA < slowEMA && slowSlope < 0 {
		score = math.Max(score, 0.75)
	}
	return score
}

func reentryTarget(config Config, topRisk float64, riskCap float64) float64 {
	if topRisk >= config.TopHighRiskThreshold {
		return reboundTarget(config, topRisk, riskCap)
	}
	return math.Min(config.TopReentryWeight, riskCap)
}

func reboundTarget(config Config, topRisk float64, riskCap float64) float64 {
	target := config.TopEscapeWeight + config.TopSwingWeight
	if topRisk >= config.TopHighRiskThreshold {
		target = math.Min(target, config.TopReentryCapWhenRisky)
	}
	return math.Min(target, riskCap)
}

func reentryPosition(config Config, topRisk float64) string {
	if topRisk >= config.TopHighRiskThreshold {
		return PositionTopBounceLong
	}
	return PositionCoreLong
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
	if math.Abs(deltaWeight) < config.RebalanceBand {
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
