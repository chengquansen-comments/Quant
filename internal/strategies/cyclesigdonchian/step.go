package cyclesigdonchian

import (
	"encoding/json"
	"math"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclesig"
	"quantsaas/internal/strategies/donchian"
)

func Step(input quant.StrategyInput, params Params) quant.StrategyOutput {
	params = normalizeParams(params)
	nowMS := input.NowMS
	if nowMS == 0 && len(input.Timestamps) > 0 {
		nowMS = input.Timestamps[len(input.Timestamps)-1]
	}

	sigInput := input
	sigInput.RuntimeState = mapFromAny(input.RuntimeState["sigbalance_state"])
	sigOutput := cyclesig.Step(sigInput, cyclesig.Params{
		Chromosome: params.Chromosome,
		Cycle:      params.Cycle,
		SpawnPoint: params.SpawnPoint,
	})

	phase := stringFromAny(sigOutput.Diagnostics["cycle_phase"])
	adjustedDonchian := adjustDonchianForCycle(params.Donchian, phase)
	donInput := input
	donInput.RuntimeState = mapFromAny(input.RuntimeState["donchian_state"])
	donOutput := donchian.Step(donInput, donchian.Params{
		Config:     adjustedDonchian,
		SpawnPoint: params.SpawnPoint,
	})

	sigMacroOrders, sigMicroOrders := splitCycleSigOrders(sigOutput.Orders)
	donOrders := annotateDonchianOrders(donOutput.Orders, phase)
	microSource := "sigbalance"
	microSuppressed := false
	microOrders := sigMicroOrders
	if len(donOrders) > 0 {
		microSource = "donchian"
		microSuppressed = len(sigMicroOrders) > 0
		microOrders = donOrders
	}

	orders := make([]quant.TradeIntent, 0, len(sigMacroOrders)+len(microOrders))
	orders = append(orders, sigMacroOrders...)
	orders = append(orders, microOrders...)
	orders = capBuyOrders(orders, input.Portfolio.USDTBalance, params.SpawnPoint.Risk.MinOrderUSDT)

	diagnostics := mergeDiagnostics(sigOutput.Diagnostics, donOutput.Diagnostics, phase, microSource, microSuppressed, adjustedDonchian)
	runtimeState := map[string]any{
		"sigbalance_state":       cloneMap(sigOutput.RuntimeStateNext),
		"donchian_state":         cloneMap(donOutput.RuntimeStateNext),
		"last_processed_bar_ms":  nowMS,
		"last_cycle_phase":       phase,
		"decision_count":         intFromAny(input.RuntimeState["decision_count"]) + 1,
		"last_hybrid_micro_side": microSource,
	}

	return quant.StrategyOutput{
		Orders:           orders,
		LotTransitions:   sigOutput.LotTransitions,
		RuntimeStateNext: runtimeState,
		Diagnostics:      diagnostics,
	}
}

func normalizeParams(params Params) Params {
	defaults := DefaultParams()
	if params.Chromosome == (quant.Chromosome{}) {
		params.Chromosome = defaults.Chromosome
	}
	params.Chromosome = quant.ClampChromosome(params.Chromosome)
	params.Donchian = donchian.ClampConfig(params.Donchian)
	params.Cycle = cyclesig.NormalizeCycleConfig(params.Cycle)
	if params.SpawnPoint == (quant.SpawnPoint{}) {
		params.SpawnPoint = defaults.SpawnPoint
	}
	if params.SpawnPoint.Risk.MinOrderUSDT <= 0 {
		params.SpawnPoint.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
	}
	return params
}

func adjustDonchianForCycle(config donchian.Config, phase string) donchian.Config {
	c := donchian.ClampConfig(config)
	switch phase {
	case cyclesig.PhaseBottomAccumulation:
		c.BreakoutBufferZ *= 0.75
		c.BaseWeight *= 1.10
		c.CashWeight *= 0.75
		c.MaxWeightCap = math.Max(c.MaxWeightCap, 0.85)
		c.MaxWeightStep *= 1.10
		c.CooldownBars = scaleIntFloor(c.CooldownBars, 0.50)
	case cyclesig.PhaseTopDistribution:
		c.BreakoutBufferZ = math.Max(c.BreakoutBufferZ, 0.75)
		c.BaseWeight *= 0.50
		c.CashWeight = math.Max(c.CashWeight, 0.25)
		c.MaxWeightCap *= 0.45
		c.MaxWeightStep *= 0.60
		c.ExitN = scaleIntFloor(c.ExitN, 0.70)
	case cyclesig.PhasePostTopDefense:
		c.BreakoutBufferZ = math.Max(c.BreakoutBufferZ, 0.50)
		c.BaseWeight *= 0.65
		c.CashWeight = math.Max(c.CashWeight, 0.25)
		c.MaxWeightCap *= 0.55
		c.MaxWeightStep *= 0.70
		c.ExitN = scaleIntFloor(c.ExitN, 0.80)
	}
	return donchian.ClampConfig(c)
}

