package cycleguard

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
	reversalChannel := highestPrevious(input.Closes, config.ReversalN)
	entryChannel := highestPrevious(input.Closes, config.EntryN)
	addChannel := highestPrevious(input.Closes, config.AddN)
	softExitChannel := lowestPrevious(input.Closes, config.SoftExitN)
	hardExitChannel := lowestPrevious(input.Closes, config.HardExitN)
	sigma := math.Max(stdDevLogReturns(input.Closes, config.VolN), config.SigmaFloor)
	reversalBreakoutZ := safeLogRatio(price, reversalChannel) / math.Max(sigma, 1e-9)
	breakoutZ := safeLogRatio(price, entryChannel) / math.Max(sigma, 1e-9)
	addBreakoutZ := safeLogRatio(price, addChannel) / math.Max(sigma, 1e-9)
	softExitLog := safeLogRatio(price, softExitChannel)
	hardExitLog := safeLogRatio(price, hardExitChannel)
	fastEMA := quant.EMA(input.Closes, config.FastEMAN)
	prevFastEMA := quant.EMA(input.Closes[:len(input.Closes)-1], config.FastEMAN)
	slowEMA := quant.EMA(input.Closes, config.SlowEMAN)
	prevSlowEMA := quant.EMA(input.Closes[:len(input.Closes)-1], config.SlowEMAN)
	fastSlope := safeLogRatio(fastEMA, prevFastEMA)
	slowSlope := safeLogRatio(slowEMA, prevSlowEMA)
	discountZ := safeLogRatio(price, slowEMA) / math.Max(sigma, 1e-9)

	cycleDay := positiveModulo(int((nowMS-config.CycleAnchorBottomMS)/86_400_000), config.CycleLengthDays)
	rawTopRisk := cycleScore(cycleDay, config.TopCenterDay, config.TopBandDays, config.CycleLengthDays)
	rawBottomScore := cycleScore(cycleDay, config.BottomCenterDay, config.BottomBandDays, config.CycleLengthDays)
	strictTrendOK := fastEMA > slowEMA && slowSlope > 0
	earlyRecovery := price > fastEMA && fastSlope > 0
	trendRepaired := price > slowEMA && fastEMA > slowEMA && slowSlope >= 0
	breakoutTrend := breakoutZ > config.EntryBufferZ && strictTrendOK

	topMismatch := rawTopRisk >= config.TopWatchThreshold && breakoutTrend
	bottomMismatch := rawBottomScore >= config.BottomWatchThreshold && price < slowEMA && slowSlope < 0 && softExitLog < 0
	if topMismatch || bottomMismatch {
		runtimeState.CycleMismatchCount++
	} else if runtimeState.CycleMismatchCount > 0 {
		runtimeState.CycleMismatchCount--
	}

	cycleRegime := CycleNormal
	if topMismatch {
		cycleRegime = CycleExtendedBull
	}
	if bottomMismatch {
		cycleRegime = CycleExtendedBear
	}
	if runtimeState.CycleMismatchCount >= config.MismatchToleranceBars {
		cycleRegime = CycleLowConfidence
	}

	cycleWeight := 1.0
	if cycleRegime != CycleNormal {
		cycleWeight = config.LowConfidenceWeight
	}
	effectiveTopRisk := rawTopRisk * cycleWeight
	effectiveBottomScore := rawBottomScore * cycleWeight
	if topMismatch {
		effectiveTopRisk = rawTopRisk * config.LowConfidenceWeight
	}
	if bottomMismatch {
		effectiveBottomScore = rawBottomScore * config.LowConfidenceWeight
	}

	bottomWatch := effectiveBottomScore >= config.BottomWatchThreshold && effectiveTopRisk < config.TopWatchThreshold
	bottomHighConfidence := effectiveBottomScore >= config.BottomConfirmScore
	topWatch := effectiveTopRisk >= config.TopWatchThreshold
	topEscapeZone := effectiveTopRisk >= config.TopEscapeScore
	bottomCap := bottomWeightCap(config, bottomHighConfidence, trendRepaired, breakoutTrend)
	maxPositionWeight := cycleMaxWeight(config, effectiveTopRisk, effectiveBottomScore, bottomCap)

	bottomProbeSignal := bottomWatch &&
		runtimeState.BottomCooldown == 0 &&
		!bottomMismatch &&
		(discountZ <= -config.BottomDiscountZ || reversalBreakoutZ > config.ReversalBufferZ)
	bottomConfirmSignal := bottomWatch &&
		runtimeState.BottomCooldown == 0 &&
		!bottomMismatch &&
		reversalBreakoutZ > config.ReversalBufferZ &&
		earlyRecovery &&
		(bottomHighConfidence || trendRepaired)
	expansionEntrySignal := !topWatch && breakoutTrend
	breakoutAddSignal := isLongPosition(runtimeState.PositionState) &&
		addBreakoutZ > config.AddBufferZ &&
		strictTrendOK &&
		effectiveTopRisk < config.TopEscapeScore
	floatStrength := !topWatch && strictTrendOK && breakoutZ > config.EntryBufferZ
	floatWeakness := price < fastEMA && fastSlope < 0

	if runtimeState.BottomCooldown > 0 {
		runtimeState.BottomCooldown--
	}
	if runtimeState.TopCooldown > 0 {
		runtimeState.TopCooldown--
	}
	if input.Portfolio.FloatBTC <= 0 || currentWeight <= 0 {
		resetFlat(&runtimeState)
	}
	if isLongPosition(runtimeState.PositionState) {
		runtimeState.HighestClose = math.Max(runtimeState.HighestClose, price)
	}

	drawdownFromHigh := 0.0
	if runtimeState.HighestClose > 0 {
		drawdownFromHigh = 1 - price/runtimeState.HighestClose
	}
	entryProfitLog := safeLogRatio(price, runtimeState.EntryPrice)
	if isLongPosition(runtimeState.PositionState) &&
		runtimeState.EntryPrice > 0 &&
		entryProfitLog >= math.Max(math.Log1p(config.RunnerProfitPct), 3*sigma) {
		runtimeState.RunnerActive = true
	}
	runnerTrail := quant.ClipFloat64(math.Max(config.RunnerTrailingStopPct, 6*sigma), config.RunnerTrailingStopPct, 0.70)
	bottomFailure := isBottomAttempt(runtimeState.PositionState) &&
		runtimeState.BottomEntryPrice > 0 &&
		(safeLogRatio(price, runtimeState.BottomEntryPrice) <= math.Log1p(-config.BottomFailPct) ||
			(safeLogRatio(price, bottomLow) < 0 && fastSlope < 0))
	rightSideFailure := (runtimeState.PositionState == PositionBottomConfirmed || runtimeState.PositionState == PositionTrendLong) &&
		runtimeState.BottomEntryPrice > 0 &&
		safeLogRatio(price, runtimeState.BottomEntryPrice) <= math.Log1p(-config.RightFailPct) &&
		price < fastEMA &&
		softExitLog < 0
	topSoftSignal := currentWeight > 0 && topWatch && ((price < fastEMA && fastSlope < 0) || softExitLog < 0)
	topEscapeSignal := currentWeight > 0 && topEscapeZone && runtimeState.TopCooldown == 0 &&
		(drawdownFromHigh >= config.TrailingStopPct || hardExitLog < 0 || (price < slowEMA && slowSlope < 0))
	normalTrailingExit := currentWeight > 0 && !runtimeState.RunnerActive && drawdownFromHigh >= config.TrailingStopPct && hardExitLog < 0
	runnerTrailingExit := currentWeight > 0 && runtimeState.RunnerActive && drawdownFromHigh >= runnerTrail
	hardExitTriggered := normalTrailingExit || runnerTrailingExit || (currentWeight > 0 && hardExitLog < 0 && price < slowEMA && slowSlope < 0)
	topEscapeFailed := runtimeState.PositionState == PositionTopEscaped &&
		runtimeState.TopEscapePrice > 0 &&
		safeLogRatio(price, runtimeState.TopEscapePrice) >= math.Log1p(config.TopReentryPct) &&
		(earlyRecovery || breakoutTrend)

	targetWeight := 0.0
	reason := "cycleguard_hold"
	switch {
	case hardExitTriggered:
		resetFlat(&runtimeState)
		runtimeState.BottomCooldown = config.BottomCooldownBars
		runtimeState.TopCooldown = config.TopCooldownBars
		reason = "cycleguard_hard_break_exit"
	case bottomFailure:
		resetFlat(&runtimeState)
		runtimeState.BottomRetryCount++
		runtimeState.BottomCooldown = config.BottomCooldownBars
		targetWeight = math.Min(config.BottomWatchWeight, maxPositionWeight)
		reason = "cycleguard_bottom_failed_retry"
	case rightSideFailure:
		runtimeState.PositionState = PositionBottomProbe
		runtimeState.BottomRetryCount++
		runtimeState.BottomCooldown = config.BottomCooldownBars
		runtimeState.RunnerActive = false
		targetWeight = math.Min(config.BottomProbeWeight, maxPositionWeight)
		reason = "cycleguard_right_side_failed_probe"
	case topEscapeFailed:
		runtimeState.PositionState = PositionTrendLong
		runtimeState.TopRetryCount++
		runtimeState.TopCooldown = config.TopCooldownBars
		runtimeState.TopEscapePrice = 0
		runtimeState.EntryPrice = price
		runtimeState.HighestClose = math.Max(runtimeState.HighestClose, price)
		targetWeight = math.Min(config.TopReentryWeight, maxPositionWeight)
		reason = "cycleguard_escape_failed_reenter"
	default:
		targetWeight, reason = targetForState(
			price,
			config,
			&runtimeState,
			maxPositionWeight,
			bottomWatch,
			bottomProbeSignal,
			bottomConfirmSignal,
			expansionEntrySignal,
			breakoutAddSignal,
			topSoftSignal,
			topEscapeSignal,
			floatStrength,
			floatWeakness,
		)
	}

	orders, orderUSD, actualOrderUSD := buildOrders(input.Portfolio, price, totalEquity, currentWeight, targetWeight, hardExitTriggered, config, params.SpawnPoint, reason)
	runtimeState.LastProcessedBarMS = nowMS
	runtimeState.LastTargetWeight = targetWeight
	runtimeState.CycleRegime = cycleRegime
	runtimeState.DecisionCount++

	return quant.StrategyOutput{
		Orders:           orders,
		RuntimeStateNext: runtimeState.ToMap(),
		Diagnostics: map[string]any{
			"total_equity":                 totalEquity,
			"current_weight":               currentWeight,
			"target_weight":                targetWeight,
			"max_position_weight":          maxPositionWeight,
			"bottom_weight_cap":            bottomCap,
			"cycle_day":                    cycleDay,
			"cycle_top_risk":               rawTopRisk,
			"cycle_bottom_score":           rawBottomScore,
			"cycle_effective_top_risk":     effectiveTopRisk,
			"cycle_effective_bottom_score": effectiveBottomScore,
			"cycle_regime":                 cycleRegime,
			"cycle_mismatch_count":         runtimeState.CycleMismatchCount,
			"bottom_watch":                 bottomWatch,
			"bottom_high_confidence":       bottomHighConfidence,
			"top_watch":                    topWatch,
			"top_escape_zone":              topEscapeZone,
			"bottom_low":                   bottomLow,
			"reversal_channel":             reversalChannel,
			"entry_channel":                entryChannel,
			"add_channel":                  addChannel,
			"soft_exit_channel":            softExitChannel,
			"hard_exit_channel":            hardExitChannel,
			"discount_z":                   discountZ,
			"reversal_breakout_z":          reversalBreakoutZ,
			"breakout_z":                   breakoutZ,
			"add_breakout_z":               addBreakoutZ,
			"soft_exit_log":                softExitLog,
			"hard_exit_log":                hardExitLog,
			"sigma":                        sigma,
			"fast_ema":                     fastEMA,
			"slow_ema":                     slowEMA,
			"fast_slope":                   fastSlope,
			"slow_slope":                   slowSlope,
			"trend_repaired":               trendRepaired,
			"drawdown_from_high":           drawdownFromHigh,
			"runner_active":                runtimeState.RunnerActive,
			"runner_trailing_stop_pct":     runnerTrail,
			"bottom_probe_signal":          bottomProbeSignal,
			"bottom_confirm_signal":        bottomConfirmSignal,
			"bottom_failure":               bottomFailure,
			"right_side_failure":           rightSideFailure,
			"top_soft_signal":              topSoftSignal,
			"top_escape_signal":            topEscapeSignal,
			"top_escape_failed":            topEscapeFailed,
			"hard_exit_triggered":          hardExitTriggered,
			"float_strength":               floatStrength,
			"float_weakness":               floatWeakness,
			"order_usd":                    quant.RoundToUSDT(orderUSD),
			"actual_order_usd":             quant.RoundToUSDT(actualOrderUSD),
			"decision_count":               runtimeState.DecisionCount,
		},
	}
}

