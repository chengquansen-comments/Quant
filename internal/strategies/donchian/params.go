package donchian

import (
	"encoding/json"

	"quantsaas/internal/quant"
)

const strategyConfigKey = "donchian_btc_spot_config"

type Params struct {
	Config     Config           `json:"config"`
	SpawnPoint quant.SpawnPoint `json:"spawn_point"`
}

type Config struct {
	EntryN          int     `json:"entry_n"`
	ExitN           int     `json:"exit_n"`
	ConfirmBars     int     `json:"confirm_bars"`
	VolN            int     `json:"vol_n"`
	CooldownBars    int     `json:"cooldown_bars"`
	SigmaFloor      float64 `json:"sigma_floor"`
	SigmaTarget     float64 `json:"sigma_target"`
	StrengthScale   float64 `json:"strength_scale"`
	BaseWeight      float64 `json:"base_weight"`
	CashWeight      float64 `json:"cash_weight"`
	MaxWeightCap    float64 `json:"max_weight_cap"`
	RebalanceBand   float64 `json:"rebalance_band"`
	MaxWeightStep   float64 `json:"max_weight_step"`
	BreakoutBufferZ float64 `json:"breakout_buffer_z"`
}

type paramPack struct {
	SpawnPoint     quant.SpawnPoint `json:"spawn_point"`
	StrategyConfig Config           `json:"donchian_btc_spot_config"`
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
	EntryN       intBounds
	ExitN        intBounds
	ConfirmBars  intBounds
	VolN         intBounds
	CooldownBars intBounds
}{
	EntryN:       intBounds{Min: 20, Max: 250},
	ExitN:        intBounds{Min: 10, Max: 120},
	ConfirmBars:  intBounds{Min: 1, Max: 5},
	VolN:         intBounds{Min: 10, Max: 90},
	CooldownBars: intBounds{Min: 0, Max: 30},
}

var configFloatBounds = struct {
	SigmaFloor      floatBounds
	SigmaTarget     floatBounds
	StrengthScale   floatBounds
	BaseWeight      floatBounds
	CashWeight      floatBounds
	MaxWeightCap    floatBounds
	RebalanceBand   floatBounds
	MaxWeightStep   floatBounds
	BreakoutBufferZ floatBounds
}{
	SigmaFloor:      floatBounds{Min: 0.001, Max: 0.150},
	SigmaTarget:     floatBounds{Min: 0.005, Max: 0.200},
	StrengthScale:   floatBounds{Min: 0.050, Max: 0.800},
	BaseWeight:      floatBounds{Min: 0.000, Max: 0.500},
	CashWeight:      floatBounds{Min: 0.000, Max: 0.300},
	MaxWeightCap:    floatBounds{Min: 0.100, Max: 1.000},
	RebalanceBand:   floatBounds{Min: 0.005, Max: 0.200},
	MaxWeightStep:   floatBounds{Min: 0.010, Max: 0.500},
	BreakoutBufferZ: floatBounds{Min: 0.000, Max: 1.500},
}

func DefaultConfig() Config {
	return Config{
		EntryN:          30,
		ExitN:           15,
		ConfirmBars:     1,
		VolN:            21,
		CooldownBars:    0,
		SigmaFloor:      0.010,
		SigmaTarget:     0.200,
		StrengthScale:   0.800,
		BaseWeight:      0.500,
		CashWeight:      0.300,
		MaxWeightCap:    1.000,
		RebalanceBand:   0.005,
		MaxWeightStep:   0.500,
		BreakoutBufferZ: 0.000,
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

	config.EntryN = clampInt(defaultIfZeroInt(config.EntryN, defaults.EntryN), configIntBounds.EntryN)
	config.ExitN = clampInt(defaultIfZeroInt(config.ExitN, defaults.ExitN), configIntBounds.ExitN)
	config.ConfirmBars = clampInt(defaultIfZeroInt(config.ConfirmBars, defaults.ConfirmBars), configIntBounds.ConfirmBars)
	config.VolN = clampInt(defaultIfZeroInt(config.VolN, defaults.VolN), configIntBounds.VolN)
	config.CooldownBars = clampInt(config.CooldownBars, configIntBounds.CooldownBars)

	config.SigmaFloor = clampFloat(defaultIfZeroFloat(config.SigmaFloor, defaults.SigmaFloor), configFloatBounds.SigmaFloor)
	config.SigmaTarget = clampFloat(defaultIfZeroFloat(config.SigmaTarget, defaults.SigmaTarget), configFloatBounds.SigmaTarget)
	config.StrengthScale = clampFloat(defaultIfZeroFloat(config.StrengthScale, defaults.StrengthScale), configFloatBounds.StrengthScale)
	config.BaseWeight = clampFloat(config.BaseWeight, configFloatBounds.BaseWeight)
	config.CashWeight = clampFloat(config.CashWeight, configFloatBounds.CashWeight)
	config.MaxWeightCap = clampFloat(defaultIfZeroFloat(config.MaxWeightCap, defaults.MaxWeightCap), configFloatBounds.MaxWeightCap)
	config.RebalanceBand = clampFloat(defaultIfZeroFloat(config.RebalanceBand, defaults.RebalanceBand), configFloatBounds.RebalanceBand)
	config.MaxWeightStep = clampFloat(defaultIfZeroFloat(config.MaxWeightStep, defaults.MaxWeightStep), configFloatBounds.MaxWeightStep)
	config.BreakoutBufferZ = clampFloat(config.BreakoutBufferZ, configFloatBounds.BreakoutBufferZ)

	if config.EntryN <= config.ExitN {
		config.EntryN = minInt(configIntBounds.EntryN.Max, config.ExitN+1)
		if config.EntryN <= config.ExitN {
			config.ExitN = maxInt(configIntBounds.ExitN.Min, config.EntryN-1)
		}
	}
	if config.BaseWeight > config.MaxWeightCap {
		config.BaseWeight = config.MaxWeightCap
	}
	if config.CashWeight > config.MaxWeightCap {
		config.CashWeight = config.MaxWeightCap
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

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}
