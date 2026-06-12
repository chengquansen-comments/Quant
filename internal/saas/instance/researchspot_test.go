package instance

import (
	"testing"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/donchian"
	"quantsaas/internal/strategies/researchspot"
	"quantsaas/internal/strategies/trendvol"
)

func TestResearchSpotStrategiesRouteToTrendvolStep(t *testing.T) {
	closes := make([]float64, 320)
	timestamps := make([]int64, len(closes))
	for i := range closes {
		closes[i] = 10000 + float64(i)*25
		timestamps[i] = int64(i+1) * 86_400_000
	}

	input := quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: timestamps,
		Portfolio: quant.PortfolioSnapshot{
			USDTBalance: 1000,
		},
		NowMS: timestamps[len(timestamps)-1],
	}

	for _, manifest := range researchspot.Manifests {
		if !isSupportedSpotStrategy(manifest.StrategyID) {
			t.Fatalf("expected %s to be supported", manifest.StrategyID)
		}
		params, ok := defaultStrategyParams(manifest.StrategyID).(trendvol.Params)
		if !ok {
			t.Fatalf("expected %s default params to use trendvol params", manifest.StrategyID)
		}
		output, err := runSpotStrategyStep(manifest.StrategyID, input, params)
		if err != nil {
			t.Fatalf("run %s: %v", manifest.StrategyID, err)
		}
		if output.RuntimeStateNext == nil {
			t.Fatalf("expected runtime state for %s", manifest.StrategyID)
		}
	}
}

func TestDonchianStrategyRoutesToDonchianStep(t *testing.T) {
	closes := make([]float64, 80)
	timestamps := make([]int64, len(closes))
	for i := range closes {
		closes[i] = 10000
		timestamps[i] = int64(i+1) * 86_400_000
	}
	closes[len(closes)-1] = 10600

	input := quant.StrategyInput{
		Symbol:     "BTCUSDT",
		Closes:     closes,
		Timestamps: timestamps,
		Portfolio: quant.PortfolioSnapshot{
			USDTBalance: 1000,
		},
		NowMS: timestamps[len(timestamps)-1],
	}

	if !isSupportedSpotStrategy(donchian.StrategyID) {
		t.Fatalf("expected %s to be supported", donchian.StrategyID)
	}
	params, ok := defaultStrategyParams(donchian.StrategyID).(donchian.Params)
	if !ok {
		t.Fatalf("expected donchian default params to use donchian params")
	}
	output, err := runSpotStrategyStep(donchian.StrategyID, input, params)
	if err != nil {
		t.Fatalf("run donchian: %v", err)
	}
	if output.RuntimeStateNext == nil {
		t.Fatalf("expected runtime state for donchian")
	}
}
