package backtest

import (
	"context"
	"math"
	"sort"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/hkipo"
)

type HKIPOEvent struct {
	Candidate                   hkipo.CandidateSnapshot `json:"candidate"`
	ActualAllocationRate        float64                 `json:"actual_allocation_rate"`
	ActualAllocationRatesByLots map[int]float64         `json:"actual_allocation_rates_by_lots,omitempty"`
	ActualExitReturnPct         float64                 `json:"actual_exit_return_pct"`
	ActualCostPct               float64                 `json:"actual_cost_pct,omitempty"`
}

type HKIPOBatch struct {
	DecisionMS int64        `json:"decision_ms"`
	Events     []HKIPOEvent `json:"events"`
}

type HKIPOMetrics struct {
	StartingCashHKD      float64             `json:"starting_cash_hkd"`
	FinalCashHKD         float64             `json:"final_cash_hkd"`
	NetProfitHKD         float64             `json:"net_profit_hkd"`
	ROI                  float64             `json:"roi"`
	MaxDrawdown          float64             `json:"max_drawdown"`
	EquityCurve          []float64           `json:"equity_curve"`
	DecisionCount        int                 `json:"decision_count"`
	SubscribeCount       int                 `json:"subscribe_count"`
	SettledCount         int                 `json:"settled_count"`
	MissingActualCount   int                 `json:"missing_actual_allocation_count"`
	SkipCount            int                 `json:"skip_count"`
	WinCount             int                 `json:"win_count"`
	LossCount            int                 `json:"loss_count"`
	Day1UpCount          int                 `json:"day1_up_count"`
	Day1DownCount        int                 `json:"day1_down_count"`
	Day1FlatCount        int                 `json:"day1_flat_count"`
	Day1UpRate           float64             `json:"day1_up_rate"`
	AverageDay1ReturnPct float64             `json:"average_day1_return_pct"`
	TotalApplicationHKD  float64             `json:"total_application_hkd"`
	TotalAllocatedHKD    float64             `json:"total_allocated_hkd"`
	TotalCostHKD         float64             `json:"total_cost_hkd"`
	Trades               []HKIPOTradeOutcome `json:"trades"`
}

type HKIPOTradeOutcome struct {
	DecisionMS                        int64   `json:"decision_ms"`
	StockCode                         string  `json:"stock_code"`
	Name                              string  `json:"name,omitempty"`
	NameZH                            string  `json:"name_zh,omitempty"`
	Action                            string  `json:"action"`
	PublicSubscriptionMultiple        float64 `json:"public_subscription_multiple,omitempty"`
	MarginSubscriptionMultiple        float64 `json:"margin_subscription_multiple,omitempty"`
	InternationalSubscriptionMultiple float64 `json:"international_subscription_multiple,omitempty"`
	ApplicationLots                   int     `json:"application_lots,omitempty"`
	ApplicationAmountHKD              float64 `json:"application_amount_hkd,omitempty"`
	CashRequiredHKD                   float64 `json:"cash_required_hkd,omitempty"`
	ExecutionMode                     string  `json:"execution_mode,omitempty"`
	PredictedAllocationRate           float64 `json:"predicted_allocation_rate,omitempty"`
	PredictedAllocatedHKD             float64 `json:"predicted_allocated_hkd,omitempty"`
	PredictedDay1ReturnPct            float64 `json:"predicted_day1_return_pct,omitempty"`
	AllocatedHKD                      float64 `json:"allocated_hkd,omitempty"`
	RealizedPnLHKD                    float64 `json:"realized_pnl_hkd"`
	ActualExitReturnPct               float64 `json:"actual_exit_return_pct,omitempty"`
	ActualAllocationRate              float64 `json:"actual_allocation_rate,omitempty"`
	ActualAllocationSource            string  `json:"actual_allocation_source,omitempty"`
	Settled                           bool    `json:"settled"`
	ExpectedNetHKD                    float64 `json:"expected_net_hkd"`
	ExpectedNetPct                    float64 `json:"expected_net_pct"`
	CashAfterSettlementHKD            float64 `json:"cash_after_settlement_hkd"`
}

