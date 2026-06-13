package cyclepivotflexv2

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclepivot-flex-v2-btc-spot"
	StrategyName = "CyclePivot Flex V2 BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "BTC spot four-year cycle pivot strategy with price-confirmed top protection, trend-preserving risk caps, bottom retries, and tactical rebound sleeves.",
	Title:             "\u56db\u5e74\u9876\u5e95\u7075\u52a8\u4fdd\u62a4",
	Color:             "#f43f5e",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "cyclepivot_flex_v2_btc_spot_config",
}
