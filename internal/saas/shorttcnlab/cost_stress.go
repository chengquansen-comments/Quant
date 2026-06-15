package shorttcnlab

func BuildCostStress(bars []PriceBar, scores []ScorePoint, cfg Config) CostStressReport {
	cfg = cfg.Normalize()
	runs := make(map[string]CostStressRun)
	for _, spec := range []struct {
		name       string
		multiplier float64
	}{
		{name: "base_cost", multiplier: 1},
		{name: "fee_slippage_x2", multiplier: 2},
		{name: "fee_slippage_x3", multiplier: 3},
	} {
		stressed := cfg
		stressed.Replay.FeeRate *= spec.multiplier
		stressed.Replay.Slippage *= spec.multiplier
		run, _ := runReplay(bars, scores, stressed)
		runs[spec.name] = CostStressRun{
			Name:               spec.name,
			FeeMultiplier:      spec.multiplier,
			SlippageMultiplier: spec.multiplier,
			Metrics:            run.Metrics,
			CostStressPassed:   run.Metrics.ROI >= -0.001,
		}
	}
	x2 := runs["fee_slippage_x2"]
	x3 := runs["fee_slippage_x3"]
	verdict := "reject"
	passed := false
	if x2.CostStressPassed {
		verdict = "cost_resilience_pass"
		passed = true
	}
	if !x2.CostStressPassed && runs["base_cost"].Metrics.ROI > x2.Metrics.ROI {
		verdict = "cost_sensitive_shadow_only"
	}
	if x3.CostStressPassed && x3.Metrics.ROI >= 0 {
		verdict = "strong_cost_resilience"
		passed = true
	}
	return CostStressReport{
		StrategyID: StrategyID,
		Symbol:     cfg.Symbol,
		Timeframe:  cfg.Timeframe,
		Runs:       runs,
		Verdict:    verdict,
		Passed:     passed,
	}
}
