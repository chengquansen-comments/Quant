package protocol

type TradeCommand struct {
	ClientOrderID string  `json:"client_order_id"`
	InstanceID    uint    `json:"instance_id"`
	UserID        uint    `json:"user_id"`
	Symbol        string  `json:"symbol"`
	Action        string  `json:"action"`
	Engine        string  `json:"engine"`
	LotType       string  `json:"lot_type"`
	AmountUSDT    float64 `json:"amount_usdt,omitempty"`
	QtyAsset      float64 `json:"qty_asset,omitempty"`
	RequestedAtMS int64   `json:"requested_at_ms"`
}

type Balance struct {
	Asset     string  `json:"asset"`
	Available float64 `json:"available"`
	Frozen    float64 `json:"frozen"`
}

type Execution struct {
	OrderID       string         `json:"order_id,omitempty"`
	ClientOrderID string         `json:"client_order_id,omitempty"`
	Symbol        string         `json:"symbol"`
	Action        string         `json:"action"`
	FilledQty     float64        `json:"filled_qty,omitempty"`
	FilledPrice   float64        `json:"filled_price,omitempty"`
	Fee           float64        `json:"fee,omitempty"`
	FeeAsset      string         `json:"fee_asset,omitempty"`
	ExecutedAtMS  int64          `json:"executed_at_ms"`
	Raw           map[string]any `json:"raw,omitempty"`
}
