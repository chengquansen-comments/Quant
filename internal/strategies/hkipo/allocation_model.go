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
	allocationRateFloor           = 0.000001
	topHeadPctOfInitialHKOffer    = 0.50
)

var allocationMechanismCutoverDate = time.Date(2025, 8, 4, 0, 0, 0, 0, time.UTC)

type AllocationInput struct {
	StockCode                  string                           `json:"stock_code"`
	OfferPriceHKD              float64                          `json:"offer_price_hkd"`
	OfferSizeHKD               float64                          `json:"offer_size_hkd,omitempty"`
	LotSize                    int                              `json:"lot_size"`
	AppliedLots                int                              `json:"applied_lots"`
	AppliedAmountHKD           float64                          `json:"applied_amount_hkd"`
	ApplicationLotTiers        []int                            `json:"-"`
	ApplicationLotTiersSource  string                           `json:"-"`
	PublicSubscriptionMultiple float64                          `json:"public_subscription_multiple"`
	MarginSubscriptionMultiple float64                          `json:"margin_subscription_multiple"`
	PublicOfferRatio           float64                          `json:"public_offer_ratio"`
	ClawbackRatio              float64                          `json:"clawback_ratio"`
	PoolPublicOfferShares      float64                          `json:"pool_public_offer_shares,omitempty"`
	OneLotSuccessRate          float64                          `json:"one_lot_success_rate"`
	HasRealLadder              bool                             `json:"has_real_ladder"`
	ListingDate                time.Time                        `json:"listing_date,omitempty"`
	Mechanism                  string                           `json:"mechanism,omitempty"`
	IsSpecialist18C            bool                             `json:"is_specialist_18c,omitempty"`
	CalibrationSamples         []AllocationCalibrationSample    `json:"-"`
	CalibrationProvider        AllocationCalibrationProvider    `json:"-"`
	ManualAllocationRate       float64                          `json:"manual_allocation_rate,omitempty"`
	BaseAllocationRate         float64                          `json:"-"`
	OneLotAnchoredRate         float64                          `json:"-"`
	DisableBucketRuleOverrides bool                             `json:"-"`
	DisableBucketSelector      bool                             `json:"-"`
	DemandBucketThresholds     AllocationDemandBucketThresholds `json:"-"`
	ProductionModel            string                           `json:"-"`
	PrimaryMetric              string                           `json:"-"`
	SameBatchStatsAvailable    bool                             `json:"-"`
	SameBatchSize              int                              `json:"-"`
	SameBatchHeatRankPct       float64                          `json:"-"`
	SameBatchCapitalRankPct    float64                          `json:"-"`
	SameBatchPoolPressure      float64                          `json:"-"`
}

