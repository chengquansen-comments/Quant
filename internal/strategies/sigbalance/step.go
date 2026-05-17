package sigbalance

import (
	"math"

	"quantsaas/internal/quant"
)

const minimumBarsRequired = 256

func Step(input quant.StrategyInput, params Params) quant.StrategyOutput {
	if len(input.Closes) < minimumBarsRequired || len(input.Timestamps) == 0 || len(input.Closes) != len(input.Timestamps) {
		return quant.StrategyOutput{
			RuntimeStateNext: DecodeRuntimeState(input.RuntimeState).ToMap(),
		}
	}

	chromosome := quant.ClampChromosome(params.Chromosome)
	runtimeState := DecodeRuntimeState(input.RuntimeState)
	price := input.Closes[len(input.Closes)-1]
	nowMS := input.NowMS
	if nowMS == 0 {
		nowMS = input.Timestamps[len(input.Timestamps)-1]
	}

	totalEquity := input.Portfolio.USDTBalance +
		(input.Portfolio.DeadBTC+input.Portfolio.FloatBTC+input.Portfolio.ColdSealedBTC)*price
	if totalEquity <= 0 {
		return quant.StrategyOutput{
			RuntimeStateNext: runtimeState.ToMap(),
		}
	}

	reserveFloor := chromosome.MicroReservePct * totalEquity
	spendableUSDT := math.Max(0, input.Portfolio.USDTBalance-reserveFloor)
	currentMicroWeight := 0.0
	if totalEquity > 0 {
		currentMicroWeight = (input.Portfolio.FloatBTC * price) / totalEquity
	}

	marketState := quant.ComputeMarketState(quant.MarketStateInput{
		Closes:       input.Closes,
		CurrentPrice: price,
		SigmaFloor:   chromosome.SigmaFloor,
	})

	daysSinceLastMacroBuy := daysSince(runtimeState.LastMacroBuyMS, nowMS, input.Timestamps[0])
	macroDecision := computeMacroIntent(quant.MacroDecisionInput{
		SpendableUSDT:         spendableUSDT,
		TotalEquity:           totalEquity,
		DaysSinceLastMacroBuy: daysSinceLastMacroBuy,
		State:                 marketState,
		DistanceZ:             marketState.DistanceZ,
		MonthlyInjectUSDT:     params.SpawnPoint.Policy.MonthlyInjectUSDT,
		ForceDeployPct:        params.SpawnPoint.Policy.ForceDeployPct,
		MacroBaseOrderPct:     chromosome.MacroBaseOrderPct,
		MacroDiscountZ:        chromosome.MacroDiscountZ,
		MacroBearOrderBoost:   chromosome.MacroBearOrderBoost,
		MacroPanicOrderBoost:  chromosome.MacroPanicOrderBoost,
		MacroCadenceDays:      chromosome.MacroCadenceDays,
		MacroMaxIdleDays:      chromosome.MacroMaxIdleDays,
		MinOrderUSDT:          params.SpawnPoint.Risk.MinOrderUSDT,
	})

	remainingSpendable := spendableUSDT
	orders := make([]quant.TradeIntent, 0, 2)
	if macroDecision.ShouldBuy {
		remainingSpendable = math.Max(0, remainingSpendable-macroDecision.OrderUSDT)
		orders = append(orders, quant.TradeIntent{
			Engine:     "MACRO",
			Action:     "BUY",
			LotType:    quant.SpotLotTypeDeadStack,
			AmountUSDT: macroDecision.OrderUSDT,
			Reason:     macroDecision.Reason,
		})
		runtimeState.LastMacroBuyMS = nowMS
		runtimeState.LastMacroBuyPrice = price
	}

	microDecision := computeMicroIntent(quant.MicroDecisionInput{
		Closes:                   input.Closes,
		CurrentPrice:             price,
		CurrentWeight:            currentMicroWeight,
		TotalEquity:              totalEquity,
		SigmaFloor:               chromosome.SigmaFloor,
		Beta:                     chromosome.Beta,
		Gamma:                    chromosome.Gamma,
		SignalWeightMeanRev:      chromosome.SignalWeightMeanRev,
		SignalWeightTrend:        chromosome.SignalWeightTrend,
		SignalWeightAccel:        chromosome.SignalWeightAccel,
		BetaMultiplier:           marketState.BetaMultiplier,
		IsQuiet:                  marketState.IsQuiet,
		DeltaWeightThreshold:     chromosome.MicroDeltaWeightThreshold,
		VolatilityRatioThreshold: chromosome.MicroVolRatioThreshold,
		MinOrderUSDT:             params.SpawnPoint.Risk.MinOrderUSDT,
	})

	lotTransitions := make([]quant.LotTransitionIntent, 0, 2)
	releasedBTC := 0.0

	switch {
	case microDecision.OrderUSD > 0:
		buyUSDT := math.Min(microDecision.OrderUSD, remainingSpendable)
		buyUSDT = quant.RoundToUSDT(buyUSDT)
		if buyUSDT >= params.SpawnPoint.Risk.MinOrderUSDT {
			orders = append(orders, quant.TradeIntent{
				Engine:     "MICRO",
				Action:     "BUY",
				LotType:    quant.SpotLotTypeFloating,
				AmountUSDT: buyUSDT,
				Reason:     "sigmoid_rebalance",
			})
			remainingSpendable = math.Max(0, remainingSpendable-buyUSDT)
		}
	case microDecision.OrderUSD < 0 && price > 0:
		desiredSellBTC := math.Abs(microDecision.OrderUSD) / price
		release := computeDeadRelease(
			input.Lots,
			nowMS,
			input.Portfolio.FloatBTC,
			desiredSellBTC,
			marketState,
			marketState.DistanceZ,
			chromosome,
		)
		lotTransitions = append(lotTransitions, release.Transitions...)
		releasedBTC = release.ReleasedBTC

		sellQty := math.Min(desiredSellBTC, release.AvailableFloatBTC)
		if sellQty > 0 {
			orders = append(orders, quant.TradeIntent{
				Engine:   "MICRO",
				Action:   "SELL",
				LotType:  quant.SpotLotTypeFloating,
				QtyAsset: roundToAsset(sellQty),
				Reason:   "sigmoid_rebalance",
			})
		}
	}

	runtimeState.LastProcessedBarMS = nowMS
	runtimeState.LastMarketState = marketState.State
	runtimeState.DecisionCount++

	return quant.StrategyOutput{
		Orders:           orders,
		LotTransitions:   lotTransitions,
		RuntimeStateNext: runtimeState.ToMap(),
		Diagnostics: map[string]any{
			"market_state":          marketState.State,
			"total_equity":          totalEquity,
			"spendable_usdt":        spendableUSDT,
			"remaining_spendable":   remainingSpendable,
			"current_micro_weight":  currentMicroWeight,
			"distance_z":            marketState.DistanceZ,
			"volatility_ratio":      microDecision.VolatilityRatio,
			"micro_signal":          microDecision.Signal,
			"micro_target_weight":   microDecision.TargetWeight,
			"micro_theoretical_usd": microDecision.TheoreticalUSD,
			"micro_order_usd":       microDecision.OrderUSD,
			"released_btc":          releasedBTC,
			"decision_count":        runtimeState.DecisionCount,
		},
	}
}

func daysSince(lastMS, nowMS, fallbackStartMS int64) int {
	if nowMS <= 0 {
		return 0
	}

	start := lastMS
	if start <= 0 {
		start = fallbackStartMS
	}
	if start <= 0 || nowMS <= start {
		return 0
	}
	return int((nowMS - start) / 86_400_000)
}

func roundToAsset(v float64) float64 {
	return math.Round(v*1_000_000) / 1_000_000
}
