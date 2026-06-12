package hkipo

import (
	"fmt"
	"math"
	"strings"
	"testing"
	"time"
)

func TestAllocationCalibrationDemandBuckets(t *testing.T) {
	cases := []struct {
		multiple float64
		want     string
	}{
		{multiple: 139.9, want: AllocationDemandLow},
		{multiple: 140, want: AllocationDemandMid},
		{multiple: 749.9, want: AllocationDemandMid},
		{multiple: 750, want: AllocationDemandHigh},
		{multiple: 2799.9, want: AllocationDemandHigh},
		{multiple: 2800, want: AllocationDemandExtreme},
	}
	for _, tc := range cases {
		got := AllocationCalibrationBucketFor(tc.multiple, 100_000)
		if got.DemandBucket != tc.want {
			t.Fatalf("multiple %.0f expected %s, got %+v", tc.multiple, tc.want, got)
		}
	}
}

func TestAllocationCalibrationBucketIncludesPool(t *testing.T) {
	aBucket := AllocationCalibrationBucketForPool(3000, 4_900_000, allocationApplicationGroupA)
	bBucket := AllocationCalibrationBucketForPool(3000, 5_100_000, allocationApplicationGroupB)
	if aBucket.Key == bBucket.Key {
		t.Fatalf("expected Pool A tail and Pool B head to use separate buckets, got %s", aBucket.Key)
	}
	if !strings.HasSuffix(aBucket.Key, ":"+allocationApplicationGroupA) || !strings.Contains(bBucket.Key, ":"+allocationApplicationGroupB+":") {
		t.Fatalf("expected bucket keys to include allocation pool, got %+v %+v", aBucket, bBucket)
	}
}

func TestAllocationCalibrationBucketIncludesBPosition(t *testing.T) {
	head := AllocationCalibrationBucketForPoolPosition(3000, 5_100_000, allocationApplicationGroupB, AllocationBPositionHead)
	mid := AllocationCalibrationBucketForPoolPosition(3000, 5_100_000, allocationApplicationGroupB, AllocationBPositionMid)
	top := AllocationCalibrationBucketForPoolPosition(3000, 5_100_000, allocationApplicationGroupB, AllocationBPositionTop)
	if head.Key == mid.Key || mid.Key == top.Key || head.Key == top.Key {
		t.Fatalf("expected B head/mid/top to use separate buckets, got %s %s %s", head.Key, mid.Key, top.Key)
	}
}

func TestAllocationApplicationGroupBoundary(t *testing.T) {
	if got := allocationApplicationGroup(5_000_000); got != allocationApplicationGroupA {
		t.Fatalf("expected 5,000,000 to remain group A, got %s", got)
	}
	if got := allocationApplicationGroup(5_000_000.01); got != allocationApplicationGroupB {
		t.Fatalf("expected amount above 5,000,000 to become group B, got %s", got)
	}
}

func TestEffectiveBHeadUsesValidLadderOnly(t *testing.T) {
	tiers := []int{1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1000, 2000}
	got := effectiveBHeadLots(tiers, ApplicationLotTiersSourceHKEXProspectus, 50, 100)
	if got != 2000 {
		t.Fatalf("expected effective B head from valid ladder to be 2000, got %d", got)
	}
	if got == 1001 {
		t.Fatalf("effective B head must not synthesize a 1001-lot tier")
	}
}

