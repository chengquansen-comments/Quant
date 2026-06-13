package cyclepivotflexv2

import (
	"encoding/json"
	"time"

	"quantsaas/internal/quant"
)

const strategyConfigKey = "cyclepivot_flex_v2_btc_spot_config"

type Params struct {
	Config     Config           `json:"config"`
	SpawnPoint quant.SpawnPoint `json:"spawn_point"`
}

type Config struct {
	CycleAnchorBottomMS    int64   `json:"cycle_anchor_bottom_ms"`
	CycleLengthDays        int     `json:"cycle_length_days"`
	TopCenterDay           int     `json:"top_center_day"`
	BottomCenterDay        int     `json:"bottom_center_day"`
	TopRiskBandDays        int     `json:"top_risk_band_days"`
	TopEscapeBandDays      int     `json:"top_escape_band_days"`
	BottomBandDays         int     `json:"bottom_band_days"`
	BottomLookbackN        int     `json:"bottom_lookback_n"`
	BottomReversalN        int     `json:"bottom_reversal_n"`
	TopExitN               int     `json:"top_exit_n"`
	FloatBreakoutN         int     `json:"float_breakout_n"`
	VolN                   int     `json:"vol_n"`
	FastEMAN               int     `json:"fast_ema_n"`
	SlowEMAN               int     `json:"slow_ema_n"`
	ConfirmBars            int     `json:"confirm_bars"`
	BottomCooldownBars     int     `json:"bottom_cooldown_bars"`
	TopCooldownBars        int     `json:"top_cooldown_bars"`
	SigmaFloor             float64 `json:"sigma_floor"`
	BottomScoreThreshold   float64 `json:"bottom_score_threshold"`
	TopScoreThreshold      float64 `json:"top_score_threshold"`
	BottomDiscountZ        float64 `json:"bottom_discount_z"`
	BottomReversalZ        float64 `json:"bottom_reversal_z"`
	BottomFailPct          float64 `json:"bottom_fail_pct"`
	TopReentryPct          float64 `json:"top_reentry_pct"`
	FloatBreakoutZ         float64 `json:"float_breakout_z"`
	FloatWeaknessZ         float64 `json:"float_weakness_z"`
	DangerSoftDrawdownPct  float64 `json:"danger_soft_drawdown_pct"`
	DangerHardDrawdownPct  float64 `json:"danger_hard_drawdown_pct"`
	DangerChannelLog       float64 `json:"danger_channel_log"`
	TopRiskWeight          float64 `json:"top_risk_weight"`
	TopTrimPressure        float64 `json:"top_trim_pressure"`
	TopEscapePressure      float64 `json:"top_escape_pressure"`
	HoldWeight             float64 `json:"hold_weight"`
	BottomProbeWeight      float64 `json:"bottom_probe_weight"`
	BottomConfirmWeight    float64 `json:"bottom_confirm_weight"`
	BottomRetryWeight      float64 `json:"bottom_retry_weight"`
	TopTrimWeight          float64 `json:"top_trim_weight"`
	TopEscapeWeight        float64 `json:"top_escape_weight"`
	TopSwingWeight         float64 `json:"top_swing_weight"`
	TopReentryWeight       float64 `json:"top_reentry_weight"`
	TopReentryCapWhenRisky float64 `json:"top_reentry_cap_when_risky"`
	TopHighRiskThreshold   float64 `json:"top_high_risk_threshold"`
	FloatOverlayWeight     float64 `json:"float_overlay_weight"`
	MaxWeightCap           float64 `json:"max_weight_cap"`
	RebalanceBand          float64 `json:"rebalance_band"`
	MaxWeightStep          float64 `json:"max_weight_step"`
}

type paramPack struct {
	SpawnPoint     quant.SpawnPoint `json:"spawn_point"`
	StrategyConfig Config           `json:"cyclepivot_flex_v2_btc_spot_config"`
	Config         Config           `json:"config"`
}

type intBounds struct {
	Min int
	Max int
}

type floatBounds struct {
	Min float64
	Max float64
}

