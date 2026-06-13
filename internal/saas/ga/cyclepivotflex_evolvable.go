package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivotflex"
)

type CyclePivotFlexEvolvable struct{}

func NewCyclePivotFlexEvolvable() EvolvableStrategy {
	return CyclePivotFlexEvolvable{}
}

func (CyclePivotFlexEvolvable) StrategyID() string {
	return cyclepivotflex.StrategyID
}

var cyclepivotflexIntBounds = struct {
	TopRiskBandDays    quant.IntBounds
	TopEscapeBandDays  quant.IntBounds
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
	TopRiskBandDays:    quant.IntBounds{Min: 260, Max: 420},
	TopEscapeBandDays:  quant.IntBounds{Min: 140, Max: 300},
	BottomBandDays:     quant.IntBounds{Min: 160, Max: 320},
	BottomLookbackN:    quant.IntBounds{Min: 40, Max: 180},
	BottomReversalN:    quant.IntBounds{Min: 10, Max: 60},
	TopExitN:           quant.IntBounds{Min: 14, Max: 120},
	FloatBreakoutN:     quant.IntBounds{Min: 40, Max: 160},
	VolN:               quant.IntBounds{Min: 10, Max: 60},
	FastEMAN:           quant.IntBounds{Min: 21, Max: 90},
	SlowEMAN:           quant.IntBounds{Min: 120, Max: 260},
	ConfirmBars:        quant.IntBounds{Min: 1, Max: 4},
	BottomCooldownBars: quant.IntBounds{Min: 3, Max: 30},
	TopCooldownBars:    quant.IntBounds{Min: 0, Max: 30},
}

var cyclepivotflexFloatBounds = struct {
	SigmaFloor             quant.FloatBounds
	BottomScoreThreshold   quant.FloatBounds
	TopScoreThreshold      quant.FloatBounds
	BottomDiscountZ        quant.FloatBounds
	BottomReversalZ        quant.FloatBounds
	BottomFailPct          quant.FloatBounds
	TopReentryPct          quant.FloatBounds
	FloatBreakoutZ         quant.FloatBounds
	FloatWeaknessZ         quant.FloatBounds
	DangerSoftDrawdownPct  quant.FloatBounds
	DangerHardDrawdownPct  quant.FloatBounds
	DangerChannelLog       quant.FloatBounds
	TopRiskWeight          quant.FloatBounds
	TopSoftPressure        quant.FloatBounds
	TopEscapePressure      quant.FloatBounds
	HoldWeight             quant.FloatBounds
	BottomProbeWeight      quant.FloatBounds
	BottomConfirmWeight    quant.FloatBounds
	BottomRetryWeight      quant.FloatBounds
	TopSoftWeight          quant.FloatBounds
	TopEscapeWeight        quant.FloatBounds
	TopSwingWeight         quant.FloatBounds
	TopReentryWeight       quant.FloatBounds
	TopReentryCapWhenRisky quant.FloatBounds
	TopHighRiskThreshold   quant.FloatBounds
	FloatOverlayWeight     quant.FloatBounds
	MaxWeightCap           quant.FloatBounds
	RebalanceBand          quant.FloatBounds
	MaxWeightStep          quant.FloatBounds
}{
	SigmaFloor:             quant.FloatBounds{Min: 0.001, Max: 0.080},
	BottomScoreThreshold:   quant.FloatBounds{Min: 0.150, Max: 0.550},
	TopScoreThreshold:      quant.FloatBounds{Min: 0.150, Max: 0.550},
	BottomDiscountZ:        quant.FloatBounds{Min: 0.100, Max: 2.000},
	BottomReversalZ:        quant.FloatBounds{Min: 0.000, Max: 1.200},
	BottomFailPct:          quant.FloatBounds{Min: 0.080, Max: 0.350},
	TopReentryPct:          quant.FloatBounds{Min: 0.050, Max: 0.250},
	FloatBreakoutZ:         quant.FloatBounds{Min: 0.000, Max: 1.200},
	FloatWeaknessZ:         quant.FloatBounds{Min: 0.000, Max: 1.200},
	DangerSoftDrawdownPct:  quant.FloatBounds{Min: 0.050, Max: 0.180},
	DangerHardDrawdownPct:  quant.FloatBounds{Min: 0.120, Max: 0.320},
	DangerChannelLog:       quant.FloatBounds{Min: 0.020, Max: 0.120},
	TopRiskWeight:          quant.FloatBounds{Min: 0.350, Max: 0.900},
	TopSoftPressure:        quant.FloatBounds{Min: 0.250, Max: 0.600},
	TopEscapePressure:      quant.FloatBounds{Min: 0.500, Max: 0.850},
	HoldWeight:             quant.FloatBounds{Min: 0.550, Max: 0.950},
	BottomProbeWeight:      quant.FloatBounds{Min: 0.200, Max: 0.700},
	BottomConfirmWeight:    quant.FloatBounds{Min: 0.700, Max: 1.000},
	BottomRetryWeight:      quant.FloatBounds{Min: 0.000, Max: 0.250},
	TopSoftWeight:          quant.FloatBounds{Min: 0.200, Max: 0.650},
	TopEscapeWeight:        quant.FloatBounds{Min: 0.000, Max: 0.200},
	TopSwingWeight:         quant.FloatBounds{Min: 0.050, Max: 0.250},
	TopReentryWeight:       quant.FloatBounds{Min: 0.500, Max: 0.900},
	TopReentryCapWhenRisky: quant.FloatBounds{Min: 0.150, Max: 0.450},
	TopHighRiskThreshold:   quant.FloatBounds{Min: 0.250, Max: 0.700},
	FloatOverlayWeight:     quant.FloatBounds{Min: 0.000, Max: 0.200},
	MaxWeightCap:           quant.FloatBounds{Min: 0.700, Max: 1.000},
	RebalanceBand:          quant.FloatBounds{Min: 0.010, Max: 0.080},
	MaxWeightStep:          quant.FloatBounds{Min: 0.200, Max: 0.900},
}

