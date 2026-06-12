package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/researchspot"
	"quantsaas/internal/strategies/trendvol"
)

type TrendvolEvolvable struct {
	strategyID string
}

func NewTrendvolEvolvable() EvolvableStrategy {
	return TrendvolEvolvable{strategyID: trendvol.StrategyID}
}

func NewResearchSpotTrendvolEvolvable(strategyID string) EvolvableStrategy {
	return TrendvolEvolvable{strategyID: strategyID}
}

func (e TrendvolEvolvable) StrategyID() string {
	if e.strategyID == "" {
		return trendvol.StrategyID
	}
	return e.strategyID
}

var trendvolIntBounds = struct {
	FastN     quant.IntBounds
	SlowN     quant.IntBounds
	VolN      quant.IntBounds
	VolShortN quant.IntBounds
	VolLongN  quant.IntBounds
}{
	FastN:     quant.IntBounds{Min: 5, Max: 80},
	SlowN:     quant.IntBounds{Min: 50, Max: 300},
	VolN:      quant.IntBounds{Min: 10, Max: 120},
	VolShortN: quant.IntBounds{Min: 5, Max: 60},
	VolLongN:  quant.IntBounds{Min: 30, Max: 240},
}

var trendvolFloatBounds = struct {
	SigmaFloor      quant.FloatBounds
	SigmaTarget     quant.FloatBounds
	TrendActivation quant.FloatBounds
	SigmoidK        quant.FloatBounds
	VolRatioCut     quant.FloatBounds
	CrashWeightCap  quant.FloatBounds
	MaxWeightCap    quant.FloatBounds
	RebalanceBand   quant.FloatBounds
	MaxWeightStep   quant.FloatBounds
}{
	SigmaFloor:      quant.FloatBounds{Min: 0.001, Max: 0.150},
	SigmaTarget:     quant.FloatBounds{Min: 0.005, Max: 0.200},
	TrendActivation: quant.FloatBounds{Min: -1.000, Max: 2.000},
	SigmoidK:        quant.FloatBounds{Min: 0.300, Max: 8.000},
	VolRatioCut:     quant.FloatBounds{Min: 1.100, Max: 5.000},
	CrashWeightCap:  quant.FloatBounds{Min: 0.000, Max: 0.500},
	MaxWeightCap:    quant.FloatBounds{Min: 0.100, Max: 1.000},
	RebalanceBand:   quant.FloatBounds{Min: 0.005, Max: 0.200},
	MaxWeightStep:   quant.FloatBounds{Min: 0.010, Max: 0.500},
}

func (TrendvolEvolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	return trendvol.ClampConfig(trendvol.Config{
		FastN:           sampleInt(rng, trendvolIntBounds.FastN),
		SlowN:           sampleInt(rng, trendvolIntBounds.SlowN),
		VolN:            sampleInt(rng, trendvolIntBounds.VolN),
		VolShortN:       sampleInt(rng, trendvolIntBounds.VolShortN),
		VolLongN:        sampleInt(rng, trendvolIntBounds.VolLongN),
		SigmaFloor:      sampleFloat(rng, trendvolFloatBounds.SigmaFloor),
		SigmaTarget:     sampleFloat(rng, trendvolFloatBounds.SigmaTarget),
		TrendActivation: sampleFloat(rng, trendvolFloatBounds.TrendActivation),
		SigmoidK:        sampleFloat(rng, trendvolFloatBounds.SigmoidK),
		VolRatioCut:     sampleFloat(rng, trendvolFloatBounds.VolRatioCut),
		CrashWeightCap:  sampleFloat(rng, trendvolFloatBounds.CrashWeightCap),
		MaxWeightCap:    sampleFloat(rng, trendvolFloatBounds.MaxWeightCap),
		RebalanceBand:   sampleFloat(rng, trendvolFloatBounds.RebalanceBand),
		MaxWeightStep:   sampleFloat(rng, trendvolFloatBounds.MaxWeightStep),
	})
}

func (TrendvolEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toTrendvolConfig(gene)

	c.FastN = mutateInt(rng, c.FastN, trendvolIntBounds.FastN, prob, scale)
	c.SlowN = mutateInt(rng, c.SlowN, trendvolIntBounds.SlowN, prob, scale)
	c.VolN = mutateInt(rng, c.VolN, trendvolIntBounds.VolN, prob, scale)
	c.VolShortN = mutateInt(rng, c.VolShortN, trendvolIntBounds.VolShortN, prob, scale)
	c.VolLongN = mutateInt(rng, c.VolLongN, trendvolIntBounds.VolLongN, prob, scale)
	c.SigmaFloor = mutateFloat(rng, c.SigmaFloor, trendvolFloatBounds.SigmaFloor, prob, scale)
	c.SigmaTarget = mutateFloat(rng, c.SigmaTarget, trendvolFloatBounds.SigmaTarget, prob, scale)
	c.TrendActivation = mutateFloat(rng, c.TrendActivation, trendvolFloatBounds.TrendActivation, prob, scale)
	c.SigmoidK = mutateFloat(rng, c.SigmoidK, trendvolFloatBounds.SigmoidK, prob, scale)
	c.VolRatioCut = mutateFloat(rng, c.VolRatioCut, trendvolFloatBounds.VolRatioCut, prob, scale)
	c.CrashWeightCap = mutateFloat(rng, c.CrashWeightCap, trendvolFloatBounds.CrashWeightCap, prob, scale)
	c.MaxWeightCap = mutateFloat(rng, c.MaxWeightCap, trendvolFloatBounds.MaxWeightCap, prob, scale)
	c.RebalanceBand = mutateFloat(rng, c.RebalanceBand, trendvolFloatBounds.RebalanceBand, prob, scale)
	c.MaxWeightStep = mutateFloat(rng, c.MaxWeightStep, trendvolFloatBounds.MaxWeightStep, prob, scale)

	return trendvol.ClampConfig(c)
}

