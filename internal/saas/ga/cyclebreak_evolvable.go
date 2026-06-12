package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclebreak"
)

type CyclebreakEvolvable struct{}

func NewCyclebreakEvolvable() EvolvableStrategy {
	return CyclebreakEvolvable{}
}

func (CyclebreakEvolvable) StrategyID() string {
	return cyclebreak.StrategyID
}

var cyclebreakIntBounds = struct {
	TopBandDays           quant.IntBounds
	BottomBandDays        quant.IntBounds
	ReversalN             quant.IntBounds
	EntryN                quant.IntBounds
	AddN                  quant.IntBounds
	ExitN                 quant.IntBounds
	HardExitN             quant.IntBounds
	ConfirmBars           quant.IntBounds
	SoftBreakConfirmBars  quant.IntBounds
	VolN                  quant.IntBounds
	FastEMAN              quant.IntBounds
	SlowEMAN              quant.IntBounds
	CooldownBars          quant.IntBounds
	MismatchToleranceBars quant.IntBounds
}{
	TopBandDays:           quant.IntBounds{Min: 120, Max: 280},
	BottomBandDays:        quant.IntBounds{Min: 120, Max: 280},
	ReversalN:             quant.IntBounds{Min: 8, Max: 60},
	EntryN:                quant.IntBounds{Min: 10, Max: 120},
	AddN:                  quant.IntBounds{Min: 20, Max: 220},
	ExitN:                 quant.IntBounds{Min: 5, Max: 80},
	HardExitN:             quant.IntBounds{Min: 60, Max: 180},
	ConfirmBars:           quant.IntBounds{Min: 1, Max: 4},
	SoftBreakConfirmBars:  quant.IntBounds{Min: 1, Max: 4},
	VolN:                  quant.IntBounds{Min: 10, Max: 60},
	FastEMAN:              quant.IntBounds{Min: 30, Max: 90},
	SlowEMAN:              quant.IntBounds{Min: 80, Max: 240},
	CooldownBars:          quant.IntBounds{Min: 0, Max: 30},
	MismatchToleranceBars: quant.IntBounds{Min: 10, Max: 60},
}

var cyclebreakFloatBounds = struct {
	SigmaFloor            quant.FloatBounds
	EntryBufferZ          quant.FloatBounds
	AddBufferZ            quant.FloatBounds
	ProbeWeight           quant.FloatBounds
	TrendWeight           quant.FloatBounds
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
	EntryBufferZ:          quant.FloatBounds{Min: 0.000, Max: 1.500},
	AddBufferZ:            quant.FloatBounds{Min: 0.100, Max: 2.000},
	ProbeWeight:           quant.FloatBounds{Min: 0.200, Max: 0.700},
	TrendWeight:           quant.FloatBounds{Min: 0.500, Max: 1.000},
	MaxWeightCap:          quant.FloatBounds{Min: 0.600, Max: 1.000},
	RebalanceBand:         quant.FloatBounds{Min: 0.010, Max: 0.080},
	MaxWeightStep:         quant.FloatBounds{Min: 0.150, Max: 0.900},
	TopRiskWeight:         quant.FloatBounds{Min: 0.350, Max: 0.950},
	BottomBoostWeight:     quant.FloatBounds{Min: 0.000, Max: 0.250},
	LowConfidenceWeight:   quant.FloatBounds{Min: 0.150, Max: 0.600},
	TrailingStopPct:       quant.FloatBounds{Min: 0.100, Max: 0.400},
	RunnerProfitPct:       quant.FloatBounds{Min: 0.200, Max: 1.200},
	RunnerTrailingStopPct: quant.FloatBounds{Min: 0.250, Max: 0.600},
	MinRunnerWeight:       quant.FloatBounds{Min: 0.450, Max: 1.000},
}

