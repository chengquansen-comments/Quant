package cyclepivotalpha

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclepivot-alpha-btc-spot"
	StrategyName = "CyclePivot Alpha BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "BTC spot four-year CyclePivot direct fork with a lightly return-biased default parameter set.",
	Title:             "\u56db\u5e74\u9876\u5e95\u8fdb\u53d6\u8f6e\u52a8",
	Color:             "#0ea5e9",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "cyclepivot_alpha_btc_spot_config",
}
