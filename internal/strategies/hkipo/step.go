package hkipo

func Step(input Input, params Params) Output {
	config := clampConfig(params.Config)
	runtimeState := cloneMap(input.RuntimeState)
	input.Candidates = enrichStepCandidates(ApplySubscriptionMultipleForecasts(input.Candidates, Params{Config: config}))
	subscriptions := rankCandidates(input, config)

	decisionCount := intFromAny(runtimeState["decision_count"])
	if len(input.Candidates) > 0 {
		decisionCount++
	}
	runtimeState["decision_count"] = decisionCount
	runtimeState["last_processed_ms"] = input.NowMS

	return Output{
		Subscriptions:    subscriptions,
		RuntimeStateNext: runtimeState,
		Diagnostics: map[string]any{
			"candidate_count":       len(input.Candidates),
			"available_cash_hkd":    input.AvailableCashHKD,
			"max_open_notional_hkd": input.MaxOpenNotionalHKD,
			"decision_count":        decisionCount,
		},
	}
}

func enrichStepCandidates(candidates []CandidateSnapshot) []CandidateSnapshot {
	if !hasCompleteSameBatchFeatures(candidates) {
		return EnrichBatchCandidateFeatures(candidates)
	}
	out := make([]CandidateSnapshot, len(candidates))
	copy(out, candidates)
	for i := range out {
		out[i] = enrichIssuanceStructureFeatures(out[i])
	}
	return out
}

func hasCompleteSameBatchFeatures(candidates []CandidateSnapshot) bool {
	eligibleCount := 0
	enrichedCount := 0
	for _, candidate := range candidates {
		if boardLotAmount(candidate) <= 0 {
			continue
		}
		eligibleCount++
		if candidate.SameBatchIPOCount > 0 ||
			candidate.SameBatchTotalOfferSizeHKD > 0 ||
			candidate.SameBatchMaxPublicSubscriptionMultiple > 0 ||
			candidate.SameBatchTotalPublicDemandHKD > 0 {
			enrichedCount++
		}
	}
	return eligibleCount > 0 && enrichedCount == eligibleCount
}

func cloneMap(in map[string]any) map[string]any {
	out := make(map[string]any, len(in)+2)
	for k, v := range in {
		out[k] = v
	}
	return out
}

func intFromAny(v any) int {
	switch t := v.(type) {
	case int:
		return t
	case int64:
		return int(t)
	case float64:
		return int(t)
	default:
		return 0
	}
}
