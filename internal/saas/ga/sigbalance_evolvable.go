package ga

import (
	"context"
	"encoding/binary"
	"hash"
	"hash/fnv"
	"math"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/sigbalance"
)

const fatalMaxDrawdown = 0.88

type SigbalanceEvolvable struct{}

func NewSigbalanceEvolvable() EvolvableStrategy {
	return SigbalanceEvolvable{}
}

func (SigbalanceEvolvable) StrategyID() string {
	return sigbalance.StrategyID
}

func (SigbalanceEvolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := quant.Chromosome{
		MicroReservePct:           sampleFloat(rng, quant.HardBounds.MicroReservePct),
		Beta:                      sampleFloat(rng, quant.HardBounds.Beta),
		Gamma:                     sampleFloat(rng, quant.HardBounds.Gamma),
		SigmaFloor:                sampleFloat(rng, quant.HardBounds.SigmaFloor),
		SignalWeightMeanRev:       sampleFloat(rng, quant.HardBounds.SignalWeightMeanRev),
		SignalWeightTrend:         sampleFloat(rng, quant.HardBounds.SignalWeightTrend),
		SignalWeightAccel:         sampleFloat(rng, quant.HardBounds.SignalWeightAccel),
		MicroDeltaWeightThreshold: sampleFloat(rng, quant.HardBounds.MicroDeltaWeightThreshold),
		MicroVolRatioThreshold:    sampleFloat(rng, quant.HardBounds.MicroVolRatioThreshold),
		MacroBaseOrderPct:         sampleFloat(rng, quant.HardBounds.MacroBaseOrderPct),
		MacroDiscountZ:            sampleFloat(rng, quant.HardBounds.MacroDiscountZ),
		MacroBearOrderBoost:       sampleFloat(rng, quant.HardBounds.MacroBearOrderBoost),
		MacroPanicOrderBoost:      sampleFloat(rng, quant.HardBounds.MacroPanicOrderBoost),
		MacroCadenceDays:          sampleInt(rng, quant.HardBounds.MacroCadenceDays),
		MacroMaxIdleDays:          sampleInt(rng, quant.HardBounds.MacroMaxIdleDays),
		ReleaseMinAgeDays:         sampleInt(rng, quant.HardBounds.ReleaseMinAgeDays),
		ReleaseSoftCapPct:         sampleFloat(rng, quant.HardBounds.ReleaseSoftCapPct),
		ReleaseHardCapPct:         sampleFloat(rng, quant.HardBounds.ReleaseHardCapPct),
		ReleaseProfitZ:            sampleFloat(rng, quant.HardBounds.ReleaseProfitZ),
	}
	return quant.ClampChromosome(c)
}

func (SigbalanceEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toChromosome(gene)

	c.MicroReservePct = mutateFloat(rng, c.MicroReservePct, quant.HardBounds.MicroReservePct, prob, scale)
	c.Beta = mutateFloat(rng, c.Beta, quant.HardBounds.Beta, prob, scale)
	c.Gamma = mutateFloat(rng, c.Gamma, quant.HardBounds.Gamma, prob, scale)
	c.SigmaFloor = mutateFloat(rng, c.SigmaFloor, quant.HardBounds.SigmaFloor, prob, scale)
	c.SignalWeightMeanRev = mutateFloat(rng, c.SignalWeightMeanRev, quant.HardBounds.SignalWeightMeanRev, prob, scale)
	c.SignalWeightTrend = mutateFloat(rng, c.SignalWeightTrend, quant.HardBounds.SignalWeightTrend, prob, scale)
	c.SignalWeightAccel = mutateFloat(rng, c.SignalWeightAccel, quant.HardBounds.SignalWeightAccel, prob, scale)
	c.MicroDeltaWeightThreshold = mutateFloat(rng, c.MicroDeltaWeightThreshold, quant.HardBounds.MicroDeltaWeightThreshold, prob, scale)
	c.MicroVolRatioThreshold = mutateFloat(rng, c.MicroVolRatioThreshold, quant.HardBounds.MicroVolRatioThreshold, prob, scale)
	c.MacroBaseOrderPct = mutateFloat(rng, c.MacroBaseOrderPct, quant.HardBounds.MacroBaseOrderPct, prob, scale)
	c.MacroDiscountZ = mutateFloat(rng, c.MacroDiscountZ, quant.HardBounds.MacroDiscountZ, prob, scale)
	c.MacroBearOrderBoost = mutateFloat(rng, c.MacroBearOrderBoost, quant.HardBounds.MacroBearOrderBoost, prob, scale)
	c.MacroPanicOrderBoost = mutateFloat(rng, c.MacroPanicOrderBoost, quant.HardBounds.MacroPanicOrderBoost, prob, scale)
	c.MacroCadenceDays = mutateInt(rng, c.MacroCadenceDays, quant.HardBounds.MacroCadenceDays, prob, scale)
	c.MacroMaxIdleDays = mutateInt(rng, c.MacroMaxIdleDays, quant.HardBounds.MacroMaxIdleDays, prob, scale)
	c.ReleaseMinAgeDays = mutateInt(rng, c.ReleaseMinAgeDays, quant.HardBounds.ReleaseMinAgeDays, prob, scale)
	c.ReleaseSoftCapPct = mutateFloat(rng, c.ReleaseSoftCapPct, quant.HardBounds.ReleaseSoftCapPct, prob, scale)
	c.ReleaseHardCapPct = mutateFloat(rng, c.ReleaseHardCapPct, quant.HardBounds.ReleaseHardCapPct, prob, scale)
	c.ReleaseProfitZ = mutateFloat(rng, c.ReleaseProfitZ, quant.HardBounds.ReleaseProfitZ, prob, scale)

	return quant.ClampChromosome(c)
}

