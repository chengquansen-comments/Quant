package cyclepivotflexv2

import "encoding/json"

const (
	PositionFlat            = "FLAT"
	PositionCoreLong        = "CORE_LONG"
	PositionBottomProbe     = "BOTTOM_PROBE"
	PositionBottomConfirmed = "BOTTOM_CONFIRMED"
	PositionTopWatch        = "TOP_WATCH"
	PositionTopTrim         = "TOP_TRIM"
	PositionTopSoft         = PositionTopTrim
	PositionTopEscaped      = "TOP_ESCAPED"
	PositionTopBounceLong   = "TOP_BOUNCE_LONG"

	CycleBottomHunt     = "BOTTOM_HUNT"
	CycleExpansionHold  = "EXPANSION_HOLD"
	CycleTopEscape      = "TOP_ESCAPE"
	CyclePostTopDefense = "POST_TOP_DEFENSE"
)

type RuntimeState struct {
	LastProcessedBarMS      int64   `json:"last_processed_bar_ms"`
	PositionState           string  `json:"position_state"`
	BottomConfirmCount      int     `json:"bottom_confirm_count"`
	TopConfirmCount         int     `json:"top_confirm_count"`
	BottomCooldownRemaining int     `json:"bottom_cooldown_remaining"`
	TopCooldownRemaining    int     `json:"top_cooldown_remaining"`
	HighestClose            float64 `json:"highest_close_since_entry"`
	BottomEntryPrice        float64 `json:"bottom_entry_price"`
	TopEscapePrice          float64 `json:"top_escape_price"`
	LastTargetWeight        float64 `json:"last_target_weight"`
	BottomRetryCount        int     `json:"bottom_retry_count"`
	TopRetryCount           int     `json:"top_retry_count"`
	CyclePhase              string  `json:"cycle_phase"`
	DecisionCount           int     `json:"decision_count"`
}

func DecodeRuntimeState(snapshot map[string]any) RuntimeState {
	state := RuntimeState{
		LastProcessedBarMS:      int64FromAny(snapshot["last_processed_bar_ms"]),
		PositionState:           stringFromAny(snapshot["position_state"]),
		BottomConfirmCount:      int(float64FromAny(snapshot["bottom_confirm_count"])),
		TopConfirmCount:         int(float64FromAny(snapshot["top_confirm_count"])),
		BottomCooldownRemaining: int(float64FromAny(snapshot["bottom_cooldown_remaining"])),
		TopCooldownRemaining:    int(float64FromAny(snapshot["top_cooldown_remaining"])),
		HighestClose:            float64FromAny(snapshot["highest_close_since_entry"]),
		BottomEntryPrice:        float64FromAny(snapshot["bottom_entry_price"]),
		TopEscapePrice:          float64FromAny(snapshot["top_escape_price"]),
		LastTargetWeight:        float64FromAny(snapshot["last_target_weight"]),
		BottomRetryCount:        int(float64FromAny(snapshot["bottom_retry_count"])),
		TopRetryCount:           int(float64FromAny(snapshot["top_retry_count"])),
		CyclePhase:              stringFromAny(snapshot["cycle_phase"]),
		DecisionCount:           int(float64FromAny(snapshot["decision_count"])),
	}
	if state.PositionState == "" {
		state.PositionState = PositionFlat
	}
	if state.CyclePhase == "" {
		state.CyclePhase = CycleExpansionHold
	}
	return state
}

func (s RuntimeState) ToMap() map[string]any {
	return map[string]any{
		"last_processed_bar_ms":     s.LastProcessedBarMS,
		"position_state":            s.PositionState,
		"bottom_confirm_count":      s.BottomConfirmCount,
		"top_confirm_count":         s.TopConfirmCount,
		"bottom_cooldown_remaining": s.BottomCooldownRemaining,
		"top_cooldown_remaining":    s.TopCooldownRemaining,
		"highest_close_since_entry": s.HighestClose,
		"bottom_entry_price":        s.BottomEntryPrice,
		"top_escape_price":          s.TopEscapePrice,
		"last_target_weight":        s.LastTargetWeight,
		"bottom_retry_count":        s.BottomRetryCount,
		"top_retry_count":           s.TopRetryCount,
		"cycle_phase":               s.CyclePhase,
		"decision_count":            s.DecisionCount,
	}
}

func stringFromAny(v any) string {
	switch t := v.(type) {
	case string:
		return t
	default:
		return ""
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
