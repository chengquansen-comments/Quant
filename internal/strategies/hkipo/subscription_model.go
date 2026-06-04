package hkipo

import (
	"errors"
	"math"
	"sort"
	"strings"

	"quantsaas/internal/quant"
)

const (
	subscriptionMultipleModelKind            = "subscription_multiple_ridge_log_v1"
	subscriptionMultipleS57ModelKind         = "subscription_multiple_s57_recent_heat"
	subscriptionMultipleS58ModelKind         = "subscription_multiple_s58_capital_pool_soft"
	subscriptionMultipleS59ModelKind         = "subscription_multiple_s59_log_mae_topic_alpha"
	subscriptionMultipleS60ModelKind         = "subscription_multiple_s60_ev_equilibrium"
	subscriptionMultipleS61ModelKind         = "subscription_multiple_s61_mape_core"
	subscriptionMultipleS62ModelKind         = "subscription_multiple_s62_mape_weighted_demand"
	subscriptionMultipleS63ModelKind         = "subscription_multiple_s63_mape_q20_demand"
	subscriptionMultipleLogScale             = 1000.0
	subscriptionPublicDemandTargetScaleHKD   = 50_000_000_000.0
	subscriptionDefaultInitialPublicOfferHKD = 100_000_000.0
	subscriptionMultiplePredictionShrinkage  = 0.55
	subscriptionMultipleS57Shrinkage         = 0.72
	subscriptionMultipleS58Shrinkage         = 0.64
	subscriptionMultipleS59Shrinkage         = 0.75
	subscriptionMultipleS60Shrinkage         = 0.75
	subscriptionMultipleS62Shrinkage         = 0.60
	subscriptionMultipleS62BaselineQuantile  = 0.30
	subscriptionMultipleS63RidgeLambda       = 0.03
	subscriptionMultipleS63Shrinkage         = 0.35
	subscriptionMultipleS63BaselineQuantile  = 0.20
	subscriptionEquilibriumStrength          = 1.0
	subscriptionEquilibriumMinDamp           = 0.35
	subscriptionEquilibriumTargetEV          = 0.00025
	subscriptionEquilibriumSlopeEV           = 0.00060
)

var subscriptionMultipleFeatureNames = []string{
	"intercept",
	"recent_ipo_avg_return",
	"recent_ipo_win_rate",
	"recent_ipo_break_rate",
	"recent_ipo_momentum",
	"recent_ipo_return_volatility",
	"recent_ipo_count_30d",
	"recent_public_subscription_log_median",
	"recent_public_subscription_log_p75",
	"recent_public_subscription_hot_rate",
	"recent_public_subscription_momentum",
	"recent_public_subscription_count",
	"recent_public_subscription_log_max",
	"recent_public_subscription_heat_boost",
	"recent_public_demand_pool_log",
	"recent_public_demand_p75_log",
	"initial_public_offer_to_pool",
	"sponsor_score",
	"underwriter_score",
	"sponsor_history_alpha",
	"sponsor_history_win_rate",
	"sponsor_history_break_rate",
	"sponsor_history_confidence",
	"offer_size_log",
	"market_cap_log",
	"offer_to_market_cap",
	"public_offer_pct",
	"cornerstone_pct",
	"old_share_pct",
	"revenue_growth",
	"gross_margin",
	"net_margin",
	"hsi_20d_log_return",
	"hstech_20d_log_return",
	"sector_20d_log_return",
	"market_volatility_21d",
	"days_locked",
	"same_batch_ipo_count",
	"same_batch_offer_size_share",
	"initial_public_offer_hkd_log",
	"top_head_to_offer_size_pct",
	"topic_robotics",
	"topic_intelligent_tech",
	"topic_biotech",
	"topic_hard_tech",
	"topic_medical",
	"topic_consumer",
	"topic_b_share",
	"topic_p_share",
}

