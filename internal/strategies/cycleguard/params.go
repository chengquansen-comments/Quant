package cycleguard

import (
	"encoding/json"
	"time"

	"quantsaas/internal/quant"
)

const strategyConfigKey = "cycleguard_btc_spot_config"

type Params struct {
	Config     Config           `json:"config"`
	SpawnPoint quant.SpawnPoint `json:"spawn_point"`
}

type Config struct {
	CycleAnchorBottomMS   int64   `json:"cycle_anchor_bottom_ms"`
	CycleLengthDays       int     `json:"cycle_length_days"`
	TopCenterDay          int     `json:"top_center_day"`
	BottomCenterDay       int     `json:"bottom_center_day"`
	TopBandDays           int     `json:"top_band_days"`
	BottomBandDays        int     `json:"bottom_band_days"`
	BottomLookbackN       int     `json:"bottom_lookback_n"`
	ReversalN             int     `json:"reversal_n"`
	EntryN                int     `json:"entry_n"`
	AddN                  int     `json:"add_n"`
	SoftExitN             int     `json:"soft_exit_n"`
	HardExitN             int     `json:"hard_exit_n"`
	ConfirmBars           int     `json:"confirm_bars"`
	SoftBreakConfirmBars  int     `json:"soft_break_confirm_bars"`
	VolN                  int     `json:"vol_n"`
	FastEMAN              int     `json:"fast_ema_n"`
	SlowEMAN              int     `json:"slow_ema_n"`
	BottomCooldownBars    int     `json:"bottom_cooldown_bars"`
	TopCooldownBars       int     `json:"top_cooldown_bars"`
	MismatchToleranceBars int     `json:"mismatch_tolerance_bars"`
	SigmaFloor            float64 `json:"sigma_floor"`
	BottomWatchThreshold  float64 `json:"bottom_watch_threshold"`
	BottomConfirmScore    float64 `json:"bottom_confirm_score"`
	TopWatchThreshold     float64 `json:"top_watch_threshold"`
	TopEscapeScore        float64 `json:"top_escape_score"`
	BottomDiscountZ       float64 `json:"bottom_discount_z"`
	ReversalBufferZ       float64 `json:"reversal_buffer_z"`
	EntryBufferZ          float64 `json:"entry_buffer_z"`
	AddBufferZ            float64 `json:"add_buffer_z"`
	BottomFailPct         float64 `json:"bottom_fail_pct"`
	RightFailPct          float64 `json:"right_fail_pct"`
	TopReentryPct         float64 `json:"top_reentry_pct"`
	CashFloorWeight       float64 `json:"cash_floor_weight"`
	HoldWeight            float64 `json:"hold_weight"`
	BottomWatchWeight     float64 `json:"bottom_watch_weight"`
	BottomProbeWeight     float64 `json:"bottom_probe_weight"`
	BottomConfirmWeight   float64 `json:"bottom_confirm_weight"`
	TrendWeight           float64 `json:"trend_weight"`
	TopSoftWeight         float64 `json:"top_soft_weight"`
	TopEscapeWeight       float64 `json:"top_escape_weight"`
	TopReentryWeight      float64 `json:"top_reentry_weight"`
	FloatOverlayWeight    float64 `json:"float_overlay_weight"`
	MaxWeightCap          float64 `json:"max_weight_cap"`
	RebalanceBand         float64 `json:"rebalance_band"`
	MaxWeightStep         float64 `json:"max_weight_step"`
	TopRiskWeight         float64 `json:"top_risk_weight"`
	BottomBoostWeight     float64 `json:"bottom_boost_weight"`
	LowConfidenceWeight   float64 `json:"low_confidence_weight"`
	TrailingStopPct       float64 `json:"trailing_stop_pct"`
	RunnerProfitPct       float64 `json:"runner_profit_pct"`
	RunnerTrailingStopPct float64 `json:"runner_trailing_stop_pct"`
	MinRunnerWeight       float64 `json:"min_runner_weight"`
}

