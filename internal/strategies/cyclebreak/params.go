package cyclebreak

import (
	"encoding/json"
	"time"

	"quantsaas/internal/quant"
)

const strategyConfigKey = "cyclebreak_btc_spot_config"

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
	ReversalN             int     `json:"reversal_n"`
	EntryN                int     `json:"entry_n"`
	AddN                  int     `json:"add_n"`
	ExitN                 int     `json:"exit_n"`
	HardExitN             int     `json:"hard_exit_n"`
	ConfirmBars           int     `json:"confirm_bars"`
	SoftBreakConfirmBars  int     `json:"soft_break_confirm_bars"`
	VolN                  int     `json:"vol_n"`
	FastEMAN              int     `json:"fast_ema_n"`
	SlowEMAN              int     `json:"slow_ema_n"`
	CooldownBars          int     `json:"cooldown_bars"`
	MismatchToleranceBars int     `json:"mismatch_tolerance_bars"`
	SigmaFloor            float64 `json:"sigma_floor"`
	EntryBufferZ          float64 `json:"entry_buffer_z"`
	AddBufferZ            float64 `json:"add_buffer_z"`
	ProbeWeight           float64 `json:"probe_weight"`
	TrendWeight           float64 `json:"trend_weight"`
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
	StrategyConfig Config           `json:"cyclebreak_btc_spot_config"`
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
	ReversalN             intBounds
	EntryN                intBounds
	AddN                  intBounds
	ExitN                 intBounds
	HardExitN             intBounds
	ConfirmBars           intBounds
	SoftBreakConfirmBars  intBounds
	VolN                  intBounds
	FastEMAN              intBounds
	SlowEMAN              intBounds
	CooldownBars          intBounds
	MismatchToleranceBars intBounds
}{
	CycleLengthDays:       intBounds{Min: 1000, Max: 1800},
	TopCenterDay:          intBounds{Min: 700, Max: 1300},
	BottomCenterDay:       intBounds{Min: 0, Max: 1799},
	TopBandDays:           intBounds{Min: 90, Max: 300},
	BottomBandDays:        intBounds{Min: 90, Max: 300},
	ReversalN:             intBounds{Min: 8, Max: 90},
	EntryN:                intBounds{Min: 10, Max: 250},
	AddN:                  intBounds{Min: 20, Max: 300},
	ExitN:                 intBounds{Min: 5, Max: 120},
	HardExitN:             intBounds{Min: 20, Max: 260},
	ConfirmBars:           intBounds{Min: 1, Max: 5},
	SoftBreakConfirmBars:  intBounds{Min: 1, Max: 5},
	VolN:                  intBounds{Min: 10, Max: 90},
	FastEMAN:              intBounds{Min: 20, Max: 120},
	SlowEMAN:              intBounds{Min: 80, Max: 320},
	CooldownBars:          intBounds{Min: 0, Max: 60},
	MismatchToleranceBars: intBounds{Min: 5, Max: 90},
}

