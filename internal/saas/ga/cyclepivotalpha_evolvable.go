package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivotalpha"
)

type CyclePivotAlphaEvolvable struct{}

func NewCyclePivotAlphaEvolvable() EvolvableStrategy {
	return CyclePivotAlphaEvolvable{}
}

func (CyclePivotAlphaEvolvable) StrategyID() string {
	return cyclepivotalpha.StrategyID
}

var cyclepivotalphaIntBounds = struct {
	TopBandDays        quant.IntBounds
	BottomBandDays     quant.IntBounds
	BottomLookbackN    quant.IntBounds
	BottomReversalN    quant.IntBounds
	TopExitN           quant.IntBounds
	FloatBreakoutN     quant.IntBounds
	VolN               quant.IntBounds
	FastEMAN           quant.IntBounds
	SlowEMAN           quant.IntBounds
	ConfirmBars        quant.IntBounds
	BottomCooldownBars quant.IntBounds
	TopCooldownBars    quant.IntBounds
}{
	TopBandDays:        quant.IntBounds{Min: 160, Max: 320},
	BottomBandDays:     quant.IntBounds{Min: 160, Max: 320},
	BottomLookbackN:    quant.IntBounds{Min: 40, Max: 180},
	BottomReversalN:    quant.IntBounds{Min: 10, Max: 60},
	TopExitN:           quant.IntBounds{Min: 30, Max: 140},
	FloatBreakoutN:     quant.IntBounds{Min: 40, Max: 160},
	VolN:               quant.IntBounds{Min: 10, Max: 60},
	FastEMAN:           quant.IntBounds{Min: 30, Max: 90},
	SlowEMAN:           quant.IntBounds{Min: 120, Max: 260},
	ConfirmBars:        quant.IntBounds{Min: 1, Max: 4},
	BottomCooldownBars: quant.IntBounds{Min: 0, Max: 30},
	TopCooldownBars:    quant.IntBounds{Min: 0, Max: 30},
}

var cyclepivotalphaFloatBounds = struct {
	SigmaFloor           quant.FloatBounds
	BottomScoreThreshold quant.FloatBounds
	TopScoreThreshold    quant.FloatBounds
	BottomDiscountZ      quant.FloatBounds
	BottomReversalZ      quant.FloatBounds
	BottomFailPct        quant.FloatBounds
	TopDrawdownPct       quant.FloatBounds
	TopReentryPct        quant.FloatBounds
	FloatBreakoutZ       quant.FloatBounds
	FloatWeaknessZ       quant.FloatBounds
	HoldWeight           quant.FloatBounds
	BottomProbeWeight    quant.FloatBounds
	BottomConfirmWeight  quant.FloatBounds
	BottomRetryWeight    quant.FloatBounds
	TopEscapeWeight      quant.FloatBounds
	TopReentryWeight     quant.FloatBounds
	FloatOverlayWeight   quant.FloatBounds
	MaxWeightCap         quant.FloatBounds
	RebalanceBand        quant.FloatBounds
	MaxWeightStep        quant.FloatBounds
}{
	SigmaFloor:           quant.FloatBounds{Min: 0.001, Max: 0.080},
	BottomScoreThreshold: quant.FloatBounds{Min: 0.150, Max: 0.550},
	TopScoreThreshold:    quant.FloatBounds{Min: 0.150, Max: 0.550},
	BottomDiscountZ:      quant.FloatBounds{Min: 0.100, Max: 2.000},
	BottomReversalZ:      quant.FloatBounds{Min: 0.000, Max: 1.200},
	BottomFailPct:        quant.FloatBounds{Min: 0.080, Max: 0.350},
	TopDrawdownPct:       quant.FloatBounds{Min: 0.120, Max: 0.450},
	TopReentryPct:        quant.FloatBounds{Min: 0.050, Max: 0.250},
	FloatBreakoutZ:       quant.FloatBounds{Min: 0.000, Max: 1.200},
	FloatWeaknessZ:       quant.FloatBounds{Min: 0.000, Max: 1.200},
	HoldWeight:           quant.FloatBounds{Min: 0.550, Max: 0.950},
	BottomProbeWeight:    quant.FloatBounds{Min: 0.200, Max: 0.700},
	BottomConfirmWeight:  quant.FloatBounds{Min: 0.700, Max: 1.000},
	BottomRetryWeight:    quant.FloatBounds{Min: 0.000, Max: 0.250},
	TopEscapeWeight:      quant.FloatBounds{Min: 0.000, Max: 0.300},
	TopReentryWeight:     quant.FloatBounds{Min: 0.500, Max: 0.900},
	FloatOverlayWeight:   quant.FloatBounds{Min: 0.000, Max: 0.200},
	MaxWeightCap:         quant.FloatBounds{Min: 0.700, Max: 1.000},
	RebalanceBand:        quant.FloatBounds{Min: 0.010, Max: 0.080},
	MaxWeightStep:        quant.FloatBounds{Min: 0.200, Max: 0.900},
}

func (CyclePivotAlphaEvolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	base := cyclepivotalpha.DefaultConfig()
	base.TopBandDays = sampleInt(rng, cyclepivotalphaIntBounds.TopBandDays)
	base.BottomBandDays = sampleInt(rng, cyclepivotalphaIntBounds.BottomBandDays)
	base.BottomLookbackN = sampleInt(rng, cyclepivotalphaIntBounds.BottomLookbackN)
	base.BottomReversalN = sampleInt(rng, cyclepivotalphaIntBounds.BottomReversalN)
	base.TopExitN = sampleInt(rng, cyclepivotalphaIntBounds.TopExitN)
	base.FloatBreakoutN = sampleInt(rng, cyclepivotalphaIntBounds.FloatBreakoutN)
	base.VolN = sampleInt(rng, cyclepivotalphaIntBounds.VolN)
	base.FastEMAN = sampleInt(rng, cyclepivotalphaIntBounds.FastEMAN)
	base.SlowEMAN = sampleInt(rng, cyclepivotalphaIntBounds.SlowEMAN)
	base.ConfirmBars = sampleInt(rng, cyclepivotalphaIntBounds.ConfirmBars)
	base.BottomCooldownBars = sampleInt(rng, cyclepivotalphaIntBounds.BottomCooldownBars)
	base.TopCooldownBars = sampleInt(rng, cyclepivotalphaIntBounds.TopCooldownBars)
	base.SigmaFloor = sampleFloat(rng, cyclepivotalphaFloatBounds.SigmaFloor)
	base.BottomScoreThreshold = sampleFloat(rng, cyclepivotalphaFloatBounds.BottomScoreThreshold)
	base.TopScoreThreshold = sampleFloat(rng, cyclepivotalphaFloatBounds.TopScoreThreshold)
	base.BottomDiscountZ = sampleFloat(rng, cyclepivotalphaFloatBounds.BottomDiscountZ)
	base.BottomReversalZ = sampleFloat(rng, cyclepivotalphaFloatBounds.BottomReversalZ)
	base.BottomFailPct = sampleFloat(rng, cyclepivotalphaFloatBounds.BottomFailPct)
	base.TopDrawdownPct = sampleFloat(rng, cyclepivotalphaFloatBounds.TopDrawdownPct)
	base.TopReentryPct = sampleFloat(rng, cyclepivotalphaFloatBounds.TopReentryPct)
	base.FloatBreakoutZ = sampleFloat(rng, cyclepivotalphaFloatBounds.FloatBreakoutZ)
	base.FloatWeaknessZ = sampleFloat(rng, cyclepivotalphaFloatBounds.FloatWeaknessZ)
	base.HoldWeight = sampleFloat(rng, cyclepivotalphaFloatBounds.HoldWeight)
	base.BottomProbeWeight = sampleFloat(rng, cyclepivotalphaFloatBounds.BottomProbeWeight)
	base.BottomConfirmWeight = sampleFloat(rng, cyclepivotalphaFloatBounds.BottomConfirmWeight)
	base.BottomRetryWeight = sampleFloat(rng, cyclepivotalphaFloatBounds.BottomRetryWeight)
	base.TopEscapeWeight = sampleFloat(rng, cyclepivotalphaFloatBounds.TopEscapeWeight)
	base.TopReentryWeight = sampleFloat(rng, cyclepivotalphaFloatBounds.TopReentryWeight)
	base.FloatOverlayWeight = sampleFloat(rng, cyclepivotalphaFloatBounds.FloatOverlayWeight)
	base.MaxWeightCap = sampleFloat(rng, cyclepivotalphaFloatBounds.MaxWeightCap)
	base.RebalanceBand = sampleFloat(rng, cyclepivotalphaFloatBounds.RebalanceBand)
	base.MaxWeightStep = sampleFloat(rng, cyclepivotalphaFloatBounds.MaxWeightStep)
	return cyclepivotalpha.ClampConfig(base)
}

