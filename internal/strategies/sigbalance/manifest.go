package sigbalance

import "quantsaas/internal/strategy"

const (
	StrategyID   = "sigbalance-btc-spot"
	StrategyName = "SigBalance BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "Long-horizon BTC accumulation with a macro DCA engine and a Sigmoid-driven floating rebalancer.",
	Title:             "\u52a8\u6001\u5747\u8861\u7b56\u7565",
	Color:             "#2dd4bf",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "sigbalance_btc_spot_config",
}