type pendingHKIPOSettlement struct {
	StartMS         int64
	ReleaseMS       int64
	CashRequiredHKD float64
	PnLHKD          float64
	Activated       bool
}

const hkipoBacktestDayMS int64 = 24 * 60 * 60 * 1000

func RunHKIPOBacktest(
	ctx context.Context,
	batches []HKIPOBatch,
	startingCashHKD float64,
	params hkipo.Params,
) (HKIPOMetrics, error) {
	if startingCashHKD <= 0 {
		return HKIPOMetrics{}, nil
	}

	ordered := append([]HKIPOBatch(nil), batches...)
	sort.SliceStable(ordered, func(i, j int) bool {
		return ordered[i].DecisionMS < ordered[j].DecisionMS
	})
	fundingWindowEnabled := params.Config.FundingWindowMaxGapDays > 0
	if fundingWindowEnabled {
		ordered = mergeHKIPOFundingWindowBatches(ordered, params.Config)
	}

	cash := startingCashHKD
	pendingSettlements := make([]pendingHKIPOSettlement, 0)
	runtimeState := map[string]any{}
	equityCurve := []float64{cash}
	trades := make([]HKIPOTradeOutcome, 0)
	day1ReturnSum := 0.0
	day1ReturnCount := 0
	metrics := HKIPOMetrics{
		StartingCashHKD: startingCashHKD,
	}

	for _, batch := range ordered {
		select {
		case <-ctx.Done():
			return HKIPOMetrics{}, ctx.Err()
		default:
		}
		if len(batch.Events) == 0 {
			continue
		}
		if fundingWindowEnabled {
			pendingSettlements, cash = advanceHKIPOFundingSettlements(pendingSettlements, batch.DecisionMS, cash)
		}

		candidates := make([]hkipo.CandidateSnapshot, 0, len(batch.Events))
		eventsByCode := make(map[string]HKIPOEvent, len(batch.Events))
		for _, event := range batch.Events {
			candidate := event.Candidate
			if candidate.DecisionMS <= 0 {
				candidate.DecisionMS = batch.DecisionMS
			}
			event.Candidate = candidate
			candidates = append(candidates, candidate)
			eventsByCode[candidate.StockCode] = event
		}

		output := hkipo.Step(hkipo.Input{
			NowMS:            batch.DecisionMS,
			AvailableCashHKD: cash,
			Candidates:       candidates,
			RuntimeState:     runtimeState,
		}, params)
		runtimeState = output.RuntimeStateNext
		metrics.DecisionCount++

		remainingBatchCash := cash
		batchPnL := 0.0
		for _, intent := range output.Subscriptions {
			event, ok := eventsByCode[intent.StockCode]
			if !ok {
				continue
			}
			if intent.Action != hkipo.ActionSubscribe {
				metrics.SkipCount++
				trades = append(trades, HKIPOTradeOutcome{
					DecisionMS:                        batch.DecisionMS,
					StockCode:                         intent.StockCode,
					Name:                              event.Candidate.Name,
					NameZH:                            event.Candidate.NameZH,
					Action:                            intent.Action,
					PublicSubscriptionMultiple:        event.Candidate.PublicSubscriptionMultiple,
					MarginSubscriptionMultiple:        event.Candidate.MarginSubscriptionMultiple,
					InternationalSubscriptionMultiple: event.Candidate.InternationalSubscriptionMultiple,
					ExpectedNetHKD:                    intent.ExpectedNetHKD,
					ExpectedNetPct:                    intent.ExpectedNetPct,
					PredictedAllocationRate:           intent.AllocationRate,
					PredictedAllocatedHKD:             roundHKD(intent.ExpectedAllocationHKD),
					PredictedDay1ReturnPct:            intent.ExpectedReturnPct,
					CashAfterSettlementHKD:            roundHKD(cash),
				})
				continue
			}

			application := intent.ApplicationAmountHKD
			applicationLots := applicationLotsForBacktest(event.Candidate, application)
			cashRequired := hkipo.CashRequiredForIntentHKD(intent, params)
			if application <= 0 || cashRequired <= 0 || (!fundingWindowEnabled && cashRequired > remainingBatchCash+0.01) {
				continue
			}
			if !fundingWindowEnabled {
				remainingBatchCash = math.Max(0, remainingBatchCash-cashRequired)
			}

			metrics.SubscribeCount++
			metrics.TotalApplicationHKD += application
			allocationRate, allocationSource, hasActualAllocation := actualAllocationRateForIntent(event, intent)
			if !hasActualAllocation {
				metrics.MissingActualCount++
			}

			allocated := application * allocationRate
			costPct := maxFloat(0, event.ActualCostPct)
			cost := 0.0
			if costPct == 0 {
				cost = estimatedHKIPOSettlementCostHKD(event.Candidate, application, allocationRate, params, intent.ExecutionMode)
			} else {
				cost = application*costPct + hkipo.FixedApplicationFeeHKDForExecution(params, intent.ExecutionMode)
			}
			pnl := allocated*event.ActualExitReturnPct - cost

			if fundingWindowEnabled {
				pendingSettlements = append(pendingSettlements, pendingHKIPOSettlement{
					StartMS:         hkipoBacktestStartMS(event.Candidate, batch.DecisionMS),
					ReleaseMS:       hkipoBacktestReleaseMS(event.Candidate, batch.DecisionMS, params.Config),
					CashRequiredHKD: cashRequired,
					PnLHKD:          pnl,
				})
			} else {
				batchPnL += pnl
			}
			if hasActualAllocation {
				metrics.SettledCount++
			}
			metrics.TotalAllocatedHKD += allocated
			metrics.TotalCostHKD += cost
			if pnl >= 0 {
				metrics.WinCount++
			} else {
				metrics.LossCount++
			}
			switch {
			case event.ActualExitReturnPct > 0:
				metrics.Day1UpCount++
			case event.ActualExitReturnPct < 0:
				metrics.Day1DownCount++
			default:
				metrics.Day1FlatCount++
			}
			day1ReturnSum += event.ActualExitReturnPct
			day1ReturnCount++

			trades = append(trades, HKIPOTradeOutcome{
				DecisionMS:                        batch.DecisionMS,
				StockCode:                         intent.StockCode,
				Name:                              event.Candidate.Name,
				NameZH:                            event.Candidate.NameZH,
				Action:                            intent.Action,
				PublicSubscriptionMultiple:        event.Candidate.PublicSubscriptionMultiple,
				MarginSubscriptionMultiple:        event.Candidate.MarginSubscriptionMultiple,
				InternationalSubscriptionMultiple: event.Candidate.InternationalSubscriptionMultiple,
				ApplicationLots:                   applicationLots,
				ApplicationAmountHKD:              roundHKD(application),
				CashRequiredHKD:                   roundHKD(cashRequired),
				ExecutionMode:                     intent.ExecutionMode,
				PredictedAllocationRate:           intent.AllocationRate,
				PredictedAllocatedHKD:             roundHKD(intent.ExpectedAllocationHKD),
				PredictedDay1ReturnPct:            intent.ExpectedReturnPct,
				AllocatedHKD:                      roundHKD(allocated),
				RealizedPnLHKD:                    roundHKD(pnl),
				ActualExitReturnPct:               event.ActualExitReturnPct,
				ActualAllocationRate:              allocationRate,
				ActualAllocationSource:            allocationSource,
				Settled:                           true,
				ExpectedNetHKD:                    intent.ExpectedNetHKD,
				ExpectedNetPct:                    intent.ExpectedNetPct,
				CashAfterSettlementHKD:            roundHKD(hkipoTradeCashAfterSettlement(cash, batchPnL, cashRequired, pnl, fundingWindowEnabled)),
			})
		}

		if !fundingWindowEnabled {
			cash += batchPnL
		} else {
			pendingSettlements, cash = advanceHKIPOFundingSettlements(pendingSettlements, batch.DecisionMS, cash)
		}
		equityCurve = append(equityCurve, cash+pendingHKIPOPrincipal(pendingSettlements))
	}
	if fundingWindowEnabled && len(pendingSettlements) > 0 {
		cash += settleAllHKIPOSettlements(pendingSettlements)
		equityCurve = append(equityCurve, cash)
	}

	metrics.FinalCashHKD = roundHKD(cash)
	metrics.NetProfitHKD = roundHKD(cash - startingCashHKD)
	metrics.ROI = roi(startingCashHKD, cash)
	metrics.MaxDrawdown = quant.MaxDrawdown(equityCurve)
	metrics.EquityCurve = roundCurve(equityCurve)
	if day1ReturnCount > 0 {
		metrics.Day1UpRate = float64(metrics.Day1UpCount) / float64(day1ReturnCount)
		metrics.AverageDay1ReturnPct = day1ReturnSum / float64(day1ReturnCount)
	}
	metrics.TotalApplicationHKD = roundHKD(metrics.TotalApplicationHKD)
	metrics.TotalAllocatedHKD = roundHKD(metrics.TotalAllocatedHKD)
	metrics.TotalCostHKD = roundHKD(metrics.TotalCostHKD)
	metrics.Trades = trades
	return metrics, nil
}