func (CyclePivotAlphaEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toCyclePivotAlphaConfig(gene)
	c.TopBandDays = mutateInt(rng, c.TopBandDays, cyclepivotalphaIntBounds.TopBandDays, prob, scale)
	c.BottomBandDays = mutateInt(rng, c.BottomBandDays, cyclepivotalphaIntBounds.BottomBandDays, prob, scale)
	c.BottomLookbackN = mutateInt(rng, c.BottomLookbackN, cyclepivotalphaIntBounds.BottomLookbackN, prob, scale)
	c.BottomReversalN = mutateInt(rng, c.BottomReversalN, cyclepivotalphaIntBounds.BottomReversalN, prob, scale)
	c.TopExitN = mutateInt(rng, c.TopExitN, cyclepivotalphaIntBounds.TopExitN, prob, scale)
	c.FloatBreakoutN = mutateInt(rng, c.FloatBreakoutN, cyclepivotalphaIntBounds.FloatBreakoutN, prob, scale)
	c.VolN = mutateInt(rng, c.VolN, cyclepivotalphaIntBounds.VolN, prob, scale)
	c.FastEMAN = mutateInt(rng, c.FastEMAN, cyclepivotalphaIntBounds.FastEMAN, prob, scale)
	c.SlowEMAN = mutateInt(rng, c.SlowEMAN, cyclepivotalphaIntBounds.SlowEMAN, prob, scale)
	c.ConfirmBars = mutateInt(rng, c.ConfirmBars, cyclepivotalphaIntBounds.ConfirmBars, prob, scale)
	c.BottomCooldownBars = mutateInt(rng, c.BottomCooldownBars, cyclepivotalphaIntBounds.BottomCooldownBars, prob, scale)
	c.TopCooldownBars = mutateInt(rng, c.TopCooldownBars, cyclepivotalphaIntBounds.TopCooldownBars, prob, scale)
	c.SigmaFloor = mutateFloat(rng, c.SigmaFloor, cyclepivotalphaFloatBounds.SigmaFloor, prob, scale)
	c.BottomScoreThreshold = mutateFloat(rng, c.BottomScoreThreshold, cyclepivotalphaFloatBounds.BottomScoreThreshold, prob, scale)
	c.TopScoreThreshold = mutateFloat(rng, c.TopScoreThreshold, cyclepivotalphaFloatBounds.TopScoreThreshold, prob, scale)
	c.BottomDiscountZ = mutateFloat(rng, c.BottomDiscountZ, cyclepivotalphaFloatBounds.BottomDiscountZ, prob, scale)
	c.BottomReversalZ = mutateFloat(rng, c.BottomReversalZ, cyclepivotalphaFloatBounds.BottomReversalZ, prob, scale)
	c.BottomFailPct = mutateFloat(rng, c.BottomFailPct, cyclepivotalphaFloatBounds.BottomFailPct, prob, scale)
	c.TopDrawdownPct = mutateFloat(rng, c.TopDrawdownPct, cyclepivotalphaFloatBounds.TopDrawdownPct, prob, scale)
	c.TopReentryPct = mutateFloat(rng, c.TopReentryPct, cyclepivotalphaFloatBounds.TopReentryPct, prob, scale)
	c.FloatBreakoutZ = mutateFloat(rng, c.FloatBreakoutZ, cyclepivotalphaFloatBounds.FloatBreakoutZ, prob, scale)
	c.FloatWeaknessZ = mutateFloat(rng, c.FloatWeaknessZ, cyclepivotalphaFloatBounds.FloatWeaknessZ, prob, scale)
	c.HoldWeight = mutateFloat(rng, c.HoldWeight, cyclepivotalphaFloatBounds.HoldWeight, prob, scale)
	c.BottomProbeWeight = mutateFloat(rng, c.BottomProbeWeight, cyclepivotalphaFloatBounds.BottomProbeWeight, prob, scale)
	c.BottomConfirmWeight = mutateFloat(rng, c.BottomConfirmWeight, cyclepivotalphaFloatBounds.BottomConfirmWeight, prob, scale)
	c.BottomRetryWeight = mutateFloat(rng, c.BottomRetryWeight, cyclepivotalphaFloatBounds.BottomRetryWeight, prob, scale)
	c.TopEscapeWeight = mutateFloat(rng, c.TopEscapeWeight, cyclepivotalphaFloatBounds.TopEscapeWeight, prob, scale)
	c.TopReentryWeight = mutateFloat(rng, c.TopReentryWeight, cyclepivotalphaFloatBounds.TopReentryWeight, prob, scale)
	c.FloatOverlayWeight = mutateFloat(rng, c.FloatOverlayWeight, cyclepivotalphaFloatBounds.FloatOverlayWeight, prob, scale)
	c.MaxWeightCap = mutateFloat(rng, c.MaxWeightCap, cyclepivotalphaFloatBounds.MaxWeightCap, prob, scale)
	c.RebalanceBand = mutateFloat(rng, c.RebalanceBand, cyclepivotalphaFloatBounds.RebalanceBand, prob, scale)
	c.MaxWeightStep = mutateFloat(rng, c.MaxWeightStep, cyclepivotalphaFloatBounds.MaxWeightStep, prob, scale)
	return cyclepivotalpha.ClampConfig(c)
}