func (TrendvolEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toTrendvolConfig(parentA)
	b := toTrendvolConfig(parentB)

	return trendvol.ClampConfig(trendvol.Config{
		FastN:           pickInt(rng, a.FastN, b.FastN),
		SlowN:           pickInt(rng, a.SlowN, b.SlowN),
		VolN:            pickInt(rng, a.VolN, b.VolN),
		VolShortN:       pickInt(rng, a.VolShortN, b.VolShortN),
		VolLongN:        pickInt(rng, a.VolLongN, b.VolLongN),
		SigmaFloor:      pickFloat(rng, a.SigmaFloor, b.SigmaFloor),
		SigmaTarget:     pickFloat(rng, a.SigmaTarget, b.SigmaTarget),
		TrendActivation: pickFloat(rng, a.TrendActivation, b.TrendActivation),
		SigmoidK:        pickFloat(rng, a.SigmoidK, b.SigmoidK),
		VolRatioCut:     pickFloat(rng, a.VolRatioCut, b.VolRatioCut),
		CrashWeightCap:  pickFloat(rng, a.CrashWeightCap, b.CrashWeightCap),
		MaxWeightCap:    pickFloat(rng, a.MaxWeightCap, b.MaxWeightCap),
		RebalanceBand:   pickFloat(rng, a.RebalanceBand, b.RebalanceBand),
		MaxWeightStep:   pickFloat(rng, a.MaxWeightStep, b.MaxWeightStep),
	})
}

func (TrendvolEvolvable) Fingerprint(gene Gene) string {
	c := toTrendvolConfig(gene)
	hasher := fnv.New64a()

	writeInt(hasher, int64(c.FastN))
	writeInt(hasher, int64(c.SlowN))
	writeInt(hasher, int64(c.VolN))
	writeInt(hasher, int64(c.VolShortN))
	writeInt(hasher, int64(c.VolLongN))
	writeQuantizedFloat(hasher, c.SigmaFloor)
	writeQuantizedFloat(hasher, c.SigmaTarget)
	writeQuantizedFloat(hasher, c.TrendActivation)
	writeQuantizedFloat(hasher, c.SigmoidK)
	writeQuantizedFloat(hasher, c.VolRatioCut)
	writeQuantizedFloat(hasher, c.CrashWeightCap)
	writeQuantizedFloat(hasher, c.MaxWeightCap)
	writeQuantizedFloat(hasher, c.RebalanceBand)
	writeQuantizedFloat(hasher, c.MaxWeightStep)

	return hashString(hasher.Sum64())
}

func (e TrendvolEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := trendvol.Params{
		Config:     toTrendvolConfig(gene),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindows(ctx, e.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunTrendvolWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (e TrendvolEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return defaultTrendvolConfigForStrategy(e.StrategyID())
	}
	params, err := decodeTrendvolParamsForStrategy(e.StrategyID(), raw)
	if err != nil {
		return defaultTrendvolConfigForStrategy(e.StrategyID())
	}
	return trendvol.ClampConfig(params.Config)
}

func (e TrendvolEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := defaultTrendvolParamsForStrategy(e.StrategyID())
	params.Config = toTrendvolConfig(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return trendvol.EncodeParams(params)
}

func defaultTrendvolParamsForStrategy(strategyID string) trendvol.Params {
	if researchspot.IsStrategyID(strategyID) {
		return researchspot.DefaultTrendvolParams(strategyID)
	}
	return trendvol.DefaultParams()
}

func defaultTrendvolConfigForStrategy(strategyID string) trendvol.Config {
	return defaultTrendvolParamsForStrategy(strategyID).Config
}

func decodeTrendvolParamsForStrategy(strategyID string, raw []byte) (trendvol.Params, error) {
	if researchspot.IsStrategyID(strategyID) {
		return researchspot.DecodeTrendvolParams(strategyID, raw)
	}
	return trendvol.DecodeParams(raw)
}

func toTrendvolConfig(gene Gene) trendvol.Config {
	c, ok := gene.(trendvol.Config)
	if !ok {
		return trendvol.DefaultConfig()
	}
	return trendvol.ClampConfig(c)
}
