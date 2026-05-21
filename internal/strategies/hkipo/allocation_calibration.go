package hkipo

import (
	"fmt"
	"math"
	"time"

	"quantsaas/internal/quant"
)

const (
	AllocationDemandLow     = "low_demand"
	AllocationDemandMid     = "mid_demand"
	AllocationDemandHigh    = "high_demand"
	AllocationDemandExtreme = "extreme_demand"

	AllocationAmountSmall  = "small_application"
	AllocationAmountMedium = "medium_application"
	AllocationAmountLarge  = "large_application"

	AllocationSourceCalibratedHistory      = "calibrated_history"
	AllocationSourceCalibratedLadder       = "calibrated_ladder_history"
	AllocationSourceCalibratedOneLotAnchor = "calibrated_one_lot_anchor"
	AllocationSourceRuleFallback           = "rule_fallback"
	AllocationSourceManualOverride         = "manual_override"
)

type AllocationCalibrationSample struct {
	StockCode                  string    `json:"stock_code"`
	PublicSubscriptionMultiple float64   `json:"public_subscription_multiple,omitempty"`
	MarginSubscriptionMultiple float64   `json:"margin_subscription_multiple,omitempty"`
	OneLotSuccessRate          float64   `json:"one_lot_success_rate,omitempty"`
	PublicOfferRatio           float64   `json:"public_offer_ratio,omitempty"`
	ClawbackRatio              float64   `json:"clawback_ratio,omitempty"`
	AppliedLots                int       `json:"applied_lots,omitempty"`
	AppliedAmountHKD           float64   `json:"applied_amount_hkd,omitempty"`
	ActualAllocationRate       float64   `json:"actual_allocation_rate,omitempty"`
	ActualAllocatedLots        float64   `json:"actual_allocated_lots,omitempty"`
	ActualAllocatedAmountHKD   float64   `json:"actual_allocated_amount_hkd,omitempty"`
	ListingDate                time.Time `json:"listing_date,omitempty"`
	Source                     string    `json:"source,omitempty"`
}

type AllocationCalibrationBucket struct {
	DemandBucket      string `json:"demand_bucket"`
	ApplicationBucket string `json:"application_bucket"`
	Key               string `json:"key"`
}

type AllocationCalibrationResult struct {
	CalibratedAllocationRate float64 `json:"calibrated_allocation_rate,omitempty"`
	BucketKey                string  `json:"bucket_key,omitempty"`
	SampleCount              int     `json:"sample_count"`
	ShrinkageWeight          float64 `json:"shrinkage_weight"`
	RuleRate                 float64 `json:"rule_rate"`
	EmpiricalRate            float64 `json:"empirical_rate,omitempty"`
	FinalRate                float64 `json:"final_rate"`
	Confidence               string  `json:"confidence"`
	Source                   string  `json:"source"`
	Reason                   string  `json:"reason"`
}

type AllocationCalibrationProvider interface {
	SamplesBefore(listingDate time.Time) []AllocationCalibrationSample
}

type StaticAllocationCalibrationProvider struct {
	Samples []AllocationCalibrationSample
}

func (p StaticAllocationCalibrationProvider) SamplesBefore(listingDate time.Time) []AllocationCalibrationSample {
	if listingDate.IsZero() {
		out := make([]AllocationCalibrationSample, len(p.Samples))
		copy(out, p.Samples)
		return out
	}
	out := make([]AllocationCalibrationSample, 0, len(p.Samples))
	for _, sample := range p.Samples {
		if sample.ListingDate.IsZero() || !sample.ListingDate.Before(listingDate) {
			continue
		}
		out = append(out, sample)
	}
	return out
}

func AllocationCalibrationBucketFor(publicSubscriptionMultiple, appliedAmountHKD float64) AllocationCalibrationBucket {
	demand := AllocationDemandLow
	switch {
	case publicSubscriptionMultiple >= 100:
		demand = AllocationDemandExtreme
	case publicSubscriptionMultiple >= 50:
		demand = AllocationDemandHigh
	case publicSubscriptionMultiple >= 15:
		demand = AllocationDemandMid
	}

	amount := AllocationAmountSmall
	switch {
	case appliedAmountHKD >= 2_000_000:
		amount = AllocationAmountLarge
	case appliedAmountHKD >= 500_000:
		amount = AllocationAmountMedium
	}
	return AllocationCalibrationBucket{
		DemandBucket:      demand,
		ApplicationBucket: amount,
		Key:               demand + ":" + amount,
	}
}