func (CyclePivotFlexEvolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	base := cyclepivotflex.DefaultConfig()
	base.TopRiskBandDays = sampleInt(rng, cyclepivotflexIntBounds.TopRiskBandDays)
	base.TopEscapeBandDays = sampleInt(rng, cyclepivotflexIntBounds.TopEscapeBandDays)
	base.BottomBandDays = sampleInt(rng, cyclepivotflexIntBounds.BottomBandDays)
	base.BottomLookbackN = sampleInt(rng, cyclepivotflexIntBounds.BottomLookbackN)
	base.BottomReversalN = sampleInt(rng, cyclepivotflexIntBounds.BottomReversalN)
	base.TopExitN = sampleInt(rng, cyclepivotflexIntBounds.TopExitN)
	base.FloatBreakoutN = sampleInt(rng, cyclepivotflexIntBounds.FloatBreakoutN)
	base.VolN = sampleInt(rng, cyclepivotflexIntBounds.VolN)
	base.FastEMAN = sampleInt(rng, cyclepivotflexIntBounds.FastEMAN)
	base.SlowEMAN = sampleInt(rng, cyclepivotflexIntBounds.SlowEMAN)
	base.ConfirmBars = sampleInt(rng, cyclepivotflexIntBounds.ConfirmBars)
	base.BottomCooldownBars = sampleInt(rng, cyclepivotflexIntBounds.BottomCooldownBars)
	base.TopCooldownBars = sampleInt(rng, cyclepivotflexIntBounds.TopCooldownBars)
	base.SigmaFloor = sampleFloat(rng, cyclepivotflexFloatBounds.SigmaFloor)
	base.BottomScoreThreshold = sampleFloat(rng, cyclepivotflexFloatBounds.BottomScoreThreshold)
	base.TopScoreThreshold = sampleFloat(rng, cyclepivotflexFloatBounds.TopScoreThreshold)
	base.BottomDiscountZ = sampleFloat(rng, cyclepivotflexFloatBounds.BottomDiscountZ)
	base.BottomReversalZ = sampleFloat(rng, cyclepivotflexFloatBounds.BottomReversalZ)
	base.BottomFailPct = sampleFloat(rng, cyclepivotflexFloatBounds.BottomFailPct)
	base.TopReentryPct = sampleFloat(rng, cyclepivotflexFloatBounds.TopReentryPct)
	base.FloatBreakoutZ = sampleFloat(rng, cyclepivotflexFloatBounds.FloatBreakoutZ)
	base.FloatWeaknessZ = sampleFloat(rng, cyclepivotflexFloatBounds.FloatWeaknessZ)
	base.DangerSoftDrawdownPct = sampleFloat(rng, cyclepivotflexFloatBounds.DangerSoftDrawdownPct)
	base.DangerHardDrawdownPct = sampleFloat(rng, cyclepivotflexFloatBounds.DangerHardDrawdownPct)
	base.DangerChannelLog = sampleFloat(rng, cyclepivotflexFloatBounds.DangerChannelLog)
	base.TopRiskWeight = sampleFloat(rng, cyclepivotflexFloatBounds.TopRiskWeight)
	base.TopSoftPressure = sampleFloat(rng, cyclepivotflexFloatBounds.TopSoftPressure)
	base.TopEscapePressure = sampleFloat(rng, cyclepivotflexFloatBounds.TopEscapePressure)
	base.HoldWeight = sampleFloat(rng, cyclepivotflexFloatBounds.HoldWeight)
	base.BottomProbeWeight = sampleFloat(rng, cyclepivotflexFloatBounds.BottomProbeWeight)
	base.BottomConfirmWeight = sampleFloat(rng, cyclepivotflexFloatBounds.BottomConfirmWeight)
	base.BottomRetryWeight = sampleFloat(rng, cyclepivotflexFloatBounds.BottomRetryWeight)
	base.TopSoftWeight = sampleFloat(rng, cyclepivotflexFloatBounds.TopSoftWeight)
	base.TopEscapeWeight = sampleFloat(rng, cyclepivotflexFloatBounds.TopEscapeWeight)
	base.TopSwingWeight = sampleFloat(rng, cyclepivotflexFloatBounds.TopSwingWeight)
	base.TopReentryWeight = sampleFloat(rng, cyclepivotflexFloatBounds.TopReentryWeight)
	base.TopReentryCapWhenRisky = sampleFloat(rng, cyclepivotflexFloatBounds.TopReentryCapWhenRisky)
	base.TopHighRiskThreshold = sampleFloat(rng, cyclepivotflexFloatBounds.TopHighRiskThreshold)
	base.FloatOverlayWeight = sampleFloat(rng, cyclepivotflexFloatBounds.FloatOverlayWeight)
	base.MaxWeightCap = sampleFloat(rng, cyclepivotflexFloatBounds.MaxWeightCap)
	base.RebalanceBand = sampleFloat(rng, cyclepivotflexFloatBounds.RebalanceBand)
	base.MaxWeightStep = sampleFloat(rng, cyclepivotflexFloatBounds.MaxWeightStep)
	return cyclepivotflex.ClampConfig(base)
}

