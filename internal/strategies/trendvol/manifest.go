package trendvol

import "quantsaas/internal/strategy"

const (
	StrategyID   = "trendvol-btc-spot"
	StrategyName = "TrendVol BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:  StrategyID,
	Name:        StrategyName,
	Version:     Version,
	IsSpot:      true,
	Description: "Long-only BTC spot target-weight strategy driven by trend strength and volatility budgeting.",
}
