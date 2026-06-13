package cyclepivot

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclepivot-btc-spot"
	StrategyName = "CyclePivot BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "BTC spot four-year cycle pivot strategy focused on bottom catching, top escaping, retry logic, and FloatBTC overlays.",
	Title:             "\u56db\u5e74\u9876\u5e95\u8f6e\u52a8",
	Color:             "#facc15",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "cyclepivot_btc_spot_config",
}
