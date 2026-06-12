package donchian

import (
	"math"

	"quantsaas/internal/quant"
)

func Step(input quant.StrategyInput, params Params) quant.StrategyOutput {
	config := ClampConfig(params.Config)
	runtimeState := DecodeRuntimeState(input.RuntimeState)
	if len(input.Closes) < requiredBars(config) || len(input.Timestamps) == 0 || len(input.Closes) != len(input.Timestamps) {
		return quant.StrategyOutput{
			RuntimeStateNext: runtimeState.ToMap(),
		}
	}

	price := input.Closes[len(input.Closes)-1]
	nowMS := input.NowMS
	if nowMS == 0 {
		nowMS = input.Timestamps[len(input.Timestamps)-1]
	}
	if price <= 0 {
		return quant.StrategyOutput{
			RuntimeStateNext: runtimeState.ToMap(),
		}
	}

	totalEquity := input.Portfolio.USDTBalance +
		(input.Portfolio.DeadBTC+input.Portfolio.FloatBTC+input.Portfolio.ColdSealedBTC)*price
	if totalEquity <= 0 {
		return quant.StrategyOutput{
			RuntimeStateNext: runtimeState.ToMap(),
		}
	}

	currentWeight := quant.ClipFloat64((input.Portfolio.FloatBTC*price)/totalEquity, 0, 1)
	entryChannel := highestPrevious(input.Closes, config.EntryN)
	exitChannel := lowestPrevious(input.Closes, config.ExitN)
	breakoutLog := safeLogRatio(price, entryChannel)
	exitLog := safeLogRatio(price, exitChannel)
	sigma := math.Max(stdDevLogReturns(input.Closes, config.VolN), config.SigmaFloor)
	breakoutZ := 0.0
	exitCushionZ := 0.0
	if sigma > 0 {
		breakoutZ = breakoutLog / math.Max(sigma, 1e-9)
		exitCushionZ = exitLog / math.Max(sigma, 1e-9)
	}

	active := runtimeState.ActiveBreakout
	confirmCount := runtimeState.ConfirmCount
	cooldownRemaining := runtimeState.CooldownRemaining
	exitTriggered := active && exitLog < 0
	breakoutTriggered := breakoutZ > config.BreakoutBufferZ

	if exitTriggered {
		active = false
		confirmCount = 0
		cooldownRemaining = config.CooldownBars
	} else if !active {
		if cooldownRemaining > 0 {
			cooldownRemaining--
			confirmCount = 0
		} else if breakoutTriggered {
			confirmCount++
			if confirmCount >= config.ConfirmBars {
				active = true
			}
		} else {
			confirmCount = 0
		}
	}

	volScale := quant.ClipFloat64(config.SigmaTarget/math.Max(sigma, config.SigmaFloor), 0, 1)
	breakoutStrength := quant.ClipFloat64(breakoutZ-config.BreakoutBufferZ, 0, 3)
	activeStrength := breakoutStrength
	if active {
		activeStrength = quant.ClipFloat64(math.Max(breakoutZ-config.BreakoutBufferZ, exitCushionZ), 0, 3)
	}
	targetWeight := config.CashWeight
	if active {
		targetWeight = (config.BaseWeight + config.StrengthScale*activeStrength) * volScale
	}
	targetWeight = quant.ClipFloat64(targetWeight, 0, config.MaxWeightCap)

	deltaWeight := targetWeight - currentWeight
	orderUSD := 0.0
	actualOrderUSD := 0.0
	orders := make([]quant.TradeIntent, 0, 1)
	minOrder := params.SpawnPoint.Risk.MinOrderUSDT
	if minOrder <= 0 {
		minOrder = quant.DefaultMinOrderUSDT
	}

	if math.Abs(deltaWeight) >= config.RebalanceBand {
		stepDeltaWeight := quant.ClipFloat64(deltaWeight, -config.MaxWeightStep, config.MaxWeightStep)
		orderUSD = stepDeltaWeight * totalEquity
		switch {
		case orderUSD > 0:
			buyUSDT := math.Min(orderUSD, input.Portfolio.USDTBalance)
			buyUSDT = quant.RoundToUSDT(buyUSDT)
			if buyUSDT >= minOrder {
				actualOrderUSD = buyUSDT
				orders = append(orders, quant.TradeIntent{
					Engine:     "MICRO",
					Action:     "BUY",
					LotType:    quant.SpotLotTypeFloating,
					AmountUSDT: buyUSDT,
					Reason:     "donchian_breakout_rebalance",
				})
			}
		case orderUSD < 0:
			desiredSellBTC := math.Abs(orderUSD) / price
			sellQty := math.Min(desiredSellBTC, input.Portfolio.FloatBTC)
			sellQty = roundToAsset(sellQty)
			if sellQty > 0 && sellQty*price >= minOrder {
				actualOrderUSD = -(sellQty * price)
				orders = append(orders, quant.TradeIntent{
					Engine:   "MICRO",
					Action:   "SELL",
					LotType:  quant.SpotLotTypeFloating,
					QtyAsset: sellQty,
					Reason:   "donchian_breakout_rebalance",
				})
			}
		}
	}

	runtimeState.LastProcessedBarMS = nowMS
	runtimeState.ActiveBreakout = active
	runtimeState.ConfirmCount = confirmCount
	runtimeState.CooldownRemaining = cooldownRemaining
	runtimeState.LastTargetWeight = targetWeight
	runtimeState.LastBreakoutZ = breakoutZ
	runtimeState.LastSigma = sigma
	runtimeState.DecisionCount++

	return quant.StrategyOutput{
		Orders:           orders,
		RuntimeStateNext: runtimeState.ToMap(),
		Diagnostics: map[string]any{
			"total_equity":       totalEquity,
			"current_weight":     currentWeight,
			"target_weight":      targetWeight,
			"delta_weight":       deltaWeight,
			"entry_channel":      entryChannel,
			"exit_channel":       exitChannel,
			"breakout_log":       breakoutLog,
			"exit_log":           exitLog,
			"breakout_z":         breakoutZ,
			"exit_cushion_z":     exitCushionZ,
			"active_strength":    activeStrength,
			"sigma":              sigma,
			"vol_scale":          volScale,
			"active_breakout":    active,
			"confirm_count":      confirmCount,
			"cooldown_remaining": cooldownRemaining,
			"order_usd":          quant.RoundToUSDT(orderUSD),
			"actual_order_usd":   quant.RoundToUSDT(actualOrderUSD),
			"decision_count":     runtimeState.DecisionCount,
			"available_cash_pct": input.Portfolio.USDTBalance / totalEquity,
		},
	}
}

func requiredBars(config Config) int {
	return maxPeriod(config.EntryN, config.ExitN, config.VolN) + 1
}
