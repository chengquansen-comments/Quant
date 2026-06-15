package hkipo

import (
	"encoding/json"
	"reflect"
	"strings"
)

const strategyConfigKey = "hkipo_subscription_config"
const (
	ModelKindBaselineAll             = "baseline_all"
	ModelKindRidgeV1                 = "ridge_v1"
	ModelKindMarketRegimeAlphaReturn = "market_regime_alpha_production"
	SubscriptionModelVersionV1       = "HKIPO_SUBSCRIPTION_MULTIPLE_V1"
	SubscriptionModelVersionS57      = "HKIPO_SUBSCRIPTION_MULTIPLE_S57_RECENT_HEAT"
	SubscriptionModelVersionS58      = "HKIPO_SUBSCRIPTION_MULTIPLE_S58_CAPITAL_POOL"
	SubscriptionModelVersionS59      = "HKIPO_SUBSCRIPTION_MULTIPLE_S59_LOG_MAE_TOPIC_ALPHA"
	SubscriptionModelVersionS60      = "HKIPO_SUBSCRIPTION_MULTIPLE_S60_EV_EQUILIBRIUM"
	SubscriptionModelVersionS61      = "HKIPO_SUBSCRIPTION_MULTIPLE_S61_MAPE_CORE"
	SubscriptionModelVersionS62      = "HKIPO_SUBSCRIPTION_MULTIPLE_S62_MAPE_WEIGHTED_DEMAND"
	SubscriptionModelVersionS63      = "HKIPO_SUBSCRIPTION_MULTIPLE_S63_MAPE_Q20_DEMAND"
	SubscriptionTargetMultiple       = "multiple"
	SubscriptionTargetPublicDemand   = "public_demand"
	SubscriptionWeightMAPEInverse    = "mape_inverse_actual"
	ReturnModelVersionV1AlphaSeeking = "HKIPO_RETURN_MODEL_V1_0_ALPHA_SEEKING"
	ReturnModelVersionModel20        = "HKIPO_RETURN_MODEL_20_DECISION_ALPHA"
	ReturnModelVersionR44            = "HKIPO_RETURN_MODEL_R44_PROMOTION_CANDIDATE"
	ReturnModelVersionR48            = "HKIPO_RETURN_MODEL_R48_SEGMENT_SCALE_PUBLIC_HIGH_085_MID_100"

	Model20MinExpectedNetPct  = 0.02 / 365
	Model20MaxLossProbability = 0.56

	ApplicationPolicyAll      = "all"
	ApplicationPolicyEVFilter = "ev_filter"
)

type Params struct {
	Config ModelConfig `json:"config"`
}

