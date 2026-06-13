package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivot"
)

type CyclePivotEvolvable struct{}

func NewCyclePivotEvolvable() EvolvableStrategy {
	return CyclePivotEvolvable{}
}

func (CyclePivotEvolvable) StrategyID() string {
	return cyclepivot.StrategyID
}

var cyclepivotIntBounds = struct {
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

var cyclepivotFloatBounds = struct {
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

func (CyclePivotEvolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	base := cyclepivot.DefaultConfig()
	base.TopBandDays = sampleInt(rng, cyclepivotIntBounds.TopBandDays)
	base.BottomBandDays = sampleInt(rng, cyclepivotIntBounds.BottomBandDays)
	base.BottomLookbackN = sampleInt(rng, cyclepivotIntBounds.BottomLookbackN)
	base.BottomReversalN = sampleInt(rng, cyclepivotIntBounds.BottomReversalN)
	base.TopExitN = sampleInt(rng, cyclepivotIntBounds.TopExitN)
	base.FloatBreakoutN = sampleInt(rng, cyclepivotIntBounds.FloatBreakoutN)
	base.VolN = sampleInt(rng, cyclepivotIntBounds.VolN)
	base.FastEMAN = sampleInt(rng, cyclepivotIntBounds.FastEMAN)
	base.SlowEMAN = sampleInt(rng, cyclepivotIntBounds.SlowEMAN)
	base.ConfirmBars = sampleInt(rng, cyclepivotIntBounds.ConfirmBars)
	base.BottomCooldownBars = sampleInt(rng, cyclepivotIntBounds.BottomCooldownBars)
	base.TopCooldownBars = sampleInt(rng, cyclepivotIntBounds.TopCooldownBars)
	base.SigmaFloor = sampleFloat(rng, cyclepivotFloatBounds.SigmaFloor)
	base.BottomScoreThreshold = sampleFloat(rng, cyclepivotFloatBounds.BottomScoreThreshold)
	base.TopScoreThreshold = sampleFloat(rng, cyclepivotFloatBounds.TopScoreThreshold)
	base.BottomDiscountZ = sampleFloat(rng, cyclepivotFloatBounds.BottomDiscountZ)
	base.BottomReversalZ = sampleFloat(rng, cyclepivotFloatBounds.BottomReversalZ)
	base.BottomFailPct = sampleFloat(rng, cyclepivotFloatBounds.BottomFailPct)
	base.TopDrawdownPct = sampleFloat(rng, cyclepivotFloatBounds.TopDrawdownPct)
	base.TopReentryPct = sampleFloat(rng, cyclepivotFloatBounds.TopReentryPct)
	base.FloatBreakoutZ = sampleFloat(rng, cyclepivotFloatBounds.FloatBreakoutZ)
	base.FloatWeaknessZ = sampleFloat(rng, cyclepivotFloatBounds.FloatWeaknessZ)
	base.HoldWeight = sampleFloat(rng, cyclepivotFloatBounds.HoldWeight)
	base.BottomProbeWeight = sampleFloat(rng, cyclepivotFloatBounds.BottomProbeWeight)
	base.BottomConfirmWeight = sampleFloat(rng, cyclepivotFloatBounds.BottomConfirmWeight)
	base.BottomRetryWeight = sampleFloat(rng, cyclepivotFloatBounds.BottomRetryWeight)
	base.TopEscapeWeight = sampleFloat(rng, cyclepivotFloatBounds.TopEscapeWeight)
	base.TopReentryWeight = sampleFloat(rng, cyclepivotFloatBounds.TopReentryWeight)
	base.FloatOverlayWeight = sampleFloat(rng, cyclepivotFloatBounds.FloatOverlayWeight)
	base.MaxWeightCap = sampleFloat(rng, cyclepivotFloatBounds.MaxWeightCap)
	base.RebalanceBand = sampleFloat(rng, cyclepivotFloatBounds.RebalanceBand)
	base.MaxWeightStep = sampleFloat(rng, cyclepivotFloatBounds.MaxWeightStep)
	return cyclepivot.ClampConfig(base)
}

func (CyclePivotEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toCyclePivotConfig(gene)
	c.TopBandDays = mutateInt(rng, c.TopBandDays, cyclepivotIntBounds.TopBandDays, prob, scale)
	c.BottomBandDays = mutateInt(rng, c.BottomBandDays, cyclepivotIntBounds.BottomBandDays, prob, scale)
	c.BottomLookbackN = mutateInt(rng, c.BottomLookbackN, cyclepivotIntBounds.BottomLookbackN, prob, scale)
	c.BottomReversalN = mutateInt(rng, c.BottomReversalN, cyclepivotIntBounds.BottomReversalN, prob, scale)
	c.TopExitN = mutateInt(rng, c.TopExitN, cyclepivotIntBounds.TopExitN, prob, scale)
	c.FloatBreakoutN = mutateInt(rng, c.FloatBreakoutN, cyclepivotIntBounds.FloatBreakoutN, prob, scale)
	c.VolN = mutateInt(rng, c.VolN, cyclepivotIntBounds.VolN, prob, scale)
	c.FastEMAN = mutateInt(rng, c.FastEMAN, cyclepivotIntBounds.FastEMAN, prob, scale)
	c.SlowEMAN = mutateInt(rng, c.SlowEMAN, cyclepivotIntBounds.SlowEMAN, prob, scale)
	c.ConfirmBars = mutateInt(rng, c.ConfirmBars, cyclepivotIntBounds.ConfirmBars, prob, scale)
	c.BottomCooldownBars = mutateInt(rng, c.BottomCooldownBars, cyclepivotIntBounds.BottomCooldownBars, prob, scale)
	c.TopCooldownBars = mutateInt(rng, c.TopCooldownBars, cyclepivotIntBounds.TopCooldownBars, prob, scale)
	c.SigmaFloor = mutateFloat(rng, c.SigmaFloor, cyclepivotFloatBounds.SigmaFloor, prob, scale)
	c.BottomScoreThreshold = mutateFloat(rng, c.BottomScoreThreshold, cyclepivotFloatBounds.BottomScoreThreshold, prob, scale)
	c.TopScoreThreshold = mutateFloat(rng, c.TopScoreThreshold, cyclepivotFloatBounds.TopScoreThreshold, prob, scale)
	c.BottomDiscountZ = mutateFloat(rng, c.BottomDiscountZ, cyclepivotFloatBounds.BottomDiscountZ, prob, scale)
	c.BottomReversalZ = mutateFloat(rng, c.BottomReversalZ, cyclepivotFloatBounds.BottomReversalZ, prob, scale)
	c.BottomFailPct = mutateFloat(rng, c.BottomFailPct, cyclepivotFloatBounds.BottomFailPct, prob, scale)
	c.TopDrawdownPct = mutateFloat(rng, c.TopDrawdownPct, cyclepivotFloatBounds.TopDrawdownPct, prob, scale)
	c.TopReentryPct = mutateFloat(rng, c.TopReentryPct, cyclepivotFloatBounds.TopReentryPct, prob, scale)
	c.FloatBreakoutZ = mutateFloat(rng, c.FloatBreakoutZ, cyclepivotFloatBounds.FloatBreakoutZ, prob, scale)
	c.FloatWeaknessZ = mutateFloat(rng, c.FloatWeaknessZ, cyclepivotFloatBounds.FloatWeaknessZ, prob, scale)
	c.HoldWeight = mutateFloat(rng, c.HoldWeight, cyclepivotFloatBounds.HoldWeight, prob, scale)
	c.BottomProbeWeight = mutateFloat(rng, c.BottomProbeWeight, cyclepivotFloatBounds.BottomProbeWeight, prob, scale)
	c.BottomConfirmWeight = mutateFloat(rng, c.BottomConfirmWeight, cyclepivotFloatBounds.BottomConfirmWeight, prob, scale)
	c.BottomRetryWeight = mutateFloat(rng, c.BottomRetryWeight, cyclepivotFloatBounds.BottomRetryWeight, prob, scale)
	c.TopEscapeWeight = mutateFloat(rng, c.TopEscapeWeight, cyclepivotFloatBounds.TopEscapeWeight, prob, scale)
	c.TopReentryWeight = mutateFloat(rng, c.TopReentryWeight, cyclepivotFloatBounds.TopReentryWeight, prob, scale)
	c.FloatOverlayWeight = mutateFloat(rng, c.FloatOverlayWeight, cyclepivotFloatBounds.FloatOverlayWeight, prob, scale)
	c.MaxWeightCap = mutateFloat(rng, c.MaxWeightCap, cyclepivotFloatBounds.MaxWeightCap, prob, scale)
	c.RebalanceBand = mutateFloat(rng, c.RebalanceBand, cyclepivotFloatBounds.RebalanceBand, prob, scale)
	c.MaxWeightStep = mutateFloat(rng, c.MaxWeightStep, cyclepivotFloatBounds.MaxWeightStep, prob, scale)
	return cyclepivot.ClampConfig(c)
}

func (CyclePivotEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toCyclePivotConfig(parentA)
	b := toCyclePivotConfig(parentB)
	child := cyclepivot.DefaultConfig()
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
	return cyclepivot.ClampConfig(child)
}

func (CyclePivotEvolvable) Fingerprint(gene Gene) string {
	c := toCyclePivotConfig(gene)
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

func (e CyclePivotEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := cyclepivot.Params{
		Config:     toCyclePivotConfig(gene),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindows(ctx, e.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunCyclePivotWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (CyclePivotEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return cyclepivot.DefaultConfig()
	}
	params, err := cyclepivot.DecodeParams(raw)
	if err != nil {
		return cyclepivot.DefaultConfig()
	}
	return cyclepivot.ClampConfig(params.Config)
}

func (CyclePivotEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := cyclepivot.DefaultParams()
	params.Config = toCyclePivotConfig(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return cyclepivot.EncodeParams(params)
}

func toCyclePivotConfig(gene Gene) cyclepivot.Config {
	c, ok := gene.(cyclepivot.Config)
	if !ok {
		return cyclepivot.DefaultConfig()
	}
	return cyclepivot.ClampConfig(c)
}
