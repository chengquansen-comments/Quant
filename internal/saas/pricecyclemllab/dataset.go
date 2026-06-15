package pricecyclemllab

import (
	"errors"
	"fmt"
	"math"
	"strings"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/pricecycleml"
)

func BuildDatasetFromKLines(symbol, interval string, rows []store.KLine, strategyConfig pricecycleml.Config, cfg DatasetConfig) (Dataset, error) {
	cfg = normalizeDatasetConfig(cfg)
	bars := priceBarsFromKLines(rows)
	maxHorizon := maxInt(cfg.Horizons.ShortBars, cfg.Horizons.MediumBars, cfg.Horizons.LongBars)
	if len(bars) <= cfg.WarmupBars+maxHorizon {
		return Dataset{}, errNotEnoughRows(len(bars), cfg.WarmupBars+maxHorizon+1)
	}
	points, err := BuildFeaturePointsFromKLines(rows, strategyConfig, cfg)
	if err != nil {
		return Dataset{}, err
	}
	series := pricecycleml.BuildFeatureSeries(bars, strategyConfig)
	tcnFeatureNames := TCNFeatureNames()
	patchFeatureNames := PatchTSTFeatureNames()
	dataset := Dataset{
		SchemaVersion:        1,
		StrategyID:           StrategyID,
		Symbol:               symbol,
		Interval:             interval,
		CreatedAt:            time.Now().UTC().Format(time.RFC3339),
		WarmupBars:           cfg.WarmupBars,
		LabelHorizons:        cfg.Horizons,
		LabelMode:            cfg.LabelMode,
		FeatureSchemaHash:    featureSchemaHash(tcnFeatureNames, patchFeatureNames),
		ConfigHash:           hashJSON(strategyConfig),
		TCNFeatureNames:      tcnFeatureNames,
		PatchTSTFeatureNames: patchFeatureNames,
		Rows:                 make([]DatasetRow, 0, len(points)),
	}
	currentWeight := strategyConfig.InitialPosition
	for _, point := range points {
		if point.BarIndex+maxHorizon >= len(bars) {
			continue
		}
		futureLabels, ok := buildLabels(bars, point.BarIndex, cfg.Horizons)
		if !ok {
			continue
		}
		labels := futureLabels
		rule := pricecycleml.EvaluateRuleLayer(series[point.BarIndex], strategyConfig, currentWeight)
		ruleTarget := rule.TargetPosition
		if cfg.LabelMode == LabelModeTeacherBlend {
			teacherLabels := scoreLayerFromRule(rule)
			labels = blendLabels(teacherLabels, futureLabels, 0.68)
		}
		teacherTarget := targetPositionFromScoreLayer(labels, series[point.BarIndex], strategyConfig, currentWeight)
		dataset.Rows = append(dataset.Rows, DatasetRow{
			FeaturePoint:   point,
			Labels:         labels,
			ResidualLabels: residualOverrideLabels(ruleTarget, teacherTarget),
			SampleWeight:   sampleWeight(labels),
		})
		currentWeight = ruleTarget
	}
	if len(dataset.Rows) == 0 {
		return Dataset{}, errors.New("no labeled pricecycleml rows after warmup and horizon filtering")
	}
	return dataset, nil
}

func residualOverrideLabels(ruleTarget, teacherTarget float64) ResidualOverrideLabels {
	residual := teacherTarget - ruleTarget
	const holdThreshold = 0.025
	return ResidualOverrideLabels{
		LabelRuleTargetPosition:    quant.ClipFloat64(ruleTarget, 0, 1),
		LabelTeacherTargetPosition: quant.ClipFloat64(teacherTarget, 0, 1),
		LabelPositionResidual:      residual,
		LabelShouldIncreaseVsRule:  residual > holdThreshold,
		LabelShouldReduceVsRule:    residual < -holdThreshold,
		LabelShouldHoldRule:        math.Abs(residual) <= holdThreshold,
	}
}