type paramPack struct {
	SpawnPoint     quant.SpawnPoint `json:"spawn_point"`
	StrategyConfig Config           `json:"cycleguard_btc_spot_config"`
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
	CycleLengthDays       intBounds
	TopCenterDay          intBounds
	BottomCenterDay       intBounds
	TopBandDays           intBounds
	BottomBandDays        intBounds
	BottomLookbackN       intBounds
	ReversalN             intBounds
	EntryN                intBounds
	AddN                  intBounds
	SoftExitN             intBounds
	HardExitN             intBounds
	ConfirmBars           intBounds
	SoftBreakConfirmBars  intBounds
	VolN                  intBounds
	FastEMAN              intBounds
	SlowEMAN              intBounds
	BottomCooldownBars    intBounds
	TopCooldownBars       intBounds
	MismatchToleranceBars intBounds
}{
	CycleLengthDays:       intBounds{Min: 1000, Max: 1800},
	TopCenterDay:          intBounds{Min: 700, Max: 1300},
	BottomCenterDay:       intBounds{Min: 0, Max: 1799},
	TopBandDays:           intBounds{Min: 120, Max: 360},
	BottomBandDays:        intBounds{Min: 160, Max: 360},
	BottomLookbackN:       intBounds{Min: 30, Max: 240},
	ReversalN:             intBounds{Min: 8, Max: 90},
	EntryN:                intBounds{Min: 20, Max: 250},
	AddN:                  intBounds{Min: 30, Max: 300},
	SoftExitN:             intBounds{Min: 8, Max: 120},
	HardExitN:             intBounds{Min: 30, Max: 260},
	ConfirmBars:           intBounds{Min: 1, Max: 5},
	SoftBreakConfirmBars:  intBounds{Min: 1, Max: 5},
	VolN:                  intBounds{Min: 10, Max: 90},
	FastEMAN:              intBounds{Min: 20, Max: 120},
	SlowEMAN:              intBounds{Min: 80, Max: 320},
	BottomCooldownBars:    intBounds{Min: 0, Max: 60},
	TopCooldownBars:       intBounds{Min: 0, Max: 30},
	MismatchToleranceBars: intBounds{Min: 5, Max: 90},
}

