package shorttcnlab

func BasePromotionBlockers() []string {
	return []string{
		"research_shadow_only_module",
		"production_disabled_by_design",
		"promote_disabled_by_design",
		"surrogate_model_not_deep_tcn",
		"not_connected_to_production_step",
		"not_validated_for_watchlist",
		"requires_multi_interval_shadow_evidence",
	}
}

func BuildResearchVerdict(replay ReplayReport, baselines BaselineReport, wfo WFOReport, cost CostStressReport, audit FeatureAudit) ResearchVerdict {
	failed := make([]string, 0)
	if !wfo.NoLookaheadPassed {
		failed = append(failed, "no_lookahead")
	}
	if !audit.Passed {
		failed = append(failed, "feature_audit")
	}
	if !cost.Passed {
		failed = append(failed, "cost_stress")
	}
	blockers := dynamicPromotionBlockers(BasePromotionBlockers(), replay, baselines, wfo, cost)
	verdict := wfo.Verdict
	if verdict == "" {
		verdict = "research"
	}
	if verdict == "watchlist" {
		verdict = "research"
	}
	if verdict != "research" && verdict != "reject" {
		verdict = "research"
	}
	reason := "research-only short horizon surrogate; upgrade path disabled"
	if verdict == "reject" {
		reason = "research gates did not pass; upgrade path remains disabled"
	}
	return ResearchVerdict{
		Verdict:            verdict,
		ProductionEnabled:  false,
		PromoteAllowed:     false,
		ResearchOnly:       true,
		ShadowOnly:         true,
		IsDeepModel:        false,
		Reason:             reason,
		FailedGates:        failed,
		PromotionBlockers:  blockers,
		NoLookaheadPassed:  wfo.NoLookaheadPassed,
		FeatureAuditPassed: audit.Passed,
		CostStressPassed:   cost.Passed,
		WFOSummary:         &wfo,
	}
}

func dynamicPromotionBlockers(base []string, replay ReplayReport, baselines BaselineReport, wfo WFOReport, cost CostStressReport) []string {
	blockers := append([]string(nil), base...)
	replayROI := replay.ReplaySummary.ROI
	if buyHold, ok := baselines.Runs["buy_and_hold"]; ok && replayROI < buyHold.ROI {
		blockers = appendUnique(blockers, "underperforms_buy_and_hold")
	}
	if replayROI < BestSimpleRuleROI(baselines) {
		blockers = appendUnique(blockers, "underperforms_best_simple_rule")
	}
	if x3, ok := cost.Runs["fee_slippage_x3"]; ok && x3.Metrics.ROI < 0 {
		blockers = appendUnique(blockers, "cost_x3_negative")
	}
	if wfo.MeanROIDelta < 0.02 {
		blockers = appendUnique(blockers, "weak_wfo_mean_delta")
	}
	if len(wfo.Folds) == 0 || safeDiv(float64(wfo.PositiveROIDeltaFolds), float64(len(wfo.Folds))) < 0.60 {
		blockers = appendUnique(blockers, "insufficient_positive_wfo_folds")
	}
	if replay.ReplaySummary.Trades > 1000 {
		blockers = appendUnique(blockers, "excessive_trade_count")
	}
	return blockers
}

func appendUnique(values []string, value string) []string {
	for _, current := range values {
		if current == value {
			return values
		}
	}
	return append(values, value)
}