func (CyclePivotFlexEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toCyclePivotFlexConfig(gene)
	c.TopRiskBandDays = mutateInt(rng, c.TopRiskBandDays, cyclepivotflexIntBounds.TopRiskBandDays, prob, scale)
	c.TopEscapeBandDays = mutateInt(rng, c.TopEscapeBandDays, cyclepivotflexIntBounds.TopEscapeBandDays, prob, scale)
	c.BottomBandDays = mutateInt(rng, c.BottomBandDays, cyclepivotflexIntBounds.BottomBandDays, prob, scale)
	c.BottomLookbackN = mutateInt(rng, c.BottomLookbackN, cyclepivotflexIntBounds.BottomLookbackN, prob, scale)
	c.BottomReversalN = mutateInt(rng, c.BottomReversalN, cyclepivotflexIntBounds.BottomReversalN, prob, scale)
	c.TopExitN = mutateInt(rng, c.TopExitN, cyclepivotflexIntBounds.TopExitN, prob, scale)
	c.FloatBreakoutN = mutateInt(rng, c.FloatBreakoutN, cyclepivotflexIntBounds.FloatBreakoutN, prob, scale)
	c.VolN = mutateInt(rng, c.VolN, cyclepivotflexIntBounds.VolN, prob, scale)
	c.FastEMAN = mutateInt(rng, c.FastEMAN, cyclepivotflexIntBounds.FastEMAN, prob, scale)
	c.SlowEMAN = mutateInt(rng, c.SlowEMAN, cyclepivotflexIntBounds.SlowEMAN, prob, scale)
	c.ConfirmBars = mutateInt(rng, c.ConfirmBars, cyclepivotflexIntBounds.ConfirmBars, prob, scale)
	c.BottomCooldownBars = mutateInt(rng, c.BottomCooldownBars, cyclepivotflexIntBounds.BottomCooldownBars, prob, scale)
	c.TopCooldownBars = mutateInt(rng, c.TopCooldownBars, cyclepivotflexIntBounds.TopCooldownBars, prob, scale)
	c.SigmaFloor = mutateFloat(rng, c.SigmaFloor, cyclepivotflexFloatBounds.SigmaFloor, prob, scale)
	c.BottomScoreThreshold = mutateFloat(rng, c.BottomScoreThreshold, cyclepivotflexFloatBounds.BottomScoreThreshold, prob, scale)
	c.TopScoreThreshold = mutateFloat(rng, c.TopScoreThreshold, cyclepivotflexFloatBounds.TopScoreThreshold, prob, scale)
	c.BottomDiscountZ = mutateFloat(rng, c.BottomDiscountZ, cyclepivotflexFloatBounds.BottomDiscountZ, prob, scale)
	c.BottomReversalZ = mutateFloat(rng, c.BottomReversalZ, cyclepivotflexFloatBounds.BottomReversalZ, prob, scale)
	c.BottomFailPct = mutateFloat(rng, c.BottomFailPct, cyclepivotflexFloatBounds.BottomFailPct, prob, scale)
	c.TopReentryPct = mutateFloat(rng, c.TopReentryPct, cyclepivotflexFloatBounds.TopReentryPct, prob, scale)
	c.FloatBreakoutZ = mutateFloat(rng, c.FloatBreakoutZ, cyclepivotflexFloatBounds.FloatBreakoutZ, prob, scale)
	c.FloatWeaknessZ = mutateFloat(rng, c.FloatWeaknessZ, cyclepivotflexFloatBounds.FloatWeaknessZ, prob, scale)
	c.DangerSoftDrawdownPct = mutateFloat(rng, c.DangerSoftDrawdownPct, cyclepivotflexFloatBounds.DangerSoftDrawdownPct, prob, scale)
	c.DangerHardDrawdownPct = mutateFloat(rng, c.DangerHardDrawdownPct, cyclepivotflexFloatBounds.DangerHardDrawdownPct, prob, scale)
	c.DangerChannelLog = mutateFloat(rng, c.DangerChannelLog, cyclepivotflexFloatBounds.DangerChannelLog, prob, scale)
	c.TopRiskWeight = mutateFloat(rng, c.TopRiskWeight, cyclepivotflexFloatBounds.TopRiskWeight, prob, scale)
	c.TopSoftPressure = mutateFloat(rng, c.TopSoftPressure, cyclepivotflexFloatBounds.TopSoftPressure, prob, scale)
	c.TopEscapePressure = mutateFloat(rng, c.TopEscapePressure, cyclepivotflexFloatBounds.TopEscapePressure, prob, scale)
	c.HoldWeight = mutateFloat(rng, c.HoldWeight, cyclepivotflexFloatBounds.HoldWeight, prob, scale)
	c.BottomProbeWeight = mutateFloat(rng, c.BottomProbeWeight, cyclepivotflexFloatBounds.BottomProbeWeight, prob, scale)
	c.BottomConfirmWeight = mutateFloat(rng, c.BottomConfirmWeight, cyclepivotflexFloatBounds.BottomConfirmWeight, prob, scale)
	c.BottomRetryWeight = mutateFloat(rng, c.BottomRetryWeight, cyclepivotflexFloatBounds.BottomRetryWeight, prob, scale)
	c.TopSoftWeight = mutateFloat(rng, c.TopSoftWeight, cyclepivotflexFloatBounds.TopSoftWeight, prob, scale)
	c.TopEscapeWeight = mutateFloat(rng, c.TopEscapeWeight, cyclepivotflexFloatBounds.TopEscapeWeight, prob, scale)
	c.TopSwingWeight = mutateFloat(rng, c.TopSwingWeight, cyclepivotflexFloatBounds.TopSwingWeight, prob, scale)
	c.TopReentryWeight = mutateFloat(rng, c.TopReentryWeight, cyclepivotflexFloatBounds.TopReentryWeight, prob, scale)
	c.TopReentryCapWhenRisky = mutateFloat(rng, c.TopReentryCapWhenRisky, cyclepivotflexFloatBounds.TopReentryCapWhenRisky, prob, scale)
	c.TopHighRiskThreshold = mutateFloat(rng, c.TopHighRiskThreshold, cyclepivotflexFloatBounds.TopHighRiskThreshold, prob, scale)
	c.FloatOverlayWeight = mutateFloat(rng, c.FloatOverlayWeight, cyclepivotflexFloatBounds.FloatOverlayWeight, prob, scale)
	c.MaxWeightCap = mutateFloat(rng, c.MaxWeightCap, cyclepivotflexFloatBounds.MaxWeightCap, prob, scale)
	c.RebalanceBand = mutateFloat(rng, c.RebalanceBand, cyclepivotflexFloatBounds.RebalanceBand, prob, scale)
	c.MaxWeightStep = mutateFloat(rng, c.MaxWeightStep, cyclepivotflexFloatBounds.MaxWeightStep, prob, scale)
	return cyclepivotflex.ClampConfig(c)
}

