package cyclepivot

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclepivot-btc-spot"
	StrategyName = "CyclePivot BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:  StrategyID,
	Name:        StrategyName,
	Version:     Version,
	IsSpot:      true,
	Description: "BTC spot four-year cycle pivot strategy focused on bottom catching, top escaping, retry logic, and FloatBTC overlays.",
}
