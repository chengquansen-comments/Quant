package hkipo

import (
	"fmt"
	"math"
	"sort"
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

	AllocationSourceCalibratedHistory        = "calibrated_history"
	AllocationSourceCalibratedLadder         = "calibrated_ladder_history"
	AllocationSourceCalibratedOneLotAnchor   = "calibrated_one_lot_anchor"
	AllocationSourceRuleFallback             = "rule_fallback"
	AllocationSourceManualOverride           = "manual_override"
	AllocationSourceResidualProduction       = "residual_surface_production"
	AllocationSourceResidualFallbackSelector = "residual_surface_fallback_selector"
	AllocationSourceResidualFallbackRule     = "residual_surface_fallback_rule"
	AllocationSourceLotInterval              = "allocation_lot_interval_model_v0"
	AllocationSourceHighCapitalV14           = "allocation_high_capital_structural_router_v14"

	AllocationSelectorPolicyVersion = "HKIPO_ALLOCATION_SELECTOR_V0_3"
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
	CalibratedAllocationRate      float64 `json:"calibrated_allocation_rate,omitempty"`
	BucketKey                     string  `json:"bucket_key,omitempty"`
	SampleCount                   int     `json:"sample_count"`
	ShrinkageWeight               float64 `json:"shrinkage_weight"`
	RuleRate                      float64 `json:"rule_rate"`
	EmpiricalRate                 float64 `json:"empirical_rate,omitempty"`
	FinalRate                     float64 `json:"final_rate"`
	Confidence                    string  `json:"confidence"`
	Source                        string  `json:"source"`
	Reason                        string  `json:"reason"`
	SelectedModel                 string  `json:"selected_model,omitempty"`
	SelectorReason                string  `json:"selector_reason,omitempty"`
	SelectorSampleCount           int     `json:"selector_sample_count,omitempty"`
	SelectorTrainProfitErrorHKD   float64 `json:"selector_train_profit_error_hkd,omitempty"`
	SelectorTrainClippedMAPE      float64 `json:"selector_train_clipped_mape,omitempty"`
	SelectorTrainMAE              float64 `json:"selector_train_mae,omitempty"`
	ActualProductionModel         string  `json:"actual_production_model,omitempty"`
	ResidualSurfaceEnabled        bool    `json:"residual_surface_enabled,omitempty"`
	ResidualSurfaceFallbackReason string  `json:"residual_surface_fallback_reason,omitempty"`
	ResidualSurfaceNeighbors      int     `json:"residual_surface_neighbors,omitempty"`
	ResidualSurfaceShrink         float64 `json:"residual_surface_shrink,omitempty"`
	ResidualSurfaceClipped        bool    `json:"residual_surface_clipped,omitempty"`
	ResidualSurfaceRate           float64 `json:"residual_surface_rate,omitempty"`
	SelectorRate                  float64 `json:"selector_rate,omitempty"`
	RuleOnlyRate                  float64 `json:"rule_only_rate,omitempty"`
	ResidualHoldoutReason         string  `json:"residual_holdout_reason,omitempty"`
	ProductionFallbackSelector    bool    `json:"production_fallback_selector,omitempty"`
	ProductionFallbackRule        bool    `json:"production_fallback_rule,omitempty"`
}

type AllocationDemandBucketThresholds struct {
	P25    float64 `json:"p25,omitempty"`
	P60    float64 `json:"p60,omitempty"`
	P85    float64 `json:"p85,omitempty"`
	Source string  `json:"source,omitempty"`
	Count  int     `json:"count,omitempty"`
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

func allocationFilterSamplesForInput(input AllocationInput, samples []AllocationCalibrationSample) []AllocationCalibrationSample {
	if len(samples) == 0 {
		return nil
	}
	out := make([]AllocationCalibrationSample, 0, len(samples))
	inputCode := strings.ToUpper(strings.TrimSpace(input.StockCode))
	for _, sample := range samples {
		if inputCode != "" && strings.EqualFold(strings.TrimSpace(sample.StockCode), inputCode) {
			continue
		}
		if !input.ListingDate.IsZero() && (sample.ListingDate.IsZero() || !sample.ListingDate.Before(input.ListingDate)) {
			continue
		}
		out = append(out, sample)
	}
	return out
}

func allocationDemandBucketThresholdsForInput(input AllocationInput, regime string) AllocationDemandBucketThresholds {
	if input.DemandBucketThresholds.P25 > 0 && input.DemandBucketThresholds.P60 > input.DemandBucketThresholds.P25 && input.DemandBucketThresholds.P85 > input.DemandBucketThresholds.P60 {
		return input.DemandBucketThresholds
	}
	samples := input.CalibrationSamples
	if input.CalibrationProvider != nil {
		samples = input.CalibrationProvider.SamplesBefore(input.ListingDate)
	}
	samples = allocationFilterSamplesForInput(input, samples)
	if thresholds, ok := allocationRollingDemandThresholds(samples, regime, true); ok {
		return thresholds
	}
	if thresholds, ok := allocationRollingDemandThresholds(samples, "", false); ok {
		return thresholds
	}
	return AllocationDemandBucketThresholds{
		P25:    allocationDemandMidThreshold,
		P60:    allocationDemandHighThreshold,
		P85:    allocationDemandExtremeThreshold,
		Source: "fixed_threshold_fallback",
		Count:  len(samples),
	}
}

func allocationRollingDemandThresholds(samples []AllocationCalibrationSample, regime string, matchRegime bool) (AllocationDemandBucketThresholds, bool) {
	byStock := map[string]float64{}
	for _, sample := range samples {
		multiple := calibrationDemandMultiple(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple)
		if multiple <= 0 {
			continue
		}
		if matchRegime && allocationRegime(sample.ListingDate, "", false) != regime {
			continue
		}
		code := strings.ToUpper(strings.TrimSpace(sample.StockCode))
		if code == "" {
			code = fmt.Sprintf("row:%d:%f", sample.AppliedLots, sample.AppliedAmountHKD)
		}
		if _, ok := byStock[code]; !ok {
			byStock[code] = multiple
		}
	}
	if len(byStock) < 30 {
		return AllocationDemandBucketThresholds{}, false
	}
	values := make([]float64, 0, len(byStock))
	for _, multiple := range byStock {
		values = append(values, multiple)
	}
	sort.Float64s(values)
	source := "rolling_global_quantile"
	if matchRegime {
		source = "rolling_regime_quantile"
	}
	return AllocationDemandBucketThresholds{
		P25:    allocationQuantile(values, 0.25),
		P60:    allocationQuantile(values, 0.60),
		P85:    allocationQuantile(values, 0.85),
		Source: source,
		Count:  len(values),
	}, true
}

func allocationQuantile(sorted []float64, q float64) float64 {
	if len(sorted) == 0 {
		return 0
	}
	if q <= 0 {
		return sorted[0]
	}
	if q >= 1 {
		return sorted[len(sorted)-1]
	}
	pos := q * float64(len(sorted)-1)
	lo := int(math.Floor(pos))
	hi := int(math.Ceil(pos))
	if lo == hi {
		return sorted[lo]
	}
	frac := pos - float64(lo)
	return sorted[lo]*(1-frac) + sorted[hi]*frac
}

func AllocationCalibrationBucketFor(publicSubscriptionMultiple, appliedAmountHKD float64) AllocationCalibrationBucket {
	return AllocationCalibrationBucketForWithThresholds(publicSubscriptionMultiple, appliedAmountHKD, AllocationDemandBucketThresholds{})
}

func AllocationCalibrationBucketForWithThresholds(publicSubscriptionMultiple, appliedAmountHKD float64, thresholds AllocationDemandBucketThresholds) AllocationCalibrationBucket {
	return AllocationCalibrationBucketForPoolPositionWithThresholds(publicSubscriptionMultiple, appliedAmountHKD, "", "", thresholds)
}

func AllocationCalibrationBucketForPool(publicSubscriptionMultiple, appliedAmountHKD float64, allocationPool string) AllocationCalibrationBucket {
	return AllocationCalibrationBucketForPoolPosition(publicSubscriptionMultiple, appliedAmountHKD, allocationPool, "")
}

func AllocationCalibrationBucketForPoolPosition(publicSubscriptionMultiple, appliedAmountHKD float64, allocationPool, bPosition string) AllocationCalibrationBucket {
	return AllocationCalibrationBucketForPoolPositionWithThresholds(publicSubscriptionMultiple, appliedAmountHKD, allocationPool, bPosition, AllocationDemandBucketThresholds{})
}

func AllocationCalibrationBucketForPoolPositionWithThresholds(publicSubscriptionMultiple, appliedAmountHKD float64, allocationPool, bPosition string, thresholds AllocationDemandBucketThresholds) AllocationCalibrationBucket {
	if thresholds.P25 <= 0 || thresholds.P60 <= thresholds.P25 || thresholds.P85 <= thresholds.P60 {
		thresholds = AllocationDemandBucketThresholds{
			P25:    allocationDemandMidThreshold,
			P60:    allocationDemandHighThreshold,
			P85:    allocationDemandExtremeThreshold,
			Source: "fixed_threshold_fallback",
		}
	}
	demand := AllocationDemandLow
	switch {
	case publicSubscriptionMultiple >= thresholds.P85:
		demand = AllocationDemandExtreme
	case publicSubscriptionMultiple >= thresholds.P60:
		demand = AllocationDemandHigh
	case publicSubscriptionMultiple >= thresholds.P25:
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
			Reason:                   fmt.Sprintf("manual_override selector_policy_version=%s actual_selected_model=manual_override rule_rate=%.6f final_rate=%.6f", AllocationSelectorPolicyVersion, ruleRate, finalRate),
			ActualProductionModel:    AllocationSourceManualOverride,
			RuleOnlyRate:             ruleRate,
		}
	}

	selector := calibrateAllocationRateSelectorManaged(input, ruleRate)
	selector.ActualProductionModel = AllocationEvaluationModelSelectorManaged
	selector.SelectorRate = selector.FinalRate
	selector.RuleOnlyRate = ruleRate

	residual := estimateAllocationResidualSurface(input, ruleRate)
	productionModel := strings.TrimSpace(input.ProductionModel)
	if productionModel == "" {
		productionModel = DefaultParams().Config.AllocationProductionModel
	}
	switch productionModel {
	case AllocationEvaluationModelLotInterval:
		return chooseAllocationLotInterval(input, ruleRate, selector)
	case AllocationEvaluationModelBCurveExpert:
		return chooseAllocationBCurveExpert(input, ruleRate, selector, residual)
	case AllocationEvaluationModelExposureRouter:
		return chooseAllocationExposureRouter(input, ruleRate, selector, residual)
	case AllocationEvaluationModelResidualSurface:
		return chooseResidualSurfaceChallenger(input, ruleRate, selector, residual)
	case AllocationEvaluationModelHighCapitalV14:
		return chooseAllocationHighCapitalV14(input, ruleRate, selector, residual)
	}
	return chooseResidualSurfaceProduction(input, ruleRate, selector, residual)
}

