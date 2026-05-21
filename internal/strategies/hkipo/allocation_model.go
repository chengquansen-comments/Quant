package hkipo

import (
	"fmt"
	"math"
	"time"

	"quantsaas/internal/quant"
)

type AllocationInput struct {
	StockCode                  string                        `json:"stock_code"`
	OfferPriceHKD              float64                       `json:"offer_price_hkd"`
	LotSize                    int                           `json:"lot_size"`
	AppliedLots                int                           `json:"applied_lots"`
	AppliedAmountHKD           float64                       `json:"applied_amount_hkd"`
	PublicSubscriptionMultiple float64                       `json:"public_subscription_multiple"`
	MarginSubscriptionMultiple float64                       `json:"margin_subscription_multiple"`
	PublicOfferRatio           float64                       `json:"public_offer_ratio"`
	ClawbackRatio              float64                       `json:"clawback_ratio"`
	OneLotSuccessRate          float64                       `json:"one_lot_success_rate"`
	HasRealLadder              bool                          `json:"has_real_ladder"`
	ListingDate                time.Time                     `json:"listing_date,omitempty"`
	CalibrationSamples         []AllocationCalibrationSample `json:"-"`
	CalibrationProvider        AllocationCalibrationProvider `json:"-"`
	ManualAllocationRate       float64                       `json:"manual_allocation_rate,omitempty"`
	BaseAllocationRate         float64                       `json:"-"`
	OneLotAnchoredRate         float64                       `json:"-"`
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
	CalibratedAllocationRate   float64 `json:"calibrated_allocation_rate,omitempty"`
	CalibrationBucket          string  `json:"calibration_bucket,omitempty"`
	CalibrationSampleCount     int     `json:"calibration_sample_count,omitempty"`
	CalibrationShrinkageWeight float64 `json:"calibration_shrinkage_weight,omitempty"`
	EmpiricalAllocationRate    float64 `json:"empirical_allocation_rate,omitempty"`
	RuleAllocationRate         float64 `json:"rule_allocation_rate,omitempty"`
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
	input.BaseAllocationRate = baseRate
	input.OneLotAnchoredRate = oneLotAnchoredRate
	calibration := CalibrateAllocationRate(input, finalRate)
	finalRate = calibration.FinalRate
	expectedAllocatedAmount := input.AppliedAmountHKD * finalRate
	return AllocationResult{
		ExpectedAllocationRate:     finalRate,
		ExpectedAllocatedAmountHKD: expectedAllocatedAmount,
		ExpectedAllocatedLots:      expectedAllocatedAmount / lotAmount,
		BaseAllocationRate:         baseRate,
		OneLotAnchoredRate:         oneLotAnchoredRate,
		FinalAllocationRate:        finalRate,
		AllocationSource:           calibration.Source,
		AllocationConfidence:       calibration.Confidence,
		AllocationReason:           allocationReason(calibration, multiple, publicOfferRatio, clawbackBoost, baseRate, oneLotAnchoredRate),
		CalibratedAllocationRate:   calibration.CalibratedAllocationRate,
		CalibrationBucket:          calibration.BucketKey,
		CalibrationSampleCount:     calibration.SampleCount,
		CalibrationShrinkageWeight: calibration.ShrinkageWeight,
		EmpiricalAllocationRate:    calibration.EmpiricalRate,
		RuleAllocationRate:         calibration.RuleRate,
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
		ListingDate:                candidate.AllocationCalibrationListingDate,
		CalibrationSamples:         candidate.AllocationCalibrationSamples,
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

func allocationReason(calibration AllocationCalibrationResult, multiple, publicOfferRatio, clawbackBoost, baseRate, oneLotAnchoredRate float64) string {
	ruleReason := "rule uses public offer without subscription multiple"
	if multiple > 0 {
		ruleReason = fmt.Sprintf("rule uses public offer %.4f * clawback %.2f / subscription multiple %.2f", publicOfferRatio, clawbackBoost, multiple)
	}
	if oneLotAnchoredRate > baseRate {
		ruleReason = fmt.Sprintf("%s; one-lot anchor %.6f exceeds base %.6f", ruleReason, oneLotAnchoredRate, baseRate)
	}
	return fmt.Sprintf("%s; %s", ruleReason, calibration.Reason)
}
