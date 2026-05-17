package sigbalance

import "quantsaas/internal/quant"

func computeMacroIntent(input quant.MacroDecisionInput) quant.MacroDecisionOutput {
	return quant.ComputeMacroDecision(input)
}