type allocationResidualSurfaceEstimate struct {
	Rate               float64
	Enabled            bool
	Neighbors          int
	EffectiveNeighbors float64
	Shrink             float64
	AvgResidual        float64
	Clipped            bool
	FallbackReason     string
	HoldoutReason      string
}

func calibrateAllocationRateSelectorManaged(input AllocationInput, ruleRate float64) AllocationCalibrationResult {
	bucket := AllocationCalibrationBucketForInput(input)
	samples := input.CalibrationSamples
	if input.CalibrationProvider != nil {
		samples = input.CalibrationProvider.SamplesBefore(input.ListingDate)
	}
	samples = allocationFilterSamplesForInput(input, samples)

	var ladderWeightedSum float64
	var ladderWeightSum float64
	var ladderCount int
	var oneLotSum float64
	var oneLotCount int
	for _, sample := range samples {
		if !sampleMatchesAllocationBucketWithThresholds(sample, bucket, input.DemandBucketThresholds) {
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
		reason := fmt.Sprintf("selector_policy_version=%s actual_selected_model=rule_only bucket=%s sample_count=0 rule_rate=%.6f final_rate=%.6f", AllocationSelectorPolicyVersion, bucket.Key, ruleRate, ruleRate)
		if input.OneLotSuccessRate > 0 && input.OneLotAnchoredRate > input.BaseAllocationRate {
			source = AllocationSourceCalibratedOneLotAnchor
			reason = fmt.Sprintf("selector_policy_version=%s actual_selected_model=one_lot_anchor bucket=%s sample_count=0 one_lot_anchor=%.6f rule_rate=%.6f final_rate=%.6f", AllocationSelectorPolicyVersion, bucket.Key, input.OneLotAnchoredRate, ruleRate, ruleRate)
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
			SelectedModel:   AllocationEvaluationModelRuleOnly,
			SelectorReason:  "insufficient_bucket_samples",
		}
	}

	selector := selectAllocationBucketModel(input, bucket, samples, source)
	if source == AllocationSourceCalibratedLadder && selector.Model == AllocationEvaluationModelRuleOnly {
		return AllocationCalibrationResult{
			BucketKey:                   bucket.Key,
			SampleCount:                 count,
			ShrinkageWeight:             0,
			RuleRate:                    ruleRate,
			EmpiricalRate:               empiricalRate,
			FinalRate:                   ruleRate,
			Confidence:                  "medium",
			Source:                      AllocationSourceRuleFallback,
			Reason:                      fmt.Sprintf("source=bucket_selector selector_policy_version=%s actual_selected_model=rule_only bucket=%s sample_count=%d selected_model=%s rule_rate=%.6f empirical_rate=%.6f final_rate=%.6f selector_reason=%s", AllocationSelectorPolicyVersion, bucket.Key, count, selector.Model, ruleRate, empiricalRate, ruleRate, selector.Reason),
			SelectedModel:               selector.Model,
			SelectorReason:              selector.Reason,
			SelectorSampleCount:         selector.SampleCount,
			SelectorTrainProfitErrorHKD: selector.ProfitErrorHKD,
			SelectorTrainClippedMAPE:    selector.ClippedMAPE,
			SelectorTrainMAE:            selector.MAE,
		}
	}

	weight := allocationShrinkageWeightForModel(selector.Model, count)
	finalRate := quant.ClipFloat64(empiricalRate*weight+ruleRate*(1-weight), allocationRateFloor, 1)
	if selector.Model == AllocationEvaluationModelBucketEmpirical {
		weight = 1
		finalRate = quant.ClipFloat64(empiricalRate, allocationRateFloor, 1)
	}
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
			"source=%s selector_policy_version=%s actual_selected_model=%s bucket=%s sample_count=%d rule_rate=%.6f empirical_rate=%.6f shrinkage_weight=%.2f final_rate=%.6f%s",
			sourceReason,
			AllocationSelectorPolicyVersion,
			allocationActualSelectedModelLabel(selector.Model),
			bucket.Key,
			count,
			ruleRate,
			empiricalRate,
			weight,
			finalRate,
			weightedReason,
		),
		SelectedModel:               selector.Model,
		SelectorReason:              selector.Reason,
		SelectorSampleCount:         selector.SampleCount,
		SelectorTrainProfitErrorHKD: selector.ProfitErrorHKD,
		SelectorTrainClippedMAPE:    selector.ClippedMAPE,
		SelectorTrainMAE:            selector.MAE,
	}
}

func estimateAllocationResidualSurface(input AllocationInput, ruleRate float64) allocationResidualSurfaceEstimate {
	samples := input.CalibrationSamples
	if input.CalibrationProvider != nil {
		samples = input.CalibrationProvider.SamplesBefore(input.ListingDate)
	}
	samples = allocationFilterSamplesForInput(input, samples)
	targetGroup := allocationApplicationGroup(input.AppliedAmountHKD)
	targetBucket := AllocationCalibrationBucketForInput(input)
	targetRegime := allocationRegime(input.ListingDate, input.Mechanism, input.IsSpecialist18C)
	targetEffectiveBHead := effectiveBHeadLots(input.ApplicationLotTiers, input.ApplicationLotTiersSource, input.OfferPriceHKD, input.LotSize)
	targetBRatio, _, targetBRankPct, _ := allocationBContinuousPosition(input, targetEffectiveBHead, targetGroup)

	var weightedResidualSum float64
	var weightSum float64
	var neighbors int
	for _, sample := range samples {
		if !residualSurfaceComparableSample(input, targetBucket, targetGroup, sample) {
			continue
		}
		actual, ok := sampleAllocationRate(sample)
		if !ok {
			continue
		}
		sampleInput := residualSurfaceSampleInput(input, sample)
		sampleGroup := normalizedAllocationPool(sample.AllocationPool, sample.AppliedAmountHKD)
		sampleRuleRate := allocationRuleRate(sampleInput, sampleGroup, samplePublicFinalPctWithFallback(sample, input))
		if sampleRuleRate <= 0 {
			continue
		}
		residual := math.Log(clipAllocationEvaluationRate(actual) / clipAllocationEvaluationRate(sampleRuleRate))
		weight := residualSurfaceSampleWeight(input, targetRegime, targetGroup, targetBucket, targetEffectiveBHead, targetBRatio, targetBRankPct, sample)
		if weight <= 0 {
			continue
		}
		weightedResidualSum += residual * weight
		weightSum += weight
		neighbors++
	}
	if neighbors < allocationResidualSurfaceMinNeighbors || weightSum <= 0 {
		return allocationResidualSurfaceEstimate{
			Rate:               ruleRate,
			Neighbors:          neighbors,
			EffectiveNeighbors: weightSum,
			FallbackReason:     "residual_surface_insufficient_neighbors",
		}
	}
	avgResidual := weightedResidualSum / weightSum
	shrink := math.Min(1, weightSum/allocationResidualSurfaceTargetNeighbors)
	shrunkResidual := avgResidual * shrink
	clippedResidual := math.Max(-allocationResidualSurfaceClip, math.Min(allocationResidualSurfaceClip, shrunkResidual))
	return allocationResidualSurfaceEstimate{
		Rate:               clipAllocationEvaluationRate(ruleRate * math.Exp(clippedResidual)),
		Enabled:            true,
		Neighbors:          neighbors,
		EffectiveNeighbors: weightSum,
		Shrink:             shrink,
		AvgResidual:        avgResidual,
		Clipped:            clippedResidual != shrunkResidual,
	}
}