func (SigbalanceEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toChromosome(parentA)
	b := toChromosome(parentB)

	child := quant.Chromosome{
		MicroReservePct:           pickFloat(rng, a.MicroReservePct, b.MicroReservePct),
		Beta:                      pickFloat(rng, a.Beta, b.Beta),
		Gamma:                     pickFloat(rng, a.Gamma, b.Gamma),
		SigmaFloor:                pickFloat(rng, a.SigmaFloor, b.SigmaFloor),
		SignalWeightMeanRev:       pickFloat(rng, a.SignalWeightMeanRev, b.SignalWeightMeanRev),
		SignalWeightTrend:         pickFloat(rng, a.SignalWeightTrend, b.SignalWeightTrend),
		SignalWeightAccel:         pickFloat(rng, a.SignalWeightAccel, b.SignalWeightAccel),
		MicroDeltaWeightThreshold: pickFloat(rng, a.MicroDeltaWeightThreshold, b.MicroDeltaWeightThreshold),
		MicroVolRatioThreshold:    pickFloat(rng, a.MicroVolRatioThreshold, b.MicroVolRatioThreshold),
		MacroBaseOrderPct:         pickFloat(rng, a.MacroBaseOrderPct, b.MacroBaseOrderPct),
		MacroDiscountZ:            pickFloat(rng, a.MacroDiscountZ, b.MacroDiscountZ),
		MacroBearOrderBoost:       pickFloat(rng, a.MacroBearOrderBoost, b.MacroBearOrderBoost),
		MacroPanicOrderBoost:      pickFloat(rng, a.MacroPanicOrderBoost, b.MacroPanicOrderBoost),
		MacroCadenceDays:          pickInt(rng, a.MacroCadenceDays, b.MacroCadenceDays),
		MacroMaxIdleDays:          pickInt(rng, a.MacroMaxIdleDays, b.MacroMaxIdleDays),
		ReleaseMinAgeDays:         pickInt(rng, a.ReleaseMinAgeDays, b.ReleaseMinAgeDays),
		ReleaseSoftCapPct:         pickFloat(rng, a.ReleaseSoftCapPct, b.ReleaseSoftCapPct),
		ReleaseHardCapPct:         pickFloat(rng, a.ReleaseHardCapPct, b.ReleaseHardCapPct),
		ReleaseProfitZ:            pickFloat(rng, a.ReleaseProfitZ, b.ReleaseProfitZ),
	}

	return quant.ClampChromosome(child)
}

func (SigbalanceEvolvable) Fingerprint(gene Gene) string {
	c := toChromosome(gene)
	hasher := fnv.New64a()

	writeQuantizedFloat(hasher, c.MicroReservePct)
	writeQuantizedFloat(hasher, c.Beta)
	writeQuantizedFloat(hasher, c.Gamma)
	writeQuantizedFloat(hasher, c.SigmaFloor)
	writeQuantizedFloat(hasher, c.SignalWeightMeanRev)
	writeQuantizedFloat(hasher, c.SignalWeightTrend)
	writeQuantizedFloat(hasher, c.SignalWeightAccel)
	writeQuantizedFloat(hasher, c.MicroDeltaWeightThreshold)
	writeQuantizedFloat(hasher, c.MicroVolRatioThreshold)
	writeQuantizedFloat(hasher, c.MacroBaseOrderPct)
	writeQuantizedFloat(hasher, c.MacroDiscountZ)
	writeQuantizedFloat(hasher, c.MacroBearOrderBoost)
	writeQuantizedFloat(hasher, c.MacroPanicOrderBoost)
	writeInt(hasher, int64(c.MacroCadenceDays))
	writeInt(hasher, int64(c.MacroMaxIdleDays))
	writeInt(hasher, int64(c.ReleaseMinAgeDays))
	writeQuantizedFloat(hasher, c.ReleaseSoftCapPct)
	writeQuantizedFloat(hasher, c.ReleaseHardCapPct)
	writeQuantizedFloat(hasher, c.ReleaseProfitZ)

	return hashString(hasher.Sum64())
}

