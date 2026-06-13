package api

import (
	"context"
	"testing"
	"time"

	"quantsaas/internal/quant"
	saastemplates "quantsaas/internal/saas/templates"
)

func TestBuiltinSpotTemplatesAreSupportedByBacktestPipeline(t *testing.T) {
	bars := syntheticBacktestTemplateBars(520)
	evalStartMS := bars[220].OpenTime

	for _, manifest := range saastemplates.BuiltinManifests() {
		if !manifest.IsSpot {
			continue
		}

		t.Run(manifest.StrategyID, func(t *testing.T) {
			params, err := defaultBacktestParams(manifest.StrategyID)
			if err != nil {
				t.Fatalf("default backtest params: %v", err)
			}

			decoded, err := decodeBacktestParams(manifest.StrategyID, nil)
			if err != nil {
				t.Fatalf("decode default backtest params: %v", err)
			}
			if decoded == nil {
				t.Fatalf("decode default backtest params returned nil")
			}

			params, err = withBacktestSpawnPoint(manifest.StrategyID, params, &quant.SpawnPoint{
				Policy: quant.CapitalPolicy{
					InitialCapitalUSDT: 1000,
					MonthlyInjectUSDT:  0,
				},
				Risk: quant.RiskBounds{
					MinOrderUSDT: quant.DefaultMinOrderUSDT,
				},
			})
			if err != nil {
				t.Fatalf("apply backtest spawn point: %v", err)
			}

			if _, err := runBacktestForStrategy(context.Background(), manifest.StrategyID, bars, evalStartMS, params); err != nil {
				t.Fatalf("run backtest: %v", err)
			}
		})
	}
}

func syntheticBacktestTemplateBars(count int) []quant.Bar {
	start := time.Date(2024, time.January, 1, 0, 0, 0, 0, time.UTC)
	bars := make([]quant.Bar, 0, count)
	price := 42000.0
	for i := 0; i < count; i++ {
		price *= 1 + 0.001*float64((i%13)-6)
		if price <= 0 {
			price = 42000
		}
		openTime := start.AddDate(0, 0, i).UnixMilli()
		bars = append(bars, quant.Bar{
			OpenTime: openTime,
			Open:     price,
			High:     price * 1.01,
			Low:      price * 0.99,
			Close:    price,
			Volume:   100,
		})
	}
	return bars
}
