package pricecycleml

import "quantsaas/internal/strategy"

const (
	StrategyID   = "pricecycleml-btc-spot"
	StrategyName = "PriceCycleML BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "BTC spot price-cycle strategy with deterministic rule scoring and optional external TCN/PatchTST score inputs.",
	Title:             "\u4ef7\u683c\u5468\u671f ML",
	Color:             "#06b6d4",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: false,
	StrategyConfigKey: strategyConfigKey,
}
