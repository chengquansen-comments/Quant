package donchian

import "quantsaas/internal/strategy"

const (
	StrategyID   = "donchian-vol-btc-spot"
	StrategyName = "Donchian Vol BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "Long-only BTC spot breakout strategy using Donchian channels and volatility-throttled target weights.",
	Title:             "Donchian \u7a81\u7834\u8282\u6d41",
	Color:             "#0ea5e9",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "donchian_btc_spot_config",
}