func (CyclePivotFlexEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toCyclePivotFlexConfig(parentA)
	b := toCyclePivotFlexConfig(parentB)
	child := cyclepivotflex.DefaultConfig()
	child.TopRiskBandDays = pickInt(rng, a.TopRiskBandDays, b.TopRiskBandDays)
	child.TopEscapeBandDays = pickInt(rng, a.TopEscapeBandDays, b.TopEscapeBandDays)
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
	child.TopReentryPct = pickFloat(rng, a.TopReentryPct, b.TopReentryPct)
	child.FloatBreakoutZ = pickFloat(rng, a.FloatBreakoutZ, b.FloatBreakoutZ)
	child.FloatWeaknessZ = pickFloat(rng, a.FloatWeaknessZ, b.FloatWeaknessZ)
	child.DangerSoftDrawdownPct = pickFloat(rng, a.DangerSoftDrawdownPct, b.DangerSoftDrawdownPct)
	child.DangerHardDrawdownPct = pickFloat(rng, a.DangerHardDrawdownPct, b.DangerHardDrawdownPct)
	child.DangerChannelLog = pickFloat(rng, a.DangerChannelLog, b.DangerChannelLog)
	child.TopRiskWeight = pickFloat(rng, a.TopRiskWeight, b.TopRiskWeight)
	child.TopSoftPressure = pickFloat(rng, a.TopSoftPressure, b.TopSoftPressure)
	child.TopEscapePressure = pickFloat(rng, a.TopEscapePressure, b.TopEscapePressure)
	child.HoldWeight = pickFloat(rng, a.HoldWeight, b.HoldWeight)
	child.BottomProbeWeight = pickFloat(rng, a.BottomProbeWeight, b.BottomProbeWeight)
	child.BottomConfirmWeight = pickFloat(rng, a.BottomConfirmWeight, b.BottomConfirmWeight)
	child.BottomRetryWeight = pickFloat(rng, a.BottomRetryWeight, b.BottomRetryWeight)
	child.TopSoftWeight = pickFloat(rng, a.TopSoftWeight, b.TopSoftWeight)
	child.TopEscapeWeight = pickFloat(rng, a.TopEscapeWeight, b.TopEscapeWeight)
	child.TopSwingWeight = pickFloat(rng, a.TopSwingWeight, b.TopSwingWeight)
	child.TopReentryWeight = pickFloat(rng, a.TopReentryWeight, b.TopReentryWeight)
	child.TopReentryCapWhenRisky = pickFloat(rng, a.TopReentryCapWhenRisky, b.TopReentryCapWhenRisky)
	child.TopHighRiskThreshold = pickFloat(rng, a.TopHighRiskThreshold, b.TopHighRiskThreshold)
	child.FloatOverlayWeight = pickFloat(rng, a.FloatOverlayWeight, b.FloatOverlayWeight)
	child.MaxWeightCap = pickFloat(rng, a.MaxWeightCap, b.MaxWeightCap)
	child.RebalanceBand = pickFloat(rng, a.RebalanceBand, b.RebalanceBand)
	child.MaxWeightStep = pickFloat(rng, a.MaxWeightStep, b.MaxWeightStep)
	return cyclepivotflex.ClampConfig(child)
}