func (CyclebreakEvolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	base := cyclebreak.DefaultConfig()
	base.TopBandDays = sampleInt(rng, cyclebreakIntBounds.TopBandDays)
	base.BottomBandDays = sampleInt(rng, cyclebreakIntBounds.BottomBandDays)
	base.ReversalN = sampleInt(rng, cyclebreakIntBounds.ReversalN)
	base.EntryN = sampleInt(rng, cyclebreakIntBounds.EntryN)
	base.AddN = sampleInt(rng, cyclebreakIntBounds.AddN)
	base.ExitN = sampleInt(rng, cyclebreakIntBounds.ExitN)
	base.HardExitN = sampleInt(rng, cyclebreakIntBounds.HardExitN)
	base.ConfirmBars = sampleInt(rng, cyclebreakIntBounds.ConfirmBars)
	base.SoftBreakConfirmBars = sampleInt(rng, cyclebreakIntBounds.SoftBreakConfirmBars)
	base.VolN = sampleInt(rng, cyclebreakIntBounds.VolN)
	base.FastEMAN = sampleInt(rng, cyclebreakIntBounds.FastEMAN)
	base.SlowEMAN = sampleInt(rng, cyclebreakIntBounds.SlowEMAN)
	base.CooldownBars = sampleInt(rng, cyclebreakIntBounds.CooldownBars)
	base.MismatchToleranceBars = sampleInt(rng, cyclebreakIntBounds.MismatchToleranceBars)
	base.SigmaFloor = sampleFloat(rng, cyclebreakFloatBounds.SigmaFloor)
	base.EntryBufferZ = sampleFloat(rng, cyclebreakFloatBounds.EntryBufferZ)
	base.AddBufferZ = sampleFloat(rng, cyclebreakFloatBounds.AddBufferZ)
	base.ProbeWeight = sampleFloat(rng, cyclebreakFloatBounds.ProbeWeight)
	base.TrendWeight = sampleFloat(rng, cyclebreakFloatBounds.TrendWeight)
	base.MaxWeightCap = sampleFloat(rng, cyclebreakFloatBounds.MaxWeightCap)
	base.RebalanceBand = sampleFloat(rng, cyclebreakFloatBounds.RebalanceBand)
	base.MaxWeightStep = sampleFloat(rng, cyclebreakFloatBounds.MaxWeightStep)
	base.TopRiskWeight = sampleFloat(rng, cyclebreakFloatBounds.TopRiskWeight)
	base.BottomBoostWeight = sampleFloat(rng, cyclebreakFloatBounds.BottomBoostWeight)
	base.LowConfidenceWeight = sampleFloat(rng, cyclebreakFloatBounds.LowConfidenceWeight)
	base.TrailingStopPct = sampleFloat(rng, cyclebreakFloatBounds.TrailingStopPct)
	base.RunnerProfitPct = sampleFloat(rng, cyclebreakFloatBounds.RunnerProfitPct)
	base.RunnerTrailingStopPct = sampleFloat(rng, cyclebreakFloatBounds.RunnerTrailingStopPct)
	base.MinRunnerWeight = sampleFloat(rng, cyclebreakFloatBounds.MinRunnerWeight)
	return cyclebreak.ClampConfig(base)
}