var DefaultSpawnPoint = quant.SpawnPoint{
	Policy: quant.CapitalPolicy{
		InitialCapitalUSDT: 1000,
		MonthlyInjectUSDT:  0,
		ForceDeployPct:     0,
		ColdSealedBTC:      0,
	},
	Risk: quant.RiskBounds{
		TakerFeeRate:       0.001,
		GlobalStopDrawdown: 0.88,
		MinOrderUSDT:       quant.DefaultMinOrderUSDT,
	},
}

var configIntBounds = struct {
	CycleLengthDays    intBounds
	TopCenterDay       intBounds
	BottomCenterDay    intBounds
	TopRiskBandDays    intBounds
	TopEscapeBandDays  intBounds
	BottomBandDays     intBounds
	BottomLookbackN    intBounds
	BottomReversalN    intBounds
	TopExitN           intBounds
	FloatBreakoutN     intBounds
	VolN               intBounds
	FastEMAN           intBounds
	SlowEMAN           intBounds
	ConfirmBars        intBounds
	BottomCooldownBars intBounds
	TopCooldownBars    intBounds
}{
	CycleLengthDays:    intBounds{Min: 1000, Max: 1800},
	TopCenterDay:       intBounds{Min: 700, Max: 1300},
	BottomCenterDay:    intBounds{Min: 0, Max: 1799},
	TopRiskBandDays:    intBounds{Min: 120, Max: 420},
	TopEscapeBandDays:  intBounds{Min: 60, Max: 320},
	BottomBandDays:     intBounds{Min: 90, Max: 360},
	BottomLookbackN:    intBounds{Min: 20, Max: 220},
	BottomReversalN:    intBounds{Min: 8, Max: 90},
	TopExitN:           intBounds{Min: 10, Max: 180},
	FloatBreakoutN:     intBounds{Min: 20, Max: 220},
	VolN:               intBounds{Min: 10, Max: 90},
	FastEMAN:           intBounds{Min: 20, Max: 120},
	SlowEMAN:           intBounds{Min: 80, Max: 320},
	ConfirmBars:        intBounds{Min: 1, Max: 5},
	BottomCooldownBars: intBounds{Min: 0, Max: 60},
	TopCooldownBars:    intBounds{Min: 0, Max: 60},
}

var configFloatBounds = struct {
	SigmaFloor             floatBounds
	BottomScoreThreshold   floatBounds
	TopScoreThreshold      floatBounds
	BottomDiscountZ        floatBounds
	BottomReversalZ        floatBounds
	BottomFailPct          floatBounds
	TopReentryPct          floatBounds
	FloatBreakoutZ         floatBounds
	FloatWeaknessZ         floatBounds
	DangerSoftDrawdownPct  floatBounds
	DangerHardDrawdownPct  floatBounds
	DangerChannelLog       floatBounds
	TopRiskWeight          floatBounds
	TopTrimPressure        floatBounds
	TopEscapePressure      floatBounds
	HoldWeight             floatBounds
	BottomProbeWeight      floatBounds
	BottomConfirmWeight    floatBounds
	BottomRetryWeight      floatBounds
	TopTrimWeight          floatBounds
	TopEscapeWeight        floatBounds
	TopSwingWeight         floatBounds
	TopReentryWeight       floatBounds
	TopReentryCapWhenRisky floatBounds
	TopHighRiskThreshold   floatBounds
	FloatOverlayWeight     floatBounds
	MaxWeightCap           floatBounds
	RebalanceBand          floatBounds
	MaxWeightStep          floatBounds
}{
	SigmaFloor:             floatBounds{Min: 0.001, Max: 0.150},
	BottomScoreThreshold:   floatBounds{Min: 0.100, Max: 0.800},
	TopScoreThreshold:      floatBounds{Min: 0.100, Max: 0.800},
	BottomDiscountZ:        floatBounds{Min: 0.000, Max: 3.000},
	BottomReversalZ:        floatBounds{Min: 0.000, Max: 2.500},
	BottomFailPct:          floatBounds{Min: 0.050, Max: 0.500},
	TopReentryPct:          floatBounds{Min: 0.030, Max: 0.350},
	FloatBreakoutZ:         floatBounds{Min: 0.000, Max: 2.000},
	FloatWeaknessZ:         floatBounds{Min: 0.000, Max: 2.000},
	DangerSoftDrawdownPct:  floatBounds{Min: 0.050, Max: 0.300},
	DangerHardDrawdownPct:  floatBounds{Min: 0.120, Max: 0.550},
	DangerChannelLog:       floatBounds{Min: 0.010, Max: 0.250},
	TopRiskWeight:          floatBounds{Min: 0.000, Max: 0.900},
	TopTrimPressure:        floatBounds{Min: 0.300, Max: 0.850},
	TopEscapePressure:      floatBounds{Min: 0.450, Max: 0.950},
	HoldWeight:             floatBounds{Min: 0.200, Max: 1.000},
	BottomProbeWeight:      floatBounds{Min: 0.050, Max: 0.800},
	BottomConfirmWeight:    floatBounds{Min: 0.300, Max: 1.000},
	BottomRetryWeight:      floatBounds{Min: 0.000, Max: 0.500},
	TopTrimWeight:          floatBounds{Min: 0.400, Max: 0.900},
	TopEscapeWeight:        floatBounds{Min: 0.000, Max: 0.500},
	TopSwingWeight:         floatBounds{Min: 0.000, Max: 0.350},
	TopReentryWeight:       floatBounds{Min: 0.200, Max: 1.000},
	TopReentryCapWhenRisky: floatBounds{Min: 0.200, Max: 0.700},
	TopHighRiskThreshold:   floatBounds{Min: 0.100, Max: 0.900},
	FloatOverlayWeight:     floatBounds{Min: 0.000, Max: 0.300},
	MaxWeightCap:           floatBounds{Min: 0.300, Max: 1.000},
	RebalanceBand:          floatBounds{Min: 0.005, Max: 0.200},
	MaxWeightStep:          floatBounds{Min: 0.050, Max: 1.000},
}

