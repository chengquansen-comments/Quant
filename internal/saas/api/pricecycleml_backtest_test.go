package api

import (
	"context"
	"testing"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/pricecycleml"
)

func TestPriceCycleMLBacktestCompletesLongHistory(t *testing.T) {
	bars := syntheticBacktestTemplateBars(2600)
	params := pricecycleml.DefaultParams()
	params.SpawnPoint = quant.SpawnPoint{
		Policy: quant.CapitalPolicy{
			InitialCapitalUSDT: 1000,
			MonthlyInjectUSDT:  0,
		},
		Risk: quant.RiskBounds{
			MinOrderUSDT: quant.DefaultMinOrderUSDT,
		},
	}

	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	if _, err := runBacktestForStrategy(ctx, pricecycleml.StrategyID, bars, bars[1200].OpenTime, params); err != nil {
		t.Fatalf("pricecycleml long-history backtest should complete without stalling: %v", err)
	}
}
