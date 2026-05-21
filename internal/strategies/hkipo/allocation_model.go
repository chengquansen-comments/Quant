package hkipo

import (
	"fmt"
	"math"
	"strings"
	"time"

	"quantsaas/internal/quant"
)

const (
	allocationApplicationGroupA = "A"
	allocationApplicationGroupB = "B"
	allocationGroupThresholdHKD = 5_000_000

	allocationRegimeOldPN18       = "old_pn18"
	allocationRegimeMechanismA    = "mechanism_a"
	allocationRegimeMechanismB    = "mechanism_b"
	allocationRegimeSpecialist18C = "specialist_18c"
	allocationMechanismA          = "A"
	allocationMechanismB          = "B"
)

var allocationMechanismCutoverDate = time.Date(2025, 8, 4, 0, 0, 0, 0, time.UTC)

type AllocationInput struct {
	StockCode                  string                        `json:"stock_code"`
	OfferPriceHKD              float64                       `json:"offer_price_hkd"`
	LotSize                    int                           `json:"lot_size"`
	AppliedLots                int                           `json:"applied_lots"`
	AppliedAmountHKD           float64                       `json:"applied_amount_hkd"`
	ApplicationLotTiers        []int                         `json:"-"`
	PublicSubscriptionMultiple float64                       `json:"public_subscription_multiple"`
	MarginSubscriptionMultiple float64                       `json:"margin_subscription_multiple"`
	PublicOfferRatio           float64                       `json:"public_offer_ratio"`
	ClawbackRatio              float64                       `json:"clawback_ratio"`
	OneLotSuccessRate          float64                       `json:"one_lot_success_rate"`
	HasRealLadder              bool                          `json:"has_real_ladder"`
	ListingDate                time.Time                     `json:"listing_date,omitempty"`
	Mechanism                  string                        `json:"mechanism,omitempty"`
	IsSpecialist18C            bool                          `json:"is_specialist_18c,omitempty"`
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
	AllocationGroup            string  `json:"allocation_group,omitempty"`
	AllocationRegime           string  `json:"allocation_regime,omitempty"`
	PublicFinalPct             float64 `json:"public_final_pct,omitempty"`
	EffectiveBHeadLots         int     `json:"effective_b_head_lots,omitempty"`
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

	group := allocationApplicationGroup(input.AppliedAmountHKD)
	regime := allocationRegime(input.ListingDate, input.Mechanism, input.IsSpecialist18C)
	publicFinalPct := allocationPublicFinalPct(input, regime)
	effectiveBHeadLots := effectiveBHeadLots(input.ApplicationLotTiers, input.OfferPriceHKD, input.LotSize)
	effectiveBHeadAmountHKD := applicationAmountForLots(effectiveBHeadLots, input.OfferPriceHKD, input.LotSize)
	baseRate := allocationRuleRate(input, group, publicFinalPct)

	oneLotAnchoredRate := 0.0
	if input.OneLotSuccessRate > 0 && group == allocationApplicationGroupA && AllocationCalibrationBucketFor(calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple), input.AppliedAmountHKD).ApplicationBucket == AllocationAmountSmall {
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
		AllocationReason:           allocationReason(calibration, input, group, regime, publicFinalPct, effectiveBHeadLots, effectiveBHeadAmountHKD, baseRate, oneLotAnchoredRate),
		CalibratedAllocationRate:   calibration.CalibratedAllocationRate,
		CalibrationBucket:          calibration.BucketKey,
		CalibrationSampleCount:     calibration.SampleCount,
		CalibrationShrinkageWeight: calibration.ShrinkageWeight,
		EmpiricalAllocationRate:    calibration.EmpiricalRate,
		RuleAllocationRate:         calibration.RuleRate,
		AllocationGroup:            group,
		AllocationRegime:           regime,
		PublicFinalPct:             publicFinalPct,
		EffectiveBHeadLots:         effectiveBHeadLots,
	}
}

func allocationInputFromCandidate(candidate CandidateSnapshot, applicationAmountHKD float64) AllocationInput {
	return AllocationInput{
		StockCode:                  candidate.StockCode,
		OfferPriceHKD:              candidate.OfferPriceHKD,
		LotSize:                    candidate.BoardLotSize,
		AppliedLots:                applicationLots(candidate, applicationAmountHKD),
		AppliedAmountHKD:           applicationAmountHKD,
		ApplicationLotTiers:        candidate.ApplicationLotTiers,
		PublicSubscriptionMultiple: candidate.PublicSubscriptionMultiple,
		MarginSubscriptionMultiple: candidate.MarginSubscriptionMultiple,
		PublicOfferRatio:           candidate.PublicOfferPct,
		OneLotSuccessRate:          candidate.OneLotSuccessRate,
		HasRealLadder:              len(candidate.ApplicationLotTiers) > 0,
		ListingDate:                candidate.AllocationCalibrationListingDate,
		Mechanism:                  candidate.AllocationMechanism,
		IsSpecialist18C:            candidate.IsSpecialist18C,
		CalibrationSamples:         candidate.AllocationCalibrationSamples,
	}
}

func allocationApplicationGroup(appliedAmountHKD float64) string {
	if appliedAmountHKD > allocationGroupThresholdHKD {
		return allocationApplicationGroupB
	}
	return allocationApplicationGroupA
}

func effectiveBHeadLots(applicationLotTiers []int, offerPriceHKD float64, lotSize int) int {
	if offerPriceHKD <= 0 || lotSize <= 0 {
		return 0
	}
	lotAmount := offerPriceHKD * float64(lotSize)
	best := 0
	for _, lots := range applicationLotTiers {
		if lots <= 0 {
			continue
		}
		amount := float64(lots) * lotAmount
		if amount <= allocationGroupThresholdHKD {
			continue
		}
		if best == 0 || lots < best {
			best = lots
		}
	}
	return best
}

