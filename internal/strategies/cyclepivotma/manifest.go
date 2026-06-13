package cyclepivotma

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclepivot-ma-btc-spot"
	StrategyName = "CyclePivot MA BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "BTC spot four-year CyclePivot strategy with evolvable moving-average buy/sell gates.",
	Title:             "\u56db\u5e74\u5747\u7ebf\u9876\u5e95\u8f6e\u52a8",
	Color:             "#14b8a6",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "cyclepivot_ma_btc_spot_config",
}