func DefaultConfig() Config {
	return Config{
		CycleAnchorBottomMS:    time.Date(2015, 1, 14, 0, 0, 0, 0, time.UTC).UnixMilli(),
		CycleLengthDays:        1434,
		TopCenterDay:           1060,
		BottomCenterDay:        9,
		TopRiskBandDays:        260,
		TopEscapeBandDays:      180,
		BottomBandDays:         260,
		BottomLookbackN:        90,
		BottomReversalN:        21,
		TopExitN:               60,
		FloatBreakoutN:         80,
		VolN:                   21,
		FastEMAN:               50,
		SlowEMAN:               200,
		ConfirmBars:            2,
		BottomCooldownBars:     10,
		TopCooldownBars:        5,
		SigmaFloor:             0.010,
		BottomScoreThreshold:   0.25,
		TopScoreThreshold:      0.25,
		BottomDiscountZ:        0.80,
		BottomReversalZ:        0.20,
		BottomFailPct:          0.16,
		TopReentryPct:          0.12,
		FloatBreakoutZ:         0.25,
		FloatWeaknessZ:         0.50,
		DangerSoftDrawdownPct:  0.14,
		DangerHardDrawdownPct:  0.30,
		DangerChannelLog:       0.060,
		TopRiskWeight:          0.45,
		TopTrimPressure:        0.55,
		TopEscapePressure:      0.78,
		HoldWeight:             0.80,
		BottomProbeWeight:      0.35,
		BottomConfirmWeight:    0.95,
		BottomRetryWeight:      0.10,
		TopTrimWeight:          0.70,
		TopEscapeWeight:        0.10,
		TopSwingWeight:         0.35,
		TopReentryWeight:       0.70,
		TopReentryCapWhenRisky: 0.55,
		TopHighRiskThreshold:   0.60,
		FloatOverlayWeight:     0.12,
		MaxWeightCap:           1.00,
		RebalanceBand:          0.020,
		MaxWeightStep:          0.50,
	}
}

