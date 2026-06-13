package pricecycleml

import (
	"math"

	"quantsaas/internal/quant"
)

type LayerScores struct {
	BuyScore          float64
	SellScore         float64
	TrendScore        float64
	DrawdownRiskScore float64
	Confidence        float64
	Available         bool
}

type RuleResult struct {
	LayerScores
	TargetPosition float64
}

type EnsembleResult struct {
	FinalBuyScore          float64
	FinalSellScore         float64
	FinalTrendScore        float64
	FinalDrawdownRiskScore float64
	RuleWeight             float64
	TCNWeight              float64
	PatchTSTWeight         float64
	Regime                 string
	TargetPosition         float64
}

func EvaluateRuleLayer(feature FeatureSnapshot, config Config, currentWeight float64) RuleResult {
	buy := 0.0
	if feature.BottomPreheatWindowFlag || feature.PreHalvingBottomPreheatFlag {
		buy += config.BottomPreheatBuyScore
	}
	if feature.BottomCoreWindowFlag || feature.PreHalvingBottomCoreFlag {
		buy += config.BottomCoreBuyScore
	}
	if feature.DrawdownFromCumulativeATH >= 0.50 {
		buy += config.Drawdown50BuyScore
	}
	if feature.DrawdownFromCumulativeATH >= 0.60 {
		buy += config.Drawdown60BuyScore
	}
	if feature.DrawdownFromCumulativeATH >= 0.70 {
		buy += config.Drawdown70BuyScore
	}
	if feature.CrossedAboveSMA200D {
		buy += config.CrossSMA200BuyScore
	}
	if feature.CrossedAboveSMA20W {
		buy += config.CrossSMA20WBuyScore
	}
	if feature.Momentum30DRecovered || feature.Momentum90DRecovered {
		buy += config.MomentumRecoveryBuyScore
	}
	if feature.RealizedVol30D < feature.RealizedVol90D && feature.RealizedVol90D > 0 {
		buy += config.VolCoolingBuyScore
	}
	if feature.ReboundFromRollingLow365D >= 0.20 {
		buy += config.Rebound20BuyScore
	}
	if feature.ReboundFromRollingLow365D >= 0.30 {
		buy += config.Rebound30BuyScore
	}
	if feature.Price < feature.SMA200D && feature.SMA200DSlope < 0 {
		buy -= config.BreakSMA200BuyPenalty
	}
	if feature.Price < feature.SMA20W && feature.SMA20WSlope < 0 {
		buy -= config.BreakSMA20WBuyPenalty
	}
	if feature.DaysSinceRollingLow365D == 0 && feature.Return30D < 0 {
		buy -= config.NewLowBuyPenalty
	}

	trend := trendScore(feature)
	risk := drawdownRiskScore(feature, config)
	if risk > config.DrawdownPauseThreshold {
		buy -= config.HighRiskBuyPenalty
	}
	if feature.BottomInvalidWindowFlag && trend < 45 {
		buy -= config.ExpiredWindowBuyPenalty
	}

	sell := 0.0
	if feature.TopPreheatWindowFlag {
		sell += config.TopPreheatSellScore
	}
	if feature.TopCoreWindowFlag {
		sell += config.TopCoreSellScore
	}
	if feature.DaysSinceHalving > config.TopCoreEndDays && feature.Return365D > 1.0 {
		sell += config.TopLateExtendedScore
	}
	if ratioFromLog(feature.CloseToSMA200D) >= config.SMA200Extension1 {
		sell += config.SMA200Extension1Score
	}
	if ratioFromLog(feature.CloseToSMA200D) >= config.SMA200Extension2 {
		sell += config.SMA200Extension2Score
	}
	if feature.Return90D >= config.ExtremeReturn90D || feature.Return180D >= config.ExtremeReturn180D {
		sell += config.ExtremeReturnSellScore
	}
	if feature.CrossedBelowSMA20W {
		sell += config.BreakSMA20WSellScore
	}
	if feature.CrossedBelowSMA50W {
		sell += config.BreakSMA50WSellScore
	}
	if feature.DrawdownFromCumulativeATH >= 0.20 {
		sell += config.ATHDrawdown20SellScore
	}
	if feature.DrawdownFromCumulativeATH >= 0.30 {
		sell += config.ATHDrawdown30SellScore
	}
	if feature.Price > feature.SMA20W && feature.SMA20WSlope > 0 {
		sell -= config.ConstructiveTrendCredit
	}
	if trend > 65 && feature.DrawdownFromCumulativeATH < 0.20 {
		sell -= config.NoDrawdownTrendCredit
	}

	layer := LayerScores{
		BuyScore:          quant.ClipFloat64(buy, 0, 100),
		SellScore:         quant.ClipFloat64(sell, 0, 100),
		TrendScore:        quant.ClipFloat64(trend, 0, 100),
		DrawdownRiskScore: quant.ClipFloat64(risk, 0, 100),
		Confidence:        1,
		Available:         true,
	}
	return RuleResult{
		LayerScores:    layer,
		TargetPosition: targetPosition(layer, feature, config, currentWeight),
	}
}

