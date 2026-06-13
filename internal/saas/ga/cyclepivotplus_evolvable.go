package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivotplus"
)

type CyclePivotPlusEvolvable struct{}

func NewCyclePivotPlusEvolvable() EvolvableStrategy {
	return CyclePivotPlusEvolvable{}
}

func (CyclePivotPlusEvolvable) StrategyID() string {
	return cyclepivotplus.StrategyID
}

var cyclepivotplusIntBounds = struct {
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

var cyclepivotplusFloatBounds = struct {
	SigmaFloor            quant.FloatBounds
	BottomScoreThreshold  quant.FloatBounds
	TopScoreThreshold     quant.FloatBounds
	BottomDiscountZ       quant.FloatBounds
	BottomReversalZ       quant.FloatBounds
	BottomFailPct         quant.FloatBounds
	TopHarvestDrawdownPct quant.FloatBounds
	TopBreakDrawdownPct   quant.FloatBounds
	TopDrawdownPct        quant.FloatBounds
	TopReentryPct         quant.FloatBounds
	FloatBreakoutZ        quant.FloatBounds
	FloatWeaknessZ        quant.FloatBounds
	HoldWeight            quant.FloatBounds
	BottomProbeWeight     quant.FloatBounds
	BottomConfirmWeight   quant.FloatBounds
	BottomRetryWeight     quant.FloatBounds
	TopHarvestWeight      quant.FloatBounds
	TopBreakWeight        quant.FloatBounds
	TopEscapeWeight       quant.FloatBounds
	TopReentryWeight      quant.FloatBounds
	FloatOverlayWeight    quant.FloatBounds
	MaxWeightCap          quant.FloatBounds
	RebalanceBand         quant.FloatBounds
	MaxWeightStep         quant.FloatBounds
}{
	SigmaFloor:            quant.FloatBounds{Min: 0.001, Max: 0.080},
	BottomScoreThreshold:  quant.FloatBounds{Min: 0.150, Max: 0.550},
	TopScoreThreshold:     quant.FloatBounds{Min: 0.150, Max: 0.550},
	BottomDiscountZ:       quant.FloatBounds{Min: 0.100, Max: 2.000},
	BottomReversalZ:       quant.FloatBounds{Min: 0.000, Max: 1.200},
	BottomFailPct:         quant.FloatBounds{Min: 0.080, Max: 0.350},
	TopHarvestDrawdownPct: quant.FloatBounds{Min: 0.080, Max: 0.220},
	TopBreakDrawdownPct:   quant.FloatBounds{Min: 0.140, Max: 0.340},
	TopDrawdownPct:        quant.FloatBounds{Min: 0.120, Max: 0.450},
	TopReentryPct:         quant.FloatBounds{Min: 0.050, Max: 0.250},
	FloatBreakoutZ:        quant.FloatBounds{Min: 0.000, Max: 1.200},
	FloatWeaknessZ:        quant.FloatBounds{Min: 0.000, Max: 1.200},
	HoldWeight:            quant.FloatBounds{Min: 0.550, Max: 0.950},
	BottomProbeWeight:     quant.FloatBounds{Min: 0.200, Max: 0.700},
	BottomConfirmWeight:   quant.FloatBounds{Min: 0.700, Max: 1.000},
	BottomRetryWeight:     quant.FloatBounds{Min: 0.000, Max: 0.250},
	TopHarvestWeight:      quant.FloatBounds{Min: 0.650, Max: 0.900},
	TopBreakWeight:        quant.FloatBounds{Min: 0.350, Max: 0.650},
	TopEscapeWeight:       quant.FloatBounds{Min: 0.000, Max: 0.300},
	TopReentryWeight:      quant.FloatBounds{Min: 0.500, Max: 0.900},
	FloatOverlayWeight:    quant.FloatBounds{Min: 0.000, Max: 0.200},
	MaxWeightCap:          quant.FloatBounds{Min: 0.700, Max: 1.000},
	RebalanceBand:         quant.FloatBounds{Min: 0.010, Max: 0.080},
	MaxWeightStep:         quant.FloatBounds{Min: 0.200, Max: 0.900},
}

func (CyclePivotPlusEvolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	base := cyclepivotplus.DefaultConfig()
	base.TopBandDays = sampleInt(rng, cyclepivotplusIntBounds.TopBandDays)
	base.BottomBandDays = sampleInt(rng, cyclepivotplusIntBounds.BottomBandDays)
	base.BottomLookbackN = sampleInt(rng, cyclepivotplusIntBounds.BottomLookbackN)
	base.BottomReversalN = sampleInt(rng, cyclepivotplusIntBounds.BottomReversalN)
	base.TopExitN = sampleInt(rng, cyclepivotplusIntBounds.TopExitN)
	base.FloatBreakoutN = sampleInt(rng, cyclepivotplusIntBounds.FloatBreakoutN)
	base.VolN = sampleInt(rng, cyclepivotplusIntBounds.VolN)
	base.FastEMAN = sampleInt(rng, cyclepivotplusIntBounds.FastEMAN)
	base.SlowEMAN = sampleInt(rng, cyclepivotplusIntBounds.SlowEMAN)
	base.ConfirmBars = sampleInt(rng, cyclepivotplusIntBounds.ConfirmBars)
	base.BottomCooldownBars = sampleInt(rng, cyclepivotplusIntBounds.BottomCooldownBars)
	base.TopCooldownBars = sampleInt(rng, cyclepivotplusIntBounds.TopCooldownBars)
	base.SigmaFloor = sampleFloat(rng, cyclepivotplusFloatBounds.SigmaFloor)
	base.BottomScoreThreshold = sampleFloat(rng, cyclepivotplusFloatBounds.BottomScoreThreshold)
	base.TopScoreThreshold = sampleFloat(rng, cyclepivotplusFloatBounds.TopScoreThreshold)
	base.BottomDiscountZ = sampleFloat(rng, cyclepivotplusFloatBounds.BottomDiscountZ)
	base.BottomReversalZ = sampleFloat(rng, cyclepivotplusFloatBounds.BottomReversalZ)
	base.BottomFailPct = sampleFloat(rng, cyclepivotplusFloatBounds.BottomFailPct)
	base.TopHarvestDrawdownPct = sampleFloat(rng, cyclepivotplusFloatBounds.TopHarvestDrawdownPct)
	base.TopBreakDrawdownPct = sampleFloat(rng, cyclepivotplusFloatBounds.TopBreakDrawdownPct)
	base.TopDrawdownPct = sampleFloat(rng, cyclepivotplusFloatBounds.TopDrawdownPct)
	base.TopReentryPct = sampleFloat(rng, cyclepivotplusFloatBounds.TopReentryPct)
	base.FloatBreakoutZ = sampleFloat(rng, cyclepivotplusFloatBounds.FloatBreakoutZ)
	base.FloatWeaknessZ = sampleFloat(rng, cyclepivotplusFloatBounds.FloatWeaknessZ)
	base.HoldWeight = sampleFloat(rng, cyclepivotplusFloatBounds.HoldWeight)
	base.BottomProbeWeight = sampleFloat(rng, cyclepivotplusFloatBounds.BottomProbeWeight)
	base.BottomConfirmWeight = sampleFloat(rng, cyclepivotplusFloatBounds.BottomConfirmWeight)
	base.BottomRetryWeight = sampleFloat(rng, cyclepivotplusFloatBounds.BottomRetryWeight)
	base.TopHarvestWeight = sampleFloat(rng, cyclepivotplusFloatBounds.TopHarvestWeight)
	base.TopBreakWeight = sampleFloat(rng, cyclepivotplusFloatBounds.TopBreakWeight)
	base.TopEscapeWeight = sampleFloat(rng, cyclepivotplusFloatBounds.TopEscapeWeight)
	base.TopReentryWeight = sampleFloat(rng, cyclepivotplusFloatBounds.TopReentryWeight)
	base.FloatOverlayWeight = sampleFloat(rng, cyclepivotplusFloatBounds.FloatOverlayWeight)
	base.MaxWeightCap = sampleFloat(rng, cyclepivotplusFloatBounds.MaxWeightCap)
	base.RebalanceBand = sampleFloat(rng, cyclepivotplusFloatBounds.RebalanceBand)
	base.MaxWeightStep = sampleFloat(rng, cyclepivotplusFloatBounds.MaxWeightStep)
	return cyclepivotplus.ClampConfig(base)
}

func (CyclePivotPlusEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toCyclePivotPlusConfig(gene)
	c.TopBandDays = mutateInt(rng, c.TopBandDays, cyclepivotplusIntBounds.TopBandDays, prob, scale)
	c.BottomBandDays = mutateInt(rng, c.BottomBandDays, cyclepivotplusIntBounds.BottomBandDays, prob, scale)
	c.BottomLookbackN = mutateInt(rng, c.BottomLookbackN, cyclepivotplusIntBounds.BottomLookbackN, prob, scale)
	c.BottomReversalN = mutateInt(rng, c.BottomReversalN, cyclepivotplusIntBounds.BottomReversalN, prob, scale)
	c.TopExitN = mutateInt(rng, c.TopExitN, cyclepivotplusIntBounds.TopExitN, prob, scale)
	c.FloatBreakoutN = mutateInt(rng, c.FloatBreakoutN, cyclepivotplusIntBounds.FloatBreakoutN, prob, scale)
	c.VolN = mutateInt(rng, c.VolN, cyclepivotplusIntBounds.VolN, prob, scale)
	c.FastEMAN = mutateInt(rng, c.FastEMAN, cyclepivotplusIntBounds.FastEMAN, prob, scale)
	c.SlowEMAN = mutateInt(rng, c.SlowEMAN, cyclepivotplusIntBounds.SlowEMAN, prob, scale)
	c.ConfirmBars = mutateInt(rng, c.ConfirmBars, cyclepivotplusIntBounds.ConfirmBars, prob, scale)
	c.BottomCooldownBars = mutateInt(rng, c.BottomCooldownBars, cyclepivotplusIntBounds.BottomCooldownBars, prob, scale)
	c.TopCooldownBars = mutateInt(rng, c.TopCooldownBars, cyclepivotplusIntBounds.TopCooldownBars, prob, scale)
	c.SigmaFloor = mutateFloat(rng, c.SigmaFloor, cyclepivotplusFloatBounds.SigmaFloor, prob, scale)
	c.BottomScoreThreshold = mutateFloat(rng, c.BottomScoreThreshold, cyclepivotplusFloatBounds.BottomScoreThreshold, prob, scale)
	c.TopScoreThreshold = mutateFloat(rng, c.TopScoreThreshold, cyclepivotplusFloatBounds.TopScoreThreshold, prob, scale)
	c.BottomDiscountZ = mutateFloat(rng, c.BottomDiscountZ, cyclepivotplusFloatBounds.BottomDiscountZ, prob, scale)
	c.BottomReversalZ = mutateFloat(rng, c.BottomReversalZ, cyclepivotplusFloatBounds.BottomReversalZ, prob, scale)
	c.BottomFailPct = mutateFloat(rng, c.BottomFailPct, cyclepivotplusFloatBounds.BottomFailPct, prob, scale)
	c.TopHarvestDrawdownPct = mutateFloat(rng, c.TopHarvestDrawdownPct, cyclepivotplusFloatBounds.TopHarvestDrawdownPct, prob, scale)
	c.TopBreakDrawdownPct = mutateFloat(rng, c.TopBreakDrawdownPct, cyclepivotplusFloatBounds.TopBreakDrawdownPct, prob, scale)
	c.TopDrawdownPct = mutateFloat(rng, c.TopDrawdownPct, cyclepivotplusFloatBounds.TopDrawdownPct, prob, scale)
	c.TopReentryPct = mutateFloat(rng, c.TopReentryPct, cyclepivotplusFloatBounds.TopReentryPct, prob, scale)
	c.FloatBreakoutZ = mutateFloat(rng, c.FloatBreakoutZ, cyclepivotplusFloatBounds.FloatBreakoutZ, prob, scale)
	c.FloatWeaknessZ = mutateFloat(rng, c.FloatWeaknessZ, cyclepivotplusFloatBounds.FloatWeaknessZ, prob, scale)
	c.HoldWeight = mutateFloat(rng, c.HoldWeight, cyclepivotplusFloatBounds.HoldWeight, prob, scale)
	c.BottomProbeWeight = mutateFloat(rng, c.BottomProbeWeight, cyclepivotplusFloatBounds.BottomProbeWeight, prob, scale)
	c.BottomConfirmWeight = mutateFloat(rng, c.BottomConfirmWeight, cyclepivotplusFloatBounds.BottomConfirmWeight, prob, scale)
	c.BottomRetryWeight = mutateFloat(rng, c.BottomRetryWeight, cyclepivotplusFloatBounds.BottomRetryWeight, prob, scale)
	c.TopHarvestWeight = mutateFloat(rng, c.TopHarvestWeight, cyclepivotplusFloatBounds.TopHarvestWeight, prob, scale)
	c.TopBreakWeight = mutateFloat(rng, c.TopBreakWeight, cyclepivotplusFloatBounds.TopBreakWeight, prob, scale)
	c.TopEscapeWeight = mutateFloat(rng, c.TopEscapeWeight, cyclepivotplusFloatBounds.TopEscapeWeight, prob, scale)
	c.TopReentryWeight = mutateFloat(rng, c.TopReentryWeight, cyclepivotplusFloatBounds.TopReentryWeight, prob, scale)
	c.FloatOverlayWeight = mutateFloat(rng, c.FloatOverlayWeight, cyclepivotplusFloatBounds.FloatOverlayWeight, prob, scale)
	c.MaxWeightCap = mutateFloat(rng, c.MaxWeightCap, cyclepivotplusFloatBounds.MaxWeightCap, prob, scale)
	c.RebalanceBand = mutateFloat(rng, c.RebalanceBand, cyclepivotplusFloatBounds.RebalanceBand, prob, scale)
	c.MaxWeightStep = mutateFloat(rng, c.MaxWeightStep, cyclepivotplusFloatBounds.MaxWeightStep, prob, scale)
	return cyclepivotplus.ClampConfig(c)
}

func (CyclePivotPlusEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toCyclePivotPlusConfig(parentA)
	b := toCyclePivotPlusConfig(parentB)
	child := cyclepivotplus.DefaultConfig()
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
	child.TopHarvestDrawdownPct = pickFloat(rng, a.TopHarvestDrawdownPct, b.TopHarvestDrawdownPct)
	child.TopBreakDrawdownPct = pickFloat(rng, a.TopBreakDrawdownPct, b.TopBreakDrawdownPct)
	child.TopDrawdownPct = pickFloat(rng, a.TopDrawdownPct, b.TopDrawdownPct)
	child.TopReentryPct = pickFloat(rng, a.TopReentryPct, b.TopReentryPct)
	child.FloatBreakoutZ = pickFloat(rng, a.FloatBreakoutZ, b.FloatBreakoutZ)
	child.FloatWeaknessZ = pickFloat(rng, a.FloatWeaknessZ, b.FloatWeaknessZ)
	child.HoldWeight = pickFloat(rng, a.HoldWeight, b.HoldWeight)
	child.BottomProbeWeight = pickFloat(rng, a.BottomProbeWeight, b.BottomProbeWeight)
	child.BottomConfirmWeight = pickFloat(rng, a.BottomConfirmWeight, b.BottomConfirmWeight)
	child.BottomRetryWeight = pickFloat(rng, a.BottomRetryWeight, b.BottomRetryWeight)
	child.TopHarvestWeight = pickFloat(rng, a.TopHarvestWeight, b.TopHarvestWeight)
	child.TopBreakWeight = pickFloat(rng, a.TopBreakWeight, b.TopBreakWeight)
	child.TopEscapeWeight = pickFloat(rng, a.TopEscapeWeight, b.TopEscapeWeight)
	child.TopReentryWeight = pickFloat(rng, a.TopReentryWeight, b.TopReentryWeight)
	child.FloatOverlayWeight = pickFloat(rng, a.FloatOverlayWeight, b.FloatOverlayWeight)
	child.MaxWeightCap = pickFloat(rng, a.MaxWeightCap, b.MaxWeightCap)
	child.RebalanceBand = pickFloat(rng, a.RebalanceBand, b.RebalanceBand)
	child.MaxWeightStep = pickFloat(rng, a.MaxWeightStep, b.MaxWeightStep)
	return cyclepivotplus.ClampConfig(child)
}

func (CyclePivotPlusEvolvable) Fingerprint(gene Gene) string {
	c := toCyclePivotPlusConfig(gene)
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
	writeQuantizedFloat(hasher, c.TopHarvestDrawdownPct)
	writeQuantizedFloat(hasher, c.TopBreakDrawdownPct)
	writeQuantizedFloat(hasher, c.TopDrawdownPct)
	writeQuantizedFloat(hasher, c.TopReentryPct)
	writeQuantizedFloat(hasher, c.FloatBreakoutZ)
	writeQuantizedFloat(hasher, c.FloatWeaknessZ)
	writeQuantizedFloat(hasher, c.HoldWeight)
	writeQuantizedFloat(hasher, c.BottomProbeWeight)
	writeQuantizedFloat(hasher, c.BottomConfirmWeight)
	writeQuantizedFloat(hasher, c.BottomRetryWeight)
	writeQuantizedFloat(hasher, c.TopHarvestWeight)
	writeQuantizedFloat(hasher, c.TopBreakWeight)
	writeQuantizedFloat(hasher, c.TopEscapeWeight)
	writeQuantizedFloat(hasher, c.TopReentryWeight)
	writeQuantizedFloat(hasher, c.FloatOverlayWeight)
	writeQuantizedFloat(hasher, c.MaxWeightCap)
	writeQuantizedFloat(hasher, c.RebalanceBand)
	writeQuantizedFloat(hasher, c.MaxWeightStep)
	return hashString(hasher.Sum64())
}

func (e CyclePivotPlusEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := cyclepivotplus.Params{
		Config:     toCyclePivotPlusConfig(gene),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindows(ctx, e.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunCyclePivotPlusWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (CyclePivotPlusEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return cyclepivotplus.DefaultConfig()
	}
	params, err := cyclepivotplus.DecodeParams(raw)
	if err != nil {
		return cyclepivotplus.DefaultConfig()
	}
	return cyclepivotplus.ClampConfig(params.Config)
}

func (CyclePivotPlusEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := cyclepivotplus.DefaultParams()
	params.Config = toCyclePivotPlusConfig(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return cyclepivotplus.EncodeParams(params)
}

func toCyclePivotPlusConfig(gene Gene) cyclepivotplus.Config {
	c, ok := gene.(cyclepivotplus.Config)
	if !ok {
		return cyclepivotplus.DefaultConfig()
	}
	return cyclepivotplus.ClampConfig(c)
}
