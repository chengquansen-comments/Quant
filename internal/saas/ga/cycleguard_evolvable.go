package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cycleguard"
)

type CycleGuardEvolvable struct{}

func NewCycleGuardEvolvable() EvolvableStrategy {
	return CycleGuardEvolvable{}
}

func (CycleGuardEvolvable) StrategyID() string {
	return cycleguard.StrategyID
}

var cycleGuardIntBounds = struct {
	TopBandDays           quant.IntBounds
	BottomBandDays        quant.IntBounds
	BottomLookbackN       quant.IntBounds
	ReversalN             quant.IntBounds
	EntryN                quant.IntBounds
	AddN                  quant.IntBounds
	SoftExitN             quant.IntBounds
	HardExitN             quant.IntBounds
	ConfirmBars           quant.IntBounds
	SoftBreakConfirmBars  quant.IntBounds
	VolN                  quant.IntBounds
	FastEMAN              quant.IntBounds
	SlowEMAN              quant.IntBounds
	BottomCooldownBars    quant.IntBounds
	TopCooldownBars       quant.IntBounds
	MismatchToleranceBars quant.IntBounds
}{
	TopBandDays:           quant.IntBounds{Min: 180, Max: 320},
	BottomBandDays:        quant.IntBounds{Min: 200, Max: 340},
	BottomLookbackN:       quant.IntBounds{Min: 60, Max: 180},
	ReversalN:             quant.IntBounds{Min: 10, Max: 60},
	EntryN:                quant.IntBounds{Min: 40, Max: 140},
	AddN:                  quant.IntBounds{Min: 60, Max: 220},
	SoftExitN:             quant.IntBounds{Min: 20, Max: 90},
	HardExitN:             quant.IntBounds{Min: 80, Max: 180},
	ConfirmBars:           quant.IntBounds{Min: 1, Max: 4},
	SoftBreakConfirmBars:  quant.IntBounds{Min: 1, Max: 4},
	VolN:                  quant.IntBounds{Min: 10, Max: 60},
	FastEMAN:              quant.IntBounds{Min: 30, Max: 90},
	SlowEMAN:              quant.IntBounds{Min: 120, Max: 260},
	BottomCooldownBars:    quant.IntBounds{Min: 0, Max: 30},
	TopCooldownBars:       quant.IntBounds{Min: 0, Max: 20},
	MismatchToleranceBars: quant.IntBounds{Min: 10, Max: 60},
}

