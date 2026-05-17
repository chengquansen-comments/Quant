package quant

type MacroDecisionInput struct {
	SpendableUSDT         float64
	TotalEquity           float64
	DaysSinceLastMacroBuy int
	State                 MarketState
	DistanceZ             float64
	MonthlyInjectUSDT     float64
	ForceDeployPct        float64
	MacroBaseOrderPct     float64
	MacroDiscountZ        float64
	MacroBearOrderBoost   float64
	MacroPanicOrderBoost  float64
	MacroCadenceDays      int
	MacroMaxIdleDays      int
	MinOrderUSDT          float64
}

type MacroDecisionOutput struct {
	ShouldBuy bool    `json:"should_buy"`
	OrderUSDT float64 `json:"order_usdt"`
	Reason    string  `json:"reason"`
	LotType   string  `json:"lot_type"`
}

func ComputeMacroDecision(input MacroDecisionInput) MacroDecisionOutput {
	if input.SpendableUSDT <= 0 || input.TotalEquity <= 0 {
		return MacroDecisionOutput{LotType: SpotLotTypeDeadStack}
	}

	minOrder := input.MinOrderUSDT
	if minOrder <= 0 {
		minOrder = DefaultMinOrderUSDT
	}

	cadenceDays := maxInt(1, input.MacroCadenceDays)
	maxIdleDays := maxInt(cadenceDays, input.MacroMaxIdleDays)
	effectiveCadenceDays := float64(cadenceDays) * input.State.TimeDilationMultiplier

	cadenceTriggered := float64(input.DaysSinceLastMacroBuy) >= effectiveCadenceDays
	discountTriggered := input.DistanceZ <= -input.MacroDiscountZ
	idleTriggered := input.DaysSinceLastMacroBuy >= maxIdleDays &&
		(input.SpendableUSDT/maxFloat64(input.TotalEquity, 1e-9)) >= input.ForceDeployPct

	if !cadenceTriggered && !discountTriggered && !idleTriggered {
		return MacroDecisionOutput{LotType: SpotLotTypeDeadStack}
	}

	orderUSDT := input.MacroBaseOrderPct * input.TotalEquity
	reason := "cadence"

	if discountTriggered {
		switch input.State.State {
		case MarketStatePanic:
			orderUSDT *= maxFloat64(1, input.MacroPanicOrderBoost)
			reason = "panic_discount"
		case MarketStateBear:
			orderUSDT *= maxFloat64(1, input.MacroBearOrderBoost)
			reason = "bear_discount"
		default:
			reason = "discount"
		}
	} else if idleTriggered {
		reason = "idle_deadline"
	}

	orderUSDT = ClipFloat64(orderUSDT, 0, input.SpendableUSDT)
	orderUSDT = RoundToUSDT(orderUSDT)
	if orderUSDT < minOrder {
		return MacroDecisionOutput{LotType: SpotLotTypeDeadStack}
	}

	return MacroDecisionOutput{
		ShouldBuy: true,
		OrderUSDT: orderUSDT,
		Reason:    reason,
		LotType:   SpotLotTypeDeadStack,
	}
}
