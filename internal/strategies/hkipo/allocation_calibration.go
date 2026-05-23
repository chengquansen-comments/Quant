package hkipo

import (
	"fmt"
	"math"
	"strings"
	"time"

	"quantsaas/internal/quant"
)

const (
	AllocationDemandLow     = "low_demand"
	AllocationDemandMid     = "mid_demand"
	AllocationDemandHigh    = "high_demand"
	AllocationDemandExtreme = "extreme_demand"

	// Demand bucket thresholds are the rounded Q1/Q2/Q3 public subscription multiples
	// from the latest one-year HK IPO sample window in data/hkipo_recent_events.json.
	allocationDemandMidThreshold     = 140.0
	allocationDemandHighThreshold    = 750.0
	allocationDemandExtremeThreshold = 2800.0

	AllocationAmountSmall  = "small_application"
	AllocationAmountMedium = "medium_application"
	AllocationAmountLarge  = "large_application"

	AllocationBPositionHead = "b_head"
	AllocationBPositionMid  = "b_mid"
	AllocationBPositionTop  = "b_top"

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
	InitialPublicOfferShares   float64   `json:"initial_public_offer_shares,omitempty"`
	FinalPublicOfferShares     float64   `json:"final_public_offer_shares,omitempty"`
	PoolPublicOfferShares      float64   `json:"pool_public_offer_shares,omitempty"`
	PublicFinalPct             float64   `json:"public_final_pct,omitempty"`
	AllocationPool             string    `json:"allocation_pool,omitempty"`
	BPosition                  string    `json:"b_position,omitempty"`
	LotSize                    int       `json:"lot_size,omitempty"`
	AppliedLots                int       `json:"applied_lots,omitempty"`
	AppliedAmountHKD           float64   `json:"applied_amount_hkd,omitempty"`
	ActualAllocationRate       float64   `json:"actual_allocation_rate,omitempty"`
	ActualAllocatedLots        float64   `json:"actual_allocated_lots,omitempty"`
	ActualAllocatedAmountHKD   float64   `json:"actual_allocated_amount_hkd,omitempty"`
	BasisOfAllocation          string    `json:"basis_of_allocation,omitempty"`
	ListingDate                time.Time `json:"listing_date,omitempty"`
	Source                     string    `json:"source,omitempty"`
}

type AllocationCalibrationBucket struct {
	DemandBucket      string `json:"demand_bucket"`
	ApplicationBucket string `json:"application_bucket"`
	AllocationPool    string `json:"allocation_pool,omitempty"`
	BPosition         string `json:"b_position,omitempty"`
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
	return AllocationCalibrationBucketForPool(publicSubscriptionMultiple, appliedAmountHKD, "")
}

func AllocationCalibrationBucketForPool(publicSubscriptionMultiple, appliedAmountHKD float64, allocationPool string) AllocationCalibrationBucket {
	return AllocationCalibrationBucketForPoolPosition(publicSubscriptionMultiple, appliedAmountHKD, allocationPool, "")
}

func AllocationCalibrationBucketForPoolPosition(publicSubscriptionMultiple, appliedAmountHKD float64, allocationPool, bPosition string) AllocationCalibrationBucket {
	demand := AllocationDemandLow
	switch {
	case publicSubscriptionMultiple >= allocationDemandExtremeThreshold:
		demand = AllocationDemandExtreme
	case publicSubscriptionMultiple >= allocationDemandHighThreshold:
		demand = AllocationDemandHigh
	case publicSubscriptionMultiple >= allocationDemandMidThreshold:
		demand = AllocationDemandMid
	}

	amount := AllocationAmountSmall
	switch {
	case appliedAmountHKD >= 2_000_000:
		amount = AllocationAmountLarge
	case appliedAmountHKD >= 500_000:
		amount = AllocationAmountMedium
	}
	pool := normalizedAllocationPool(allocationPool, appliedAmountHKD)
	position := ""
	key := demand + ":" + amount + ":" + pool
	if pool == allocationApplicationGroupB {
		position = normalizedBPosition(bPosition)
		key += ":" + position
	}
	return AllocationCalibrationBucket{
		DemandBucket:      demand,
		ApplicationBucket: amount,
		AllocationPool:    pool,
		BPosition:         position,
		Key:               key,
	}
}