var cycleGuardFloatBounds = struct {
	SigmaFloor            quant.FloatBounds
	BottomWatchThreshold  quant.FloatBounds
	BottomConfirmScore    quant.FloatBounds
	TopWatchThreshold     quant.FloatBounds
	TopEscapeScore        quant.FloatBounds
	BottomDiscountZ       quant.FloatBounds
	ReversalBufferZ       quant.FloatBounds
	EntryBufferZ          quant.FloatBounds
	AddBufferZ            quant.FloatBounds
	BottomFailPct         quant.FloatBounds
	RightFailPct          quant.FloatBounds
	TopReentryPct         quant.FloatBounds
	CashFloorWeight       quant.FloatBounds
	HoldWeight            quant.FloatBounds
	BottomWatchWeight     quant.FloatBounds
	BottomProbeWeight     quant.FloatBounds
	BottomConfirmWeight   quant.FloatBounds
	TrendWeight           quant.FloatBounds
	TopSoftWeight         quant.FloatBounds
	TopEscapeWeight       quant.FloatBounds
	TopReentryWeight      quant.FloatBounds
	FloatOverlayWeight    quant.FloatBounds
	MaxWeightCap          quant.FloatBounds
	RebalanceBand         quant.FloatBounds
	MaxWeightStep         quant.FloatBounds
	TopRiskWeight         quant.FloatBounds
	BottomBoostWeight     quant.FloatBounds
	LowConfidenceWeight   quant.FloatBounds
	TrailingStopPct       quant.FloatBounds
	RunnerProfitPct       quant.FloatBounds
	RunnerTrailingStopPct quant.FloatBounds
	MinRunnerWeight       quant.FloatBounds
}{
	SigmaFloor:            quant.FloatBounds{Min: 0.001, Max: 0.080},
	BottomWatchThreshold:  quant.FloatBounds{Min: 0.100, Max: 0.400},
	BottomConfirmScore:    quant.FloatBounds{Min: 0.350, Max: 0.750},
	TopWatchThreshold:     quant.FloatBounds{Min: 0.150, Max: 0.500},
	TopEscapeScore:        quant.FloatBounds{Min: 0.300, Max: 0.750},
	BottomDiscountZ:       quant.FloatBounds{Min: 0.300, Max: 2.000},
	ReversalBufferZ:       quant.FloatBounds{Min: 0.000, Max: 1.200},
	EntryBufferZ:          quant.FloatBounds{Min: 0.000, Max: 1.500},
	AddBufferZ:            quant.FloatBounds{Min: 0.100, Max: 2.000},
	BottomFailPct:         quant.FloatBounds{Min: 0.080, Max: 0.250},
	RightFailPct:          quant.FloatBounds{Min: 0.050, Max: 0.180},
	TopReentryPct:         quant.FloatBounds{Min: 0.050, Max: 0.250},
	CashFloorWeight:       quant.FloatBounds{Min: 0.150, Max: 0.500},
	HoldWeight:            quant.FloatBounds{Min: 0.400, Max: 0.800},
	BottomWatchWeight:     quant.FloatBounds{Min: 0.000, Max: 0.200},
	BottomProbeWeight:     quant.FloatBounds{Min: 0.150, Max: 0.400},
	BottomConfirmWeight:   quant.FloatBounds{Min: 0.450, Max: 0.750},
	TrendWeight:           quant.FloatBounds{Min: 0.650, Max: 1.000},
	TopSoftWeight:         quant.FloatBounds{Min: 0.300, Max: 0.600},
	TopEscapeWeight:       quant.FloatBounds{Min: 0.050, Max: 0.300},
	TopReentryWeight:      quant.FloatBounds{Min: 0.450, Max: 0.800},
	FloatOverlayWeight:    quant.FloatBounds{Min: 0.000, Max: 0.180},
	MaxWeightCap:          quant.FloatBounds{Min: 0.700, Max: 1.000},
	RebalanceBand:         quant.FloatBounds{Min: 0.010, Max: 0.080},
	MaxWeightStep:         quant.FloatBounds{Min: 0.150, Max: 0.700},
	TopRiskWeight:         quant.FloatBounds{Min: 0.400, Max: 0.950},
	BottomBoostWeight:     quant.FloatBounds{Min: 0.000, Max: 0.200},
	LowConfidenceWeight:   quant.FloatBounds{Min: 0.150, Max: 0.600},
	TrailingStopPct:       quant.FloatBounds{Min: 0.120, Max: 0.400},
	RunnerProfitPct:       quant.FloatBounds{Min: 0.200, Max: 1.200},
	RunnerTrailingStopPct: quant.FloatBounds{Min: 0.250, Max: 0.600},
	MinRunnerWeight:       quant.FloatBounds{Min: 0.450, Max: 0.850},
}

