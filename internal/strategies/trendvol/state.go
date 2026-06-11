package trendvol

import "encoding/json"

type RuntimeState struct {
	LastProcessedBarMS  int64   `json:"last_processed_bar_ms"`
	LastTargetWeight    float64 `json:"last_target_weight"`
	LastTrendStrength   float64 `json:"last_trend_strength"`
	LastVolatilityRatio float64 `json:"last_volatility_ratio"`
	DecisionCount       int     `json:"decision_count"`
}

func DecodeRuntimeState(snapshot map[string]any) RuntimeState {
	return RuntimeState{
		LastProcessedBarMS:  int64FromAny(snapshot["last_processed_bar_ms"]),
		LastTargetWeight:    float64FromAny(snapshot["last_target_weight"]),
		LastTrendStrength:   float64FromAny(snapshot["last_trend_strength"]),
		LastVolatilityRatio: float64FromAny(snapshot["last_volatility_ratio"]),
		DecisionCount:       int(float64FromAny(snapshot["decision_count"])),
	}
}

func (s RuntimeState) ToMap() map[string]any {
	return map[string]any{
		"last_processed_bar_ms": s.LastProcessedBarMS,
		"last_target_weight":    s.LastTargetWeight,
		"last_trend_strength":   s.LastTrendStrength,
		"last_volatility_ratio": s.LastVolatilityRatio,
		"decision_count":        s.DecisionCount,
	}
}

func float64FromAny(v any) float64 {
	switch t := v.(type) {
	case float64:
		return t
	case float32:
		return float64(t)
	case int:
		return float64(t)
	case int64:
		return float64(t)
	case json.Number:
		f, _ := t.Float64()
		return f
	default:
		return 0
	}
}

func int64FromAny(v any) int64 {
	switch t := v.(type) {
	case int64:
		return t
	case int:
		return int64(t)
	case float64:
		return int64(t)
	case json.Number:
		i, _ := t.Int64()
		return i
	default:
		return 0
	}
}
