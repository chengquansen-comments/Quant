package instance

import (
	"testing"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"
	saastemplates "quantsaas/internal/saas/templates"
)

func TestBuiltinSpotTemplatesAreSupportedByInstancePipeline(t *testing.T) {
	closes, timestamps := syntheticTemplateRegistrationSeries(420)

	for _, manifest := range saastemplates.BuiltinManifests() {
		if !manifest.IsSpot {
			continue
		}

		t.Run(manifest.StrategyID, func(t *testing.T) {
			if !isSupportedSpotStrategy(manifest.StrategyID) {
				t.Fatalf("spot template is not accepted by instance creation")
			}

			params := defaultStrategyParams(manifest.StrategyID)
			decoded, err := decodeStrategyParams(manifest.StrategyID, nil)
			if err != nil {
				t.Fatalf("decode default params: %v", err)
			}
			if decoded == nil {
				t.Fatalf("decode default params returned nil")
			}

			params, err = applyInstanceSpawnPointToParams(params, templateRegistrationInstance(manifest.StrategyID))
			if err != nil {
				t.Fatalf("apply instance spawn point: %v", err)
			}

			_, err = runSpotStrategyStep(manifest.StrategyID, quant.StrategyInput{
				Symbol:     "BTCUSDT",
				Closes:     closes,
				Timestamps: timestamps,
				Portfolio: quant.PortfolioSnapshot{
					USDTBalance: 1000,
				},
				RuntimeState: map[string]any{},
				NowMS:        timestamps[len(timestamps)-1],
			}, params)
			if err != nil {
				t.Fatalf("run strategy step: %v", err)
			}
		})
	}
}

func templateRegistrationInstance(strategyID string) store.StrategyInstance {
	return store.StrategyInstance{
		CapitalQuotaUSDT:  1000,
		MonthlyInjectUSDT: 100,
		ColdSealedBTC:     0,
		Template: store.StrategyTemplate{
			StrategyID: strategyID,
		},
	}
}

func syntheticTemplateRegistrationSeries(count int) ([]float64, []int64) {
	start := time.Date(2024, time.January, 1, 0, 0, 0, 0, time.UTC)
	closes := make([]float64, count)
	timestamps := make([]int64, count)
	price := 42000.0
	for i := 0; i < count; i++ {
		price *= 1 + 0.001*float64((i%11)-5)
		if price <= 0 {
			price = 42000
		}
		closes[i] = price
		timestamps[i] = start.AddDate(0, 0, i).UnixMilli()
	}
	return closes, timestamps
}