func chooseResidualSurfaceProduction(input AllocationInput, ruleRate float64, selector AllocationCalibrationResult, residual allocationResidualSurfaceEstimate) AllocationCalibrationResult {
	result := selector
	result.ActualProductionModel = "residual_surface_production"
	result.RuleOnlyRate = ruleRate
	result.SelectorRate = selector.FinalRate
	result.ResidualSurfaceRate = residual.Rate
	result.ResidualSurfaceNeighbors = residual.Neighbors
	result.ResidualSurfaceShrink = residual.Shrink
	result.ResidualSurfaceClipped = residual.Clipped

	if !residual.Enabled {
		result.Source = AllocationSourceResidualFallbackSelector
		result.ResidualSurfaceFallbackReason = residual.FallbackReason
		result.ProductionFallbackSelector = true
		result.Reason = fmt.Sprintf("%s actual_production_model=residual_surface_production residual_surface_enabled=false residual_surface_fallback_reason=%s residual_surface_neighbors=%d residual_surface_shrink=%.6f residual_surface_clipped=%t residual_surface_rate=%.6f selector_rate=%.6f rule_only_rate=%.6f residual_holdout_reason=",
			result.Reason, residual.FallbackReason, residual.Neighbors, residual.Shrink, residual.Clipped, residual.Rate, selector.FinalRate, ruleRate)
		return result
	}

	selectedModelLabel := allocationActualSelectedModelLabel(selector.SelectedModel)
	switch selectedModelLabel {
	case "history", "empirical", "v2", "v3":
		result.Source = AllocationSourceResidualFallbackSelector
		result.ResidualSurfaceFallbackReason = "history_like_selector_holdout"
		result.ResidualHoldoutReason = "history_like_selector_holdout"
		result.ProductionFallbackSelector = true
		result.Reason = fmt.Sprintf("%s actual_production_model=residual_surface_production residual_surface_enabled=false residual_surface_fallback_reason=%s residual_surface_neighbors=%d residual_surface_shrink=%.6f residual_surface_clipped=%t residual_surface_rate=%.6f selector_rate=%.6f rule_only_rate=%.6f residual_holdout_reason=%s",
			result.Reason, result.ResidualSurfaceFallbackReason, residual.Neighbors, residual.Shrink, residual.Clipped, residual.Rate, selector.FinalRate, ruleRate, result.ResidualHoldoutReason)
		return result
	}

	if AllocationCalibrationBucketForInput(input).DemandBucket == AllocationDemandExtreme {
		if residual.Neighbors < 80 || residual.Shrink < 0.5 || residual.Clipped {
			result.Source = AllocationSourceResidualFallbackSelector
			result.ResidualSurfaceFallbackReason = "extreme_demand_safety_holdout"
			result.ResidualHoldoutReason = "extreme_demand_safety_holdout"
			result.ProductionFallbackSelector = true
			result.Reason = fmt.Sprintf("%s actual_production_model=residual_surface_production residual_surface_enabled=false residual_surface_fallback_reason=%s residual_surface_neighbors=%d residual_surface_shrink=%.6f residual_surface_clipped=%t residual_surface_rate=%.6f selector_rate=%.6f rule_only_rate=%.6f residual_holdout_reason=%s",
				result.Reason, result.ResidualSurfaceFallbackReason, residual.Neighbors, residual.Shrink, residual.Clipped, residual.Rate, selector.FinalRate, ruleRate, result.ResidualHoldoutReason)
			return result
		}
	}

	if residual.Rate <= 0 {
		result.Source = AllocationSourceResidualFallbackRule
		result.FinalRate = ruleRate
		result.CalibratedAllocationRate = ruleRate
		result.Confidence = "low"
		result.ResidualSurfaceFallbackReason = "residual_surface_invalid_rate"
		result.ProductionFallbackRule = true
		result.Reason = fmt.Sprintf("%s actual_production_model=residual_surface_production residual_surface_enabled=false residual_surface_fallback_reason=%s residual_surface_neighbors=%d residual_surface_shrink=%.6f residual_surface_clipped=%t residual_surface_rate=%.6f selector_rate=%.6f rule_only_rate=%.6f residual_holdout_reason=",
			result.Reason, result.ResidualSurfaceFallbackReason, residual.Neighbors, residual.Shrink, residual.Clipped, residual.Rate, selector.FinalRate, ruleRate)
		return result
	}

	result.Source = AllocationSourceResidualProduction
	result.FinalRate = residual.Rate
	result.CalibratedAllocationRate = residual.Rate
	result.ResidualSurfaceEnabled = true
	result.Reason = fmt.Sprintf("%s actual_production_model=residual_surface_production residual_surface_enabled=true residual_surface_fallback_reason= residual_surface_neighbors=%d residual_surface_shrink=%.6f residual_surface_clipped=%t residual_surface_rate=%.6f selector_rate=%.6f rule_only_rate=%.6f residual_holdout_reason=",
		result.Reason, residual.Neighbors, residual.Shrink, residual.Clipped, residual.Rate, selector.FinalRate, ruleRate)
	return result
}

type allocationHighCapitalEstimate struct {
	Lots           float64
	BaselineLots   float64
	StructuralLots float64
	Weight         float64
	Adjustment     float64
	DemandResidual float64
	HighResidual   float64
	PoolPosition   float64
	Enabled        bool
	FallbackReason string
}

func chooseAllocationHighCapitalV14(input AllocationInput, ruleRate float64, selector AllocationCalibrationResult, residual allocationResidualSurfaceEstimate) AllocationCalibrationResult {
	baseline := chooseResidualSurfaceProduction(input, ruleRate, selector, residual)
	baseline.ActualProductionModel = AllocationEvaluationModelHighCapitalV14
	baseline.RuleOnlyRate = ruleRate
	baseline.SelectorRate = selector.FinalRate
	baseline.ResidualSurfaceRate = residual.Rate
	baseline.ResidualSurfaceNeighbors = residual.Neighbors
	baseline.ResidualSurfaceShrink = residual.Shrink
	baseline.ResidualSurfaceClipped = residual.Clipped

	estimate := estimateAllocationHighCapitalV14(input, baseline.FinalRate)
	if !estimate.Enabled {
		baseline.Reason = fmt.Sprintf("%s actual_production_model=%s high_capital_router_enabled=false high_capital_router_fallback_reason=%s high_capital_baseline_lots=%.6f high_capital_structural_lots=%.6f high_capital_pool_position=%.6f",
			baseline.Reason, AllocationEvaluationModelHighCapitalV14, estimate.FallbackReason, estimate.BaselineLots, estimate.StructuralLots, estimate.PoolPosition)
		return baseline
	}

	finalRate := quant.ClipFloat64(estimate.Lots/float64(input.AppliedLots), allocationRateFloor, 1)
	result := baseline
	result.Source = AllocationSourceHighCapitalV14
	result.FinalRate = finalRate
	result.CalibratedAllocationRate = finalRate
	result.SelectedModel = AllocationEvaluationModelHighCapitalV14
	result.Reason = fmt.Sprintf("%s actual_production_model=%s high_capital_router_enabled=true high_capital_baseline_lots=%.6f high_capital_structural_lots=%.6f high_capital_final_lots=%.6f high_capital_weight=%.6f high_capital_adjustment=%.6f high_capital_demand_residual=%.6f high_capital_high_residual=%.6f high_capital_pool_position=%.6f",
		result.Reason, AllocationEvaluationModelHighCapitalV14, estimate.BaselineLots, estimate.StructuralLots, estimate.Lots, estimate.Weight, estimate.Adjustment, estimate.DemandResidual, estimate.HighResidual, estimate.PoolPosition)
	return result
}

