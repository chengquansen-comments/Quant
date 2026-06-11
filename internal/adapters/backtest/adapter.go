package backtest

import (
	"context"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/sigbalance"
)

type Metrics struct {
	FinalEquity                float64              `json:"final_equity"`
	TotalInjected              float64              `json:"total_injected"`
	MaxDrawdown                float64              `json:"max_drawdown"`
	ROI                        float64              `json:"roi"`
	DCABaseline                quant.GhostDCAResult `json:"dca_baseline"`
	AlphaROI                   float64              `json:"alpha_roi"`
	DrawdownDelta              float64              `json:"drawdown_delta"`
	EquityCurve                []float64            `json:"equity_curve"`
	DecisionCount              int                  `json:"decision_count"`
	MonthlyReturns             []MonthlyReturn      `json:"monthly_returns"`
	MonthCount                 int                  `json:"month_count"`
	MonthlyTargetROI           float64              `json:"monthly_target_roi"`
	MonthlyTargetHitCount      int                  `json:"monthly_target_hit_count"`
	MonthlyTargetHitRate       float64              `json:"monthly_target_hit_rate"`
	AverageMonthlyROI          float64              `json:"average_monthly_roi"`
	BestMonthlyROI             float64              `json:"best_monthly_roi"`
	WorstMonthlyROI            float64              `json:"worst_monthly_roi"`
	LosingMonthCount           int                  `json:"losing_month_count"`
	MaxConsecutiveLosingMonths int                  `json:"max_consecutive_losing_months"`
}

type cashFlow struct {
	At     time.Time
	Amount float64
}

const monthlyTargetROI = 0.10

type MonthlyReturn struct {
	Month           string  `json:"month"`
	BeginningEquity float64 `json:"beginning_equity"`
	EndingEquity    float64 `json:"ending_equity"`
	CashFlow        float64 `json:"cash_flow"`
	ROI             float64 `json:"roi"`
	MaxDrawdown     float64 `json:"max_drawdown"`
	TargetHit       bool    `json:"target_hit"`
}

type equityPoint struct {
	At     time.Time
	Equity float64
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
	equityPoints := make([]equityPoint, 0, len(bars)-evalStartIdx)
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
			equityPoints = append(equityPoints, equityPoint{At: barTime, Equity: totalEquity})
		}
	}

	if len(equityCurve) == 0 {
		return Metrics{}, nil
	}

	endTime := time.UnixMilli(bars[len(bars)-1].OpenTime).UTC()
	beginningEquity := params.SpawnPoint.Policy.InitialCapitalUSDT + params.SpawnPoint.Policy.ColdSealedBTC*bars[evalStartIdx].Close
	dcaBaseline := quant.SimulateGhostDCA(bars[evalStartIdx:], quant.GhostDCAConfig{
		InitialCapitalUSDT: beginningEquity,
		MonthlyInjectUSDT:  params.SpawnPoint.Policy.MonthlyInjectUSDT,
	})
	roi := modifiedDietzROI(beginningEquity, equityCurve[len(equityCurve)-1], cashFlows, startTime, endTime)
	maxDrawdown := quant.MaxDrawdown(equityCurve)
	metrics := Metrics{
		FinalEquity:   equityCurve[len(equityCurve)-1],
		TotalInjected: totalInjected,
		MaxDrawdown:   maxDrawdown,
		ROI:           roi,
		DCABaseline:   dcaBaseline,
		AlphaROI:      roi - dcaBaseline.ROI,
		DrawdownDelta: maxDrawdown - dcaBaseline.MaxDrawdown,
		EquityCurve:   equityCurve,
		DecisionCount: decisionCount,
	}
	attachMonthlyMetrics(&metrics, equityPoints, beginningEquity, cashFlows)
	return metrics, nil
}

func attachMonthlyMetrics(metrics *Metrics, points []equityPoint, beginningEquity float64, flows []cashFlow) {
	monthlyReturns := computeMonthlyReturns(points, beginningEquity, flows, monthlyTargetROI)
	metrics.MonthlyReturns = monthlyReturns
	metrics.MonthlyTargetROI = monthlyTargetROI
	metrics.MonthCount = len(monthlyReturns)
	if len(monthlyReturns) == 0 {
		return
	}

	best := monthlyReturns[0].ROI
	worst := monthlyReturns[0].ROI
	sum := 0.0
	currentLosingStreak := 0
	for _, item := range monthlyReturns {
		sum += item.ROI
		if item.ROI > best {
			best = item.ROI
		}
		if item.ROI < worst {
			worst = item.ROI
		}
		if item.TargetHit {
			metrics.MonthlyTargetHitCount++
		}
		if item.ROI < 0 {
			metrics.LosingMonthCount++
			currentLosingStreak++
			if currentLosingStreak > metrics.MaxConsecutiveLosingMonths {
				metrics.MaxConsecutiveLosingMonths = currentLosingStreak
			}
		} else {
			currentLosingStreak = 0
		}
	}

	metrics.AverageMonthlyROI = sum / float64(len(monthlyReturns))
	metrics.BestMonthlyROI = best
	metrics.WorstMonthlyROI = worst
	metrics.MonthlyTargetHitRate = float64(metrics.MonthlyTargetHitCount) / float64(len(monthlyReturns))
}

func computeMonthlyReturns(points []equityPoint, beginningEquity float64, flows []cashFlow, targetROI float64) []MonthlyReturn {
	if len(points) == 0 {
		return nil
	}

	out := make([]MonthlyReturn, 0, len(points)/28+1)
	monthStart := 0
	periodBeginningEquity := beginningEquity
	for monthStart < len(points) {
		year, month := points[monthStart].At.Year(), points[monthStart].At.Month()
		monthEnd := monthStart
		monthEquityCurve := []float64{periodBeginningEquity}
		for monthEnd < len(points) && sameMonth(points[monthEnd].At, year, month) {
			monthEquityCurve = append(monthEquityCurve, points[monthEnd].Equity)
			monthEnd++
		}

		startTime := points[monthStart].At
		endTime := points[monthEnd-1].At
		endingEquity := points[monthEnd-1].Equity
		monthFlows := cashFlowsForMonth(flows, year, month)
		cashFlowTotal := 0.0
		for _, flow := range monthFlows {
			cashFlowTotal += flow.Amount
		}

		roi := modifiedDietzROI(periodBeginningEquity, endingEquity, monthFlows, startTime, endTime)
		out = append(out, MonthlyReturn{
			Month:           startTime.Format("2006-01"),
			BeginningEquity: periodBeginningEquity,
			EndingEquity:    endingEquity,
			CashFlow:        cashFlowTotal,
			ROI:             roi,
			MaxDrawdown:     quant.MaxDrawdown(monthEquityCurve),
			TargetHit:       roi >= targetROI,
		})

		periodBeginningEquity = endingEquity
		monthStart = monthEnd
	}

	return out
}

func cashFlowsForMonth(flows []cashFlow, year int, month time.Month) []cashFlow {
	out := make([]cashFlow, 0, 1)
	for _, flow := range flows {
		if sameMonth(flow.At, year, month) {
			out = append(out, flow)
		}
	}
	return out
}

func sameMonth(value time.Time, year int, month time.Month) bool {
	return value.Year() == year && value.Month() == month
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
