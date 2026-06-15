package shorttcnlab

import (
	"math"
	"sort"
)

func BuildReplayReport(bars []PriceBar, bundle ModelBundle, scores []ScorePoint) ReplayReport {
	cfg := bundle.Config.Normalize()
	featureAudit := AuditFeatureSchema(bundle.FeatureSchema)
	replay, fallbacks := runReplay(bars, scores, cfg)
	return ReplayReport{
		StrategyID:      StrategyID,
		Symbol:          bundle.Symbol,
		Timeframe:       bundle.Timeframe,
		ModelMetadata:   bundle.Metadata,
		Config:          cfg,
		FeatureAudit:    featureAudit,
		ScorePointCount: len(scores),
		ExecutionPolicy: "score_bar_t_executes_at_t_plus_1_open",
		Fallbacks:       fallbacks,
		EquityCurve:     replay.EquityCurve,
		Trades:          replay.Trades,
		ReplaySummary:   replay.Metrics,
		ScoreSeries:     scores,
	}
}

type replayRun struct {
	EquityCurve []EquityPoint
	Trades      []Trade
	Metrics     MetricView
}

func runReplay(bars []PriceBar, scores []ScorePoint, cfg Config) (replayRun, []string) {
	cfg = cfg.Normalize()
	bars = normalizeBars(cfg.Symbol, cfg.Timeframe, bars)
	scoreByExecution := make(map[int64]ScorePoint, len(scores))
	fallbacks := make([]string, 0)
	for _, score := range scores {
		if score.ExecutionBarTime == 0 {
			fallbacks = append(fallbacks, "score_missing_execution_bar_time")
			continue
		}
		scoreByExecution[score.ExecutionBarTime] = score
	}
	if len(bars) < 2 {
		return replayRun{Metrics: MetricView{}}, append(fallbacks, "insufficient_bars")
	}

	equity := 1.0
	position := 0.0
	turnover := 0.0
	feeImpact := 0.0
	slippageImpact := 0.0
	lastTradeIndex := -1_000_000
	lastEntryIndex := 0
	curve := []EquityPoint{{Time: bars[0].OpenTime, Equity: equity, Position: position}}
	trades := make([]Trade, 0)
	cooldown := cfg.Replay.CooldownBars4H
	if cfg.Timeframe == "1h" {
		cooldown = cfg.Replay.CooldownBars1H
	}

	for i := 0; i < len(bars)-1; i++ {
		if score, ok := scoreByExecution[bars[i].OpenTime]; ok {
			target, reason := replayTarget(score, position, cfg)
			if !cfg.Replay.AllowShort && target < 0 {
				target = 0
				reason = "short_disabled"
			}
			target = clamp(target, 0, cfg.Replay.MaxPosition)
			delta := target - position
			if math.Abs(delta) >= cfg.Replay.MinTradeDelta && i-lastTradeIndex >= cooldown {
				if score.ShortRiskScore > 75 && delta > 0 {
					delta = 0
					target = position
					reason = "risk_gate_no_add"
				}
				if delta != 0 {
					tradeFee := equity * math.Abs(delta) * cfg.Replay.FeeRate
					tradeSlippage := equity * math.Abs(delta) * cfg.Replay.Slippage
					equity -= tradeFee + tradeSlippage
					feeImpact += tradeFee
					slippageImpact += tradeSlippage
					turnover += math.Abs(delta)
					action := "rebalance"
					if target < position {
						action = "reduce"
					}
					if target == 0 {
						action = "flat"
					}
					trades = append(trades, Trade{
						Time:           bars[i].OpenTime,
						Action:         action,
						FromPosition:   position,
						ToPosition:     target,
						Price:          bars[i].Open,
						FeeImpact:      tradeFee,
						SlippageImpact: tradeSlippage,
						ExpectedEdge:   score.ShortExpectedEdge,
						Reason:         reason,
						HoldingBars:    i - lastEntryIndex,
					})
					if position == 0 && target > 0 {
						lastEntryIndex = i
					}
					position = target
					lastTradeIndex = i
				}
			}
		}

		ret := safeDiv(bars[i+1].Open, bars[i].Open) - 1
		equity *= 1 + position*ret
		if equity < 0 {
			equity = 0
		}
		curve = append(curve, EquityPoint{Time: bars[i+1].OpenTime, Equity: equity, Position: position})
	}
	metrics := computeMetrics(curve, trades, turnover, feeImpact, slippageImpact)
	return replayRun{EquityCurve: curve, Trades: trades, Metrics: metrics}, fallbacks
}

func replayTarget(score ScorePoint, current float64, cfg Config) (float64, string) {
	costBuffer := (cfg.Replay.FeeRate + cfg.Replay.Slippage) * cfg.Replay.CostBufferMultiple
	if score.ShortRiskScore > 75 {
		if current > 0 {
			return 0, "risk_off"
		}
		return current, "risk_off_flat"
	}
	if score.ShortExpectedEdge <= costBuffer && score.ShortTargetPosition > current {
		return current, "edge_below_cost_buffer"
	}
	switch score.ShortAction {
	case ActionRiskOff:
		return 0, "risk_off"
	case ActionReduce:
		return math.Min(current, 0.25), "reduce"
	case ActionFlat:
		return 0, "flat"
	case ActionHold:
		return current, "hold"
	case ActionLongSmall, ActionLongMedium:
		return score.ShortTargetPosition, score.ShortAction
	default:
		return score.ShortTargetPosition, "target"
	}
}

