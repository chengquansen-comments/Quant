package hkipo

import (
	"errors"
	"math"
	"sort"

	"quantsaas/internal/quant"
)

type CalibrationSample struct {
	DecisionMS      int64             `json:"decision_ms,omitempty"`
	Candidate       CandidateSnapshot `json:"candidate"`
	Day1ReturnPct   float64           `json:"day1_return_pct"`
	Week1ReturnPct  float64           `json:"week1_return_pct,omitempty"`
	AllocationRate  float64           `json:"allocation_rate,omitempty"`
	ApplicationCost float64           `json:"application_cost,omitempty"`
}

type CalibrationOptions struct {
	RidgeLambda                      float64 `json:"ridge_lambda,omitempty"`
	TestRatio                        float64 `json:"test_ratio,omitempty"`
	SubscriptionTargetKind           string  `json:"subscription_target_kind,omitempty"`
	SubscriptionRecentWeight         float64 `json:"subscription_recent_weight,omitempty"`
	SubscriptionRecentHalfLifeDays   float64 `json:"subscription_recent_half_life_days,omitempty"`
	SubscriptionPredictionShrinkage  float64 `json:"subscription_prediction_shrinkage,omitempty"`
	SubscriptionBaselineQuantile     float64 `json:"subscription_baseline_quantile,omitempty"`
	SubscriptionDemandTargetScaleHKD float64 `json:"subscription_demand_target_scale_hkd,omitempty"`
	SubscriptionTrainingWeighting    string  `json:"subscription_training_weighting,omitempty"`
	SubscriptionEquilibriumStrength  float64 `json:"subscription_equilibrium_strength,omitempty"`
	SubscriptionEquilibriumMinDamp   float64 `json:"subscription_equilibrium_min_damp,omitempty"`
	SubscriptionEquilibriumTargetEV  float64 `json:"subscription_equilibrium_target_ev,omitempty"`
}

type CalibrationReport struct {
	ModelKind                         string  `json:"model_kind,omitempty"`
	SampleCount                       int     `json:"sample_count"`
	TrainCount                        int     `json:"train_count"`
	TestCount                         int     `json:"test_count"`
	FeatureCount                      int     `json:"feature_count,omitempty"`
	TrainRMSE                         float64 `json:"train_rmse"`
	TestRMSE                          float64 `json:"test_rmse"`
	RawTrainRMSE                      float64 `json:"raw_train_rmse,omitempty"`
	RawTestRMSE                       float64 `json:"raw_test_rmse,omitempty"`
	TrainDirectionRate                float64 `json:"train_direction_rate"`
	TestDirectionRate                 float64 `json:"test_direction_rate"`
	BreakAUC                          float64 `json:"break_auc"`
	BreakBrier                        float64 `json:"break_brier"`
	BaselineRMSE                      float64 `json:"baseline_rmse"`
	BaselineDirection                 float64 `json:"baseline_direction_rate"`
	ReturnCalibrationIntercept        float64 `json:"return_calibration_intercept,omitempty"`
	ReturnCalibrationSlope            float64 `json:"return_calibration_slope,omitempty"`
	ReturnResidualP05                 float64 `json:"return_residual_p05,omitempty"`
	ReturnResidualP50                 float64 `json:"return_residual_p50,omitempty"`
	ReturnResidualP95                 float64 `json:"return_residual_p95,omitempty"`
	AllocationRMSE                    float64 `json:"allocation_rmse,omitempty"`
	AllocationMAE                     float64 `json:"allocation_mae,omitempty"`
	AllocationClippedMAPE20           float64 `json:"allocation_clipped_mape_20,omitempty"`
	AllocationAmountWeightedAbs       float64 `json:"allocation_amount_weighted_abs_error,omitempty"`
	AllocationExposureErrorHKD        float64 `json:"allocation_profit_exposure_error_hkd,omitempty"`
	AllocationWorstDecileError        float64 `json:"allocation_worst_decile_error_hkd,omitempty"`
	AllocationBaselineRMSE            float64 `json:"allocation_baseline_rmse,omitempty"`
	AllocationVsRuleImprovePct        float64 `json:"allocation_vs_rule_improvement_pct,omitempty"`
	AllocationCalibratedCount         int     `json:"allocation_calibrated_count,omitempty"`
	AllocationRuleFallbackCount       int     `json:"allocation_rule_fallback_count,omitempty"`
	AllocationProductionModel         string  `json:"allocation_production_model,omitempty"`
	AllocationEvaluatedRows           int     `json:"allocation_evaluated_rows,omitempty"`
	SubscriptionRMSE                  float64 `json:"subscription_rmse,omitempty"`
	SubscriptionMAE                   float64 `json:"subscription_mae,omitempty"`
	SubscriptionMAPE                  float64 `json:"subscription_mape,omitempty"`
	SubscriptionClippedMAPE20         float64 `json:"subscription_clipped_mape_20,omitempty"`
	SubscriptionLogMAE                float64 `json:"subscription_log_mae,omitempty"`
	SubscriptionLogRMSE               float64 `json:"subscription_log_rmse,omitempty"`
	SubscriptionFoldMAE               float64 `json:"subscription_fold_mae,omitempty"`
	SubscriptionBaselineMAE           float64 `json:"subscription_baseline_mae,omitempty"`
	SubscriptionBaselineMAPE          float64 `json:"subscription_baseline_mape,omitempty"`
	SubscriptionBaselineClippedMAPE20 float64 `json:"subscription_baseline_clipped_mape_20,omitempty"`
	SubscriptionBaselineLogMAE        float64 `json:"subscription_baseline_log_mae,omitempty"`
	SubscriptionMedianMultiple        float64 `json:"subscription_median_multiple,omitempty"`
	SubscriptionBaselineMultiple      float64 `json:"subscription_baseline_multiple,omitempty"`
	SubscriptionEvaluatedRows         int     `json:"subscription_evaluated_rows,omitempty"`
	SubscriptionTargetKind            string  `json:"subscription_target_kind,omitempty"`
	SubscriptionBaselineQuantile      float64 `json:"subscription_baseline_quantile,omitempty"`
	SubscriptionDemandTargetScaleHKD  float64 `json:"subscription_demand_target_scale_hkd,omitempty"`
	SubscriptionTrainingWeighting     string  `json:"subscription_training_weighting,omitempty"`
	SubscriptionRecentWeight          float64 `json:"subscription_recent_weight,omitempty"`
	SubscriptionRecentHalfLifeDays    float64 `json:"subscription_recent_half_life_days,omitempty"`
	SubscriptionPredictionShrinkage   float64 `json:"subscription_prediction_shrinkage,omitempty"`
	SubscriptionEquilibriumStrength   float64 `json:"subscription_equilibrium_strength,omitempty"`
	SubscriptionEquilibriumMinDamp    float64 `json:"subscription_equilibrium_min_damp,omitempty"`
	SubscriptionEquilibriumTargetEV   float64 `json:"subscription_equilibrium_target_ev,omitempty"`
}

