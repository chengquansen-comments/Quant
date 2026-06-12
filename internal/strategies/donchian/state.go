package donchian

import "encoding/json"

type RuntimeState struct {
	LastProcessedBarMS int64   `json:"last_processed_bar_ms"`
	ActiveBreakout     bool    `json:"active_breakout"`
	ConfirmCount       int     `json:"confirm_count"`
	CooldownRemaining  int     `json:"cooldown_remaining"`
	LastTargetWeight   float64 `json:"last_target_weight"`
	LastBreakoutZ      float64 `json:"last_breakout_z"`
	LastSigma          float64 `json:"last_sigma"`
	DecisionCount      int     `json:"decision_count"`
}

func DecodeRuntimeState(snapshot map[string]any) RuntimeState {
	return RuntimeState{
		LastProcessedBarMS: int64FromAny(snapshot["last_processed_bar_ms"]),
		ActiveBreakout:     boolFromAny(snapshot["active_breakout"]),
		ConfirmCount:       int(float64FromAny(snapshot["confirm_count"])),
		CooldownRemaining:  int(float64FromAny(snapshot["cooldown_remaining"])),
		LastTargetWeight:   float64FromAny(snapshot["last_target_weight"]),
		LastBreakoutZ:      float64FromAny(snapshot["last_breakout_z"]),
		LastSigma:          float64FromAny(snapshot["last_sigma"]),
		DecisionCount:      int(float64FromAny(snapshot["decision_count"])),
	}
}

func (s RuntimeState) ToMap() map[string]any {
	return map[string]any{
		"last_processed_bar_ms": s.LastProcessedBarMS,
		"active_breakout":       s.ActiveBreakout,
		"confirm_count":         s.ConfirmCount,
		"cooldown_remaining":    s.CooldownRemaining,
		"last_target_weight":    s.LastTargetWeight,
		"last_breakout_z":       s.LastBreakoutZ,
		"last_sigma":            s.LastSigma,
		"decision_count":        s.DecisionCount,
	}
}

func boolFromAny(v any) bool {
	switch t := v.(type) {
	case bool:
		return t
	default:
		return false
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
