package cycleguard

import "encoding/json"

const (
	PositionFlat            = "FLAT"
	PositionCoreLong        = "CORE_LONG"
	PositionBottomWatch     = "BOTTOM_WATCH"
	PositionBottomProbe     = "BOTTOM_PROBE"
	PositionBottomConfirmed = "BOTTOM_CONFIRMED"
	PositionTrendLong       = "TREND_LONG"
	PositionTopSoft         = "TOP_SOFT"
	PositionTopEscaped      = "TOP_ESCAPED"
	CycleNormal             = "NORMAL"
	CycleExtendedBull       = "EXTENDED_BULL"
	CycleExtendedBear       = "EXTENDED_BEAR"
	CycleLowConfidence      = "CYCLE_LOW_CONFIDENCE"
)

type RuntimeState struct {
	LastProcessedBarMS int64   `json:"last_processed_bar_ms"`
	PositionState      string  `json:"position_state"`
	BottomConfirmCount int     `json:"bottom_confirm_count"`
	TopConfirmCount    int     `json:"top_confirm_count"`
	AddConfirmCount    int     `json:"add_confirm_count"`
	BottomCooldown     int     `json:"bottom_cooldown_remaining"`
	TopCooldown        int     `json:"top_cooldown_remaining"`
	HighestClose       float64 `json:"highest_close_since_entry"`
	EntryPrice         float64 `json:"entry_price"`
	BottomEntryPrice   float64 `json:"bottom_entry_price"`
	TopEscapePrice     float64 `json:"top_escape_price"`
	LastTargetWeight   float64 `json:"last_target_weight"`
	RunnerActive       bool    `json:"runner_active"`
	SoftBreakCount     int     `json:"soft_break_count"`
	BottomRetryCount   int     `json:"bottom_retry_count"`
	TopRetryCount      int     `json:"top_retry_count"`
	CycleMismatchCount int     `json:"cycle_mismatch_count"`
	CycleRegime        string  `json:"cycle_regime"`
	DecisionCount      int     `json:"decision_count"`
}

func DecodeRuntimeState(snapshot map[string]any) RuntimeState {
	state := RuntimeState{
		LastProcessedBarMS: int64FromAny(snapshot["last_processed_bar_ms"]),
		PositionState:      stringFromAny(snapshot["position_state"]),
		BottomConfirmCount: int(float64FromAny(snapshot["bottom_confirm_count"])),
		TopConfirmCount:    int(float64FromAny(snapshot["top_confirm_count"])),
		AddConfirmCount:    int(float64FromAny(snapshot["add_confirm_count"])),
		BottomCooldown:     int(float64FromAny(snapshot["bottom_cooldown_remaining"])),
		TopCooldown:        int(float64FromAny(snapshot["top_cooldown_remaining"])),
		HighestClose:       float64FromAny(snapshot["highest_close_since_entry"]),
		EntryPrice:         float64FromAny(snapshot["entry_price"]),
		BottomEntryPrice:   float64FromAny(snapshot["bottom_entry_price"]),
		TopEscapePrice:     float64FromAny(snapshot["top_escape_price"]),
		LastTargetWeight:   float64FromAny(snapshot["last_target_weight"]),
		RunnerActive:       boolFromAny(snapshot["runner_active"]),
		SoftBreakCount:     int(float64FromAny(snapshot["soft_break_count"])),
		BottomRetryCount:   int(float64FromAny(snapshot["bottom_retry_count"])),
		TopRetryCount:      int(float64FromAny(snapshot["top_retry_count"])),
		CycleMismatchCount: int(float64FromAny(snapshot["cycle_mismatch_count"])),
		CycleRegime:        stringFromAny(snapshot["cycle_regime"]),
		DecisionCount:      int(float64FromAny(snapshot["decision_count"])),
	}
	if state.PositionState == "" {
		state.PositionState = PositionFlat
	}
	if state.CycleRegime == "" {
		state.CycleRegime = CycleNormal
	}
	return state
}

func (s RuntimeState) ToMap() map[string]any {
	return map[string]any{
		"last_processed_bar_ms":     s.LastProcessedBarMS,
		"position_state":            s.PositionState,
		"bottom_confirm_count":      s.BottomConfirmCount,
		"top_confirm_count":         s.TopConfirmCount,
		"add_confirm_count":         s.AddConfirmCount,
		"bottom_cooldown_remaining": s.BottomCooldown,
		"top_cooldown_remaining":    s.TopCooldown,
		"highest_close_since_entry": s.HighestClose,
		"entry_price":               s.EntryPrice,
		"bottom_entry_price":        s.BottomEntryPrice,
		"top_escape_price":          s.TopEscapePrice,
		"last_target_weight":        s.LastTargetWeight,
		"runner_active":             s.RunnerActive,
		"soft_break_count":          s.SoftBreakCount,
		"bottom_retry_count":        s.BottomRetryCount,
		"top_retry_count":           s.TopRetryCount,
		"cycle_mismatch_count":      s.CycleMismatchCount,
		"cycle_regime":              s.CycleRegime,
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
