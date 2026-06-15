package cyclepivot

import "encoding/json"

const (
	PositionFlat            = "FLAT"
	PositionCoreLong        = "CORE_LONG"
	PositionBottomProbe     = "BOTTOM_PROBE"
	PositionBottomConfirmed = "BOTTOM_CONFIRMED"
	PositionTopEscaped      = "TOP_ESCAPED"

	CycleBottomHunt     = "BOTTOM_HUNT"
	CycleExpansionHold  = "EXPANSION_HOLD"
	CycleTopEscape      = "TOP_ESCAPE"
	CyclePostTopDefense = "POST_TOP_DEFENSE"

	TopStateBullAdvance              = "bull_advance"
	TopStateTopWatch                 = "top_watch"
	TopStateCandidateTop             = "candidate_top"
	TopStateTopShakeout              = "top_shakeout"
	TopStateConfirmedDistributionTop = "confirmed_distribution_top"
	TopStateConfirmedBear            = "confirmed_bear"

	BottomStateBearDecline        = "bear_decline"
	BottomStateBottomWatch        = "bottom_watch"
	BottomStateBottomCapitulation = "bottom_capitulation"
	BottomStateBottomReclaim      = "bottom_reclaim"
	BottomStateConfirmedBottom    = "confirmed_bottom"
	BottomStateFailedBottom       = "failed_bottom"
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
	TopState                string  `json:"top_state"`
	BottomState             string  `json:"bottom_state"`
	CandidateTop            bool    `json:"candidate_top"`
	ConfirmedTop            bool    `json:"confirmed_top"`
	CandidateTopTimeMS      int64   `json:"candidate_top_time_ms"`
	CandidateTopAnchorATH   float64 `json:"candidate_top_anchor_ath"`
	TopAnchorATH            float64 `json:"top_anchor_ath"`
	TopDrawdownLow          float64 `json:"top_drawdown_low"`
	TopSoldWeight           float64 `json:"top_sold_weight"`
	NewATHResetCount        int     `json:"new_ath_reset_count"`
	ReclaimReentryCount     int     `json:"reclaim_reentry_count"`
	CandidateTopCount       int     `json:"candidate_top_count"`
	ConfirmedTopCount       int     `json:"confirmed_top_count"`
	FailedBottomCount       int     `json:"failed_bottom_count"`
	ConfirmedBottomCount    int     `json:"confirmed_bottom_count"`
	BottomWatchCount        int     `json:"bottom_watch_count"`
	BottomReclaimCount      int     `json:"bottom_reclaim_count"`
	LastReclaimPrice        float64 `json:"last_reclaim_price"`
	LastRollingLow          float64 `json:"last_rolling_low"`
	LastTradeDirection      string  `json:"last_trade_direction"`
	LastTradeBarMS          int64   `json:"last_trade_bar_ms"`
	LastStateChangeBarMS    int64   `json:"last_state_change_bar_ms"`
	TradeMonthKey           string  `json:"trade_month_key"`
	TradeCountThisMonth     int     `json:"trade_count_this_month"`
	TurnoverThisMonth       float64 `json:"turnover_this_month"`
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
		TopState:                stringFromAny(snapshot["top_state"]),
		BottomState:             stringFromAny(snapshot["bottom_state"]),
		CandidateTop:            boolFromAny(snapshot["candidate_top"]),
		ConfirmedTop:            boolFromAny(snapshot["confirmed_top"]),
		CandidateTopTimeMS:      int64FromAny(snapshot["candidate_top_time_ms"]),
		CandidateTopAnchorATH:   float64FromAny(snapshot["candidate_top_anchor_ath"]),
		TopAnchorATH:            float64FromAny(snapshot["top_anchor_ath"]),
		TopDrawdownLow:          float64FromAny(snapshot["top_drawdown_low"]),
		TopSoldWeight:           float64FromAny(snapshot["top_sold_weight"]),
		NewATHResetCount:        int(float64FromAny(snapshot["new_ath_reset_count"])),
		ReclaimReentryCount:     int(float64FromAny(snapshot["reclaim_reentry_count"])),
		CandidateTopCount:       int(float64FromAny(snapshot["candidate_top_count"])),
		ConfirmedTopCount:       int(float64FromAny(snapshot["confirmed_top_count"])),
		FailedBottomCount:       int(float64FromAny(snapshot["failed_bottom_count"])),
		ConfirmedBottomCount:    int(float64FromAny(snapshot["confirmed_bottom_count"])),
		BottomWatchCount:        int(float64FromAny(snapshot["bottom_watch_count"])),
		BottomReclaimCount:      int(float64FromAny(snapshot["bottom_reclaim_count"])),
		LastReclaimPrice:        float64FromAny(snapshot["last_reclaim_price"]),
		LastRollingLow:          float64FromAny(snapshot["last_rolling_low"]),
		LastTradeDirection:      stringFromAny(snapshot["last_trade_direction"]),
		LastTradeBarMS:          int64FromAny(snapshot["last_trade_bar_ms"]),
		LastStateChangeBarMS:    int64FromAny(snapshot["last_state_change_bar_ms"]),
		TradeMonthKey:           stringFromAny(snapshot["trade_month_key"]),
		TradeCountThisMonth:     int(float64FromAny(snapshot["trade_count_this_month"])),
		TurnoverThisMonth:       float64FromAny(snapshot["turnover_this_month"]),
	}
	if state.PositionState == "" {
		state.PositionState = PositionFlat
	}
	if state.CyclePhase == "" {
		state.CyclePhase = CycleExpansionHold
	}
	if state.TopState == "" {
		state.TopState = TopStateBullAdvance
	}
	if state.BottomState == "" {
		state.BottomState = BottomStateBearDecline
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
		"top_state":                 s.TopState,
		"bottom_state":              s.BottomState,
		"candidate_top":             s.CandidateTop,
		"confirmed_top":             s.ConfirmedTop,
		"candidate_top_time_ms":     s.CandidateTopTimeMS,
		"candidate_top_anchor_ath":  s.CandidateTopAnchorATH,
		"top_anchor_ath":            s.TopAnchorATH,
		"top_drawdown_low":          s.TopDrawdownLow,
		"top_sold_weight":           s.TopSoldWeight,
		"new_ath_reset_count":       s.NewATHResetCount,
		"reclaim_reentry_count":     s.ReclaimReentryCount,
		"candidate_top_count":       s.CandidateTopCount,
		"confirmed_top_count":       s.ConfirmedTopCount,
		"failed_bottom_count":       s.FailedBottomCount,
		"confirmed_bottom_count":    s.ConfirmedBottomCount,
		"bottom_watch_count":        s.BottomWatchCount,
		"bottom_reclaim_count":      s.BottomReclaimCount,
		"last_reclaim_price":        s.LastReclaimPrice,
		"last_rolling_low":          s.LastRollingLow,
		"last_trade_direction":      s.LastTradeDirection,
		"last_trade_bar_ms":         s.LastTradeBarMS,
		"last_state_change_bar_ms":  s.LastStateChangeBarMS,
		"trade_month_key":           s.TradeMonthKey,
		"trade_count_this_month":    s.TradeCountThisMonth,
		"turnover_this_month":       s.TurnoverThisMonth,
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

func boolFromAny(v any) bool {
	switch t := v.(type) {
	case bool:
		return t
	case float64:
		return t != 0
	case int:
		return t != 0
	case json.Number:
		i, _ := t.Int64()
		return i != 0
	default:
		return false
	}
}
