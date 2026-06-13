package pricecycleml

import (
	"math"

	"quantsaas/internal/quant"
)

func Step(input quant.StrategyInput, params Params) quant.StrategyOutput {
	config := ClampConfig(params.Config)
	runtimeState := DecodeRuntimeState(input.RuntimeState)
	priceBars := priceBarsFromInput(input)
	if len(priceBars) < requiredBars(config) {
		return quant.StrategyOutput{RuntimeStateNext: runtimeState.ToMap()}
	}
	nowMS := input.NowMS
	if nowMS == 0 {
		nowMS = priceBars[len(priceBars)-1].OpenTime
	}
	if priceBars[len(priceBars)-1].OpenTime == 0 {
		priceBars = clonePriceBars(priceBars)
		priceBars[len(priceBars)-1].OpenTime = nowMS
	}
	feature := buildFeatures(priceBars, config)
	price := feature.Price
	if price <= 0 {
		return quant.StrategyOutput{RuntimeStateNext: runtimeState.ToMap()}
	}
	totalEquity := input.Portfolio.USDTBalance +
		(input.Portfolio.DeadBTC+input.Portfolio.FloatBTC+input.Portfolio.ColdSealedBTC)*price
	if totalEquity <= 0 {
		return quant.StrategyOutput{RuntimeStateNext: runtimeState.ToMap()}
	}
	currentWeight := quant.ClipFloat64((input.Portfolio.FloatBTC*price)/totalEquity, 0, 1)
	rule := EvaluateRuleLayer(feature, config, currentWeight)
	tcn := scoreLayerFromRuntime(input.RuntimeState, "tcn_scores")
	patch := scoreLayerFromRuntime(input.RuntimeState, "patchtst_scores")
	ensemble := BuildEnsemble(rule, tcn, patch, feature, config, currentWeight)

	orders, orderUSD, actualOrderUSD := buildOrders(input.Portfolio, price, totalEquity, currentWeight, ensemble.TargetPosition, config, params.SpawnPoint, "pricecycleml_rebalance")
	runtimeState.LastProcessedBarMS = nowMS
	runtimeState.LastTargetWeight = ensemble.TargetPosition
	runtimeState.LastRegime = ensemble.Regime
	runtimeState.DecisionCount++

	return quant.StrategyOutput{
		Orders:           orders,
		RuntimeStateNext: runtimeState.ToMap(),
		Diagnostics: map[string]any{
			"total_equity":                      totalEquity,
			"current_weight":                    currentWeight,
			"target_position":                   ensemble.TargetPosition,
			"regime":                            ensemble.Regime,
			"rule_buy_score":                    rule.BuyScore,
			"rule_sell_score":                   rule.SellScore,
			"rule_trend_score":                  rule.TrendScore,
			"rule_drawdown_risk_score":          rule.DrawdownRiskScore,
			"rule_target_position":              rule.TargetPosition,
			"tcn_available":                     tcn.Available,
			"tcn_buy_score":                     tcn.BuyScore,
			"tcn_sell_score":                    tcn.SellScore,
			"tcn_trend_score":                   tcn.TrendScore,
			"tcn_drawdown_risk_score":           tcn.DrawdownRiskScore,
			"patch_available":                   patch.Available,
			"patch_buy_score":                   patch.BuyScore,
			"patch_sell_score":                  patch.SellScore,
			"patch_trend_score":                 patch.TrendScore,
			"patch_drawdown_risk_score":         patch.DrawdownRiskScore,
			"final_buy_score":                   ensemble.FinalBuyScore,
			"final_sell_score":                  ensemble.FinalSellScore,
			"final_trend_score":                 ensemble.FinalTrendScore,
			"final_drawdown_risk_score":         ensemble.FinalDrawdownRiskScore,
			"ensemble_rule_weight":              ensemble.RuleWeight,
			"ensemble_tcn_weight":               ensemble.TCNWeight,
			"ensemble_patchtst_weight":          ensemble.PatchTSTWeight,
			"price":                             price,
			"return_90d":                        feature.Return90D,
			"return_180d":                       feature.Return180D,
			"return_365d":                       feature.Return365D,
			"drawdown_from_cumulative_ath":      feature.DrawdownFromCumulativeATH,
			"drawdown_from_rolling_ath_365d":    feature.DrawdownFromRollingATH365D,
			"rebound_from_rolling_low_365d":     feature.ReboundFromRollingLow365D,
			"days_since_halving":                feature.DaysSinceHalving,
			"estimated_days_to_next_halving":    feature.EstimatedDaysToNextHalving,
			"top_preheat_window":                feature.TopPreheatWindowFlag,
			"top_core_window":                   feature.TopCoreWindowFlag,
			"bottom_preheat_window":             feature.BottomPreheatWindowFlag,
			"bottom_core_window":                feature.BottomCoreWindowFlag,
			"pre_halving_bottom_core_window":    feature.PreHalvingBottomCoreFlag,
			"sma_200d":                          feature.SMA200D,
			"sma_20w":                           feature.SMA20W,
			"sma_50w":                           feature.SMA50W,
			"sma_200d_slope":                    feature.SMA200DSlope,
			"sma_20w_slope":                     feature.SMA20WSlope,
			"order_usd":                         quant.RoundToUSDT(orderUSD),
			"actual_order_usd":                  quant.RoundToUSDT(actualOrderUSD),
			"decision_count":                    runtimeState.DecisionCount,
			"allowed_raw_columns":               []string{"date", "open", "high", "low", "close"},
			"ignored_non_price_external_inputs": true,
		},
	}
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
	switch {
	case orderUSD > 0:
		stepOrderUSD := math.Min(orderUSD, config.MaxWeightStep*totalEquity)
		buyUSDT := math.Min(stepOrderUSD, portfolio.USDTBalance)
		buyUSDT = quant.RoundToUSDT(buyUSDT)
		if buyUSDT < minOrder {
			return nil, orderUSD, actualOrderUSD
		}
		actualOrderUSD = buyUSDT
		return []quant.TradeIntent{{
			Engine:     "MICRO",
			Action:     "BUY",
			LotType:    quant.SpotLotTypeFloating,
			AmountUSDT: buyUSDT,
			Reason:     reason,
		}}, orderUSD, actualOrderUSD
	case orderUSD < 0:
		stepOrderUSD := math.Max(orderUSD, -config.MaxWeightStep*totalEquity)
		desiredSellBTC := math.Abs(stepOrderUSD) / price
		sellQty := math.Min(desiredSellBTC, portfolio.FloatBTC)
		sellQty = roundToAsset(sellQty)
		if sellQty <= 0 || sellQty*price < minOrder {
			return nil, orderUSD, actualOrderUSD
		}
		actualOrderUSD = -(sellQty * price)
		return []quant.TradeIntent{{
			Engine:   "MICRO",
			Action:   "SELL",
			LotType:  quant.SpotLotTypeFloating,
			QtyAsset: sellQty,
			Reason:   reason,
		}}, orderUSD, actualOrderUSD
	default:
		return nil, orderUSD, actualOrderUSD
	}
}

