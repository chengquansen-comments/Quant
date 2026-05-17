package backtest

import (
	"context"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/sigbalance"
)

type Metrics struct {
	FinalEquity   float64   `json:"final_equity"`
	TotalInjected float64   `json:"total_injected"`
	MaxDrawdown   float64   `json:"max_drawdown"`
	ROI           float64   `json:"roi"`
	EquityCurve   []float64 `json:"equity_curve"`
	DecisionCount int       `json:"decision_count"`
}

type cashFlow struct {
	At     time.Time
	Amount float64
}

func RunSigbalanceBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params sigbalance.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	if len(bars) == 0 {
		return Metrics{}, nil
	}

	evalStartIdx := firstBarIndexAtOrAfter(bars, evalStartMS)
	if evalStartIdx == -1 {
		return Metrics{}, nil
	}

	portfolio := quant.PortfolioSnapshot{}
	lots := make([]quant.SpotLot, 0, 16)
	runtimeState := map[string]any{}
	totalInjected := params.SpawnPoint.Policy.InitialCapitalUSDT
	cashFlows := make([]cashFlow, 0)
	equityCurve := make([]float64, 0, len(bars)-evalStartIdx)
	decisionCount := 0

	startTime := time.UnixMilli(bars[evalStartIdx].OpenTime).UTC()
	lastInjectionYear, lastInjectionMonth := startTime.Year(), startTime.Month()

	for i := range bars {
		select {
		case <-ctx.Done():
			return Metrics{}, ctx.Err()
		default:
		}

		bar := bars[i]
		barTime := time.UnixMilli(bar.OpenTime).UTC()
		if i == evalStartIdx {
			portfolio.USDTBalance = params.SpawnPoint.Policy.InitialCapitalUSDT
			portfolio.ColdSealedBTC = params.SpawnPoint.Policy.ColdSealedBTC
			if params.SpawnPoint.Policy.ColdSealedBTC > 0 {
				lots = append(lots, quant.SpotLot{
					LotType:      quant.SpotLotTypeColdSealed,
					Amount:       params.SpawnPoint.Policy.ColdSealedBTC,
					CostPrice:    bar.Close,
					CreatedAt:    barTime,
					IsColdSealed: true,
				})
			}
		}
		if params.SpawnPoint.Policy.MonthlyInjectUSDT > 0 && bar.OpenTime >= evalStartMS &&
			(barTime.Year() != lastInjectionYear || barTime.Month() != lastInjectionMonth) {
			portfolio.USDTBalance += params.SpawnPoint.Policy.MonthlyInjectUSDT
			totalInjected += params.SpawnPoint.Policy.MonthlyInjectUSDT
			cashFlows = append(cashFlows, cashFlow{At: barTime, Amount: params.SpawnPoint.Policy.MonthlyInjectUSDT})
			lastInjectionYear, lastInjectionMonth = barTime.Year(), barTime.Month()
		}

		portfolio.DeadBTC = quant.DeadBTCTotal(lots)
		portfolio.FloatBTC = quant.FloatBTCTotal(lots)

		if bar.OpenTime >= evalStartMS {
			output := sigbalance.Step(quant.StrategyInput{
				InstanceID:   0,
				Symbol:       "BTCUSDT",
				Closes:       quant.ExtractCloses(bars[:i+1]),
				Timestamps:   quant.ExtractTimestamps(bars[:i+1]),
				Portfolio:    portfolio,
				Lots:         lots,
				RuntimeState: runtimeState,
				NowMS:        bar.OpenTime,
			}, params)

			lots = applyLotTransitions(lots, output.LotTransitions)
			portfolio.DeadBTC = quant.DeadBTCTotal(lots)
			portfolio.FloatBTC = quant.FloatBTCTotal(lots)
			portfolio.USDTBalance, lots = applyOrders(portfolio.USDTBalance, lots, output.Orders, bar.Close, barTime, lotStep, lotMin, params.SpawnPoint.Risk.TakerFeeRate)
			runtimeState = output.RuntimeStateNext
			decisionCount++
		}

		portfolio.DeadBTC = quant.DeadBTCTotal(lots)
		portfolio.FloatBTC = quant.FloatBTCTotal(lots)
		if bar.OpenTime >= evalStartMS {
			totalEquity := portfolio.USDTBalance + (portfolio.DeadBTC+portfolio.FloatBTC+portfolio.ColdSealedBTC)*bar.Close
			equityCurve = append(equityCurve, totalEquity)
		}
	}

	if len(equityCurve) == 0 {
		return Metrics{}, nil
	}

	endTime := time.UnixMilli(bars[len(bars)-1].OpenTime).UTC()
	beginningEquity := params.SpawnPoint.Policy.InitialCapitalUSDT + params.SpawnPoint.Policy.ColdSealedBTC*bars[evalStartIdx].Close
	return Metrics{
		FinalEquity:   equityCurve[len(equityCurve)-1],
		TotalInjected: totalInjected,
		MaxDrawdown:   quant.MaxDrawdown(equityCurve),
		ROI:           modifiedDietzROI(beginningEquity, equityCurve[len(equityCurve)-1], cashFlows, startTime, endTime),
		EquityCurve:   equityCurve,
		DecisionCount: decisionCount,
	}, nil
}

