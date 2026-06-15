package backtest

import (
	"context"
	"math"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclebreak"
	"quantsaas/internal/strategies/cycleguard"
	"quantsaas/internal/strategies/cyclepivot"
	"quantsaas/internal/strategies/cyclepivotalpha"
	"quantsaas/internal/strategies/cyclepivotflex"
	"quantsaas/internal/strategies/cyclepivotflexv2"
	"quantsaas/internal/strategies/cyclepivotma"
	"quantsaas/internal/strategies/cyclepivotplus"
	"quantsaas/internal/strategies/cyclesig"
	"quantsaas/internal/strategies/cyclesigdonchian"
	"quantsaas/internal/strategies/donchian"
	"quantsaas/internal/strategies/pricecycleml"
	"quantsaas/internal/strategies/sigbalance"
	"quantsaas/internal/strategies/trendvol"
)

type Metrics struct {
	FinalEquity                float64                   `json:"final_equity"`
	TotalInjected              float64                   `json:"total_injected"`
	MaxDrawdown                float64                   `json:"max_drawdown"`
	ROI                        float64                   `json:"roi"`
	CAGR                       float64                   `json:"cagr"`
	MAR                        float64                   `json:"mar"`
	Sharpe                     float64                   `json:"sharpe"`
	Sortino                    float64                   `json:"sortino"`
	DCABaseline                quant.GhostDCAResult      `json:"dca_baseline"`
	AlphaROI                   float64                   `json:"alpha_roi"`
	DrawdownDelta              float64                   `json:"drawdown_delta"`
	EquityCurve                []float64                 `json:"equity_curve"`
	EquityTimestamps           []int64                   `json:"equity_timestamps"`
	BTCPriceCurve              []float64                 `json:"btc_price_curve"`
	TotalBudgetCurve           []float64                 `json:"total_budget_curve"`
	BTCAllInCurve              []float64                 `json:"btc_all_in_curve"`
	DecisionCount              int                       `json:"decision_count"`
	MonthlyReturns             []MonthlyReturn           `json:"monthly_returns"`
	MonthCount                 int                       `json:"month_count"`
	MonthlyTargetROI           float64                   `json:"monthly_target_roi"`
	MonthlyTargetHitCount      int                       `json:"monthly_target_hit_count"`
	MonthlyTargetHitRate       float64                   `json:"monthly_target_hit_rate"`
	AverageMonthlyROI          float64                   `json:"average_monthly_roi"`
	BestMonthlyROI             float64                   `json:"best_monthly_roi"`
	WorstMonthlyROI            float64                   `json:"worst_monthly_roi"`
	LosingMonthCount           int                       `json:"losing_month_count"`
	MaxConsecutiveLosingMonths int                       `json:"max_consecutive_losing_months"`
	RebalanceEvents            []RebalanceEvent          `json:"rebalance_events,omitempty"`
	AdaptiveCycleStateSeries   []AdaptiveCycleStatePoint `json:"adaptive_cycle_state_series,omitempty"`
	CapitalFlows               []CapitalFlow             `json:"capital_flows,omitempty"`
	PositionCurve              []float64                 `json:"position_curve,omitempty"`
	Turnover                   float64                   `json:"turnover,omitempty"`
	TradeCount                 int                       `json:"trade_count,omitempty"`
	Trades                     int                       `json:"trades,omitempty"`
	AverageHoldingPeriod       float64                   `json:"average_holding_period,omitempty"`
	TimeInMarket               float64                   `json:"time_in_market,omitempty"`
	WinRate                    float64                   `json:"win_rate,omitempty"`
	ProfitFactor               float64                   `json:"profit_factor,omitempty"`
	FeeImpact                  float64                   `json:"fee_impact,omitempty"`
	SlippageImpact             float64                   `json:"slippage_impact,omitempty"`
	MaxMissedRally             float64                   `json:"max_missed_rally,omitempty"`
	DataQuality                string                    `json:"data_quality,omitempty"`
	CloseOnlyWarning           bool                      `json:"close_only_warning,omitempty"`
	IntradayDiagnosticsApprox  bool                      `json:"intraday_diagnostics_approximate,omitempty"`
	AdaptiveDiagnostics        *AdaptiveDiagnostics      `json:"adaptive_diagnostics,omitempty"`
}

type RebalanceEvent struct {
	TimestampMS     int64                       `json:"timestamp_ms"`
	Price           float64                     `json:"price"`
	Orders          []quant.TradeIntent         `json:"orders,omitempty"`
	LotTransitions  []quant.LotTransitionIntent `json:"lot_transitions,omitempty"`
	PortfolioBefore quant.PortfolioSnapshot     `json:"portfolio_before"`
	PortfolioAfter  quant.PortfolioSnapshot     `json:"portfolio_after"`
	Diagnostics     map[string]any              `json:"diagnostics,omitempty"`
}

type AdaptiveCycleStatePoint struct {
	Date                        string  `json:"date"`
	TimestampMS                 int64   `json:"timestamp_ms"`
	TopState                    string  `json:"top_state,omitempty"`
	BottomState                 string  `json:"bottom_state,omitempty"`
	TopTimeScore                float64 `json:"top_time_score,omitempty"`
	BottomTimeScore             float64 `json:"bottom_time_score,omitempty"`
	TopConfirmationScore        float64 `json:"top_confirmation_score,omitempty"`
	BottomConfirmationScore     float64 `json:"bottom_confirmation_score,omitempty"`
	CandidateTop                bool    `json:"candidate_top,omitempty"`
	ConfirmedTop                bool    `json:"confirmed_top,omitempty"`
	NewATHReset                 bool    `json:"new_ath_reset,omitempty"`
	ReclaimTriggered            bool    `json:"reclaim_triggered,omitempty"`
	PositionCap                 float64 `json:"position_cap,omitempty"`
	TargetPosition              float64 `json:"target_position,omitempty"`
	CurrentPosition             float64 `json:"current_position,omitempty"`
	LegacyTargetPosition        float64 `json:"legacy_target_position,omitempty"`
	OverlayPositionDelta        float64 `json:"overlay_position_delta,omitempty"`
	SellBypassTriggered         bool    `json:"sell_bypass_triggered,omitempty"`
	RiskBypassTriggered         bool    `json:"risk_bypass_triggered,omitempty"`
	DrawdownCapTriggered        bool    `json:"drawdown_cap_triggered,omitempty"`
	CooldownBlockedReduction    bool    `json:"cooldown_blocked_reduction,omitempty"`
	MinDeltaBlockedReduction    bool    `json:"min_delta_blocked_reduction,omitempty"`
	LowTurnoverReductionBlocked bool    `json:"low_turnover_reduction_blocked,omitempty"`
	Action                      string  `json:"action,omitempty"`
}