func TestAllocationRegimePublicFinalPctFallbacks(t *testing.T) {
	old := allocationPublicFinalPct(AllocationInput{
		PublicSubscriptionMultiple: 100,
		ListingDate:                time.Date(2025, 8, 3, 0, 0, 0, 0, time.UTC),
	}, allocationRegimeOldPN18)
	if math.Abs(old-0.50) > 1e-9 {
		t.Fatalf("expected old PN18 100x final public pct 50%%, got %.6f", old)
	}
	oldLow := allocationPublicFinalPct(AllocationInput{
		PublicSubscriptionMultiple: 10,
		ListingDate:                time.Date(2025, 8, 3, 0, 0, 0, 0, time.UTC),
		PublicOfferRatio:           0.20,
	}, allocationRegimeOldPN18)
	if math.Abs(oldLow-0.10) > 1e-9 {
		t.Fatalf("expected old PN18 low demand fallback final public pct 10%%, got %.6f", oldLow)
	}

	mechanismA := allocationPublicFinalPct(AllocationInput{
		PublicSubscriptionMultiple: 100,
		ListingDate:                time.Date(2025, 8, 4, 0, 0, 0, 0, time.UTC),
		Mechanism:                  allocationMechanismA,
	}, allocationRegimeMechanismA)
	if math.Abs(mechanismA-0.35) > 1e-9 {
		t.Fatalf("expected mechanism A 100x final public pct 35%%, got %.6f", mechanismA)
	}
	mechanismALow := allocationPublicFinalPct(AllocationInput{
		PublicSubscriptionMultiple: 10,
		ListingDate:                time.Date(2025, 8, 4, 0, 0, 0, 0, time.UTC),
		Mechanism:                  allocationMechanismA,
		PublicOfferRatio:           0.10,
	}, allocationRegimeMechanismA)
	if math.Abs(mechanismALow-0.05) > 1e-9 {
		t.Fatalf("expected mechanism A low demand fallback final public pct 5%%, got %.6f", mechanismALow)
	}

	mechanismB := allocationPublicFinalPct(AllocationInput{
		PublicSubscriptionMultiple: 100,
		ListingDate:                time.Date(2025, 8, 4, 0, 0, 0, 0, time.UTC),
		Mechanism:                  allocationMechanismB,
	}, allocationRegimeMechanismB)
	if math.Abs(mechanismB-0.10) > 1e-9 {
		t.Fatalf("expected mechanism B 100x final public pct 10%%, got %.6f", mechanismB)
	}
	mechanismBPublicOffer := allocationPublicFinalPct(AllocationInput{
		PublicSubscriptionMultiple: 100,
		PublicOfferRatio:           0.20,
		ListingDate:                time.Date(2025, 8, 4, 0, 0, 0, 0, time.UTC),
		Mechanism:                  allocationMechanismB,
	}, allocationRegimeMechanismB)
	if math.Abs(mechanismBPublicOffer-0.20) > 1e-9 {
		t.Fatalf("expected mechanism B to use explicit public offer ratio, got %.6f", mechanismBPublicOffer)
	}

	defaultMechanism := allocationRegime(time.Date(2025, 8, 4, 0, 0, 0, 0, time.UTC), "", false)
	if defaultMechanism != allocationRegimeMechanismA {
		t.Fatalf("expected post-cutover empty mechanism to default to mechanism A, got %s", defaultMechanism)
	}

	specialist := allocationRegime(time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC), allocationMechanismB, true)
	if specialist != allocationRegimeSpecialist18C {
		t.Fatalf("expected 18C flag to override mechanism, got %s", specialist)
	}
}

func TestBGroupFallbackUsesHotnessMultiplierAndHaircut(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                6000,
		AppliedAmountHKD:           6_000_000,
		PublicSubscriptionMultiple: 200,
		ListingDate:                time.Date(2025, 8, 4, 0, 0, 0, 0, time.UTC),
		Mechanism:                  allocationMechanismA,
		ProductionModel:            AllocationEvaluationModelResidualProduction,
	}
	result := EstimateAllocation(input)
	want := 0.35 / (200 * 1.3) * 0.9
	if result.AllocationGroup != allocationApplicationGroupB {
		t.Fatalf("expected group B, got %+v", result)
	}
	if math.Abs(result.ExpectedAllocationRate-want) > 1e-9 {
		t.Fatalf("expected B fallback %.9f, got %+v", want, result)
	}
}

func TestAllocationShrinkageWeights(t *testing.T) {
	cases := []struct {
		count int
		want  float64
	}{
		{count: 0, want: 0},
		{count: 2, want: 0.25},
		{count: 5, want: 0.45},
		{count: 8, want: 0.65},
		{count: 11, want: 0.80},
	}
	for _, tc := range cases {
		if got := allocationShrinkageWeight(tc.count); got != tc.want {
			t.Fatalf("count %d expected %.2f, got %.2f", tc.count, tc.want, got)
		}
	}
}

func TestCalibrationFinalRateFormulaAndBounds(t *testing.T) {
	input := allocationCalibrationFixtureInput(4, 0.020)
	result := CalibrateAllocationRate(input, 0.004)
	want := 0.020*allocationShrinkageWeight(4) + 0.004*(1-allocationShrinkageWeight(4))
	if math.Abs(result.FinalRate-want) > 1e-9 {
		t.Fatalf("expected shrinkage formula %.6f, got %+v", want, result)
	}

	high := allocationCalibrationFixtureInput(12, 2.0)
	highResult := CalibrateAllocationRate(high, 0.90)
	if highResult.FinalRate > 1 {
		t.Fatalf("expected clipped high rate, got %+v", highResult)
	}

	low := allocationCalibrationFixtureInput(12, allocationRateFloor/10)
	lowResult := CalibrateAllocationRate(low, allocationRateFloor/10)
	if lowResult.FinalRate < allocationRateFloor {
		t.Fatalf("expected clipped low rate, got %+v", lowResult)
	}
	if math.Abs(lowResult.FinalRate-allocationRateFloor) > 1e-12 {
		t.Fatalf("expected low rate floor %.9f, got %+v", allocationRateFloor, lowResult)
	}
}