func CalibrateSubscriptionMultiple(samples []CalibrationSample, options CalibrationOptions) (CalibrationResult, error) {
	if len(samples) < 20 {
		return CalibrationResult{}, errors.New("at least 20 calibration samples are required")
	}
	targetKind := strings.TrimSpace(options.SubscriptionTargetKind)
	if targetKind == "" {
		targetKind = SubscriptionTargetPublicDemand
	}
	if targetKind != SubscriptionTargetMultiple && targetKind != SubscriptionTargetPublicDemand {
		return CalibrationResult{}, errors.New("unsupported public subscription target kind")
	}
	if options.RidgeLambda <= 0 {
		if targetKind == SubscriptionTargetPublicDemand {
			options.RidgeLambda = subscriptionMultipleS63RidgeLambda
		} else {
			options.RidgeLambda = 0.03
		}
	}
	if options.TestRatio <= 0 || options.TestRatio >= 0.5 {
		options.TestRatio = 0.25
	}
	if targetKind == SubscriptionTargetMultiple && options.SubscriptionRecentWeight <= 0 {
		options.SubscriptionRecentWeight = 2.25
	}
	if options.SubscriptionRecentHalfLifeDays <= 0 {
		options.SubscriptionRecentHalfLifeDays = 180
	}
	if options.SubscriptionPredictionShrinkage <= 0 {
		if targetKind == SubscriptionTargetPublicDemand {
			options.SubscriptionPredictionShrinkage = subscriptionMultipleS63Shrinkage
		} else {
			options.SubscriptionPredictionShrinkage = subscriptionMultipleS60Shrinkage
		}
	}
	if options.SubscriptionPredictionShrinkage > 1 {
		options.SubscriptionPredictionShrinkage = 1
	}
	if targetKind == SubscriptionTargetMultiple && options.SubscriptionEquilibriumStrength <= 0 {
		options.SubscriptionEquilibriumStrength = subscriptionEquilibriumStrength
	}
	if options.SubscriptionEquilibriumStrength < 0 {
		options.SubscriptionEquilibriumStrength = 0
	}
	if options.SubscriptionEquilibriumStrength > 1 {
		options.SubscriptionEquilibriumStrength = 1
	}
	if options.SubscriptionEquilibriumMinDamp <= 0 {
		options.SubscriptionEquilibriumMinDamp = subscriptionEquilibriumMinDamp
	}
	if options.SubscriptionEquilibriumMinDamp > 1 {
		options.SubscriptionEquilibriumMinDamp = 1
	}
	if options.SubscriptionEquilibriumTargetEV <= 0 {
		options.SubscriptionEquilibriumTargetEV = subscriptionEquilibriumTargetEV
	}
	if targetKind == SubscriptionTargetPublicDemand {
		if options.SubscriptionBaselineQuantile <= 0 || options.SubscriptionBaselineQuantile > 1 {
			options.SubscriptionBaselineQuantile = subscriptionMultipleS63BaselineQuantile
		}
		if options.SubscriptionDemandTargetScaleHKD <= 0 {
			options.SubscriptionDemandTargetScaleHKD = subscriptionPublicDemandTargetScaleHKD
		}
		if strings.TrimSpace(options.SubscriptionTrainingWeighting) == "" {
			options.SubscriptionTrainingWeighting = SubscriptionWeightMAPEInverse
		}
	} else if options.SubscriptionBaselineQuantile <= 0 || options.SubscriptionBaselineQuantile > 1 {
		options.SubscriptionBaselineQuantile = 0.50
	}

	filtered := make([]CalibrationSample, 0, len(samples))
	for _, sample := range samples {
		if sample.Candidate.OfferPriceHKD <= 0 || sample.Candidate.BoardLotSize <= 0 || sample.Candidate.PublicSubscriptionMultiple <= 0 {
			continue
		}
		filtered = append(filtered, sample)
	}
	if len(filtered) < 20 {
		return CalibrationResult{}, errors.New("not enough valid public subscription multiple samples")
	}
	sort.SliceStable(filtered, func(i, j int) bool {
		if filtered[i].DecisionMS == filtered[j].DecisionMS {
			return filtered[i].Candidate.StockCode < filtered[j].Candidate.StockCode
		}
		return filtered[i].DecisionMS < filtered[j].DecisionMS
	})
	filtered = EnrichCalibrationSamplesByDecision(filtered)

	features := make([][]float64, 0, len(filtered))
	targets := make([]float64, 0, len(filtered))
	actualMultiples := make([]float64, 0, len(filtered))
	for _, sample := range filtered {
		targetMultiple := sample.Candidate.PublicSubscriptionMultiple
		featureCandidate := sample.Candidate
		featureCandidate.PublicSubscriptionMultiple = 0
		featureCandidate.MarginSubscriptionMultiple = 0
		features = append(features, subscriptionMultipleFeatures(featureCandidate))
		targets = append(targets, subscriptionTargetForCandidate(sample.Candidate, targetMultiple, targetKind, options.SubscriptionDemandTargetScaleHKD))
		actualMultiples = append(actualMultiples, targetMultiple)
	}

	testCount := int(math.Round(float64(len(filtered)) * options.TestRatio))
	if testCount < 10 && len(filtered) >= 40 {
		testCount = 10
	}
	if testCount >= len(filtered) {
		testCount = len(filtered) / 4
	}
	trainCount := len(filtered) - testCount
	if trainCount < 10 {
		return CalibrationResult{}, errors.New("not enough training samples after split")
	}

	weights := subscriptionTrainingWeightsForTarget(filtered[:trainCount], options)
	coef, ok := weightedRidgeSolve(features[:trainCount], targets[:trainCount], weights, options.RidgeLambda)
	if !ok {
		return CalibrationResult{}, errors.New("subscription multiple calibration matrix is singular")
	}
	medianMultiple := medianFloat64(actualMultiples[:trainCount], defaultSubscriptionPublicMultiple(DefaultParams().Config))
	baselineMultiple := quantileFloat64(actualMultiples[:trainCount], options.SubscriptionBaselineQuantile, medianMultiple)
	modelVersion := SubscriptionModelVersionS63
	modelKind := subscriptionMultipleS63ModelKind
	if targetKind == SubscriptionTargetMultiple {
		modelVersion = SubscriptionModelVersionS61
		modelKind = subscriptionMultipleS61ModelKind
	}
	config := DefaultParams().Config
	config.SubscriptionModelVersion = modelVersion
	config.SubscriptionTargetKind = targetKind
	config.SubscriptionFeatureNames = copyStrings(subscriptionMultipleFeatureNames)
	config.SubscriptionCoefficients = copyFloats(coef)
	config.SubscriptionDefaultMultiple = baselineMultiple
	config.SubscriptionBaselineQuantile = options.SubscriptionBaselineQuantile
	config.SubscriptionDemandTargetScaleHKD = options.SubscriptionDemandTargetScaleHKD
	config.SubscriptionTrainingWeighting = options.SubscriptionTrainingWeighting
	config.SubscriptionPredictionFloor = 1
	config.SubscriptionPredictionCeiling = 20000
	config.SubscriptionPredictionShrinkage = options.SubscriptionPredictionShrinkage
	config.SubscriptionEquilibriumStrength = options.SubscriptionEquilibriumStrength
	config.SubscriptionEquilibriumMinDamp = options.SubscriptionEquilibriumMinDamp
	config.SubscriptionEquilibriumTargetEV = options.SubscriptionEquilibriumTargetEV

	predictedTargets := predictLinear(features, coef)
	predictedMultiples := predictSubscriptionMultiplesForSamples(filtered, config)
	baselineMultiples := make([]float64, len(predictedTargets))
	for i := range predictedTargets {
		baselineMultiples[i] = baselineMultiple
	}
	return CalibrationResult{
		Params: CalibrationParamPack{Config: config},
		Report: CalibrationReport{
			ModelKind:                         modelKind,
			SampleCount:                       len(filtered),
			TrainCount:                        trainCount,
			TestCount:                         testCount,
			FeatureCount:                      len(subscriptionMultipleFeatureNames),
			TrainRMSE:                         rmse(predictedMultiples[:trainCount], actualMultiples[:trainCount]),
			TestRMSE:                          rmse(predictedMultiples[trainCount:], actualMultiples[trainCount:]),
			RawTrainRMSE:                      rmse(predictedTargets[:trainCount], targets[:trainCount]),
			RawTestRMSE:                       rmse(predictedTargets[trainCount:], targets[trainCount:]),
			BaselineRMSE:                      rmse(baselineMultiples[trainCount:], actualMultiples[trainCount:]),
			SubscriptionRMSE:                  rmse(predictedMultiples[trainCount:], actualMultiples[trainCount:]),
			SubscriptionMAE:                   mae(predictedMultiples[trainCount:], actualMultiples[trainCount:]),
			SubscriptionMAPE:                  subscriptionMAPE(predictedMultiples[trainCount:], actualMultiples[trainCount:]),
			SubscriptionClippedMAPE20:         subscriptionClippedMAPE(predictedMultiples[trainCount:], actualMultiples[trainCount:], 20),
			SubscriptionLogMAE:                subscriptionLogMAE(predictedMultiples[trainCount:], actualMultiples[trainCount:]),
			SubscriptionLogRMSE:               subscriptionLogRMSE(predictedMultiples[trainCount:], actualMultiples[trainCount:]),
			SubscriptionFoldMAE:               subscriptionFoldMAE(predictedMultiples[trainCount:], actualMultiples[trainCount:]),
			SubscriptionBaselineMAE:           mae(baselineMultiples[trainCount:], actualMultiples[trainCount:]),
			SubscriptionBaselineMAPE:          subscriptionMAPE(baselineMultiples[trainCount:], actualMultiples[trainCount:]),
			SubscriptionBaselineClippedMAPE20: subscriptionClippedMAPE(baselineMultiples[trainCount:], actualMultiples[trainCount:], 20),
			SubscriptionBaselineLogMAE:        subscriptionLogMAE(baselineMultiples[trainCount:], actualMultiples[trainCount:]),
			SubscriptionMedianMultiple:        medianMultiple,
			SubscriptionBaselineMultiple:      baselineMultiple,
			SubscriptionEvaluatedRows:         len(filtered),
			SubscriptionTargetKind:            targetKind,
			SubscriptionBaselineQuantile:      options.SubscriptionBaselineQuantile,
			SubscriptionDemandTargetScaleHKD:  options.SubscriptionDemandTargetScaleHKD,
			SubscriptionTrainingWeighting:     options.SubscriptionTrainingWeighting,
			SubscriptionRecentWeight:          options.SubscriptionRecentWeight,
			SubscriptionRecentHalfLifeDays:    options.SubscriptionRecentHalfLifeDays,
			SubscriptionPredictionShrinkage:   options.SubscriptionPredictionShrinkage,
			SubscriptionEquilibriumStrength:   options.SubscriptionEquilibriumStrength,
			SubscriptionEquilibriumMinDamp:    options.SubscriptionEquilibriumMinDamp,
			SubscriptionEquilibriumTargetEV:   options.SubscriptionEquilibriumTargetEV,
		},
	}, nil
}

