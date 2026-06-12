package cyclebreak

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
	reversalChannel := highestPrevious(input.Closes, config.ReversalN)
	entryChannel := highestPrevious(input.Closes, config.EntryN)
	addChannel := highestPrevious(input.Closes, config.AddN)
	exitChannel := lowestPrevious(input.Closes, config.ExitN)
	hardExitChannel := lowestPrevious(input.Closes, config.HardExitN)
	sigma := math.Max(stdDevLogReturns(input.Closes, config.VolN), config.SigmaFloor)
	reversalBreakoutZ := safeLogRatio(price, reversalChannel) / math.Max(sigma, 1e-9)
	breakoutZ := safeLogRatio(price, entryChannel) / math.Max(sigma, 1e-9)
	addBreakoutZ := safeLogRatio(price, addChannel) / math.Max(sigma, 1e-9)
	exitLog := safeLogRatio(price, exitChannel)
	hardExitLog := safeLogRatio(price, hardExitChannel)
	fastEMA := quant.EMA(input.Closes, config.FastEMAN)
	prevFastEMA := quant.EMA(input.Closes[:len(input.Closes)-1], config.FastEMAN)
	slowEMA := quant.EMA(input.Closes, config.SlowEMAN)
	prevSlowEMA := quant.EMA(input.Closes[:len(input.Closes)-1], config.SlowEMAN)
	fastSlope := safeLogRatio(fastEMA, prevFastEMA)
	slowSlope := safeLogRatio(slowEMA, prevSlowEMA)

	cycleDay := positiveModulo(int((nowMS-config.CycleAnchorBottomMS)/86_400_000), config.CycleLengthDays)
	rawTopRisk := cycleScore(cycleDay, config.TopCenterDay, config.TopBandDays, config.CycleLengthDays)
	rawBottomScore := cycleScore(cycleDay, config.BottomCenterDay, config.BottomBandDays, config.CycleLengthDays)
	strictTrendOK := fastEMA > slowEMA && slowSlope > 0
	earlyTrendOK := price > fastEMA && fastSlope > 0
	strongBreakout := breakoutZ > config.EntryBufferZ && strictTrendOK
	topMismatch := rawTopRisk > 0.25 && strongBreakout
	bottomMismatch := rawBottomScore > 0.25 && price < slowEMA && slowSlope < 0 && exitLog < 0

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
	lowConfidence := runtimeState.CycleMismatchCount >= config.MismatchToleranceBars
	if lowConfidence {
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

	maxPositionWeight := quant.ClipFloat64(
		config.MaxWeightCap*(1-effectiveTopRisk*config.TopRiskWeight)+effectiveBottomScore*config.BottomBoostWeight,
		0,
		config.MaxWeightCap,
	)
	entryAllowedByCycle := maxPositionWeight >= config.ProbeWeight*0.75 && effectiveTopRisk < 0.75 && !bottomMismatch
	bottomReversalTriggered := effectiveBottomScore > 0.35 &&
		reversalBreakoutZ > config.EntryBufferZ*0.50 &&
		earlyTrendOK &&
		effectiveTopRisk < 0.45 &&
		!bottomMismatch
	entryTriggered := (strongBreakout && entryAllowedByCycle) || bottomReversalTriggered

	if runtimeState.CooldownRemaining > 0 {
		runtimeState.CooldownRemaining--
	}
	if input.Portfolio.FloatBTC <= 0 || currentWeight <= 0 {
		runtimeState.PositionState = PositionFlat
		runtimeState.HighestClose = 0
		runtimeState.EntryPrice = 0
		runtimeState.RunnerActive = false
		runtimeState.SoftBreakCount = 0
	}
	if runtimeState.PositionState != PositionFlat {
		runtimeState.HighestClose = math.Max(runtimeState.HighestClose, price)
	}
	drawdownFromHigh := 0.0
	if runtimeState.HighestClose > 0 {
		drawdownFromHigh = 1 - price/runtimeState.HighestClose
	}
	entryProfitLog := safeLogRatio(price, runtimeState.EntryPrice)
	runnerProfitLog := math.Log1p(config.RunnerProfitPct)
	runnerActivated := runtimeState.PositionState != PositionFlat &&
		runtimeState.EntryPrice > 0 &&
		entryProfitLog >= math.Max(runnerProfitLog, 3*sigma)
	if runnerActivated {
		runtimeState.RunnerActive = true
	}
	runnerTrail := quant.ClipFloat64(math.Max(config.RunnerTrailingStopPct, 6*sigma), config.RunnerTrailingStopPct, 0.70)
	channelDerisk := currentWeight > 0 && exitLog < 0
	topDerisk := currentWeight > 0 && effectiveTopRisk > 0.70 && price < fastEMA
	softDerisk := channelDerisk || topDerisk
	hardChannelBreak := currentWeight > 0 && hardExitLog < 0
	trendBreak := currentWeight > 0 && price < slowEMA && slowSlope < 0
	normalTrailingExit := currentWeight > 0 && !runtimeState.RunnerActive && drawdownFromHigh >= config.TrailingStopPct
	runnerTrailingExit := currentWeight > 0 && runtimeState.RunnerActive && drawdownFromHigh >= runnerTrail
	exitTriggered := (trendBreak && hardChannelBreak) || normalTrailingExit || runnerTrailingExit
	continuationAddTriggered := runtimeState.PositionState != PositionFlat &&
		runtimeState.EntryPrice > 0 &&
		entryProfitLog > math.Max(2*sigma, 0.08) &&
		breakoutZ > 0 &&
		earlyTrendOK &&
		effectiveTopRisk < 0.65
	addTriggered := (addBreakoutZ > config.AddBufferZ && strictTrendOK && effectiveTopRisk < 0.65) || continuationAddTriggered

	targetWeight := 0.0
	reason := "cyclebreak_hold_flat"
	if exitTriggered {
		runtimeState.PositionState = PositionFlat
		runtimeState.ConfirmCount = 0
		runtimeState.AddConfirmCount = 0
		runtimeState.CooldownRemaining = config.CooldownBars
		runtimeState.HighestClose = 0
		runtimeState.EntryPrice = 0
		runtimeState.RunnerActive = false
		runtimeState.SoftBreakCount = 0
		reason = "cyclebreak_breakdown_exit"
	} else {
		switch runtimeState.PositionState {
		case PositionFlat:
			if runtimeState.CooldownRemaining == 0 && entryTriggered {
				runtimeState.ConfirmCount++
				if runtimeState.ConfirmCount >= config.ConfirmBars {
					targetWeight = math.Min(config.ProbeWeight, maxPositionWeight)
					runtimeState.PositionState = PositionProbeLong
					runtimeState.EntryPrice = price
					runtimeState.HighestClose = price
					reason = "cyclebreak_probe_breakout"
				}
			} else {
				runtimeState.ConfirmCount = 0
			}
		case PositionProbeLong, PositionTrendLong, PositionMaxLong:
			holdCap := maxPositionWeight
			if runtimeState.RunnerActive {
				holdCap = math.Max(holdCap, config.MinRunnerWeight)
			}
			targetWeight = math.Min(math.Max(runtimeState.LastTargetWeight, config.ProbeWeight), holdCap)
			if runtimeState.RunnerActive && targetWeight < config.MinRunnerWeight {
				targetWeight = config.MinRunnerWeight
			}
			if softDerisk {
				runtimeState.SoftBreakCount++
			} else if runtimeState.SoftBreakCount > 0 {
				runtimeState.SoftBreakCount--
			}
			if softDerisk && runtimeState.SoftBreakCount >= config.SoftBreakConfirmBars {
				if runtimeState.RunnerActive {
					targetWeight = math.Min(math.Max(config.TrendWeight, config.MinRunnerWeight), holdCap)
					if runtimeState.PositionState == PositionMaxLong {
						runtimeState.PositionState = PositionTrendLong
					}
					reason = "cyclebreak_runner_soft_derisk"
				} else {
					targetWeight = math.Min(config.ProbeWeight, maxPositionWeight)
					runtimeState.PositionState = PositionProbeLong
					reason = "cyclebreak_channel_derisk"
				}
				runtimeState.AddConfirmCount = 0
			} else if addTriggered {
				runtimeState.AddConfirmCount++
				if runtimeState.AddConfirmCount >= config.ConfirmBars {
					targetWeight = math.Min(config.TrendWeight, maxPositionWeight)
					runtimeState.PositionState = PositionTrendLong
					reason = "cyclebreak_add_breakout"
					if addBreakoutZ >= config.AddBufferZ+1.0 && maxPositionWeight > config.TrendWeight {
						targetWeight = maxPositionWeight
						runtimeState.PositionState = PositionMaxLong
						reason = "cyclebreak_max_breakout"
					}
				}
			} else {
				runtimeState.AddConfirmCount = 0
				if targetWeight < runtimeState.LastTargetWeight {
					reason = "cyclebreak_cycle_derisk"
				} else {
					reason = "cyclebreak_hold_long"
				}
			}
		default:
			runtimeState.PositionState = PositionFlat
		}
	}

	orders, orderUSD, actualOrderUSD := buildOrders(input.Portfolio, price, totalEquity, currentWeight, targetWeight, exitTriggered, config, params.SpawnPoint, reason)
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
			"cycle_day":                    cycleDay,
			"cycle_top_risk":               rawTopRisk,
			"cycle_bottom_score":           rawBottomScore,
			"cycle_effective_top_risk":     effectiveTopRisk,
			"cycle_effective_bottom_score": effectiveBottomScore,
			"cycle_regime":                 cycleRegime,
			"cycle_mismatch_count":         runtimeState.CycleMismatchCount,
			"reversal_channel":             reversalChannel,
			"entry_channel":                entryChannel,
			"add_channel":                  addChannel,
			"exit_channel":                 exitChannel,
			"hard_exit_channel":            hardExitChannel,
			"reversal_breakout_z":          reversalBreakoutZ,
			"breakout_z":                   breakoutZ,
			"add_breakout_z":               addBreakoutZ,
			"exit_log":                     exitLog,
			"hard_exit_log":                hardExitLog,
			"sigma":                        sigma,
			"fast_ema":                     fastEMA,
			"slow_ema":                     slowEMA,
			"fast_slope":                   fastSlope,
			"slow_slope":                   slowSlope,
			"drawdown_from_high":           drawdownFromHigh,
			"runner_active":                runtimeState.RunnerActive,
			"runner_activated":             runnerActivated,
			"runner_trailing_stop_pct":     runnerTrail,
			"soft_break_count":             runtimeState.SoftBreakCount,
			"bottom_reversal_triggered":    bottomReversalTriggered,
			"continuation_add_triggered":   continuationAddTriggered,
			"channel_derisk":               channelDerisk,
			"top_derisk":                   topDerisk,
			"soft_derisk":                  softDerisk,
			"hard_channel_break":           hardChannelBreak,
			"trend_break":                  trendBreak,
			"runner_trailing_exit":         runnerTrailingExit,
			"exit_triggered":               exitTriggered,
			"order_usd":                    quant.RoundToUSDT(orderUSD),
			"actual_order_usd":             quant.RoundToUSDT(actualOrderUSD),
			"decision_count":               runtimeState.DecisionCount,
		},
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
	return maxPeriod(config.ReversalN, config.EntryN, config.AddN, config.ExitN, config.HardExitN, config.VolN, config.SlowEMAN) + 2
}