func TestStaticAllocationCalibrationProviderAvoidsFutureSamples(t *testing.T) {
	provider := StaticAllocationCalibrationProvider{Samples: []AllocationCalibrationSample{
		{
			StockCode:                  "before",
			PublicSubscriptionMultiple: 200,
			AppliedAmountHKD:           100_000,
			ActualAllocationRate:       0.020,
			ListingDate:                time.Date(2023, 12, 31, 0, 0, 0, 0, time.UTC),
		},
		{
			StockCode:                  "after",
			PublicSubscriptionMultiple: 200,
			AppliedAmountHKD:           100_000,
			ActualAllocationRate:       0.080,
			ListingDate:                time.Date(2024, 1, 2, 0, 0, 0, 0, time.UTC),
		},
	}}
	samples := provider.SamplesBefore(time.Date(2024, 1, 1, 0, 0, 0, 0, time.UTC))
	if len(samples) != 1 || samples[0].StockCode != "before" {
		t.Fatalf("expected only pre-listing sample, got %+v", samples)
	}
}

func TestEstimateAllocationFallbackMatchesRule(t *testing.T) {
	result := EstimateAllocation(AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                1000,
		AppliedAmountHKD:           1_000_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		ListingDate:                time.Date(2025, 8, 3, 0, 0, 0, 0, time.UTC),
	})
	want := 0.50 / 200
	if math.Abs(result.ExpectedAllocationRate-want) > 1e-9 {
		t.Fatalf("expected rule fallback %.6f, got %+v", want, result)
	}
	if result.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected rule fallback source, got %+v", result)
	}
}

func TestEstimateAllocationUsesHistoryCalibration(t *testing.T) {
	result := EstimateAllocation(allocationCalibrationFixtureInput(3, 0.020))
	want := 0.020*allocationShrinkageWeight(3) + result.RuleAllocationRate*(1-allocationShrinkageWeight(3))
	if result.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected historical calibration source, got %+v", result)
	}
	if result.CalibrationSampleCount != 3 {
		t.Fatalf("expected 3 samples, got %+v", result)
	}
	if math.Abs(result.ExpectedAllocationRate-want) > 1e-9 {
		t.Fatalf("expected calibrated final %.6f, got %+v", want, result)
	}
	for _, token := range []string{"source=", "confidence=", "bucket=", "sample_count=3", "rule_rate=", "empirical_rate=", "final_rate="} {
		if !strings.Contains(result.AllocationReason, token) {
			t.Fatalf("expected reason to contain %q, got %s", token, result.AllocationReason)
		}
	}
}

func TestAllocationCalibrationRuleOnlyBucketOverride(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                100,
		AppliedAmountHKD:           100_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "hist",
				PublicSubscriptionMultiple: 200,
				AppliedLots:                100,
				AppliedAmountHKD:           100_000,
				ActualAllocationRate:       0.020,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
		},
	}
	result := EstimateAllocation(input)
	if result.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected rule-only bucket override source, got %+v", result)
	}
	if !strings.Contains(result.AllocationReason, "bucket_selector") {
		t.Fatalf("expected selector reason, got %s", result.AllocationReason)
	}
	if math.Abs(result.ExpectedAllocationRate-result.RuleAllocationRate) > 1e-12 {
		t.Fatalf("expected override to use rule rate, got %+v", result)
	}

	input.DisableBucketRuleOverrides = true
	withoutOverride := EstimateAllocation(input)
	if withoutOverride.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected selector to keep insufficient-history bucket on rule fallback, got %+v", withoutOverride)
	}
}

func TestAllocationSelectorInsufficientBucketSamplesUsesRuleOnly(t *testing.T) {
	result := EstimateAllocation(AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                600,
		AppliedAmountHKD:           600_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "hist",
				PublicSubscriptionMultiple: 200,
				PublicOfferRatio:           0.10,
				AppliedLots:                600,
				AppliedAmountHKD:           600_000,
				ActualAllocationRate:       0.020,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
		},
	})
	if result.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected insufficient bucket samples to use rule fallback, got %+v", result)
	}
	if result.BucketSelectedModel != AllocationEvaluationModelRuleOnly || result.BucketSelectorReason != "insufficient_bucket_samples" {
		t.Fatalf("expected rule selector with insufficient samples, got %+v", result)
	}
	if math.Abs(result.ExpectedAllocationRate-result.RuleAllocationRate) > 1e-12 {
		t.Fatalf("expected final rate to equal rule rate, got %+v", result)
	}
}

