package cycleguard

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cycleguard-btc-spot"
	StrategyName = "CycleGuard BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "BTC spot four-year cycle top/bottom strategy with staged bottom attempts, staged top escapes, breakout adds, and cycle-failure dampening.",
	Title:             "\u56db\u5e74\u9876\u5e95\u5b88\u536b",
	Color:             "#f59e0b",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "cycleguard_btc_spot_config",
}