func targetPositionFromScoreLayer(scores ScoreLayer, feature pricecycleml.FeatureSnapshot, config pricecycleml.Config, currentWeight float64) float64 {
	capWeight := config.BuyTier0Cap
	switch {
	case scores.BuyScore >= config.BuyTier3Threshold:
		capWeight = config.BuyTier3Cap
	case scores.BuyScore >= config.BuyTier2Threshold:
		capWeight = config.BuyTier2Cap
	case scores.BuyScore >= config.BuyTier1Threshold:
		capWeight = config.BuyTier1Cap
	}
	if scores.TrendScore < 60 && scores.BuyScore >= config.BuyTier2Threshold {
		capWeight = math.Min(capWeight, config.MaxTrendBadPosition)
	}
	if !feature.BottomPreheatWindowFlag && !feature.BottomCoreWindowFlag && !feature.PreHalvingBottomCoreFlag && scores.BuyScore >= config.BuyTier2Threshold {
		capWeight = math.Min(capWeight, config.MaxOutsideBottomWindow)
	}
	target := capWeight
	if scores.SellScore > config.SellReduceThreshold {
		target = math.Min(target, math.Max(config.CorePosition, currentWeight-0.15))
	}
	if scores.DrawdownRiskScore > config.DrawdownPauseThreshold {
		target = math.Min(target, currentWeight)
		if scores.SellScore > config.SellReduceThreshold {
			target = math.Min(target, math.Max(config.CorePosition, currentWeight-0.10))
		}
	}
	target = math.Min(target, config.MaxPosition)
	target = math.Max(target, 0)
	return quant.ClipFloat64(target, 0, 1)
}

func buildLabels(bars []quant.PriceBar, index int, horizons LabelHorizons) (ScoreLayer, bool) {
	if index < 0 || index >= len(bars) || bars[index].Close <= 0 {
		return ScoreLayer{}, false
	}
	maxHorizon := maxInt(horizons.ShortBars, horizons.MediumBars, horizons.LongBars)
	if maxHorizon <= 0 || index+maxHorizon >= len(bars) {
		return ScoreLayer{}, false
	}
	closeNow := bars[index].Close
	shortReturn := futureLogReturn(bars, index, horizons.ShortBars)
	mediumReturn := futureLogReturn(bars, index, horizons.MediumBars)
	longReturn := futureLogReturn(bars, index, horizons.LongBars)
	mediumDownside := futureDownsideFromEntry(bars, index, horizons.MediumBars)
	longPeakDrawdown := futurePeakDrawdown(bars, index, horizons.LongBars)

	buy := 50 +
		35*math.Tanh(2.4*mediumReturn) +
		20*math.Tanh(1.2*longReturn) -
		25*math.Tanh(3.0*mediumDownside)
	sell := 50 -
		30*math.Tanh(2.0*mediumReturn) -
		15*math.Tanh(1.1*longReturn) +
		35*math.Tanh(2.5*longPeakDrawdown) +
		10*math.Tanh(3.0*math.Max(0, -shortReturn))
	trend := 50 +
		35*math.Tanh(2.0*mediumReturn) +
		15*math.Tanh(1.0*longReturn)
	risk := 100 * quant.ClipFloat64(1.35*(0.60*longPeakDrawdown+0.40*mediumDownside), 0, 1)
	if closeNow <= 0 {
		return ScoreLayer{}, false
	}
	return ScoreLayer{
		BuyScore:          quant.ClipFloat64(buy, 0, 100),
		SellScore:         quant.ClipFloat64(sell, 0, 100),
		TrendScore:        quant.ClipFloat64(trend, 0, 100),
		DrawdownRiskScore: quant.ClipFloat64(risk, 0, 100),
		Confidence:        1,
		Available:         true,
	}, true
}

func futureLogReturn(bars []quant.PriceBar, index int, horizon int) float64 {
	if horizon <= 0 || index+horizon >= len(bars) || bars[index].Close <= 0 || bars[index+horizon].Close <= 0 {
		return 0
	}
	return math.Log(bars[index+horizon].Close / bars[index].Close)
}

