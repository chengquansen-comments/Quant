package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivotma"
)

type CyclePivotMAEvolvable struct{}

func NewCyclePivotMAEvolvable() EvolvableStrategy {
	return CyclePivotMAEvolvable{}
}

func (CyclePivotMAEvolvable) StrategyID() string {
	return cyclepivotma.StrategyID
}

var cyclepivotmaIntBounds = struct {
	TopBandDays        quant.IntBounds
	BottomBandDays     quant.IntBounds
	BottomLookbackN    quant.IntBounds
	BottomReversalN    quant.IntBounds
	TopExitN           quant.IntBounds
	FloatBreakoutN     quant.IntBounds
	TrendMAN           quant.IntBounds
	ExitMAN            quant.IntBounds
	ValueMAWeeks       quant.IntBounds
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
	TrendMAN:           quant.IntBounds{Min: 80, Max: 420},
	ExitMAN:            quant.IntBounds{Min: 60, Max: 320},
	ValueMAWeeks:       quant.IntBounds{Min: 80, Max: 260},
	VolN:               quant.IntBounds{Min: 10, Max: 60},
	FastEMAN:           quant.IntBounds{Min: 30, Max: 90},
	SlowEMAN:           quant.IntBounds{Min: 120, Max: 260},
	ConfirmBars:        quant.IntBounds{Min: 1, Max: 4},
	BottomCooldownBars: quant.IntBounds{Min: 0, Max: 30},
	TopCooldownBars:    quant.IntBounds{Min: 0, Max: 30},
}

