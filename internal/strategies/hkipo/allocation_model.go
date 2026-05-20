package hkipo

import (
	"fmt"
	"math"

	"quantsaas/internal/quant"
)

type AllocationInput struct {
	StockCode                  string  `json:"stock_code"`
	OfferPriceHKD              float64 `json:"offer_price_hkd"`
	LotSize                    int     `json:"lot_size"`
	AppliedLots                int     `json:"applied_lots"`
	AppliedAmountHKD           float64 `json:"applied_amount_hkd"`
	PublicSubscriptionMultiple float64 `json:"public_subscription_multiple"`
	MarginSubscriptionMultiple float64 `json:"margin_subscription_multiple"`
	PublicOfferRatio           float64 `json:"public_offer_ratio"`
	ClawbackRatio              float64 `json:"clawback_ratio"`
	OneLotSuccessRate          float64 `json:"one_lot_success_rate"`
	HasRealLadder              bool    `json:"has_real_ladder"`
}

type AllocationResult struct {
	ExpectedAllocationRate     float64 `json:"expected_allocation_rate"`
	ExpectedAllocatedAmountHKD float64 `json:"expected_allocated_amount_hkd"`
	ExpectedAllocatedLots      float64 `json:"expected_allocated_lots"`
	BaseAllocationRate         float64 `json:"base_allocation_rate"`
	OneLotAnchoredRate         float64 `json:"one_lot_anchored_rate"`
	FinalAllocationRate        float64 `json:"final_allocation_rate"`
	AllocationSource           string  `json:"allocation_source"`
	AllocationConfidence       string  `json:"allocation_confidence"`
	AllocationReason           string  `json:"allocation_reason"`
}

func EstimateAllocation(input AllocationInput) AllocationResult {
	lotAmount := input.OfferPriceHKD * float64(input.LotSize)
	if input.LotSize <= 0 || input.OfferPriceHKD <= 0 || input.AppliedAmountHKD <= 0 || lotAmount <= 0 {
		return AllocationResult{
			AllocationSource:     "invalid_input",
			AllocationConfidence: "low",
			AllocationReason:     "missing valid offer price, lot size, or application amount",
		}
	}

	publicOfferRatio := input.PublicOfferRatio
	if publicOfferRatio <= 0 {
		publicOfferRatio = 0.10
	}

	multiple := math.Max(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
	clawbackBoost := input.ClawbackRatio
	if clawbackBoost <= 0 {
		clawbackBoost = inferredClawbackBoost(multiple)
	}

	baseRate := publicOfferRatio
	if multiple > 0 {
		baseRate = (publicOfferRatio * clawbackBoost) / math.Max(1, multiple)
	}

	oneLotAnchoredRate := 0.0
	if input.OneLotSuccessRate > 0 {
		oneLotAnchoredRate = quant.ClipFloat64(input.OneLotSuccessRate, 0.001, 1) * lotAmount / input.AppliedAmountHKD
	}

	finalRate := math.Max(baseRate, oneLotAnchoredRate)
	finalRate = quant.ClipFloat64(finalRate, 0.001, 1)
	source := allocationSource(multiple, baseRate, oneLotAnchoredRate)
	expectedAllocatedAmount := input.AppliedAmountHKD * finalRate
	return AllocationResult{
		ExpectedAllocationRate:     finalRate,
		ExpectedAllocatedAmountHKD: expectedAllocatedAmount,
		ExpectedAllocatedLots:      expectedAllocatedAmount / lotAmount,
		BaseAllocationRate:         baseRate,
		OneLotAnchoredRate:         oneLotAnchoredRate,
		FinalAllocationRate:        finalRate,
		AllocationSource:           source,
		AllocationConfidence:       allocationConfidence(input, multiple),
		AllocationReason:           allocationReason(source, publicOfferRatio, clawbackBoost, multiple, baseRate, oneLotAnchoredRate, finalRate),
	}
}

func allocationInputFromCandidate(candidate CandidateSnapshot, applicationAmountHKD float64) AllocationInput {
	return AllocationInput{
		StockCode:                  candidate.StockCode,
		OfferPriceHKD:              candidate.OfferPriceHKD,
		LotSize:                    candidate.BoardLotSize,
		AppliedLots:                applicationLots(candidate, applicationAmountHKD),
		AppliedAmountHKD:           applicationAmountHKD,
		PublicSubscriptionMultiple: candidate.PublicSubscriptionMultiple,
		MarginSubscriptionMultiple: candidate.MarginSubscriptionMultiple,
		PublicOfferRatio:           candidate.PublicOfferPct,
		OneLotSuccessRate:          candidate.OneLotSuccessRate,
		HasRealLadder:              len(candidate.ApplicationLotTiers) > 0,
	}
}

func inferredClawbackBoost(multiple float64) float64 {
	switch {
	case multiple >= 100:
		return 3.5
	case multiple >= 50:
		return 2.5
	case multiple >= 15:
		return 1.5
	default:
		return 1
	}
}

func allocationSource(multiple, baseRate, oneLotAnchoredRate float64) string {
	if oneLotAnchoredRate > baseRate {
		return "one_lot_anchor"
	}
	if multiple > 0 {
		return "subscription_multiple"
	}
	return "public_offer_ratio"
}

func allocationConfidence(input AllocationInput, multiple float64) string {
	if input.HasRealLadder && multiple > 0 && input.OneLotSuccessRate > 0 {
		return "medium"
	}
	if multiple > 0 || input.OneLotSuccessRate > 0 {
		return "low"
	}
	return "low"
}

func allocationReason(source string, publicOfferRatio, clawbackBoost, multiple, baseRate, oneLotAnchoredRate, finalRate float64) string {
	if source == "one_lot_anchor" {
		return fmt.Sprintf("one-lot anchor %.4f exceeds base %.4f; final clipped rate %.4f", oneLotAnchoredRate, baseRate, finalRate)
	}
	if multiple > 0 {
		return fmt.Sprintf("base uses public offer %.4f * clawback %.2f / subscription multiple %.2f; final clipped rate %.4f", publicOfferRatio, clawbackBoost, multiple, finalRate)
	}
	return fmt.Sprintf("base uses public offer %.4f without subscription multiple; final clipped rate %.4f", publicOfferRatio, finalRate)
}