func (CycleGuardEvolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	base := cycleguard.DefaultConfig()
	base.TopBandDays = sampleInt(rng, cycleGuardIntBounds.TopBandDays)
	base.BottomBandDays = sampleInt(rng, cycleGuardIntBounds.BottomBandDays)
	base.BottomLookbackN = sampleInt(rng, cycleGuardIntBounds.BottomLookbackN)
	base.ReversalN = sampleInt(rng, cycleGuardIntBounds.ReversalN)
	base.EntryN = sampleInt(rng, cycleGuardIntBounds.EntryN)
	base.AddN = sampleInt(rng, cycleGuardIntBounds.AddN)
	base.SoftExitN = sampleInt(rng, cycleGuardIntBounds.SoftExitN)
	base.HardExitN = sampleInt(rng, cycleGuardIntBounds.HardExitN)
	base.ConfirmBars = sampleInt(rng, cycleGuardIntBounds.ConfirmBars)
	base.SoftBreakConfirmBars = sampleInt(rng, cycleGuardIntBounds.SoftBreakConfirmBars)
	base.VolN = sampleInt(rng, cycleGuardIntBounds.VolN)
	base.FastEMAN = sampleInt(rng, cycleGuardIntBounds.FastEMAN)
	base.SlowEMAN = sampleInt(rng, cycleGuardIntBounds.SlowEMAN)
	base.BottomCooldownBars = sampleInt(rng, cycleGuardIntBounds.BottomCooldownBars)
	base.TopCooldownBars = sampleInt(rng, cycleGuardIntBounds.TopCooldownBars)
	base.MismatchToleranceBars = sampleInt(rng, cycleGuardIntBounds.MismatchToleranceBars)
	base.SigmaFloor = sampleFloat(rng, cycleGuardFloatBounds.SigmaFloor)
	base.BottomWatchThreshold = sampleFloat(rng, cycleGuardFloatBounds.BottomWatchThreshold)
	base.BottomConfirmScore = sampleFloat(rng, cycleGuardFloatBounds.BottomConfirmScore)
	base.TopWatchThreshold = sampleFloat(rng, cycleGuardFloatBounds.TopWatchThreshold)
	base.TopEscapeScore = sampleFloat(rng, cycleGuardFloatBounds.TopEscapeScore)
	base.BottomDiscountZ = sampleFloat(rng, cycleGuardFloatBounds.BottomDiscountZ)
	base.ReversalBufferZ = sampleFloat(rng, cycleGuardFloatBounds.ReversalBufferZ)
	base.EntryBufferZ = sampleFloat(rng, cycleGuardFloatBounds.EntryBufferZ)
	base.AddBufferZ = sampleFloat(rng, cycleGuardFloatBounds.AddBufferZ)
	base.BottomFailPct = sampleFloat(rng, cycleGuardFloatBounds.BottomFailPct)
	base.RightFailPct = sampleFloat(rng, cycleGuardFloatBounds.RightFailPct)
	base.TopReentryPct = sampleFloat(rng, cycleGuardFloatBounds.TopReentryPct)
	base.CashFloorWeight = sampleFloat(rng, cycleGuardFloatBounds.CashFloorWeight)
	base.HoldWeight = sampleFloat(rng, cycleGuardFloatBounds.HoldWeight)
	base.BottomWatchWeight = sampleFloat(rng, cycleGuardFloatBounds.BottomWatchWeight)
	base.BottomProbeWeight = sampleFloat(rng, cycleGuardFloatBounds.BottomProbeWeight)
	base.BottomConfirmWeight = sampleFloat(rng, cycleGuardFloatBounds.BottomConfirmWeight)
	base.TrendWeight = sampleFloat(rng, cycleGuardFloatBounds.TrendWeight)
	base.TopSoftWeight = sampleFloat(rng, cycleGuardFloatBounds.TopSoftWeight)
	base.TopEscapeWeight = sampleFloat(rng, cycleGuardFloatBounds.TopEscapeWeight)
	base.TopReentryWeight = sampleFloat(rng, cycleGuardFloatBounds.TopReentryWeight)
	base.FloatOverlayWeight = sampleFloat(rng, cycleGuardFloatBounds.FloatOverlayWeight)
	base.MaxWeightCap = sampleFloat(rng, cycleGuardFloatBounds.MaxWeightCap)
	base.RebalanceBand = sampleFloat(rng, cycleGuardFloatBounds.RebalanceBand)
	base.MaxWeightStep = sampleFloat(rng, cycleGuardFloatBounds.MaxWeightStep)
	base.TopRiskWeight = sampleFloat(rng, cycleGuardFloatBounds.TopRiskWeight)
	base.BottomBoostWeight = sampleFloat(rng, cycleGuardFloatBounds.BottomBoostWeight)
	base.LowConfidenceWeight = sampleFloat(rng, cycleGuardFloatBounds.LowConfidenceWeight)
	base.TrailingStopPct = sampleFloat(rng, cycleGuardFloatBounds.TrailingStopPct)
	base.RunnerProfitPct = sampleFloat(rng, cycleGuardFloatBounds.RunnerProfitPct)
	base.RunnerTrailingStopPct = sampleFloat(rng, cycleGuardFloatBounds.RunnerTrailingStopPct)
	base.MinRunnerWeight = sampleFloat(rng, cycleGuardFloatBounds.MinRunnerWeight)
	return cycleguard.ClampConfig(base)
}