func (CyclePivotFlexEvolvable) Fingerprint(gene Gene) string {
	c := toCyclePivotFlexConfig(gene)
	hasher := fnv.New64a()
	writeInt(hasher, int64(c.TopRiskBandDays))
	writeInt(hasher, int64(c.TopEscapeBandDays))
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
	writeQuantizedFloat(hasher, c.TopReentryPct)
	writeQuantizedFloat(hasher, c.FloatBreakoutZ)
	writeQuantizedFloat(hasher, c.FloatWeaknessZ)
	writeQuantizedFloat(hasher, c.DangerSoftDrawdownPct)
	writeQuantizedFloat(hasher, c.DangerHardDrawdownPct)
	writeQuantizedFloat(hasher, c.DangerChannelLog)
	writeQuantizedFloat(hasher, c.TopRiskWeight)
	writeQuantizedFloat(hasher, c.TopSoftPressure)
	writeQuantizedFloat(hasher, c.TopEscapePressure)
	writeQuantizedFloat(hasher, c.HoldWeight)
	writeQuantizedFloat(hasher, c.BottomProbeWeight)
	writeQuantizedFloat(hasher, c.BottomConfirmWeight)
	writeQuantizedFloat(hasher, c.BottomRetryWeight)
	writeQuantizedFloat(hasher, c.TopSoftWeight)
	writeQuantizedFloat(hasher, c.TopEscapeWeight)
	writeQuantizedFloat(hasher, c.TopSwingWeight)
	writeQuantizedFloat(hasher, c.TopReentryWeight)
	writeQuantizedFloat(hasher, c.TopReentryCapWhenRisky)
	writeQuantizedFloat(hasher, c.TopHighRiskThreshold)
	writeQuantizedFloat(hasher, c.FloatOverlayWeight)
	writeQuantizedFloat(hasher, c.MaxWeightCap)
	writeQuantizedFloat(hasher, c.RebalanceBand)
	writeQuantizedFloat(hasher, c.MaxWeightStep)
	return hashString(hasher.Sum64())
}

func (e CyclePivotFlexEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := cyclepivotflex.Params{
		Config:     toCyclePivotFlexConfig(gene),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindows(ctx, e.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunCyclePivotFlexWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (CyclePivotFlexEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return cyclepivotflex.DefaultConfig()
	}
	params, err := cyclepivotflex.DecodeParams(raw)
	if err != nil {
		return cyclepivotflex.DefaultConfig()
	}
	return cyclepivotflex.ClampConfig(params.Config)
}

func (CyclePivotFlexEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := cyclepivotflex.DefaultParams()
	params.Config = toCyclePivotFlexConfig(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return cyclepivotflex.EncodeParams(params)
}

func toCyclePivotFlexConfig(gene Gene) cyclepivotflex.Config {
	c, ok := gene.(cyclepivotflex.Config)
	if !ok {
		return cyclepivotflex.DefaultConfig()
	}
	return cyclepivotflex.ClampConfig(c)
}
