package sigbalance

import "encoding/json"

type RuntimeState struct {
	LastProcessedBarMS int64   `json:"last_processed_bar_ms"`
	LastMacroBuyMS     int64   `json:"last_macro_buy_ms"`
	LastMacroBuyPrice  float64 `json:"last_macro_buy_price"`
	LastMarketState    string  `json:"last_market_state"`
	DecisionCount      int64   `json:"decision_count"`
}

func DecodeRuntimeState(raw map[string]any) RuntimeState {
	if len(raw) == 0 {
		return RuntimeState{}
	}

	data, err := json.Marshal(raw)
	if err != nil {
		return RuntimeState{}
	}

	var state RuntimeState
	if err := json.Unmarshal(data, &state); err != nil {
		return RuntimeState{}
	}
	return state
}

func (s RuntimeState) ToMap() map[string]any {
	return map[string]any{
		"last_processed_bar_ms": s.LastProcessedBarMS,
		"last_macro_buy_ms":     s.LastMacroBuyMS,
		"last_macro_buy_price":  s.LastMacroBuyPrice,
		"last_market_state":     s.LastMarketState,
		"decision_count":        s.DecisionCount,
	}
}
