package cyclesigdonchian

import (
	"encoding/json"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclesig"
	"quantsaas/internal/strategies/donchian"
)

const strategyConfigKey = "cyclesig_donchian_btc_spot_config"

type Params struct {
	Chromosome quant.Chromosome     `json:"chromosome"`
	Donchian   donchian.Config      `json:"donchian_config"`
	Cycle      cyclesig.CycleConfig `json:"cycle_config"`
	SpawnPoint quant.SpawnPoint     `json:"spawn_point"`
}

type StrategyConfig struct {
	Chromosome quant.Chromosome `json:"chromosome"`
	Donchian   donchian.Config  `json:"donchian_config"`
}

type paramPack struct {
	SpawnPoint             quant.SpawnPoint     `json:"spawn_point"`
	Cycle                  cyclesig.CycleConfig `json:"cycle_config"`
	StrategyConfig         StrategyConfig       `json:"cyclesig_donchian_btc_spot_config"`
	SigbalanceConfig       quant.Chromosome     `json:"sigbalance_btc_spot_config"`
	CycleSigConfig         quant.Chromosome     `json:"cyclesig_btc_spot_config"`
	Chromosome             quant.Chromosome     `json:"chromosome"`
	DonchianStrategyConfig donchian.Config      `json:"donchian_btc_spot_config"`
	DonchianConfig         donchian.Config      `json:"donchian_config"`
	Config                 donchian.Config      `json:"config"`
}

var DefaultSpawnPoint = cyclesig.DefaultSpawnPoint

func DefaultParams() Params {
	return Params{
		Chromosome: quant.DefaultSeedChromosome,
		Donchian:   donchian.DefaultConfig(),
		Cycle:      cyclesig.DefaultCycleConfig(),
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

	switch {
	case pack.StrategyConfig.Chromosome != (quant.Chromosome{}):
		params.Chromosome = quant.ClampChromosome(pack.StrategyConfig.Chromosome)
	case pack.CycleSigConfig != (quant.Chromosome{}):
		params.Chromosome = quant.ClampChromosome(pack.CycleSigConfig)
	case pack.SigbalanceConfig != (quant.Chromosome{}):
		params.Chromosome = quant.ClampChromosome(pack.SigbalanceConfig)
	case pack.Chromosome != (quant.Chromosome{}):
		params.Chromosome = quant.ClampChromosome(pack.Chromosome)
	}

	switch {
	case pack.StrategyConfig.Donchian != (donchian.Config{}):
		params.Donchian = donchian.ClampConfig(pack.StrategyConfig.Donchian)
	case pack.DonchianStrategyConfig != (donchian.Config{}):
		params.Donchian = donchian.ClampConfig(pack.DonchianStrategyConfig)
	case pack.DonchianConfig != (donchian.Config{}):
		params.Donchian = donchian.ClampConfig(pack.DonchianConfig)
	case pack.Config != (donchian.Config{}):
		params.Donchian = donchian.ClampConfig(pack.Config)
	}

	if pack.Cycle != (cyclesig.CycleConfig{}) {
		params.Cycle = cyclesig.NormalizeCycleConfig(pack.Cycle)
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
		SpawnPoint: params.SpawnPoint,
		Cycle:      cyclesig.NormalizeCycleConfig(params.Cycle),
		StrategyConfig: StrategyConfig{
			Chromosome: quant.ClampChromosome(params.Chromosome),
			Donchian:   donchian.ClampConfig(params.Donchian),
		},
	}
	return json.Marshal(pack)
}
