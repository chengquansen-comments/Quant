package cyclesig

import "quantsaas/internal/strategy"

const (
	StrategyID   = "cyclesig-btc-spot"
	StrategyName = "CycleSig BTC Spot"
	Version      = "0.1.0"
)

var Manifest = strategy.Manifest{
	StrategyID:        StrategyID,
	Name:              StrategyName,
	Version:           Version,
	IsSpot:            true,
	Description:       "BTC spot accumulation strategy combining SigBalance portfolio semantics with four-year cycle phase controls.",
	Title:             "\u56db\u5e74\u5468\u671f\u5747\u8861",
	Color:             "#a3e635",
	Exchange:          "Bitget Spot",
	Pairs:             []string{"BTCUSDT"},
	SupportsEvolution: true,
	StrategyConfigKey: "cyclesig_btc_spot_config",
}