func mergeHKIPOFundingWindowBatches(batches []HKIPOBatch, config hkipo.ModelConfig) []HKIPOBatch {
	if config.FundingWindowMaxGapDays <= 0 || len(batches) <= 1 {
		return batches
	}
	maxGapMS := int64(config.FundingWindowMaxGapDays) * hkipoBacktestDayMS
	out := make([]HKIPOBatch, 0, len(batches))
	current := stampHKIPOBatchDecision(batches[0])
	lastDecisionMS := batches[0].DecisionMS
	for _, rawBatch := range batches[1:] {
		batch := stampHKIPOBatchDecision(rawBatch)
		if batch.DecisionMS-lastDecisionMS <= maxGapMS {
			current.Events = append(current.Events, batch.Events...)
		} else {
			out = append(out, current)
			current = batch
		}
		lastDecisionMS = batch.DecisionMS
	}
	out = append(out, current)
	return out
}

func stampHKIPOBatchDecision(batch HKIPOBatch) HKIPOBatch {
	for i := range batch.Events {
		if batch.Events[i].Candidate.DecisionMS <= 0 {
			batch.Events[i].Candidate.DecisionMS = batch.DecisionMS
		}
	}
	return batch
}

func advanceHKIPOFundingSettlements(pending []pendingHKIPOSettlement, decisionMS int64, cash float64) ([]pendingHKIPOSettlement, float64) {
	if len(pending) == 0 {
		return nil, cash
	}
	decisionDay := hkipoBacktestFundingDay(decisionMS)
	remaining := make([]pendingHKIPOSettlement, 0, len(pending))
	for _, settlement := range pending {
		if !settlement.Activated && hkipoBacktestFundingDay(settlement.StartMS) <= decisionDay {
			cash -= settlement.CashRequiredHKD
			settlement.Activated = true
		}
		if settlement.Activated && hkipoBacktestFundingDay(settlement.ReleaseMS) < decisionDay {
			cash += settlement.CashRequiredHKD + settlement.PnLHKD
			continue
		}
		remaining = append(remaining, settlement)
	}
	return remaining, cash
}