func CalibrateAllocationRate(input AllocationInput, ruleRate float64) AllocationCalibrationResult {
	ruleRate = quant.ClipFloat64(ruleRate, allocationRateFloor, 1)
	if input.ManualAllocationRate > 0 {
		finalRate := quant.ClipFloat64(input.ManualAllocationRate, allocationRateFloor, 1)
		return AllocationCalibrationResult{
			CalibratedAllocationRate: finalRate,
			BucketKey:                AllocationCalibrationBucketForInput(input).Key,
			RuleRate:                 ruleRate,
			FinalRate:                finalRate,
			Confidence:               "high",
			Source:                   AllocationSourceManualOverride,
			Reason:                   fmt.Sprintf("manual_override rule_rate=%.6f final_rate=%.6f", ruleRate, finalRate),
		}
	}

	bucket := AllocationCalibrationBucketForInput(input)
	samples := input.CalibrationSamples
	if input.CalibrationProvider != nil {
		samples = input.CalibrationProvider.SamplesBefore(input.ListingDate)
	}

	var ladderWeightedSum float64
	var ladderWeightSum float64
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
			weight := allocationCalibrationSampleWeight(input, sample)
			ladderWeightedSum += rate * weight
			ladderWeightSum += weight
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
	count := ladderCount
	empiricalRate := 0.0
	source := AllocationSourceCalibratedLadder
	sourceReason := "ladder_history"
	weightedReason := ""
	if count > 0 && ladderWeightSum > 0 {
		empiricalRate = ladderWeightedSum / ladderWeightSum
		weightedReason = fmt.Sprintf(" weighted_empirical=true weight_sum=%.4f", ladderWeightSum)
	} else if count == 0 && oneLotCount > 0 {
		count = oneLotCount
		empiricalRate = oneLotSum / float64(oneLotCount)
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

	weight := allocationShrinkageWeight(count)
	finalRate := quant.ClipFloat64(empiricalRate*weight+ruleRate*(1-weight), allocationRateFloor, 1)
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
			"source=%s bucket=%s sample_count=%d rule_rate=%.6f empirical_rate=%.6f shrinkage_weight=%.2f final_rate=%.6f%s",
			sourceReason,
			bucket.Key,
			count,
			ruleRate,
			empiricalRate,
			weight,
			finalRate,
			weightedReason,
		),
	}
}

func allocationCalibrationSampleWeight(input AllocationInput, sample AllocationCalibrationSample) float64 {
	weight := 1.0
	if input.AppliedAmountHKD > 0 && sample.AppliedAmountHKD > 0 {
		weight /= 1 + math.Abs(math.Log(sample.AppliedAmountHKD/input.AppliedAmountHKD))
	}
	inputDemand := calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
	sampleDemand := calibrationDemandMultiple(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple)
	if inputDemand > 0 && sampleDemand > 0 {
		weight /= 1 + 0.5*math.Abs(math.Log(sampleDemand/inputDemand))
	}
	inputFinalPct := allocationPublicFinalPct(input, allocationRegime(input.ListingDate, input.Mechanism, input.IsSpecialist18C))
	sampleFinalPct := samplePublicFinalPct(sample)
	if inputFinalPct > 0 && sampleFinalPct > 0 {
		weight /= 1 + 0.5*math.Abs(math.Log(sampleFinalPct/inputFinalPct))
	}
	if sample.PoolPublicOfferShares > 0 && sample.AppliedLots > 0 && sample.LotSize > 0 {
		samplePoolShare := float64(sample.AppliedLots*sample.LotSize) / sample.PoolPublicOfferShares
		if samplePoolShare > 0 {
			weight /= 1 + 0.25*math.Abs(math.Log(samplePoolShare))
		}
	}
	return quant.ClipFloat64(weight, 0.05, 1)
}