type CalibrationResult struct {
	Params CalibrationParamPack `json:"param_pack"`
	Report CalibrationReport    `json:"report"`
}

type CalibrationParamPack struct {
	Config ModelConfig `json:"config"`
}

var ridgeV1ReturnFeatureNames = []string{
	"intercept",
	"public_subscription_log",
	"recent_ipo_avg_return",
	"recent_ipo_win_rate",
	"recent_ipo_break_rate",
	"recent_ipo_momentum",
	"recent_ipo_return_volatility",
	"recent_ipo_count_30d",
	"sponsor_score",
	"underwriter_score",
	"market_cap_log",
	"offer_to_market_cap",
	"hsi_20d_log_return",
	"hstech_20d_log_return",
	"sector_20d_log_return",
	"market_volatility_21d",
	"days_locked",
	"public_offer_pct",
	"sponsor_history_avg_day1_return",
	"sponsor_history_alpha",
	"sponsor_history_win_rate",
	"sponsor_history_break_rate",
	"sponsor_history_sample_count",
	"sponsor_history_decayed_count",
	"sponsor_history_recent_count",
	"sponsor_history_confidence",
	"sponsor_syndicate_top_score",
	"sponsor_syndicate_avg_score",
	"sponsor_syndicate_count",
	"demand_score",
	"quality_score",
	"market_score",
	"valuation_score",
	"public_subscription_log_sq",
	"margin_subscription_log",
	"hot_demand_x_recent_ipo_return",
	"recent_ipo_risk_adjusted_return",
	"same_batch_ipo_count",
	"same_batch_total_offer_size_log",
	"same_batch_offer_size_share",
	"same_batch_public_subscription_rank_pct",
	"same_batch_public_subscription_relative",
	"same_batch_hot_ipo_count",
	"same_batch_public_demand_log",
	"same_batch_total_public_demand_log",
	"estimated_final_public_offer_pct",
	"estimated_final_public_offer_hkd_log",
	"top_head_application_hkd_log",
	"top_head_to_offer_size_pct",
	"cornerstone_x_public_final_pct",
	"old_share_x_public_final_pct",
	"float_pressure",
	"scarcity_adjusted_float",
	"old_share_pressure",
	"quality_x_demand",
	"a_share_listed",
	"h_a_premium_pct",
}

var ridgeV1LossFeatureNames = []string{
	"intercept",
	"expected_return_pct",
	"recent_ipo_break_rate",
	"recent_ipo_return_volatility",
	"public_subscription_log",
}

const (
	featureDefaultMarginSubscriptionMultiple        = "margin_subscription_multiple"
	featureDefaultPublicSubscriptionMultiple        = "public_subscription_multiple"
	featureDefaultInternationalSubscriptionMultiple = "international_subscription_multiple"
	featureDefaultOneLotSuccessRate                 = "one_lot_success_rate"
)