func DefaultParams() Params {
	return Params{
		Config:     DefaultConfig(),
		SpawnPoint: DefaultSpawnPoint,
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
	if pack.StrategyConfig != (Config{}) {
		params.Config = ClampConfig(pack.StrategyConfig)
	} else if pack.Config != (Config{}) {
		params.Config = ClampConfig(pack.Config)
	}
	if pack.SpawnPoint != (quant.SpawnPoint{}) {
		params.SpawnPoint = pack.SpawnPoint
	}
	if params.SpawnPoint.Risk.MinOrderUSDT <= 0 {
		params.SpawnPoint.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
	}
	return params, nil
}

func EncodeParams(params Params) ([]byte, error) {
	pack := paramPack{
		SpawnPoint:     params.SpawnPoint,
		StrategyConfig: ClampConfig(params.Config),
	}
	return json.Marshal(pack)
}

func ClampConfig(config Config) Config {
	defaults := DefaultConfig()
	if config == (Config{}) {
		config = defaults
	}
	if config.CycleAnchorBottomMS == 0 {
		config.CycleAnchorBottomMS = defaults.CycleAnchorBottomMS
	}
	config.CycleLengthDays = clampInt(defaultIfZeroInt(config.CycleLengthDays, defaults.CycleLengthDays), configIntBounds.CycleLengthDays)
	config.TopCenterDay = clampInt(defaultIfZeroInt(config.TopCenterDay, defaults.TopCenterDay), configIntBounds.TopCenterDay)
	config.BottomCenterDay = clampInt(defaultIfZeroInt(config.BottomCenterDay, defaults.BottomCenterDay), configIntBounds.BottomCenterDay)
	config.TopRiskBandDays = clampInt(defaultIfZeroInt(config.TopRiskBandDays, defaults.TopRiskBandDays), configIntBounds.TopRiskBandDays)
	config.TopEscapeBandDays = clampInt(defaultIfZeroInt(config.TopEscapeBandDays, defaults.TopEscapeBandDays), configIntBounds.TopEscapeBandDays)
	config.BottomBandDays = clampInt(defaultIfZeroInt(config.BottomBandDays, defaults.BottomBandDays), configIntBounds.BottomBandDays)
	config.BottomLookbackN = clampInt(defaultIfZeroInt(config.BottomLookbackN, defaults.BottomLookbackN), configIntBounds.BottomLookbackN)
	config.BottomReversalN = clampInt(defaultIfZeroInt(config.BottomReversalN, defaults.BottomReversalN), configIntBounds.BottomReversalN)
	config.TopExitN = clampInt(defaultIfZeroInt(config.TopExitN, defaults.TopExitN), configIntBounds.TopExitN)
	config.FloatBreakoutN = clampInt(defaultIfZeroInt(config.FloatBreakoutN, defaults.FloatBreakoutN), configIntBounds.FloatBreakoutN)
	config.VolN = clampInt(defaultIfZeroInt(config.VolN, defaults.VolN), configIntBounds.VolN)
	config.FastEMAN = clampInt(defaultIfZeroInt(config.FastEMAN, defaults.FastEMAN), configIntBounds.FastEMAN)
	config.SlowEMAN = clampInt(defaultIfZeroInt(config.SlowEMAN, defaults.SlowEMAN), configIntBounds.SlowEMAN)
	config.ConfirmBars = clampInt(defaultIfZeroInt(config.ConfirmBars, defaults.ConfirmBars), configIntBounds.ConfirmBars)
	config.BottomCooldownBars = clampInt(defaultIfZeroInt(config.BottomCooldownBars, defaults.BottomCooldownBars), configIntBounds.BottomCooldownBars)
	config.TopCooldownBars = clampInt(defaultIfZeroInt(config.TopCooldownBars, defaults.TopCooldownBars), configIntBounds.TopCooldownBars)

	config.SigmaFloor = clampFloat(defaultIfZeroFloat(config.SigmaFloor, defaults.SigmaFloor), configFloatBounds.SigmaFloor)
	config.BottomScoreThreshold = clampFloat(defaultIfZeroFloat(config.BottomScoreThreshold, defaults.BottomScoreThreshold), configFloatBounds.BottomScoreThreshold)
	config.TopScoreThreshold = clampFloat(defaultIfZeroFloat(config.TopScoreThreshold, defaults.TopScoreThreshold), configFloatBounds.TopScoreThreshold)
	config.BottomDiscountZ = clampFloat(defaultIfZeroFloat(config.BottomDiscountZ, defaults.BottomDiscountZ), configFloatBounds.BottomDiscountZ)
	config.BottomReversalZ = clampFloat(defaultIfZeroFloat(config.BottomReversalZ, defaults.BottomReversalZ), configFloatBounds.BottomReversalZ)
	config.BottomFailPct = clampFloat(defaultIfZeroFloat(config.BottomFailPct, defaults.BottomFailPct), configFloatBounds.BottomFailPct)
	config.TopReentryPct = clampFloat(defaultIfZeroFloat(config.TopReentryPct, defaults.TopReentryPct), configFloatBounds.TopReentryPct)
	config.FloatBreakoutZ = clampFloat(defaultIfZeroFloat(config.FloatBreakoutZ, defaults.FloatBreakoutZ), configFloatBounds.FloatBreakoutZ)
	config.FloatWeaknessZ = clampFloat(defaultIfZeroFloat(config.FloatWeaknessZ, defaults.FloatWeaknessZ), configFloatBounds.FloatWeaknessZ)
	config.DangerSoftDrawdownPct = clampFloat(defaultIfZeroFloat(config.DangerSoftDrawdownPct, defaults.DangerSoftDrawdownPct), configFloatBounds.DangerSoftDrawdownPct)
	config.DangerHardDrawdownPct = clampFloat(defaultIfZeroFloat(config.DangerHardDrawdownPct, defaults.DangerHardDrawdownPct), configFloatBounds.DangerHardDrawdownPct)
	config.DangerChannelLog = clampFloat(defaultIfZeroFloat(config.DangerChannelLog, defaults.DangerChannelLog), configFloatBounds.DangerChannelLog)
	config.TopRiskWeight = clampFloat(defaultIfZeroFloat(config.TopRiskWeight, defaults.TopRiskWeight), configFloatBounds.TopRiskWeight)
	config.TopTrimPressure = clampFloat(defaultIfZeroFloat(config.TopTrimPressure, defaults.TopTrimPressure), configFloatBounds.TopTrimPressure)
	config.TopEscapePressure = clampFloat(defaultIfZeroFloat(config.TopEscapePressure, defaults.TopEscapePressure), configFloatBounds.TopEscapePressure)
	config.HoldWeight = clampFloat(defaultIfZeroFloat(config.HoldWeight, defaults.HoldWeight), configFloatBounds.HoldWeight)
	config.BottomProbeWeight = clampFloat(defaultIfZeroFloat(config.BottomProbeWeight, defaults.BottomProbeWeight), configFloatBounds.BottomProbeWeight)
	config.BottomConfirmWeight = clampFloat(defaultIfZeroFloat(config.BottomConfirmWeight, defaults.BottomConfirmWeight), configFloatBounds.BottomConfirmWeight)
	config.BottomRetryWeight = clampFloat(defaultIfZeroFloat(config.BottomRetryWeight, defaults.BottomRetryWeight), configFloatBounds.BottomRetryWeight)
	config.TopTrimWeight = clampFloat(defaultIfZeroFloat(config.TopTrimWeight, defaults.TopTrimWeight), configFloatBounds.TopTrimWeight)
	config.TopEscapeWeight = clampFloat(defaultIfZeroFloat(config.TopEscapeWeight, defaults.TopEscapeWeight), configFloatBounds.TopEscapeWeight)
	config.TopSwingWeight = clampFloat(defaultIfZeroFloat(config.TopSwingWeight, defaults.TopSwingWeight), configFloatBounds.TopSwingWeight)
	config.TopReentryWeight = clampFloat(defaultIfZeroFloat(config.TopReentryWeight, defaults.TopReentryWeight), configFloatBounds.TopReentryWeight)
	config.TopReentryCapWhenRisky = clampFloat(defaultIfZeroFloat(config.TopReentryCapWhenRisky, defaults.TopReentryCapWhenRisky), configFloatBounds.TopReentryCapWhenRisky)
	config.TopHighRiskThreshold = clampFloat(defaultIfZeroFloat(config.TopHighRiskThreshold, defaults.TopHighRiskThreshold), configFloatBounds.TopHighRiskThreshold)
	config.FloatOverlayWeight = clampFloat(defaultIfZeroFloat(config.FloatOverlayWeight, defaults.FloatOverlayWeight), configFloatBounds.FloatOverlayWeight)
	config.MaxWeightCap = clampFloat(defaultIfZeroFloat(config.MaxWeightCap, defaults.MaxWeightCap), configFloatBounds.MaxWeightCap)
	config.RebalanceBand = clampFloat(defaultIfZeroFloat(config.RebalanceBand, defaults.RebalanceBand), configFloatBounds.RebalanceBand)
	config.MaxWeightStep = clampFloat(defaultIfZeroFloat(config.MaxWeightStep, defaults.MaxWeightStep), configFloatBounds.MaxWeightStep)

	if config.TopCenterDay >= config.CycleLengthDays {
		config.TopCenterDay = config.CycleLengthDays - 1
	}
	if config.BottomCenterDay >= config.CycleLengthDays {
		config.BottomCenterDay = defaults.BottomCenterDay
	}
	if config.FastEMAN >= config.SlowEMAN {
		config.SlowEMAN = minInt(configIntBounds.SlowEMAN.Max, config.FastEMAN+1)
	}
	if config.BottomReversalN > config.BottomLookbackN {
		config.BottomReversalN = config.BottomLookbackN
	}
	if config.TopEscapeBandDays > config.TopRiskBandDays {
		config.TopEscapeBandDays = config.TopRiskBandDays
	}
	if config.DangerHardDrawdownPct <= config.DangerSoftDrawdownPct {
		config.DangerHardDrawdownPct = minFloat64(configFloatBounds.DangerHardDrawdownPct.Max, config.DangerSoftDrawdownPct+0.01)
	}
	if config.TopEscapePressure < config.TopTrimPressure {
		config.TopEscapePressure = config.TopTrimPressure
	}
	if config.BottomRetryWeight > config.BottomProbeWeight {
		config.BottomRetryWeight = config.BottomProbeWeight
	}
	if config.BottomProbeWeight > config.BottomConfirmWeight {
		config.BottomConfirmWeight = config.BottomProbeWeight
	}
	if config.TopEscapeWeight > config.TopTrimWeight {
		config.TopEscapeWeight = config.TopTrimWeight
	}
	if config.TopTrimWeight > config.HoldWeight {
		config.TopTrimWeight = config.HoldWeight
	}
	if config.TopReentryWeight < config.TopEscapeWeight {
		config.TopReentryWeight = config.TopEscapeWeight
	}
	if config.TopReentryCapWhenRisky < config.TopEscapeWeight {
		config.TopReentryCapWhenRisky = config.TopEscapeWeight
	}
	if config.TopEscapeWeight+config.TopSwingWeight > config.TopReentryCapWhenRisky {
		config.TopSwingWeight = maxFloat64(0, config.TopReentryCapWhenRisky-config.TopEscapeWeight)
	}
	if config.HoldWeight > config.MaxWeightCap {
		config.HoldWeight = config.MaxWeightCap
	}
	if config.BottomConfirmWeight > config.MaxWeightCap {
		config.BottomConfirmWeight = config.MaxWeightCap
	}
	if config.TopReentryWeight > config.MaxWeightCap {
		config.TopReentryWeight = config.MaxWeightCap
	}
	if config.RebalanceBand > config.MaxWeightStep {
		config.RebalanceBand = config.MaxWeightStep
	}
	return config
}

func clampInt(v int, bounds intBounds) int {
	if v < bounds.Min {
		return bounds.Min
	}
	if v > bounds.Max {
		return bounds.Max
	}
	return v
}

func clampFloat(v float64, bounds floatBounds) float64 {
	return quant.ClipFloat64(v, bounds.Min, bounds.Max)
}

func defaultIfZeroInt(v, fallback int) int {
	if v == 0 {
		return fallback
	}
	return v
}

func defaultIfZeroFloat(v, fallback float64) float64 {
	if v == 0 {
		return fallback
	}
	return v
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}

func minFloat64(a, b float64) float64 {
	if a < b {
		return a
	}
	return b
}

func maxFloat64(a, b float64) float64 {
	if a > b {
		return a
	}
	return b
}