func settleAllHKIPOSettlements(pending []pendingHKIPOSettlement) float64 {
	total := 0.0
	for _, settlement := range pending {
		if settlement.Activated {
			total += settlement.CashRequiredHKD + settlement.PnLHKD
		} else {
			total += settlement.PnLHKD
		}
	}
	return total
}

func pendingHKIPOPrincipal(pending []pendingHKIPOSettlement) float64 {
	total := 0.0
	for _, settlement := range pending {
		if settlement.Activated {
			total += settlement.CashRequiredHKD
		}
	}
	return total
}

func hkipoTradeCashAfterSettlement(cash, batchPnL, cashRequired, pnl float64, fundingWindowEnabled bool) float64 {
	if fundingWindowEnabled {
		return cash + cashRequired + pnl
	}
	return cash + batchPnL
}

func hkipoBacktestStartMS(candidate hkipo.CandidateSnapshot, batchDecisionMS int64) int64 {
	if candidate.DecisionMS > 0 {
		return candidate.DecisionMS
	}
	return batchDecisionMS
}

func hkipoBacktestReleaseMS(candidate hkipo.CandidateSnapshot, batchDecisionMS int64, config hkipo.ModelConfig) int64 {
	if candidate.CashReleaseMS > 0 {
		return candidate.CashReleaseMS
	}
	decisionMS := candidate.DecisionMS
	if decisionMS <= 0 {
		decisionMS = batchDecisionMS
	}
	if candidate.DaysLocked > 0 {
		return decisionMS + int64(candidate.DaysLocked)*hkipoBacktestDayMS
	}
	if candidate.ListingMS > 0 {
		return candidate.ListingMS
	}
	return decisionMS + int64(config.DefaultDaysLocked)*hkipoBacktestDayMS
}