func ApplySubscriptionMultipleForecasts(candidates []CandidateSnapshot, params Params) []CandidateSnapshot {
	if len(candidates) == 0 {
		return nil
	}
	config := clampConfig(params.Config)
	prepared := prepareSubscriptionForecastCandidates(candidates)
	out := make([]CandidateSnapshot, len(candidates))
	for i, candidate := range prepared {
		out[i] = applySubscriptionMultipleForecast(candidate, config)
	}
	return out
}

func prepareSubscriptionForecastCandidates(candidates []CandidateSnapshot) []CandidateSnapshot {
	if !hasCompleteSameBatchFeatures(candidates) {
		return EnrichBatchCandidateFeatures(candidates)
	}
	out := make([]CandidateSnapshot, len(candidates))
	copy(out, candidates)
	for i := range out {
		out[i] = enrichIssuanceStructureFeatures(out[i])
	}
	return out
}

func applySubscriptionMultipleForecast(candidate CandidateSnapshot, config ModelConfig) CandidateSnapshot {
	if candidate.PublicSubscriptionMultiple > 0 || candidate.Stage != StagePreSubscription {
		return candidate
	}
	predicted := PredictPublicSubscriptionMultiple(candidate, config)
	if predicted > 0 {
		candidate.PublicSubscriptionMultiple = predicted
	}
	return candidate
}

func PredictPublicSubscriptionMultiple(candidate CandidateSnapshot, config ModelConfig) float64 {
	config = clampConfig(config)
	if len(config.SubscriptionCoefficients) > 0 && len(config.SubscriptionFeatureNames) == len(config.SubscriptionCoefficients) {
		target := dot(config.SubscriptionCoefficients, subscriptionMultipleFeaturesForNames(candidate, config.SubscriptionFeatureNames))
		return subscriptionMultiplePredictionFromTargetForCandidate(target, candidate, config)
	}
	return defaultSubscriptionPublicMultiple(config)
}

func subscriptionMultipleFeatures(candidate CandidateSnapshot) []float64 {
	return subscriptionMultipleFeaturesForNames(candidate, subscriptionMultipleFeatureNames)
}