func targetForState(
	price float64,
	config Config,
	state *RuntimeState,
	maxPositionWeight float64,
	bottomWatch bool,
	bottomProbeSignal bool,
	bottomConfirmSignal bool,
	expansionEntrySignal bool,
	breakoutAddSignal bool,
	topSoftSignal bool,
	topEscapeSignal bool,
	floatStrength bool,
	floatWeakness bool,
) (float64, string) {
	if topEscapeSignal {
		state.TopConfirmCount++
		if state.TopConfirmCount >= config.ConfirmBars {
			state.PositionState = PositionTopEscaped
			state.TopEscapePrice = price
			state.TopRetryCount++
			state.RunnerActive = false
			state.SoftBreakCount = 0
			return config.TopEscapeWeight, "cycleguard_top_escape"
		}
	} else {
		state.TopConfirmCount = 0
	}

	if state.PositionState == PositionTopEscaped {
		return config.TopEscapeWeight, "cycleguard_top_defensive"
	}

	if topSoftSignal {
		state.SoftBreakCount++
		if state.SoftBreakCount >= config.SoftBreakConfirmBars {
			state.PositionState = PositionTopSoft
			state.RunnerActive = false
			return math.Min(config.TopSoftWeight, maxPositionWeight), "cycleguard_top_soft_derisk"
		}
	} else if state.SoftBreakCount > 0 {
		state.SoftBreakCount--
	}

	if bottomConfirmSignal {
		state.BottomConfirmCount++
		if state.BottomConfirmCount >= config.ConfirmBars {
			state.PositionState = PositionBottomConfirmed
			if state.BottomEntryPrice <= 0 {
				state.BottomEntryPrice = price
			}
			if state.EntryPrice <= 0 {
				state.EntryPrice = price
			}
			state.HighestClose = math.Max(state.HighestClose, price)
			return math.Min(config.BottomConfirmWeight, maxPositionWeight), "cycleguard_bottom_confirmed"
		}
	} else if bottomProbeSignal {
		state.BottomConfirmCount++
		if state.BottomConfirmCount >= config.ConfirmBars {
			state.PositionState = PositionBottomProbe
			if state.BottomEntryPrice <= 0 {
				state.BottomEntryPrice = price
			}
			if state.EntryPrice <= 0 {
				state.EntryPrice = price
			}
			state.HighestClose = math.Max(state.HighestClose, price)
			return math.Min(config.BottomProbeWeight, maxPositionWeight), "cycleguard_bottom_probe"
		}
	} else {
		state.BottomConfirmCount = 0
	}

	if breakoutAddSignal {
		state.AddConfirmCount++
		if state.AddConfirmCount >= config.ConfirmBars {
			state.PositionState = PositionTrendLong
			state.HighestClose = math.Max(state.HighestClose, price)
			return math.Min(config.TrendWeight, maxPositionWeight), "cycleguard_breakout_add"
		}
	} else {
		state.AddConfirmCount = 0
	}

	switch state.PositionState {
	case PositionBottomConfirmed:
		return math.Min(config.BottomConfirmWeight, maxPositionWeight), "cycleguard_bottom_hold_confirmed"
	case PositionBottomProbe:
		return math.Min(config.BottomProbeWeight, maxPositionWeight), "cycleguard_bottom_hold_probe"
	case PositionBottomWatch:
		return math.Min(config.BottomWatchWeight, maxPositionWeight), "cycleguard_bottom_watch"
	case PositionTrendLong:
		target := math.Min(config.TrendWeight, maxPositionWeight)
		if state.RunnerActive {
			target = math.Max(target, math.Min(config.MinRunnerWeight, maxPositionWeight))
		}
		return target, "cycleguard_trend_hold"
	case PositionTopSoft:
		return math.Min(config.TopSoftWeight, maxPositionWeight), "cycleguard_top_soft_hold"
	case PositionCoreLong:
		return holdTarget(config, maxPositionWeight, floatStrength, floatWeakness), "cycleguard_core_hold"
	case PositionFlat:
		if bottomWatch {
			state.PositionState = PositionBottomWatch
			return math.Min(config.BottomWatchWeight, maxPositionWeight), "cycleguard_bottom_wait"
		}
		if expansionEntrySignal {
			state.PositionState = PositionCoreLong
			state.EntryPrice = price
			state.HighestClose = price
			return holdTarget(config, maxPositionWeight, true, false), "cycleguard_expansion_entry"
		}
		return 0, "cycleguard_hold_flat"
	default:
		state.PositionState = PositionFlat
		return 0, "cycleguard_reset_unknown_state"
	}
}