var configFloatBounds = struct {
	SigmaFloor            floatBounds
	BottomWatchThreshold  floatBounds
	BottomConfirmScore    floatBounds
	TopWatchThreshold     floatBounds
	TopEscapeScore        floatBounds
	BottomDiscountZ       floatBounds
	ReversalBufferZ       floatBounds
	EntryBufferZ          floatBounds
	AddBufferZ            floatBounds
	BottomFailPct         floatBounds
	RightFailPct          floatBounds
	TopReentryPct         floatBounds
	CashFloorWeight       floatBounds
	HoldWeight            floatBounds
	BottomWatchWeight     floatBounds
	BottomProbeWeight     floatBounds
	BottomConfirmWeight   floatBounds
	TrendWeight           floatBounds
	TopSoftWeight         floatBounds
	TopEscapeWeight       floatBounds
	TopReentryWeight      floatBounds
	FloatOverlayWeight    floatBounds
	MaxWeightCap          floatBounds
	RebalanceBand         floatBounds
	MaxWeightStep         floatBounds
	TopRiskWeight         floatBounds
	BottomBoostWeight     floatBounds
	LowConfidenceWeight   floatBounds
	TrailingStopPct       floatBounds
	RunnerProfitPct       floatBounds
	RunnerTrailingStopPct floatBounds
	MinRunnerWeight       floatBounds
}{
	SigmaFloor:            floatBounds{Min: 0.001, Max: 0.150},
	BottomWatchThreshold:  floatBounds{Min: 0.050, Max: 0.600},
	BottomConfirmScore:    floatBounds{Min: 0.200, Max: 0.900},
	TopWatchThreshold:     floatBounds{Min: 0.050, Max: 0.700},
	TopEscapeScore:        floatBounds{Min: 0.200, Max: 0.900},
	BottomDiscountZ:       floatBounds{Min: 0.200, Max: 4.000},
	ReversalBufferZ:       floatBounds{Min: 0.000, Max: 2.500},
	EntryBufferZ:          floatBounds{Min: 0.000, Max: 2.500},
	AddBufferZ:            floatBounds{Min: 0.000, Max: 3.000},
	BottomFailPct:         floatBounds{Min: 0.050, Max: 0.350},
	RightFailPct:          floatBounds{Min: 0.030, Max: 0.250},
	TopReentryPct:         floatBounds{Min: 0.040, Max: 0.350},
	CashFloorWeight:       floatBounds{Min: 0.000, Max: 0.600},
	HoldWeight:            floatBounds{Min: 0.200, Max: 0.900},
	BottomWatchWeight:     floatBounds{Min: 0.000, Max: 0.300},
	BottomProbeWeight:     floatBounds{Min: 0.100, Max: 0.500},
	BottomConfirmWeight:   floatBounds{Min: 0.300, Max: 0.800},
	TrendWeight:           floatBounds{Min: 0.500, Max: 1.000},
	TopSoftWeight:         floatBounds{Min: 0.200, Max: 0.700},
	TopEscapeWeight:       floatBounds{Min: 0.000, Max: 0.400},
	TopReentryWeight:      floatBounds{Min: 0.300, Max: 0.900},
	FloatOverlayWeight:    floatBounds{Min: 0.000, Max: 0.250},
	MaxWeightCap:          floatBounds{Min: 0.400, Max: 1.000},
	RebalanceBand:         floatBounds{Min: 0.005, Max: 0.200},
	MaxWeightStep:         floatBounds{Min: 0.050, Max: 1.000},
	TopRiskWeight:         floatBounds{Min: 0.100, Max: 0.950},
	BottomBoostWeight:     floatBounds{Min: 0.000, Max: 0.300},
	LowConfidenceWeight:   floatBounds{Min: 0.100, Max: 0.700},
	TrailingStopPct:       floatBounds{Min: 0.080, Max: 0.500},
	RunnerProfitPct:       floatBounds{Min: 0.100, Max: 2.000},
	RunnerTrailingStopPct: floatBounds{Min: 0.150, Max: 0.700},
	MinRunnerWeight:       floatBounds{Min: 0.200, Max: 1.000},
}

