package donchian

import "quantsaas/internal/strategy"

const (
	StrategyID   = "donchian-vol-btc-spot"
	StrategyName = "Donchian Vol BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:  StrategyID,
	Name:        StrategyName,
	Version:     Version,
	IsSpot:      true,
	Description: "Long-only BTC spot breakout strategy using Donchian channels and volatility-throttled target weights.",
}
