package cyclesigdonchian

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclesig-donchian-btc-spot"
	StrategyName = "CycleSig Donchian BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "BTC spot strategy combining CycleSig accumulation with cycle-adjusted Donchian breakout participation.",
	Title:             "\u5468\u671f\u7a81\u7834\u5747\u8861",
	Color:             "#f43f5e",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "cyclesig_donchian_btc_spot_config",
}