var cyclepivotmaFloatBounds = struct {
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
	MABottomDiscountZ    quant.FloatBounds
	MARecoveryZ          quant.FloatBounds
	MATopBreakZ          quant.FloatBounds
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
	MABottomDiscountZ:    quant.FloatBounds{Min: 0.000, Max: 1.500},
	MARecoveryZ:          quant.FloatBounds{Min: 0.000, Max: 1.500},
	MATopBreakZ:          quant.FloatBounds{Min: 0.000, Max: 2.000},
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

func (CyclePivotMAEvolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	base := cyclepivotma.DefaultConfig()
	base.TopBandDays = sampleInt(rng, cyclepivotmaIntBounds.TopBandDays)
	base.BottomBandDays = sampleInt(rng, cyclepivotmaIntBounds.BottomBandDays)
	base.BottomLookbackN = sampleInt(rng, cyclepivotmaIntBounds.BottomLookbackN)
	base.BottomReversalN = sampleInt(rng, cyclepivotmaIntBounds.BottomReversalN)
	base.TopExitN = sampleInt(rng, cyclepivotmaIntBounds.TopExitN)
	base.FloatBreakoutN = sampleInt(rng, cyclepivotmaIntBounds.FloatBreakoutN)
	base.TrendMAN = sampleInt(rng, cyclepivotmaIntBounds.TrendMAN)
	base.ExitMAN = sampleInt(rng, cyclepivotmaIntBounds.ExitMAN)
	base.ValueMAWeeks = sampleInt(rng, cyclepivotmaIntBounds.ValueMAWeeks)
	base.VolN = sampleInt(rng, cyclepivotmaIntBounds.VolN)
	base.FastEMAN = sampleInt(rng, cyclepivotmaIntBounds.FastEMAN)
	base.SlowEMAN = sampleInt(rng, cyclepivotmaIntBounds.SlowEMAN)
	base.ConfirmBars = sampleInt(rng, cyclepivotmaIntBounds.ConfirmBars)
	base.BottomCooldownBars = sampleInt(rng, cyclepivotmaIntBounds.BottomCooldownBars)
	base.TopCooldownBars = sampleInt(rng, cyclepivotmaIntBounds.TopCooldownBars)
	base.SigmaFloor = sampleFloat(rng, cyclepivotmaFloatBounds.SigmaFloor)
	base.BottomScoreThreshold = sampleFloat(rng, cyclepivotmaFloatBounds.BottomScoreThreshold)
	base.TopScoreThreshold = sampleFloat(rng, cyclepivotmaFloatBounds.TopScoreThreshold)
	base.BottomDiscountZ = sampleFloat(rng, cyclepivotmaFloatBounds.BottomDiscountZ)
	base.BottomReversalZ = sampleFloat(rng, cyclepivotmaFloatBounds.BottomReversalZ)
	base.BottomFailPct = sampleFloat(rng, cyclepivotmaFloatBounds.BottomFailPct)
	base.TopDrawdownPct = sampleFloat(rng, cyclepivotmaFloatBounds.TopDrawdownPct)
	base.TopReentryPct = sampleFloat(rng, cyclepivotmaFloatBounds.TopReentryPct)
	base.FloatBreakoutZ = sampleFloat(rng, cyclepivotmaFloatBounds.FloatBreakoutZ)
	base.FloatWeaknessZ = sampleFloat(rng, cyclepivotmaFloatBounds.FloatWeaknessZ)
	base.MABottomDiscountZ = sampleFloat(rng, cyclepivotmaFloatBounds.MABottomDiscountZ)
	base.MARecoveryZ = sampleFloat(rng, cyclepivotmaFloatBounds.MARecoveryZ)
	base.MATopBreakZ = sampleFloat(rng, cyclepivotmaFloatBounds.MATopBreakZ)
	base.HoldWeight = sampleFloat(rng, cyclepivotmaFloatBounds.HoldWeight)
	base.BottomProbeWeight = sampleFloat(rng, cyclepivotmaFloatBounds.BottomProbeWeight)
	base.BottomConfirmWeight = sampleFloat(rng, cyclepivotmaFloatBounds.BottomConfirmWeight)
	base.BottomRetryWeight = sampleFloat(rng, cyclepivotmaFloatBounds.BottomRetryWeight)
	base.TopEscapeWeight = sampleFloat(rng, cyclepivotmaFloatBounds.TopEscapeWeight)
	base.TopReentryWeight = sampleFloat(rng, cyclepivotmaFloatBounds.TopReentryWeight)
	base.FloatOverlayWeight = sampleFloat(rng, cyclepivotmaFloatBounds.FloatOverlayWeight)
	base.MaxWeightCap = sampleFloat(rng, cyclepivotmaFloatBounds.MaxWeightCap)
	base.RebalanceBand = sampleFloat(rng, cyclepivotmaFloatBounds.RebalanceBand)
	base.MaxWeightStep = sampleFloat(rng, cyclepivotmaFloatBounds.MaxWeightStep)
	return cyclepivotma.ClampConfig(base)
}

func (CyclePivotMAEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toCyclePivotMAConfig(gene)
	c.TopBandDays = mutateInt(rng, c.TopBandDays, cyclepivotmaIntBounds.TopBandDays, prob, scale)
	c.BottomBandDays = mutateInt(rng, c.BottomBandDays, cyclepivotmaIntBounds.BottomBandDays, prob, scale)
	c.BottomLookbackN = mutateInt(rng, c.BottomLookbackN, cyclepivotmaIntBounds.BottomLookbackN, prob, scale)
	c.BottomReversalN = mutateInt(rng, c.BottomReversalN, cyclepivotmaIntBounds.BottomReversalN, prob, scale)
	c.TopExitN = mutateInt(rng, c.TopExitN, cyclepivotmaIntBounds.TopExitN, prob, scale)
	c.FloatBreakoutN = mutateInt(rng, c.FloatBreakoutN, cyclepivotmaIntBounds.FloatBreakoutN, prob, scale)
	c.TrendMAN = mutateInt(rng, c.TrendMAN, cyclepivotmaIntBounds.TrendMAN, prob, scale)
	c.ExitMAN = mutateInt(rng, c.ExitMAN, cyclepivotmaIntBounds.ExitMAN, prob, scale)
	c.ValueMAWeeks = mutateInt(rng, c.ValueMAWeeks, cyclepivotmaIntBounds.ValueMAWeeks, prob, scale)
	c.VolN = mutateInt(rng, c.VolN, cyclepivotmaIntBounds.VolN, prob, scale)
	c.FastEMAN = mutateInt(rng, c.FastEMAN, cyclepivotmaIntBounds.FastEMAN, prob, scale)
	c.SlowEMAN = mutateInt(rng, c.SlowEMAN, cyclepivotmaIntBounds.SlowEMAN, prob, scale)
	c.ConfirmBars = mutateInt(rng, c.ConfirmBars, cyclepivotmaIntBounds.ConfirmBars, prob, scale)
	c.BottomCooldownBars = mutateInt(rng, c.BottomCooldownBars, cyclepivotmaIntBounds.BottomCooldownBars, prob, scale)
	c.TopCooldownBars = mutateInt(rng, c.TopCooldownBars, cyclepivotmaIntBounds.TopCooldownBars, prob, scale)
	c.SigmaFloor = mutateFloat(rng, c.SigmaFloor, cyclepivotmaFloatBounds.SigmaFloor, prob, scale)
	c.BottomScoreThreshold = mutateFloat(rng, c.BottomScoreThreshold, cyclepivotmaFloatBounds.BottomScoreThreshold, prob, scale)
	c.TopScoreThreshold = mutateFloat(rng, c.TopScoreThreshold, cyclepivotmaFloatBounds.TopScoreThreshold, prob, scale)
	c.BottomDiscountZ = mutateFloat(rng, c.BottomDiscountZ, cyclepivotmaFloatBounds.BottomDiscountZ, prob, scale)
	c.BottomReversalZ = mutateFloat(rng, c.BottomReversalZ, cyclepivotmaFloatBounds.BottomReversalZ, prob, scale)
	c.BottomFailPct = mutateFloat(rng, c.BottomFailPct, cyclepivotmaFloatBounds.BottomFailPct, prob, scale)
	c.TopDrawdownPct = mutateFloat(rng, c.TopDrawdownPct, cyclepivotmaFloatBounds.TopDrawdownPct, prob, scale)
	c.TopReentryPct = mutateFloat(rng, c.TopReentryPct, cyclepivotmaFloatBounds.TopReentryPct, prob, scale)
	c.FloatBreakoutZ = mutateFloat(rng, c.FloatBreakoutZ, cyclepivotmaFloatBounds.FloatBreakoutZ, prob, scale)
	c.FloatWeaknessZ = mutateFloat(rng, c.FloatWeaknessZ, cyclepivotmaFloatBounds.FloatWeaknessZ, prob, scale)
	c.MABottomDiscountZ = mutateFloat(rng, c.MABottomDiscountZ, cyclepivotmaFloatBounds.MABottomDiscountZ, prob, scale)
	c.MARecoveryZ = mutateFloat(rng, c.MARecoveryZ, cyclepivotmaFloatBounds.MARecoveryZ, prob, scale)
	c.MATopBreakZ = mutateFloat(rng, c.MATopBreakZ, cyclepivotmaFloatBounds.MATopBreakZ, prob, scale)
	c.HoldWeight = mutateFloat(rng, c.HoldWeight, cyclepivotmaFloatBounds.HoldWeight, prob, scale)
	c.BottomProbeWeight = mutateFloat(rng, c.BottomProbeWeight, cyclepivotmaFloatBounds.BottomProbeWeight, prob, scale)
	c.BottomConfirmWeight = mutateFloat(rng, c.BottomConfirmWeight, cyclepivotmaFloatBounds.BottomConfirmWeight, prob, scale)
	c.BottomRetryWeight = mutateFloat(rng, c.BottomRetryWeight, cyclepivotmaFloatBounds.BottomRetryWeight, prob, scale)
	c.TopEscapeWeight = mutateFloat(rng, c.TopEscapeWeight, cyclepivotmaFloatBounds.TopEscapeWeight, prob, scale)
	c.TopReentryWeight = mutateFloat(rng, c.TopReentryWeight, cyclepivotmaFloatBounds.TopReentryWeight, prob, scale)
	c.FloatOverlayWeight = mutateFloat(rng, c.FloatOverlayWeight, cyclepivotmaFloatBounds.FloatOverlayWeight, prob, scale)
	c.MaxWeightCap = mutateFloat(rng, c.MaxWeightCap, cyclepivotmaFloatBounds.MaxWeightCap, prob, scale)
	c.RebalanceBand = mutateFloat(rng, c.RebalanceBand, cyclepivotmaFloatBounds.RebalanceBand, prob, scale)
	c.MaxWeightStep = mutateFloat(rng, c.MaxWeightStep, cyclepivotmaFloatBounds.MaxWeightStep, prob, scale)
	return cyclepivotma.ClampConfig(c)
}

func (CyclePivotMAEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toCyclePivotMAConfig(parentA)
	b := toCyclePivotMAConfig(parentB)
	child := cyclepivotma.DefaultConfig()
	child.TopBandDays = pickInt(rng, a.TopBandDays, b.TopBandDays)
	child.BottomBandDays = pickInt(rng, a.BottomBandDays, b.BottomBandDays)
	child.BottomLookbackN = pickInt(rng, a.BottomLookbackN, b.BottomLookbackN)
	child.BottomReversalN = pickInt(rng, a.BottomReversalN, b.BottomReversalN)
	child.TopExitN = pickInt(rng, a.TopExitN, b.TopExitN)
	child.FloatBreakoutN = pickInt(rng, a.FloatBreakoutN, b.FloatBreakoutN)
	child.TrendMAN = pickInt(rng, a.TrendMAN, b.TrendMAN)
	child.ExitMAN = pickInt(rng, a.ExitMAN, b.ExitMAN)
	child.ValueMAWeeks = pickInt(rng, a.ValueMAWeeks, b.ValueMAWeeks)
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
	child.MABottomDiscountZ = pickFloat(rng, a.MABottomDiscountZ, b.MABottomDiscountZ)
	child.MARecoveryZ = pickFloat(rng, a.MARecoveryZ, b.MARecoveryZ)
	child.MATopBreakZ = pickFloat(rng, a.MATopBreakZ, b.MATopBreakZ)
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
	return cyclepivotma.ClampConfig(child)
}

func (CyclePivotMAEvolvable) Fingerprint(gene Gene) string {
	c := toCyclePivotMAConfig(gene)
	hasher := fnv.New64a()
	writeInt(hasher, int64(c.TopBandDays))
	writeInt(hasher, int64(c.BottomBandDays))
	writeInt(hasher, int64(c.BottomLookbackN))
	writeInt(hasher, int64(c.BottomReversalN))
	writeInt(hasher, int64(c.TopExitN))
	writeInt(hasher, int64(c.FloatBreakoutN))
	writeInt(hasher, int64(c.TrendMAN))
	writeInt(hasher, int64(c.ExitMAN))
	writeInt(hasher, int64(c.ValueMAWeeks))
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
	writeQuantizedFloat(hasher, c.MABottomDiscountZ)
	writeQuantizedFloat(hasher, c.MARecoveryZ)
	writeQuantizedFloat(hasher, c.MATopBreakZ)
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

func (e CyclePivotMAEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := cyclepivotma.Params{
		Config:     toCyclePivotMAConfig(gene),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindowsWithProfile(ctx, e.StrategyID(), fingerprint, plan, cyclePivotMALogUtilityScoringProfile(), func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunCyclePivotMAWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (CyclePivotMAEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return cyclepivotma.DefaultConfig()
	}
	params, err := cyclepivotma.DecodeParams(raw)
	if err != nil {
		return cyclepivotma.DefaultConfig()
	}
	return cyclepivotma.ClampConfig(params.Config)
}

func (CyclePivotMAEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := cyclepivotma.DefaultParams()
	params.Config = toCyclePivotMAConfig(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return cyclepivotma.EncodeParams(params)
}

func toCyclePivotMAConfig(gene Gene) cyclepivotma.Config {
	c, ok := gene.(cyclepivotma.Config)
	if !ok {
		return cyclepivotma.DefaultConfig()
	}
	return cyclepivotma.ClampConfig(c)
}