type AllocationResult struct {
	ExpectedAllocationRate            float64                   `json:"expected_allocation_rate"`
	ExpectedAllocatedAmountHKD        float64                   `json:"expected_allocated_amount_hkd"`
	ExpectedAllocatedLots             float64                   `json:"expected_allocated_lots"`
	OneLotSuccessRate                 float64                   `json:"one_lot_success_rate,omitempty"`
	GuaranteedOneLotLots              int                       `json:"guaranteed_one_lot_lots,omitempty"`
	GuaranteedOneLotAmountHKD         float64                   `json:"guaranteed_one_lot_amount_hkd,omitempty"`
	GuaranteedOneLotSource            string                    `json:"guaranteed_one_lot_source,omitempty"`
	GuaranteedOneLotReason            string                    `json:"guaranteed_one_lot_reason,omitempty"`
	LotsToGuaranteedOneLot            int                       `json:"lots_to_guaranteed_one_lot,omitempty"`
	BaseAllocationRate                float64                   `json:"base_allocation_rate"`
	OneLotAnchoredRate                float64                   `json:"one_lot_anchored_rate"`
	FinalAllocationRate               float64                   `json:"final_allocation_rate"`
	AllocationSource                  string                    `json:"allocation_source"`
	AllocationConfidence              string                    `json:"allocation_confidence"`
	AllocationReason                  string                    `json:"allocation_reason"`
	CalibratedAllocationRate          float64                   `json:"calibrated_allocation_rate,omitempty"`
	CalibrationBucket                 string                    `json:"calibration_bucket,omitempty"`
	CalibrationSampleCount            int                       `json:"calibration_sample_count,omitempty"`
	CalibrationShrinkageWeight        float64                   `json:"calibration_shrinkage_weight,omitempty"`
	EmpiricalAllocationRate           float64                   `json:"empirical_allocation_rate,omitempty"`
	RuleAllocationRate                float64                   `json:"rule_allocation_rate,omitempty"`
	AllocationGroup                   string                    `json:"allocation_group,omitempty"`
	AllocationRegime                  string                    `json:"allocation_regime,omitempty"`
	PublicFinalPct                    float64                   `json:"public_final_pct,omitempty"`
	EffectiveBHeadLots                int                       `json:"effective_b_head_lots,omitempty"`
	EffectiveBHeadAmountHKD           float64                   `json:"effective_b_head_amount_hkd,omitempty"`
	BPositionRatio                    float64                   `json:"b_position_ratio,omitempty"`
	BLogPosition                      float64                   `json:"b_log_position,omitempty"`
	BRankPct                          float64                   `json:"b_rank_pct,omitempty"`
	BAmountLog                        float64                   `json:"b_amount_log,omitempty"`
	PublicFinalPctSource              string                    `json:"public_final_pct_source,omitempty"`
	DemandBucket                      string                    `json:"demand_bucket,omitempty"`
	DemandBucketSource                string                    `json:"demand_bucket_source,omitempty"`
	DemandBucketP25                   float64                   `json:"demand_bucket_p25,omitempty"`
	DemandBucketP60                   float64                   `json:"demand_bucket_p60,omitempty"`
	DemandBucketP85                   float64                   `json:"demand_bucket_p85,omitempty"`
	BucketSelectedModel               string                    `json:"bucket_selected_model,omitempty"`
	BucketSelectorReason              string                    `json:"bucket_selector_reason,omitempty"`
	BucketSelectorSampleCount         int                       `json:"bucket_selector_sample_count,omitempty"`
	BucketSelectorTrainProfitErrorHKD float64                   `json:"bucket_selector_train_profit_error_hkd,omitempty"`
	BucketSelectorTrainClippedMAPE    float64                   `json:"bucket_selector_train_clipped_mape,omitempty"`
	BucketSelectorTrainMAE            float64                   `json:"bucket_selector_train_mae,omitempty"`
	TopHeadLotsCap                    int                       `json:"top_head_lots_cap,omitempty"`
	TopHeadAmountHKD                  float64                   `json:"top_head_amount_hkd,omitempty"`
	AllocationLadderStructure         AllocationLadderStructure `json:"allocation_ladder_structure,omitempty"`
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

	estimate := estimateAllocationRateComponents(input)
	finalRate := estimate.FinalRate
	expectedAllocatedAmount := input.AppliedAmountHKD * finalRate
	oneLotSuccessRate := 0.0
	if input.OneLotSuccessRate > 0 {
		oneLotSuccessRate = quant.ClipFloat64(input.OneLotSuccessRate, allocationRateFloor, 1)
	}
	guarantee := guaranteedOneLotEstimate(input)
	return AllocationResult{
		ExpectedAllocationRate:            finalRate,
		ExpectedAllocatedAmountHKD:        expectedAllocatedAmount,
		ExpectedAllocatedLots:             expectedAllocatedAmount / lotAmount,
		OneLotSuccessRate:                 oneLotSuccessRate,
		GuaranteedOneLotLots:              guarantee.Lots,
		GuaranteedOneLotAmountHKD:         guarantee.AmountHKD,
		GuaranteedOneLotSource:            guarantee.Source,
		GuaranteedOneLotReason:            guarantee.Reason,
		LotsToGuaranteedOneLot:            lotsToGuaranteedOneLot(input.AppliedLots, guarantee.Lots),
		BaseAllocationRate:                estimate.BaseRate,
		OneLotAnchoredRate:                estimate.OneLotAnchoredRate,
		FinalAllocationRate:               finalRate,
		AllocationSource:                  estimate.Calibration.Source,
		AllocationConfidence:              estimate.Calibration.Confidence,
		AllocationReason:                  allocationReason(estimate, input, guarantee),
		CalibratedAllocationRate:          estimate.Calibration.CalibratedAllocationRate,
		CalibrationBucket:                 estimate.Calibration.BucketKey,
		CalibrationSampleCount:            estimate.Calibration.SampleCount,
		CalibrationShrinkageWeight:        estimate.Calibration.ShrinkageWeight,
		EmpiricalAllocationRate:           estimate.Calibration.EmpiricalRate,
		RuleAllocationRate:                estimate.Calibration.RuleRate,
		AllocationGroup:                   estimate.Group,
		AllocationRegime:                  estimate.Regime,
		PublicFinalPct:                    estimate.PublicFinalPct,
		EffectiveBHeadLots:                estimate.LadderStructure.EffectiveBHeadLots,
		EffectiveBHeadAmountHKD:           estimate.LadderStructure.EffectiveBHeadAmountHKD,
		BPositionRatio:                    estimate.LadderStructure.BPositionRatio,
		BLogPosition:                      estimate.LadderStructure.BLogPosition,
		BRankPct:                          estimate.LadderStructure.BRankPct,
		BAmountLog:                        estimate.LadderStructure.BAmountLog,
		PublicFinalPctSource:              estimate.PublicFinalPctSource,
		DemandBucket:                      estimate.DemandBucket,
		DemandBucketSource:                estimate.DemandBucketThresholds.Source,
		DemandBucketP25:                   estimate.DemandBucketThresholds.P25,
		DemandBucketP60:                   estimate.DemandBucketThresholds.P60,
		DemandBucketP85:                   estimate.DemandBucketThresholds.P85,
		BucketSelectedModel:               estimate.Calibration.SelectedModel,
		BucketSelectorReason:              estimate.Calibration.SelectorReason,
		BucketSelectorSampleCount:         estimate.Calibration.SelectorSampleCount,
		BucketSelectorTrainProfitErrorHKD: estimate.Calibration.SelectorTrainProfitErrorHKD,
		BucketSelectorTrainClippedMAPE:    estimate.Calibration.SelectorTrainClippedMAPE,
		BucketSelectorTrainMAE:            estimate.Calibration.SelectorTrainMAE,
		TopHeadLotsCap:                    estimate.LadderStructure.TopHeadLotsCap,
		TopHeadAmountHKD:                  estimate.LadderStructure.TopHeadAmountHKD,
		AllocationLadderStructure:         estimate.LadderStructure,
	}
}

