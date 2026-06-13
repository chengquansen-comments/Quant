package cyclepivotma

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
	valueMAPeriod := config.ValueMAWeeks * 7
	trendMA := simpleMovingAverage(input.Closes, config.TrendMAN)
	prevTrendMA := simpleMovingAverage(input.Closes[:len(input.Closes)-1], config.TrendMAN)
	exitMA := simpleMovingAverage(input.Closes, config.ExitMAN)
	prevExitMA := simpleMovingAverage(input.Closes[:len(input.Closes)-1], config.ExitMAN)
	valueMA := simpleMovingAverage(input.Closes, valueMAPeriod)
	prevValueMA := simpleMovingAverage(input.Closes[:len(input.Closes)-1], valueMAPeriod)
	trendMAAvailable := trendMA > 0 && prevTrendMA > 0
	exitMAAvailable := exitMA > 0 && prevExitMA > 0
	valueMAAvailable := valueMA > 0 && prevValueMA > 0
	trendMASlope := safeLogRatio(trendMA, prevTrendMA)
	exitMASlope := safeLogRatio(exitMA, prevExitMA)
	valueMASlope := safeLogRatio(valueMA, prevValueMA)
	priceToTrendMAZ := safeLogRatio(price, trendMA) / math.Max(sigma, 1e-9)
	priceToExitMAZ := safeLogRatio(price, exitMA) / math.Max(sigma, 1e-9)
	priceToValueMAZ := safeLogRatio(price, valueMA) / math.Max(sigma, 1e-9)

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

	maBottomDiscount := valueMAAvailable && priceToValueMAZ <= -config.MABottomDiscountZ
	maRecoveryOK := !trendMAAvailable || priceToTrendMAZ >= -config.MARecoveryZ || trendMASlope >= 0
	maTrendOK := (!trendMAAvailable || (price >= trendMA && trendMASlope >= 0)) &&
		(!valueMAAvailable || price >= valueMA || valueMASlope >= 0)
	maFloatWeakness := exitMAAvailable && priceToExitMAZ <= -config.MATopBreakZ && exitMASlope < 0
	maMajorBreak := valueMAAvailable && priceToValueMAZ <= -config.MATopBreakZ && valueMASlope < 0

	strongTrend := fastEMA > slowEMA && slowSlope > 0 && maTrendOK
	earlyRecovery := price > fastEMA && fastSlope > 0 && maRecoveryOK
	floatStrength := strongTrend && floatBreakoutZ > config.FloatBreakoutZ
	floatWeakness := (priceToFastZ < -config.FloatWeaknessZ) || (price < fastEMA && fastSlope < 0) || maFloatWeakness || maMajorBreak
	bottomProbeSignal := cyclePhase == CycleBottomHunt &&
		runtimeState.BottomCooldownRemaining == 0 &&
		(bottomDiscountZ <= -config.BottomDiscountZ || bottomReversalZ > config.BottomReversalZ || maBottomDiscount) &&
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
		(drawdownFromHigh >= config.TopDrawdownPct || (price < fastEMA && fastSlope < 0) || topExitLog < 0 || maFloatWeakness || maMajorBreak)
	topEscapeFailed := runtimeState.PositionState == PositionTopEscaped &&
		runtimeState.TopEscapePrice > 0 &&
		safeLogRatio(price, runtimeState.TopEscapePrice) >= math.Log1p(config.TopReentryPct) &&
		(earlyRecovery || floatBreakoutZ > config.FloatBreakoutZ) &&
		maTrendOK
	postBottomReentry := runtimeState.PositionState == PositionTopEscaped &&
		cyclePhase == CycleExpansionHold &&
		price > fastEMA &&
		fastSlope > 0 &&
		slowSlope >= 0 &&
		maTrendOK

	targetWeight := 0.0
	reason := "cyclepivotma_hold"

	switch {
	case bottomFailure:
		targetWeight = config.BottomRetryWeight
		runtimeState.PositionState = PositionFlat
		runtimeState.BottomEntryPrice = 0
		runtimeState.BottomCooldownRemaining = config.BottomCooldownBars
		runtimeState.BottomConfirmCount = 0
		runtimeState.BottomRetryCount++
		reason = "cyclepivotma_bottom_failed_retry"
	case topEscapeFailed:
		targetWeight = config.TopReentryWeight
		runtimeState.PositionState = PositionCoreLong
		runtimeState.TopEscapePrice = 0
		runtimeState.TopCooldownRemaining = config.TopCooldownBars
		runtimeState.TopConfirmCount = 0
		runtimeState.TopRetryCount++
		runtimeState.HighestClose = price
		reason = "cyclepivotma_escape_failed_reenter"
	case postBottomReentry:
		targetWeight = holdTarget(config, floatStrength, false)
		runtimeState.PositionState = PositionCoreLong
		runtimeState.TopEscapePrice = 0
		runtimeState.HighestClose = price
		reason = "cyclepivotma_post_bottom_reenter"
	default:
		targetWeight, reason = targetForPhase(cyclePhase, price, config, &runtimeState, bottomProbeSignal, bottomConfirmSignal, topEscapeSignal, floatStrength, floatWeakness)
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
			"trend_ma":                trendMA,
			"exit_ma":                 exitMA,
			"value_ma":                valueMA,
			"fast_slope":              fastSlope,
			"slow_slope":              slowSlope,
			"trend_ma_slope":          trendMASlope,
			"exit_ma_slope":           exitMASlope,
			"value_ma_slope":          valueMASlope,
			"price_to_fast_z":         priceToFastZ,
			"price_to_trend_ma_z":     priceToTrendMAZ,
			"price_to_exit_ma_z":      priceToExitMAZ,
			"price_to_value_ma_z":     priceToValueMAZ,
			"drawdown_from_high":      drawdownFromHigh,
			"ma_bottom_discount":      maBottomDiscount,
			"ma_recovery_ok":          maRecoveryOK,
			"ma_trend_ok":             maTrendOK,
			"ma_float_weakness":       maFloatWeakness,
			"ma_major_break":          maMajorBreak,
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
		},
	}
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
				return config.BottomConfirmWeight, "cyclepivotma_bottom_confirmed"
			}
		} else if bottomProbeSignal {
			state.BottomConfirmCount++
			if state.BottomConfirmCount >= config.ConfirmBars {
				state.PositionState = PositionBottomProbe
				if state.BottomEntryPrice <= 0 {
					state.BottomEntryPrice = price
				}
				state.HighestClose = math.Max(state.HighestClose, price)
				return config.BottomProbeWeight, "cyclepivotma_bottom_probe"
			}
		} else {
			state.BottomConfirmCount = 0
		}
		if state.PositionState == PositionBottomConfirmed {
			return config.BottomConfirmWeight, "cyclepivotma_bottom_hold_confirmed"
		}
		if state.PositionState == PositionBottomProbe {
			return config.BottomProbeWeight, "cyclepivotma_bottom_hold_probe"
		}
		return config.BottomRetryWeight, "cyclepivotma_bottom_wait"
	case CycleTopEscape:
		state.BottomEntryPrice = 0
		state.BottomConfirmCount = 0
		if topEscapeSignal {
			state.TopConfirmCount++
			if state.TopConfirmCount >= config.ConfirmBars {
				state.PositionState = PositionTopEscaped
				state.TopEscapePrice = price
				return config.TopEscapeWeight, "cyclepivotma_top_escape"
			}
		} else {
			state.TopConfirmCount = 0
		}
		if state.PositionState == PositionTopEscaped {
			return config.TopEscapeWeight, "cyclepivotma_top_defensive"
		}
		return holdTarget(config, false, floatWeakness), "cyclepivotma_top_watch"
	case CyclePostTopDefense:
		state.BottomEntryPrice = 0
		state.BottomConfirmCount = 0
		if state.PositionState == PositionTopEscaped {
			return config.TopEscapeWeight, "cyclepivotma_post_top_defensive"
		}
		return holdTarget(config, false, true), "cyclepivotma_post_top_soft_defense"
	default:
		state.BottomConfirmCount = 0
		state.TopConfirmCount = 0
		if state.PositionState != PositionTopEscaped {
			state.PositionState = PositionCoreLong
			state.BottomEntryPrice = 0
		}
		if state.PositionState == PositionTopEscaped {
			return config.TopEscapeWeight, "cyclepivotma_wait_after_escape"
		}
		return holdTarget(config, floatStrength, floatWeakness), "cyclepivotma_expansion_hold"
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