func DefaultConfig() Config {
	return Config{
		CycleAnchorBottomMS:   time.Date(2015, 1, 14, 0, 0, 0, 0, time.UTC).UnixMilli(),
		CycleLengthDays:       1434,
		TopCenterDay:          1060,
		BottomCenterDay:       9,
		TopBandDays:           260,
		BottomBandDays:        260,
		BottomLookbackN:       120,
		ReversalN:             21,
		EntryN:                80,
		AddN:                  120,
		SoftExitN:             45,
		HardExitN:             120,
		ConfirmBars:           2,
		SoftBreakConfirmBars:  2,
		VolN:                  21,
		FastEMAN:              50,
		SlowEMAN:              200,
		BottomCooldownBars:    14,
		TopCooldownBars:       5,
		MismatchToleranceBars: 30,
		SigmaFloor:            0.010,
		BottomWatchThreshold:  0.20,
		BottomConfirmScore:    0.55,
		TopWatchThreshold:     0.25,
		TopEscapeScore:        0.45,
		BottomDiscountZ:       0.80,
		ReversalBufferZ:       0.20,
		EntryBufferZ:          0.25,
		AddBufferZ:            0.55,
		BottomFailPct:         0.12,
		RightFailPct:          0.08,
		TopReentryPct:         0.12,
		CashFloorWeight:       0.30,
		HoldWeight:            0.65,
		BottomWatchWeight:     0.10,
		BottomProbeWeight:     0.25,
		BottomConfirmWeight:   0.60,
		TrendWeight:           0.85,
		TopSoftWeight:         0.45,
		TopEscapeWeight:       0.20,
		TopReentryWeight:      0.65,
		FloatOverlayWeight:    0.10,
		MaxWeightCap:          0.90,
		RebalanceBand:         0.020,
		MaxWeightStep:         0.35,
		TopRiskWeight:         0.75,
		BottomBoostWeight:     0.10,
		LowConfidenceWeight:   0.35,
		TrailingStopPct:       0.24,
		RunnerProfitPct:       0.45,
		RunnerTrailingStopPct: 0.38,
		MinRunnerWeight:       0.55,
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
	config.TopBandDays = clampInt(defaultIfZeroInt(config.TopBandDays, defaults.TopBandDays), configIntBounds.TopBandDays)
	config.BottomBandDays = clampInt(defaultIfZeroInt(config.BottomBandDays, defaults.BottomBandDays), configIntBounds.BottomBandDays)
	config.BottomLookbackN = clampInt(defaultIfZeroInt(config.BottomLookbackN, defaults.BottomLookbackN), configIntBounds.BottomLookbackN)
	config.ReversalN = clampInt(defaultIfZeroInt(config.ReversalN, defaults.ReversalN), configIntBounds.ReversalN)
	config.EntryN = clampInt(defaultIfZeroInt(config.EntryN, defaults.EntryN), configIntBounds.EntryN)
	config.AddN = clampInt(defaultIfZeroInt(config.AddN, defaults.AddN), configIntBounds.AddN)
	config.SoftExitN = clampInt(defaultIfZeroInt(config.SoftExitN, defaults.SoftExitN), configIntBounds.SoftExitN)
	config.HardExitN = clampInt(defaultIfZeroInt(config.HardExitN, defaults.HardExitN), configIntBounds.HardExitN)
	config.ConfirmBars = clampInt(defaultIfZeroInt(config.ConfirmBars, defaults.ConfirmBars), configIntBounds.ConfirmBars)
	config.SoftBreakConfirmBars = clampInt(defaultIfZeroInt(config.SoftBreakConfirmBars, defaults.SoftBreakConfirmBars), configIntBounds.SoftBreakConfirmBars)
	config.VolN = clampInt(defaultIfZeroInt(config.VolN, defaults.VolN), configIntBounds.VolN)
	config.FastEMAN = clampInt(defaultIfZeroInt(config.FastEMAN, defaults.FastEMAN), configIntBounds.FastEMAN)
	config.SlowEMAN = clampInt(defaultIfZeroInt(config.SlowEMAN, defaults.SlowEMAN), configIntBounds.SlowEMAN)
	config.BottomCooldownBars = clampInt(config.BottomCooldownBars, configIntBounds.BottomCooldownBars)
	config.TopCooldownBars = clampInt(config.TopCooldownBars, configIntBounds.TopCooldownBars)
	config.MismatchToleranceBars = clampInt(defaultIfZeroInt(config.MismatchToleranceBars, defaults.MismatchToleranceBars), configIntBounds.MismatchToleranceBars)

	config.SigmaFloor = clampFloat(defaultIfZeroFloat(config.SigmaFloor, defaults.SigmaFloor), configFloatBounds.SigmaFloor)
	config.BottomWatchThreshold = clampFloat(defaultIfZeroFloat(config.BottomWatchThreshold, defaults.BottomWatchThreshold), configFloatBounds.BottomWatchThreshold)
	config.BottomConfirmScore = clampFloat(defaultIfZeroFloat(config.BottomConfirmScore, defaults.BottomConfirmScore), configFloatBounds.BottomConfirmScore)
	config.TopWatchThreshold = clampFloat(defaultIfZeroFloat(config.TopWatchThreshold, defaults.TopWatchThreshold), configFloatBounds.TopWatchThreshold)
	config.TopEscapeScore = clampFloat(defaultIfZeroFloat(config.TopEscapeScore, defaults.TopEscapeScore), configFloatBounds.TopEscapeScore)
	config.BottomDiscountZ = clampFloat(defaultIfZeroFloat(config.BottomDiscountZ, defaults.BottomDiscountZ), configFloatBounds.BottomDiscountZ)
	config.ReversalBufferZ = clampFloat(config.ReversalBufferZ, configFloatBounds.ReversalBufferZ)
	config.EntryBufferZ = clampFloat(config.EntryBufferZ, configFloatBounds.EntryBufferZ)
	config.AddBufferZ = clampFloat(config.AddBufferZ, configFloatBounds.AddBufferZ)
	config.BottomFailPct = clampFloat(defaultIfZeroFloat(config.BottomFailPct, defaults.BottomFailPct), configFloatBounds.BottomFailPct)
	config.RightFailPct = clampFloat(defaultIfZeroFloat(config.RightFailPct, defaults.RightFailPct), configFloatBounds.RightFailPct)
	config.TopReentryPct = clampFloat(defaultIfZeroFloat(config.TopReentryPct, defaults.TopReentryPct), configFloatBounds.TopReentryPct)
	config.CashFloorWeight = clampFloat(config.CashFloorWeight, configFloatBounds.CashFloorWeight)
	config.HoldWeight = clampFloat(defaultIfZeroFloat(config.HoldWeight, defaults.HoldWeight), configFloatBounds.HoldWeight)
	config.BottomWatchWeight = clampFloat(config.BottomWatchWeight, configFloatBounds.BottomWatchWeight)
	config.BottomProbeWeight = clampFloat(defaultIfZeroFloat(config.BottomProbeWeight, defaults.BottomProbeWeight), configFloatBounds.BottomProbeWeight)
	config.BottomConfirmWeight = clampFloat(defaultIfZeroFloat(config.BottomConfirmWeight, defaults.BottomConfirmWeight), configFloatBounds.BottomConfirmWeight)
	config.TrendWeight = clampFloat(defaultIfZeroFloat(config.TrendWeight, defaults.TrendWeight), configFloatBounds.TrendWeight)
	config.TopSoftWeight = clampFloat(defaultIfZeroFloat(config.TopSoftWeight, defaults.TopSoftWeight), configFloatBounds.TopSoftWeight)
	config.TopEscapeWeight = clampFloat(config.TopEscapeWeight, configFloatBounds.TopEscapeWeight)
	config.TopReentryWeight = clampFloat(defaultIfZeroFloat(config.TopReentryWeight, defaults.TopReentryWeight), configFloatBounds.TopReentryWeight)
	config.FloatOverlayWeight = clampFloat(config.FloatOverlayWeight, configFloatBounds.FloatOverlayWeight)
	config.MaxWeightCap = clampFloat(defaultIfZeroFloat(config.MaxWeightCap, defaults.MaxWeightCap), configFloatBounds.MaxWeightCap)
	config.RebalanceBand = clampFloat(defaultIfZeroFloat(config.RebalanceBand, defaults.RebalanceBand), configFloatBounds.RebalanceBand)
	config.MaxWeightStep = clampFloat(defaultIfZeroFloat(config.MaxWeightStep, defaults.MaxWeightStep), configFloatBounds.MaxWeightStep)
	config.TopRiskWeight = clampFloat(defaultIfZeroFloat(config.TopRiskWeight, defaults.TopRiskWeight), configFloatBounds.TopRiskWeight)
	config.BottomBoostWeight = clampFloat(config.BottomBoostWeight, configFloatBounds.BottomBoostWeight)
	config.LowConfidenceWeight = clampFloat(defaultIfZeroFloat(config.LowConfidenceWeight, defaults.LowConfidenceWeight), configFloatBounds.LowConfidenceWeight)
	config.TrailingStopPct = clampFloat(defaultIfZeroFloat(config.TrailingStopPct, defaults.TrailingStopPct), configFloatBounds.TrailingStopPct)
	config.RunnerProfitPct = clampFloat(defaultIfZeroFloat(config.RunnerProfitPct, defaults.RunnerProfitPct), configFloatBounds.RunnerProfitPct)
	config.RunnerTrailingStopPct = clampFloat(defaultIfZeroFloat(config.RunnerTrailingStopPct, defaults.RunnerTrailingStopPct), configFloatBounds.RunnerTrailingStopPct)
	config.MinRunnerWeight = clampFloat(defaultIfZeroFloat(config.MinRunnerWeight, defaults.MinRunnerWeight), configFloatBounds.MinRunnerWeight)

	if config.TopCenterDay >= config.CycleLengthDays {
		config.TopCenterDay = config.CycleLengthDays - 1
	}
	if config.BottomCenterDay >= config.CycleLengthDays {
		config.BottomCenterDay = defaults.BottomCenterDay
	}
	if config.BottomConfirmScore < config.BottomWatchThreshold {
		config.BottomConfirmScore = config.BottomWatchThreshold
	}
	if config.TopEscapeScore < config.TopWatchThreshold {
		config.TopEscapeScore = config.TopWatchThreshold
	}
	if config.AddN < config.EntryN {
		config.AddN = config.EntryN
	}
	if config.EntryN <= config.SoftExitN {
		config.EntryN = minInt(configIntBounds.EntryN.Max, config.SoftExitN+1)
	}
	if config.AddN < config.EntryN {
		config.AddN = config.EntryN
	}
	if config.HardExitN < config.SoftExitN {
		config.HardExitN = config.SoftExitN
	}
	if config.FastEMAN >= config.SlowEMAN {
		config.SlowEMAN = minInt(configIntBounds.SlowEMAN.Max, config.FastEMAN+1)
	}
	if config.BottomWatchWeight > config.MaxWeightCap {
		config.BottomWatchWeight = config.MaxWeightCap
	}
	if config.BottomProbeWeight > config.MaxWeightCap {
		config.BottomProbeWeight = config.MaxWeightCap
	}
	if config.BottomWatchWeight > config.BottomProbeWeight {
		config.BottomProbeWeight = config.BottomWatchWeight
	}
	if config.BottomProbeWeight > config.BottomConfirmWeight {
		config.BottomConfirmWeight = config.BottomProbeWeight
	}
	if config.BottomConfirmWeight > config.TrendWeight {
		config.TrendWeight = config.BottomConfirmWeight
	}
	if config.BottomConfirmWeight > config.MaxWeightCap {
		config.BottomConfirmWeight = config.MaxWeightCap
	}
	if config.TrendWeight > config.MaxWeightCap {
		config.TrendWeight = config.MaxWeightCap
	}
	if config.TopSoftWeight > config.MaxWeightCap {
		config.TopSoftWeight = config.MaxWeightCap
	}
	if config.TopReentryWeight > config.MaxWeightCap {
		config.TopReentryWeight = config.MaxWeightCap
	}
	if config.TopEscapeWeight > config.TopSoftWeight {
		config.TopSoftWeight = config.TopEscapeWeight
	}
	if config.TopSoftWeight > config.HoldWeight {
		config.HoldWeight = config.TopSoftWeight
	}
	if config.TopReentryWeight < config.TopSoftWeight {
		config.TopReentryWeight = config.TopSoftWeight
	}
	if config.HoldWeight > config.MaxWeightCap {
		config.HoldWeight = config.MaxWeightCap
	}
	if config.MinRunnerWeight < config.BottomConfirmWeight {
		config.MinRunnerWeight = config.BottomConfirmWeight
	}
	if config.MinRunnerWeight > config.MaxWeightCap {
		config.MinRunnerWeight = config.MaxWeightCap
	}
	if config.RunnerTrailingStopPct < config.TrailingStopPct {
		config.RunnerTrailingStopPct = config.TrailingStopPct
	}
	if config.CashFloorWeight > 0 {
		capByCash := 1 - config.CashFloorWeight
		config.HoldWeight = minFloat(config.HoldWeight, capByCash)
		config.BottomConfirmWeight = minFloat(config.BottomConfirmWeight, capByCash)
		config.TrendWeight = minFloat(config.TrendWeight, capByCash+config.FloatOverlayWeight)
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

func minFloat(a, b float64) float64 {
	if a < b {
		return a
	}
	return b
}