func (SigbalanceEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	c := toChromosome(gene)
	params := sigbalance.Params{
		Chromosome: quant.ClampChromosome(c),
		SpawnPoint: plan.Spawn,
	}

	results := make([]quant.CrucibleResult, 0, len(plan.Windows))
	scoreTotal := 0.0
	maxDrawdown := 0.0

	for i, window := range plan.Windows {
		metrics, err := backtest.RunSigbalanceBacktest(ctx, window.Bars, window.EvalStartMS, params, plan.LotStep, plan.LotMin)
		if err != nil {
			return FitnessResult{}, err
		}
		baseline := plan.DCABaselines[i]
		alpha := metrics.ROI - baseline.ROI
		score := alpha - 1.5*math.Max(0, metrics.MaxDrawdown-baseline.MaxDrawdown)

		result := quant.CrucibleResult{
			Window: window.Label,
			Score:  score,
			ROI:    metrics.ROI,
			MaxDD:  metrics.MaxDrawdown,
			Alpha:  alpha,
		}
		results = append(results, result)
		if metrics.MaxDrawdown > maxDrawdown {
			maxDrawdown = metrics.MaxDrawdown
		}
		if metrics.MaxDrawdown >= fatalMaxDrawdown {
			result.Score = FatalScore
			results[len(results)-1] = result
			return FitnessResult{
				ScoreTotal:  FatalScore,
				MaxDrawdown: maxDrawdown,
				Windows:     results,
			}, nil
		}

		scoreTotal += window.Weight * score
	}

	return FitnessResult{
		ScoreTotal:  scoreTotal,
		MaxDrawdown: maxDrawdown,
		Windows:     results,
	}, nil
}

func (SigbalanceEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return quant.DefaultSeedChromosome
	}
	params, err := sigbalance.DecodeParams(raw)
	if err != nil {
		return quant.DefaultSeedChromosome
	}
	return quant.ClampChromosome(params.Chromosome)
}

func (SigbalanceEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := sigbalance.DefaultParams()
	params.Chromosome = quant.ClampChromosome(toChromosome(gene))
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return sigbalance.EncodeParams(params)
}

func toChromosome(gene Gene) quant.Chromosome {
	c, ok := gene.(quant.Chromosome)
	if !ok {
		return quant.DefaultSeedChromosome
	}
	return quant.ClampChromosome(c)
}

func ensureRNG(rng *rand.Rand) *rand.Rand {
	if rng != nil {
		return rng
	}
	return rand.New(rand.NewSource(rand.Int63()))
}

func sampleFloat(rng *rand.Rand, bounds quant.FloatBounds) float64 {
	return bounds.Min + rng.Float64()*(bounds.Max-bounds.Min)
}

func sampleInt(rng *rand.Rand, bounds quant.IntBounds) int {
	if bounds.Max <= bounds.Min {
		return bounds.Min
	}
	return bounds.Min + rng.Intn(bounds.Max-bounds.Min+1)
}

func mutateFloat(rng *rand.Rand, current float64, bounds quant.FloatBounds, prob, scale float64) float64 {
	if rng.Float64() >= prob {
		return current
	}
	step := math.Max((bounds.Max-bounds.Min)/20, 1e-6)
	return current + rng.NormFloat64()*step*scale
}

func mutateInt(rng *rand.Rand, current int, bounds quant.IntBounds, prob, scale float64) int {
	if rng.Float64() >= prob {
		return current
	}
	step := float64(maxIntLocal(1, (bounds.Max-bounds.Min)/10))
	return current + int(math.Round(rng.NormFloat64()*step*scale))
}

func pickFloat(rng *rand.Rand, a, b float64) float64 {
	if rng.Float64() < 0.5 {
		return a
	}
	return b
}

func pickInt(rng *rand.Rand, a, b int) int {
	if rng.Float64() < 0.5 {
		return a
	}
	return b
}

func writeQuantizedFloat(hasher hash.Hash64, value float64) {
	writeInt(hasher, int64(math.Round(value*1_000_000)))
}

func writeInt(hasher hash.Hash64, value int64) {
	var buf [8]byte
	binary.LittleEndian.PutUint64(buf[:], uint64(value))
	_, _ = hasher.Write(buf[:])
}

func hashString(v uint64) string {
	const alphabet = "0123456789abcdef"
	buf := make([]byte, 16)
	for i := 15; i >= 0; i-- {
		buf[i] = alphabet[v&0x0f]
		v >>= 4
	}
	return string(buf)
}

func maxIntLocal(a, b int) int {
	if a > b {
		return a
	}
	return b
}