func (CyclebreakEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toCyclebreakConfig(gene)
	c.TopBandDays = mutateInt(rng, c.TopBandDays, cyclebreakIntBounds.TopBandDays, prob, scale)
	c.BottomBandDays = mutateInt(rng, c.BottomBandDays, cyclebreakIntBounds.BottomBandDays, prob, scale)
	c.ReversalN = mutateInt(rng, c.ReversalN, cyclebreakIntBounds.ReversalN, prob, scale)
	c.EntryN = mutateInt(rng, c.EntryN, cyclebreakIntBounds.EntryN, prob, scale)
	c.AddN = mutateInt(rng, c.AddN, cyclebreakIntBounds.AddN, prob, scale)
	c.ExitN = mutateInt(rng, c.ExitN, cyclebreakIntBounds.ExitN, prob, scale)
	c.HardExitN = mutateInt(rng, c.HardExitN, cyclebreakIntBounds.HardExitN, prob, scale)
	c.ConfirmBars = mutateInt(rng, c.ConfirmBars, cyclebreakIntBounds.ConfirmBars, prob, scale)
	c.SoftBreakConfirmBars = mutateInt(rng, c.SoftBreakConfirmBars, cyclebreakIntBounds.SoftBreakConfirmBars, prob, scale)
	c.VolN = mutateInt(rng, c.VolN, cyclebreakIntBounds.VolN, prob, scale)
	c.FastEMAN = mutateInt(rng, c.FastEMAN, cyclebreakIntBounds.FastEMAN, prob, scale)
	c.SlowEMAN = mutateInt(rng, c.SlowEMAN, cyclebreakIntBounds.SlowEMAN, prob, scale)
	c.CooldownBars = mutateInt(rng, c.CooldownBars, cyclebreakIntBounds.CooldownBars, prob, scale)
	c.MismatchToleranceBars = mutateInt(rng, c.MismatchToleranceBars, cyclebreakIntBounds.MismatchToleranceBars, prob, scale)
	c.SigmaFloor = mutateFloat(rng, c.SigmaFloor, cyclebreakFloatBounds.SigmaFloor, prob, scale)
	c.EntryBufferZ = mutateFloat(rng, c.EntryBufferZ, cyclebreakFloatBounds.EntryBufferZ, prob, scale)
	c.AddBufferZ = mutateFloat(rng, c.AddBufferZ, cyclebreakFloatBounds.AddBufferZ, prob, scale)
	c.ProbeWeight = mutateFloat(rng, c.ProbeWeight, cyclebreakFloatBounds.ProbeWeight, prob, scale)
	c.TrendWeight = mutateFloat(rng, c.TrendWeight, cyclebreakFloatBounds.TrendWeight, prob, scale)
	c.MaxWeightCap = mutateFloat(rng, c.MaxWeightCap, cyclebreakFloatBounds.MaxWeightCap, prob, scale)
	c.RebalanceBand = mutateFloat(rng, c.RebalanceBand, cyclebreakFloatBounds.RebalanceBand, prob, scale)
	c.MaxWeightStep = mutateFloat(rng, c.MaxWeightStep, cyclebreakFloatBounds.MaxWeightStep, prob, scale)
	c.TopRiskWeight = mutateFloat(rng, c.TopRiskWeight, cyclebreakFloatBounds.TopRiskWeight, prob, scale)
	c.BottomBoostWeight = mutateFloat(rng, c.BottomBoostWeight, cyclebreakFloatBounds.BottomBoostWeight, prob, scale)
	c.LowConfidenceWeight = mutateFloat(rng, c.LowConfidenceWeight, cyclebreakFloatBounds.LowConfidenceWeight, prob, scale)
	c.TrailingStopPct = mutateFloat(rng, c.TrailingStopPct, cyclebreakFloatBounds.TrailingStopPct, prob, scale)
	c.RunnerProfitPct = mutateFloat(rng, c.RunnerProfitPct, cyclebreakFloatBounds.RunnerProfitPct, prob, scale)
	c.RunnerTrailingStopPct = mutateFloat(rng, c.RunnerTrailingStopPct, cyclebreakFloatBounds.RunnerTrailingStopPct, prob, scale)
	c.MinRunnerWeight = mutateFloat(rng, c.MinRunnerWeight, cyclebreakFloatBounds.MinRunnerWeight, prob, scale)
	return cyclebreak.ClampConfig(c)
}

