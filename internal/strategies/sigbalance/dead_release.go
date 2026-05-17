package sigbalance

import (
	"time"

	"quantsaas/internal/quant"
)

type releaseDecision struct {
	Transitions       []quant.LotTransitionIntent
	ReleasedBTC       float64
	AvailableFloatBTC float64
	UpdatedLots       []quant.SpotLot
}

func computeDeadRelease(
	lots []quant.SpotLot,
	nowMS int64,
	floatBTC float64,
	desiredSellBTC float64,
	marketState quant.MarketState,
	distanceZ float64,
	chromosome quant.Chromosome,
) releaseDecision {
	result := releaseDecision{
		AvailableFloatBTC: floatBTC,
		UpdatedLots:       cloneStrategyLots(lots),
	}

	deficit := desiredSellBTC - floatBTC
	if deficit <= 0 || marketState.State == quant.MarketStatePanic || distanceZ < chromosome.ReleaseProfitZ {
		return result
	}

	now := time.UnixMilli(nowMS).UTC()
	soft := quant.SoftReleaseLots(result.UpdatedLots, now, chromosome.ReleaseMinAgeDays, chromosome.ReleaseSoftCapPct, deficit)
	if soft.ReleasedBTC > 0 {
		result.UpdatedLots = soft.Lots
		result.ReleasedBTC += soft.ReleasedBTC
		result.AvailableFloatBTC += soft.ReleasedBTC
		result.Transitions = append(result.Transitions, quant.LotTransitionIntent{
			FromLotType: quant.SpotLotTypeDeadStack,
			ToLotType:   quant.SpotLotTypeFloating,
			QtyBTC:      soft.ReleasedBTC,
			Reason:      "soft_release",
		})
	}

	if soft.RemainingGap > 0 &&
		(marketState.State == quant.MarketStateBull || marketState.State == quant.MarketStateRange) &&
		distanceZ >= chromosome.ReleaseProfitZ {
		hard := quant.HardReleaseLots(result.UpdatedLots, chromosome.ReleaseHardCapPct, soft.RemainingGap)
		if hard.ReleasedBTC > 0 {
			result.UpdatedLots = hard.Lots
			result.ReleasedBTC += hard.ReleasedBTC
			result.AvailableFloatBTC += hard.ReleasedBTC
			result.Transitions = append(result.Transitions, quant.LotTransitionIntent{
				FromLotType: quant.SpotLotTypeDeadStack,
				ToLotType:   quant.SpotLotTypeFloating,
				QtyBTC:      hard.ReleasedBTC,
				Reason:      "hard_release",
			})
		}
	}

	return result
}

func cloneStrategyLots(lots []quant.SpotLot) []quant.SpotLot {
	out := make([]quant.SpotLot, len(lots))
	copy(out, lots)
	return out
}