func subscriptionMultipleFeaturesForNames(candidate CandidateSnapshot, names []string) []float64 {
	features := make([]float64, len(names))
	for i, name := range names {
		features[i] = subscriptionMultipleFeatureByName(candidate, name)
	}
	return features
}

func subscriptionMultipleFeatureByName(candidate CandidateSnapshot, name string) float64 {
	offerRatio := candidate.OfferToMarketCapPct
	if offerRatio <= 0 && candidate.OfferSizeHKD > 0 && candidate.MarketCapHKD > 0 {
		offerRatio = candidate.OfferSizeHKD / candidate.MarketCapHKD
	}
	switch name {
	case "intercept":
		return 1
	case "recent_ipo_avg_return":
		return quant.ClipFloat64(candidate.RecentIPOAvgReturn/0.50, -2, 2)
	case "recent_ipo_win_rate":
		return quant.ClipFloat64(candidate.RecentIPOWinRate*2-1, -1, 1)
	case "recent_ipo_break_rate":
		return quant.ClipFloat64(candidate.RecentIPOBreakRate, 0, 1)
	case "recent_ipo_momentum":
		return quant.ClipFloat64(candidate.RecentIPOMomentum/0.50, -2, 2)
	case "recent_ipo_return_volatility":
		return quant.ClipFloat64(candidate.RecentIPOReturnVolatility/0.75, 0, 2)
	case "recent_ipo_count_30d":
		return quant.ClipFloat64(candidate.RecentIPOCount30D/20, 0, 2)
	case "recent_public_subscription_log_median":
		return scaledMultiple(candidate.RecentPublicSubscriptionMedian, 750)
	case "recent_public_subscription_log_p75":
		return scaledMultiple(candidate.RecentPublicSubscriptionP75, 1000)
	case "recent_public_subscription_hot_rate":
		return quant.ClipFloat64(candidate.RecentPublicSubscriptionHotRate, 0, 1)
	case "recent_public_subscription_momentum":
		return quant.ClipFloat64(candidate.RecentPublicSubscriptionMomentum/1.5, -2, 2)
	case "recent_public_subscription_count":
		return quant.ClipFloat64(candidate.RecentPublicSubscriptionCount/10, 0, 2)
	case "recent_public_subscription_log_max":
		return scaledMultiple(candidate.RecentPublicSubscriptionMax, 2000)
	case "recent_public_subscription_heat_boost":
		median := scaledMultiple(candidate.RecentPublicSubscriptionMedian, 750)
		p75 := scaledMultiple(candidate.RecentPublicSubscriptionP75, 1000)
		momentum := quant.ClipFloat64(candidate.RecentPublicSubscriptionMomentum/1.5, -1.5, 1.5)
		hotRate := quant.ClipFloat64(candidate.RecentPublicSubscriptionHotRate, 0, 1)
		return quant.ClipFloat64(0.35*median+0.30*p75+0.20*hotRate+0.15*momentum, -1, 2)
	case "recent_public_demand_pool_log":
		return scaledHKD(candidate.RecentPublicDemandPoolHKD, 50_000_000_000)
	case "recent_public_demand_p75_log":
		return scaledHKD(candidate.RecentPublicDemandP75HKD, 50_000_000_000)
	case "initial_public_offer_to_pool":
		initialPublicOfferHKD := initialPublicOfferAmountHKD(candidate)
		if initialPublicOfferHKD <= 0 || candidate.RecentPublicDemandPoolHKD <= 0 {
			return 0
		}
		return quant.ClipFloat64(initialPublicOfferHKD/candidate.RecentPublicDemandPoolHKD*100, 0, 2)
	case "sponsor_score":
		return quant.ClipFloat64(candidate.SponsorScore*2-1, -1, 1)
	case "underwriter_score":
		return quant.ClipFloat64(candidate.UnderwriterScore*2-1, -1, 1)
	case "sponsor_history_alpha":
		return quant.ClipFloat64(candidate.SponsorHistoryAlpha/0.50, -2, 2)
	case "sponsor_history_win_rate":
		return quant.ClipFloat64(candidate.SponsorHistoryWinRate*2-1, -1, 1)
	case "sponsor_history_break_rate":
		return quant.ClipFloat64(candidate.SponsorHistoryBreakRate, 0, 1)
	case "sponsor_history_confidence":
		return quant.ClipFloat64(candidate.SponsorHistoryConfidence, 0, 1)
	case "offer_size_log":
		return scaledHKD(candidate.OfferSizeHKD, 1_000_000_000)
	case "market_cap_log":
		return scaledHKD(candidate.MarketCapHKD, 10_000_000_000)
	case "offer_to_market_cap":
		return quant.ClipFloat64(offerRatio/0.40, 0, 2)
	case "public_offer_pct":
		return quant.ClipFloat64(candidate.PublicOfferPct/0.20, 0, 2)
	case "cornerstone_pct":
		return quant.ClipFloat64(candidate.CornerstonePct/0.50, 0, 2)
	case "old_share_pct":
		return quant.ClipFloat64(candidate.OldSharePct/0.50, 0, 2)
	case "revenue_growth":
		return quant.ClipFloat64(candidate.RevenueGrowth/1.0, -2, 2)
	case "gross_margin":
		return quant.ClipFloat64(candidate.GrossMargin*2-1, -1, 1)
	case "net_margin":
		return quant.ClipFloat64(candidate.NetMargin*3, -2, 2)
	case "hsi_20d_log_return":
		return quant.ClipFloat64(candidate.HSI20DLogReturn/0.15, -2, 2)
	case "hstech_20d_log_return":
		return quant.ClipFloat64(candidate.HSTECH20DLogReturn/0.20, -2, 2)
	case "sector_20d_log_return":
		return quant.ClipFloat64(candidate.Sector20DLogReturn/0.25, -2, 2)
	case "market_volatility_21d":
		return quant.ClipFloat64(candidate.MarketVolatility21D/0.08, 0, 2)
	case "days_locked":
		return quant.ClipFloat64(float64(candidate.DaysLocked)/7, 0, 2)
	case "same_batch_ipo_count":
		return quant.ClipFloat64(candidate.SameBatchIPOCount/5, 0, 2)
	case "same_batch_offer_size_share":
		return quant.ClipFloat64(candidate.SameBatchOfferSizeShare, 0, 1)
	case "initial_public_offer_hkd_log":
		return scaledHKD(candidate.InitialPublicOfferHKD, 100_000_000)
	case "top_head_to_offer_size_pct":
		return quant.ClipFloat64(candidate.TopHeadToOfferSizePct/0.20, 0, 2)
	case "topic_robotics":
		return boolFloat(candidateTextContains(candidate, "robot", "robotics", "autonomous", "ldrobot"))
	case "topic_intelligent_tech":
		return boolFloat(candidateTextContains(candidate, "intelligent", "intelligence", "ai", "deepzero", "uisee", "technology"))
	case "topic_biotech":
		return boolFloat(candidateTextContains(candidate, "bio", "biotech", "bioscience", "therapeutic", "therapeutics", "techbio"))
	case "topic_hard_tech":
		return boolFloat(candidateTextContains(candidate, "semiconductor", "numerical", "control", "cloud", "digital", "industrial", "vision"))
	case "topic_medical":
		return boolFloat(candidateTextContains(candidate, "medical", "medicine", "pharma", "dental", "sports medicine"))
	case "topic_consumer":
		return boolFloat(candidateTextContains(candidate, "outdoor", "sports", "cultural", "creative", "pooling", "service"))
	case "topic_b_share":
		return boolFloat(candidateTextContains(candidate, " - b ", "- b -", " b - h"))
	case "topic_p_share":
		return boolFloat(candidateTextContains(candidate, " - p ", "- p -", " p - h"))
	default:
		return 0
	}
}

