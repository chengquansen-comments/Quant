package hkipo

func Step(input Input, params Params) Output {
	config := clampConfig(params.Config)
	runtimeState := cloneMap(input.RuntimeState)
	input.Candidates = EnrichBatchCandidateFeatures(input.Candidates)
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