func TestAllocationSelectorKeepsRuleWhenHistoryWorse(t *testing.T) {
	samples := make([]AllocationCalibrationSample, 0, 40)
	for i := 0; i < 40; i++ {
		multiple := 150.0 + float64(i%30)*18
		samples = append(samples, AllocationCalibrationSample{
			StockCode:                  fmt.Sprintf("hist-%02d", i),
			PublicSubscriptionMultiple: multiple,
			PublicOfferRatio:           0.10,
			AppliedLots:                600,
			AppliedAmountHKD:           600_000,
			ActualAllocationRate:       0.10 / multiple,
			Source:                     AllocationLadderSourceOfficialAllotmentResult,
		})
	}
	result := EstimateAllocation(AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                600,
		AppliedAmountHKD:           600_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		DemandBucketThresholds: AllocationDemandBucketThresholds{
			P25:    allocationDemandMidThreshold,
			P60:    allocationDemandHighThreshold,
			P85:    allocationDemandExtremeThreshold,
			Source: "fixed_threshold_fallback",
		},
		CalibrationSamples: samples,
	})
	if result.AllocationSource != AllocationSourceResidualProduction {
		t.Fatalf("expected selector to keep rule fallback when history is worse, got %+v", result)
	}
	if result.BucketSelectedModel != AllocationEvaluationModelRuleOnly || result.BucketSelectorReason != "rule_only_best" {
		t.Fatalf("expected rule_only_best selector result, got %+v", result)
	}
}

func TestAllocationCalibrationUsesConservativeShrinkageBucket(t *testing.T) {
	if !allocationConservativeShrinkageBucket("extreme_demand:medium_application:A") {
		t.Fatalf("expected extreme medium A to be eligible for conservative selector")
	}
	if got := allocationShrinkageWeightForModel(AllocationEvaluationModelWeightedV3, 3); got != allocationShrinkageWeightV3(3) {
		t.Fatalf("expected v3 shrinkage %.2f, got %.2f", allocationShrinkageWeightV3(3), got)
	}
}

func TestAllocationMAEChallengerUsesResidualSurfaceModel(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                600,
		AppliedAmountHKD:           600_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		ProductionModel:            AllocationEvaluationModelResidualSurface,
		PrimaryMetric:              "mae",
		DisableBucketSelector:      true,
	}
	for i := 0; i < 40; i++ {
		input.CalibrationSamples = append(input.CalibrationSamples, AllocationCalibrationSample{
			StockCode:                  fmt.Sprintf("hist-%02d", i),
			PublicSubscriptionMultiple: 190 + float64(i%10)*2,
			PublicOfferRatio:           0.10,
			AppliedLots:                560 + i%8*10,
			AppliedAmountHKD:           float64(560+i%8*10) * 1000,
			ActualAllocationRate:       0.004 + float64(i%5)*0.0002,
			Source:                     AllocationLadderSourceOfficialAllotmentResult,
		})
	}

	result := EstimateAllocation(input)
	if result.AllocationSource != AllocationSourceCalibratedLadder {
		t.Fatalf("expected MAE challenger to use residual surface, got %+v", result)
	}
	if !strings.Contains(result.AllocationReason, "actual_production_model=residual_surface_challenger") {
		t.Fatalf("expected residual surface challenger reason, got %s", result.AllocationReason)
	}
	if !strings.Contains(result.AllocationReason, "primary_metric=mae") {
		t.Fatalf("expected MAE primary metric in reason, got %s", result.AllocationReason)
	}
}

func TestAllocationExposureRouterUsesV3ForOldPN18(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                600,
		AppliedAmountHKD:           600_000,
		PublicSubscriptionMultiple: 3000,
		PublicOfferRatio:           0.10,
		ListingDate:                time.Date(2025, 7, 15, 0, 0, 0, 0, time.UTC),
		ProductionModel:            AllocationEvaluationModelExposureRouter,
		PrimaryMetric:              "amount_weighted_abs_error",
	}
	for i := 0; i < 24; i++ {
		input.CalibrationSamples = append(input.CalibrationSamples, AllocationCalibrationSample{
			StockCode:                  fmt.Sprintf("hist-%02d", i),
			PublicSubscriptionMultiple: 2800 + float64(i%4)*100,
			PublicOfferRatio:           0.10,
			AppliedLots:                600,
			AppliedAmountHKD:           600_000,
			ActualAllocationRate:       0.006 + float64(i%3)*0.0002,
			ListingDate:                time.Date(2025, 6, 1+i%20, 0, 0, 0, 0, time.UTC),
			Source:                     AllocationLadderSourceOfficialAllotmentResult,
		})
	}

	result := EstimateAllocation(input)
	if result.BucketSelectedModel != AllocationEvaluationModelWeightedV3 {
		t.Fatalf("expected exposure router to choose v3 for old PN18, got %+v", result)
	}
	for _, token := range []string{
		"actual_production_model=allocation_exposure_router",
		"router_selected_model=weighted_ladder_history_v3",
		"router_reason=old_pn18_v3_expert",
		"primary_metric=amount_weighted_abs_error",
	} {
		if !strings.Contains(result.AllocationReason, token) {
			t.Fatalf("expected reason to contain %q, got %s", token, result.AllocationReason)
		}
	}
}