func hkipoBacktestFundingDay(ms int64) int64 {
	if ms <= 0 {
		return 0
	}
	return ms / hkipoBacktestDayMS
}

func actualAllocationRateForIntent(event HKIPOEvent, intent hkipo.SubscriptionIntent) (float64, string, bool) {
	lots := applicationLotsForBacktest(event.Candidate, intent.ApplicationAmountHKD)
	if lots > 0 && len(event.ActualAllocationRatesByLots) > 0 {
		if rate := quant.ClipFloat64(event.ActualAllocationRatesByLots[lots], 0, 1); rate > 0 {
			return rate, "official_allotment_ladder", true
		}
	}
	if rate := quant.ClipFloat64(event.ActualAllocationRate, 0, 1); rate > 0 {
		return rate, "event_actual_allocation_rate", true
	}
	return quant.ClipFloat64(intent.AllocationRate, 0, 1), "model_estimated_allocation_rate", false
}

func applicationLotsForBacktest(candidate hkipo.CandidateSnapshot, applicationAmountHKD float64) int {
	lotAmount := candidate.OfferPriceHKD * float64(candidate.BoardLotSize)
	if lotAmount <= 0 || applicationAmountHKD <= 0 {
		return 0
	}
	return int(math.Round(applicationAmountHKD / lotAmount))
}

func estimatedHKIPOSettlementCostHKD(candidate hkipo.CandidateSnapshot, applicationAmountHKD, allocationRate float64, params hkipo.Params, executionMode string) float64 {
	if applicationAmountHKD <= 0 {
		return 0
	}
	allocatedHKD := applicationAmountHKD * quant.ClipFloat64(allocationRate, 0, 1)
	return allocatedHKD*(maxFloat(0, candidate.FeePct)+maxFloat(0, candidate.FXCostPct)) +
		hkipo.FixedApplicationFeeHKDForExecution(params, executionMode)
}

func roi(starting, ending float64) float64 {
	if starting <= 0 {
		return 0
	}
	return (ending - starting) / starting
}

func roundCurve(values []float64) []float64 {
	out := make([]float64, len(values))
	for i, value := range values {
		out[i] = roundHKD(value)
	}
	return out
}

func roundHKD(value float64) float64 {
	return math.Round(value*100) / 100
}