type allocationRateComponents struct {
	Group                  string
	Regime                 string
	PublicFinalPct         float64
	PublicFinalPctSource   string
	LadderStructure        AllocationLadderStructure
	DemandBucket           string
	DemandBucketThresholds AllocationDemandBucketThresholds
	BaseRate               float64
	OneLotAnchoredRate     float64
	FinalRate              float64
	Calibration            AllocationCalibrationResult
}

func estimateAllocationRateComponents(input AllocationInput) allocationRateComponents {
	lotAmount := input.OfferPriceHKD * float64(input.LotSize)
	group := allocationApplicationGroup(input.AppliedAmountHKD)
	regime := allocationRegime(input.ListingDate, input.Mechanism, input.IsSpecialist18C)
	publicFinalPctResult := allocationPublicFinalPctWithSource(input, regime)
	publicFinalPct := publicFinalPctResult.Value
	ladderStructure := allocationLadderStructure(input, group)
	baseRate := allocationRuleRate(input, group, publicFinalPct)
	thresholds := allocationDemandBucketThresholdsForInput(input, regime)
	input.DemandBucketThresholds = thresholds
	demandBucket := AllocationCalibrationBucketForInput(input).DemandBucket

	oneLotAnchoredRate := 0.0
	if input.OneLotSuccessRate > 0 && group == allocationApplicationGroupA && AllocationCalibrationBucketForWithThresholds(calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple), input.AppliedAmountHKD, thresholds).ApplicationBucket == AllocationAmountSmall {
		oneLotAnchoredRate = quant.ClipFloat64(input.OneLotSuccessRate, allocationRateFloor, 1) * lotAmount / input.AppliedAmountHKD
	}

	finalRate := math.Max(baseRate, oneLotAnchoredRate)
	finalRate = quant.ClipFloat64(finalRate, allocationRateFloor, 1)
	input.BaseAllocationRate = baseRate
	input.OneLotAnchoredRate = oneLotAnchoredRate
	calibration := CalibrateAllocationRate(input, finalRate)
	finalRate = calibration.FinalRate
	return allocationRateComponents{
		Group:                  group,
		Regime:                 regime,
		PublicFinalPct:         publicFinalPct,
		PublicFinalPctSource:   publicFinalPctResult.Source,
		LadderStructure:        ladderStructure,
		DemandBucket:           demandBucket,
		DemandBucketThresholds: thresholds,
		BaseRate:               baseRate,
		OneLotAnchoredRate:     oneLotAnchoredRate,
		FinalRate:              finalRate,
		Calibration:            calibration,
	}
}