func (CycleGuardEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toCycleGuardConfig(gene)
	c.TopBandDays = mutateInt(rng, c.TopBandDays, cycleGuardIntBounds.TopBandDays, prob, scale)
	c.BottomBandDays = mutateInt(rng, c.BottomBandDays, cycleGuardIntBounds.BottomBandDays, prob, scale)
	c.BottomLookbackN = mutateInt(rng, c.BottomLookbackN, cycleGuardIntBounds.BottomLookbackN, prob, scale)
	c.ReversalN = mutateInt(rng, c.ReversalN, cycleGuardIntBounds.ReversalN, prob, scale)
	c.EntryN = mutateInt(rng, c.EntryN, cycleGuardIntBounds.EntryN, prob, scale)
	c.AddN = mutateInt(rng, c.AddN, cycleGuardIntBounds.AddN, prob, scale)
	c.SoftExitN = mutateInt(rng, c.SoftExitN, cycleGuardIntBounds.SoftExitN, prob, scale)
	c.HardExitN = mutateInt(rng, c.HardExitN, cycleGuardIntBounds.HardExitN, prob, scale)
	c.ConfirmBars = mutateInt(rng, c.ConfirmBars, cycleGuardIntBounds.ConfirmBars, prob, scale)
	c.SoftBreakConfirmBars = mutateInt(rng, c.SoftBreakConfirmBars, cycleGuardIntBounds.SoftBreakConfirmBars, prob, scale)
	c.VolN = mutateInt(rng, c.VolN, cycleGuardIntBounds.VolN, prob, scale)
	c.FastEMAN = mutateInt(rng, c.FastEMAN, cycleGuardIntBounds.FastEMAN, prob, scale)
	c.SlowEMAN = mutateInt(rng, c.SlowEMAN, cycleGuardIntBounds.SlowEMAN, prob, scale)
	c.BottomCooldownBars = mutateInt(rng, c.BottomCooldownBars, cycleGuardIntBounds.BottomCooldownBars, prob, scale)
	c.TopCooldownBars = mutateInt(rng, c.TopCooldownBars, cycleGuardIntBounds.TopCooldownBars, prob, scale)
	c.MismatchToleranceBars = mutateInt(rng, c.MismatchToleranceBars, cycleGuardIntBounds.MismatchToleranceBars, prob, scale)
	c.SigmaFloor = mutateFloat(rng, c.SigmaFloor, cycleGuardFloatBounds.SigmaFloor, prob, scale)
	c.BottomWatchThreshold = mutateFloat(rng, c.BottomWatchThreshold, cycleGuardFloatBounds.BottomWatchThreshold, prob, scale)
	c.BottomConfirmScore = mutateFloat(rng, c.BottomConfirmScore, cycleGuardFloatBounds.BottomConfirmScore, prob, scale)
	c.TopWatchThreshold = mutateFloat(rng, c.TopWatchThreshold, cycleGuardFloatBounds.TopWatchThreshold, prob, scale)
	c.TopEscapeScore = mutateFloat(rng, c.TopEscapeScore, cycleGuardFloatBounds.TopEscapeScore, prob, scale)
	c.BottomDiscountZ = mutateFloat(rng, c.BottomDiscountZ, cycleGuardFloatBounds.BottomDiscountZ, prob, scale)
	c.ReversalBufferZ = mutateFloat(rng, c.ReversalBufferZ, cycleGuardFloatBounds.ReversalBufferZ, prob, scale)
	c.EntryBufferZ = mutateFloat(rng, c.EntryBufferZ, cycleGuardFloatBounds.EntryBufferZ, prob, scale)
	c.AddBufferZ = mutateFloat(rng, c.AddBufferZ, cycleGuardFloatBounds.AddBufferZ, prob, scale)
	c.BottomFailPct = mutateFloat(rng, c.BottomFailPct, cycleGuardFloatBounds.BottomFailPct, prob, scale)
	c.RightFailPct = mutateFloat(rng, c.RightFailPct, cycleGuardFloatBounds.RightFailPct, prob, scale)
	c.TopReentryPct = mutateFloat(rng, c.TopReentryPct, cycleGuardFloatBounds.TopReentryPct, prob, scale)
	c.CashFloorWeight = mutateFloat(rng, c.CashFloorWeight, cycleGuardFloatBounds.CashFloorWeight, prob, scale)
	c.HoldWeight = mutateFloat(rng, c.HoldWeight, cycleGuardFloatBounds.HoldWeight, prob, scale)
	c.BottomWatchWeight = mutateFloat(rng, c.BottomWatchWeight, cycleGuardFloatBounds.BottomWatchWeight, prob, scale)
	c.BottomProbeWeight = mutateFloat(rng, c.BottomProbeWeight, cycleGuardFloatBounds.BottomProbeWeight, prob, scale)
	c.BottomConfirmWeight = mutateFloat(rng, c.BottomConfirmWeight, cycleGuardFloatBounds.BottomConfirmWeight, prob, scale)
	c.TrendWeight = mutateFloat(rng, c.TrendWeight, cycleGuardFloatBounds.TrendWeight, prob, scale)
	c.TopSoftWeight = mutateFloat(rng, c.TopSoftWeight, cycleGuardFloatBounds.TopSoftWeight, prob, scale)
	c.TopEscapeWeight = mutateFloat(rng, c.TopEscapeWeight, cycleGuardFloatBounds.TopEscapeWeight, prob, scale)
	c.TopReentryWeight = mutateFloat(rng, c.TopReentryWeight, cycleGuardFloatBounds.TopReentryWeight, prob, scale)
	c.FloatOverlayWeight = mutateFloat(rng, c.FloatOverlayWeight, cycleGuardFloatBounds.FloatOverlayWeight, prob, scale)
	c.MaxWeightCap = mutateFloat(rng, c.MaxWeightCap, cycleGuardFloatBounds.MaxWeightCap, prob, scale)
	c.RebalanceBand = mutateFloat(rng, c.RebalanceBand, cycleGuardFloatBounds.RebalanceBand, prob, scale)
	c.MaxWeightStep = mutateFloat(rng, c.MaxWeightStep, cycleGuardFloatBounds.MaxWeightStep, prob, scale)
	c.TopRiskWeight = mutateFloat(rng, c.TopRiskWeight, cycleGuardFloatBounds.TopRiskWeight, prob, scale)
	c.BottomBoostWeight = mutateFloat(rng, c.BottomBoostWeight, cycleGuardFloatBounds.BottomBoostWeight, prob, scale)
	c.LowConfidenceWeight = mutateFloat(rng, c.LowConfidenceWeight, cycleGuardFloatBounds.LowConfidenceWeight, prob, scale)
	c.TrailingStopPct = mutateFloat(rng, c.TrailingStopPct, cycleGuardFloatBounds.TrailingStopPct, prob, scale)
	c.RunnerProfitPct = mutateFloat(rng, c.RunnerProfitPct, cycleGuardFloatBounds.RunnerProfitPct, prob, scale)
	c.RunnerTrailingStopPct = mutateFloat(rng, c.RunnerTrailingStopPct, cycleGuardFloatBounds.RunnerTrailingStopPct, prob, scale)
	c.MinRunnerWeight = mutateFloat(rng, c.MinRunnerWeight, cycleGuardFloatBounds.MinRunnerWeight, prob, scale)
	return cycleguard.ClampConfig(c)
}