func (CyclePivotAlphaEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toCyclePivotAlphaConfig(parentA)
	b := toCyclePivotAlphaConfig(parentB)
	child := cyclepivotalpha.DefaultConfig()
	child.TopBandDays = pickInt(rng, a.TopBandDays, b.TopBandDays)
	child.BottomBandDays = pickInt(rng, a.BottomBandDays, b.BottomBandDays)
	child.BottomLookbackN = pickInt(rng, a.BottomLookbackN, b.BottomLookbackN)
	child.BottomReversalN = pickInt(rng, a.BottomReversalN, b.BottomReversalN)
	child.TopExitN = pickInt(rng, a.TopExitN, b.TopExitN)
	child.FloatBreakoutN = pickInt(rng, a.FloatBreakoutN, b.FloatBreakoutN)
	child.VolN = pickInt(rng, a.VolN, b.VolN)
	child.FastEMAN = pickInt(rng, a.FastEMAN, b.FastEMAN)
	child.SlowEMAN = pickInt(rng, a.SlowEMAN, b.SlowEMAN)
	child.ConfirmBars = pickInt(rng, a.ConfirmBars, b.ConfirmBars)
	child.BottomCooldownBars = pickInt(rng, a.BottomCooldownBars, b.BottomCooldownBars)
	child.TopCooldownBars = pickInt(rng, a.TopCooldownBars, b.TopCooldownBars)
	child.SigmaFloor = pickFloat(rng, a.SigmaFloor, b.SigmaFloor)
	child.BottomScoreThreshold = pickFloat(rng, a.BottomScoreThreshold, b.BottomScoreThreshold)
	child.TopScoreThreshold = pickFloat(rng, a.TopScoreThreshold, b.TopScoreThreshold)
	child.BottomDiscountZ = pickFloat(rng, a.BottomDiscountZ, b.BottomDiscountZ)
	child.BottomReversalZ = pickFloat(rng, a.BottomReversalZ, b.BottomReversalZ)
	child.BottomFailPct = pickFloat(rng, a.BottomFailPct, b.BottomFailPct)
	child.TopDrawdownPct = pickFloat(rng, a.TopDrawdownPct, b.TopDrawdownPct)
	child.TopReentryPct = pickFloat(rng, a.TopReentryPct, b.TopReentryPct)
	child.FloatBreakoutZ = pickFloat(rng, a.FloatBreakoutZ, b.FloatBreakoutZ)
	child.FloatWeaknessZ = pickFloat(rng, a.FloatWeaknessZ, b.FloatWeaknessZ)
	child.HoldWeight = pickFloat(rng, a.HoldWeight, b.HoldWeight)
	child.BottomProbeWeight = pickFloat(rng, a.BottomProbeWeight, b.BottomProbeWeight)
	child.BottomConfirmWeight = pickFloat(rng, a.BottomConfirmWeight, b.BottomConfirmWeight)
	child.BottomRetryWeight = pickFloat(rng, a.BottomRetryWeight, b.BottomRetryWeight)
	child.TopEscapeWeight = pickFloat(rng, a.TopEscapeWeight, b.TopEscapeWeight)
	child.TopReentryWeight = pickFloat(rng, a.TopReentryWeight, b.TopReentryWeight)
	child.FloatOverlayWeight = pickFloat(rng, a.FloatOverlayWeight, b.FloatOverlayWeight)
	child.MaxWeightCap = pickFloat(rng, a.MaxWeightCap, b.MaxWeightCap)
	child.RebalanceBand = pickFloat(rng, a.RebalanceBand, b.RebalanceBand)
	child.MaxWeightStep = pickFloat(rng, a.MaxWeightStep, b.MaxWeightStep)
	return cyclepivotalpha.ClampConfig(child)
}