type cashFlow struct {
	At     time.Time
	Amount float64
}

type CapitalFlow struct {
	TimestampMS      int64   `json:"timestamp_ms"`
	Kind             string  `json:"kind"`
	Amount           float64 `json:"amount"`
	TotalInjected    float64 `json:"total_injected"`
	USDTBalanceAfter float64 `json:"usdt_balance_after"`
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

type stepFunc func(quant.StrategyInput) quant.StrategyOutput

type Scratch struct {
	lots                     []quant.SpotLot
	cashFlows                []cashFlow
	equityCurve              []float64
	equityTimestamps         []int64
	btcPriceCurve            []float64
	injectedCurve            []float64
	totalBudgetCurve         []float64
	btcAllInCurve            []float64
	equityPoints             []equityPoint
	rebalanceEvents          []RebalanceEvent
	adaptiveCycleStateSeries []AdaptiveCycleStatePoint
	capitalFlows             []CapitalFlow
	positionCurve            []float64
}

type preparedWindow struct {
	bars         []quant.Bar
	closes       []float64
	timestamps   []int64
	priceBars    []quant.PriceBar
	evalStartMS  int64
	evalStartIdx int
}

type backtestOptions struct {
	scratch                *Scratch
	skipDCABaseline        bool
	captureRebalanceEvents bool
	runtimeStateInjector   func(bar quant.Bar, runtimeState map[string]any) map[string]any
	executionLagBars       int
	adaptiveDiagnostics    *AdaptiveDiagnosticsOptions
}

type pendingExecution struct {
	orders            []quant.TradeIntent
	lotTransitions    []quant.LotTransitionIntent
	diagnostics       map[string]any
	signalTimestampMS int64
	remainingBars     int
}

type orderExecutionStats struct {
	FeeImpact               float64
	RealizedPnL             float64
	GrossProfit             float64
	GrossLoss               float64
	ClosedTradeCount        int
	WinningClosedTradeCount int
	SoldQty                 float64
	QtyWeightedHoldingDays  float64
}

func NewScratch() *Scratch {
	return &Scratch{}
}

func RunSpotStrategyBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	spawn quant.SpawnPoint,
	step func(quant.StrategyInput) quant.StrategyOutput,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, spawn, step, lotStep, lotMin)
}

func RunSpotStrategyBacktestWithExecutionLag(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	spawn quant.SpawnPoint,
	step func(quant.StrategyInput) quant.StrategyOutput,
	lotStep float64,
	lotMin float64,
	executionLagBars int,
) (Metrics, error) {
	window := preparedFromBars(bars, evalStartMS)
	return runSpotBacktestPrepared(ctx, window, spawn, step, lotStep, lotMin, backtestOptions{
		captureRebalanceEvents: true,
		executionLagBars:       executionLagBars,
	})
}

func RunSigbalanceBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params sigbalance.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return sigbalance.Step(input, params)
	}, lotStep, lotMin)
}

func RunSigbalanceWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params sigbalance.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return sigbalance.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunCycleSigBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params cyclesig.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclesig.Step(input, params)
	}, lotStep, lotMin)
}

func RunCycleSigWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params cyclesig.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclesig.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunCycleSigDonchianBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params cyclesigdonchian.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclesigdonchian.Step(input, params)
	}, lotStep, lotMin)
}

func RunCycleSigDonchianWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params cyclesigdonchian.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclesigdonchian.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunCyclebreakBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params cyclebreak.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclebreak.Step(input, params)
	}, lotStep, lotMin)
}

func RunCyclebreakWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params cyclebreak.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclebreak.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunCycleGuardBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params cycleguard.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cycleguard.Step(input, params)
	}, lotStep, lotMin)
}

func RunCycleGuardWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params cycleguard.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cycleguard.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunCyclePivotBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params cyclepivot.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	window := preparedFromBars(bars, evalStartMS)
	return runSpotBacktestPrepared(ctx, window, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivot.Step(input, params)
	}, lotStep, lotMin, backtestOptions{captureRebalanceEvents: true, executionLagBars: 1, adaptiveDiagnostics: adaptiveDiagnosticsOptionsFromCyclePivotConfig(params.Config)})
}

func RunCyclePivotWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params cyclepivot.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivot.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true, executionLagBars: 1, adaptiveDiagnostics: adaptiveDiagnosticsOptionsFromCyclePivotConfig(params.Config)})
}

func RunCyclePivotPlusBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params cyclepivotplus.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivotplus.Step(input, params)
	}, lotStep, lotMin)
}

func RunCyclePivotPlusWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params cyclepivotplus.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivotplus.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunCyclePivotAlphaBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params cyclepivotalpha.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivotalpha.Step(input, params)
	}, lotStep, lotMin)
}

func RunCyclePivotAlphaWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params cyclepivotalpha.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivotalpha.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunCyclePivotMABacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params cyclepivotma.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivotma.Step(input, params)
	}, lotStep, lotMin)
}

func RunCyclePivotMAWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params cyclepivotma.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivotma.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunCyclePivotFlexBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params cyclepivotflex.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivotflex.Step(input, params)
	}, lotStep, lotMin)
}

func RunCyclePivotFlexWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params cyclepivotflex.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivotflex.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunCyclePivotFlexV2Backtest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params cyclepivotflexv2.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivotflexv2.Step(input, params)
	}, lotStep, lotMin)
}

func RunCyclePivotFlexV2WindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params cyclepivotflexv2.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return cyclepivotflexv2.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunPriceCycleMLBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params pricecycleml.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return pricecycleml.Step(input, params)
	}, lotStep, lotMin)
}