func (CycleGuardEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toCycleGuardConfig(parentA)
	b := toCycleGuardConfig(parentB)
	child := cycleguard.DefaultConfig()
	child.TopBandDays = pickInt(rng, a.TopBandDays, b.TopBandDays)
	child.BottomBandDays = pickInt(rng, a.BottomBandDays, b.BottomBandDays)
	child.BottomLookbackN = pickInt(rng, a.BottomLookbackN, b.BottomLookbackN)
	child.ReversalN = pickInt(rng, a.ReversalN, b.ReversalN)
	child.EntryN = pickInt(rng, a.EntryN, b.EntryN)
	child.AddN = pickInt(rng, a.AddN, b.AddN)
	child.SoftExitN = pickInt(rng, a.SoftExitN, b.SoftExitN)
	child.HardExitN = pickInt(rng, a.HardExitN, b.HardExitN)
	child.ConfirmBars = pickInt(rng, a.ConfirmBars, b.ConfirmBars)
	child.SoftBreakConfirmBars = pickInt(rng, a.SoftBreakConfirmBars, b.SoftBreakConfirmBars)
	child.VolN = pickInt(rng, a.VolN, b.VolN)
	child.FastEMAN = pickInt(rng, a.FastEMAN, b.FastEMAN)
	child.SlowEMAN = pickInt(rng, a.SlowEMAN, b.SlowEMAN)
	child.BottomCooldownBars = pickInt(rng, a.BottomCooldownBars, b.BottomCooldownBars)
	child.TopCooldownBars = pickInt(rng, a.TopCooldownBars, b.TopCooldownBars)
	child.MismatchToleranceBars = pickInt(rng, a.MismatchToleranceBars, b.MismatchToleranceBars)
	child.SigmaFloor = pickFloat(rng, a.SigmaFloor, b.SigmaFloor)
	child.BottomWatchThreshold = pickFloat(rng, a.BottomWatchThreshold, b.BottomWatchThreshold)
	child.BottomConfirmScore = pickFloat(rng, a.BottomConfirmScore, b.BottomConfirmScore)
	child.TopWatchThreshold = pickFloat(rng, a.TopWatchThreshold, b.TopWatchThreshold)
	child.TopEscapeScore = pickFloat(rng, a.TopEscapeScore, b.TopEscapeScore)
	child.BottomDiscountZ = pickFloat(rng, a.BottomDiscountZ, b.BottomDiscountZ)
	child.ReversalBufferZ = pickFloat(rng, a.ReversalBufferZ, b.ReversalBufferZ)
	child.EntryBufferZ = pickFloat(rng, a.EntryBufferZ, b.EntryBufferZ)
	child.AddBufferZ = pickFloat(rng, a.AddBufferZ, b.AddBufferZ)
	child.BottomFailPct = pickFloat(rng, a.BottomFailPct, b.BottomFailPct)
	child.RightFailPct = pickFloat(rng, a.RightFailPct, b.RightFailPct)
	child.TopReentryPct = pickFloat(rng, a.TopReentryPct, b.TopReentryPct)
	child.CashFloorWeight = pickFloat(rng, a.CashFloorWeight, b.CashFloorWeight)
	child.HoldWeight = pickFloat(rng, a.HoldWeight, b.HoldWeight)
	child.BottomWatchWeight = pickFloat(rng, a.BottomWatchWeight, b.BottomWatchWeight)
	child.BottomProbeWeight = pickFloat(rng, a.BottomProbeWeight, b.BottomProbeWeight)
	child.BottomConfirmWeight = pickFloat(rng, a.BottomConfirmWeight, b.BottomConfirmWeight)
	child.TrendWeight = pickFloat(rng, a.TrendWeight, b.TrendWeight)
	child.TopSoftWeight = pickFloat(rng, a.TopSoftWeight, b.TopSoftWeight)
	child.TopEscapeWeight = pickFloat(rng, a.TopEscapeWeight, b.TopEscapeWeight)
	child.TopReentryWeight = pickFloat(rng, a.TopReentryWeight, b.TopReentryWeight)
	child.FloatOverlayWeight = pickFloat(rng, a.FloatOverlayWeight, b.FloatOverlayWeight)
	child.MaxWeightCap = pickFloat(rng, a.MaxWeightCap, b.MaxWeightCap)
	child.RebalanceBand = pickFloat(rng, a.RebalanceBand, b.RebalanceBand)
	child.MaxWeightStep = pickFloat(rng, a.MaxWeightStep, b.MaxWeightStep)
	child.TopRiskWeight = pickFloat(rng, a.TopRiskWeight, b.TopRiskWeight)
	child.BottomBoostWeight = pickFloat(rng, a.BottomBoostWeight, b.BottomBoostWeight)
	child.LowConfidenceWeight = pickFloat(rng, a.LowConfidenceWeight, b.LowConfidenceWeight)
	child.TrailingStopPct = pickFloat(rng, a.TrailingStopPct, b.TrailingStopPct)
	child.RunnerProfitPct = pickFloat(rng, a.RunnerProfitPct, b.RunnerProfitPct)
	child.RunnerTrailingStopPct = pickFloat(rng, a.RunnerTrailingStopPct, b.RunnerTrailingStopPct)
	child.MinRunnerWeight = pickFloat(rng, a.MinRunnerWeight, b.MinRunnerWeight)
	return cycleguard.ClampConfig(child)
}

