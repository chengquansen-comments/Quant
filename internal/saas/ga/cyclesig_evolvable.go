package ga

import (
	"context"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclesig"
)

type CycleSigEvolvable struct{}

func NewCycleSigEvolvable() EvolvableStrategy {
	return CycleSigEvolvable{}
}

func (CycleSigEvolvable) StrategyID() string {
	return cyclesig.StrategyID
}

func (CycleSigEvolvable) Sample(rng *rand.Rand) Gene {
	return SigbalanceEvolvable{}.Sample(rng)
}

func (CycleSigEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	return SigbalanceEvolvable{}.Mutate(gene, prob, scale, rng)
}

func (CycleSigEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	return SigbalanceEvolvable{}.Crossover(parentA, parentB, rng)
}

func (CycleSigEvolvable) Fingerprint(gene Gene) string {
	return SigbalanceEvolvable{}.Fingerprint(gene)
}

func (e CycleSigEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := cyclesig.Params{
		Chromosome: toChromosome(gene),
		Cycle:      cyclesig.DefaultCycleConfig(),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindows(ctx, e.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunCycleSigWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (CycleSigEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return quant.DefaultSeedChromosome
	}
	params, err := cyclesig.DecodeParams(raw)
	if err != nil {
		return quant.DefaultSeedChromosome
	}
	return quant.ClampChromosome(params.Chromosome)
}

func (CycleSigEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := cyclesig.DefaultParams()
	params.Chromosome = toChromosome(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return cyclesig.EncodeParams(params)
}