func candidateTextContains(candidate CandidateSnapshot, needles ...string) bool {
	text := strings.ToLower(candidate.Name + " " + candidate.Industry)
	for _, needle := range needles {
		if strings.Contains(text, strings.ToLower(needle)) {
			return true
		}
	}
	return false
}

func boolFloat(value bool) float64 {
	if value {
		return 1
	}
	return 0
}

func heuristicPublicSubscriptionMultiple(candidate CandidateSnapshot, config ModelConfig) float64 {
	base := defaultSubscriptionPublicMultiple(config)
	logMultiple := math.Log1p(base)
	logMultiple += 0.45 * quant.ClipFloat64(candidate.RecentIPOAvgReturn/0.35, -1.5, 1.5)
	logMultiple += 0.35 * quant.ClipFloat64(candidate.RecentIPOMomentum/0.35, -1.5, 1.5)
	logMultiple -= 0.45 * quant.ClipFloat64(candidate.RecentIPOBreakRate, 0, 1)
	logMultiple += 0.25 * quant.ClipFloat64(candidate.SponsorHistoryAlpha/0.35, -1.5, 1.5)
	logMultiple += 0.20 * quant.ClipFloat64(candidate.SponsorScore*2-1, -1, 1)
	logMultiple += 0.15 * quant.ClipFloat64(candidate.UnderwriterScore*2-1, -1, 1)
	if candidate.OfferSizeHKD > 0 {
		logMultiple -= 0.16 * scaledHKD(candidate.OfferSizeHKD, 1_000_000_000)
	}
	if candidate.CornerstonePct > 0 {
		logMultiple -= 0.12 * quant.ClipFloat64(candidate.CornerstonePct/0.50, 0, 2)
	}
	if candidate.PublicOfferPct > 0 {
		logMultiple += 0.10 * quant.ClipFloat64((0.10-candidate.PublicOfferPct)/0.10, -1, 1)
	}
	if candidate.SameBatchIPOCount > 1 {
		logMultiple -= 0.10 * quant.ClipFloat64((candidate.SameBatchIPOCount-1)/4, 0, 1.5)
	}
	return clampSubscriptionMultiple(math.Expm1(logMultiple), config)
}

func subscriptionMultipleTarget(multiple float64) float64 {
	if multiple <= 0 {
		return 0
	}
	return math.Log1p(multiple) / math.Log1p(subscriptionMultipleLogScale)
}

func subscriptionMultipleFromTarget(target float64, config ModelConfig) float64 {
	floor := config.SubscriptionPredictionFloor
	ceiling := config.SubscriptionPredictionCeiling
	if floor <= 0 {
		floor = 1
	}
	if ceiling <= floor {
		ceiling = 5000
	}
	minTarget := math.Log1p(floor) / math.Log1p(subscriptionMultipleLogScale)
	maxTarget := math.Log1p(ceiling) / math.Log1p(subscriptionMultipleLogScale)
	return clampSubscriptionMultiple(math.Expm1(quant.ClipFloat64(target, minTarget, maxTarget)*math.Log1p(subscriptionMultipleLogScale)), config)
}

func subscriptionMultiplePredictionFromTarget(target float64, config ModelConfig) float64 {
	return subscriptionMultiplePredictionFromTargetForCandidate(target, CandidateSnapshot{}, config)
}