func TestAllocationBCurveExpertUsesLowDemandLargeBHistory(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		OfferSizeHKD:               300_000_000,
		LotSize:                    500,
		AppliedLots:                1200,
		AppliedAmountHKD:           6_000_000,
		ApplicationLotTiers:        []int{200, 1000, 1200, 2000},
		ApplicationLotTiersSource:  ApplicationLotTiersSourceHKEXProspectus,
		PublicSubscriptionMultiple: 45,
		PublicOfferRatio:           0.10,
		ListingDate:                time.Date(2026, 1, 15, 0, 0, 0, 0, time.UTC),
		ProductionModel:            AllocationEvaluationModelBCurveExpert,
		PrimaryMetric:              "amount_weighted_abs_error",
	}
	for i := 0; i < 18; i++ {
		input.CalibrationSamples = append(input.CalibrationSamples, AllocationCalibrationSample{
			StockCode:                  fmt.Sprintf("hist-%02d", i),
			PublicSubscriptionMultiple: 38 + float64(i%5)*2,
			PublicOfferRatio:           0.10,
			AllocationPool:             allocationApplicationGroupB,
			BPosition:                  AllocationBPositionMid,
			LotSize:                    500,
			AppliedLots:                1000 + i%4*100,
			AppliedAmountHKD:           float64(1000+i%4*100) * 5000,
			ActualAllocationRate:       0.045 + float64(i%3)*0.002,
			ListingDate:                time.Date(2025, 10, 1+i, 0, 0, 0, 0, time.UTC),
			Source:                     AllocationLadderSourceOfficialAllotmentResult,
		})
	}

	result := EstimateAllocation(input)
	if result.BucketSelectedModel != AllocationEvaluationModelBCurveExpert {
		t.Fatalf("expected B-curve expert to be selected, got %+v", result)
	}
	if result.ExpectedAllocationRate <= result.RuleAllocationRate*1.2 {
		t.Fatalf("expected B-curve expert to materially lift low-demand B estimate, got %+v", result)
	}
	for _, token := range []string{
		"actual_production_model=allocation_b_curve_expert",
		"router_selected_model=allocation_b_curve_expert",
		"router_reason=b_curve_low_mid_large_b",
		"primary_metric=amount_weighted_abs_error",
	} {
		if !strings.Contains(result.AllocationReason, token) {
			t.Fatalf("expected reason to contain %q, got %s", token, result.AllocationReason)
		}
	}
}

func TestAllocationCalibrationWeightsLadderSamplesBySimilarity(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                600,
		AppliedAmountHKD:           600_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		DisableBucketSelector:      true,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "near",
				PublicSubscriptionMultiple: 200,
				AppliedLots:                600,
				AppliedAmountHKD:           600_000,
				ActualAllocationRate:       0.010,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
			{
				StockCode:                  "far",
				PublicSubscriptionMultiple: 200,
				AppliedLots:                1900,
				AppliedAmountHKD:           1_900_000,
				ActualAllocationRate:       0.090,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
		},
	}
	result := EstimateAllocation(input)
	simpleAverage := 0.050
	if result.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected ladder calibration, got %+v", result)
	}
	if result.EmpiricalAllocationRate >= simpleAverage {
		t.Fatalf("expected similar application amount to pull empirical rate below simple average %.6f, got %+v", simpleAverage, result)
	}
	if math.Abs(result.EmpiricalAllocationRate-0.010) >= math.Abs(result.EmpiricalAllocationRate-0.090) {
		t.Fatalf("expected empirical rate %.6f to be closer to near sample than far sample", result.EmpiricalAllocationRate)
	}
	if !strings.Contains(result.AllocationReason, "weighted_empirical=true") {
		t.Fatalf("expected weighted empirical reason, got %s", result.AllocationReason)
	}
}

