package trendvol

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

	currentWeight := (input.Portfolio.FloatBTC * price) / totalEquity
	currentWeight = quant.ClipFloat64(currentWeight, 0, 1)

	emaFast := quant.EMA(input.Closes, config.FastN)
	emaSlow := quant.EMA(input.Closes, config.SlowN)
	trendLogRatio := safeLogRatio(emaFast, emaSlow)

	sigma := math.Max(stdDevLogReturns(input.Closes, config.VolN), config.SigmaFloor)
	trendStrength := 0.0
	if sigma > 0 {
		trendStrength = trendLogRatio / math.Max(sigma, 1e-9)
	}

	shortSigma := stdDevLogReturns(input.Closes, config.VolShortN)
	longSigma := stdDevLogReturns(input.Closes, config.VolLongN)
	volatilityRatio := 1.0
	if shortSigma > 0 && longSigma > 0 {
		volatilityRatio = quant.ClipFloat64(shortSigma/math.Max(longSigma, 1e-9), 0.1, 5.0)
	}

	trendActivation := logistic(config.SigmoidK * (trendStrength - config.TrendActivation))
	volScale := quant.ClipFloat64(config.SigmaTarget/math.Max(sigma, config.SigmaFloor), 0, 1)
	targetRaw := config.MaxWeightCap * trendActivation * volScale
	targetWeight := targetRaw
	if volatilityRatio >= config.VolRatioCut && trendStrength < 0 {
		targetWeight = math.Min(targetRaw, config.CrashWeightCap)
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
					Reason:     "trendvol_target_rebalance",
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
					Reason:   "trendvol_target_rebalance",
				})
			}
		}
	}

	runtimeState.LastProcessedBarMS = nowMS
	runtimeState.LastTargetWeight = targetWeight
	runtimeState.LastTrendStrength = trendStrength
	runtimeState.LastVolatilityRatio = volatilityRatio
	runtimeState.DecisionCount++

	return quant.StrategyOutput{
		Orders:           orders,
		RuntimeStateNext: runtimeState.ToMap(),
		Diagnostics: map[string]any{
			"total_equity":       totalEquity,
			"current_weight":     currentWeight,
			"target_weight":      targetWeight,
			"delta_weight":       deltaWeight,
			"trend_log_ratio":    trendLogRatio,
			"trend_strength":     trendStrength,
			"sigma":              sigma,
			"volatility_ratio":   volatilityRatio,
			"order_usd":          quant.RoundToUSDT(orderUSD),
			"actual_order_usd":   quant.RoundToUSDT(actualOrderUSD),
			"decision_count":     runtimeState.DecisionCount,
			"available_cash_pct": input.Portfolio.USDTBalance / totalEquity,
		},
	}
}

func requiredBars(config Config) int {
	return maxInt(config.FastN, config.SlowN, config.VolN, config.VolShortN, config.VolLongN) + 1
}