func computeMetrics(curve []EquityPoint, trades []Trade, turnover, feeImpact, slippageImpact float64) MetricView {
	if len(curve) == 0 {
		return MetricView{}
	}
	start := curve[0].Equity
	end := curve[len(curve)-1].Equity
	roi := safeDiv(end, start) - 1
	maxDD := maxDrawdown(curve)
	years := safeDiv(float64(curve[len(curve)-1].Time-curve[0].Time), 365.25*24*60*60*1000)
	cagr := 0.0
	if years > 0 && end > 0 && start > 0 {
		cagr = math.Pow(end/start, 1/years) - 1
	}
	returns := equityReturns(curve)
	sharpe := annualizedSharpe(returns, periodsPerYear(curve))
	sortino := annualizedSortino(returns, periodsPerYear(curve))
	avgPosition := averagePosition(curve)
	timeInMarket := timeInMarket(curve)
	avgTradeReturn, winRate, profitFactor, avgHolding := tradeStats(trades)
	mar := 0.0
	if maxDD > 1e-9 {
		mar = cagr / maxDD
	}
	return MetricView{
		ROI:                roi,
		CAGR:               cagr,
		MaxDD:              maxDD,
		MAR:                mar,
		Sharpe:             sharpe,
		Sortino:            sortino,
		ProfitFactor:       profitFactor,
		WinRate:            winRate,
		AverageTradeReturn: avgTradeReturn,
		AverageHoldingBars: avgHolding,
		Turnover:           turnover,
		FeeImpact:          feeImpact,
		SlippageImpact:     slippageImpact,
		TimeInMarket:       timeInMarket,
		AveragePosition:    avgPosition,
		Trades:             len(trades),
	}
}

func maxDrawdown(curve []EquityPoint) float64 {
	peak := 0.0
	maxDD := 0.0
	for _, point := range curve {
		if point.Equity > peak {
			peak = point.Equity
		}
		if peak > 0 {
			maxDD = math.Max(maxDD, 1-safeDiv(point.Equity, peak))
		}
	}
	return maxDD
}

func equityReturns(curve []EquityPoint) []float64 {
	out := make([]float64, 0, len(curve)-1)
	for i := 1; i < len(curve); i++ {
		out = append(out, safeDiv(curve[i].Equity, curve[i-1].Equity)-1)
	}
	return out
}

func periodsPerYear(curve []EquityPoint) float64 {
	if len(curve) < 2 {
		return 365
	}
	duration := curve[len(curve)-1].Time - curve[0].Time
	if duration <= 0 {
		return 365
	}
	years := float64(duration) / (365.25 * 24 * 60 * 60 * 1000)
	return safeDiv(float64(len(curve)-1), years)
}

func annualizedSharpe(returns []float64, periods float64) float64 {
	mean, std := meanStd(returns)
	if std <= 1e-9 {
		return 0
	}
	return mean / std * math.Sqrt(periods)
}

func annualizedSortino(returns []float64, periods float64) float64 {
	if len(returns) == 0 {
		return 0
	}
	var sum, downside float64
	var downN int
	for _, ret := range returns {
		sum += ret
		if ret < 0 {
			downside += ret * ret
			downN++
		}
	}
	mean := sum / float64(len(returns))
	if downN == 0 {
		return 0
	}
	downStd := math.Sqrt(downside / float64(downN))
	if downStd <= 1e-9 {
		return 0
	}
	return mean / downStd * math.Sqrt(periods)
}

func meanStd(values []float64) (float64, float64) {
	if len(values) == 0 {
		return 0, 0
	}
	var sum float64
	for _, v := range values {
		sum += v
	}
	mean := sum / float64(len(values))
	var ss float64
	for _, v := range values {
		d := v - mean
		ss += d * d
	}
	return mean, math.Sqrt(ss / float64(len(values)))
}

func averagePosition(curve []EquityPoint) float64 {
	if len(curve) == 0 {
		return 0
	}
	var sum float64
	for _, point := range curve {
		sum += point.Position
	}
	return sum / float64(len(curve))
}

func timeInMarket(curve []EquityPoint) float64 {
	if len(curve) == 0 {
		return 0
	}
	var count int
	for _, point := range curve {
		if point.Position > 1e-9 {
			count++
		}
	}
	return float64(count) / float64(len(curve))
}

func tradeStats(trades []Trade) (float64, float64, float64, float64) {
	if len(trades) == 0 {
		return 0, 0, 0, 0
	}
	var pos, neg, wins, holding float64
	for _, trade := range trades {
		net := -(trade.FeeImpact + trade.SlippageImpact)
		if trade.ExpectedEdge > 0 {
			net += trade.ExpectedEdge
		}
		if net >= 0 {
			pos += net
			wins++
		} else {
			neg -= net
		}
		holding += float64(trade.HoldingBars)
	}
	profitFactor := 0.0
	if neg > 0 {
		profitFactor = pos / neg
	} else if pos > 0 {
		profitFactor = 999
	}
	return (pos - neg) / float64(len(trades)), wins / float64(len(trades)), profitFactor, holding / float64(len(trades))
}

func median(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	out := append([]float64(nil), values...)
	sort.Float64s(out)
	mid := len(out) / 2
	if len(out)%2 == 0 {
		return (out[mid-1] + out[mid]) / 2
	}
	return out[mid]
}
