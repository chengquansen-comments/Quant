package quant

import "time"

type Bar struct {
	OpenTime int64   `json:"open_time"`
	Open     float64 `json:"open"`
	High     float64 `json:"high"`
	Low      float64 `json:"low"`
	Close    float64 `json:"close"`
	Volume   float64 `json:"volume"`
}

type PriceBar struct {
	OpenTime int64   `json:"open_time"`
	Open     float64 `json:"open"`
	High     float64 `json:"high"`
	Low      float64 `json:"low"`
	Close    float64 `json:"close"`
}

type PortfolioSnapshot struct {
	USDTBalance   float64 `json:"usdt_balance"`
	DeadBTC       float64 `json:"dead_btc"`
	FloatBTC      float64 `json:"float_btc"`
	ColdSealedBTC float64 `json:"cold_sealed_btc"`
}

type StrategyInput struct {
	InstanceID   uint              `json:"instance_id"`
	Symbol       string            `json:"symbol"`
	Closes       []float64         `json:"closes"`
	Timestamps   []int64           `json:"timestamps"`
	PriceBars    []PriceBar        `json:"price_bars,omitempty"`
	Portfolio    PortfolioSnapshot `json:"portfolio"`
	Lots         []SpotLot         `json:"lots"`
	RuntimeState map[string]any    `json:"runtime_state"`
	NowMS        int64             `json:"now_ms"`
}

type TradeIntent struct {
	Engine     string         `json:"engine"`
	Action     string         `json:"action"`
	LotType    string         `json:"lot_type"`
	AmountUSDT float64        `json:"amount_usdt,omitempty"`
	QtyAsset   float64        `json:"qty_asset,omitempty"`
	Reason     string         `json:"reason,omitempty"`
	Metadata   map[string]any `json:"metadata,omitempty"`
}

type LotTransitionIntent struct {
	FromLotType string         `json:"from_lot_type"`
	ToLotType   string         `json:"to_lot_type"`
	QtyBTC      float64        `json:"qty_btc"`
	Reason      string         `json:"reason,omitempty"`
	Metadata    map[string]any `json:"metadata,omitempty"`
}

type StrategyOutput struct {
	Orders           []TradeIntent         `json:"orders"`
	LotTransitions   []LotTransitionIntent `json:"lot_transitions"`
	RuntimeStateNext map[string]any        `json:"runtime_state_next"`
	Diagnostics      map[string]any        `json:"diagnostics"`
}

type SpotLot struct {
	LotType      string    `json:"lot_type"`
	Amount       float64   `json:"amount"`
	CostPrice    float64   `json:"cost_price"`
	CreatedAt    time.Time `json:"created_at"`
	IsColdSealed bool      `json:"is_cold_sealed"`
}