func applyLotTransitions(lots []quant.SpotLot, transitions []quant.LotTransitionIntent) []quant.SpotLot {
	out := lots
	for _, transition := range transitions {
		if transition.FromLotType == quant.SpotLotTypeDeadStack && transition.ToLotType == quant.SpotLotTypeFloating && transition.QtyBTC > 0 {
			res := quant.TransferDeadToFloatingLots(out, transition.QtyBTC)
			out = res.Lots
		}
	}
	return out
}

func applyOrders(usdt float64, lots []quant.SpotLot, orders []quant.TradeIntent, price float64, createdAt time.Time, lotStep, lotMin, feeRate float64) (float64, []quant.SpotLot) {
	currentUSDT := usdt
	currentLots := lots

	for _, order := range orders {
		switch order.Action {
		case "BUY":
			if order.AmountUSDT <= 0 || price <= 0 {
				continue
			}
			spend := quant.RoundToUSDT(minFloat(currentUSDT, order.AmountUSDT))
			if spend < quant.DefaultMinOrderUSDT {
				continue
			}
			qty := spend / price
			qty = normalizeQty(qty, lotStep, lotMin)
			if qty <= 0 {
				continue
			}
			actualSpend := qty * price
			feeBTC := qty * feeRate
			netQty := maxFloat(0, qty-feeBTC)
			currentUSDT -= actualSpend
			currentLots = append(currentLots, quant.SpotLot{
				LotType:   order.LotType,
				Amount:    netQty,
				CostPrice: price,
				CreatedAt: createdAt,
			})
		case "SELL":
			if order.QtyAsset <= 0 || price <= 0 {
				continue
			}
			qty := normalizeQty(order.QtyAsset, lotStep, lotMin)
			if qty <= 0 {
				continue
			}
			var sold float64
			currentLots, sold = reduceFloatingLots(currentLots, qty)
			if sold <= 0 {
				continue
			}
			proceeds := sold * price
			feeUSDT := proceeds * feeRate
			currentUSDT += maxFloat(0, proceeds-feeUSDT)
		}
	}

	return currentUSDT, currentLots
}

func reduceFloatingLots(lots []quant.SpotLot, qty float64) ([]quant.SpotLot, float64) {
	out := make([]quant.SpotLot, 0, len(lots))
	remaining := qty
	sold := 0.0

	for _, lot := range lots {
		if remaining <= 0 || lot.LotType != quant.SpotLotTypeFloating || lot.Amount <= 0 {
			out = append(out, lot)
			continue
		}

		take := minFloat(lot.Amount, remaining)
		lot.Amount -= take
		sold += take
		remaining -= take
		if lot.Amount > 1e-12 {
			out = append(out, lot)
		}
	}

	return out, sold
}

func normalizeQty(qty, lotStep, lotMin float64) float64 {
	if qty <= 0 {
		return 0
	}
	if lotStep > 0 {
		qty = float64(int64(qty/lotStep)) * lotStep
	}
	if lotMin > 0 && qty < lotMin {
		return 0
	}
	return qty
}

func modifiedDietzROI(beginningEquity, endingEquity float64, flows []cashFlow, startTime, endTime time.Time) float64 {
	if beginningEquity <= 0 {
		return 0
	}
	totalDuration := endTime.Sub(startTime)
	weightedBase := beginningEquity
	flowSum := 0.0
	for _, flow := range flows {
		flowSum += flow.Amount
		if totalDuration <= 0 {
			continue
		}
		remaining := endTime.Sub(flow.At)
		weight := quant.ClipFloat64(remaining.Seconds()/totalDuration.Seconds(), 0, 1)
		weightedBase += flow.Amount * weight
	}
	if weightedBase == 0 {
		return 0
	}
	return (endingEquity - beginningEquity - flowSum) / weightedBase
}

func minFloat(a, b float64) float64 {
	if a < b {
		return a
	}
	return b
}

func maxFloat(a, b float64) float64 {
	if a > b {
		return a
	}
	return b
}

func firstBarIndexAtOrAfter(bars []quant.Bar, targetMS int64) int {
	for i, bar := range bars {
		if bar.OpenTime >= targetMS {
			return i
		}
	}
	return -1
}