func TestAllocationCalibrationWeightsByFinalPublicPct(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                600,
		AppliedAmountHKD:           600_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		ClawbackRatio:              3.5,
		DisableBucketSelector:      true,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "same-final-pct",
				PublicSubscriptionMultiple: 200,
				PublicOfferRatio:           0.10,
				ClawbackRatio:              3.5,
				AppliedLots:                600,
				AppliedAmountHKD:           600_000,
				ActualAllocationRate:       0.010,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
			{
				StockCode:                  "different-final-pct",
				PublicSubscriptionMultiple: 200,
				PublicOfferRatio:           0.10,
				ClawbackRatio:              1.0,
				AppliedLots:                600,
				AppliedAmountHKD:           600_000,
				ActualAllocationRate:       0.090,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
		},
	}
	result := EstimateAllocation(input)
	if result.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected ladder calibration, got %+v", result)
	}
	if result.EmpiricalAllocationRate >= 0.050 {
		t.Fatalf("expected same final public pct sample to pull empirical rate below simple average, got %+v", result)
	}
}

func TestAllocationCalibrationDoesNotMixPoolATailAndPoolBHead(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                5100,
		AppliedAmountHKD:           5_100_000,
		ApplicationLotTiers:        []int{1, 1000, 4900, 5100, 8000},
		ApplicationLotTiersSource:  ApplicationLotTiersSourceHKEXProspectus,
		PublicSubscriptionMultiple: 3000,
		PublicOfferRatio:           0.10,
		DisableBucketSelector:      true,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "pool-a-tail",
				PublicSubscriptionMultiple: 3000,
				AllocationPool:             allocationApplicationGroupA,
				AppliedLots:                4900,
				AppliedAmountHKD:           4_900_000,
				ActualAllocationRate:       0.090,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
			{
				StockCode:                  "pool-b-head",
				PublicSubscriptionMultiple: 3000,
				AllocationPool:             allocationApplicationGroupB,
				BPosition:                  AllocationBPositionHead,
				AppliedLots:                5100,
				AppliedAmountHKD:           5_100_000,
				ActualAllocationRate:       0.010,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
		},
	}
	result := EstimateAllocation(input)
	if result.CalibrationSampleCount != 1 {
		t.Fatalf("expected only Pool B sample to match B application, got %+v", result)
	}
	if result.EmpiricalAllocationRate != 0.010 {
		t.Fatalf("expected Pool B empirical rate only, got %+v", result)
	}
}

func TestAllocationCalibrationDoesNotMixBHeadAndBTop(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                5100,
		AppliedAmountHKD:           5_100_000,
		ApplicationLotTiers:        []int{1, 1000, 5000, 5100, 8000},
		ApplicationLotTiersSource:  ApplicationLotTiersSourceHKEXProspectus,
		PublicSubscriptionMultiple: 3000,
		PublicOfferRatio:           0.10,
		DisableBucketSelector:      true,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "b-head",
				PublicSubscriptionMultiple: 3000,
				AllocationPool:             allocationApplicationGroupB,
				BPosition:                  AllocationBPositionHead,
				AppliedLots:                5100,
				AppliedAmountHKD:           5_100_000,
				ActualAllocationRate:       0.010,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
			{
				StockCode:                  "b-top",
				PublicSubscriptionMultiple: 3000,
				AllocationPool:             allocationApplicationGroupB,
				BPosition:                  AllocationBPositionTop,
				AppliedLots:                8000,
				AppliedAmountHKD:           8_000_000,
				ActualAllocationRate:       0.090,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
		},
	}
	result := EstimateAllocation(input)
	if result.CalibrationSampleCount != 1 || result.EmpiricalAllocationRate != 0.010 {
		t.Fatalf("expected only B-head sample to match B-head application, got %+v", result)
	}
}

