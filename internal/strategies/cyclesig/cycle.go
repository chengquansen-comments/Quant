package cyclesig

import (
	"math"

	"quantsaas/internal/quant"
)

const (
	PhaseExpansion          = "EXPANSION"
	PhaseTopDistribution    = "TOP_DISTRIBUTION"
	PhasePostTopDefense     = "POST_TOP_DEFENSE"
	PhaseBottomAccumulation = "BOTTOM_ACCUMULATION"
)

type CycleSnapshot struct {
	Phase             string
	CycleDay          int
	TopCenterDay      int
	BottomCenterDay   int
	DaysFromTopCenter int
}

func computeCycleSnapshot(nowMS int64, config CycleConfig) CycleSnapshot {
	config = NormalizeCycleConfig(config)
	if nowMS <= 0 {
		nowMS = config.AnchorBottomMS
	}

	daysFromAnchor := int((nowMS - config.AnchorBottomMS) / 86_400_000)
	cycleDay := positiveModulo(daysFromAnchor, config.CycleLengthDays)
	topCenter := config.BottomToTopDays
	bottomCenter := positiveModulo(config.BottomToTopDays+config.TopToBottomDays, config.CycleLengthDays)
	daysFromTop := positiveModulo(cycleDay-topCenter, config.CycleLengthDays)

	phase := PhaseExpansion
	switch {
	case inCircularWindow(cycleDay, topCenter, config.BottomToTopBandDays, config.CycleLengthDays):
		phase = PhaseTopDistribution
	case inCircularWindow(cycleDay, bottomCenter, config.TopToBottomBandDays, config.CycleLengthDays):
		phase = PhaseBottomAccumulation
	case daysFromTop > 0 && daysFromTop < config.TopToBottomDays+config.TopToBottomBandDays:
		phase = PhasePostTopDefense
	}

	return CycleSnapshot{
		Phase:             phase,
		CycleDay:          cycleDay,
		TopCenterDay:      topCenter,
		BottomCenterDay:   bottomCenter,
		DaysFromTopCenter: daysFromTop,
	}
}

func adjustChromosomeForCycle(base quant.Chromosome, snapshot CycleSnapshot) quant.Chromosome {
	c := quant.ClampChromosome(base)
	switch snapshot.Phase {
	case PhaseBottomAccumulation:
		c.MicroReservePct *= 0.75
		c.MacroBaseOrderPct *= 1.35
		c.MacroBearOrderBoost *= 1.15
		c.MacroPanicOrderBoost *= 1.25
		c.MacroCadenceDays = scaleDays(c.MacroCadenceDays, 0.60)
		c.MacroMaxIdleDays = scaleDays(c.MacroMaxIdleDays, 0.75)
		c.ReleaseSoftCapPct *= 0.25
		c.ReleaseHardCapPct *= 0.25
		c.ReleaseProfitZ = math.Max(c.ReleaseProfitZ, 1.50)
	case PhaseTopDistribution:
		c.MicroReservePct = math.Max(c.MicroReservePct, 0.50)
		c.MacroBaseOrderPct *= 0.35
		c.MacroDiscountZ = math.Max(c.MacroDiscountZ, 2.25)
		c.MacroCadenceDays = scaleDays(c.MacroCadenceDays, 2.00)
		c.MacroMaxIdleDays = scaleDays(c.MacroMaxIdleDays, 2.00)
		c.ReleaseSoftCapPct *= 1.50
		c.ReleaseHardCapPct *= 1.25
		c.ReleaseProfitZ *= 0.85
	case PhasePostTopDefense:
		c.MicroReservePct = math.Max(c.MicroReservePct, 0.45)
		c.MacroBaseOrderPct *= 0.55
		c.MacroDiscountZ = math.Max(c.MacroDiscountZ, 1.80)
		c.MacroCadenceDays = scaleDays(c.MacroCadenceDays, 1.50)
		c.MacroMaxIdleDays = scaleDays(c.MacroMaxIdleDays, 1.50)
		c.ReleaseSoftCapPct *= 0.75
		c.ReleaseHardCapPct *= 0.75
	}
	return quant.ClampChromosome(c)
}

func positiveModulo(v, n int) int {
	if n <= 0 {
		return 0
	}
	out := v % n
	if out < 0 {
		out += n
	}
	return out
}

func inCircularWindow(value, center, radius, modulo int) bool {
	if modulo <= 0 || radius < 0 {
		return false
	}
	forward := positiveModulo(value-center, modulo)
	backward := positiveModulo(center-value, modulo)
	return forward <= radius || backward <= radius
}

func scaleDays(days int, multiplier float64) int {
	if days <= 0 {
		return 1
	}
	return int(math.Round(float64(days) * multiplier))
}