func (CycleGuardEvolvable) Fingerprint(gene Gene) string {
	c := toCycleGuardConfig(gene)
	hasher := fnv.New64a()
	writeInt(hasher, int64(c.TopBandDays))
	writeInt(hasher, int64(c.BottomBandDays))
	writeInt(hasher, int64(c.BottomLookbackN))
	writeInt(hasher, int64(c.ReversalN))
	writeInt(hasher, int64(c.EntryN))
	writeInt(hasher, int64(c.AddN))
	writeInt(hasher, int64(c.SoftExitN))
	writeInt(hasher, int64(c.HardExitN))
	writeInt(hasher, int64(c.ConfirmBars))
	writeInt(hasher, int64(c.SoftBreakConfirmBars))
	writeInt(hasher, int64(c.VolN))
	writeInt(hasher, int64(c.FastEMAN))
	writeInt(hasher, int64(c.SlowEMAN))
	writeInt(hasher, int64(c.BottomCooldownBars))
	writeInt(hasher, int64(c.TopCooldownBars))
	writeInt(hasher, int64(c.MismatchToleranceBars))
	writeQuantizedFloat(hasher, c.SigmaFloor)
	writeQuantizedFloat(hasher, c.BottomWatchThreshold)
	writeQuantizedFloat(hasher, c.BottomConfirmScore)
	writeQuantizedFloat(hasher, c.TopWatchThreshold)
	writeQuantizedFloat(hasher, c.TopEscapeScore)
	writeQuantizedFloat(hasher, c.BottomDiscountZ)
	writeQuantizedFloat(hasher, c.ReversalBufferZ)
	writeQuantizedFloat(hasher, c.EntryBufferZ)
	writeQuantizedFloat(hasher, c.AddBufferZ)
	writeQuantizedFloat(hasher, c.BottomFailPct)
	writeQuantizedFloat(hasher, c.RightFailPct)
	writeQuantizedFloat(hasher, c.TopReentryPct)
	writeQuantizedFloat(hasher, c.CashFloorWeight)
	writeQuantizedFloat(hasher, c.HoldWeight)
	writeQuantizedFloat(hasher, c.BottomWatchWeight)
	writeQuantizedFloat(hasher, c.BottomProbeWeight)
	writeQuantizedFloat(hasher, c.BottomConfirmWeight)
	writeQuantizedFloat(hasher, c.TrendWeight)
	writeQuantizedFloat(hasher, c.TopSoftWeight)
	writeQuantizedFloat(hasher, c.TopEscapeWeight)
	writeQuantizedFloat(hasher, c.TopReentryWeight)
	writeQuantizedFloat(hasher, c.FloatOverlayWeight)
	writeQuantizedFloat(hasher, c.MaxWeightCap)
	writeQuantizedFloat(hasher, c.RebalanceBand)
	writeQuantizedFloat(hasher, c.MaxWeightStep)
	writeQuantizedFloat(hasher, c.TopRiskWeight)
	writeQuantizedFloat(hasher, c.BottomBoostWeight)
	writeQuantizedFloat(hasher, c.LowConfidenceWeight)
	writeQuantizedFloat(hasher, c.TrailingStopPct)
	writeQuantizedFloat(hasher, c.RunnerProfitPct)
	writeQuantizedFloat(hasher, c.RunnerTrailingStopPct)
	writeQuantizedFloat(hasher, c.MinRunnerWeight)
	return hashString(hasher.Sum64())
}

func (e CycleGuardEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := cycleguard.Params{
		Config:     toCycleGuardConfig(gene),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindows(ctx, e.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunCycleGuardWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (CycleGuardEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return cycleguard.DefaultConfig()
	}
	params, err := cycleguard.DecodeParams(raw)
	if err != nil {
		return cycleguard.DefaultConfig()
	}
	return cycleguard.ClampConfig(params.Config)
}

func (CycleGuardEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := cycleguard.DefaultParams()
	params.Config = toCycleGuardConfig(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return cycleguard.EncodeParams(params)
}

func toCycleGuardConfig(gene Gene) cycleguard.Config {
	c, ok := gene.(cycleguard.Config)
	if !ok {
		return cycleguard.DefaultConfig()
	}
	return cycleguard.ClampConfig(c)
}