func futureDownsideFromEntry(bars []quant.PriceBar, index int, horizon int) float64 {
	if horizon <= 0 || index+horizon >= len(bars) || bars[index].Close <= 0 {
		return 0
	}
	entry := bars[index].Close
	low := entry
	for i := index + 1; i <= index+horizon; i++ {
		if bars[i].Close > 0 && bars[i].Close < low {
			low = bars[i].Close
		}
	}
	return quant.ClipFloat64(1-low/entry, 0, 1)
}

func futurePeakDrawdown(bars []quant.PriceBar, index int, horizon int) float64 {
	if horizon <= 0 || index+horizon >= len(bars) || bars[index].Close <= 0 {
		return 0
	}
	peak := bars[index].Close
	maxDrawdown := 0.0
	for i := index + 1; i <= index+horizon; i++ {
		closePrice := bars[i].Close
		if closePrice <= 0 {
			continue
		}
		if closePrice > peak {
			peak = closePrice
		}
		if peak > 0 {
			maxDrawdown = math.Max(maxDrawdown, 1-closePrice/peak)
		}
	}
	return quant.ClipFloat64(maxDrawdown, 0, 1)
}

func normalizeDatasetConfig(cfg DatasetConfig) DatasetConfig {
	defaults := DefaultDatasetConfig()
	if cfg.WarmupBars <= 0 {
		cfg.WarmupBars = defaults.WarmupBars
	}
	if cfg.Horizons.ShortBars <= 0 {
		cfg.Horizons.ShortBars = defaults.Horizons.ShortBars
	}
	if cfg.Horizons.MediumBars <= 0 {
		cfg.Horizons.MediumBars = defaults.Horizons.MediumBars
	}
	if cfg.Horizons.LongBars <= 0 {
		cfg.Horizons.LongBars = defaults.Horizons.LongBars
	}
	cfg.LabelMode = strings.TrimSpace(strings.ToLower(cfg.LabelMode))
	if cfg.LabelMode == "" {
		cfg.LabelMode = defaults.LabelMode
	}
	if cfg.LabelMode != LabelModeTeacherBlend && cfg.LabelMode != LabelModeFutureOutcomes {
		cfg.LabelMode = defaults.LabelMode
	}
	return cfg
}

func scoreLayerFromRule(rule pricecycleml.RuleResult) ScoreLayer {
	return ScoreLayer{
		BuyScore:          rule.BuyScore,
		SellScore:         rule.SellScore,
		TrendScore:        rule.TrendScore,
		DrawdownRiskScore: rule.DrawdownRiskScore,
		Confidence:        1,
		Available:         true,
	}
}

func blendLabels(teacher, future ScoreLayer, teacherWeight float64) ScoreLayer {
	teacherWeight = quant.ClipFloat64(teacherWeight, 0, 1)
	futureWeight := 1 - teacherWeight
	return ScoreLayer{
		BuyScore:          quant.ClipFloat64(teacherWeight*teacher.BuyScore+futureWeight*future.BuyScore, 0, 100),
		SellScore:         quant.ClipFloat64(teacherWeight*teacher.SellScore+futureWeight*future.SellScore, 0, 100),
		TrendScore:        quant.ClipFloat64(teacherWeight*teacher.TrendScore+futureWeight*future.TrendScore, 0, 100),
		DrawdownRiskScore: quant.ClipFloat64(teacherWeight*teacher.DrawdownRiskScore+futureWeight*future.DrawdownRiskScore, 0, 100),
		Confidence:        1,
		Available:         true,
	}
}

func sampleWeight(labels ScoreLayer) float64 {
	directionalEdge := math.Abs(labels.BuyScore-labels.SellScore) / 100
	risk := labels.DrawdownRiskScore / 100
	extreme := 0.0
	if labels.BuyScore >= 65 || labels.SellScore >= 65 || labels.DrawdownRiskScore >= 70 {
		extreme = 0.75
	}
	return quant.ClipFloat64(1+1.4*directionalEdge+0.9*risk+extreme, 1, 4)
}

func errNotEnoughRows(got, want int) error {
	return fmt.Errorf("not enough klines for pricecycleml lab: got %d, need at least %d", got, want)
}

func maxInt(values ...int) int {
	out := 0
	for _, value := range values {
		if value > out {
			out = value
		}
	}
	return out
}