func bottomWeightCap(config Config, highConfidence bool, trendRepaired bool, breakoutTrend bool) float64 {
	if breakoutTrend {
		return config.TrendWeight
	}
	if highConfidence && trendRepaired {
		return config.BottomConfirmWeight
	}
	if highConfidence {
		return config.BottomProbeWeight
	}
	return config.BottomProbeWeight
}

func cycleMaxWeight(config Config, topRisk float64, bottomScore float64, bottomCap float64) float64 {
	capByCash := config.MaxWeightCap
	if config.CashFloorWeight > 0 {
		capByCash = math.Min(capByCash, 1-config.CashFloorWeight)
	}
	cycleCap := config.MaxWeightCap * (1 - topRisk*config.TopRiskWeight)
	cycleCap += bottomScore * config.BottomBoostWeight
	cycleCap = math.Min(cycleCap, capByCash+config.FloatOverlayWeight)
	cycleCap = math.Min(cycleCap, math.Max(bottomCap, config.HoldWeight+config.FloatOverlayWeight))
	return quant.ClipFloat64(cycleCap, 0, config.MaxWeightCap)
}

func holdTarget(config Config, maxPositionWeight float64, floatStrength bool, floatWeakness bool) float64 {
	target := config.HoldWeight
	if floatStrength {
		target += config.FloatOverlayWeight
	}
	if floatWeakness {
		target -= config.FloatOverlayWeight
	}
	return quant.ClipFloat64(target, 0, maxPositionWeight)
}

