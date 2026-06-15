package shorttcnlab

func BuildBaselines(bars []PriceBar, cfg Config) BaselineReport {
	cfg = cfg.Normalize()
	runs := make(map[string]MetricView)
	buyHoldCfg := cfg
	buyHoldCfg.Replay.MaxPosition = 1
	runs["buy_and_hold"] = replayTargets(bars, buyHoldCfg, func(i int, current float64) float64 { return 1 }).Metrics
	runs["flat"] = replayTargets(bars, cfg, func(i int, current float64) float64 { return 0 }).Metrics
	runs["ma_crossover"] = replayTargets(bars, cfg, func(i int, current float64) float64 {
		if sma(i, 20, bars) > sma(i, 50, bars) {
			return cfg.Replay.MaxPosition
		}
		return 0
	}).Metrics
	runs["ma_pullback"] = replayTargets(bars, cfg, func(i int, current float64) float64 {
		if bars[i].Close < sma(i, 20, bars) && bars[i].Close > sma(i, 50, bars) {
			return cfg.Replay.MaxPosition
		}
		if bars[i].Close < sma(i, 50, bars) {
			return 0
		}
		return current
	}).Metrics
	runs["donchian_breakout"] = replayTargets(bars, cfg, func(i int, current float64) float64 {
		if i < 21 {
			return current
		}
		if bars[i].Close >= rollingHigh(i-1, 20, bars) {
			return cfg.Replay.MaxPosition
		}
		if bars[i].Close <= rollingLow(i-1, 20, bars) {
			return 0
		}
		return current
	}).Metrics
	runs["rsi_price_only_mean_reversion"] = replayTargets(bars, cfg, func(i int, current float64) float64 {
		value := rsi(i, 14, bars)
		if value <= 30 {
			return cfg.Replay.MaxPosition
		}
		if value >= 60 {
			return 0
		}
		return current
	}).Metrics
	runs["simple_momentum"] = replayTargets(bars, cfg, func(i int, current float64) float64 {
		if simpleReturn(i, 24, bars) > 0 {
			return cfg.Replay.MaxPosition
		}
		return 0
	}).Metrics
	return BaselineReport{
		StrategyID: StrategyID,
		Symbol:     cfg.Symbol,
		Timeframe:  cfg.Timeframe,
		Runs:       runs,
	}
}

func BestSimpleRuleROI(report BaselineReport) float64 {
	best := -1e9
	for name, metrics := range report.Runs {
		if name == "buy_and_hold" || name == "flat" {
			continue
		}
		if metrics.ROI > best {
			best = metrics.ROI
		}
	}
	if best == -1e9 {
		return 0
	}
	return best
}

func replayTargets(bars []PriceBar, cfg Config, targetFn func(i int, current float64) float64) replayRun {
	cfg = cfg.Normalize()
	scores := make([]ScorePoint, 0, len(bars)-1)
	current := 0.0
	for i := 0; i < len(bars)-1; i++ {
		target := targetFn(i, current)
		action := ActionHold
		if target > current {
			action = ActionLongMedium
		} else if target < current {
			action = ActionReduce
		}
		scores = append(scores, ScorePoint{
			Symbol:              cfg.Symbol,
			Timeframe:           cfg.Timeframe,
			BarTime:             bars[i].OpenTime,
			AsOfBarTime:         bars[i].OpenTime,
			ExecutionBarTime:    bars[i+1].OpenTime,
			ExecutionLagBars:    1,
			ModelType:           "baseline",
			IsDeepModel:         false,
			DataPolicy:          DataPolicy,
			FeatureSchemaHash:   BuildFeatureSchema().Hash,
			ConfigHash:          ConfigHash(cfg),
			ShortBuyScore:       50,
			ShortSellScore:      50,
			ShortHoldScore:      50,
			ShortRiskScore:      0,
			ShortExpectedEdge:   (cfg.Replay.FeeRate + cfg.Replay.Slippage) * cfg.Replay.CostBufferMultiple * 2,
			ShortTargetPosition: target,
			ShortAction:         action,
			ModelConfidence:     1,
		})
		current = target
	}
	run, _ := runReplay(bars, scores, cfg)
	return run
}