func RunPriceCycleMLBacktestWithRuntimeScores(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params pricecycleml.Params,
	lotStep float64,
	lotMin float64,
	runtimeScoresByOpenTime map[int64]map[string]any,
) (Metrics, error) {
	window := preparedFromBars(bars, evalStartMS)
	return runSpotBacktestPrepared(ctx, window, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return pricecycleml.Step(input, params)
	}, lotStep, lotMin, backtestOptions{
		captureRebalanceEvents: true,
		runtimeStateInjector: func(bar quant.Bar, runtimeState map[string]any) map[string]any {
			scores, ok := runtimeScoresByOpenTime[bar.OpenTime]
			if !ok || len(scores) == 0 {
				return runtimeState
			}
			next := cloneRuntimeState(runtimeState)
			for key, value := range scores {
				next[key] = value
			}
			return next
		},
	})
}

func RunPriceCycleMLResidualOverrideBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params pricecycleml.Params,
	lotStep float64,
	lotMin float64,
	residualByOpenTime map[int64]float64,
) (Metrics, error) {
	window := preparedFromBars(bars, evalStartMS)
	config := pricecycleml.ClampConfig(params.Config)
	return runSpotBacktestPrepared(ctx, window, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		base := pricecycleml.Step(input, params)
		residual, ok := residualByOpenTime[input.NowMS]
		if !ok {
			return base
		}
		ruleTarget, _ := diagnosticFloat64(base.Diagnostics, "rule_target_position")
		currentWeight, _ := diagnosticFloat64(base.Diagnostics, "current_weight")
		price, _ := diagnosticFloat64(base.Diagnostics, "price")
		risk, _ := diagnosticFloat64(base.Diagnostics, "rule_drawdown_risk_score")
		totalEquity, _ := diagnosticFloat64(base.Diagnostics, "total_equity")
		if price <= 0 || totalEquity <= 0 {
			return base
		}
		residual = quant.ClipFloat64(residual, -0.15, 0.15)
		target := ruleTarget + residual
		target = quant.ClipFloat64(target, 0, config.MaxPosition)
		if config.MinCash > 0 {
			target = minFloat(target, 1-config.MinCash)
		}
		if risk > config.DrawdownPauseThreshold && residual > 0 {
			target = minFloat(target, ruleTarget)
			target = minFloat(target, currentWeight)
		}
		orders, orderUSD, actualOrderUSD := priceCycleMLOverrideOrders(input.Portfolio, price, totalEquity, currentWeight, target, config, params.SpawnPoint, lotStep, lotMin)
		nextState := cloneRuntimeState(base.RuntimeStateNext)
		nextState["last_target_weight"] = target
		if base.Diagnostics == nil {
			base.Diagnostics = map[string]any{}
		}
		diagnostics := cloneDiagnostics(base.Diagnostics)
		diagnostics["target_position"] = target
		diagnostics["residual_override_position"] = residual
		diagnostics["residual_override_active"] = true
		diagnostics["order_usd"] = quant.RoundToUSDT(orderUSD)
		diagnostics["actual_order_usd"] = quant.RoundToUSDT(actualOrderUSD)
		base.Orders = orders
		base.RuntimeStateNext = nextState
		base.Diagnostics = diagnostics
		return base
	}, lotStep, lotMin, backtestOptions{captureRebalanceEvents: true})
}

func diagnosticFloat64(values map[string]any, key string) (float64, bool) {
	if len(values) == 0 {
		return 0, false
	}
	switch v := values[key].(type) {
	case float64:
		return v, true
	case float32:
		return float64(v), true
	case int:
		return float64(v), true
	case int64:
		return float64(v), true
	default:
		return 0, false
	}
}

func priceCycleMLOverrideOrders(
	portfolio quant.PortfolioSnapshot,
	price float64,
	totalEquity float64,
	currentWeight float64,
	targetWeight float64,
	config pricecycleml.Config,
	spawn quant.SpawnPoint,
	lotStep float64,
	lotMin float64,
) ([]quant.TradeIntent, float64, float64) {
	minOrder := spawn.Risk.MinOrderUSDT
	if minOrder <= 0 {
		minOrder = quant.DefaultMinOrderUSDT
	}
	deltaWeight := targetWeight - currentWeight
	orderUSD := deltaWeight * totalEquity
	actualOrderUSD := 0.0
	if math.Abs(deltaWeight) < config.RebalanceBand {
		return nil, orderUSD, actualOrderUSD
	}
	switch {
	case orderUSD > 0:
		stepOrderUSD := minFloat(orderUSD, config.MaxWeightStep*totalEquity)
		buyUSDT := minFloat(stepOrderUSD, portfolio.USDTBalance)
		buyUSDT = quant.RoundToUSDT(buyUSDT)
		if buyUSDT < minOrder {
			return nil, orderUSD, actualOrderUSD
		}
		actualOrderUSD = buyUSDT
		return []quant.TradeIntent{{
			Engine:     "MICRO",
			Action:     "BUY",
			LotType:    quant.SpotLotTypeFloating,
			AmountUSDT: buyUSDT,
			Reason:     "pricecycleml_residual_override",
		}}, orderUSD, actualOrderUSD
	case orderUSD < 0:
		stepOrderUSD := maxFloat(orderUSD, -config.MaxWeightStep*totalEquity)
		desiredSellBTC := math.Abs(stepOrderUSD) / price
		sellQty := minFloat(desiredSellBTC, portfolio.FloatBTC)
		if lotStep > 0 {
			sellQty = float64(int64(sellQty/lotStep)) * lotStep
		}
		if sellQty <= 0 || sellQty < lotMin || sellQty*price < minOrder {
			return nil, orderUSD, actualOrderUSD
		}
		actualOrderUSD = -(sellQty * price)
		return []quant.TradeIntent{{
			Engine:   "MICRO",
			Action:   "SELL",
			LotType:  quant.SpotLotTypeFloating,
			QtyAsset: sellQty,
			Reason:   "pricecycleml_residual_override",
		}}, orderUSD, actualOrderUSD
	default:
		return nil, orderUSD, actualOrderUSD
	}
}

func RunPriceCycleMLWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params pricecycleml.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return pricecycleml.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunTrendvolBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params trendvol.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return trendvol.Step(input, params)
	}, lotStep, lotMin)
}

func RunTrendvolWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params trendvol.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return trendvol.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func RunDonchianBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	params donchian.Params,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	return runSpotBacktest(ctx, bars, evalStartMS, params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return donchian.Step(input, params)
	}, lotStep, lotMin)
}

func RunDonchianWindowBacktest(
	ctx context.Context,
	window quant.CrucibleWindow,
	params donchian.Params,
	lotStep float64,
	lotMin float64,
	scratch *Scratch,
) (Metrics, error) {
	return runSpotBacktestPrepared(ctx, preparedFromCrucibleWindow(window), params.SpawnPoint, func(input quant.StrategyInput) quant.StrategyOutput {
		return donchian.Step(input, params)
	}, lotStep, lotMin, backtestOptions{scratch: scratch, skipDCABaseline: true})
}

func runSpotBacktest(
	ctx context.Context,
	bars []quant.Bar,
	evalStartMS int64,
	spawn quant.SpawnPoint,
	step stepFunc,
	lotStep float64,
	lotMin float64,
) (Metrics, error) {
	window := preparedFromBars(bars, evalStartMS)
	return runSpotBacktestPrepared(ctx, window, spawn, step, lotStep, lotMin, backtestOptions{captureRebalanceEvents: true})
}