func (CyclePivotAlphaEvolvable) Fingerprint(gene Gene) string {
	c := toCyclePivotAlphaConfig(gene)
	hasher := fnv.New64a()
	writeInt(hasher, int64(c.TopBandDays))
	writeInt(hasher, int64(c.BottomBandDays))
	writeInt(hasher, int64(c.BottomLookbackN))
	writeInt(hasher, int64(c.BottomReversalN))
	writeInt(hasher, int64(c.TopExitN))
	writeInt(hasher, int64(c.FloatBreakoutN))
	writeInt(hasher, int64(c.VolN))
	writeInt(hasher, int64(c.FastEMAN))
	writeInt(hasher, int64(c.SlowEMAN))
	writeInt(hasher, int64(c.ConfirmBars))
	writeInt(hasher, int64(c.BottomCooldownBars))
	writeInt(hasher, int64(c.TopCooldownBars))
	writeQuantizedFloat(hasher, c.SigmaFloor)
	writeQuantizedFloat(hasher, c.BottomScoreThreshold)
	writeQuantizedFloat(hasher, c.TopScoreThreshold)
	writeQuantizedFloat(hasher, c.BottomDiscountZ)
	writeQuantizedFloat(hasher, c.BottomReversalZ)
	writeQuantizedFloat(hasher, c.BottomFailPct)
	writeQuantizedFloat(hasher, c.TopDrawdownPct)
	writeQuantizedFloat(hasher, c.TopReentryPct)
	writeQuantizedFloat(hasher, c.FloatBreakoutZ)
	writeQuantizedFloat(hasher, c.FloatWeaknessZ)
	writeQuantizedFloat(hasher, c.HoldWeight)
	writeQuantizedFloat(hasher, c.BottomProbeWeight)
	writeQuantizedFloat(hasher, c.BottomConfirmWeight)
	writeQuantizedFloat(hasher, c.BottomRetryWeight)
	writeQuantizedFloat(hasher, c.TopEscapeWeight)
	writeQuantizedFloat(hasher, c.TopReentryWeight)
	writeQuantizedFloat(hasher, c.FloatOverlayWeight)
	writeQuantizedFloat(hasher, c.MaxWeightCap)
	writeQuantizedFloat(hasher, c.RebalanceBand)
	writeQuantizedFloat(hasher, c.MaxWeightStep)
	return hashString(hasher.Sum64())
}

func (e CyclePivotAlphaEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := cyclepivotalpha.Params{
		Config:     toCyclePivotAlphaConfig(gene),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindows(ctx, e.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunCyclePivotAlphaWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (CyclePivotAlphaEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return cyclepivotalpha.DefaultConfig()
	}
	params, err := cyclepivotalpha.DecodeParams(raw)
	if err != nil {
		return cyclepivotalpha.DefaultConfig()
	}
	return cyclepivotalpha.ClampConfig(params.Config)
}

func (CyclePivotAlphaEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := cyclepivotalpha.DefaultParams()
	params.Config = toCyclePivotAlphaConfig(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return cyclepivotalpha.EncodeParams(params)
}

func toCyclePivotAlphaConfig(gene Gene) cyclepivotalpha.Config {
	c, ok := gene.(cyclepivotalpha.Config)
	if !ok {
		return cyclepivotalpha.DefaultConfig()
	}
	return cyclepivotalpha.ClampConfig(c)
}