func subscriptionMultiplePredictionFromTargetForCandidate(target float64, candidate CandidateSnapshot, config ModelConfig) float64 {
	if subscriptionTargetKind(config) == SubscriptionTargetPublicDemand {
		return subscriptionPublicDemandPredictionFromTargetForCandidate(target, candidate, config)
	}
	baselineTarget := subscriptionTargetForCandidate(candidate, defaultSubscriptionPublicMultiple(config), SubscriptionTargetMultiple, 0)
	shrinkage := config.SubscriptionPredictionShrinkage
	if shrinkage <= 0 {
		shrinkage = subscriptionMultiplePredictionShrinkage
	}
	if shrinkage > 1 {
		shrinkage = 1
	}
	shrunkTarget := baselineTarget + shrinkage*(target-baselineTarget)
	raw := subscriptionMultipleFromTarget(shrunkTarget, config)
	return subscriptionEquilibriumAdjustedMultiple(candidate, raw, config)
}

func subscriptionPublicDemandPredictionFromTargetForCandidate(target float64, candidate CandidateSnapshot, config ModelConfig) float64 {
	baselineTarget := subscriptionTargetForCandidate(candidate, defaultSubscriptionPublicMultiple(config), SubscriptionTargetPublicDemand, subscriptionDemandTargetScale(config))
	shrinkage := config.SubscriptionPredictionShrinkage
	if shrinkage <= 0 {
		shrinkage = subscriptionMultipleS63Shrinkage
	}
	if shrinkage > 1 {
		shrinkage = 1
	}
	shrunkTarget := baselineTarget + shrinkage*(target-baselineTarget)
	return subscriptionMultipleFromDemandTargetForCandidate(shrunkTarget, candidate, config)
}

func subscriptionTargetKind(config ModelConfig) string {
	if config.SubscriptionTargetKind == SubscriptionTargetPublicDemand {
		return SubscriptionTargetPublicDemand
	}
	return SubscriptionTargetMultiple
}

func subscriptionDemandTargetScale(config ModelConfig) float64 {
	if config.SubscriptionDemandTargetScaleHKD > 0 {
		return config.SubscriptionDemandTargetScaleHKD
	}
	return subscriptionPublicDemandTargetScaleHKD
}

func subscriptionTargetForCandidate(candidate CandidateSnapshot, multiple float64, targetKind string, demandScaleHKD float64) float64 {
	if targetKind == SubscriptionTargetPublicDemand {
		return subscriptionPublicDemandTarget(candidate, multiple, demandScaleHKD)
	}
	return subscriptionMultipleTarget(multiple)
}

func subscriptionPublicDemandTarget(candidate CandidateSnapshot, multiple float64, demandScaleHKD float64) float64 {
	if multiple <= 0 {
		return 0
	}
	initialPublicOfferHKD := initialPublicOfferAmountForSubscriptionTarget(candidate)
	if demandScaleHKD <= 0 {
		demandScaleHKD = subscriptionPublicDemandTargetScaleHKD
	}
	publicDemandHKD := initialPublicOfferHKD * multiple
	return math.Log1p(publicDemandHKD) / math.Log1p(demandScaleHKD)
}

func subscriptionMultipleFromDemandTargetForCandidate(target float64, candidate CandidateSnapshot, config ModelConfig) float64 {
	floor := config.SubscriptionPredictionFloor
	ceiling := config.SubscriptionPredictionCeiling
	if floor <= 0 {
		floor = 1
	}
	if ceiling <= floor {
		ceiling = 5000
	}
	scale := subscriptionDemandTargetScale(config)
	minTarget := subscriptionPublicDemandTarget(candidate, floor, scale)
	maxTarget := subscriptionPublicDemandTarget(candidate, ceiling, scale)
	clippedTarget := quant.ClipFloat64(target, minTarget, maxTarget)
	publicDemandHKD := math.Expm1(clippedTarget * math.Log1p(scale))
	initialPublicOfferHKD := initialPublicOfferAmountForSubscriptionTarget(candidate)
	return clampSubscriptionMultiple(publicDemandHKD/initialPublicOfferHKD, config)
}

func initialPublicOfferAmountForSubscriptionTarget(candidate CandidateSnapshot) float64 {
	initialPublicOfferHKD := initialPublicOfferAmountHKD(candidate)
	if initialPublicOfferHKD > 0 {
		return initialPublicOfferHKD
	}
	return subscriptionDefaultInitialPublicOfferHKD
}

func subscriptionEquilibriumAdjustedMultiple(candidate CandidateSnapshot, rawMultiple float64, config ModelConfig) float64 {
	if rawMultiple <= 0 || !subscriptionModelUsesEquilibrium(config.SubscriptionModelVersion) {
		return rawMultiple
	}
	strength := config.SubscriptionEquilibriumStrength
	if strength <= 0 {
		return rawMultiple
	}
	if strength > 1 {
		strength = 1
	}
	minDamp := config.SubscriptionEquilibriumMinDamp
	if minDamp <= 0 {
		minDamp = subscriptionEquilibriumMinDamp
	}
	minDamp = quant.ClipFloat64(minDamp, 0, 1)
	targetEV := config.SubscriptionEquilibriumTargetEV
	if targetEV <= 0 {
		targetEV = subscriptionEquilibriumTargetEV
	}

	equilibriumCandidate := enrichIssuanceStructureFeatures(candidate)
	equilibriumCandidate.PublicSubscriptionMultiple = rawMultiple
	equilibriumCandidate.MarginSubscriptionMultiple = math.Max(equilibriumCandidate.MarginSubscriptionMultiple, 0)
	applicationAmount := subscriptionEquilibriumApplicationAmount(equilibriumCandidate)
	if applicationAmount <= 0 {
		return rawMultiple
	}

	demand := demandScore(equilibriumCandidate)
	quality := qualityScore(equilibriumCandidate)
	market := marketScore(equilibriumCandidate)
	valuation := valuationScore(equilibriumCandidate)
	returnScore, expectedReturnPct := expectedReturn(equilibriumCandidate, config, demand, quality, market, valuation)
	lossProbability := lossProbability(equilibriumCandidate, config, returnScore, expectedReturnPct)
	allocation := EstimateAllocation(allocationInputFromCandidateWithConfig(equilibriumCandidate, applicationAmount, config))

	grossEVPct := allocation.ExpectedAllocationRate * expectedReturnPct
	financingCostPct := estimatedFinancingCostPct(equilibriumCandidate, config)
	allocationCostPct := allocation.ExpectedAllocationRate * estimatedAllocationCostPct(equilibriumCandidate, config)
	fixedFeePct := fixedApplicationFeeHKD(config) / math.Max(applicationAmount, 1)
	tailCostPct := config.TailRiskPenalty * lossProbability * math.Max(0, -expectedReturnPct)
	netEVPct := grossEVPct - financingCostPct - allocationCostPct - fixedFeePct - tailCostPct

	utility := 1 / (1 + math.Exp(-(netEVPct-targetEV)/subscriptionEquilibriumSlopeEV))
	damp := minDamp + (1-minDamp)*utility
	damp = 1 - strength*(1-damp)
	baseline := defaultSubscriptionPublicMultiple(config)
	if rawMultiple <= baseline {
		return rawMultiple
	}
	adjusted := baseline + damp*(rawMultiple-baseline)
	return clampSubscriptionMultiple(adjusted, config)
}