func samplePublicFinalPct(sample AllocationCalibrationSample) float64 {
	if sample.PublicFinalPct > 0 {
		return sample.PublicFinalPct
	}
	if sample.PublicOfferRatio > 0 && sample.ClawbackRatio > 0 {
		return sample.PublicOfferRatio * sample.ClawbackRatio
	}
	if sample.PublicOfferRatio > 0 && sample.InitialPublicOfferShares > 0 && sample.FinalPublicOfferShares > 0 {
		return sample.PublicOfferRatio * sample.FinalPublicOfferShares / sample.InitialPublicOfferShares
	}
	if sample.PublicOfferRatio > 0 {
		return sample.PublicOfferRatio
	}
	return 0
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
	sampleBucket := AllocationCalibrationBucketForPoolPosition(publicMultiple, sample.AppliedAmountHKD, sample.AllocationPool, sample.BPosition)
	return sampleBucket.Key == bucket.Key
}

func AllocationCalibrationBucketForInput(input AllocationInput) AllocationCalibrationBucket {
	return AllocationCalibrationBucketForPoolPosition(
		calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple),
		input.AppliedAmountHKD,
		allocationApplicationGroup(input.AppliedAmountHKD),
		allocationInputBPosition(input),
	)
}

func normalizedAllocationPool(allocationPool string, appliedAmountHKD float64) string {
	switch allocationPool {
	case allocationApplicationGroupA, allocationApplicationGroupB:
		return allocationPool
	case "a":
		return allocationApplicationGroupA
	case "b":
		return allocationApplicationGroupB
	default:
		return allocationApplicationGroup(appliedAmountHKD)
	}
}

func normalizedBPosition(position string) string {
	position = strings.ToLower(strings.TrimSpace(position))
	switch position {
	case AllocationBPositionHead, AllocationBPositionMid, AllocationBPositionTop:
		return position
	case "head", "bhead":
		return AllocationBPositionHead
	case "top", "top_head", "btop":
		return AllocationBPositionTop
	default:
		return AllocationBPositionMid
	}
}

func allocationInputBPosition(input AllocationInput) string {
	if allocationApplicationGroup(input.AppliedAmountHKD) != allocationApplicationGroupB {
		return ""
	}
	effectiveBHead := effectiveBHeadLots(input.ApplicationLotTiers, input.ApplicationLotTiersSource, input.OfferPriceHKD, input.LotSize)
	if effectiveBHead > 0 && input.AppliedLots == effectiveBHead {
		return AllocationBPositionHead
	}
	maxTier := 0
	for _, lots := range NormalizeApplicationLotTiersWithSource(input.ApplicationLotTiers, input.ApplicationLotTiersSource) {
		if lots > maxTier {
			maxTier = lots
		}
	}
	if maxTier > 0 && input.AppliedLots == maxTier {
		return AllocationBPositionTop
	}
	return AllocationBPositionMid
}

func sampleAllocationRate(sample AllocationCalibrationSample) (float64, bool) {
	switch {
	case sample.ActualAllocationRate > 0:
		return quant.ClipFloat64(sample.ActualAllocationRate, allocationRateFloor, 1), true
	case sample.ActualAllocatedAmountHKD > 0 && sample.AppliedAmountHKD > 0:
		return quant.ClipFloat64(sample.ActualAllocatedAmountHKD/sample.AppliedAmountHKD, allocationRateFloor, 1), true
	case sample.ActualAllocatedLots > 0 && sample.AppliedLots > 0:
		return quant.ClipFloat64(sample.ActualAllocatedLots/float64(sample.AppliedLots), allocationRateFloor, 1), true
	case sample.OneLotSuccessRate > 0 && sample.AppliedLots <= 1:
		return quant.ClipFloat64(sample.OneLotSuccessRate, allocationRateFloor, 1), true
	default:
		return 0, false
	}
}

func isOneLotAnchorSample(sample AllocationCalibrationSample) bool {
	return sample.Source == AllocationLadderSourceOneLotAnchor ||
		sample.Source == "one_lot_success_rate" ||
		(sample.AppliedLots <= 1 && (sample.OneLotSuccessRate > 0 || sample.ActualAllocationRate > 0 || sample.ActualAllocatedAmountHKD > 0 || sample.ActualAllocatedLots > 0))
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
