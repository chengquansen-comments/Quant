package cyclepivotplus

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclepivot-plus-btc-spot"
	StrategyName = "CyclePivot Plus BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "BTC spot four-year cycle pivot plus strategy that preserves bottom compounding while adding staged top harvest, break defense, and escape protection.",
	Title:             "\u56db\u5e74\u9876\u5e95\u589e\u5f3a\u8f6e\u52a8",
	Color:             "#22c55e",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "cyclepivot_plus_btc_spot_config",
}