func subscriptionModelUsesEquilibrium(version string) bool {
	switch version {
	case SubscriptionModelVersionS60, SubscriptionModelVersionS61:
		return true
	default:
		return false
	}
}

func subscriptionEquilibriumApplicationAmount(candidate CandidateSnapshot) float64 {
	lotAmount := boardLotAmount(candidate)
	if lotAmount <= 0 {
		return 0
	}
	target := 1_000_000.0
	if candidate.InitialPublicOfferHKD > 0 {
		target = math.Min(target, candidate.InitialPublicOfferHKD*0.02)
	}
	if candidate.TopHeadApplicationAmountHKD > 0 {
		target = math.Min(target, candidate.TopHeadApplicationAmountHKD)
	}
	return math.Max(lotAmount, target)
}

func predictSubscriptionMultiplesForSamples(samples []CalibrationSample, config ModelConfig) []float64 {
	predicted := make([]float64, len(samples))
	groups := make(map[int64][]int)
	order := make([]int64, 0)
	for i, sample := range samples {
		decisionMS := sample.DecisionMS
		if decisionMS == 0 {
			decisionMS = int64(i + 1)
		}
		if _, ok := groups[decisionMS]; !ok {
			order = append(order, decisionMS)
		}
		groups[decisionMS] = append(groups[decisionMS], i)
	}
	sort.Slice(order, func(i, j int) bool { return order[i] < order[j] })
	for _, decisionMS := range order {
		indexes := groups[decisionMS]
		candidates := make([]CandidateSnapshot, len(indexes))
		for i, index := range indexes {
			candidate := samples[index].Candidate
			candidate.Stage = StagePreSubscription
			candidate.PublicSubscriptionMultiple = 0
			candidate.MarginSubscriptionMultiple = 0
			candidates[i] = candidate
		}
		candidates = ApplySubscriptionMultipleForecasts(candidates, Params{Config: config})
		for i, index := range indexes {
			predicted[index] = candidates[i].PublicSubscriptionMultiple
		}
	}
	return predicted
}

func subscriptionTrainingWeightsForTarget(samples []CalibrationSample, options CalibrationOptions) []float64 {
	if strings.TrimSpace(options.SubscriptionTrainingWeighting) == SubscriptionWeightMAPEInverse {
		return subscriptionMAPETrainingWeights(samples, options)
	}
	return subscriptionTrainingWeights(samples, options)
}

func subscriptionMAPETrainingWeights(samples []CalibrationSample, options CalibrationOptions) []float64 {
	weights := make([]float64, len(samples))
	var maxDecisionMS int64
	for _, sample := range samples {
		if sample.DecisionMS > maxDecisionMS {
			maxDecisionMS = sample.DecisionMS
		}
	}
	halfLifeDays := options.SubscriptionRecentHalfLifeDays
	if halfLifeDays <= 0 {
		halfLifeDays = 180
	}
	halfLifeMS := halfLifeDays * millisecondsPerDay
	var sum float64
	for i, sample := range samples {
		actual := sample.Candidate.PublicSubscriptionMultiple
		if actual <= 0 || math.IsNaN(actual) || math.IsInf(actual, 0) {
			actual = 1
		}
		weight := 1 / math.Max(actual, 1)
		if options.SubscriptionRecentWeight > 0 && maxDecisionMS > 0 && sample.DecisionMS > 0 && halfLifeMS > 0 {
			age := float64(maxDecisionMS - sample.DecisionMS)
			if age < 0 {
				age = 0
			}
			weight *= 1 + options.SubscriptionRecentWeight*math.Exp(-age/halfLifeMS)
		}
		weights[i] = weight
		sum += weight
	}
	if sum <= 0 {
		for i := range weights {
			weights[i] = 1
		}
		return weights
	}
	scale := float64(len(weights)) / sum
	for i := range weights {
		weights[i] *= scale
	}
	return weights
}

func subscriptionTrainingWeights(samples []CalibrationSample, options CalibrationOptions) []float64 {
	weights := make([]float64, len(samples))
	var maxDecisionMS int64
	for _, sample := range samples {
		if sample.DecisionMS > maxDecisionMS {
			maxDecisionMS = sample.DecisionMS
		}
	}
	halfLifeDays := options.SubscriptionRecentHalfLifeDays
	if halfLifeDays <= 0 {
		halfLifeDays = 180
	}
	recentWeight := options.SubscriptionRecentWeight
	if recentWeight <= 0 {
		recentWeight = 2.75
	}
	halfLifeMS := halfLifeDays * millisecondsPerDay
	for i, sample := range samples {
		weight := 1.0
		if maxDecisionMS > 0 && sample.DecisionMS > 0 && halfLifeMS > 0 {
			age := float64(maxDecisionMS - sample.DecisionMS)
			if age < 0 {
				age = 0
			}
			weight += recentWeight * math.Exp(-age/halfLifeMS)
		}
		weights[i] = weight
	}
	return weights
}