func (CyclebreakEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toCyclebreakConfig(parentA)
	b := toCyclebreakConfig(parentB)
	child := cyclebreak.DefaultConfig()
	child.TopBandDays = pickInt(rng, a.TopBandDays, b.TopBandDays)
	child.BottomBandDays = pickInt(rng, a.BottomBandDays, b.BottomBandDays)
	child.ReversalN = pickInt(rng, a.ReversalN, b.ReversalN)
	child.EntryN = pickInt(rng, a.EntryN, b.EntryN)
	child.AddN = pickInt(rng, a.AddN, b.AddN)
	child.ExitN = pickInt(rng, a.ExitN, b.ExitN)
	child.HardExitN = pickInt(rng, a.HardExitN, b.HardExitN)
	child.ConfirmBars = pickInt(rng, a.ConfirmBars, b.ConfirmBars)
	child.SoftBreakConfirmBars = pickInt(rng, a.SoftBreakConfirmBars, b.SoftBreakConfirmBars)
	child.VolN = pickInt(rng, a.VolN, b.VolN)
	child.FastEMAN = pickInt(rng, a.FastEMAN, b.FastEMAN)
	child.SlowEMAN = pickInt(rng, a.SlowEMAN, b.SlowEMAN)
	child.CooldownBars = pickInt(rng, a.CooldownBars, b.CooldownBars)
	child.MismatchToleranceBars = pickInt(rng, a.MismatchToleranceBars, b.MismatchToleranceBars)
	child.SigmaFloor = pickFloat(rng, a.SigmaFloor, b.SigmaFloor)
	child.EntryBufferZ = pickFloat(rng, a.EntryBufferZ, b.EntryBufferZ)
	child.AddBufferZ = pickFloat(rng, a.AddBufferZ, b.AddBufferZ)
	child.ProbeWeight = pickFloat(rng, a.ProbeWeight, b.ProbeWeight)
	child.TrendWeight = pickFloat(rng, a.TrendWeight, b.TrendWeight)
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
	return cyclebreak.ClampConfig(child)
}

func (CyclebreakEvolvable) Fingerprint(gene Gene) string {
	c := toCyclebreakConfig(gene)
	hasher := fnv.New64a()
	writeInt(hasher, int64(c.TopBandDays))
	writeInt(hasher, int64(c.BottomBandDays))
	writeInt(hasher, int64(c.ReversalN))
	writeInt(hasher, int64(c.EntryN))
	writeInt(hasher, int64(c.AddN))
	writeInt(hasher, int64(c.ExitN))
	writeInt(hasher, int64(c.HardExitN))
	writeInt(hasher, int64(c.ConfirmBars))
	writeInt(hasher, int64(c.SoftBreakConfirmBars))
	writeInt(hasher, int64(c.VolN))
	writeInt(hasher, int64(c.FastEMAN))
	writeInt(hasher, int64(c.SlowEMAN))
	writeInt(hasher, int64(c.CooldownBars))
	writeInt(hasher, int64(c.MismatchToleranceBars))
	writeQuantizedFloat(hasher, c.SigmaFloor)
	writeQuantizedFloat(hasher, c.EntryBufferZ)
	writeQuantizedFloat(hasher, c.AddBufferZ)
	writeQuantizedFloat(hasher, c.ProbeWeight)
	writeQuantizedFloat(hasher, c.TrendWeight)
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

func (e CyclebreakEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := cyclebreak.Params{
		Config:     toCyclebreakConfig(gene),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindows(ctx, e.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunCyclebreakWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (CyclebreakEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return cyclebreak.DefaultConfig()
	}
	params, err := cyclebreak.DecodeParams(raw)
	if err != nil {
		return cyclebreak.DefaultConfig()
	}
	return cyclebreak.ClampConfig(params.Config)
}

func (CyclebreakEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := cyclebreak.DefaultParams()
	params.Config = toCyclebreakConfig(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return cyclebreak.EncodeParams(params)
}

func toCyclebreakConfig(gene Gene) cyclebreak.Config {
	c, ok := gene.(cyclebreak.Config)
	if !ok {
		return cyclebreak.DefaultConfig()
	}
	return cyclebreak.ClampConfig(c)
}