func scoreLayerFromRuntime(snapshot map[string]any, key string) LayerScores {
	raw, ok := snapshot[key]
	if !ok {
		return LayerScores{}
	}
	values, ok := raw.(map[string]any)
	if !ok {
		return LayerScores{}
	}
	score := LayerScores{
		BuyScore:          quant.ClipFloat64(float64FromAny(values["buy_score"]), 0, 100),
		SellScore:         quant.ClipFloat64(float64FromAny(values["sell_score"]), 0, 100),
		TrendScore:        quant.ClipFloat64(float64FromAny(values["trend_score"]), 0, 100),
		DrawdownRiskScore: quant.ClipFloat64(float64FromAny(values["drawdown_risk_score"]), 0, 100),
		Confidence:        quant.ClipFloat64(float64FromAny(values["confidence"]), 0, 1),
		Available:         boolFromAny(values["available"]),
	}
	if score.Confidence == 0 && score.Available {
		score.Confidence = 1
	}
	return score
}

func boolFromAny(v any) bool {
	switch t := v.(type) {
	case bool:
		return t
	default:
		return false
	}
}

func requiredBars(config Config) int {
	return maxInt(config.SMA50W, config.SMA200D, 365, config.ATR30D, config.MACDSlow+config.MACDSignal) + 2
}

func maxInt(values ...int) int {
	out := 0
	for _, value := range values {
		if value > out {
			out = value
		}
	}
	return out
}

func clonePriceBars(values []quant.PriceBar) []quant.PriceBar {
	out := make([]quant.PriceBar, len(values))
	copy(out, values)
	return out
}
