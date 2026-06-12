package cyclesig

import (
	"encoding/json"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/sigbalance"
)

const strategyConfigKey = "cyclesig_btc_spot_config"

type Params struct {
	Chromosome quant.Chromosome `json:"chromosome"`
	Cycle      CycleConfig      `json:"cycle_config"`
	SpawnPoint quant.SpawnPoint `json:"spawn_point"`
}

type CycleConfig struct {
	AnchorBottomMS      int64 `json:"cycle_anchor_bottom_ms"`
	CycleLengthDays     int   `json:"cycle_length_days"`
	BottomToTopDays     int   `json:"bottom_to_top_days"`
	BottomToTopBandDays int   `json:"bottom_to_top_band_days"`
	TopToBottomDays     int   `json:"top_to_bottom_days"`
	TopToBottomBandDays int   `json:"top_to_bottom_band_days"`
}

type paramPack struct {
	SpawnPoint       quant.SpawnPoint `json:"spawn_point"`
	Cycle            CycleConfig      `json:"cycle_config"`
	StrategyConfig   quant.Chromosome `json:"cyclesig_btc_spot_config"`
	SigbalanceConfig quant.Chromosome `json:"sigbalance_btc_spot_config"`
	Chromosome       quant.Chromosome `json:"chromosome"`
}

var DefaultSpawnPoint = sigbalance.DefaultSpawnPoint

func DefaultCycleConfig() CycleConfig {
	return CycleConfig{
		AnchorBottomMS:      time.Date(2015, 1, 14, 0, 0, 0, 0, time.UTC).UnixMilli(),
		CycleLengthDays:     1434,
		BottomToTopDays:     1060,
		BottomToTopBandDays: 80,
		TopToBottomDays:     383,
		TopToBottomBandDays: 45,
	}
}

func DefaultParams() Params {
	return Params{
		Chromosome: quant.DefaultSeedChromosome,
		Cycle:      DefaultCycleConfig(),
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

	if pack.StrategyConfig != (quant.Chromosome{}) {
		params.Chromosome = quant.ClampChromosome(pack.StrategyConfig)
	} else if pack.SigbalanceConfig != (quant.Chromosome{}) {
		params.Chromosome = quant.ClampChromosome(pack.SigbalanceConfig)
	} else if pack.Chromosome != (quant.Chromosome{}) {
		params.Chromosome = quant.ClampChromosome(pack.Chromosome)
	}

	if pack.Cycle != (CycleConfig{}) {
		params.Cycle = NormalizeCycleConfig(pack.Cycle)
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
		Cycle:          NormalizeCycleConfig(params.Cycle),
		StrategyConfig: quant.ClampChromosome(params.Chromosome),
	}
	return json.Marshal(pack)
}

func NormalizeCycleConfig(config CycleConfig) CycleConfig {
	defaults := DefaultCycleConfig()
	if config.AnchorBottomMS == 0 {
		config.AnchorBottomMS = defaults.AnchorBottomMS
	}
	if config.CycleLengthDays <= 0 {
		config.CycleLengthDays = defaults.CycleLengthDays
	}
	if config.BottomToTopDays <= 0 {
		config.BottomToTopDays = defaults.BottomToTopDays
	}
	if config.TopToBottomDays <= 0 {
		config.TopToBottomDays = defaults.TopToBottomDays
	}
	if config.BottomToTopBandDays <= 0 {
		config.BottomToTopBandDays = defaults.BottomToTopBandDays
	}
	if config.TopToBottomBandDays <= 0 {
		config.TopToBottomBandDays = defaults.TopToBottomBandDays
	}
	if config.BottomToTopDays >= config.CycleLengthDays {
		config.BottomToTopDays = config.CycleLengthDays - 1
	}
	if config.TopToBottomDays >= config.CycleLengthDays {
		config.TopToBottomDays = defaults.TopToBottomDays
	}
	return config
}