func TestAllocationReasonContainsStandardFields(t *testing.T) {
	result := EstimateAllocation(AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              50,
		LotSize:                    100,
		AppliedLots:                2000,
		AppliedAmountHKD:           10_000_000,
		ApplicationLotTiers:        []int{1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1000, 2000},
		PublicSubscriptionMultiple: 3000,
		ListingDate:                time.Date(2025, 8, 4, 0, 0, 0, 0, time.UTC),
		Mechanism:                  allocationMechanismA,
	})
	if result.AllocationGroup != allocationApplicationGroupB {
		t.Fatalf("expected B group, got %+v", result)
	}
	wantTokens := []string{
		"source=residual_surface_fallback_selector",
		"confidence=low",
		"group=B",
		"regime=mechanism_a",
		"public_final_pct=0.350000",
		"application_lots=2000",
		"application_amount_hkd=10000000.00",
		"effective_b_head_lots=2000",
		"effective_b_head_amount_hkd=10000000.00",
		"bucket=extreme_demand:large_application:B:b_head",
		"sample_count=0",
		"rule_rate=",
		"empirical_rate=0.000000",
		"final_rate=",
		"one_lot_success_rate=",
		"guaranteed_one_lot_lots=",
		"selector_policy_version=HKIPO_ALLOCATION_SELECTOR_V0_3",
		"actual_selected_model=rule_only",
		"actual_production_model=allocation_high_capital_structural_router_v14",
	}
	for _, token := range wantTokens {
		if !strings.Contains(result.AllocationReason, token) {
			t.Fatalf("expected reason to contain %q, got %s", token, result.AllocationReason)
		}
	}
	if strings.Contains(result.AllocationReason, "1001") {
		t.Fatalf("reason must not synthesize 1001 lots: %s", result.AllocationReason)
	}
}

func TestSelectorProductionFreezeReportMetadata(t *testing.T) {
	report := EvaluateAllocationCalibration([]AllocationLadderResult{
		allocationEvaluationFixtureRow("hist", time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC), 0.020),
		allocationEvaluationFixtureRow("target", time.Date(2026, 1, 2, 0, 0, 0, 0, time.UTC), 0.018),
	})
	if report.ExternalModelName != AllocationEvaluationModelWeightedHistory {
		t.Fatalf("expected external compatible model name, got %+v", report)
	}
	if report.ActualProductionModel != AllocationEvaluationModelHighCapitalV14 {
		t.Fatalf("expected high-capital structural router actual production model, got %+v", report)
	}
	if !report.SelectorEnabled || report.SelectorPolicyVersion != AllocationSelectorPolicyVersion {
		t.Fatalf("expected selector policy metadata, got %+v", report)
	}
	if report.Models[AllocationEvaluationModelSelectorManaged].ProfitErrorHKD == report.Models[AllocationEvaluationModelWeightedHistory].ProfitErrorHKD {
		t.Fatalf("expected selector-managed production to be evaluated separately from old weighted model, got %+v", report.Models)
	}
}

func TestProductionGuardPassesWithinCurrentThresholds(t *testing.T) {
	report := AllocationCalibrationEvaluationReport{ProductionModel: AllocationEvaluationModelHighCapitalV14, Models: map[string]AllocationCalibrationEvaluationMetrics{
		AllocationEvaluationModelRuleOnly:        {Count: 10, ProfitErrorHKD: 100},
		AllocationEvaluationModelSelectorManaged: {Count: 10, ProfitErrorHKD: 100.5},
		AllocationEvaluationModelHighCapitalV14:  {Count: 10, ProfitErrorHKD: 94},
		AllocationEvaluationModelWeightedHistory: {Count: 10, ProfitErrorHKD: 200},
	}}
	report.applyProductionGuard()
	if !report.ProductionGuardPass {
		t.Fatalf("expected guard pass, got %+v", report)
	}
}

func TestProductionGuardFailsWhenSelectorExceedsRuleTolerance(t *testing.T) {
	report := AllocationCalibrationEvaluationReport{ProductionModel: AllocationEvaluationModelHighCapitalV14, Models: map[string]AllocationCalibrationEvaluationMetrics{
		AllocationEvaluationModelRuleOnly:        {Count: 10, ProfitErrorHKD: 100},
		AllocationEvaluationModelSelectorManaged: {Count: 10, ProfitErrorHKD: 102},
		AllocationEvaluationModelHighCapitalV14:  {Count: 10, ProfitErrorHKD: 98},
		AllocationEvaluationModelWeightedHistory: {Count: 10, ProfitErrorHKD: 200},
	}}
	report.applyProductionGuard()
	if report.ProductionGuardPass || !strings.Contains(report.ProductionGuardReason, "better than rule_only") {
		t.Fatalf("expected guard fail on rule tolerance, got %+v", report)
	}
}

func TestOneLotAnchorSamplesDoNotCalibrateMultiLotApplications(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                100,
		AppliedAmountHKD:           100_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		DisableBucketSelector:      true,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "hist",
				PublicSubscriptionMultiple: 200,
				OneLotSuccessRate:          0.50,
				AppliedLots:                1,
				AppliedAmountHKD:           1_000,
				ActualAllocationRate:       0.50,
				Source:                     "one_lot_success_rate",
			},
		},
	}
	result := EstimateAllocation(input)
	if result.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected multi-lot application to ignore one-lot-only historical anchors, got %+v", result)
	}
	if result.CalibrationSampleCount != 0 {
		t.Fatalf("expected no calibration samples for multi-lot target, got %+v", result)
	}
}