type ModelConfig struct {
	ModelKind                        string             `json:"model_kind,omitempty"`
	ApplicationPolicy                string             `json:"application_policy,omitempty"`
	ExecutionMode                    string             `json:"execution_mode,omitempty"`
	MinExpectedNetPct                float64            `json:"min_expected_net_pct"`
	MaxLossProbability               float64            `json:"max_loss_probability"`
	MaxCashPctPerIPO                 float64            `json:"max_cash_pct_per_ipo"`
	MaxApplicationHKD                float64            `json:"max_application_hkd"`
	MinApplicationLots               int                `json:"min_application_lots"`
	MaxApplicationLots               int                `json:"max_application_lots"`
	FinancingLeverage                float64            `json:"financing_leverage"`
	FixedApplicationFee              float64            `json:"fixed_application_fee_hkd"`
	TailRiskPenalty                  float64            `json:"tail_risk_penalty"`
	LiquidityPenaltyPct              float64            `json:"liquidity_penalty_pct"`
	DisableLadderEvaluations         bool               `json:"disable_ladder_evaluations,omitempty"`
	DefaultDaysLocked                int                `json:"default_days_locked"`
	FundingWindowMaxGapDays          int                `json:"funding_window_max_gap_days,omitempty"`
	ReturnScalePct                   float64            `json:"return_scale_pct"`
	ReturnIntercept                  float64            `json:"return_intercept"`
	ReturnCalibrationIntercept       float64            `json:"return_calibration_intercept,omitempty"`
	ReturnCalibrationSlope           float64            `json:"return_calibration_slope,omitempty"`
	ReturnResidualP05                float64            `json:"return_residual_p05,omitempty"`
	ReturnResidualP50                float64            `json:"return_residual_p50,omitempty"`
	ReturnResidualP95                float64            `json:"return_residual_p95,omitempty"`
	ReturnModelVersion               string             `json:"return_model_version,omitempty"`
	ReturnEnabledModules             []string           `json:"return_enabled_modules,omitempty"`
	ReturnDisabledModules            []string           `json:"return_disabled_modules,omitempty"`
	ReturnFallbackChain              []string           `json:"return_fallback_chain,omitempty"`
	ReturnAlphaWeight                float64            `json:"return_alpha_weight,omitempty"`
	ReturnAlphaClip                  float64            `json:"return_alpha_clip,omitempty"`
	SubscriptionModelVersion         string             `json:"subscription_model_version,omitempty"`
	SubscriptionTargetKind           string             `json:"subscription_target_kind,omitempty"`
	SubscriptionFeatureNames         []string           `json:"subscription_feature_names,omitempty"`
	SubscriptionCoefficients         []float64          `json:"subscription_coefficients,omitempty"`
	SubscriptionDefaultMultiple      float64            `json:"subscription_default_public_multiple,omitempty"`
	SubscriptionBaselineQuantile     float64            `json:"subscription_baseline_quantile,omitempty"`
	SubscriptionDemandTargetScaleHKD float64            `json:"subscription_demand_target_scale_hkd,omitempty"`
	SubscriptionTrainingWeighting    string             `json:"subscription_training_weighting,omitempty"`
	SubscriptionPredictionFloor      float64            `json:"subscription_prediction_floor,omitempty"`
	SubscriptionPredictionCeiling    float64            `json:"subscription_prediction_ceiling,omitempty"`
	SubscriptionPredictionShrinkage  float64            `json:"subscription_prediction_shrinkage,omitempty"`
	SubscriptionEquilibriumStrength  float64            `json:"subscription_equilibrium_strength,omitempty"`
	SubscriptionEquilibriumMinDamp   float64            `json:"subscription_equilibrium_min_damp,omitempty"`
	SubscriptionEquilibriumTargetEV  float64            `json:"subscription_equilibrium_target_ev,omitempty"`
	AllocationModelVersion           string             `json:"allocation_model_version,omitempty"`
	AllocationProductionModel        string             `json:"allocation_production_model,omitempty"`
	AllocationPrimaryMetric          string             `json:"allocation_primary_metric,omitempty"`
	DemandWeight                     float64            `json:"demand_weight"`
	QualityWeight                    float64            `json:"quality_weight"`
	MarketWeight                     float64            `json:"market_weight"`
	ValuationWeight                  float64            `json:"valuation_weight"`
	LossIntercept                    float64            `json:"loss_intercept"`
	LossReturnWeight                 float64            `json:"loss_return_weight"`
	LossBreakRateWeight              float64            `json:"loss_break_rate_weight"`
	ReturnFeatureNames               []string           `json:"return_feature_names,omitempty"`
	ReturnCoefficients               []float64          `json:"return_coefficients,omitempty"`
	LossFeatureNames                 []string           `json:"loss_feature_names,omitempty"`
	LossCoefficients                 []float64          `json:"loss_coefficients,omitempty"`
	FeatureDefaults                  map[string]float64 `json:"feature_defaults,omitempty"`
}

type paramPack struct {
	Config         ModelConfig `json:"config"`
	StrategyConfig ModelConfig `json:"hkipo_subscription_config"`
}

func DefaultParams() Params {
	return Params{
		Config: ModelConfig{
			ModelKind:                 ModelKindBaselineAll,
			ApplicationPolicy:         ApplicationPolicyAll,
			MinExpectedNetPct:         0.003,
			MaxLossProbability:        0.42,
			MaxCashPctPerIPO:          0.25,
			MaxApplicationHKD:         0,
			MinApplicationLots:        1,
			MaxApplicationLots:        0,
			FinancingLeverage:         10,
			FixedApplicationFee:       100,
			TailRiskPenalty:           0.35,
			LiquidityPenaltyPct:       0,
			DefaultDaysLocked:         7,
			AllocationModelVersion:    AllocationModelVersionHighCapitalV14,
			AllocationProductionModel: AllocationEvaluationModelHighCapitalV14,
			AllocationPrimaryMetric:   "high_tier_lots_mae",
			ReturnScalePct:            0.30,
			ReturnIntercept:           0,
			DemandWeight:              0.32,
			QualityWeight:             0.28,
			MarketWeight:              0.28,
			ValuationWeight:           0.12,
			LossIntercept:             0,
			LossReturnWeight:          -1.35,
			LossBreakRateWeight:       1.10,
		},
	}
}

