package trendvol

import (
	"encoding/json"

	"quantsaas/internal/quant"
)

const strategyConfigKey = "trendvol_btc_spot_config"

type Params struct {
	Config     Config           `json:"config"`
	SpawnPoint quant.SpawnPoint `json:"spawn_point"`
}

type Config struct {
	FastN           int     `json:"fast_n"`
	SlowN           int     `json:"slow_n"`
	VolN            int     `json:"vol_n"`
	VolShortN       int     `json:"vol_short_n"`
	VolLongN        int     `json:"vol_long_n"`
	SigmaFloor      float64 `json:"sigma_floor"`
	SigmaTarget     float64 `json:"sigma_target"`
	TrendActivation float64 `json:"trend_activation"`
	SigmoidK        float64 `json:"sigmoid_k"`
	VolRatioCut     float64 `json:"vol_ratio_cut"`
	CrashWeightCap  float64 `json:"crash_weight_cap"`
	MaxWeightCap    float64 `json:"max_weight_cap"`
	RebalanceBand   float64 `json:"rebalance_band"`
	MaxWeightStep   float64 `json:"max_weight_step"`
}

type paramPack struct {
	SpawnPoint     quant.SpawnPoint `json:"spawn_point"`
	StrategyConfig Config           `json:"trendvol_btc_spot_config"`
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
		MonthlyInjectUSDT:  200,
		ForceDeployPct:     0.30,
		ColdSealedBTC:      0,
	},
	Risk: quant.RiskBounds{
		TakerFeeRate:       0.001,
		GlobalStopDrawdown: 0.88,
		MinOrderUSDT:       quant.DefaultMinOrderUSDT,
	},
}

var configIntBounds = struct {
	FastN     intBounds
	SlowN     intBounds
	VolN      intBounds
	VolShortN intBounds
	VolLongN  intBounds
}{
	FastN:     intBounds{Min: 5, Max: 80},
	SlowN:     intBounds{Min: 50, Max: 300},
	VolN:      intBounds{Min: 10, Max: 120},
	VolShortN: intBounds{Min: 5, Max: 60},
	VolLongN:  intBounds{Min: 30, Max: 240},
}

var configFloatBounds = struct {
	SigmaFloor      floatBounds
	SigmaTarget     floatBounds
	TrendActivation floatBounds
	SigmoidK        floatBounds
	VolRatioCut     floatBounds
	CrashWeightCap  floatBounds
	MaxWeightCap    floatBounds
	RebalanceBand   floatBounds
	MaxWeightStep   floatBounds
}{
	SigmaFloor:      floatBounds{Min: 0.001, Max: 0.150},
	SigmaTarget:     floatBounds{Min: 0.005, Max: 0.200},
	TrendActivation: floatBounds{Min: -1.000, Max: 2.000},
	SigmoidK:        floatBounds{Min: 0.300, Max: 8.000},
	VolRatioCut:     floatBounds{Min: 1.100, Max: 5.000},
	CrashWeightCap:  floatBounds{Min: 0.000, Max: 0.500},
	MaxWeightCap:    floatBounds{Min: 0.100, Max: 1.000},
	RebalanceBand:   floatBounds{Min: 0.005, Max: 0.200},
	MaxWeightStep:   floatBounds{Min: 0.010, Max: 0.500},
}

func DefaultConfig() Config {
	return Config{
		FastN:           21,
		SlowN:           120,
		VolN:            30,
		VolShortN:       12,
		VolLongN:        90,
		SigmaFloor:      0.010,
		SigmaTarget:     0.035,
		TrendActivation: 0.20,
		SigmoidK:        2.00,
		VolRatioCut:     2.00,
		CrashWeightCap:  0.15,
		MaxWeightCap:    0.85,
		RebalanceBand:   0.030,
		MaxWeightStep:   0.150,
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

	config.FastN = clampInt(defaultIfZeroInt(config.FastN, defaults.FastN), configIntBounds.FastN)
	config.SlowN = clampInt(defaultIfZeroInt(config.SlowN, defaults.SlowN), configIntBounds.SlowN)
	config.VolN = clampInt(defaultIfZeroInt(config.VolN, defaults.VolN), configIntBounds.VolN)
	config.VolShortN = clampInt(defaultIfZeroInt(config.VolShortN, defaults.VolShortN), configIntBounds.VolShortN)
	config.VolLongN = clampInt(defaultIfZeroInt(config.VolLongN, defaults.VolLongN), configIntBounds.VolLongN)

	config.SigmaFloor = clampFloat(defaultIfZeroFloat(config.SigmaFloor, defaults.SigmaFloor), configFloatBounds.SigmaFloor)
	config.SigmaTarget = clampFloat(defaultIfZeroFloat(config.SigmaTarget, defaults.SigmaTarget), configFloatBounds.SigmaTarget)
	config.TrendActivation = clampFloat(config.TrendActivation, configFloatBounds.TrendActivation)
	config.SigmoidK = clampFloat(defaultIfZeroFloat(config.SigmoidK, defaults.SigmoidK), configFloatBounds.SigmoidK)
	config.VolRatioCut = clampFloat(defaultIfZeroFloat(config.VolRatioCut, defaults.VolRatioCut), configFloatBounds.VolRatioCut)
	config.CrashWeightCap = clampFloat(config.CrashWeightCap, configFloatBounds.CrashWeightCap)
	config.MaxWeightCap = clampFloat(defaultIfZeroFloat(config.MaxWeightCap, defaults.MaxWeightCap), configFloatBounds.MaxWeightCap)
	config.RebalanceBand = clampFloat(defaultIfZeroFloat(config.RebalanceBand, defaults.RebalanceBand), configFloatBounds.RebalanceBand)
	config.MaxWeightStep = clampFloat(defaultIfZeroFloat(config.MaxWeightStep, defaults.MaxWeightStep), configFloatBounds.MaxWeightStep)

	if config.SlowN <= config.FastN {
		config.SlowN = minInt(configIntBounds.SlowN.Max, config.FastN+1)
	}
	if config.VolLongN <= config.VolShortN {
		config.VolLongN = minInt(configIntBounds.VolLongN.Max, config.VolShortN+1)
	}
	if config.CrashWeightCap > config.MaxWeightCap {
		config.CrashWeightCap = config.MaxWeightCap
	}
	if config.MaxWeightStep > config.MaxWeightCap {
		config.MaxWeightStep = config.MaxWeightCap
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
