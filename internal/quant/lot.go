package quant

import "time"

type ReleaseResult struct {
	Lots         []SpotLot `json:"lots"`
	ReleasedBTC  float64   `json:"released_btc"`
	RemainingGap float64   `json:"remaining_gap"`
}

func DeadBTCTotal(lots []SpotLot) float64 {
	var total float64
	for _, lot := range lots {
		if lot.LotType == SpotLotTypeDeadStack && !lot.IsColdSealed {
			total += lot.Amount
		}
	}
	return total
}

func FloatBTCTotal(lots []SpotLot) float64 {
	var total float64
	for _, lot := range lots {
		if lot.LotType == SpotLotTypeFloating {
			total += lot.Amount
		}
	}
	return total
}

func SoftReleaseLots(lots []SpotLot, now time.Time, minAgeDays int, maxReleasePct, sellDeficitBTC float64) ReleaseResult {
	if sellDeficitBTC <= 0 || maxReleasePct <= 0 {
		return ReleaseResult{Lots: cloneLots(lots)}
	}

	totalDead := DeadBTCTotal(lots)
	releaseCap := ClipFloat64(maxReleasePct, 0, 1) * totalDead
	target := minFloat64(sellDeficitBTC, releaseCap)
	if target <= 0 {
		return ReleaseResult{Lots: cloneLots(lots), RemainingGap: sellDeficitBTC}
	}

	minAge := time.Duration(minAgeDays) * 24 * time.Hour
	eligible := func(lot SpotLot) bool {
		if lot.LotType != SpotLotTypeDeadStack || lot.IsColdSealed {
			return false
		}
		if minAgeDays <= 0 {
			return true
		}
		return !lot.CreatedAt.IsZero() && now.Sub(lot.CreatedAt) >= minAge
	}

	return releaseLots(lots, target, eligible)
}

func HardReleaseLots(lots []SpotLot, maxReleasePct, sellDeficitBTC float64) ReleaseResult {
	if sellDeficitBTC <= 0 || maxReleasePct <= 0 {
		return ReleaseResult{Lots: cloneLots(lots)}
	}

	totalDead := DeadBTCTotal(lots)
	releaseCap := ClipFloat64(maxReleasePct, 0, 1) * totalDead
	target := minFloat64(sellDeficitBTC, releaseCap)
	if target <= 0 {
		return ReleaseResult{Lots: cloneLots(lots), RemainingGap: sellDeficitBTC}
	}

	eligible := func(lot SpotLot) bool {
		return lot.LotType == SpotLotTypeDeadStack && !lot.IsColdSealed
	}

	return releaseLots(lots, target, eligible)
}

func TransferDeadToFloatingLots(lots []SpotLot, qtyBTC float64) ReleaseResult {
	if qtyBTC <= 0 {
		return ReleaseResult{Lots: cloneLots(lots)}
	}

	eligible := func(lot SpotLot) bool {
		return lot.LotType == SpotLotTypeDeadStack && !lot.IsColdSealed
	}
	return releaseLots(lots, qtyBTC, eligible)
}

func releaseLots(lots []SpotLot, target float64, eligible func(SpotLot) bool) ReleaseResult {
	result := make([]SpotLot, 0, len(lots)+1)
	remaining := target
	released := 0.0

	for _, original := range lots {
		lot := original
		if remaining <= 0 || !eligible(lot) || lot.Amount <= 0 {
			result = append(result, lot)
			continue
		}

		releaseAmount := minFloat64(lot.Amount, remaining)
		if releaseAmount <= 0 {
			result = append(result, lot)
			continue
		}

		if releaseAmount == lot.Amount {
			lot.LotType = SpotLotTypeFloating
			lot.IsColdSealed = false
			result = append(result, lot)
		} else {
			lot.Amount -= releaseAmount
			result = append(result, lot)
			result = append(result, SpotLot{
				LotType:      SpotLotTypeFloating,
				Amount:       releaseAmount,
				CostPrice:    original.CostPrice,
				CreatedAt:    original.CreatedAt,
				IsColdSealed: false,
			})
		}

		released += releaseAmount
		remaining -= releaseAmount
	}

	return ReleaseResult{
		Lots:         result,
		ReleasedBTC:  released,
		RemainingGap: maxFloat64(0, remaining),
	}
}

func cloneLots(lots []SpotLot) []SpotLot {
	out := make([]SpotLot, len(lots))
	copy(out, lots)
	return out
}
