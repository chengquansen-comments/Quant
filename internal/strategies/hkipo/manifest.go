package hkipo

import "quantsaas/internal/strategy"

const (
	StrategyID   = "hkipo-subscription"
	StrategyName = "HK IPO Subscription"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:  StrategyID,
	Name:        StrategyName,
	Version:     Version,
	IsSpot:      false,
	Description: "Pure expected-value scoring for Hong Kong IPO subscription decisions.",
}
