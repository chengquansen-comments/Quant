package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/donchian"
)

type DonchianEvolvable struct{}

func NewDonchianEvolvable() EvolvableStrategy {
	return DonchianEvolvable{}
}

func (DonchianEvolvable) StrategyID() string {
	return donchian.StrategyID
}

var donchianIntBounds = struct {
	EntryN       quant.IntBounds
	ExitN        quant.IntBounds
	ConfirmBars  quant.IntBounds
	VolN         quant.IntBounds
	CooldownBars quant.IntBounds
}{
	EntryN:       quant.IntBounds{Min: 20, Max: 250},
	ExitN:        quant.IntBounds{Min: 10, Max: 120},
	ConfirmBars:  quant.IntBounds{Min: 1, Max: 5},
	VolN:         quant.IntBounds{Min: 10, Max: 90},
	CooldownBars: quant.IntBounds{Min: 0, Max: 30},
}

var donchianFloatBounds = struct {
	SigmaFloor      quant.FloatBounds
	SigmaTarget     quant.FloatBounds
	StrengthScale   quant.FloatBounds
	BaseWeight      quant.FloatBounds
	CashWeight      quant.FloatBounds
	MaxWeightCap    quant.FloatBounds
	RebalanceBand   quant.FloatBounds
	MaxWeightStep   quant.FloatBounds
	BreakoutBufferZ quant.FloatBounds
}{
	SigmaFloor:      quant.FloatBounds{Min: 0.001, Max: 0.150},
	SigmaTarget:     quant.FloatBounds{Min: 0.005, Max: 0.200},
	StrengthScale:   quant.FloatBounds{Min: 0.050, Max: 0.800},
	BaseWeight:      quant.FloatBounds{Min: 0.000, Max: 0.500},
	CashWeight:      quant.FloatBounds{Min: 0.000, Max: 0.300},
	MaxWeightCap:    quant.FloatBounds{Min: 0.100, Max: 1.000},
	RebalanceBand:   quant.FloatBounds{Min: 0.005, Max: 0.200},
	MaxWeightStep:   quant.FloatBounds{Min: 0.010, Max: 0.500},
	BreakoutBufferZ: quant.FloatBounds{Min: 0.000, Max: 1.500},
}

func (DonchianEvolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	return donchian.ClampConfig(donchian.Config{
		EntryN:          sampleInt(rng, donchianIntBounds.EntryN),
		ExitN:           sampleInt(rng, donchianIntBounds.ExitN),
		ConfirmBars:     sampleInt(rng, donchianIntBounds.ConfirmBars),
		VolN:            sampleInt(rng, donchianIntBounds.VolN),
		CooldownBars:    sampleInt(rng, donchianIntBounds.CooldownBars),
		SigmaFloor:      sampleFloat(rng, donchianFloatBounds.SigmaFloor),
		SigmaTarget:     sampleFloat(rng, donchianFloatBounds.SigmaTarget),
		StrengthScale:   sampleFloat(rng, donchianFloatBounds.StrengthScale),
		BaseWeight:      sampleFloat(rng, donchianFloatBounds.BaseWeight),
		CashWeight:      sampleFloat(rng, donchianFloatBounds.CashWeight),
		MaxWeightCap:    sampleFloat(rng, donchianFloatBounds.MaxWeightCap),
		RebalanceBand:   sampleFloat(rng, donchianFloatBounds.RebalanceBand),
		MaxWeightStep:   sampleFloat(rng, donchianFloatBounds.MaxWeightStep),
		BreakoutBufferZ: sampleFloat(rng, donchianFloatBounds.BreakoutBufferZ),
	})
}

