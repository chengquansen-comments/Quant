package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivotflexv2"
)

type CyclePivotFlexV2Evolvable struct{}

func NewCyclePivotFlexV2Evolvable() EvolvableStrategy {
	return CyclePivotFlexV2Evolvable{}
}

func (CyclePivotFlexV2Evolvable) StrategyID() string {
	return cyclepivotflexv2.StrategyID
}

var cyclepivotflexv2IntBounds = struct {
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
	TopRiskBandDays:    quant.IntBounds{Min: 140, Max: 360},
	TopEscapeBandDays:  quant.IntBounds{Min: 80, Max: 260},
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

var cyclepivotflexv2FloatBounds = struct {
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
	TopTrimPressure        quant.FloatBounds
	TopEscapePressure      quant.FloatBounds
	HoldWeight             quant.FloatBounds
	BottomProbeWeight      quant.FloatBounds
	BottomConfirmWeight    quant.FloatBounds
	BottomRetryWeight      quant.FloatBounds
	TopTrimWeight          quant.FloatBounds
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
	DangerSoftDrawdownPct:  quant.FloatBounds{Min: 0.080, Max: 0.260},
	DangerHardDrawdownPct:  quant.FloatBounds{Min: 0.180, Max: 0.450},
	DangerChannelLog:       quant.FloatBounds{Min: 0.030, Max: 0.180},
	TopRiskWeight:          quant.FloatBounds{Min: 0.000, Max: 0.700},
	TopTrimPressure:        quant.FloatBounds{Min: 0.400, Max: 0.800},
	TopEscapePressure:      quant.FloatBounds{Min: 0.650, Max: 0.920},
	HoldWeight:             quant.FloatBounds{Min: 0.550, Max: 0.950},
	BottomProbeWeight:      quant.FloatBounds{Min: 0.200, Max: 0.700},
	BottomConfirmWeight:    quant.FloatBounds{Min: 0.700, Max: 1.000},
	BottomRetryWeight:      quant.FloatBounds{Min: 0.000, Max: 0.250},
	TopTrimWeight:          quant.FloatBounds{Min: 0.550, Max: 0.900},
	TopEscapeWeight:        quant.FloatBounds{Min: 0.050, Max: 0.250},
	TopSwingWeight:         quant.FloatBounds{Min: 0.150, Max: 0.450},
	TopReentryWeight:       quant.FloatBounds{Min: 0.500, Max: 0.900},
	TopReentryCapWhenRisky: quant.FloatBounds{Min: 0.350, Max: 0.700},
	TopHighRiskThreshold:   quant.FloatBounds{Min: 0.450, Max: 0.800},
	FloatOverlayWeight:     quant.FloatBounds{Min: 0.000, Max: 0.200},
	MaxWeightCap:           quant.FloatBounds{Min: 0.700, Max: 1.000},
	RebalanceBand:          quant.FloatBounds{Min: 0.010, Max: 0.080},
	MaxWeightStep:          quant.FloatBounds{Min: 0.200, Max: 0.900},
}

func (CyclePivotFlexV2Evolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	base := cyclepivotflexv2.DefaultConfig()
	base.TopRiskBandDays = sampleInt(rng, cyclepivotflexv2IntBounds.TopRiskBandDays)
	base.TopEscapeBandDays = sampleInt(rng, cyclepivotflexv2IntBounds.TopEscapeBandDays)
	base.BottomBandDays = sampleInt(rng, cyclepivotflexv2IntBounds.BottomBandDays)
	base.BottomLookbackN = sampleInt(rng, cyclepivotflexv2IntBounds.BottomLookbackN)
	base.BottomReversalN = sampleInt(rng, cyclepivotflexv2IntBounds.BottomReversalN)
	base.TopExitN = sampleInt(rng, cyclepivotflexv2IntBounds.TopExitN)
	base.FloatBreakoutN = sampleInt(rng, cyclepivotflexv2IntBounds.FloatBreakoutN)
	base.VolN = sampleInt(rng, cyclepivotflexv2IntBounds.VolN)
	base.FastEMAN = sampleInt(rng, cyclepivotflexv2IntBounds.FastEMAN)
	base.SlowEMAN = sampleInt(rng, cyclepivotflexv2IntBounds.SlowEMAN)
	base.ConfirmBars = sampleInt(rng, cyclepivotflexv2IntBounds.ConfirmBars)
	base.BottomCooldownBars = sampleInt(rng, cyclepivotflexv2IntBounds.BottomCooldownBars)
	base.TopCooldownBars = sampleInt(rng, cyclepivotflexv2IntBounds.TopCooldownBars)
	base.SigmaFloor = sampleFloat(rng, cyclepivotflexv2FloatBounds.SigmaFloor)
	base.BottomScoreThreshold = sampleFloat(rng, cyclepivotflexv2FloatBounds.BottomScoreThreshold)
	base.TopScoreThreshold = sampleFloat(rng, cyclepivotflexv2FloatBounds.TopScoreThreshold)
	base.BottomDiscountZ = sampleFloat(rng, cyclepivotflexv2FloatBounds.BottomDiscountZ)
	base.BottomReversalZ = sampleFloat(rng, cyclepivotflexv2FloatBounds.BottomReversalZ)
	base.BottomFailPct = sampleFloat(rng, cyclepivotflexv2FloatBounds.BottomFailPct)
	base.TopReentryPct = sampleFloat(rng, cyclepivotflexv2FloatBounds.TopReentryPct)
	base.FloatBreakoutZ = sampleFloat(rng, cyclepivotflexv2FloatBounds.FloatBreakoutZ)
	base.FloatWeaknessZ = sampleFloat(rng, cyclepivotflexv2FloatBounds.FloatWeaknessZ)
	base.DangerSoftDrawdownPct = sampleFloat(rng, cyclepivotflexv2FloatBounds.DangerSoftDrawdownPct)
	base.DangerHardDrawdownPct = sampleFloat(rng, cyclepivotflexv2FloatBounds.DangerHardDrawdownPct)
	base.DangerChannelLog = sampleFloat(rng, cyclepivotflexv2FloatBounds.DangerChannelLog)
	base.TopRiskWeight = sampleFloat(rng, cyclepivotflexv2FloatBounds.TopRiskWeight)
	base.TopTrimPressure = sampleFloat(rng, cyclepivotflexv2FloatBounds.TopTrimPressure)
	base.TopEscapePressure = sampleFloat(rng, cyclepivotflexv2FloatBounds.TopEscapePressure)
	base.HoldWeight = sampleFloat(rng, cyclepivotflexv2FloatBounds.HoldWeight)
	base.BottomProbeWeight = sampleFloat(rng, cyclepivotflexv2FloatBounds.BottomProbeWeight)
	base.BottomConfirmWeight = sampleFloat(rng, cyclepivotflexv2FloatBounds.BottomConfirmWeight)
	base.BottomRetryWeight = sampleFloat(rng, cyclepivotflexv2FloatBounds.BottomRetryWeight)
	base.TopTrimWeight = sampleFloat(rng, cyclepivotflexv2FloatBounds.TopTrimWeight)
	base.TopEscapeWeight = sampleFloat(rng, cyclepivotflexv2FloatBounds.TopEscapeWeight)
	base.TopSwingWeight = sampleFloat(rng, cyclepivotflexv2FloatBounds.TopSwingWeight)
	base.TopReentryWeight = sampleFloat(rng, cyclepivotflexv2FloatBounds.TopReentryWeight)
	base.TopReentryCapWhenRisky = sampleFloat(rng, cyclepivotflexv2FloatBounds.TopReentryCapWhenRisky)
	base.TopHighRiskThreshold = sampleFloat(rng, cyclepivotflexv2FloatBounds.TopHighRiskThreshold)
	base.FloatOverlayWeight = sampleFloat(rng, cyclepivotflexv2FloatBounds.FloatOverlayWeight)
	base.MaxWeightCap = sampleFloat(rng, cyclepivotflexv2FloatBounds.MaxWeightCap)
	base.RebalanceBand = sampleFloat(rng, cyclepivotflexv2FloatBounds.RebalanceBand)
	base.MaxWeightStep = sampleFloat(rng, cyclepivotflexv2FloatBounds.MaxWeightStep)
	return cyclepivotflexv2.ClampConfig(base)
}

func (CyclePivotFlexV2Evolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toCyclePivotFlexV2Config(gene)
	c.TopRiskBandDays = mutateInt(rng, c.TopRiskBandDays, cyclepivotflexv2IntBounds.TopRiskBandDays, prob, scale)
	c.TopEscapeBandDays = mutateInt(rng, c.TopEscapeBandDays, cyclepivotflexv2IntBounds.TopEscapeBandDays, prob, scale)
	c.BottomBandDays = mutateInt(rng, c.BottomBandDays, cyclepivotflexv2IntBounds.BottomBandDays, prob, scale)
	c.BottomLookbackN = mutateInt(rng, c.BottomLookbackN, cyclepivotflexv2IntBounds.BottomLookbackN, prob, scale)
	c.BottomReversalN = mutateInt(rng, c.BottomReversalN, cyclepivotflexv2IntBounds.BottomReversalN, prob, scale)
	c.TopExitN = mutateInt(rng, c.TopExitN, cyclepivotflexv2IntBounds.TopExitN, prob, scale)
	c.FloatBreakoutN = mutateInt(rng, c.FloatBreakoutN, cyclepivotflexv2IntBounds.FloatBreakoutN, prob, scale)
	c.VolN = mutateInt(rng, c.VolN, cyclepivotflexv2IntBounds.VolN, prob, scale)
	c.FastEMAN = mutateInt(rng, c.FastEMAN, cyclepivotflexv2IntBounds.FastEMAN, prob, scale)
	c.SlowEMAN = mutateInt(rng, c.SlowEMAN, cyclepivotflexv2IntBounds.SlowEMAN, prob, scale)
	c.ConfirmBars = mutateInt(rng, c.ConfirmBars, cyclepivotflexv2IntBounds.ConfirmBars, prob, scale)
	c.BottomCooldownBars = mutateInt(rng, c.BottomCooldownBars, cyclepivotflexv2IntBounds.BottomCooldownBars, prob, scale)
	c.TopCooldownBars = mutateInt(rng, c.TopCooldownBars, cyclepivotflexv2IntBounds.TopCooldownBars, prob, scale)
	c.SigmaFloor = mutateFloat(rng, c.SigmaFloor, cyclepivotflexv2FloatBounds.SigmaFloor, prob, scale)
	c.BottomScoreThreshold = mutateFloat(rng, c.BottomScoreThreshold, cyclepivotflexv2FloatBounds.BottomScoreThreshold, prob, scale)
	c.TopScoreThreshold = mutateFloat(rng, c.TopScoreThreshold, cyclepivotflexv2FloatBounds.TopScoreThreshold, prob, scale)
	c.BottomDiscountZ = mutateFloat(rng, c.BottomDiscountZ, cyclepivotflexv2FloatBounds.BottomDiscountZ, prob, scale)
	c.BottomReversalZ = mutateFloat(rng, c.BottomReversalZ, cyclepivotflexv2FloatBounds.BottomReversalZ, prob, scale)
	c.BottomFailPct = mutateFloat(rng, c.BottomFailPct, cyclepivotflexv2FloatBounds.BottomFailPct, prob, scale)
	c.TopReentryPct = mutateFloat(rng, c.TopReentryPct, cyclepivotflexv2FloatBounds.TopReentryPct, prob, scale)
	c.FloatBreakoutZ = mutateFloat(rng, c.FloatBreakoutZ, cyclepivotflexv2FloatBounds.FloatBreakoutZ, prob, scale)
	c.FloatWeaknessZ = mutateFloat(rng, c.FloatWeaknessZ, cyclepivotflexv2FloatBounds.FloatWeaknessZ, prob, scale)
	c.DangerSoftDrawdownPct = mutateFloat(rng, c.DangerSoftDrawdownPct, cyclepivotflexv2FloatBounds.DangerSoftDrawdownPct, prob, scale)
	c.DangerHardDrawdownPct = mutateFloat(rng, c.DangerHardDrawdownPct, cyclepivotflexv2FloatBounds.DangerHardDrawdownPct, prob, scale)
	c.DangerChannelLog = mutateFloat(rng, c.DangerChannelLog, cyclepivotflexv2FloatBounds.DangerChannelLog, prob, scale)
	c.TopRiskWeight = mutateFloat(rng, c.TopRiskWeight, cyclepivotflexv2FloatBounds.TopRiskWeight, prob, scale)
	c.TopTrimPressure = mutateFloat(rng, c.TopTrimPressure, cyclepivotflexv2FloatBounds.TopTrimPressure, prob, scale)
	c.TopEscapePressure = mutateFloat(rng, c.TopEscapePressure, cyclepivotflexv2FloatBounds.TopEscapePressure, prob, scale)
	c.HoldWeight = mutateFloat(rng, c.HoldWeight, cyclepivotflexv2FloatBounds.HoldWeight, prob, scale)
	c.BottomProbeWeight = mutateFloat(rng, c.BottomProbeWeight, cyclepivotflexv2FloatBounds.BottomProbeWeight, prob, scale)
	c.BottomConfirmWeight = mutateFloat(rng, c.BottomConfirmWeight, cyclepivotflexv2FloatBounds.BottomConfirmWeight, prob, scale)
	c.BottomRetryWeight = mutateFloat(rng, c.BottomRetryWeight, cyclepivotflexv2FloatBounds.BottomRetryWeight, prob, scale)
	c.TopTrimWeight = mutateFloat(rng, c.TopTrimWeight, cyclepivotflexv2FloatBounds.TopTrimWeight, prob, scale)
	c.TopEscapeWeight = mutateFloat(rng, c.TopEscapeWeight, cyclepivotflexv2FloatBounds.TopEscapeWeight, prob, scale)
	c.TopSwingWeight = mutateFloat(rng, c.TopSwingWeight, cyclepivotflexv2FloatBounds.TopSwingWeight, prob, scale)
	c.TopReentryWeight = mutateFloat(rng, c.TopReentryWeight, cyclepivotflexv2FloatBounds.TopReentryWeight, prob, scale)
	c.TopReentryCapWhenRisky = mutateFloat(rng, c.TopReentryCapWhenRisky, cyclepivotflexv2FloatBounds.TopReentryCapWhenRisky, prob, scale)
	c.TopHighRiskThreshold = mutateFloat(rng, c.TopHighRiskThreshold, cyclepivotflexv2FloatBounds.TopHighRiskThreshold, prob, scale)
	c.FloatOverlayWeight = mutateFloat(rng, c.FloatOverlayWeight, cyclepivotflexv2FloatBounds.FloatOverlayWeight, prob, scale)
	c.MaxWeightCap = mutateFloat(rng, c.MaxWeightCap, cyclepivotflexv2FloatBounds.MaxWeightCap, prob, scale)
	c.RebalanceBand = mutateFloat(rng, c.RebalanceBand, cyclepivotflexv2FloatBounds.RebalanceBand, prob, scale)
	c.MaxWeightStep = mutateFloat(rng, c.MaxWeightStep, cyclepivotflexv2FloatBounds.MaxWeightStep, prob, scale)
	return cyclepivotflexv2.ClampConfig(c)
}

func (CyclePivotFlexV2Evolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toCyclePivotFlexV2Config(parentA)
	b := toCyclePivotFlexV2Config(parentB)
	child := cyclepivotflexv2.DefaultConfig()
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
	child.TopTrimPressure = pickFloat(rng, a.TopTrimPressure, b.TopTrimPressure)
	child.TopEscapePressure = pickFloat(rng, a.TopEscapePressure, b.TopEscapePressure)
	child.HoldWeight = pickFloat(rng, a.HoldWeight, b.HoldWeight)
	child.BottomProbeWeight = pickFloat(rng, a.BottomProbeWeight, b.BottomProbeWeight)
	child.BottomConfirmWeight = pickFloat(rng, a.BottomConfirmWeight, b.BottomConfirmWeight)
	child.BottomRetryWeight = pickFloat(rng, a.BottomRetryWeight, b.BottomRetryWeight)
	child.TopTrimWeight = pickFloat(rng, a.TopTrimWeight, b.TopTrimWeight)
	child.TopEscapeWeight = pickFloat(rng, a.TopEscapeWeight, b.TopEscapeWeight)
	child.TopSwingWeight = pickFloat(rng, a.TopSwingWeight, b.TopSwingWeight)
	child.TopReentryWeight = pickFloat(rng, a.TopReentryWeight, b.TopReentryWeight)
	child.TopReentryCapWhenRisky = pickFloat(rng, a.TopReentryCapWhenRisky, b.TopReentryCapWhenRisky)
	child.TopHighRiskThreshold = pickFloat(rng, a.TopHighRiskThreshold, b.TopHighRiskThreshold)
	child.FloatOverlayWeight = pickFloat(rng, a.FloatOverlayWeight, b.FloatOverlayWeight)
	child.MaxWeightCap = pickFloat(rng, a.MaxWeightCap, b.MaxWeightCap)
	child.RebalanceBand = pickFloat(rng, a.RebalanceBand, b.RebalanceBand)
	child.MaxWeightStep = pickFloat(rng, a.MaxWeightStep, b.MaxWeightStep)
	return cyclepivotflexv2.ClampConfig(child)
}

func (CyclePivotFlexV2Evolvable) Fingerprint(gene Gene) string {
	c := toCyclePivotFlexV2Config(gene)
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
	writeQuantizedFloat(hasher, c.TopTrimPressure)
	writeQuantizedFloat(hasher, c.TopEscapePressure)
	writeQuantizedFloat(hasher, c.HoldWeight)
	writeQuantizedFloat(hasher, c.BottomProbeWeight)
	writeQuantizedFloat(hasher, c.BottomConfirmWeight)
	writeQuantizedFloat(hasher, c.BottomRetryWeight)
	writeQuantizedFloat(hasher, c.TopTrimWeight)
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

func (e CyclePivotFlexV2Evolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := cyclepivotflexv2.Params{
		Config:     toCyclePivotFlexV2Config(gene),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindows(ctx, e.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunCyclePivotFlexV2WindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (CyclePivotFlexV2Evolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return cyclepivotflexv2.DefaultConfig()
	}
	params, err := cyclepivotflexv2.DecodeParams(raw)
	if err != nil {
		return cyclepivotflexv2.DefaultConfig()
	}
	return cyclepivotflexv2.ClampConfig(params.Config)
}

func (CyclePivotFlexV2Evolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := cyclepivotflexv2.DefaultParams()
	params.Config = toCyclePivotFlexV2Config(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return cyclepivotflexv2.EncodeParams(params)
}

func toCyclePivotFlexV2Config(gene Gene) cyclepivotflexv2.Config {
	c, ok := gene.(cyclepivotflexv2.Config)
	if !ok {
		return cyclepivotflexv2.DefaultConfig()
	}
	return cyclepivotflexv2.ClampConfig(c)
}