func runSpotBacktestPrepared(
	ctx context.Context,
	window preparedWindow,
	spawn quant.SpawnPoint,
	step stepFunc,
	lotStep float64,
	lotMin float64,
	options backtestOptions,
) (Metrics, error) {
	if len(window.bars) == 0 {
		return Metrics{}, nil
	}

	if window.evalStartIdx < 0 || window.evalStartIdx >= len(window.bars) {
		return Metrics{}, nil
	}

	if len(window.closes) != len(window.bars) || len(window.timestamps) != len(window.bars) {
		window.closes = quant.ExtractCloses(window.bars)
		window.timestamps = quant.ExtractTimestamps(window.bars)
	}
	if len(window.priceBars) != len(window.bars) {
		window.priceBars = quant.ExtractPriceBars(window.bars)
	}

	scratch := options.scratch
	if scratch == nil {
		scratch = NewScratch()
	}

	portfolio := quant.PortfolioSnapshot{}
	lots := resetLots(scratch)
	runtimeState := map[string]any{}
	totalInjected := spawn.Policy.InitialCapitalUSDT
	cashFlows := resetCashFlows(scratch)
	capitalFlows := resetCapitalFlows(scratch, 16)
	equityCurve := resetFloat64s(&scratch.equityCurve, len(window.bars)-window.evalStartIdx)
	equityTimestamps := resetInt64s(&scratch.equityTimestamps, len(window.bars)-window.evalStartIdx)
	btcPriceCurve := resetFloat64s(&scratch.btcPriceCurve, len(window.bars)-window.evalStartIdx)
	injectedCurve := resetFloat64s(&scratch.injectedCurve, len(window.bars)-window.evalStartIdx)
	equityPoints := resetEquityPoints(scratch, len(window.bars)-window.evalStartIdx)
	positionCurve := resetFloat64s(&scratch.positionCurve, len(window.bars)-window.evalStartIdx)
	adaptiveCycleStateSeries := resetAdaptiveCycleStatePoints(scratch, len(window.bars)-window.evalStartIdx)
	var rebalanceEvents []RebalanceEvent
	if options.captureRebalanceEvents {
		rebalanceEvents = resetRebalanceEvents(scratch, 128)
	}
	decisionCount := 0
	turnoverNotional := 0.0
	tradeCount := 0
	feeImpactNotional := 0.0
	slippageImpactNotional := 0.0
	grossProfit := 0.0
	grossLoss := 0.0
	closedTradeCount := 0
	winningClosedTradeCount := 0
	soldQty := 0.0
	qtyWeightedHoldingDays := 0.0
	stateTradeStats := newAdaptiveStateTradeStats()
	var pending *pendingExecution

	startTime := time.UnixMilli(window.bars[window.evalStartIdx].OpenTime).UTC()
	lastInjectionYear, lastInjectionMonth := startTime.Year(), startTime.Month()
	startPrice := window.bars[window.evalStartIdx].Close
	beginningEquity := spawn.Policy.InitialCapitalUSDT + spawn.Policy.ColdSealedBTC*startPrice
	btcCurveBaseEquity := 0.0
	btcCurveBaseSet := false

	for i := range window.bars {
		select {
		case <-ctx.Done():
			return Metrics{}, ctx.Err()
		default:
		}

		bar := window.bars[i]
		barTime := time.UnixMilli(bar.OpenTime).UTC()
		if i == window.evalStartIdx {
			portfolio.USDTBalance = spawn.Policy.InitialCapitalUSDT
			portfolio.ColdSealedBTC = spawn.Policy.ColdSealedBTC
			if spawn.Policy.InitialCapitalUSDT > 0 {
				capitalFlows = append(capitalFlows, CapitalFlow{
					TimestampMS:      bar.OpenTime,
					Kind:             "initial",
					Amount:           spawn.Policy.InitialCapitalUSDT,
					TotalInjected:    totalInjected,
					USDTBalanceAfter: portfolio.USDTBalance,
				})
			}
			if spawn.Policy.ColdSealedBTC > 0 {
				lots = append(lots, quant.SpotLot{
					LotType:      quant.SpotLotTypeColdSealed,
					Amount:       spawn.Policy.ColdSealedBTC,
					CostPrice:    bar.Close,
					CreatedAt:    barTime,
					IsColdSealed: true,
				})
			}
		}
		if spawn.Policy.MonthlyInjectUSDT > 0 && bar.OpenTime >= window.evalStartMS &&
			(barTime.Year() != lastInjectionYear || barTime.Month() != lastInjectionMonth) {
			portfolio.USDTBalance += spawn.Policy.MonthlyInjectUSDT
			totalInjected += spawn.Policy.MonthlyInjectUSDT
			cashFlows = append(cashFlows, cashFlow{At: barTime, Amount: spawn.Policy.MonthlyInjectUSDT})
			capitalFlows = append(capitalFlows, CapitalFlow{
				TimestampMS:      bar.OpenTime,
				Kind:             "monthly_inject",
				Amount:           spawn.Policy.MonthlyInjectUSDT,
				TotalInjected:    totalInjected,
				USDTBalanceAfter: portfolio.USDTBalance,
			})
			lastInjectionYear, lastInjectionMonth = barTime.Year(), barTime.Month()
		}

		portfolio.DeadBTC = quant.DeadBTCTotal(lots)
		portfolio.FloatBTC = quant.FloatBTCTotal(lots)

		if bar.OpenTime >= window.evalStartMS {
			if pending != nil {
				pending.remainingBars--
				if pending.remainingBars <= 0 {
					executionBefore := portfolio
					lots = applyLotTransitions(lots, pending.lotTransitions)
					portfolio.DeadBTC = quant.DeadBTCTotal(lots)
					portfolio.FloatBTC = quant.FloatBTCTotal(lots)
					notional := orderNotional(pending.orders, bar.Close)
					turnoverNotional += notional
					tradeCount += len(pending.orders)
					var execStats orderExecutionStats
					portfolio.USDTBalance, lots, execStats = applyOrders(portfolio.USDTBalance, lots, pending.orders, bar.Close, barTime, lotStep, lotMin, spawn.Risk.TakerFeeRate)
					feeImpactNotional += execStats.FeeImpact
					grossProfit += execStats.GrossProfit
					grossLoss += execStats.GrossLoss
					closedTradeCount += execStats.ClosedTradeCount
					winningClosedTradeCount += execStats.WinningClosedTradeCount
					soldQty += execStats.SoldQty
					qtyWeightedHoldingDays += execStats.QtyWeightedHoldingDays
					stateTradeStats.add(pending.diagnostics, notional, len(pending.orders), execStats.RealizedPnL)
					portfolio.DeadBTC = quant.DeadBTCTotal(lots)
					portfolio.FloatBTC = quant.FloatBTCTotal(lots)
					if options.captureRebalanceEvents && (len(pending.orders) > 0 || len(pending.lotTransitions) > 0) {
						diagnostics := cloneDiagnostics(pending.diagnostics)
						if diagnostics == nil {
							diagnostics = map[string]any{}
						}
						diagnostics["signal_timestamp_ms"] = pending.signalTimestampMS
						diagnostics["execution_lag_bars"] = options.executionLagBars
						rebalanceEvents = append(rebalanceEvents, RebalanceEvent{
							TimestampMS:     bar.OpenTime,
							Price:           bar.Close,
							Orders:          cloneTradeIntents(pending.orders),
							LotTransitions:  cloneLotTransitionIntents(pending.lotTransitions),
							PortfolioBefore: executionBefore,
							PortfolioAfter:  portfolio,
							Diagnostics:     diagnostics,
						})
					}
					pending = nil
				}
			}

			portfolioBefore := portfolio
			stepRuntimeState := runtimeState
			if options.runtimeStateInjector != nil {
				stepRuntimeState = options.runtimeStateInjector(bar, runtimeState)
			}
			output := step(quant.StrategyInput{
				InstanceID:   0,
				Symbol:       "BTCUSDT",
				Closes:       window.closes[:i+1],
				Timestamps:   window.timestamps[:i+1],
				PriceBars:    window.priceBars[:i+1],
				Portfolio:    portfolio,
				Lots:         lots,
				RuntimeState: stepRuntimeState,
				NowMS:        bar.OpenTime,
			})

			runtimeState = output.RuntimeStateNext
			if point, ok := adaptiveCycleStatePointFromDiagnostics(bar.OpenTime, output.Diagnostics); ok {
				adaptiveCycleStateSeries = append(adaptiveCycleStateSeries, point)
			}
			if options.executionLagBars > 0 {
				if len(output.Orders) > 0 || len(output.LotTransitions) > 0 {
					pending = &pendingExecution{
						orders:            cloneTradeIntents(output.Orders),
						lotTransitions:    cloneLotTransitionIntents(output.LotTransitions),
						diagnostics:       cloneDiagnostics(output.Diagnostics),
						signalTimestampMS: bar.OpenTime,
						remainingBars:     options.executionLagBars,
					}
				}
			} else {
				lots = applyLotTransitions(lots, output.LotTransitions)
				portfolio.DeadBTC = quant.DeadBTCTotal(lots)
				portfolio.FloatBTC = quant.FloatBTCTotal(lots)
				notional := orderNotional(output.Orders, bar.Close)
				turnoverNotional += notional
				tradeCount += len(output.Orders)
				var execStats orderExecutionStats
				portfolio.USDTBalance, lots, execStats = applyOrders(portfolio.USDTBalance, lots, output.Orders, bar.Close, barTime, lotStep, lotMin, spawn.Risk.TakerFeeRate)
				feeImpactNotional += execStats.FeeImpact
				grossProfit += execStats.GrossProfit
				grossLoss += execStats.GrossLoss
				closedTradeCount += execStats.ClosedTradeCount
				winningClosedTradeCount += execStats.WinningClosedTradeCount
				soldQty += execStats.SoldQty
				qtyWeightedHoldingDays += execStats.QtyWeightedHoldingDays
				stateTradeStats.add(output.Diagnostics, notional, len(output.Orders), execStats.RealizedPnL)
				portfolio.DeadBTC = quant.DeadBTCTotal(lots)
				portfolio.FloatBTC = quant.FloatBTCTotal(lots)
				if options.captureRebalanceEvents && (len(output.Orders) > 0 || len(output.LotTransitions) > 0) {
					rebalanceEvents = append(rebalanceEvents, RebalanceEvent{
						TimestampMS:     bar.OpenTime,
						Price:           bar.Close,
						Orders:          cloneTradeIntents(output.Orders),
						LotTransitions:  cloneLotTransitionIntents(output.LotTransitions),
						PortfolioBefore: portfolioBefore,
						PortfolioAfter:  portfolio,
						Diagnostics:     cloneDiagnostics(output.Diagnostics),
					})
				}
			}
			decisionCount++
		}

		portfolio.DeadBTC = quant.DeadBTCTotal(lots)
		portfolio.FloatBTC = quant.FloatBTCTotal(lots)
		if bar.OpenTime >= window.evalStartMS {
			totalEquity := portfolio.USDTBalance + (portfolio.DeadBTC+portfolio.FloatBTC+portfolio.ColdSealedBTC)*bar.Close
			equityCurve = append(equityCurve, totalEquity)
			equityTimestamps = append(equityTimestamps, bar.OpenTime)
			position := 0.0
			if totalEquity > 0 && bar.Close > 0 {
				position = (portfolio.DeadBTC + portfolio.FloatBTC + portfolio.ColdSealedBTC) * bar.Close / totalEquity
			}
			positionCurve = append(positionCurve, quant.ClipFloat64(position, 0, 1))
			injectedCurve = append(injectedCurve, totalInjected)
			if !btcCurveBaseSet {
				btcCurveBaseEquity = totalEquity
				btcCurveBaseSet = true
			}
			if startPrice > 0 {
				btcPriceCurve = append(btcPriceCurve, btcCurveBaseEquity*bar.Close/startPrice)
			} else {
				btcPriceCurve = append(btcPriceCurve, btcCurveBaseEquity)
			}
			equityPoints = append(equityPoints, equityPoint{At: barTime, Equity: totalEquity})
		}
	}
	scratch.lots = lots
	scratch.cashFlows = cashFlows
	scratch.capitalFlows = capitalFlows
	scratch.equityCurve = equityCurve
	scratch.equityTimestamps = equityTimestamps
	scratch.btcPriceCurve = btcPriceCurve
	scratch.injectedCurve = injectedCurve
	scratch.equityPoints = equityPoints
	scratch.positionCurve = positionCurve
	scratch.adaptiveCycleStateSeries = adaptiveCycleStateSeries
	if options.captureRebalanceEvents {
		scratch.rebalanceEvents = rebalanceEvents
	}

	if len(equityCurve) == 0 {
		return Metrics{}, nil
	}

	totalBudgetCurve := resetFloat64s(&scratch.totalBudgetCurve, len(equityCurve))
	btcAllInCurve := resetFloat64s(&scratch.btcAllInCurve, len(equityCurve))
	for i, equity := range equityCurve {
		remainingPlannedCash := totalInjected - injectedCurve[i]
		if remainingPlannedCash < 0 {
			remainingPlannedCash = 0
		}
		totalBudgetEquity := equity + remainingPlannedCash
		totalBudgetCurve = append(totalBudgetCurve, totalBudgetEquity)
		if startPrice > 0 {
			btcAllInCurve = append(btcAllInCurve, totalBudgetCurve[0]*window.bars[window.evalStartIdx+i].Close/startPrice)
		} else {
			btcAllInCurve = append(btcAllInCurve, totalBudgetCurve[0])
		}
	}
	scratch.totalBudgetCurve = totalBudgetCurve
	scratch.btcAllInCurve = btcAllInCurve

	endTime := time.UnixMilli(window.bars[len(window.bars)-1].OpenTime).UTC()
	dcaBaseline := quant.GhostDCAResult{}
	if !options.skipDCABaseline {
		dcaBaseline = quant.SimulateGhostDCA(window.bars[window.evalStartIdx:], quant.GhostDCAConfig{
			InitialCapitalUSDT: beginningEquity,
			MonthlyInjectUSDT:  spawn.Policy.MonthlyInjectUSDT,
		})
	}
	roi := modifiedDietzROI(beginningEquity, equityCurve[len(equityCurve)-1], cashFlows, startTime, endTime)
	maxDrawdown := quant.MaxDrawdown(equityCurve)
	years := backtestYears(equityTimestamps)
	cagr := annualizedReturnFromROI(roi, years)
	mar := safeRatio(cagr, maxDrawdown)
	returns := equityCurveReturns(equityCurve)
	periods := periodsPerYearFromTimestamps(equityTimestamps)
	sharpe := annualizedSharpe(returns, periods)
	sortino := annualizedSortino(returns, periods)
	turnover := 0.0
	feeImpact := 0.0
	slippageImpact := 0.0
	if beginningEquity > 0 {
		turnover = turnoverNotional / beginningEquity
		feeImpact = feeImpactNotional / beginningEquity
		slippageImpact = slippageImpactNotional / beginningEquity
	}
	averageHoldingPeriod := 0.0
	if soldQty > 0 {
		averageHoldingPeriod = qtyWeightedHoldingDays / soldQty
	}
	winRate := 0.0
	if closedTradeCount > 0 {
		winRate = float64(winningClosedTradeCount) / float64(closedTradeCount)
	}
	profitFactor := 0.0
	if grossLoss > 0 {
		profitFactor = grossProfit / grossLoss
	} else if grossProfit > 0 {
		profitFactor = 999
	}
	dataQuality := detectDataQuality(window.bars[window.evalStartIdx:])
	metrics := Metrics{
		FinalEquity:               equityCurve[len(equityCurve)-1],
		TotalInjected:             totalInjected,
		MaxDrawdown:               maxDrawdown,
		ROI:                       roi,
		CAGR:                      cagr,
		MAR:                       mar,
		Sharpe:                    sharpe,
		Sortino:                   sortino,
		DCABaseline:               dcaBaseline,
		AlphaROI:                  roi - dcaBaseline.ROI,
		DrawdownDelta:             maxDrawdown - dcaBaseline.MaxDrawdown,
		EquityCurve:               equityCurve,
		EquityTimestamps:          equityTimestamps,
		BTCPriceCurve:             btcPriceCurve,
		TotalBudgetCurve:          totalBudgetCurve,
		BTCAllInCurve:             btcAllInCurve,
		DecisionCount:             decisionCount,
		RebalanceEvents:           rebalanceEvents,
		AdaptiveCycleStateSeries:  adaptiveCycleStateSeries,
		CapitalFlows:              capitalFlows,
		PositionCurve:             positionCurve,
		Turnover:                  turnover,
		TradeCount:                tradeCount,
		Trades:                    tradeCount,
		AverageHoldingPeriod:      averageHoldingPeriod,
		TimeInMarket:              timeInMarket(positionCurve),
		WinRate:                   winRate,
		ProfitFactor:              profitFactor,
		FeeImpact:                 feeImpact,
		SlippageImpact:            slippageImpact,
		DataQuality:               dataQuality,
		CloseOnlyWarning:          dataQuality == dataQualityCloseOnly,
		IntradayDiagnosticsApprox: dataQuality == dataQualityCloseOnly,
	}
	if options.adaptiveDiagnostics != nil {
		diagnostics := buildAdaptiveDiagnostics(
			window.bars,
			window.evalStartIdx,
			rebalanceEvents,
			adaptiveCycleStateSeries,
			*options.adaptiveDiagnostics,
			stateTradeStats,
			averageHoldingPeriod,
			beginningEquity,
			dataQuality,
		)
		metrics.AdaptiveDiagnostics = &diagnostics
		metrics.MaxMissedRally = diagnostics.MaxMissedRally
	}
	attachMonthlyMetrics(&metrics, equityPoints, beginningEquity, cashFlows)
	return metrics, nil
}

