package researchspot

import (
	"quantsaas/internal/strategies/trendvol"
	"quantsaas/internal/strategy"
)

const Version = "0.1.0"

const (
	CPPITIPPStrategyID           = "cppi-tipp-btc-spot"
	EMARegimeStrategyID          = "ema-regime-btc-spot"
	InventoryRebalanceStrategyID = "inventory-rebalance-btc-spot"
	DynamicDCAVAStrategyID       = "dynamic-dca-va-btc-spot"
	DrawdownAccumStrategyID      = "drawdown-accum-btc-spot"
	KellyLiteStrategyID          = "kelly-lite-btc-spot"
)

var Manifests = []strategy.Manifest{
	{
		StrategyID:  CPPITIPPStrategyID,
		Name:        "CPPI TIPP BTC Spot",
		Version:     Version,
		IsSpot:      true,
		Description: "Long-only BTC spot prototype profile for floor-budget exposure control.",
	},
	{
		StrategyID:  EMARegimeStrategyID,
		Name:        "EMA Regime BTC Spot",
		Version:     Version,
		IsSpot:      true,
		Description: "Long-only BTC spot prototype profile for fast/slow EMA regime switching.",
	},
	{
		StrategyID:  InventoryRebalanceStrategyID,
		Name:        "Inventory Rebalance BTC Spot",
		Version:     Version,
		IsSpot:      true,
		Description: "Long-only BTC spot prototype profile for inventory-biased mean-reversion rebalancing.",
	},
	{
		StrategyID:  DynamicDCAVAStrategyID,
		Name:        "Dynamic DCA VA BTC Spot",
		Version:     Version,
		IsSpot:      true,
		Description: "Long-only BTC spot prototype profile for dynamic DCA and value-averaging deployment.",
	},
	{
		StrategyID:  DrawdownAccumStrategyID,
		Name:        "Drawdown Accum BTC Spot",
		Version:     Version,
		IsSpot:      true,
		Description: "Long-only BTC spot prototype profile for drawdown-sensitive accumulation.",
	},
	{
		StrategyID:  KellyLiteStrategyID,
		Name:        "Kelly Lite BTC Spot",
		Version:     Version,
		IsSpot:      true,
		Description: "Long-only BTC spot prototype profile for conservative Kelly-style position sizing.",
	},
}

func IsStrategyID(strategyID string) bool {
	for _, manifest := range Manifests {
		if manifest.StrategyID == strategyID {
			return true
		}
	}
	return false
}

func DefaultTrendvolParams(strategyID string) trendvol.Params {
	params := trendvol.DefaultParams()
	config := trendvol.DefaultConfig()

	switch strategyID {
	case CPPITIPPStrategyID:
		config.FastN = 34
		config.SlowN = 180
		config.VolN = 45
		config.VolShortN = 16
		config.VolLongN = 120
		config.SigmaTarget = 0.025
		config.TrendActivation = 0.00
		config.SigmoidK = 1.40
		config.VolRatioCut = 1.60
		config.CrashWeightCap = 0.05
		config.MaxWeightCap = 0.60
		config.RebalanceBand = 0.040
		config.MaxWeightStep = 0.100
	case EMARegimeStrategyID:
		config.FastN = 18
		config.SlowN = 150
		config.VolN = 35
		config.VolShortN = 12
		config.VolLongN = 100
		config.SigmaTarget = 0.032
		config.TrendActivation = 0.10
		config.SigmoidK = 2.40
		config.VolRatioCut = 1.80
		config.CrashWeightCap = 0.08
		config.MaxWeightCap = 0.75
		config.RebalanceBand = 0.035
		config.MaxWeightStep = 0.120
	case InventoryRebalanceStrategyID:
		config.FastN = 34
		config.SlowN = 160
		config.VolN = 45
		config.VolShortN = 16
		config.VolLongN = 120
		config.SigmaTarget = 0.028
		config.TrendActivation = -0.05
		config.SigmoidK = 1.20
		config.VolRatioCut = 2.00
		config.CrashWeightCap = 0.20
		config.MaxWeightCap = 0.55
		config.RebalanceBand = 0.050
		config.MaxWeightStep = 0.080
	case DynamicDCAVAStrategyID:
		config.FastN = 55
		config.SlowN = 220
		config.VolN = 60
		config.VolShortN = 21
		config.VolLongN = 150
		config.SigmaTarget = 0.022
		config.TrendActivation = -0.20
		config.SigmoidK = 1.00
		config.VolRatioCut = 1.70
		config.CrashWeightCap = 0.18
		config.MaxWeightCap = 0.50
		config.RebalanceBand = 0.045
		config.MaxWeightStep = 0.070
	case DrawdownAccumStrategyID:
		config.FastN = 21
		config.SlowN = 180
		config.VolN = 30
		config.VolShortN = 10
		config.VolLongN = 120
		config.SigmaTarget = 0.030
		config.TrendActivation = -0.25
		config.SigmoidK = 1.10
		config.VolRatioCut = 1.50
		config.CrashWeightCap = 0.12
		config.MaxWeightCap = 0.65
		config.RebalanceBand = 0.035
		config.MaxWeightStep = 0.090
	case KellyLiteStrategyID:
		config.FastN = 30
		config.SlowN = 200
		config.VolN = 60
		config.VolShortN = 21
		config.VolLongN = 150
		config.SigmaTarget = 0.026
		config.TrendActivation = 0.15
		config.SigmoidK = 1.80
		config.VolRatioCut = 1.80
		config.CrashWeightCap = 0.10
		config.MaxWeightCap = 0.45
		config.RebalanceBand = 0.040
		config.MaxWeightStep = 0.080
	}

	params.Config = trendvol.ClampConfig(config)
	return params
}

func DecodeTrendvolParams(strategyID string, raw []byte) (trendvol.Params, error) {
	if len(raw) == 0 {
		return DefaultTrendvolParams(strategyID), nil
	}
	return trendvol.DecodeParams(raw)
}