var configFloatBounds = struct {
	SigmaFloor            floatBounds
	EntryBufferZ          floatBounds
	AddBufferZ            floatBounds
	ProbeWeight           floatBounds
	TrendWeight           floatBounds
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
	EntryBufferZ:          floatBounds{Min: 0.000, Max: 2.500},
	AddBufferZ:            floatBounds{Min: 0.000, Max: 3.000},
	ProbeWeight:           floatBounds{Min: 0.100, Max: 0.600},
	TrendWeight:           floatBounds{Min: 0.200, Max: 0.900},
	MaxWeightCap:          floatBounds{Min: 0.300, Max: 1.000},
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
		TopBandDays:           220,
		BottomBandDays:        220,
		ReversalN:             21,
		EntryN:                45,
		AddN:                  90,
		ExitN:                 24,
		HardExitN:             96,
		ConfirmBars:           2,
		SoftBreakConfirmBars:  2,
		VolN:                  21,
		FastEMAN:              50,
		SlowEMAN:              200,
		CooldownBars:          21,
		MismatchToleranceBars: 30,
		SigmaFloor:            0.010,
		EntryBufferZ:          0.25,
		AddBufferZ:            0.55,
		ProbeWeight:           0.35,
		TrendWeight:           0.65,
		MaxWeightCap:          1.00,
		RebalanceBand:         0.020,
		MaxWeightStep:         0.45,
		TopRiskWeight:         0.75,
		BottomBoostWeight:     0.15,
		LowConfidenceWeight:   0.35,
		TrailingStopPct:       0.22,
		RunnerProfitPct:       0.45,
		RunnerTrailingStopPct: 0.38,
		MinRunnerWeight:       0.65,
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
	config.ReversalN = clampInt(defaultIfZeroInt(config.ReversalN, defaults.ReversalN), configIntBounds.ReversalN)
	config.EntryN = clampInt(defaultIfZeroInt(config.EntryN, defaults.EntryN), configIntBounds.EntryN)
	config.AddN = clampInt(defaultIfZeroInt(config.AddN, defaults.AddN), configIntBounds.AddN)
	config.ExitN = clampInt(defaultIfZeroInt(config.ExitN, defaults.ExitN), configIntBounds.ExitN)
	config.HardExitN = clampInt(defaultIfZeroInt(config.HardExitN, defaults.HardExitN), configIntBounds.HardExitN)
	config.ConfirmBars = clampInt(defaultIfZeroInt(config.ConfirmBars, defaults.ConfirmBars), configIntBounds.ConfirmBars)
	config.SoftBreakConfirmBars = clampInt(defaultIfZeroInt(config.SoftBreakConfirmBars, defaults.SoftBreakConfirmBars), configIntBounds.SoftBreakConfirmBars)
	config.VolN = clampInt(defaultIfZeroInt(config.VolN, defaults.VolN), configIntBounds.VolN)
	config.FastEMAN = clampInt(defaultIfZeroInt(config.FastEMAN, defaults.FastEMAN), configIntBounds.FastEMAN)
	config.SlowEMAN = clampInt(defaultIfZeroInt(config.SlowEMAN, defaults.SlowEMAN), configIntBounds.SlowEMAN)
	config.CooldownBars = clampInt(config.CooldownBars, configIntBounds.CooldownBars)
	config.MismatchToleranceBars = clampInt(defaultIfZeroInt(config.MismatchToleranceBars, defaults.MismatchToleranceBars), configIntBounds.MismatchToleranceBars)

	config.SigmaFloor = clampFloat(defaultIfZeroFloat(config.SigmaFloor, defaults.SigmaFloor), configFloatBounds.SigmaFloor)
	config.EntryBufferZ = clampFloat(config.EntryBufferZ, configFloatBounds.EntryBufferZ)
	config.AddBufferZ = clampFloat(config.AddBufferZ, configFloatBounds.AddBufferZ)
	config.ProbeWeight = clampFloat(defaultIfZeroFloat(config.ProbeWeight, defaults.ProbeWeight), configFloatBounds.ProbeWeight)
	config.TrendWeight = clampFloat(defaultIfZeroFloat(config.TrendWeight, defaults.TrendWeight), configFloatBounds.TrendWeight)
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
	if config.AddN < config.EntryN {
		config.AddN = config.EntryN
	}
	if config.EntryN <= config.ExitN {
		config.EntryN = minInt(configIntBounds.EntryN.Max, config.ExitN+1)
	}
	if config.HardExitN < config.ExitN {
		config.HardExitN = config.ExitN
	}
	if config.AddN < config.EntryN {
		config.AddN = config.EntryN
	}
	if config.FastEMAN >= config.SlowEMAN {
		config.SlowEMAN = minInt(configIntBounds.SlowEMAN.Max, config.FastEMAN+1)
	}
	if config.ProbeWeight > config.TrendWeight {
		config.TrendWeight = config.ProbeWeight
	}
	if config.TrendWeight > config.MaxWeightCap {
		config.TrendWeight = config.MaxWeightCap
	}
	if config.ProbeWeight > config.MaxWeightCap {
		config.ProbeWeight = config.MaxWeightCap
	}
	if config.MinRunnerWeight < config.ProbeWeight {
		config.MinRunnerWeight = config.ProbeWeight
	}
	if config.MinRunnerWeight > config.MaxWeightCap {
		config.MinRunnerWeight = config.MaxWeightCap
	}
	if config.RunnerTrailingStopPct < config.TrailingStopPct {
		config.RunnerTrailingStopPct = config.TrailingStopPct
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