func splitCycleSigOrders(orders []quant.TradeIntent) ([]quant.TradeIntent, []quant.TradeIntent) {
	macroOrders := make([]quant.TradeIntent, 0, len(orders))
	microOrders := make([]quant.TradeIntent, 0, len(orders))
	for _, order := range orders {
		if order.Engine == "MACRO" || order.LotType == quant.SpotLotTypeDeadStack {
			macroOrders = append(macroOrders, order)
			continue
		}
		microOrders = append(microOrders, order)
	}
	return macroOrders, microOrders
}

func annotateDonchianOrders(orders []quant.TradeIntent, phase string) []quant.TradeIntent {
	if len(orders) == 0 {
		return nil
	}
	out := make([]quant.TradeIntent, 0, len(orders))
	for _, order := range orders {
		if order.Metadata == nil {
			order.Metadata = map[string]any{}
		} else {
			order.Metadata = cloneMap(order.Metadata)
		}
		order.Metadata["cycle_phase"] = phase
		order.Metadata["overlay"] = StrategyID
		if order.Reason != "" {
			order.Reason = "cycle_adjusted_" + order.Reason
		}
		out = append(out, order)
	}
	return out
}

func capBuyOrders(orders []quant.TradeIntent, availableUSDT, minOrderUSDT float64) []quant.TradeIntent {
	if len(orders) == 0 {
		return nil
	}
	if minOrderUSDT <= 0 {
		minOrderUSDT = quant.DefaultMinOrderUSDT
	}
	remaining := math.Max(0, availableUSDT)
	out := make([]quant.TradeIntent, 0, len(orders))
	for _, order := range orders {
		if order.Action != "BUY" {
			out = append(out, order)
			continue
		}
		spend := quant.RoundToUSDT(math.Min(order.AmountUSDT, remaining))
		if spend < minOrderUSDT {
			continue
		}
		order.AmountUSDT = spend
		remaining = math.Max(0, remaining-spend)
		out = append(out, order)
	}
	return out
}

func mergeDiagnostics(
	sig map[string]any,
	don map[string]any,
	phase string,
	microSource string,
	microSuppressed bool,
	adjustedDonchian donchian.Config,
) map[string]any {
	out := make(map[string]any, len(sig)+len(don)+10)
	for key, value := range sig {
		out[key] = value
		out["sigbalance_"+key] = value
	}
	for key, value := range don {
		out["donchian_"+key] = value
	}
	out["cycle_phase"] = phase
	out["hybrid_micro_source"] = microSource
	out["hybrid_sig_micro_suppressed"] = microSuppressed
	out["cycle_adjusted_donchian_max_weight_cap"] = adjustedDonchian.MaxWeightCap
	out["cycle_adjusted_donchian_breakout_buffer_z"] = adjustedDonchian.BreakoutBufferZ
	out["cycle_adjusted_donchian_exit_n"] = adjustedDonchian.ExitN
	return out
}

func mapFromAny(v any) map[string]any {
	switch t := v.(type) {
	case map[string]any:
		return cloneMap(t)
	case nil:
		return map[string]any{}
	default:
		bytes, err := json.Marshal(t)
		if err != nil {
			return map[string]any{}
		}
		var out map[string]any
		if err := json.Unmarshal(bytes, &out); err != nil {
			return map[string]any{}
		}
		return out
	}
}

func cloneMap(in map[string]any) map[string]any {
	out := make(map[string]any, len(in))
	for key, value := range in {
		out[key] = value
	}
	return out
}

func stringFromAny(v any) string {
	switch t := v.(type) {
	case string:
		return t
	default:
		return cyclesig.PhaseExpansion
	}
}

func intFromAny(v any) int {
	switch t := v.(type) {
	case int:
		return t
	case int64:
		return int(t)
	case float64:
		return int(t)
	case json.Number:
		i, _ := t.Int64()
		return int(i)
	default:
		return 0
	}
}

func scaleIntFloor(value int, multiplier float64) int {
	if value <= 0 {
		return 0
	}
	return int(math.Max(1, math.Floor(float64(value)*multiplier)))
}