func estimateAllocationHighCapitalV14(input AllocationInput, baselineRate float64) allocationHighCapitalEstimate {
	if input.AppliedLots <= 0 || input.AppliedAmountHKD <= 0 || input.LotSize <= 0 {
		return allocationHighCapitalEstimate{FallbackReason: "invalid_input"}
	}
	baselineLots := quant.ClipFloat64(baselineRate*float64(input.AppliedLots), 0, float64(input.AppliedLots))
	estimate := allocationHighCapitalEstimate{Lots: baselineLots, BaselineLots: baselineLots}
	amount := input.AppliedAmountHKD
	bucket := allocationHighCapitalDemandBucket(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
	if bucket == "extreme" {
		estimate.FallbackReason = "extreme_demand"
		return estimate
	}
	if amount < 5_000_000 {
		estimate.FallbackReason = "below_high_capital_threshold"
		return estimate
	}
	structural := allocationHighCapitalStructuralLots(input, baselineLots)
	estimate.StructuralLots = structural
	estimate.PoolPosition = allocationHighCapitalPoolPosition(input)
	if structural <= baselineLots*1.05 {
		estimate.FallbackReason = "structural_not_above_baseline"
		return estimate
	}

	weight := 0.42
	if amount >= 20_000_000 {
		switch bucket {
		case "low":
			weight = 0.82
		case "mid":
			weight = 0.70
		default:
			weight = 0.54
		}
	} else if bucket == "mid" || bucket == "high" {
		weight = 0.50
	}
	if estimate.PoolPosition > 0.35 {
		weight *= 0.80
	}
	if estimate.PoolPosition > 0 && estimate.PoolPosition < 0.08 {
		weight += 0.06
	}
	if input.SameBatchStatsAvailable && input.SameBatchSize >= 2 {
		if input.SameBatchHeatRankPct <= 0.25 && input.SameBatchCapitalRankPct <= 0.50 {
			weight += 0.05
		}
		if input.SameBatchPoolPressure > 1.8 && input.SameBatchHeatRankPct > 0.50 {
			weight *= 0.84
		}
	}
	demandResidual, highResidual := allocationHighCapitalResiduals(input)
	adj := quant.ClipFloat64(1+0.10*demandResidual+0.07*highResidual, 0.86, 1.24)
	target := (1-weight)*baselineLots + weight*structural*adj
	capMultiplier := 5.5
	if amount >= 20_000_000 {
		capMultiplier = 14.0
	}
	estimate.Lots = quant.ClipFloat64(math.Min(target, baselineLots*capMultiplier+4), 0, float64(input.AppliedLots))
	estimate.Weight = weight
	estimate.Adjustment = adj
	estimate.DemandResidual = demandResidual
	estimate.HighResidual = highResidual
	estimate.Enabled = true
	return estimate
}

func allocationHighCapitalStructuralLots(input AllocationInput, baselineLots float64) float64 {
	demand := calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
	if demand < 1 {
		demand = 1
	}
	proRataLots := float64(input.AppliedLots) / demand
	switch allocationHighCapitalDemandBucket(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple) {
	case "low":
		proRataLots *= 1.15
	case "mid":
		proRataLots *= 1.05
	case "extreme":
		proRataLots *= 0.85
	}
	position := allocationHighCapitalPoolPosition(input)
	if position > 0.25 {
		proRataLots *= 0.90
	}
	if position > 0.50 {
		proRataLots *= 0.85
	}
	return quant.ClipFloat64(proRataLots, 0, math.Max(float64(input.AppliedLots), baselineLots))
}

func allocationHighCapitalPoolPosition(input AllocationInput) float64 {
	if input.PoolPublicOfferShares <= 0 || input.LotSize <= 0 || input.AppliedLots <= 0 {
		return 0
	}
	return safeDivide(float64(input.AppliedLots*input.LotSize), input.PoolPublicOfferShares)
}

func allocationHighCapitalDemandBucket(publicMultiple, marginMultiple float64) string {
	demand := math.Max(publicMultiple, marginMultiple)
	switch {
	case demand < 30:
		return "low"
	case demand < 100:
		return "mid"
	case demand < 300:
		return "high"
	default:
		return "extreme"
	}
}

func allocationHighCapitalResiduals(input AllocationInput) (float64, float64) {
	samples := input.CalibrationSamples
	if input.CalibrationProvider != nil {
		samples = input.CalibrationProvider.SamplesBefore(input.ListingDate)
	}
	samples = allocationFilterSamplesForInput(input, samples)
	if len(samples) == 0 {
		return 0, 0
	}
	targetBucket := allocationHighCapitalDemandBucket(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
	demandResiduals := []float64{}
	highResiduals := []float64{}
	for _, sample := range samples {
		actualLots := allocationHighCapitalSampleActualLots(sample)
		if actualLots <= 0 || sample.AppliedLots <= 0 || sample.AppliedAmountHKD <= 0 {
			continue
		}
		sampleInput := residualSurfaceSampleInput(input, sample)
		sampleGroup := normalizedAllocationPool(sample.AllocationPool, sample.AppliedAmountHKD)
		baselineRate := allocationRuleRate(sampleInput, sampleGroup, samplePublicFinalPctWithFallback(sample, input))
		baselineLots := baselineRate * float64(sample.AppliedLots)
		if baselineLots <= 0 {
			continue
		}
		residual := actualLots/baselineLots - 1
		if allocationHighCapitalDemandBucket(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple) == targetBucket {
			demandResiduals = append(demandResiduals, residual)
		}
		if sample.AppliedAmountHKD >= 4_000_000 {
			highResiduals = append(highResiduals, residual)
		}
	}
	return allocationMedianClipped(demandResiduals, 0.45), allocationMedianClipped(highResiduals, 0.35)
}

func allocationHighCapitalSampleActualLots(sample AllocationCalibrationSample) float64 {
	if sample.ActualAllocatedLots > 0 {
		return sample.ActualAllocatedLots
	}
	rate, ok := sampleAllocationRate(sample)
	if !ok || sample.AppliedLots <= 0 {
		return 0
	}
	return rate * float64(sample.AppliedLots)
}

func allocationMedianClipped(values []float64, limit float64) float64 {
	if len(values) == 0 {
		return 0
	}
	cp := append([]float64(nil), values...)
	sort.Float64s(cp)
	mid := len(cp) / 2
	median := cp[mid]
	if len(cp)%2 == 0 {
		median = 0.5 * (cp[mid-1] + cp[mid])
	}
	return quant.ClipFloat64(median, -limit, limit)
}

func chooseResidualSurfaceChallenger(input AllocationInput, ruleRate float64, selector AllocationCalibrationResult, residual allocationResidualSurfaceEstimate) AllocationCalibrationResult {
	result := selector
	result.ActualProductionModel = AllocationEvaluationModelResidualSurface
	result.RuleOnlyRate = ruleRate
	result.SelectorRate = selector.FinalRate
	result.ResidualSurfaceRate = residual.Rate
	result.ResidualSurfaceNeighbors = residual.Neighbors
	result.ResidualSurfaceShrink = residual.Shrink
	result.ResidualSurfaceClipped = residual.Clipped

	if !residual.Enabled {
		result.Source = AllocationSourceResidualFallbackRule
		result.FinalRate = ruleRate
		result.CalibratedAllocationRate = ruleRate
		result.Confidence = "low"
		result.ResidualSurfaceFallbackReason = residual.FallbackReason
		result.ProductionFallbackRule = true
		result.Reason = fmt.Sprintf("%s actual_production_model=%s primary_metric=%s residual_surface_enabled=false residual_surface_fallback_reason=%s residual_surface_neighbors=%d residual_surface_shrink=%.6f residual_surface_clipped=%t residual_surface_rate=%.6f selector_rate=%.6f rule_only_rate=%.6f residual_holdout_reason=",
			result.Reason, AllocationEvaluationModelResidualSurface, input.PrimaryMetric, residual.FallbackReason, residual.Neighbors, residual.Shrink, residual.Clipped, residual.Rate, selector.FinalRate, ruleRate)
		return result
	}

	result.Source = AllocationSourceCalibratedLadder
	result.FinalRate = residual.Rate
	result.CalibratedAllocationRate = residual.Rate
	result.ResidualSurfaceEnabled = true
	result.Reason = fmt.Sprintf("%s actual_production_model=%s primary_metric=%s residual_surface_enabled=true residual_surface_fallback_reason= residual_surface_neighbors=%d residual_surface_shrink=%.6f residual_surface_clipped=%t residual_surface_rate=%.6f selector_rate=%.6f rule_only_rate=%.6f residual_holdout_reason=",
		result.Reason, AllocationEvaluationModelResidualSurface, input.PrimaryMetric, residual.Neighbors, residual.Shrink, residual.Clipped, residual.Rate, selector.FinalRate, ruleRate)
	return result
}

func chooseAllocationExposureRouter(input AllocationInput, ruleRate float64, selector AllocationCalibrationResult, residual allocationResidualSurfaceEstimate) AllocationCalibrationResult {
	if reason, ok := allocationExposureRouterV3Reason(input); ok {
		v3 := calibrateAllocationRateWeightedHistoryModel(input, ruleRate, AllocationEvaluationModelWeightedV3)
		if v3.SampleCount > 0 && v3.Source != AllocationSourceRuleFallback {
			v3.ActualProductionModel = AllocationEvaluationModelExposureRouter
			v3.RuleOnlyRate = ruleRate
			v3.SelectorRate = selector.FinalRate
			v3.ResidualSurfaceRate = residual.Rate
			v3.ResidualSurfaceNeighbors = residual.Neighbors
			v3.ResidualSurfaceShrink = residual.Shrink
			v3.ResidualSurfaceClipped = residual.Clipped
			v3.Reason = fmt.Sprintf("%s actual_production_model=%s primary_metric=%s router_selected_model=%s router_reason=%s residual_surface_rate=%.6f selector_rate=%.6f",
				v3.Reason, AllocationEvaluationModelExposureRouter, input.PrimaryMetric, AllocationEvaluationModelWeightedV3, reason, residual.Rate, selector.FinalRate)
			return v3
		}
	}

	result := chooseResidualSurfaceChallenger(input, ruleRate, selector, residual)
	result.ActualProductionModel = AllocationEvaluationModelExposureRouter
	routerReason := "residual_surface_default"
	if !residual.Enabled {
		routerReason = "residual_surface_default_rule_fallback"
	}
	result.Reason = fmt.Sprintf("%s actual_production_model=%s primary_metric=%s router_selected_model=%s router_reason=%s",
		result.Reason, AllocationEvaluationModelExposureRouter, input.PrimaryMetric, AllocationEvaluationModelResidualSurface, routerReason)
	return result
}

type allocationBCurveExpertEstimate struct {
	Rate            float64
	Enabled         bool
	Neighbors       int
	EffectiveWeight float64
	Shrink          float64
	AvgLogUplift    float64
	Clipped         bool
	FallbackReason  string
}

func chooseAllocationBCurveExpert(input AllocationInput, ruleRate float64, selector AllocationCalibrationResult, residual allocationResidualSurfaceEstimate) AllocationCalibrationResult {
	bCurve := estimateAllocationBCurveExpert(input, ruleRate)
	if bCurve.Enabled {
		result := selector
		result.ActualProductionModel = AllocationEvaluationModelBCurveExpert
		result.RuleOnlyRate = ruleRate
		result.SelectorRate = selector.FinalRate
		result.ResidualSurfaceRate = residual.Rate
		result.ResidualSurfaceNeighbors = residual.Neighbors
		result.ResidualSurfaceShrink = residual.Shrink
		result.ResidualSurfaceClipped = residual.Clipped
		result.Source = AllocationSourceCalibratedLadder
		result.FinalRate = bCurve.Rate
		result.CalibratedAllocationRate = bCurve.Rate
		result.SampleCount = bCurve.Neighbors
		result.ShrinkageWeight = bCurve.Shrink
		result.Confidence = allocationCalibrationConfidence(bCurve.Neighbors)
		result.SelectedModel = AllocationEvaluationModelBCurveExpert
		result.Reason = fmt.Sprintf("%s actual_production_model=%s primary_metric=%s router_selected_model=%s router_reason=b_curve_low_mid_large_b b_curve_neighbors=%d b_curve_effective_weight=%.6f b_curve_shrink=%.6f b_curve_avg_log_uplift=%.6f b_curve_clipped=%t b_curve_rate=%.6f residual_surface_rate=%.6f selector_rate=%.6f",
			result.Reason, AllocationEvaluationModelBCurveExpert, input.PrimaryMetric, AllocationEvaluationModelBCurveExpert, bCurve.Neighbors, bCurve.EffectiveWeight, bCurve.Shrink, bCurve.AvgLogUplift, bCurve.Clipped, bCurve.Rate, residual.Rate, selector.FinalRate)
		return result
	}

	result := chooseAllocationExposureRouter(input, ruleRate, selector, residual)
	result.ActualProductionModel = AllocationEvaluationModelBCurveExpert
	result.Reason = fmt.Sprintf("%s actual_production_model=%s primary_metric=%s router_selected_model=%s router_reason=a45_fallback b_curve_fallback_reason=%s",
		result.Reason, AllocationEvaluationModelBCurveExpert, input.PrimaryMetric, result.SelectedModel, bCurve.FallbackReason)
	return result
}

type allocationLotIntervalEstimate struct {
	Rate           float64
	LotsP05        float64
	LotsP50        float64
	LotsP95        float64
	Enabled        bool
	BucketKey      string
	Neighbors      int
	Shrink         float64
	MedianResidual float64
	FallbackReason string
}

func chooseAllocationLotInterval(input AllocationInput, ruleRate float64, selector AllocationCalibrationResult) AllocationCalibrationResult {
	estimate := estimateAllocationLotInterval(input, ruleRate)
	if !estimate.Enabled {
		result := selector
		result.ActualProductionModel = AllocationEvaluationModelLotInterval
		result.RuleOnlyRate = ruleRate
		result.SelectorRate = selector.FinalRate
		result.Source = selector.Source
		result.FinalRate = selector.FinalRate
		result.CalibratedAllocationRate = selector.FinalRate
		result.ResidualSurfaceFallbackReason = estimate.FallbackReason
		result.ProductionFallbackSelector = true
		result.Reason = fmt.Sprintf("%s actual_production_model=%s lot_interval_enabled=false lot_interval_fallback_reason=%s lot_interval_bucket=%s lot_interval_neighbors=%d lot_interval_shrink=%.6f selector_rate=%.6f rule_only_rate=%.6f",
			result.Reason, AllocationEvaluationModelLotInterval, estimate.FallbackReason, estimate.BucketKey, estimate.Neighbors, estimate.Shrink, selector.FinalRate, ruleRate)
		return result
	}
	result := selector
	result.ActualProductionModel = AllocationEvaluationModelLotInterval
	result.RuleOnlyRate = ruleRate
	result.SelectorRate = selector.FinalRate
	result.Source = AllocationSourceLotInterval
	result.FinalRate = estimate.Rate
	result.CalibratedAllocationRate = estimate.Rate
	result.SampleCount = estimate.Neighbors
	result.ShrinkageWeight = estimate.Shrink
	result.Confidence = allocationCalibrationConfidence(estimate.Neighbors)
	result.SelectedModel = AllocationEvaluationModelLotInterval
	result.Reason = fmt.Sprintf("%s actual_production_model=%s lot_interval_enabled=true lot_interval_bucket=%s lot_interval_neighbors=%d lot_interval_shrink=%.6f lot_interval_median_residual=%.6f lot_interval_lots_p05=%.4f lot_interval_lots_p50=%.4f lot_interval_lots_p95=%.4f lot_interval_rate=%.6f selector_rate=%.6f rule_only_rate=%.6f",
		result.Reason, AllocationEvaluationModelLotInterval, estimate.BucketKey, estimate.Neighbors, estimate.Shrink, estimate.MedianResidual, estimate.LotsP05, estimate.LotsP50, estimate.LotsP95, estimate.Rate, selector.FinalRate, ruleRate)
	return result
}

func estimateAllocationLotInterval(input AllocationInput, ruleRate float64) allocationLotIntervalEstimate {
	if input.AppliedLots <= 0 || input.AppliedAmountHKD <= 0 || input.OfferPriceHKD <= 0 || input.LotSize <= 0 {
		return allocationLotIntervalEstimate{Rate: ruleRate, FallbackReason: "invalid_input"}
	}
	samples := input.CalibrationSamples
	if input.CalibrationProvider != nil {
		samples = input.CalibrationProvider.SamplesBefore(input.ListingDate)
	}
	samples = allocationFilterSamplesForInput(input, samples)
	if len(samples) < 80 {
		return allocationLotIntervalEstimate{Rate: ruleRate, FallbackReason: "insufficient_global_samples"}
	}
	stats := allocationLotIntervalStats(samples)
	keys := allocationLotIntervalInputKeys(input)
	var selected allocationLotIntervalStatsBucket
	for _, key := range keys {
		if bucket, ok := stats[key]; ok && bucket.Count >= allocationLotIntervalMinBucketCount(key) {
			selected = bucket
			break
		}
	}
	if selected.Count == 0 {
		selected = stats["global"]
	}
	if selected.Count < 30 || len(selected.Residuals) == 0 {
		return allocationLotIntervalEstimate{Rate: ruleRate, BucketKey: selected.Key, Neighbors: selected.Count, FallbackReason: "insufficient_bucket_samples"}
	}
	sort.Float64s(selected.Residuals)
	structural := allocationLotIntervalStructuralLotsInput(input)
	if structural <= 0 {
		return allocationLotIntervalEstimate{Rate: ruleRate, BucketKey: selected.Key, Neighbors: selected.Count, FallbackReason: "invalid_structural_lots"}
	}
	shrink := float64(selected.Count) / float64(selected.Count+24)
	if allocationLotIntervalHighTierInput(input) {
		shrink = math.Min(0.92, float64(selected.Count)/float64(selected.Count+14))
	}
	medianResidual := allocationQuantile(selected.Residuals, 0.50) * shrink
	p05Residual := allocationQuantile(selected.Residuals, 0.05) * shrink
	p95Residual := allocationQuantile(selected.Residuals, 0.95) * shrink
	scale := 1.0
	if allocationLotIntervalHighTierInput(input) {
		scale = 0.92
	}
	capLots := float64(input.AppliedLots)
	lotsP05 := quant.ClipFloat64(structural*math.Exp(p05Residual)*scale, 0, capLots)
	lotsP50 := quant.ClipFloat64(structural*math.Exp(medianResidual)*scale, 0, capLots)
	lotsP95 := quant.ClipFloat64(structural*math.Exp(p95Residual)*scale, 0, capLots)
	rate := quant.ClipFloat64(lotsP50/float64(input.AppliedLots), allocationRateFloor, 1)
	return allocationLotIntervalEstimate{
		Rate: rate, LotsP05: lotsP05, LotsP50: lotsP50, LotsP95: lotsP95, Enabled: true,
		BucketKey: selected.Key, Neighbors: selected.Count, Shrink: shrink, MedianResidual: medianResidual,
	}
}

type allocationLotIntervalStatsBucket struct {
	Key       string
	Count     int
	Residuals []float64
}

func allocationLotIntervalStats(samples []AllocationCalibrationSample) map[string]allocationLotIntervalStatsBucket {
	stats := map[string]allocationLotIntervalStatsBucket{}
	for _, sample := range samples {
		actualLots := allocationLotIntervalActualLots(sample)
		structural := allocationLotIntervalStructuralLotsSample(sample)
		if actualLots <= 0 || structural <= 0 || math.IsNaN(structural) || math.IsInf(structural, 0) {
			continue
		}
		residual := math.Log(quant.ClipFloat64(actualLots/structural, 0.03, 30))
		for _, key := range allocationLotIntervalSampleKeys(sample) {
			bucket := stats[key]
			bucket.Key = key
			bucket.Count++
			bucket.Residuals = append(bucket.Residuals, residual)
			stats[key] = bucket
		}
	}
	return stats
}

func allocationLotIntervalInputKeys(input AllocationInput) []string {
	demand := allocationLotIntervalDemandBucket(calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple))
	amount := allocationLotIntervalAmountBucket(input.AppliedAmountHKD)
	pool := allocationApplicationGroup(input.AppliedAmountHKD)
	keys := []string{strings.Join([]string{demand, amount, pool}, ":"), strings.Join([]string{demand, amount}, ":"), amount, "global"}
	return keys
}

func allocationLotIntervalSampleKeys(sample AllocationCalibrationSample) []string {
	demand := allocationLotIntervalDemandBucket(calibrationDemandMultiple(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple))
	amount := allocationLotIntervalAmountBucket(sample.AppliedAmountHKD)
	pool := strings.TrimSpace(sample.AllocationPool)
	if pool == "" {
		pool = allocationApplicationGroup(sample.AppliedAmountHKD)
	}
	bpos := strings.ReplaceAll(strings.ToLower(strings.TrimSpace(sample.BPosition)), " ", "_")
	keys := []string{}
	if bpos != "" {
		keys = append(keys, strings.Join([]string{demand, amount, strings.ToUpper(pool), bpos}, ":"))
	}
	keys = append(keys, strings.Join([]string{demand, amount, strings.ToUpper(pool)}, ":"), strings.Join([]string{demand, amount}, ":"), amount, "global")
	return keys
}

func allocationLotIntervalMinBucketCount(key string) int {
	parts := strings.Count(key, ":")
	switch {
	case parts >= 3:
		return 8
	case parts == 2:
		return 12
	case parts == 1:
		return 18
	default:
		return 30
	}
}

func allocationLotIntervalActualLots(sample AllocationCalibrationSample) float64 {
	if sample.ActualAllocatedLots > 0 {
		return sample.ActualAllocatedLots
	}
	return sample.ActualAllocationRate * float64(sample.AppliedLots)
}

func allocationLotIntervalStructuralLotsInput(input AllocationInput) float64 {
	demand := calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
	if demand <= 0 {
		demand = 1
	}
	base := float64(input.AppliedLots) / demand
	if allocationLotIntervalHighTierInput(input) {
		base *= 1.08
	}
	if input.PublicSubscriptionMultiple >= 1000 && allocationLotIntervalHighTierInput(input) {
		base *= 1.12
	}
	return quant.ClipFloat64(base, 0.0001, float64(input.AppliedLots))
}

func allocationLotIntervalStructuralLotsSample(sample AllocationCalibrationSample) float64 {
	demand := calibrationDemandMultiple(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple)
	if demand <= 0 {
		demand = 1
	}
	publicShares := sample.FinalPublicOfferShares
	if publicShares <= 0 {
		publicShares = sample.PoolPublicOfferShares
	}
	if publicShares <= 0 {
		publicShares = sample.InitialPublicOfferShares * math.Max(1, sample.ClawbackRatio)
	}
	poolShares := sample.PoolPublicOfferShares
	if poolShares <= 0 {
		poolShares = publicShares
	}
	poolRatio := quant.ClipFloat64(safeDivide(poolShares, publicShares), 0.10, 1.0)
	base := float64(sample.AppliedLots) * poolRatio / demand
	if allocationLotIntervalHighTierSample(sample) {
		base *= 1.08
	}
	if sample.PublicSubscriptionMultiple >= 1000 && allocationLotIntervalHighTierSample(sample) {
		base *= 1.12
	}
	return quant.ClipFloat64(base, 0.0001, float64(sample.AppliedLots))
}

func allocationLotIntervalHighTierInput(input AllocationInput) bool {
	if input.AppliedLots <= 0 {
		return false
	}
	aTail := allocationLotIntervalATailLots(input.ApplicationLotTiers, input.ApplicationLotTiersSource, input.OfferPriceHKD, input.LotSize)
	if aTail > 0 {
		return input.AppliedLots >= aTail
	}
	return input.AppliedAmountHKD >= 4_000_000
}

func allocationLotIntervalHighTierSample(sample AllocationCalibrationSample) bool {
	return strings.TrimSpace(sample.BPosition) != "" || strings.EqualFold(sample.AllocationPool, allocationApplicationGroupB) || sample.AppliedAmountHKD >= 4_000_000
}

func allocationLotIntervalATailLots(applicationLotTiers []int, applicationLotTiersSource string, offerPriceHKD float64, lotSize int) int {
	if offerPriceHKD <= 0 || lotSize <= 0 {
		return 0
	}
	lotAmount := offerPriceHKD * float64(lotSize)
	best := 0
	for _, lots := range NormalizeApplicationLotTiersWithSource(applicationLotTiers, applicationLotTiersSource) {
		if lots <= 0 {
			continue
		}
		if float64(lots)*lotAmount <= allocationGroupThresholdHKD {
			best = lots
		}
	}
	return best
}

func allocationLotIntervalDemandBucket(multiple float64) string {
	switch {
	case multiple >= allocationDemandExtremeThreshold:
		return AllocationDemandExtreme
	case multiple >= allocationDemandHighThreshold:
		return AllocationDemandHigh
	case multiple >= allocationDemandMidThreshold:
		return AllocationDemandMid
	default:
		return AllocationDemandLow
	}
}

func allocationLotIntervalAmountBucket(amount float64) string {
	switch {
	case amount > allocationGroupThresholdHKD:
		return AllocationAmountLarge
	case amount > 500_000:
		return AllocationAmountMedium
	default:
		return AllocationAmountSmall
	}
}

func estimateAllocationBCurveExpert(input AllocationInput, ruleRate float64) allocationBCurveExpertEstimate {
	targetBucket := AllocationCalibrationBucketForInput(input)
	if !allocationBCurveExpertEligible(targetBucket) {
		return allocationBCurveExpertEstimate{Rate: ruleRate, FallbackReason: "b_curve_ineligible_bucket"}
	}
	samples := input.CalibrationSamples
	if input.CalibrationProvider != nil {
		samples = input.CalibrationProvider.SamplesBefore(input.ListingDate)
	}
	samples = allocationFilterSamplesForInput(input, samples)
	targetRegime := allocationRegime(input.ListingDate, input.Mechanism, input.IsSpecialist18C)

	var weightedLogUpliftSum float64
	var weightSum float64
	var neighbors int
	for _, sample := range samples {
		actual, ok := sampleAllocationRate(sample)
		if !ok || !allocationBCurveComparableSample(targetBucket, sample) {
			continue
		}
		sampleInput := residualSurfaceSampleInput(input, sample)
		sampleGroup := normalizedAllocationPool(sample.AllocationPool, sample.AppliedAmountHKD)
		sampleRuleRate := allocationRuleRate(sampleInput, sampleGroup, samplePublicFinalPctWithFallback(sample, input))
		if sampleRuleRate <= 0 {
			continue
		}
		weight := allocationBCurveSampleWeight(input, targetBucket, targetRegime, sample)
		if weight <= 0 {
			continue
		}
		weightedLogUpliftSum += math.Log(clipAllocationEvaluationRate(actual)/clipAllocationEvaluationRate(sampleRuleRate)) * weight
		weightSum += weight
		neighbors++
	}
	if neighbors < allocationBCurveExpertMinNeighbors || weightSum <= 0 {
		return allocationBCurveExpertEstimate{
			Rate:            ruleRate,
			Neighbors:       neighbors,
			EffectiveWeight: weightSum,
			FallbackReason:  "b_curve_insufficient_neighbors",
		}
	}

	avgLogUplift := weightedLogUpliftSum / weightSum
	shrink := math.Min(1, weightSum/allocationBCurveExpertTargetNeighbors)
	shrunk := avgLogUplift * shrink
	clipped := math.Max(-allocationBCurveExpertClip, math.Min(allocationBCurveExpertClip, shrunk))
	return allocationBCurveExpertEstimate{
		Rate:            clipAllocationEvaluationRate(ruleRate * math.Exp(clipped)),
		Enabled:         true,
		Neighbors:       neighbors,
		EffectiveWeight: weightSum,
		Shrink:          shrink,
		AvgLogUplift:    avgLogUplift,
		Clipped:         clipped != shrunk,
	}
}

func allocationBCurveExpertEligible(bucket AllocationCalibrationBucket) bool {
	if bucket.AllocationPool != allocationApplicationGroupB || bucket.ApplicationBucket != AllocationAmountLarge {
		return false
	}
	return bucket.DemandBucket == AllocationDemandLow || bucket.DemandBucket == AllocationDemandMid
}

func allocationBCurveComparableSample(targetBucket AllocationCalibrationBucket, sample AllocationCalibrationSample) bool {
	if !isLadderHistorySample(sample) || normalizedAllocationPool(sample.AllocationPool, sample.AppliedAmountHKD) != allocationApplicationGroupB {
		return false
	}
	sampleBucket := AllocationCalibrationBucketForPoolPositionWithThresholds(
		calibrationDemandMultiple(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple),
		sample.AppliedAmountHKD,
		sample.AllocationPool,
		sample.BPosition,
		AllocationDemandBucketThresholds{},
	)
	if sampleBucket.ApplicationBucket != AllocationAmountLarge || sampleBucket.AllocationPool != allocationApplicationGroupB {
		return false
	}
	if sampleBucket.DemandBucket != AllocationDemandLow && sampleBucket.DemandBucket != AllocationDemandMid {
		return false
	}
	return targetBucket.DemandBucket == sampleBucket.DemandBucket || targetBucket.BPosition == sampleBucket.BPosition
}

func allocationBCurveSampleWeight(input AllocationInput, targetBucket AllocationCalibrationBucket, targetRegime string, sample AllocationCalibrationSample) float64 {
	weight := 1.0
	sampleBucket := AllocationCalibrationBucketForPoolPositionWithThresholds(
		calibrationDemandMultiple(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple),
		sample.AppliedAmountHKD,
		sample.AllocationPool,
		sample.BPosition,
		AllocationDemandBucketThresholds{},
	)
	if sampleBucket.DemandBucket == targetBucket.DemandBucket {
		weight *= 1.0
	} else {
		weight *= 0.55
	}
	if sampleBucket.BPosition == targetBucket.BPosition {
		weight *= 1.0
	} else {
		weight *= 0.35
	}
	inputDemand := calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
	sampleDemand := calibrationDemandMultiple(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple)
	if inputDemand > 0 && sampleDemand > 0 {
		weight *= 1 / (1 + 1.2*math.Abs(math.Log(sampleDemand/inputDemand)))
	}
	if input.AppliedAmountHKD > 0 && sample.AppliedAmountHKD > 0 {
		weight *= 1 / (1 + 1.2*math.Abs(math.Log(sample.AppliedAmountHKD/input.AppliedAmountHKD)))
	}
	inputFinalPct := allocationPublicFinalPct(input, targetRegime)
	sampleFinalPct := samplePublicFinalPctWithFallback(sample, input)
	if inputFinalPct > 0 && sampleFinalPct > 0 {
		weight *= 1 / (1 + 0.8*math.Abs(math.Log(sampleFinalPct/inputFinalPct)))
	}
	sampleRegime := allocationRegime(sample.ListingDate, "", false)
	if targetRegime != "" && sampleRegime != targetRegime {
		weight *= 0.70
	}
	if !input.ListingDate.IsZero() && !sample.ListingDate.IsZero() {
		monthsGap := input.ListingDate.Sub(sample.ListingDate).Hours() / 24 / 30.4375
		if monthsGap > 0 {
			weight *= 1 / (1 + monthsGap/9)
		}
	}
	return weight
}

func allocationExposureRouterV3Reason(input AllocationInput) (string, bool) {
	regime := allocationRegime(input.ListingDate, input.Mechanism, input.IsSpecialist18C)
	if regime == allocationRegimeOldPN18 {
		return "old_pn18_v3_expert", true
	}
	switch AllocationCalibrationBucketForInput(input).Key {
	case
		"extreme_demand:large_application:B:b_head",
		"extreme_demand:large_application:B:b_mid",
		"extreme_demand:large_application:B:b_top",
		"extreme_demand:medium_application:A",
		"mid_demand:medium_application:A":
		return "money_aware_bucket_v3_expert", true
	default:
		return "", false
	}
}

func calibrateAllocationRateWeightedHistoryModel(input AllocationInput, ruleRate float64, model string) AllocationCalibrationResult {
	bucket := AllocationCalibrationBucketForInput(input)
	samples := input.CalibrationSamples
	if input.CalibrationProvider != nil {
		samples = input.CalibrationProvider.SamplesBefore(input.ListingDate)
	}
	samples = allocationFilterSamplesForInput(input, samples)

	var ladderWeightedSum float64
	var ladderWeightSum float64
	var ladderCount int
	var oneLotSum float64
	var oneLotCount int
	for _, sample := range samples {
		if !sampleMatchesAllocationBucketWithThresholds(sample, bucket, input.DemandBucketThresholds) {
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
		if !isOneLotAnchorSample(sample) || input.AppliedLots > 1 || bucket.ApplicationBucket != AllocationAmountSmall {
			continue
		}
		oneLotSum += rate
		oneLotCount++
	}
	count := ladderCount
	empiricalRate := 0.0
	source := AllocationSourceCalibratedLadder
	sourceReason := "weighted_ladder_history"
	if count > 0 && ladderWeightSum > 0 {
		empiricalRate = ladderWeightedSum / ladderWeightSum
	} else if count == 0 && oneLotCount > 0 {
		count = oneLotCount
		empiricalRate = oneLotSum / float64(oneLotCount)
		source = AllocationSourceCalibratedOneLotAnchor
		sourceReason = "one_lot_anchor"
	}
	if count == 0 {
		return AllocationCalibrationResult{
			BucketKey:      bucket.Key,
			RuleRate:       ruleRate,
			FinalRate:      ruleRate,
			Confidence:     "low",
			Source:         AllocationSourceRuleFallback,
			Reason:         fmt.Sprintf("source=weighted_history selector_policy_version=%s actual_selected_model=rule_only bucket=%s sample_count=0 rule_rate=%.6f final_rate=%.6f", AllocationSelectorPolicyVersion, bucket.Key, ruleRate, ruleRate),
			SelectedModel:  AllocationEvaluationModelRuleOnly,
			SelectorReason: "insufficient_bucket_samples",
		}
	}
	weight := allocationShrinkageWeightForModel(model, count)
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
		Reason: fmt.Sprintf("source=%s selector_policy_version=%s actual_selected_model=%s bucket=%s sample_count=%d rule_rate=%.6f empirical_rate=%.6f shrinkage_weight=%.2f final_rate=%.6f",
			sourceReason, AllocationSelectorPolicyVersion, allocationActualSelectedModelLabel(model), bucket.Key, count, ruleRate, empiricalRate, weight, finalRate),
		SelectedModel: model,
	}
}

func allocationActualSelectedModelLabel(model string) string {
	switch model {
	case AllocationEvaluationModelBucketEmpirical:
		return "empirical"
	case AllocationEvaluationModelWeightedHistory:
		return "history"
	case AllocationEvaluationModelWeightedV2:
		return "v2"
	case AllocationEvaluationModelWeightedV3:
		return "v3"
	case AllocationEvaluationModelRuleOnly:
		return "rule_only"
	default:
		if strings.TrimSpace(model) == "" {
			return "rule_only"
		}
		return model
	}
}

func allocationShrinkageWeightForBucket(bucketKey string, sampleCount int) float64 {
	if allocationConservativeShrinkageBucket(bucketKey) {
		return allocationShrinkageWeightV3(sampleCount)
	}
	return allocationShrinkageWeight(sampleCount)
}

type allocationBucketModelSelection struct {
	Model          string
	Reason         string
	SampleCount    int
	ProfitErrorHKD float64
	ClippedMAPE    float64
	MAE            float64
}

func selectAllocationBucketModel(input AllocationInput, bucket AllocationCalibrationBucket, samples []AllocationCalibrationSample, source string) allocationBucketModelSelection {
	if input.DisableBucketSelector || source != AllocationSourceCalibratedLadder {
		model := AllocationEvaluationModelWeightedHistory
		return allocationBucketModelSelection{Model: model, Reason: "selector_disabled", SampleCount: len(samples)}
	}
	matching := make([]AllocationCalibrationSample, 0)
	for _, sample := range samples {
		if sampleMatchesAllocationBucketWithThresholds(sample, bucket, input.DemandBucketThresholds) && isLadderHistorySample(sample) {
			if _, ok := sampleAllocationRate(sample); ok {
				matching = append(matching, sample)
			}
		}
	}
	if len(matching) < 30 {
		return allocationBucketModelSelection{
			Model:       AllocationEvaluationModelRuleOnly,
			Reason:      "insufficient_bucket_samples",
			SampleCount: len(matching),
		}
	}
	candidates := []string{
		AllocationEvaluationModelRuleOnly,
		AllocationEvaluationModelBucketEmpirical,
		AllocationEvaluationModelWeightedHistory,
		AllocationEvaluationModelWeightedV2,
		AllocationEvaluationModelWeightedV3,
	}
	best := allocationBucketModelSelection{}
	for _, model := range candidates {
		metrics := evaluateBucketSelectorCandidate(model, matching, input, bucket, samples)
		if metrics.SampleCount == 0 {
			continue
		}
		if best.Model == "" || allocationSelectorBetter(metrics, best) {
			best = metrics
		}
	}
	rule := evaluateBucketSelectorCandidate(AllocationEvaluationModelRuleOnly, matching, input, bucket, samples)
	if best.Model == "" {
		return allocationBucketModelSelection{Model: AllocationEvaluationModelRuleOnly, Reason: "selector_no_candidate", SampleCount: len(matching)}
	}
	if best.Model == AllocationEvaluationModelRuleOnly {
		best.Reason = "rule_only_best"
		return best
	}
	if best.Model != AllocationEvaluationModelRuleOnly && rule.ProfitErrorHKD > 0 {
		improvement := (rule.ProfitErrorHKD - best.ProfitErrorHKD) / rule.ProfitErrorHKD
		mapeImprovement := 0.0
		if rule.ClippedMAPE > 0 {
			mapeImprovement = (rule.ClippedMAPE - best.ClippedMAPE) / rule.ClippedMAPE
		}
		maeImprovement := 0.0
		if rule.MAE > 0 {
			maeImprovement = (rule.MAE - best.MAE) / rule.MAE
		}
		if improvement < 0.50 || mapeImprovement < 0.20 || maeImprovement < 0.10 {
			rule.Reason = fmt.Sprintf("insufficient_improvement candidate=%s improvement=%.4f", best.Model, improvement)
			return rule
		}
	}
	best.Reason = "bucket_selector_train_window"
	return best
}

func evaluateBucketSelectorCandidate(model string, matching []AllocationCalibrationSample, input AllocationInput, bucket AllocationCalibrationBucket, allSamples []AllocationCalibrationSample) allocationBucketModelSelection {
	var count int
	var profitErr, mape, mae float64
	var empiricalSum float64
	var empiricalCount int
	for _, sample := range matching {
		rate, ok := sampleAllocationRate(sample)
		if !ok {
			continue
		}
		empiricalSum += rate
		empiricalCount++
	}
	empiricalRate := 0.0
	if empiricalCount > 0 {
		empiricalRate = empiricalSum / float64(empiricalCount)
	}
	for _, sample := range matching {
		actual, ok := sampleAllocationRate(sample)
		if !ok {
			continue
		}
		ruleInput := input
		ruleInput.StockCode = sample.StockCode
		ruleInput.AppliedLots = sample.AppliedLots
		ruleInput.AppliedAmountHKD = sample.AppliedAmountHKD
		ruleInput.PublicSubscriptionMultiple = sample.PublicSubscriptionMultiple
		ruleInput.MarginSubscriptionMultiple = sample.MarginSubscriptionMultiple
		ruleInput.PublicOfferRatio = sample.PublicOfferRatio
		ruleInput.ClawbackRatio = sample.ClawbackRatio
		ruleInput.ListingDate = sample.ListingDate
		ruleInput.DemandBucketThresholds = input.DemandBucketThresholds
		ruleRate := allocationRuleRate(ruleInput, normalizedAllocationPool(sample.AllocationPool, sample.AppliedAmountHKD), samplePublicFinalPctWithFallback(sample, input))
		predicted := ruleRate
		switch model {
		case AllocationEvaluationModelBucketEmpirical:
			predicted = empiricalRate
		case AllocationEvaluationModelWeightedHistory, AllocationEvaluationModelWeightedV2, AllocationEvaluationModelWeightedV3:
			shrink := allocationShrinkageWeightForModel(model, empiricalCount)
			predicted = empiricalRate*shrink + ruleRate*(1-shrink)
		}
		predicted = quant.ClipFloat64(predicted, allocationRateFloor, 1)
		err := math.Abs(predicted - actual)
		amount := sample.AppliedAmountHKD
		if amount <= 0 {
			amount = applicationAmountForLots(sample.AppliedLots, input.OfferPriceHKD, input.LotSize)
		}
		profitErr += err * amount
		mape += clippedAllocationMAPE(predicted, actual)
		mae += err
		count++
	}
	if count == 0 {
		return allocationBucketModelSelection{Model: model}
	}
	denom := float64(count)
	return allocationBucketModelSelection{
		Model:          model,
		SampleCount:    count,
		ProfitErrorHKD: profitErr / denom,
		ClippedMAPE:    mape / denom,
		MAE:            mae / denom,
	}
}

func predictAllocationRateForSelectorModel(model string, ruleRate float64, target AllocationCalibrationSample, bucket AllocationCalibrationBucket, allSamples []AllocationCalibrationSample, thresholds AllocationDemandBucketThresholds) float64 {
	if model == AllocationEvaluationModelRuleOnly {
		return quant.ClipFloat64(ruleRate, allocationRateFloor, 1)
	}
	var sum, weightSum float64
	var count int
	for _, sample := range allSamples {
		if !sample.ListingDate.IsZero() && !target.ListingDate.IsZero() && !sample.ListingDate.Before(target.ListingDate) {
			continue
		}
		if strings.EqualFold(strings.TrimSpace(sample.StockCode), strings.TrimSpace(target.StockCode)) {
			continue
		}
		if !sampleMatchesAllocationBucketWithThresholds(sample, bucket, thresholds) || !isLadderHistorySample(sample) {
			continue
		}
		rate, ok := sampleAllocationRate(sample)
		if !ok {
			continue
		}
		count++
		if model == AllocationEvaluationModelBucketEmpirical {
			sum += rate
			weightSum += 1
			continue
		}
		selectorInput := AllocationInput{
			StockCode:                  target.StockCode,
			AppliedLots:                target.AppliedLots,
			AppliedAmountHKD:           target.AppliedAmountHKD,
			PublicSubscriptionMultiple: target.PublicSubscriptionMultiple,
			MarginSubscriptionMultiple: target.MarginSubscriptionMultiple,
		}
		weight := allocationCalibrationSampleWeight(selectorInput, sample)
		sum += rate * weight
		weightSum += weight
	}
	if count == 0 || weightSum <= 0 {
		return quant.ClipFloat64(ruleRate, allocationRateFloor, 1)
	}
	empirical := sum / weightSum
	shrink := allocationShrinkageWeightForModel(model, count)
	return quant.ClipFloat64(empirical*shrink+ruleRate*(1-shrink), allocationRateFloor, 1)
}

func samplePublicFinalPctWithFallback(sample AllocationCalibrationSample, input AllocationInput) float64 {
	if pct := samplePublicFinalPct(sample); pct > 0 {
		return pct
	}
	return allocationPublicFinalPctWithSource(input, allocationRegime(input.ListingDate, input.Mechanism, input.IsSpecialist18C)).Value
}

func allocationSelectorBetter(candidate, current allocationBucketModelSelection) bool {
	if candidate.ProfitErrorHKD != current.ProfitErrorHKD {
		return candidate.ProfitErrorHKD < current.ProfitErrorHKD
	}
	if candidate.ClippedMAPE != current.ClippedMAPE {
		return candidate.ClippedMAPE < current.ClippedMAPE
	}
	return candidate.MAE < current.MAE
}

func allocationShrinkageWeightForModel(model string, sampleCount int) float64 {
	switch model {
	case AllocationEvaluationModelWeightedV2:
		return allocationShrinkageWeightV2(sampleCount)
	case AllocationEvaluationModelWeightedV3:
		return allocationShrinkageWeightV3(sampleCount)
	default:
		return allocationShrinkageWeightForBucket("", sampleCount)
	}
}

func allocationRuleOnlyBucketOverride(bucketKey string) bool {
	switch bucketKey {
	case
		"mid_demand:large_application:B:b_mid",
		"mid_demand:large_application:B:b_top",
		"low_demand:large_application:B:b_top",
		"low_demand:large_application:A",
		"low_demand:large_application:B:b_mid",
		"high_demand:large_application:B:b_top",
		"high_demand:large_application:B:b_mid",
		"high_demand:small_application:A",
		"low_demand:large_application:B:b_head",
		"low_demand:medium_application:A",
		"mid_demand:large_application:B:b_head",
		"mid_demand:small_application:A",
		"extreme_demand:small_application:A",
		"high_demand:large_application:A":
		return true
	default:
		return false
	}
}

func allocationConservativeShrinkageBucket(bucketKey string) bool {
	switch bucketKey {
	case
		"mid_demand:medium_application:A",
		"extreme_demand:large_application:B:b_mid",
		"low_demand:small_application:A",
		"extreme_demand:large_application:B:b_head",
		"extreme_demand:large_application:A",
		"extreme_demand:large_application:B:b_top",
		"high_demand:large_application:B:b_head",
		"extreme_demand:medium_application:A",
		"mid_demand:large_application:A",
		"high_demand:medium_application:A":
		return true
	default:
		return false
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
	return sampleMatchesAllocationBucketWithThresholds(sample, bucket, AllocationDemandBucketThresholds{})
}

func sampleMatchesAllocationBucketWithThresholds(sample AllocationCalibrationSample, bucket AllocationCalibrationBucket, thresholds AllocationDemandBucketThresholds) bool {
	publicMultiple := calibrationDemandMultiple(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple)
	sampleBucket := AllocationCalibrationBucketForPoolPositionWithThresholds(publicMultiple, sample.AppliedAmountHKD, sample.AllocationPool, sample.BPosition, thresholds)
	return sampleBucket.Key == bucket.Key
}

func AllocationCalibrationBucketForInput(input AllocationInput) AllocationCalibrationBucket {
	return AllocationCalibrationBucketForPoolPositionWithThresholds(
		calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple),
		input.AppliedAmountHKD,
		allocationApplicationGroup(input.AppliedAmountHKD),
		allocationInputBPosition(input),
		input.DemandBucketThresholds,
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