func (DonchianEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toDonchianConfig(gene)

	c.EntryN = mutateInt(rng, c.EntryN, donchianIntBounds.EntryN, prob, scale)
	c.ExitN = mutateInt(rng, c.ExitN, donchianIntBounds.ExitN, prob, scale)
	c.ConfirmBars = mutateInt(rng, c.ConfirmBars, donchianIntBounds.ConfirmBars, prob, scale)
	c.VolN = mutateInt(rng, c.VolN, donchianIntBounds.VolN, prob, scale)
	c.CooldownBars = mutateInt(rng, c.CooldownBars, donchianIntBounds.CooldownBars, prob, scale)
	c.SigmaFloor = mutateFloat(rng, c.SigmaFloor, donchianFloatBounds.SigmaFloor, prob, scale)
	c.SigmaTarget = mutateFloat(rng, c.SigmaTarget, donchianFloatBounds.SigmaTarget, prob, scale)
	c.StrengthScale = mutateFloat(rng, c.StrengthScale, donchianFloatBounds.StrengthScale, prob, scale)
	c.BaseWeight = mutateFloat(rng, c.BaseWeight, donchianFloatBounds.BaseWeight, prob, scale)
	c.CashWeight = mutateFloat(rng, c.CashWeight, donchianFloatBounds.CashWeight, prob, scale)
	c.MaxWeightCap = mutateFloat(rng, c.MaxWeightCap, donchianFloatBounds.MaxWeightCap, prob, scale)
	c.RebalanceBand = mutateFloat(rng, c.RebalanceBand, donchianFloatBounds.RebalanceBand, prob, scale)
	c.MaxWeightStep = mutateFloat(rng, c.MaxWeightStep, donchianFloatBounds.MaxWeightStep, prob, scale)
	c.BreakoutBufferZ = mutateFloat(rng, c.BreakoutBufferZ, donchianFloatBounds.BreakoutBufferZ, prob, scale)

	return donchian.ClampConfig(c)
}

func (DonchianEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toDonchianConfig(parentA)
	b := toDonchianConfig(parentB)

	return donchian.ClampConfig(donchian.Config{
		EntryN:          pickInt(rng, a.EntryN, b.EntryN),
		ExitN:           pickInt(rng, a.ExitN, b.ExitN),
		ConfirmBars:     pickInt(rng, a.ConfirmBars, b.ConfirmBars),
		VolN:            pickInt(rng, a.VolN, b.VolN),
		CooldownBars:    pickInt(rng, a.CooldownBars, b.CooldownBars),
		SigmaFloor:      pickFloat(rng, a.SigmaFloor, b.SigmaFloor),
		SigmaTarget:     pickFloat(rng, a.SigmaTarget, b.SigmaTarget),
		StrengthScale:   pickFloat(rng, a.StrengthScale, b.StrengthScale),
		BaseWeight:      pickFloat(rng, a.BaseWeight, b.BaseWeight),
		CashWeight:      pickFloat(rng, a.CashWeight, b.CashWeight),
		MaxWeightCap:    pickFloat(rng, a.MaxWeightCap, b.MaxWeightCap),
		RebalanceBand:   pickFloat(rng, a.RebalanceBand, b.RebalanceBand),
		MaxWeightStep:   pickFloat(rng, a.MaxWeightStep, b.MaxWeightStep),
		BreakoutBufferZ: pickFloat(rng, a.BreakoutBufferZ, b.BreakoutBufferZ),
	})
}

func (DonchianEvolvable) Fingerprint(gene Gene) string {
	c := toDonchianConfig(gene)
	hasher := fnv.New64a()

	writeInt(hasher, int64(c.EntryN))
	writeInt(hasher, int64(c.ExitN))
	writeInt(hasher, int64(c.ConfirmBars))
	writeInt(hasher, int64(c.VolN))
	writeInt(hasher, int64(c.CooldownBars))
	writeQuantizedFloat(hasher, c.SigmaFloor)
	writeQuantizedFloat(hasher, c.SigmaTarget)
	writeQuantizedFloat(hasher, c.StrengthScale)
	writeQuantizedFloat(hasher, c.BaseWeight)
	writeQuantizedFloat(hasher, c.CashWeight)
	writeQuantizedFloat(hasher, c.MaxWeightCap)
	writeQuantizedFloat(hasher, c.RebalanceBand)
	writeQuantizedFloat(hasher, c.MaxWeightStep)
	writeQuantizedFloat(hasher, c.BreakoutBufferZ)

	return hashString(hasher.Sum64())
}

func (DonchianEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := donchian.Params{
		Config:     toDonchianConfig(gene),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := DonchianEvolvable{}.Fingerprint(gene)
	return evaluatePlanWindows(ctx, DonchianEvolvable{}.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunDonchianWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (DonchianEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return donchian.DefaultConfig()
	}
	params, err := donchian.DecodeParams(raw)
	if err != nil {
		return donchian.DefaultConfig()
	}
	return donchian.ClampConfig(params.Config)
}

func (DonchianEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := donchian.DefaultParams()
	params.Config = toDonchianConfig(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return donchian.EncodeParams(params)
}

func toDonchianConfig(gene Gene) donchian.Config {
	c, ok := gene.(donchian.Config)
	if !ok {
		return donchian.DefaultConfig()
	}
	return donchian.ClampConfig(c)
}