func Calibrate(samples []CalibrationSample, options CalibrationOptions) (CalibrationResult, error) {
	if len(samples) < 20 {
		return CalibrationResult{}, errors.New("at least 20 calibration samples are required")
	}
	if options.RidgeLambda <= 0 {
		options.RidgeLambda = 0.35
	}
	if options.TestRatio <= 0 || options.TestRatio >= 0.5 {
		options.TestRatio = 0.25
	}

	filtered := make([]CalibrationSample, 0, len(samples))
	for _, sample := range samples {
		if sample.Candidate.OfferPriceHKD > 0 && sample.Candidate.BoardLotSize > 0 {
			filtered = append(filtered, sample)
		}
	}
	if len(filtered) < 20 {
		return CalibrationResult{}, errors.New("not enough valid calibration samples")
	}
	filtered = EnrichCalibrationSamplesByDecision(filtered)

	features := make([][]float64, 0, len(filtered))
	targets := make([]float64, 0, len(filtered))
	baseline := make([]float64, 0, len(filtered))
	defaultConfig := DefaultParams().Config
	for _, sample := range filtered {
		features = append(features, ridgeV1ReturnFeatures(sample.Candidate))
		targets = append(targets, quant.ClipFloat64(sample.Day1ReturnPct, -1.5, 2.5))
		baseline = append(baseline, scoreCandidate(sample.Candidate, 1_000_000, defaultConfig).ExpectedReturnPct)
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

	coef, ok := ridgeSolve(features[:trainCount], targets[:trainCount], options.RidgeLambda)
	if !ok {
		return CalibrationResult{}, errors.New("calibration matrix is singular")
	}

	config := defaultConfig
	config.ModelKind = ModelKindMarketRegimeAlphaReturn
	config.ApplicationPolicy = ApplicationPolicyEVFilter
	config.MinExpectedNetPct = Model20MinExpectedNetPct
	config.MaxLossProbability = Model20MaxLossProbability
	config.DefaultDaysLocked = 1
	config.ReturnModelVersion = ReturnModelVersionModel20
	config.ReturnEnabledModules = []string{"market_regime_prior_v2_production", "ridge_residual_alpha"}
	config.ReturnDisabledModules = []string{"alpha_overlay", "batch_rank", "break_tail"}
	config.ReturnFallbackChain = []string{"market_regime_alpha_production", "market_regime_prior_v2", "ridge_v1_affine_calibrated", "heuristic_rule_baseline"}
	config.ReturnAlphaWeight = 0.50
	config.ReturnAlphaClip = 0.20
	config.ReturnScalePct = quant.ClipFloat64(maxAbs(targets)*1.15, 0.08, 1.20)
	if config.ReturnScalePct <= 0 {
		config.ReturnScalePct = defaultConfig.ReturnScalePct
	}
	config.ReturnFeatureNames = copyStrings(ridgeV1ReturnFeatureNames)
	config.ReturnCoefficients = copyFloats(coef)
	config.FeatureDefaults = ridgeV1FeatureDefaults(filtered)

	rawTrainPred := predictLinear(features[:trainCount], coef)
	rawTestPred := predictLinear(features[trainCount:], coef)
	rawAllPred := predictLinear(features, coef)
	returnCalibrationIntercept, returnCalibrationSlope := fitAffineCalibration(rawTrainPred, targets[:trainCount])
	trainPred := applyAffineCalibration(rawTrainPred, returnCalibrationIntercept, returnCalibrationSlope)
	testPred := applyAffineCalibration(rawTestPred, returnCalibrationIntercept, returnCalibrationSlope)
	allPred := applyAffineCalibration(rawAllPred, returnCalibrationIntercept, returnCalibrationSlope)
	residualP05, residualP50, residualP95 := residualQuantiles(trainPred, targets[:trainCount])
	config.ReturnCalibrationIntercept = returnCalibrationIntercept
	config.ReturnCalibrationSlope = returnCalibrationSlope
	config.ReturnResidualP05 = residualP05
	config.ReturnResidualP50 = residualP50
	config.ReturnResidualP95 = residualP95
	lossFeatures := make([][]float64, 0, len(filtered))
	for i, sample := range filtered {
		lossFeatures = append(lossFeatures, ridgeV1LossFeatures(sample.Candidate, allPred[i]))
	}
	lossCoef, lossOK := fitLogisticLoss(lossFeatures[:trainCount], targets[:trainCount], options.RidgeLambda)
	lossProb := make([]float64, len(lossFeatures))
	if lossOK {
		config.LossFeatureNames = copyStrings(ridgeV1LossFeatureNames)
		config.LossCoefficients = copyFloats(lossCoef)
		for i, row := range lossFeatures {
			lossProb[i] = logistic(dot(lossCoef, row))
		}
	} else {
		for i, pred := range allPred {
			lossProb[i] = logistic(-pred)
		}
	}

	report := CalibrationReport{
		ModelKind:                  ModelKindMarketRegimeAlphaReturn,
		SampleCount:                len(filtered),
		TrainCount:                 trainCount,
		TestCount:                  testCount,
		FeatureCount:               len(ridgeV1ReturnFeatureNames),
		TrainRMSE:                  rmse(trainPred, targets[:trainCount]),
		TestRMSE:                   rmse(testPred, targets[trainCount:]),
		RawTrainRMSE:               rmse(rawTrainPred, targets[:trainCount]),
		RawTestRMSE:                rmse(rawTestPred, targets[trainCount:]),
		TrainDirectionRate:         directionRate(trainPred, targets[:trainCount]),
		TestDirectionRate:          directionRate(testPred, targets[trainCount:]),
		BreakAUC:                   aucBreakProbability(lossProb, targets),
		BreakBrier:                 brierBreakProbability(lossProb, targets),
		BaselineRMSE:               rmse(baseline, targets),
		BaselineDirection:          directionRate(baseline, targets),
		ReturnCalibrationIntercept: returnCalibrationIntercept,
		ReturnCalibrationSlope:     returnCalibrationSlope,
		ReturnResidualP05:          residualP05,
		ReturnResidualP50:          residualP50,
		ReturnResidualP95:          residualP95,
	}

	return CalibrationResult{
		Params: CalibrationParamPack{Config: clampConfig(config)},
		Report: report,
	}, nil
}

func EvaluateCalibrationReport(samples []CalibrationSample, params Params, options CalibrationOptions) (CalibrationReport, error) {
	if len(samples) < 20 {
		return CalibrationReport{}, errors.New("at least 20 calibration samples are required")
	}
	if options.TestRatio <= 0 || options.TestRatio >= 0.5 {
		options.TestRatio = 0.25
	}

	filtered := make([]CalibrationSample, 0, len(samples))
	for _, sample := range samples {
		if sample.Candidate.OfferPriceHKD > 0 && sample.Candidate.BoardLotSize > 0 {
			filtered = append(filtered, sample)
		}
	}
	if len(filtered) < 20 {
		return CalibrationReport{}, errors.New("not enough valid calibration samples")
	}
	filtered = EnrichCalibrationSamplesByDecision(filtered)

	testCount := int(math.Round(float64(len(filtered)) * options.TestRatio))
	if testCount < 10 && len(filtered) >= 40 {
		testCount = 10
	}
	if testCount >= len(filtered) {
		testCount = len(filtered) / 4
	}
	trainCount := len(filtered) - testCount
	if trainCount < 10 {
		return CalibrationReport{}, errors.New("not enough training samples after split")
	}

	config := clampConfig(params.Config)
	defaultConfig := DefaultParams().Config
	targets := make([]float64, 0, len(filtered))
	baseline := make([]float64, 0, len(filtered))
	predictions := make([]float64, 0, len(filtered))
	rawPredictions := make([]float64, 0, len(filtered))
	lossProbabilities := make([]float64, 0, len(filtered))
	for _, sample := range filtered {
		targets = append(targets, quant.ClipFloat64(sample.Day1ReturnPct, -1.5, 2.5))
		baseline = append(baseline, scoreCandidate(sample.Candidate, 1_000_000, defaultConfig).ExpectedReturnPct)

		prediction := PredictReturnFromCandidateFeatures(sample.Candidate, Params{Config: config})
		predictions = append(predictions, prediction.ExpectedReturnPct)
		rawPredictions = append(rawPredictions, rawReturnPredictionForReport(sample.Candidate, config, prediction.ExpectedReturnPct))
		lossProbabilities = append(lossProbabilities, prediction.LossProbability)
	}

	residualP05 := config.ReturnResidualP05
	residualP50 := config.ReturnResidualP50
	residualP95 := config.ReturnResidualP95
	if residualP05 == 0 && residualP50 == 0 && residualP95 == 0 {
		residualP05, residualP50, residualP95 = residualQuantiles(predictions[:trainCount], targets[:trainCount])
	}

	return CalibrationReport{
		ModelKind:                  config.ModelKind,
		SampleCount:                len(filtered),
		TrainCount:                 trainCount,
		TestCount:                  testCount,
		FeatureCount:               calibrationReportFeatureCount(config),
		TrainRMSE:                  rmse(predictions[:trainCount], targets[:trainCount]),
		TestRMSE:                   rmse(predictions[trainCount:], targets[trainCount:]),
		RawTrainRMSE:               rmse(rawPredictions[:trainCount], targets[:trainCount]),
		RawTestRMSE:                rmse(rawPredictions[trainCount:], targets[trainCount:]),
		TrainDirectionRate:         directionRate(predictions[:trainCount], targets[:trainCount]),
		TestDirectionRate:          directionRate(predictions[trainCount:], targets[trainCount:]),
		BreakAUC:                   aucBreakProbability(lossProbabilities, targets),
		BreakBrier:                 brierBreakProbability(lossProbabilities, targets),
		BaselineRMSE:               rmse(baseline, targets),
		BaselineDirection:          directionRate(baseline, targets),
		ReturnCalibrationIntercept: config.ReturnCalibrationIntercept,
		ReturnCalibrationSlope:     config.ReturnCalibrationSlope,
		ReturnResidualP05:          residualP05,
		ReturnResidualP50:          residualP50,
		ReturnResidualP95:          residualP95,
	}, nil
}

func calibrationReportFeatureCount(config ModelConfig) int {
	if len(config.ReturnFeatureNames) > 0 {
		return len(config.ReturnFeatureNames)
	}
	return len(returnPredictionFeatureNames(config))
}

func rawReturnPredictionForReport(candidate CandidateSnapshot, config ModelConfig, fallback float64) float64 {
	if (config.ModelKind == ModelKindRidgeV1 || config.ModelKind == ModelKindMarketRegimeAlphaReturn) &&
		len(config.ReturnCoefficients) > 0 &&
		len(config.ReturnFeatureNames) == len(config.ReturnCoefficients) {
		return dot(config.ReturnCoefficients, ridgeV1ReturnFeaturesForNames(candidate, config.ReturnFeatureNames))
	}
	return fallback
}

func ridgeV1FeatureDefaults(samples []CalibrationSample) map[string]float64 {
	defaults := defaultRidgeV1FeatureDefaults()
	defaults[featureDefaultPublicSubscriptionMultiple] = medianPositiveCandidateValue(samples, func(candidate CandidateSnapshot) float64 {
		return candidate.PublicSubscriptionMultiple
	}, defaults[featureDefaultPublicSubscriptionMultiple])
	defaults[featureDefaultMarginSubscriptionMultiple] = medianPositiveCandidateValue(samples, func(candidate CandidateSnapshot) float64 {
		return candidate.MarginSubscriptionMultiple
	}, defaults[featureDefaultPublicSubscriptionMultiple])
	defaults[featureDefaultInternationalSubscriptionMultiple] = medianPositiveCandidateValue(samples, func(candidate CandidateSnapshot) float64 {
		return candidate.InternationalSubscriptionMultiple
	}, defaults[featureDefaultInternationalSubscriptionMultiple])
	return defaults
}

func medianPositiveCandidateValue(samples []CalibrationSample, value func(CandidateSnapshot) float64, fallback float64) float64 {
	values := make([]float64, 0, len(samples))
	for _, sample := range samples {
		v := value(sample.Candidate)
		if v > 0 && !math.IsNaN(v) && !math.IsInf(v, 0) {
			values = append(values, v)
		}
	}
	if len(values) == 0 {
		return fallback
	}
	sort.Float64s(values)
	mid := len(values) / 2
	if len(values)%2 == 1 {
		return values[mid]
	}
	return (values[mid-1] + values[mid]) / 2
}

func calibrationFeatures(candidate CandidateSnapshot) []float64 {
	return ridgeV1ReturnFeatures(candidate)
}

func RidgeV1ReturnFeatureNames() []string {
	return copyStrings(ridgeV1ReturnFeatureNames)
}

func RidgeV1ReturnFeatureVector(candidate CandidateSnapshot, params Params, names []string) []float64 {
	config := clampConfig(params.Config)
	candidate = applyModelFeatureDefaults(candidate, config)
	if len(names) == 0 {
		names = ridgeV1ReturnFeatureNames
	}
	return ridgeV1ReturnFeaturesForNames(candidate, names)
}

func ridgeV1ReturnFeatures(candidate CandidateSnapshot) []float64 {
	return ridgeV1ReturnFeaturesForNames(candidate, ridgeV1ReturnFeatureNames)
}

func ridgeV1ReturnFeaturesForNames(candidate CandidateSnapshot, names []string) []float64 {
	features := make([]float64, len(names))
	for i, name := range names {
		features[i] = ridgeV1ReturnFeatureByName(candidate, name)
	}
	return features
}

func ridgeV1ReturnFeatureByName(candidate CandidateSnapshot, name string) float64 {
	marketCap := 0.0
	if candidate.MarketCapHKD > 0 {
		marketCap = math.Log1p(candidate.MarketCapHKD/1_000_000_000) / math.Log1p(80)
	}
	offerRatio := candidate.OfferToMarketCapPct
	if offerRatio <= 0 && candidate.OfferSizeHKD > 0 && candidate.MarketCapHKD > 0 {
		offerRatio = candidate.OfferSizeHKD / candidate.MarketCapHKD
	}
	publicLog := scaledMultiple(candidate.PublicSubscriptionMultiple, 250)
	recentReturn := quant.ClipFloat64(candidate.RecentIPOAvgReturn/0.50, -2, 2)
	switch name {
	case "intercept":
		return 1
	case "public_subscription_log":
		return publicLog
	case "recent_ipo_avg_return":
		return recentReturn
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
	case "sponsor_score":
		return quant.ClipFloat64(candidate.SponsorScore*2-1, -1, 1)
	case "underwriter_score":
		return quant.ClipFloat64(candidate.UnderwriterScore*2-1, -1, 1)
	case "market_cap_log":
		return quant.ClipFloat64(marketCap, 0, 1.5)
	case "offer_to_market_cap":
		return quant.ClipFloat64(offerRatio/0.40, 0, 2)
	case "hsi_20d_log_return":
		return quant.ClipFloat64(candidate.HSI20DLogReturn/0.15, -2, 2)
	case "hstech_20d_log_return":
		return quant.ClipFloat64(candidate.HSTECH20DLogReturn/0.20, -2, 2)
	case "sector_20d_log_return":
		return quant.ClipFloat64(candidate.Sector20DLogReturn/0.20, -2, 2)
	case "market_volatility_21d":
		return quant.ClipFloat64(candidate.MarketVolatility21D/0.05, 0, 2)
	case "days_locked":
		return quant.ClipFloat64((float64(candidate.DaysLocked)-7)/14, -1, 2)
	case "public_offer_pct":
		return quant.ClipFloat64(candidate.PublicOfferPct/0.50, 0, 2)
	case "sponsor_history_avg_day1_return":
		return quant.ClipFloat64(candidate.SponsorHistoryAvgDay1Return/0.50, -2, 2)
	case "sponsor_history_alpha":
		return quant.ClipFloat64(candidate.SponsorHistoryAlpha/0.50, -2, 2)
	case "sponsor_history_win_rate":
		return quant.ClipFloat64(candidate.SponsorHistoryWinRate*2-1, -1, 1)
	case "sponsor_history_break_rate":
		return quant.ClipFloat64(candidate.SponsorHistoryBreakRate, 0, 1)
	case "sponsor_history_sample_count":
		return quant.ClipFloat64(math.Log1p(candidate.SponsorHistorySampleCount)/math.Log1p(20), 0, 1.5)
	case "sponsor_history_decayed_count":
		return quant.ClipFloat64(math.Log1p(candidate.SponsorHistoryDecayedCount)/math.Log1p(20), 0, 1.5)
	case "sponsor_history_recent_count":
		return quant.ClipFloat64(math.Log1p(candidate.SponsorHistoryRecentCount)/math.Log1p(20), 0, 1.5)
	case "sponsor_history_confidence":
		return quant.ClipFloat64(candidate.SponsorHistoryConfidence, 0, 1)
	case "sponsor_syndicate_top_score":
		return quant.ClipFloat64(candidate.SponsorSyndicateTopScore*2-1, -1, 1)
	case "sponsor_syndicate_avg_score":
		return quant.ClipFloat64(candidate.SponsorSyndicateAvgScore*2-1, -1, 1)
	case "sponsor_syndicate_count":
		return quant.ClipFloat64((candidate.SponsorSyndicateCount-1)/4, 0, 2)
	case "demand_score":
		return demandScore(candidate)
	case "quality_score":
		return qualityScore(candidate)
	case "market_score":
		return marketScore(candidate)
	case "valuation_score":
		return valuationScore(candidate)
	case "public_subscription_log_sq":
		return quant.ClipFloat64(publicLog*publicLog, 0, 2.25)
	case "margin_subscription_log":
		return scaledMultiple(candidate.MarginSubscriptionMultiple, 250)
	case "hot_demand_x_recent_ipo_return":
		return quant.ClipFloat64(publicLog*recentReturn, -3, 3)
	case "recent_ipo_risk_adjusted_return":
		vol := math.Max(candidate.RecentIPOReturnVolatility, 0.05)
		return quant.ClipFloat64(candidate.RecentIPOAvgReturn/vol, -3, 3)
	case "same_batch_ipo_count":
		return quant.ClipFloat64((candidate.SameBatchIPOCount-1)/5, 0, 2)
	case "same_batch_total_offer_size_log":
		return scaledHKD(candidate.SameBatchTotalOfferSizeHKD, 5_000_000_000)
	case "same_batch_offer_size_share":
		return quant.ClipFloat64(candidate.SameBatchOfferSizeShare, 0, 1)
	case "same_batch_public_subscription_rank_pct":
		return quant.ClipFloat64(candidate.SameBatchPublicSubscriptionRankPct*2-1, -1, 1)
	case "same_batch_public_subscription_relative":
		return quant.ClipFloat64(candidate.SameBatchPublicSubscriptionRelative, 0, 2)
	case "same_batch_hot_ipo_count":
		return quant.ClipFloat64(candidate.SameBatchHotIPOCount/5, 0, 2)
	case "same_batch_public_demand_log":
		return scaledHKD(candidate.SameBatchPublicDemandHKD, 10_000_000_000)
	case "same_batch_total_public_demand_log":
		return scaledHKD(candidate.SameBatchTotalPublicDemandHKD, 30_000_000_000)
	case "estimated_final_public_offer_pct":
		return quant.ClipFloat64(candidate.EstimatedFinalPublicOfferPct/0.50, 0, 2)
	case "estimated_final_public_offer_hkd_log":
		return scaledHKD(candidate.EstimatedFinalPublicOfferHKD, 2_000_000_000)
	case "top_head_application_hkd_log":
		return scaledHKD(candidate.TopHeadApplicationAmountHKD, 1_000_000_000)
	case "top_head_to_offer_size_pct":
		return quant.ClipFloat64(candidate.TopHeadToOfferSizePct/0.50, 0, 2)
	case "cornerstone_x_public_final_pct":
		return quant.ClipFloat64(candidate.CornerstonePct*candidate.EstimatedFinalPublicOfferPct/0.20, 0, 2)
	case "old_share_x_public_final_pct":
		return quant.ClipFloat64(candidate.OldSharePct*candidate.EstimatedFinalPublicOfferPct/0.20, 0, 2)
	case "float_pressure":
		if offerRatio <= 0 || candidate.EstimatedFinalPublicOfferPct <= 0 {
			return 0
		}
		return quant.ClipFloat64(offerRatio*candidate.EstimatedFinalPublicOfferPct/0.20, 0, 2)
	case "scarcity_adjusted_float":
		if offerRatio <= 0 || candidate.EstimatedFinalPublicOfferPct <= 0 || candidate.PublicSubscriptionMultiple <= 0 {
			return 0
		}
		adjusted := offerRatio * candidate.EstimatedFinalPublicOfferPct / math.Log1p(candidate.PublicSubscriptionMultiple)
		return quant.ClipFloat64(adjusted/0.05, 0, 2)
	case "old_share_pressure":
		if offerRatio <= 0 || candidate.OldSharePct <= 0 {
			return 0
		}
		return quant.ClipFloat64(candidate.OldSharePct*offerRatio/0.10, 0, 2)
	case "quality_x_demand":
		return quant.ClipFloat64(qualityScore(candidate)*publicLog, -3, 3)
	case "a_share_listed":
		if candidate.AShareListed {
			return 1
		}
		return 0
	case "h_a_premium_pct":
		return quant.ClipFloat64(candidate.HAPremiumPct/0.50, -2, 3)
	default:
		return 0
	}
}

func ridgeV1LossFeatures(candidate CandidateSnapshot, expectedReturnPct float64) []float64 {
	return ridgeV1LossFeaturesForNames(candidate, expectedReturnPct, ridgeV1LossFeatureNames)
}

func ridgeV1LossFeaturesForNames(candidate CandidateSnapshot, expectedReturnPct float64, names []string) []float64 {
	features := make([]float64, len(names))
	for i, name := range names {
		switch name {
		case "intercept":
			features[i] = 1
		case "expected_return_pct":
			features[i] = quant.ClipFloat64(expectedReturnPct/0.50, -3, 3)
		case "recent_ipo_break_rate":
			features[i] = quant.ClipFloat64(candidate.RecentIPOBreakRate, 0, 1)
		case "recent_ipo_return_volatility":
			features[i] = quant.ClipFloat64(candidate.RecentIPOReturnVolatility/0.75, 0, 2)
		case "public_subscription_log":
			features[i] = scaledMultiple(candidate.PublicSubscriptionMultiple, 250)
		default:
			features[i] = 0
		}
	}
	return features
}

func ridgeSolve(x [][]float64, y []float64, lambda float64) ([]float64, bool) {
	n := len(x[0])
	a := make([][]float64, n)
	for i := range a {
		a[i] = make([]float64, n+1)
	}
	for i := range x {
		for r := 0; r < n; r++ {
			for c := 0; c < n; c++ {
				a[r][c] += x[i][r] * x[i][c]
			}
			a[r][n] += x[i][r] * y[i]
		}
	}
	for i := 1; i < n; i++ {
		a[i][i] += lambda
	}
	return gaussianEliminate(a)
}

func gaussianEliminate(a [][]float64) ([]float64, bool) {
	n := len(a)
	for col := 0; col < n; col++ {
		pivot := col
		for row := col + 1; row < n; row++ {
			if math.Abs(a[row][col]) > math.Abs(a[pivot][col]) {
				pivot = row
			}
		}
		if math.Abs(a[pivot][col]) < 1e-12 {
			return nil, false
		}
		a[col], a[pivot] = a[pivot], a[col]
		divisor := a[col][col]
		for c := col; c <= n; c++ {
			a[col][c] /= divisor
		}
		for row := 0; row < n; row++ {
			if row == col {
				continue
			}
			factor := a[row][col]
			for c := col; c <= n; c++ {
				a[row][c] -= factor * a[col][c]
			}
		}
	}
	out := make([]float64, n)
	for i := range out {
		out[i] = a[i][n]
	}
	return out, true
}

func predictLinear(features [][]float64, coef []float64) []float64 {
	out := make([]float64, len(features))
	for i, row := range features {
		for j, v := range row {
			out[i] += v * coef[j]
		}
	}
	return out
}

func fitAffineCalibration(pred, actual []float64) (float64, float64) {
	if len(pred) == 0 || len(pred) != len(actual) {
		return 0, 1
	}
	var meanPred, meanActual float64
	for i := range pred {
		meanPred += pred[i]
		meanActual += actual[i]
	}
	meanPred /= float64(len(pred))
	meanActual /= float64(len(actual))
	var variance, covariance float64
	for i := range pred {
		dp := pred[i] - meanPred
		variance += dp * dp
		covariance += dp * (actual[i] - meanActual)
	}
	if variance <= 1e-12 {
		return quant.ClipFloat64(meanActual, -0.80, 0.80), 1
	}
	slope := quant.ClipFloat64(covariance/variance, 0.20, 1.20)
	intercept := quant.ClipFloat64(meanActual-slope*meanPred, -0.80, 0.80)
	return intercept, slope
}

func applyAffineCalibration(pred []float64, intercept, slope float64) []float64 {
	out := make([]float64, len(pred))
	for i, value := range pred {
		out[i] = quant.ClipFloat64(intercept+slope*value, -1.5, 2.5)
	}
	return out
}

func residualQuantiles(pred, actual []float64) (float64, float64, float64) {
	if len(pred) == 0 || len(pred) != len(actual) {
		return -0.18, 0, 0.25
	}
	residuals := make([]float64, len(pred))
	for i := range pred {
		residuals[i] = actual[i] - pred[i]
	}
	sort.Float64s(residuals)
	return quantileSorted(residuals, 0.05), quantileSorted(residuals, 0.50), quantileSorted(residuals, 0.95)
}

func quantileSorted(values []float64, q float64) float64 {
	if len(values) == 0 {
		return 0
	}
	if len(values) == 1 {
		return values[0]
	}
	q = quant.ClipFloat64(q, 0, 1)
	pos := q * float64(len(values)-1)
	lo := int(math.Floor(pos))
	hi := int(math.Ceil(pos))
	if lo == hi {
		return values[lo]
	}
	weight := pos - float64(lo)
	return values[lo]*(1-weight) + values[hi]*weight
}

func fitLogisticLoss(features [][]float64, targets []float64, lambda float64) ([]float64, bool) {
	if len(features) != len(targets) || len(features) == 0 {
		return nil, false
	}
	coef := make([]float64, len(features[0]))
	lr := 0.12
	for iter := 0; iter < 900; iter++ {
		grad := make([]float64, len(coef))
		for i, row := range features {
			y := 0.0
			if targets[i] < 0 {
				y = 1.0
			}
			p := logistic(dot(coef, row))
			err := p - y
			for j, value := range row {
				grad[j] += err * value
			}
		}
		scale := lr / float64(len(features))
		for j := range coef {
			penalty := 0.0
			if j > 0 {
				penalty = lambda * coef[j]
			}
			coef[j] -= scale * (grad[j] + penalty)
		}
	}
	return coef, true
}

func rmse(pred, actual []float64) float64 {
	if len(pred) == 0 || len(pred) != len(actual) {
		return 0
	}
	var sum float64
	for i := range pred {
		d := pred[i] - actual[i]
		sum += d * d
	}
	return math.Sqrt(sum / float64(len(pred)))
}

func directionRate(pred, actual []float64) float64 {
	if len(pred) == 0 || len(pred) != len(actual) {
		return 0
	}
	var ok int
	for i := range pred {
		if (pred[i] >= 0) == (actual[i] >= 0) {
			ok++
		}
	}
	return float64(ok) / float64(len(pred))
}

func aucBreakProbability(prob, actual []float64) float64 {
	type pair struct {
		prob   float64
		breaks bool
	}
	pairs := make([]pair, 0, len(prob))
	var pos, neg int
	for i := range prob {
		breaks := actual[i] < 0
		if breaks {
			pos++
		} else {
			neg++
		}
		pairs = append(pairs, pair{prob: prob[i], breaks: breaks})
	}
	if pos == 0 || neg == 0 {
		return 0
	}
	var concordant float64
	for i := range pairs {
		for j := range pairs {
			if !pairs[i].breaks || pairs[j].breaks {
				continue
			}
			switch {
			case pairs[i].prob > pairs[j].prob:
				concordant++
			case pairs[i].prob == pairs[j].prob:
				concordant += 0.5
			}
		}
	}
	return concordant / float64(pos*neg)
}

func brierBreakProbability(prob, actual []float64) float64 {
	if len(prob) == 0 || len(prob) != len(actual) {
		return 0
	}
	var sum float64
	for i := range prob {
		y := 0.0
		if actual[i] < 0 {
			y = 1.0
		}
		p := prob[i]
		d := p - y
		sum += d * d
	}
	return sum / float64(len(prob))
}

func maxAbs(values []float64) float64 {
	var out float64
	for _, value := range values {
		out = math.Max(out, math.Abs(value))
	}
	return out
}

func dot(coef, features []float64) float64 {
	if len(coef) != len(features) {
		return 0
	}
	var out float64
	for i, value := range features {
		out += coef[i] * value
	}
	return out
}

func copyFloats(values []float64) []float64 {
	out := make([]float64, len(values))
	copy(out, values)
	return out
}

func copyStrings(values []string) []string {
	out := make([]string, len(values))
	copy(out, values)
	return out
}
