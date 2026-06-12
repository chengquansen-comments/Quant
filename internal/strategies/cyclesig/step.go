package cyclesig

import (
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/sigbalance"
)

func Step(input quant.StrategyInput, params Params) quant.StrategyOutput {
	nowMS := input.NowMS
	if nowMS == 0 && len(input.Timestamps) > 0 {
		nowMS = input.Timestamps[len(input.Timestamps)-1]
	}

	snapshot := computeCycleSnapshot(nowMS, params.Cycle)
	adjusted := adjustChromosomeForCycle(params.Chromosome, snapshot)
	output := sigbalance.Step(input, sigbalance.Params{
		Chromosome: adjusted,
		SpawnPoint: params.SpawnPoint,
	})
	if output.Diagnostics == nil {
		output.Diagnostics = map[string]any{}
	}
	output.Diagnostics["cycle_phase"] = snapshot.Phase
	output.Diagnostics["cycle_day"] = snapshot.CycleDay
	output.Diagnostics["cycle_top_center_day"] = snapshot.TopCenterDay
	output.Diagnostics["cycle_bottom_center_day"] = snapshot.BottomCenterDay
	output.Diagnostics["cycle_days_from_top_center"] = snapshot.DaysFromTopCenter
	output.Diagnostics["cycle_adjusted_micro_reserve_pct"] = adjusted.MicroReservePct
	output.Diagnostics["cycle_adjusted_macro_base_order_pct"] = adjusted.MacroBaseOrderPct
	return output
}
