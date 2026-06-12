package cyclesig

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclesig-btc-spot"
	StrategyName = "CycleSig BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:  StrategyID,
	Name:        StrategyName,
	Version:     Version,
	IsSpot:      true,
	Description: "BTC spot accumulation strategy combining SigBalance portfolio semantics with four-year cycle phase controls.",
}