func allocationInputFromCandidate(candidate CandidateSnapshot, applicationAmountHKD float64) AllocationInput {
	return allocationInputFromCandidateWithConfig(candidate, applicationAmountHKD, ModelConfig{})
}

func allocationInputFromCandidateWithConfig(candidate CandidateSnapshot, applicationAmountHKD float64, config ModelConfig) AllocationInput {
	return AllocationInput{
		StockCode:                  candidate.StockCode,
		OfferPriceHKD:              candidate.OfferPriceHKD,
		OfferSizeHKD:               candidate.OfferSizeHKD,
		LotSize:                    candidate.BoardLotSize,
		AppliedLots:                applicationLots(candidate, applicationAmountHKD),
		AppliedAmountHKD:           applicationAmountHKD,
		ApplicationLotTiers:        candidate.ApplicationLotTiers,
		ApplicationLotTiersSource:  candidate.ApplicationLotTiersSource,
		PublicSubscriptionMultiple: candidate.PublicSubscriptionMultiple,
		MarginSubscriptionMultiple: candidate.MarginSubscriptionMultiple,
		PublicOfferRatio:           candidate.PublicOfferPct,
		OneLotSuccessRate:          candidate.OneLotSuccessRate,
		PoolPublicOfferShares:      candidate.PoolPublicOfferShares,
		HasRealLadder:              len(candidate.ApplicationLotTiers) > 0,
		ListingDate:                candidate.AllocationCalibrationListingDate,
		Mechanism:                  candidate.AllocationMechanism,
		IsSpecialist18C:            candidate.IsSpecialist18C,
		CalibrationSamples:         candidate.AllocationCalibrationSamples,
		ProductionModel:            config.AllocationProductionModel,
		PrimaryMetric:              config.AllocationPrimaryMetric,
		SameBatchSize:              int(candidate.SameBatchIPOCount),
		SameBatchHeatRankPct:       candidate.SameBatchPublicSubscriptionRankPct,
	}
}

func allocationApplicationGroup(appliedAmountHKD float64) string {
	if appliedAmountHKD > allocationGroupThresholdHKD {
		return allocationApplicationGroupB
	}
	return allocationApplicationGroupA
}