func BuildEnsemble(rule RuleResult, tcn, patch LayerScores, feature FeatureSnapshot, config Config, currentWeight float64) EnsembleResult {
	ruleWeight := config.RuleWeight
	tcnWeight := modelWeight(config.TCNWeight, tcn, config)
	patchWeight := modelWeight(config.PatchTSTWeight, patch, config)
	if tcn.Available && patch.Available {
		disagreement := averageScoreDisagreement(tcn, patch)
		if disagreement > config.MaxModelDisagreement {
			tcnWeight *= config.LowConfidenceMultiplier
			patchWeight *= config.LowConfidenceMultiplier
		}
	}
	if !tcn.Available {
		ruleWeight += config.TCNWeight
	}
	if !patch.Available {
		ruleWeight += config.PatchTSTWeight
	}
	total := ruleWeight + tcnWeight + patchWeight
	if total <= 0 {
		ruleWeight, total = 1, 1
	}
	ruleWeight /= total
	tcnWeight /= total
	patchWeight /= total

	final := LayerScores{
		BuyScore:          weightedScore(rule.BuyScore, tcn.BuyScore, patch.BuyScore, ruleWeight, tcnWeight, patchWeight),
		SellScore:         weightedScore(rule.SellScore, tcn.SellScore, patch.SellScore, ruleWeight, tcnWeight, patchWeight),
		TrendScore:        weightedScore(rule.TrendScore, tcn.TrendScore, patch.TrendScore, ruleWeight, tcnWeight, patchWeight),
		DrawdownRiskScore: weightedScore(rule.DrawdownRiskScore, tcn.DrawdownRiskScore, patch.DrawdownRiskScore, ruleWeight, tcnWeight, patchWeight),
		Confidence:        1,
		Available:         true,
	}
	return EnsembleResult{
		FinalBuyScore:          quant.ClipFloat64(final.BuyScore, 0, 100),
		FinalSellScore:         quant.ClipFloat64(final.SellScore, 0, 100),
		FinalTrendScore:        quant.ClipFloat64(final.TrendScore, 0, 100),
		FinalDrawdownRiskScore: quant.ClipFloat64(final.DrawdownRiskScore, 0, 100),
		RuleWeight:             ruleWeight,
		TCNWeight:              tcnWeight,
		PatchTSTWeight:         patchWeight,
		Regime:                 classifyRegime(final),
		TargetPosition:         targetPosition(final, feature, config, currentWeight),
	}
}

func trendScore(feature FeatureSnapshot) float64 {
	score := 0.0
	unit := 100.0 / 7.0
	if feature.Price > feature.SMA200D && feature.SMA200D > 0 {
		score += unit
	}
	if feature.SMA200DSlope > 0 {
		score += unit
	}
	if feature.Price > feature.SMA20W && feature.SMA20W > 0 {
		score += unit
	}
	if feature.SMA20WSlope > 0 {
		score += unit
	}
	if feature.Momentum90D > 0 {
		score += unit
	}
	if feature.Momentum180D > 0 {
		score += unit
	}
	if feature.Momentum365D > 0 {
		score += unit
	}
	return score
}