func DecodeParams(raw []byte) (Params, error) {
	params := DefaultParams()
	if len(raw) == 0 {
		return params, nil
	}

	var pack paramPack
	if err := json.Unmarshal(raw, &pack); err != nil {
		return params, err
	}
	if !modelConfigIsZero(pack.StrategyConfig) {
		params.Config = clampConfig(pack.StrategyConfig)
	} else if !modelConfigIsZero(pack.Config) {
		params.Config = clampConfig(pack.Config)
	}
	return params, nil
}

func EncodeParams(params Params) ([]byte, error) {
	return json.Marshal(paramPack{
		StrategyConfig: clampConfig(params.Config),
	})
}

func clampConfig(config ModelConfig) ModelConfig {
	defaults := DefaultParams().Config
	if config.ModelKind == "" {
		config.ModelKind = defaults.ModelKind
	}
	switch config.ModelKind {
	case ModelKindBaselineAll, ModelKindRidgeV1, ModelKindMarketRegimeAlphaReturn:
	default:
		config.ModelKind = defaults.ModelKind
	}
	if config.ApplicationPolicy == "" {
		if config.ModelKind == ModelKindRidgeV1 || config.ModelKind == ModelKindMarketRegimeAlphaReturn {
			config.ApplicationPolicy = ApplicationPolicyEVFilter
		} else {
			config.ApplicationPolicy = defaults.ApplicationPolicy
		}
	}
	if config.ModelKind == ModelKindMarketRegimeAlphaReturn {
		if strings.TrimSpace(config.ReturnModelVersion) == "" {
			config.ReturnModelVersion = ReturnModelVersionV1AlphaSeeking
		}
		if len(config.ReturnEnabledModules) == 0 {
			config.ReturnEnabledModules = []string{"market_regime_prior_v2_production"}
		} else {
			config.ReturnEnabledModules = copyStrings(config.ReturnEnabledModules)
		}
		if len(config.ReturnDisabledModules) == 0 {
			config.ReturnDisabledModules = []string{"alpha_overlay", "batch_rank", "break_tail"}
		} else {
			config.ReturnDisabledModules = copyStrings(config.ReturnDisabledModules)
		}
		if len(config.ReturnFallbackChain) == 0 {
			config.ReturnFallbackChain = []string{"market_regime_alpha_production", "market_regime_prior_v2", "ridge_v1_affine_calibrated", "heuristic_rule_baseline"}
		} else {
			config.ReturnFallbackChain = copyStrings(config.ReturnFallbackChain)
		}
	} else {
		config.ReturnModelVersion = ""
		config.ReturnEnabledModules = nil
		config.ReturnDisabledModules = nil
		config.ReturnFallbackChain = nil
		config.ReturnAlphaWeight = 0
		config.ReturnAlphaClip = 0
	}
	if config.ReturnAlphaWeight < 0 {
		config.ReturnAlphaWeight = 0
	}
	if config.ReturnAlphaWeight > 1 {
		config.ReturnAlphaWeight = 1
	}
	if config.ReturnAlphaClip < 0 {
		config.ReturnAlphaClip = 0
	}
	if config.ReturnAlphaClip > 0.50 {
		config.ReturnAlphaClip = 0.50
	}
	switch config.ApplicationPolicy {
	case ApplicationPolicyAll, ApplicationPolicyEVFilter:
	default:
		config.ApplicationPolicy = defaults.ApplicationPolicy
	}
	switch config.ExecutionMode {
	case "", ExecutionModeCash, ExecutionModeFinancing:
	default:
		config.ExecutionMode = ""
	}
	if config.MinExpectedNetPct == 0 {
		config.MinExpectedNetPct = defaults.MinExpectedNetPct
	}
	if config.MaxLossProbability <= 0 || config.MaxLossProbability > 1 {
		config.MaxLossProbability = defaults.MaxLossProbability
	}
	if config.MaxCashPctPerIPO <= 0 || config.MaxCashPctPerIPO > 1 {
		config.MaxCashPctPerIPO = defaults.MaxCashPctPerIPO
	}
	if config.MaxApplicationHKD < 0 {
		config.MaxApplicationHKD = defaults.MaxApplicationHKD
	}
	if config.MinApplicationLots <= 0 {
		config.MinApplicationLots = defaults.MinApplicationLots
	}
	if config.MaxApplicationLots < 0 {
		config.MaxApplicationLots = defaults.MaxApplicationLots
	}
	if config.MaxApplicationLots > 0 && config.MaxApplicationLots < config.MinApplicationLots {
		config.MaxApplicationLots = config.MinApplicationLots
	}
	if config.FinancingLeverage <= 0 {
		config.FinancingLeverage = defaults.FinancingLeverage
	}
	if config.FixedApplicationFee < 0 {
		config.FixedApplicationFee = defaults.FixedApplicationFee
	}
	if config.TailRiskPenalty < 0 {
		config.TailRiskPenalty = defaults.TailRiskPenalty
	}
	if config.LiquidityPenaltyPct < 0 {
		config.LiquidityPenaltyPct = defaults.LiquidityPenaltyPct
	}
	if config.DefaultDaysLocked <= 0 {
		config.DefaultDaysLocked = defaults.DefaultDaysLocked
	}
	if config.FundingWindowMaxGapDays < 0 {
		config.FundingWindowMaxGapDays = 0
	}
	if config.FundingWindowMaxGapDays > 7 {
		config.FundingWindowMaxGapDays = 7
	}
	if config.ReturnScalePct <= 0 {
		config.ReturnScalePct = defaults.ReturnScalePct
	}
	if config.DemandWeight == 0 && config.QualityWeight == 0 && config.MarketWeight == 0 && config.ValuationWeight == 0 {
		config.DemandWeight = defaults.DemandWeight
		config.QualityWeight = defaults.QualityWeight
		config.MarketWeight = defaults.MarketWeight
		config.ValuationWeight = defaults.ValuationWeight
	}
	if config.LossReturnWeight == 0 && config.LossBreakRateWeight == 0 {
		config.LossReturnWeight = defaults.LossReturnWeight
		config.LossBreakRateWeight = defaults.LossBreakRateWeight
	}
	if len(config.ReturnFeatureNames) != len(config.ReturnCoefficients) {
		config.ReturnFeatureNames = nil
		config.ReturnCoefficients = nil
	}
	if len(config.SubscriptionFeatureNames) != len(config.SubscriptionCoefficients) {
		config.SubscriptionFeatureNames = nil
		config.SubscriptionCoefficients = nil
	}
	if len(config.SubscriptionCoefficients) > 0 && strings.TrimSpace(config.SubscriptionModelVersion) == "" {
		config.SubscriptionModelVersion = SubscriptionModelVersionV1
	}
	switch config.SubscriptionTargetKind {
	case "", SubscriptionTargetMultiple, SubscriptionTargetPublicDemand:
	default:
		config.SubscriptionTargetKind = ""
	}
	if config.SubscriptionDefaultMultiple < 0 {
		config.SubscriptionDefaultMultiple = 0
	}
	if config.SubscriptionBaselineQuantile < 0 {
		config.SubscriptionBaselineQuantile = 0
	}
	if config.SubscriptionBaselineQuantile > 1 {
		config.SubscriptionBaselineQuantile = 1
	}
	if config.SubscriptionDemandTargetScaleHKD < 0 {
		config.SubscriptionDemandTargetScaleHKD = 0
	}
	switch config.SubscriptionTrainingWeighting {
	case "", SubscriptionWeightMAPEInverse:
	default:
		config.SubscriptionTrainingWeighting = ""
	}
	if config.SubscriptionPredictionFloor <= 0 {
		config.SubscriptionPredictionFloor = 1
	}
	if config.SubscriptionPredictionCeiling <= config.SubscriptionPredictionFloor {
		config.SubscriptionPredictionCeiling = 5000
	}
	if config.SubscriptionPredictionShrinkage <= 0 {
		config.SubscriptionPredictionShrinkage = 0.55
	}
	if config.SubscriptionPredictionShrinkage > 1 {
		config.SubscriptionPredictionShrinkage = 1
	}
	if config.SubscriptionEquilibriumStrength < 0 {
		config.SubscriptionEquilibriumStrength = 0
	}
	if config.SubscriptionEquilibriumStrength > 1 {
		config.SubscriptionEquilibriumStrength = 1
	}
	if config.SubscriptionEquilibriumMinDamp < 0 {
		config.SubscriptionEquilibriumMinDamp = 0
	}
	if config.SubscriptionEquilibriumMinDamp > 1 {
		config.SubscriptionEquilibriumMinDamp = 1
	}
	if config.SubscriptionEquilibriumTargetEV < 0 {
		config.SubscriptionEquilibriumTargetEV = 0
	}
	if len(config.LossFeatureNames) != len(config.LossCoefficients) {
		config.LossFeatureNames = nil
		config.LossCoefficients = nil
	}
	if len(config.FeatureDefaults) == 0 {
		config.FeatureDefaults = nil
	}
	return config
}

func modelConfigIsZero(config ModelConfig) bool {
	return reflect.DeepEqual(config, ModelConfig{})
}
