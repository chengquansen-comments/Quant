package shorttcn

import "quantsaas/internal/strategy"

const (
	StrategyID   = "shorttcn-btc-spot"
	StrategyName = "ShortTCN BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:          StrategyID,
	Name:                StrategyName,
	Version:             Version,
	IsSpot:              false,
	Description:         "Research-only BTC short-horizon OHLC surrogate lab for 4h primary and 1h shadow analysis.",
	Title:               "ShortTCN Research",
	Color:               "#22c55e",
	Exchange:            "Bitget Spot Research",
	Pairs:               []string{"BTCUSDT"},
	DataIntervals:       []string{"4h", "1h"},
	SupportedTimeframes: []string{"4h", "1h"},
	ResearchOnly:        true,
	ShadowOnly:          true,
	ProductionEnabled:   false,
	PromoteAllowed:      false,
	SupportsEvolution:   false,
}
