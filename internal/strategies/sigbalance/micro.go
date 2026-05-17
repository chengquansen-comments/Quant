package sigbalance

import "quantsaas/internal/quant"

func computeMicroIntent(input quant.MicroDecisionInput) quant.MicroDecisionOutput {
	return quant.ComputeMicroDecision(input)
}