func effectiveBHeadLots(applicationLotTiers []int, applicationLotTiersSource string, offerPriceHKD float64, lotSize int) int {
	if offerPriceHKD <= 0 || lotSize <= 0 {
		return 0
	}
	lotAmount := offerPriceHKD * float64(lotSize)
	best := 0
	for _, lots := range NormalizeApplicationLotTiersWithSource(applicationLotTiers, applicationLotTiersSource) {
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

func allocationLadderStructure(input AllocationInput, group string) AllocationLadderStructure {
	effectiveBHeadLots := effectiveBHeadLots(input.ApplicationLotTiers, input.ApplicationLotTiersSource, input.OfferPriceHKD, input.LotSize)
	topHead := topHeadLimit(input)
	bPositionRatio, bLogPosition, bRankPct, bAmountLog := allocationBContinuousPosition(input, effectiveBHeadLots, group)
	return AllocationLadderStructure{
		ApplicationGroup:             group,
		ApplicationGroupThresholdHKD: allocationGroupThresholdHKD,
		EffectiveBHeadLots:           effectiveBHeadLots,
		EffectiveBHeadAmountHKD:      applicationAmountForLots(effectiveBHeadLots, input.OfferPriceHKD, input.LotSize),
		BPositionRatio:               bPositionRatio,
		BLogPosition:                 bLogPosition,
		BRankPct:                     bRankPct,
		BAmountLog:                   bAmountLog,
		InitialHongKongOfferShares:   topHead.InitialHongKongOfferShares,
		TopHeadPctOfInitialHKOffer:   topHeadPctOfInitialHKOffer,
		TopHeadSharesCap:             topHead.TopHeadSharesCap,
		TopHeadLotsCap:               topHead.TopHeadLotsCap,
		TopHeadAmountHKD:             topHead.TopHeadAmountHKD,
	}
}

func allocationBContinuousPosition(input AllocationInput, effectiveBHeadLots int, group string) (float64, float64, float64, float64) {
	if group != allocationApplicationGroupB {
		return 0, 0, 0, 0
	}
	amountLog := 0.0
	if input.AppliedAmountHKD > 0 {
		amountLog = math.Log(input.AppliedAmountHKD)
	}
	if effectiveBHeadLots <= 0 || input.AppliedLots <= 0 {
		return 0, 0, 0, amountLog
	}
	ratio := float64(input.AppliedLots) / float64(effectiveBHeadLots)
	logPosition := math.Log(math.Max(ratio, 1e-9))
	rankPct := 0.0
	tiers := NormalizeApplicationLotTiersWithSource(input.ApplicationLotTiers, input.ApplicationLotTiersSource)
	var bRank, bCount int
	for _, lots := range tiers {
		if lots < effectiveBHeadLots {
			continue
		}
		bCount++
		if lots <= input.AppliedLots {
			bRank = bCount
		}
	}
	if bCount > 0 && bRank > 0 {
		rankPct = float64(bRank) / float64(bCount)
	}
	return ratio, logPosition, rankPct, amountLog
}

type topHeadApplicationLimit struct {
	InitialHongKongOfferShares float64
	TopHeadSharesCap           float64
	TopHeadLotsCap             int
	TopHeadAmountHKD           float64
}

func topHeadLimit(input AllocationInput) topHeadApplicationLimit {
	if input.OfferPriceHKD <= 0 || input.LotSize <= 0 || input.OfferSizeHKD <= 0 || input.PublicOfferRatio <= 0 {
		return topHeadApplicationLimit{}
	}
	initialHongKongOfferShares := input.OfferSizeHKD / input.OfferPriceHKD * input.PublicOfferRatio
	topHeadSharesCap := initialHongKongOfferShares * topHeadPctOfInitialHKOffer
	topHeadLotsCap := int(math.Floor(topHeadSharesCap / float64(input.LotSize)))
	return topHeadApplicationLimit{
		InitialHongKongOfferShares: initialHongKongOfferShares,
		TopHeadSharesCap:           topHeadSharesCap,
		TopHeadLotsCap:             topHeadLotsCap,
		TopHeadAmountHKD:           applicationAmountForLots(topHeadLotsCap, input.OfferPriceHKD, input.LotSize),
	}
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

type allocationPublicFinalPctResult struct {
	Value  float64
	Source string
}

func allocationPublicFinalPct(input AllocationInput, regime string) float64 {
	return allocationPublicFinalPctWithSource(input, regime).Value
}

func allocationPublicFinalPctWithSource(input AllocationInput, regime string) allocationPublicFinalPctResult {
	publicOfferRatio := defaultPublicOfferRatio(input.PublicOfferRatio, regime)
	if regime == allocationRegimeMechanismB {
		switch {
		case input.ClawbackRatio > 0:
			return allocationPublicFinalPctResult{Value: quant.ClipFloat64(input.ClawbackRatio, 0.001, 1), Source: "clawback_ratio"}
		case input.PublicOfferRatio > 0:
			return allocationPublicFinalPctResult{Value: quant.ClipFloat64(input.PublicOfferRatio, 0.001, 1), Source: "public_offer_ratio"}
		default:
			return allocationPublicFinalPctResult{Value: 0.10, Source: "mechanism_b_fallback_10pct"}
		}
	}
	if input.ListingDate.IsZero() && input.ClawbackRatio <= 0 && strings.TrimSpace(input.Mechanism) == "" && !input.IsSpecialist18C {
		multiple := calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
		return allocationPublicFinalPctResult{Value: quant.ClipFloat64(publicOfferRatio*inferredClawbackBoost(multiple), 0.001, 1), Source: "inferred_clawback_boost"}
	}
	if input.ClawbackRatio > 0 {
		return allocationPublicFinalPctResult{Value: quant.ClipFloat64(publicOfferRatio*input.ClawbackRatio, 0.001, 1), Source: "clawback_ratio"}
	}
	return allocationPublicFinalPctResult{
		Value:  allocationPublicFinalPctFallback(regime, input.PublicSubscriptionMultiple, publicOfferRatio),
		Source: allocationPublicFinalPctFallbackSource(regime),
	}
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
			return 0.05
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
			return 0.10
		}
	}
}

func allocationPublicFinalPctFallbackSource(regime string) string {
	switch regime {
	case allocationRegimeMechanismA:
		return "mechanism_a_clawback_table"
	case allocationRegimeMechanismB:
		return "mechanism_b_fallback_10pct"
	case allocationRegimeSpecialist18C:
		return "public_offer_ratio"
	default:
		return "old_pn18_clawback_table"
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

func allocationReason(estimate allocationRateComponents, input AllocationInput, guarantee guaranteedOneLotResult) string {
	calibration := estimate.Calibration
	parts := []string{
		fmt.Sprintf("source=%s", calibration.Source),
		fmt.Sprintf("confidence=%s", calibration.Confidence),
		fmt.Sprintf("group=%s", estimate.Group),
		fmt.Sprintf("regime=%s", estimate.Regime),
		fmt.Sprintf("public_final_pct=%.6f", estimate.PublicFinalPct),
		fmt.Sprintf("public_final_pct_source=%s", estimate.PublicFinalPctSource),
		fmt.Sprintf("application_lots=%d", input.AppliedLots),
		fmt.Sprintf("application_amount_hkd=%.2f", input.AppliedAmountHKD),
		fmt.Sprintf("effective_b_head_lots=%d", estimate.LadderStructure.EffectiveBHeadLots),
		fmt.Sprintf("effective_b_head_amount_hkd=%.2f", estimate.LadderStructure.EffectiveBHeadAmountHKD),
		fmt.Sprintf("demand_bucket=%s", estimate.DemandBucket),
		fmt.Sprintf("demand_bucket_source=%s", estimate.DemandBucketThresholds.Source),
		fmt.Sprintf("demand_bucket_p25=%.6f", estimate.DemandBucketThresholds.P25),
		fmt.Sprintf("demand_bucket_p60=%.6f", estimate.DemandBucketThresholds.P60),
		fmt.Sprintf("demand_bucket_p85=%.6f", estimate.DemandBucketThresholds.P85),
		fmt.Sprintf("initial_hk_offer_shares=%.6f", estimate.LadderStructure.InitialHongKongOfferShares),
		fmt.Sprintf("top_head_pct_of_initial_hk_offer=%.6f", estimate.LadderStructure.TopHeadPctOfInitialHKOffer),
		fmt.Sprintf("top_head_shares_cap=%.6f", estimate.LadderStructure.TopHeadSharesCap),
		fmt.Sprintf("top_head_lots_cap=%d", estimate.LadderStructure.TopHeadLotsCap),
		fmt.Sprintf("top_head_amount_hkd=%.2f", estimate.LadderStructure.TopHeadAmountHKD),
		fmt.Sprintf("bucket=%s", calibration.BucketKey),
		fmt.Sprintf("sample_count=%d", calibration.SampleCount),
		fmt.Sprintf("rule_rate=%.6f", calibration.RuleRate),
		fmt.Sprintf("empirical_rate=%.6f", calibration.EmpiricalRate),
		fmt.Sprintf("final_rate=%.6f", calibration.FinalRate),
		fmt.Sprintf("base_rate=%.6f", estimate.BaseRate),
		fmt.Sprintf("one_lot_anchored_rate=%.6f", estimate.OneLotAnchoredRate),
		fmt.Sprintf("one_lot_success_rate=%.6f", input.OneLotSuccessRate),
		fmt.Sprintf("bucket_selected_model=%s", calibration.SelectedModel),
		fmt.Sprintf("bucket_selector_reason=%s", calibration.SelectorReason),
		fmt.Sprintf("bucket_selector_sample_count=%d", calibration.SelectorSampleCount),
		fmt.Sprintf("bucket_selector_train_profit_error_hkd=%.6f", calibration.SelectorTrainProfitErrorHKD),
		fmt.Sprintf("bucket_selector_train_clipped_mape=%.6f", calibration.SelectorTrainClippedMAPE),
		fmt.Sprintf("bucket_selector_train_mae=%.6f", calibration.SelectorTrainMAE),
		fmt.Sprintf("actual_production_model=%s", calibration.ActualProductionModel),
		fmt.Sprintf("residual_surface_enabled=%t", calibration.ResidualSurfaceEnabled),
		fmt.Sprintf("residual_surface_fallback_reason=%s", calibration.ResidualSurfaceFallbackReason),
		fmt.Sprintf("residual_surface_neighbors=%d", calibration.ResidualSurfaceNeighbors),
		fmt.Sprintf("residual_surface_shrink=%.6f", calibration.ResidualSurfaceShrink),
		fmt.Sprintf("residual_surface_clipped=%t", calibration.ResidualSurfaceClipped),
		fmt.Sprintf("residual_surface_rate=%.6f", calibration.ResidualSurfaceRate),
		fmt.Sprintf("selector_rate=%.6f", calibration.SelectorRate),
		fmt.Sprintf("rule_only_rate=%.6f", calibration.RuleOnlyRate),
		fmt.Sprintf("residual_holdout_reason=%s", calibration.ResidualHoldoutReason),
		fmt.Sprintf("guaranteed_one_lot_lots=%d", guarantee.Lots),
		fmt.Sprintf("guaranteed_one_lot_source=%s", guarantee.Source),
		fmt.Sprintf("guaranteed_one_lot_amount_hkd=%.2f", guarantee.AmountHKD),
	}
	if estimate.Group == allocationApplicationGroupB {
		publicMultiple := input.PublicSubscriptionMultiple
		if publicMultiple <= 0 {
			publicMultiple = calibrationDemandMultiple(input.PublicSubscriptionMultiple, input.MarginSubscriptionMultiple)
		}
		parts = append(parts, fmt.Sprintf("b_multiple=%.6f", math.Max(1, publicMultiple*allocationBHotnessMultiplier(publicMultiple))))
		parts = append(parts,
			fmt.Sprintf("b_position_ratio=%.6f", estimate.LadderStructure.BPositionRatio),
			fmt.Sprintf("b_log_position=%.6f", estimate.LadderStructure.BLogPosition),
			fmt.Sprintf("b_rank_pct=%.6f", estimate.LadderStructure.BRankPct),
			fmt.Sprintf("b_amount_log=%.6f", estimate.LadderStructure.BAmountLog),
		)
		if estimate.LadderStructure.EffectiveBHeadLots <= 0 {
			parts = append(parts, "missing_effective_b_head=true")
		}
	}
	if calibration.Reason != "" {
		parts = append(parts, "detail="+calibration.Reason)
	}
	return strings.Join(parts, "; ")
}

type guaranteedOneLotResult struct {
	Lots      int
	AmountHKD float64
	Source    string
	Reason    string
}

func guaranteedOneLotEstimate(input AllocationInput) guaranteedOneLotResult {
	samples := input.CalibrationSamples
	if input.CalibrationProvider != nil {
		samples = input.CalibrationProvider.SamplesBefore(input.ListingDate)
	}
	best := guaranteedOneLotResult{}
	for _, sample := range samples {
		if !strings.EqualFold(strings.TrimSpace(sample.StockCode), strings.TrimSpace(input.StockCode)) {
			continue
		}
		if sample.AppliedLots <= 0 || sample.AppliedAmountHKD <= 0 || !isLadderHistorySample(sample) {
			continue
		}
		if !sampleGuaranteesAtLeastOneLot(sample) {
			continue
		}
		if best.Lots == 0 || sample.AppliedLots < best.Lots {
			best = guaranteedOneLotResult{
				Lots:      sample.AppliedLots,
				AmountHKD: sample.AppliedAmountHKD,
				Source:    "official_allotment_result",
				Reason:    strings.TrimSpace(sample.BasisOfAllocation),
			}
		}
	}
	if best.Lots > 0 {
		return best
	}
	if input.OneLotSuccessRate >= 1 {
		amount := input.OfferPriceHKD * float64(input.LotSize)
		return guaranteedOneLotResult{
			Lots:      1,
			AmountHKD: amount,
			Source:    "one_lot_success_rate",
			Reason:    "one_lot_success_rate>=1",
		}
	}
	if predicted := predictedGuaranteedOneLotFromLadder(input); predicted.Lots > 0 {
		return predicted
	}
	return guaranteedOneLotResult{Source: "not_available", Reason: "no confirmed guaranteed-one-lot allocation tier"}
}

func predictedGuaranteedOneLotFromLadder(input AllocationInput) guaranteedOneLotResult {
	if input.OfferPriceHKD <= 0 || input.LotSize <= 0 {
		return guaranteedOneLotResult{}
	}
	lotAmount := input.OfferPriceHKD * float64(input.LotSize)
	tiers := NormalizeApplicationLotTiersWithSource(input.ApplicationLotTiers, input.ApplicationLotTiersSource)
	if len(tiers) == 0 {
		return guaranteedOneLotResult{}
	}
	for _, lots := range tiers {
		if lots <= 0 {
			continue
		}
		amount := applicationAmountForLots(lots, input.OfferPriceHKD, input.LotSize)
		if amount <= 0 {
			continue
		}
		tierInput := input
		tierInput.AppliedLots = lots
		tierInput.AppliedAmountHKD = amount
		estimate := estimateAllocationRateComponents(tierInput)
		expectedAllocatedLots := amount * estimate.FinalRate / lotAmount
		if expectedAllocatedLots < 1 {
			continue
		}
		return guaranteedOneLotResult{
			Lots:      lots,
			AmountHKD: amount,
			Source:    "predicted_allocation_logic",
			Reason: fmt.Sprintf(
				"predicted_expected_allocated_lots=%.4f; predicted_allocation_rate=%.6f; bucket=%s",
				expectedAllocatedLots,
				estimate.FinalRate,
				estimate.Calibration.BucketKey,
			),
		}
	}
	return guaranteedOneLotResult{}
}

func sampleGuaranteesAtLeastOneLot(sample AllocationCalibrationSample) bool {
	basis := strings.ToLower(strings.TrimSpace(sample.BasisOfAllocation))
	if basis != "" {
		if strings.Contains(basis, " out of ") && !strings.Contains(basis, " plus ") {
			return false
		}
		if strings.Contains(basis, "receive") && strings.Contains(basis, " out of ") && strings.Index(basis, " out of ") < strings.Index(basis, "receive") {
			return false
		}
		if strings.Contains(basis, "shares") || strings.Contains(basis, "股份") {
			return sample.ActualAllocatedLots >= 1
		}
	}
	return sample.ActualAllocatedLots >= 1
}

func lotsToGuaranteedOneLot(appliedLots, guaranteedLots int) int {
	if appliedLots <= 0 || guaranteedLots <= 0 || appliedLots >= guaranteedLots {
		return 0
	}
	return guaranteedLots - appliedLots
}