func drawdownRiskScore(feature FeatureSnapshot, config Config) float64 {
	score := 0.0
	if feature.TopPreheatWindowFlag {
		score += 10
	}
	if feature.TopCoreWindowFlag {
		score += 20
	}
	if feature.TopLateWindowFlag {
		score += 12
	}
	extension := ratioFromLog(feature.CloseToSMA200D)
	if extension >= config.SMA200Extension1 {
		score += 15
	}
	if extension >= config.SMA200Extension2 {
		score += 10
	}
	if feature.RealizedVol30D > feature.RealizedVol90D*1.5 && feature.RealizedVol90D > 0 {
		score += 10
	}
	if feature.Price < feature.SMA20W && feature.SMA20WSlope < 0 {
		score += 15
	}
	if feature.Price < feature.SMA50W && feature.SMA50WSlope < 0 {
		score += 15
	}
	if feature.Price < feature.SMA200D && feature.SMA200DSlope < 0 {
		score += 15
	}
	if feature.Momentum90D < 0 {
		score += 8
	}
	if feature.Momentum180D < 0 {
		score += 8
	}
	if feature.TopCoreWindowFlag && feature.DrawdownFromCumulativeATH >= 0.20 {
		score += 15
	}
	if feature.DrawdownFromCumulativeATH >= 0.35 {
		score += 10
	}
	return quant.ClipFloat64(score, 0, 100)
}

func targetPosition(scores LayerScores, feature FeatureSnapshot, config Config, currentWeight float64) float64 {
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
		capWeight = minFloat(capWeight, config.MaxTrendBadPosition)
	}
	if !feature.BottomPreheatWindowFlag && !feature.BottomCoreWindowFlag && !feature.PreHalvingBottomCoreFlag && scores.BuyScore >= config.BuyTier2Threshold {
		capWeight = minFloat(capWeight, config.MaxOutsideBottomWindow)
	}
	target := capWeight
	if scores.SellScore > config.SellReduceThreshold {
		target = minFloat(target, maxFloat(config.CorePosition, currentWeight-0.15))
	}
	if scores.DrawdownRiskScore > config.DrawdownPauseThreshold {
		target = minFloat(target, currentWeight)
		if scores.SellScore > config.SellReduceThreshold {
			target = minFloat(target, maxFloat(config.CorePosition, currentWeight-0.10))
		}
	}
	target = minFloat(target, config.MaxPosition)
	target = maxFloat(target, 0)
	return quant.ClipFloat64(target, 0, 1)
}

func classifyRegime(scores LayerScores) string {
	switch {
	case scores.DrawdownRiskScore >= 70 && scores.SellScore >= 60:
		return RegimeDistribution
	case scores.TrendScore < 35 && scores.SellScore >= 50:
		return RegimeDowntrend
	case scores.BuyScore >= 60 && scores.DrawdownRiskScore < 65:
		return RegimeAccumulation
	case scores.TrendScore >= 60 && scores.SellScore < 60:
		return RegimeUptrend
	default:
		return RegimeNeutral
	}
}

func modelWeight(base float64, scores LayerScores, config Config) float64 {
	if !scores.Available {
		return 0
	}
	weight := base
	if scores.Confidence < config.MinModelConfidence {
		weight *= config.LowConfidenceMultiplier
	}
	return weight
}

func weightedScore(rule, tcn, patch, ruleWeight, tcnWeight, patchWeight float64) float64 {
	return rule*ruleWeight + tcn*tcnWeight + patch*patchWeight
}

func averageScoreDisagreement(a, b LayerScores) float64 {
	return (absFloat(a.BuyScore-b.BuyScore) +
		absFloat(a.SellScore-b.SellScore) +
		absFloat(a.TrendScore-b.TrendScore) +
		absFloat(a.DrawdownRiskScore-b.DrawdownRiskScore)) / 4
}

func ratioFromLog(logRatio float64) float64 {
	if logRatio == 0 {
		return 0
	}
	return math.Exp(logRatio) - 1
}

func absFloat(v float64) float64 {
	if v < 0 {
		return -v
	}
	return v
}
