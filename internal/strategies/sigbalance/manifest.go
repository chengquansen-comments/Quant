package sigbalance

import "quantsaas/internal/strategy"

const (
	StrategyID   = "sigbalance-btc-spot"
	StrategyName = "SigBalance BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:  StrategyID,
	Name:        StrategyName,
	Version:     Version,
	IsSpot:      true,
	Description: "Long-horizon BTC accumulation with a macro DCA engine and a Sigmoid-driven floating rebalancer.",
}
