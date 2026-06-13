package cyclepivotflex

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclepivot-flex-btc-spot"
	StrategyName = "CyclePivot Flex BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "BTC spot four-year cycle pivot strategy with soft top-risk caps, price danger bypass, bottom retries, and rebound sleeves.",
	Title:             "\u56db\u5e74\u9876\u5e95\u7075\u6d3b\u8f6e\u52a8",
	Color:             "#fb7185",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "cyclepivot_flex_btc_spot_config",
}