func preparedFromBars(bars []quant.Bar, evalStartMS int64) preparedWindow {
	return preparedWindow{
		bars:         bars,
		evalStartMS:  evalStartMS,
		evalStartIdx: firstBarIndexAtOrAfter(bars, evalStartMS),
	}
}

func preparedFromCrucibleWindow(window quant.CrucibleWindow) preparedWindow {
	evalStartIdx := window.EvalStartIdx
	if evalStartIdx < 0 || evalStartIdx >= len(window.Bars) {
		evalStartIdx = firstBarIndexAtOrAfter(window.Bars, window.EvalStartMS)
	}
	return preparedWindow{
		bars:         window.Bars,
		closes:       window.Closes,
		timestamps:   window.Timestamps,
		priceBars:    quant.ExtractPriceBars(window.Bars),
		evalStartMS:  window.EvalStartMS,
		evalStartIdx: evalStartIdx,
	}
}

func resetLots(scratch *Scratch) []quant.SpotLot {
	if cap(scratch.lots) < 16 {
		scratch.lots = make([]quant.SpotLot, 0, 16)
		return scratch.lots
	}
	scratch.lots = scratch.lots[:0]
	return scratch.lots
}

func resetCashFlows(scratch *Scratch) []cashFlow {
	scratch.cashFlows = scratch.cashFlows[:0]
	return scratch.cashFlows
}