func applicationAmountForLots(lots int, offerPriceHKD float64, lotSize int) float64 {
	if lots <= 0 || offerPriceHKD <= 0 || lotSize <= 0 {
		return 0
	}
	return float64(lots) * float64(lotSize) * offerPriceHKD
}

func allocationRegime(listingDate time.Time, mechanism string, isSpecialist18C bool) string {
	if isSpecialist18C {
		return allocationRegimeSpecialist18C
	}
	if listingDate.IsZero() || listingDate.Before(allocationMechanismCutoverDate) {
		return allocationRegimeOldPN18
	}
	switch strings.ToUpper(strings.TrimSpace(mechanism)) {
	case allocationMechanismB, "MECHANISM_B", allocationRegimeMechanismB:
		return allocationRegimeMechanismB
	default:
		return allocationRegimeMechanismA
	}
}

func allocationPublicFinalPct(input AllocationInput, regime string) float64 {
	publicOfferRatio := defaultPublicOfferRatio(input.PublicOfferRatio, regime)
	if input.ListingDate.IsZero() && input.ClawbackRatio <= 0 && strings.TrimSpace(input.Mechanism) == "" && !input.IsSpecialist18C {
		multiple := calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
		return quant.ClipFloat64(publicOfferRatio*inferredClawbackBoost(multiple), 0.001, 1)
	}
	if input.ClawbackRatio > 0 {
		return quant.ClipFloat64(publicOfferRatio*input.ClawbackRatio, 0.001, 1)
	}
	return allocationPublicFinalPctFallback(regime, input.PublicSubscriptionMultiple, publicOfferRatio)
}

func defaultPublicOfferRatio(publicOfferRatio float64, regime string) float64 {
	if publicOfferRatio > 0 {
		return publicOfferRatio
	}
	if regime == allocationRegimeMechanismA {
		return 0.05
	}
	return 0.10
}

func allocationPublicFinalPctFallback(regime string, publicSubscriptionMultiple, publicOfferRatio float64) float64 {
	switch regime {
	case allocationRegimeMechanismB:
		return 0.10
	case allocationRegimeMechanismA:
		switch {
		case publicSubscriptionMultiple >= 100:
			return 0.35
		case publicSubscriptionMultiple >= 50:
			return 0.25
		case publicSubscriptionMultiple >= 15:
			return 0.15
		default:
			return publicOfferRatio
		}
	case allocationRegimeSpecialist18C:
		return publicOfferRatio
	default:
		switch {
		case publicSubscriptionMultiple >= 100:
			return 0.50
		case publicSubscriptionMultiple >= 50:
			return 0.40
		case publicSubscriptionMultiple >= 15:
			return 0.30
		default:
			return publicOfferRatio
		}
	}
}

func allocationRuleRate(input AllocationInput, group string, publicFinalPct float64) float64 {
	if group == allocationApplicationGroupB {
		publicMultiple := input.PublicSubscriptionMultiple
		if publicMultiple <= 0 {
			publicMultiple = calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
		}
		bMultiple := math.Max(1, publicMultiple*allocationBHotnessMultiplier(publicMultiple))
		return publicFinalPct / bMultiple * 0.9
	}
	multiple := calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
	if multiple > 0 {
		return publicFinalPct / math.Max(1, multiple)
	}
	return publicFinalPct
}

func allocationBHotnessMultiplier(publicSubscriptionMultiple float64) float64 {
	switch {
	case publicSubscriptionMultiple >= 500:
		return 1.5
	case publicSubscriptionMultiple >= 100:
		return 1.3
	case publicSubscriptionMultiple >= 50:
		return 1.1
	default:
		return 1.0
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

func allocationReason(calibration AllocationCalibrationResult, input AllocationInput, group, regime string, publicFinalPct float64, effectiveBHeadLots int, effectiveBHeadAmountHKD, baseRate, oneLotAnchoredRate float64) string {
	parts := []string{
		fmt.Sprintf("source=%s", calibration.Source),
		fmt.Sprintf("confidence=%s", calibration.Confidence),
		fmt.Sprintf("group=%s", group),
		fmt.Sprintf("regime=%s", regime),
		fmt.Sprintf("public_final_pct=%.6f", publicFinalPct),
		fmt.Sprintf("application_lots=%d", input.AppliedLots),
		fmt.Sprintf("application_amount_hkd=%.2f", input.AppliedAmountHKD),
		fmt.Sprintf("effective_b_head_lots=%d", effectiveBHeadLots),
		fmt.Sprintf("effective_b_head_amount_hkd=%.2f", effectiveBHeadAmountHKD),
		fmt.Sprintf("bucket=%s", calibration.BucketKey),
		fmt.Sprintf("sample_count=%d", calibration.SampleCount),
		fmt.Sprintf("rule_rate=%.6f", calibration.RuleRate),
		fmt.Sprintf("empirical_rate=%.6f", calibration.EmpiricalRate),
		fmt.Sprintf("final_rate=%.6f", calibration.FinalRate),
		fmt.Sprintf("base_rate=%.6f", baseRate),
		fmt.Sprintf("one_lot_anchored_rate=%.6f", oneLotAnchoredRate),
	}
	if group == allocationApplicationGroupB {
		publicMultiple := input.PublicSubscriptionMultiple
		if publicMultiple <= 0 {
			publicMultiple = calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
		}
		parts = append(parts, fmt.Sprintf("b_multiple=%.6f", math.Max(1, publicMultiple*allocationBHotnessMultiplier(publicMultiple))))
	}
	if calibration.Reason != "" {
		parts = append(parts, "detail="+calibration.Reason)
	}
	return strings.Join(parts, "; ")
}