func weightedRidgeSolve(features [][]float64, targets []float64, weights []float64, lambda float64) ([]float64, bool) {
	if len(features) == 0 || len(features) != len(targets) || len(features) != len(weights) {
		return nil, false
	}
	n := len(features[0])
	a := make([][]float64, n)
	for i := range a {
		a[i] = make([]float64, n+1)
	}
	for i, row := range features {
		weight := weights[i]
		if weight <= 0 || math.IsNaN(weight) || math.IsInf(weight, 0) {
			weight = 1
		}
		for r := 0; r < n; r++ {
			for c := 0; c < n; c++ {
				a[r][c] += weight * row[r] * row[c]
			}
			a[r][n] += weight * row[r] * targets[i]
		}
	}
	for i := 1; i < n; i++ {
		a[i][i] += lambda
	}
	return gaussianEliminate(a)
}

func clampSubscriptionMultiple(value float64, config ModelConfig) float64 {
	floor := config.SubscriptionPredictionFloor
	ceiling := config.SubscriptionPredictionCeiling
	if floor <= 0 {
		floor = 1
	}
	if ceiling <= floor {
		ceiling = 5000
	}
	return quant.ClipFloat64(value, floor, ceiling)
}

func defaultSubscriptionPublicMultiple(config ModelConfig) float64 {
	if config.SubscriptionDefaultMultiple > 0 {
		return config.SubscriptionDefaultMultiple
	}
	if config.FeatureDefaults != nil && config.FeatureDefaults[featureDefaultPublicSubscriptionMultiple] > 0 {
		return config.FeatureDefaults[featureDefaultPublicSubscriptionMultiple]
	}
	return defaultRidgeV1FeatureDefaults()[featureDefaultPublicSubscriptionMultiple]
}

func medianFloat64(values []float64, fallback float64) float64 {
	filtered := make([]float64, 0, len(values))
	for _, value := range values {
		if value > 0 && !math.IsNaN(value) && !math.IsInf(value, 0) {
			filtered = append(filtered, value)
		}
	}
	if len(filtered) == 0 {
		return fallback
	}
	sort.Float64s(filtered)
	mid := len(filtered) / 2
	if len(filtered)%2 == 1 {
		return filtered[mid]
	}
	return (filtered[mid-1] + filtered[mid]) / 2
}

func quantileFloat64(values []float64, q float64, fallback float64) float64 {
	filtered := make([]float64, 0, len(values))
	for _, value := range values {
		if value > 0 && !math.IsNaN(value) && !math.IsInf(value, 0) {
			filtered = append(filtered, value)
		}
	}
	if len(filtered) == 0 {
		return fallback
	}
	sort.Float64s(filtered)
	return quantileSorted(filtered, q)
}

func mae(pred, actual []float64) float64 {
	if len(pred) == 0 || len(pred) != len(actual) {
		return 0
	}
	var sum float64
	for i := range pred {
		sum += math.Abs(pred[i] - actual[i])
	}
	return sum / float64(len(pred))
}

func subscriptionMAPE(pred, actual []float64) float64 {
	if len(pred) == 0 || len(pred) != len(actual) {
		return 0
	}
	var sum float64
	var count int
	for i := range pred {
		if actual[i] <= 0 || math.IsNaN(actual[i]) || math.IsInf(actual[i], 0) {
			continue
		}
		sum += math.Abs(pred[i]-actual[i]) / actual[i]
		count++
	}
	if count == 0 {
		return 0
	}
	return sum / float64(count)
}

func subscriptionClippedMAPE(pred, actual []float64, cap float64) float64 {
	if len(pred) == 0 || len(pred) != len(actual) {
		return 0
	}
	if cap <= 0 {
		cap = 20
	}
	var sum float64
	var count int
	for i := range pred {
		if actual[i] <= 0 || math.IsNaN(actual[i]) || math.IsInf(actual[i], 0) {
			continue
		}
		value := math.Abs(pred[i]-actual[i]) / actual[i]
		sum += math.Min(value, cap)
		count++
	}
	if count == 0 {
		return 0
	}
	return sum / float64(count)
}

func subscriptionLogMAE(pred, actual []float64) float64 {
	if len(pred) == 0 || len(pred) != len(actual) {
		return 0
	}
	var sum float64
	for i := range pred {
		sum += math.Abs(math.Log1p(math.Max(pred[i], 0)) - math.Log1p(math.Max(actual[i], 0)))
	}
	return sum / float64(len(pred))
}

func subscriptionLogRMSE(pred, actual []float64) float64 {
	if len(pred) == 0 || len(pred) != len(actual) {
		return 0
	}
	var sum float64
	for i := range pred {
		diff := math.Log1p(math.Max(pred[i], 0)) - math.Log1p(math.Max(actual[i], 0))
		sum += diff * diff
	}
	return math.Sqrt(sum / float64(len(pred)))
}

func subscriptionFoldMAE(pred, actual []float64) float64 {
	if len(pred) == 0 || len(pred) != len(actual) {
		return 0
	}
	var sum float64
	for i := range pred {
		logDiff := math.Abs(math.Log1p(math.Max(pred[i], 0)) - math.Log1p(math.Max(actual[i], 0)))
		sum += math.Expm1(logDiff)
	}
	return sum / float64(len(pred))
}
