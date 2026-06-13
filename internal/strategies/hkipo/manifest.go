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
	Title:       "\u6e2f\u80a1\u6253\u65b0\u6a21\u578b",
	Color:       "#f59e0b",
	Exchange:    "HKEX IPO",
	Pairs:       []string{"HKD IPO"},
}
