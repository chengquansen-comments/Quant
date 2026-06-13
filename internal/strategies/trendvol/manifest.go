package trendvol

import "quantsaas/internal/strategy"

const (
	StrategyID   = "trendvol-btc-spot"
	StrategyName = "TrendVol BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "Long-only BTC spot target-weight strategy driven by trend strength and volatility budgeting.",
	Title:             "\u8d8b\u52bf\u6ce2\u52a8\u7b56\u7565",
	Color:             "#38bdf8",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "trendvol_btc_spot_config",
}
