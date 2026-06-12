package cyclebreak

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclebreak-btc-spot"
	StrategyName = "CycleBreak BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:  StrategyID,
	Name:        StrategyName,
	Version:     Version,
	IsSpot:      true,
	Description: "BTC spot strong-timing strategy using wide four-year cycle windows, breakout adds, and hard breakdown exits.",
}