func resetCapitalFlows(scratch *Scratch, capacity int) []CapitalFlow {
	if cap(scratch.capitalFlows) < capacity {
		scratch.capitalFlows = make([]CapitalFlow, 0, capacity)
		return scratch.capitalFlows
	}
	scratch.capitalFlows = scratch.capitalFlows[:0]
	return scratch.capitalFlows
}

func resetFloat64s(values *[]float64, capacity int) []float64 {
	if cap(*values) < capacity {
		*values = make([]float64, 0, capacity)
		return *values
	}
	*values = (*values)[:0]
	return *values
}

func resetInt64s(values *[]int64, capacity int) []int64 {
	if cap(*values) < capacity {
		*values = make([]int64, 0, capacity)
		return *values
	}
	*values = (*values)[:0]
	return *values
}

func resetEquityPoints(scratch *Scratch, capacity int) []equityPoint {
	if cap(scratch.equityPoints) < capacity {
		scratch.equityPoints = make([]equityPoint, 0, capacity)
		return scratch.equityPoints
	}
	scratch.equityPoints = scratch.equityPoints[:0]
	return scratch.equityPoints
}

func resetRebalanceEvents(scratch *Scratch, capacity int) []RebalanceEvent {
	if cap(scratch.rebalanceEvents) < capacity {
		scratch.rebalanceEvents = make([]RebalanceEvent, 0, capacity)
		return scratch.rebalanceEvents
	}
	scratch.rebalanceEvents = scratch.rebalanceEvents[:0]
	return scratch.rebalanceEvents
}

func resetAdaptiveCycleStatePoints(scratch *Scratch, capacity int) []AdaptiveCycleStatePoint {
	if cap(scratch.adaptiveCycleStateSeries) < capacity {
		scratch.adaptiveCycleStateSeries = make([]AdaptiveCycleStatePoint, 0, capacity)
		return scratch.adaptiveCycleStateSeries
	}
	scratch.adaptiveCycleStateSeries = scratch.adaptiveCycleStateSeries[:0]
	return scratch.adaptiveCycleStateSeries
}

func cloneTradeIntents(values []quant.TradeIntent) []quant.TradeIntent {
	if len(values) == 0 {
		return nil
	}
	out := make([]quant.TradeIntent, 0, len(values))
	for _, value := range values {
		if len(value.Metadata) > 0 {
			value.Metadata = cloneDiagnostics(value.Metadata)
		}
		out = append(out, value)
	}
	return out
}

func cloneLotTransitionIntents(values []quant.LotTransitionIntent) []quant.LotTransitionIntent {
	if len(values) == 0 {
		return nil
	}
	out := make([]quant.LotTransitionIntent, 0, len(values))
	for _, value := range values {
		if len(value.Metadata) > 0 {
			value.Metadata = cloneDiagnostics(value.Metadata)
		}
		out = append(out, value)
	}
	return out
}

func cloneDiagnostics(values map[string]any) map[string]any {
	if len(values) == 0 {
		return nil
	}
	out := make(map[string]any, len(values))
	for key, value := range values {
		out[key] = value
	}
	return out
}

func cloneRuntimeState(values map[string]any) map[string]any {
	if len(values) == 0 {
		return map[string]any{}
	}
	out := make(map[string]any, len(values))
	for key, value := range values {
		out[key] = value
	}
	return out
}

