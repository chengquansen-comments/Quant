package sigbalance

import (
	"encoding/json"

	"quantsaas/internal/quant"
)

const strategyConfigKey = "sigbalance_btc_spot_config"

type Params struct {
	Chromosome quant.Chromosome `json:"chromosome"`
	SpawnPoint quant.SpawnPoint `json:"spawn_point"`
}

type paramPack struct {
	SpawnPoint     quant.SpawnPoint `json:"spawn_point"`
	StrategyConfig quant.Chromosome `json:"sigbalance_btc_spot_config"`
	Chromosome     quant.Chromosome `json:"chromosome"`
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

func DefaultParams() Params {
	return Params{
		Chromosome: quant.DefaultSeedChromosome,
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
	} else if pack.Chromosome != (quant.Chromosome{}) {
		params.Chromosome = quant.ClampChromosome(pack.Chromosome)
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
		StrategyConfig: quant.ClampChromosome(params.Chromosome),
	}
	return json.Marshal(pack)
}