func TestOfficialOneLotLadderSampleDoesNotCalibrateMultiLotSmallApplication(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                100,
		AppliedAmountHKD:           100_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		DisableBucketSelector:      true,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "official-one-lot",
				PublicSubscriptionMultiple: 200,
				AppliedLots:                1,
				AppliedAmountHKD:           1_000,
				ActualAllocationRate:       0.08,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
		},
	}
	result := EstimateAllocation(input)
	if result.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected official one-lot sample not to calibrate 100-lot small application, got %+v", result)
	}
	if result.CalibrationSampleCount != 0 {
		t.Fatalf("expected no matching calibration samples, got %+v", result)
	}
}

func TestOfficialOneLotLadderSampleCanCalibrateOneLotApplication(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                1,
		AppliedAmountHKD:           1_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "official-one-lot",
				PublicSubscriptionMultiple: 200,
				AppliedLots:                1,
				AppliedAmountHKD:           1_000,
				ActualAllocationRate:       0.08,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
		},
	}
	result := EstimateAllocation(input)
	if result.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected official one-lot sample to be treated as one-lot anchor, got %+v", result)
	}
	if result.CalibrationSampleCount != 1 {
		t.Fatalf("expected one matching one-lot sample, got %+v", result)
	}
}

func TestOneLotAnchorDoesNotAffectMediumOrBGroupApplications(t *testing.T) {
	medium := EstimateAllocation(AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                600,
		AppliedAmountHKD:           600_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		OneLotSuccessRate:          0.95,
	})
	if medium.OneLotAnchoredRate != 0 {
		t.Fatalf("expected medium application to ignore one-lot anchor, got %+v", medium)
	}

	large := EstimateAllocation(AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                6000,
		AppliedAmountHKD:           6_000_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		OneLotSuccessRate:          0.95,
	})
	if large.AllocationGroup != allocationApplicationGroupB {
		t.Fatalf("expected B group, got %+v", large)
	}
	if large.OneLotAnchoredRate != 0 {
		t.Fatalf("expected B group to ignore one-lot anchor, got %+v", large)
	}
}

func TestAllocationCalibrationPrioritizesLadderHistoryOverOneLotAnchor(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                600,
		AppliedAmountHKD:           600_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		DisableBucketSelector:      true,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "one-lot",
				PublicSubscriptionMultiple: 200,
				OneLotSuccessRate:          0.50,
				AppliedLots:                1,
				AppliedAmountHKD:           1_000,
				ActualAllocationRate:       0.50,
				Source:                     AllocationLadderSourceOneLotAnchor,
			},
			{
				StockCode:                  "ladder",
				PublicSubscriptionMultiple: 200,
				AppliedLots:                600,
				AppliedAmountHKD:           600_000,
				ActualAllocationRate:       0.020,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
		},
	}
	result := EstimateAllocation(input)
	if result.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected ladder history to take priority, got %+v", result)
	}
	if result.CalibrationSampleCount != 1 {
		t.Fatalf("expected only ladder sample to match multi-lot target, got %+v", result)
	}
}

func TestAllocationCalibrationUsesOneLotAnchorForSmallOneLotOnly(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                1,
		AppliedAmountHKD:           1_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "one-lot",
				PublicSubscriptionMultiple: 200,
				OneLotSuccessRate:          0.50,
				AppliedLots:                1,
				AppliedAmountHKD:           1_000,
				ActualAllocationRate:       0.50,
				Source:                     AllocationLadderSourceOneLotAnchor,
			},
		},
	}
	result := EstimateAllocation(input)
	if result.AllocationSource != AllocationSourceResidualFallbackSelector {
		t.Fatalf("expected one-lot anchor calibration, got %+v", result)
	}
	if result.CalibrationSampleCount != 1 {
		t.Fatalf("expected one one-lot sample, got %+v", result)
	}
}

func allocationCalibrationFixtureInput(sampleCount int, empiricalRate float64) AllocationInput {
	samples := make([]AllocationCalibrationSample, 0, sampleCount)
	for i := 0; i < sampleCount; i++ {
		samples = append(samples, AllocationCalibrationSample{
			StockCode:                  "hist",
			PublicSubscriptionMultiple: 200,
			AppliedLots:                600,
			AppliedAmountHKD:           600_000,
			ActualAllocationRate:       empiricalRate,
			Source:                     "actual_allocation_rate",
		})
	}
	return AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                600,
		AppliedAmountHKD:           600_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		DisableBucketSelector:      true,
		CalibrationSamples:         samples,
	}
}