func CalibrateAllocationRate(input AllocationInput, ruleRate float64) AllocationCalibrationResult {
	ruleRate = quant.ClipFloat64(ruleRate, 0.001, 1)
	if input.ManualAllocationRate > 0 {
		finalRate := quant.ClipFloat64(input.ManualAllocationRate, 0.001, 1)
		return AllocationCalibrationResult{
			CalibratedAllocationRate: finalRate,
			BucketKey:                AllocationCalibrationBucketFor(calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple), input.AppliedAmountHKD).Key,
			RuleRate:                 ruleRate,
			FinalRate:                finalRate,
			Confidence:               "high",
			Source:                   AllocationSourceManualOverride,
			Reason:                   fmt.Sprintf("manual_override rule_rate=%.6f final_rate=%.6f", ruleRate, finalRate),
		}
	}

	bucket := AllocationCalibrationBucketFor(calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple), input.AppliedAmountHKD)
	samples := input.CalibrationSamples
	if input.CalibrationProvider != nil {
		samples = input.CalibrationProvider.SamplesBefore(input.ListingDate)
	}

	var ladderSum float64
	var ladderCount int
	var oneLotSum float64
	var oneLotCount int
	for _, sample := range samples {
		if !sampleMatchesAllocationBucket(sample, bucket) {
			continue
		}
		rate, ok := sampleAllocationRate(sample)
		if !ok {
			continue
		}
		if isLadderHistorySample(sample) {
			ladderSum += rate
			ladderCount++
			continue
		}
		if !isOneLotAnchorSample(sample) {
			continue
		}
		if input.AppliedLots > 1 || bucket.ApplicationBucket != AllocationAmountSmall {
			continue
		}
		oneLotSum += rate
		oneLotCount++
	}
	sum := ladderSum
	count := ladderCount
	source := AllocationSourceCalibratedLadder
	sourceReason := "ladder_history"
	if count == 0 && oneLotCount > 0 {
		sum = oneLotSum
		count = oneLotCount
		source = AllocationSourceCalibratedOneLotAnchor
		sourceReason = "one_lot_anchor"
	}
	if count == 0 {
		reason := fmt.Sprintf("bucket=%s sample_count=0 rule_rate=%.6f final_rate=%.6f", bucket.Key, ruleRate, ruleRate)
		if input.OneLotSuccessRate > 0 && input.OneLotAnchoredRate > input.BaseAllocationRate {
			source = AllocationSourceCalibratedOneLotAnchor
			reason = fmt.Sprintf("bucket=%s sample_count=0 one_lot_anchor=%.6f rule_rate=%.6f final_rate=%.6f", bucket.Key, input.OneLotAnchoredRate, ruleRate, ruleRate)
		} else {
			source = AllocationSourceRuleFallback
		}
		return AllocationCalibrationResult{
			BucketKey:       bucket.Key,
			SampleCount:     0,
			ShrinkageWeight: 0,
			RuleRate:        ruleRate,
			FinalRate:       ruleRate,
			Confidence:      "low",
			Source:          source,
			Reason:          reason,
		}
	}

	empiricalRate := sum / float64(count)
	weight := allocationShrinkageWeight(count)
	finalRate := quant.ClipFloat64(empiricalRate*weight+ruleRate*(1-weight), 0.001, 1)
	return AllocationCalibrationResult{
		CalibratedAllocationRate: finalRate,
		BucketKey:                bucket.Key,
		SampleCount:              count,
		ShrinkageWeight:          weight,
		RuleRate:                 ruleRate,
		EmpiricalRate:            empiricalRate,
		FinalRate:                finalRate,
		Confidence:               allocationCalibrationConfidence(count),
		Source:                   source,
		Reason: fmt.Sprintf(
			"source=%s bucket=%s sample_count=%d rule_rate=%.6f empirical_rate=%.6f shrinkage_weight=%.2f final_rate=%.6f",
			sourceReason,
			bucket.Key,
			count,
			ruleRate,
			empiricalRate,
			weight,
			finalRate,
		),
	}
}

func allocationShrinkageWeight(sampleCount int) float64 {
	switch {
	case sampleCount <= 0:
		return 0
	case sampleCount <= 2:
		return 0.25
	case sampleCount <= 5:
		return 0.45
	case sampleCount <= 10:
		return 0.65
	default:
		return 0.80
	}
}

func allocationCalibrationConfidence(sampleCount int) string {
	switch {
	case sampleCount <= 2:
		return "low"
	case sampleCount <= 5:
		return "medium"
	default:
		return "high"
	}
}

func sampleMatchesAllocationBucket(sample AllocationCalibrationSample, bucket AllocationCalibrationBucket) bool {
	publicMultiple := calibrationDemandMultiple(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple)
	sampleBucket := AllocationCalibrationBucketFor(publicMultiple, sample.AppliedAmountHKD)
	return sampleBucket.Key == bucket.Key
}

func sampleAllocationRate(sample AllocationCalibrationSample) (float64, bool) {
	switch {
	case sample.ActualAllocationRate > 0:
		return quant.ClipFloat64(sample.ActualAllocationRate, 0.001, 1), true
	case sample.ActualAllocatedAmountHKD > 0 && sample.AppliedAmountHKD > 0:
		return quant.ClipFloat64(sample.ActualAllocatedAmountHKD/sample.AppliedAmountHKD, 0.001, 1), true
	case sample.ActualAllocatedLots > 0 && sample.AppliedLots > 0:
		return quant.ClipFloat64(sample.ActualAllocatedLots/float64(sample.AppliedLots), 0.001, 1), true
	case sample.OneLotSuccessRate > 0 && sample.AppliedLots <= 1:
		return quant.ClipFloat64(sample.OneLotSuccessRate, 0.001, 1), true
	default:
		return 0, false
	}
}

func isOneLotAnchorSample(sample AllocationCalibrationSample) bool {
	return sample.Source == AllocationLadderSourceOneLotAnchor || sample.Source == "one_lot_success_rate" || (sample.OneLotSuccessRate > 0 && sample.AppliedLots <= 1)
}

func isLadderHistorySample(sample AllocationCalibrationSample) bool {
	if isOneLotAnchorSample(sample) {
		return false
	}
	switch sample.Source {
	case AllocationLadderSourceOfficialAllotmentResult, AllocationLadderSourceManualImport, AllocationLadderSourceTestFixture, "actual_allocation_rate":
		return sample.ActualAllocationRate > 0 || sample.ActualAllocatedAmountHKD > 0 || sample.ActualAllocatedLots > 0
	default:
		return sample.ActualAllocationRate > 0 && sample.AppliedLots > 1
	}
}

func calibrationDemandMultiple(publicMultiple, marginMultiple float64) float64 {
	if publicMultiple > 0 {
		return publicMultiple
	}
	return math.Max(0, marginMultiple)
}