func resetFlat(state *RuntimeState) {
	state.PositionState = PositionFlat
	state.BottomConfirmCount = 0
	state.TopConfirmCount = 0
	state.AddConfirmCount = 0
	state.HighestClose = 0
	state.EntryPrice = 0
	state.BottomEntryPrice = 0
	state.TopEscapePrice = 0
	state.LastTargetWeight = 0
	state.RunnerActive = false
	state.SoftBreakCount = 0
}

func isBottomAttempt(position string) bool {
	return position == PositionBottomWatch || position == PositionBottomProbe || position == PositionBottomConfirmed
}

func isLongPosition(position string) bool {
	switch position {
	case PositionCoreLong, PositionBottomWatch, PositionBottomProbe, PositionBottomConfirmed, PositionTrendLong, PositionTopSoft:
		return true
	default:
		return false
	}
}

func buildOrders(
	portfolio quant.PortfolioSnapshot,
	price float64,
	totalEquity float64,
	currentWeight float64,
	targetWeight float64,
	exitTriggered bool,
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
	if !exitTriggered && math.Abs(deltaWeight) < config.RebalanceBand {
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
		desiredSellBTC := portfolio.FloatBTC
		if !exitTriggered {
			stepOrderUSD := math.Max(orderUSD, -config.MaxWeightStep*totalEquity)
			desiredSellBTC = math.Abs(stepOrderUSD) / price
		}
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
	return maxPeriod(config.BottomLookbackN, config.ReversalN, config.EntryN, config.AddN, config.SoftExitN, config.HardExitN, config.VolN, config.SlowEMAN) + 2
}
