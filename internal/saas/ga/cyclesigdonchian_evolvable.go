package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclesig"
	"quantsaas/internal/strategies/cyclesigdonchian"
	"quantsaas/internal/strategies/donchian"
)

type CycleSigDonchianGene struct {
	Chromosome quant.Chromosome
	Donchian   donchian.Config
}

type CycleSigDonchianEvolvable struct{}

func NewCycleSigDonchianEvolvable() EvolvableStrategy {
	return CycleSigDonchianEvolvable{}
}

func (CycleSigDonchianEvolvable) StrategyID() string {
	return cyclesigdonchian.StrategyID
}

func (CycleSigDonchianEvolvable) Sample(rng *rand.Rand) Gene {
	return CycleSigDonchianGene{
		Chromosome: toChromosome(SigbalanceEvolvable{}.Sample(rng)),
		Donchian:   toDonchianConfig(DonchianEvolvable{}.Sample(rng)),
	}
}

func (CycleSigDonchianEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	g := toCycleSigDonchianGene(gene)
	return CycleSigDonchianGene{
		Chromosome: toChromosome(SigbalanceEvolvable{}.Mutate(g.Chromosome, prob, scale, rng)),
		Donchian:   toDonchianConfig(DonchianEvolvable{}.Mutate(g.Donchian, prob, scale, rng)),
	}
}

func (CycleSigDonchianEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	a := toCycleSigDonchianGene(parentA)
	b := toCycleSigDonchianGene(parentB)
	return CycleSigDonchianGene{
		Chromosome: toChromosome(SigbalanceEvolvable{}.Crossover(a.Chromosome, b.Chromosome, rng)),
		Donchian:   toDonchianConfig(DonchianEvolvable{}.Crossover(a.Donchian, b.Donchian, rng)),
	}
}

func (CycleSigDonchianEvolvable) Fingerprint(gene Gene) string {
	g := toCycleSigDonchianGene(gene)
	hasher := fnv.New64a()
	_, _ = hasher.Write([]byte(SigbalanceEvolvable{}.Fingerprint(g.Chromosome)))
	_, _ = hasher.Write([]byte{0})
	_, _ = hasher.Write([]byte(DonchianEvolvable{}.Fingerprint(g.Donchian)))
	return hashString(hasher.Sum64())
}

func (e CycleSigDonchianEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	g := toCycleSigDonchianGene(gene)
	params := cyclesigdonchian.Params{
		Chromosome: g.Chromosome,
		Donchian:   g.Donchian,
		Cycle:      cyclesig.DefaultCycleConfig(),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindows(ctx, e.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunCycleSigDonchianWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (CycleSigDonchianEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return defaultCycleSigDonchianGene()
	}
	params, err := cyclesigdonchian.DecodeParams(raw)
	if err != nil {
		return defaultCycleSigDonchianGene()
	}
	return CycleSigDonchianGene{
		Chromosome: quant.ClampChromosome(params.Chromosome),
		Donchian:   donchian.ClampConfig(params.Donchian),
	}
}

func (CycleSigDonchianEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	g := toCycleSigDonchianGene(gene)
	params := cyclesigdonchian.DefaultParams()
	params.Chromosome = g.Chromosome
	params.Donchian = g.Donchian
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return cyclesigdonchian.EncodeParams(params)
}

func toCycleSigDonchianGene(gene Gene) CycleSigDonchianGene {
	g, ok := gene.(CycleSigDonchianGene)
	if !ok {
		return defaultCycleSigDonchianGene()
	}
	return CycleSigDonchianGene{
		Chromosome: quant.ClampChromosome(g.Chromosome),
		Donchian:   donchian.ClampConfig(g.Donchian),
	}
}

func defaultCycleSigDonchianGene() CycleSigDonchianGene {
	return CycleSigDonchianGene{
		Chromosome: quant.DefaultSeedChromosome,
		Donchian:   donchian.DefaultConfig(),
	}
}