func adaptiveCycleStatePointFromDiagnostics(timestampMS int64, diagnostics map[string]any) (AdaptiveCycleStatePoint, bool) {
	if len(diagnostics) == 0 {
		return AdaptiveCycleStatePoint{}, false
	}
	topState, hasTopState := diagnosticString(diagnostics, "top_state")
	bottomState, hasBottomState := diagnosticString(diagnostics, "bottom_state")
	if !hasTopState && !hasBottomState {
		return AdaptiveCycleStatePoint{}, false
	}
	topTimeScore, _ := diagnosticFloat64(diagnostics, "top_time_score")
	bottomTimeScore, _ := diagnosticFloat64(diagnostics, "bottom_time_score")
	topConfirmationScore, _ := diagnosticFloat64(diagnostics, "top_confirmation_score")
	bottomConfirmationScore, _ := diagnosticFloat64(diagnostics, "bottom_confirmation_score")
	positionCap, _ := diagnosticFloat64(diagnostics, "position_cap")
	currentPosition, _ := diagnosticFloat64(diagnostics, "current_weight")
	legacyTargetPosition, _ := diagnosticFloat64(diagnostics, "legacy_target_weight")
	overlayPositionDelta, _ := diagnosticFloat64(diagnostics, "overlay_position_delta")
	targetPosition, ok := diagnosticFloat64(diagnostics, "target_position")
	if !ok {
		targetPosition, _ = diagnosticFloat64(diagnostics, "target_weight")
	}
	action, _ := diagnosticString(diagnostics, "action")
	return AdaptiveCycleStatePoint{
		Date:                        time.UnixMilli(timestampMS).UTC().Format("2006-01-02"),
		TimestampMS:                 timestampMS,
		TopState:                    topState,
		BottomState:                 bottomState,
		TopTimeScore:                topTimeScore,
		BottomTimeScore:             bottomTimeScore,
		TopConfirmationScore:        topConfirmationScore,
		BottomConfirmationScore:     bottomConfirmationScore,
		CandidateTop:                diagnosticBool(diagnostics, "candidate_top"),
		ConfirmedTop:                diagnosticBool(diagnostics, "confirmed_top"),
		NewATHReset:                 diagnosticBool(diagnostics, "new_ath_reset"),
		ReclaimTriggered:            diagnosticBool(diagnostics, "reclaim_triggered"),
		PositionCap:                 positionCap,
		TargetPosition:              targetPosition,
		CurrentPosition:             currentPosition,
		LegacyTargetPosition:        legacyTargetPosition,
		OverlayPositionDelta:        overlayPositionDelta,
		SellBypassTriggered:         diagnosticBool(diagnostics, "sell_bypass_triggered"),
		RiskBypassTriggered:         diagnosticBool(diagnostics, "risk_bypass_triggered"),
		DrawdownCapTriggered:        diagnosticBool(diagnostics, "drawdown_cap_triggered"),
		CooldownBlockedReduction:    diagnosticBool(diagnostics, "cooldown_blocked_reduction"),
		MinDeltaBlockedReduction:    diagnosticBool(diagnostics, "min_delta_blocked_reduction"),
		LowTurnoverReductionBlocked: diagnosticBool(diagnostics, "low_turnover_reduction_blocked"),
		Action:                      action,
	}, true
}

func diagnosticString(values map[string]any, key string) (string, bool) {
	if len(values) == 0 {
		return "", false
	}
	value, ok := values[key].(string)
	return value, ok
}

func diagnosticBool(values map[string]any, key string) bool {
	if len(values) == 0 {
		return false
	}
	switch v := values[key].(type) {
	case bool:
		return v
	case int:
		return v != 0
	case int64:
		return v != 0
	case float64:
		return v != 0
	default:
		return false
	}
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

func applyOrders(usdt float64, lots []quant.SpotLot, orders []quant.TradeIntent, price float64, createdAt time.Time, lotStep, lotMin, feeRate float64) (float64, []quant.SpotLot, orderExecutionStats) {
	currentUSDT := usdt
	currentLots := lots
	stats := orderExecutionStats{}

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
			stats.FeeImpact += feeBTC * price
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
			var sold, costBasis, holdingDays float64
			currentLots, sold, costBasis, holdingDays = reduceFloatingLots(currentLots, qty, createdAt)
			if sold <= 0 {
				continue
			}
			proceeds := sold * price
			feeUSDT := proceeds * feeRate
			netProceeds := maxFloat(0, proceeds-feeUSDT)
			pnl := netProceeds - costBasis
			stats.FeeImpact += feeUSDT
			stats.RealizedPnL += pnl
			stats.ClosedTradeCount++
			if pnl >= 0 {
				stats.GrossProfit += pnl
				stats.WinningClosedTradeCount++
			} else {
				stats.GrossLoss += -pnl
			}
			stats.SoldQty += sold
			stats.QtyWeightedHoldingDays += holdingDays
			currentUSDT += netProceeds
		}
	}

	return currentUSDT, currentLots, stats
}

func orderNotional(orders []quant.TradeIntent, price float64) float64 {
	if price <= 0 {
		return 0
	}
	total := 0.0
	for _, order := range orders {
		switch order.Action {
		case "BUY":
			if order.AmountUSDT > 0 {
				total += order.AmountUSDT
			}
		case "SELL":
			if order.QtyAsset > 0 {
				total += order.QtyAsset * price
			}
		}
	}
	return total
}

func reduceFloatingLots(lots []quant.SpotLot, qty float64, soldAt time.Time) ([]quant.SpotLot, float64, float64, float64) {
	out := make([]quant.SpotLot, 0, len(lots))
	remaining := qty
	sold := 0.0
	costBasis := 0.0
	qtyWeightedHoldingDays := 0.0

	for _, lot := range lots {
		if remaining <= 0 || lot.LotType != quant.SpotLotTypeFloating || lot.Amount <= 0 {
			out = append(out, lot)
			continue
		}

		take := minFloat(lot.Amount, remaining)
		lot.Amount -= take
		sold += take
		costBasis += take * lot.CostPrice
		holdingDays := soldAt.Sub(lot.CreatedAt).Hours() / 24
		if holdingDays < 0 || lot.CreatedAt.IsZero() {
			holdingDays = 0
		}
		qtyWeightedHoldingDays += take * holdingDays
		remaining -= take
		if lot.Amount > 1e-12 {
			out = append(out, lot)
		}
	}

	return out, sold, costBasis, qtyWeightedHoldingDays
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
