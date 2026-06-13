package cyclebreak

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclebreak-btc-spot"
	StrategyName = "CycleBreak BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "BTC spot strong-timing strategy using wide four-year cycle windows, breakout adds, and hard breakdown exits.",
	Title:             "\u56db\u5e74\u5468\u671f\u7a81\u7834",
	Color:             "#eab308",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "cyclebreak_btc_spot_config",
}
