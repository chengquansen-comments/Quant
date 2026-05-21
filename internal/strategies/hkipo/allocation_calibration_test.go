package hkipo

import (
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
		{multiple: 10, want: AllocationDemandLow},
		{multiple: 30, want: AllocationDemandMid},
		{multiple: 70, want: AllocationDemandHigh},
		{multiple: 200, want: AllocationDemandExtreme},
	}
	for _, tc := range cases {
		got := AllocationCalibrationBucketFor(tc.multiple, 100_000)
		if got.DemandBucket != tc.want {
			t.Fatalf("multiple %.0f expected %s, got %+v", tc.multiple, tc.want, got)
		}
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
	got := effectiveBHeadLots(tiers, 50, 100)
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
	want := 0.020*0.45 + 0.004*(1-0.45)
	if math.Abs(result.FinalRate-want) > 1e-9 {
		t.Fatalf("expected shrinkage formula %.6f, got %+v", want, result)
	}

	high := allocationCalibrationFixtureInput(12, 2.0)
	highResult := CalibrateAllocationRate(high, 0.90)
	if highResult.FinalRate > 1 {
		t.Fatalf("expected clipped high rate, got %+v", highResult)
	}

	low := allocationCalibrationFixtureInput(12, 0.000001)
	lowResult := CalibrateAllocationRate(low, 0.001)
	if lowResult.FinalRate < 0.001 {
		t.Fatalf("expected clipped low rate, got %+v", lowResult)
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
	if result.AllocationSource != AllocationSourceRuleFallback {
		t.Fatalf("expected rule fallback source, got %+v", result)
	}
}

func TestEstimateAllocationUsesHistoryCalibration(t *testing.T) {
	result := EstimateAllocation(allocationCalibrationFixtureInput(3, 0.020))
	want := 0.020*0.45 + result.RuleAllocationRate*(1-0.45)
	if result.AllocationSource != AllocationSourceCalibratedLadder {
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

func TestAllocationReasonContainsStandardFields(t *testing.T) {
	result := EstimateAllocation(AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              50,
		LotSize:                    100,
		AppliedLots:                2000,
		AppliedAmountHKD:           10_000_000,
		ApplicationLotTiers:        []int{1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1000, 2000},
		PublicSubscriptionMultiple: 200,
		ListingDate:                time.Date(2025, 8, 4, 0, 0, 0, 0, time.UTC),
		Mechanism:                  allocationMechanismA,
	})
	if result.AllocationGroup != allocationApplicationGroupB {
		t.Fatalf("expected B group, got %+v", result)
	}
	wantTokens := []string{
		"source=rule_fallback",
		"confidence=low",
		"group=B",
		"regime=mechanism_a",
		"public_final_pct=0.350000",
		"application_lots=2000",
		"application_amount_hkd=10000000.00",
		"effective_b_head_lots=2000",
		"effective_b_head_amount_hkd=10000000.00",
		"bucket=extreme_demand:large_application",
		"sample_count=0",
		"rule_rate=",
		"empirical_rate=0.000000",
		"final_rate=",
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

func TestOneLotAnchorSamplesDoNotCalibrateMultiLotApplications(t *testing.T) {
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
				OneLotSuccessRate:          0.50,
				AppliedLots:                1,
				AppliedAmountHKD:           1_000,
				ActualAllocationRate:       0.50,
				Source:                     "one_lot_success_rate",
			},
		},
	}
	result := EstimateAllocation(input)
	if result.AllocationSource != AllocationSourceRuleFallback {
		t.Fatalf("expected multi-lot application to ignore one-lot-only historical anchors, got %+v", result)
	}
	if result.CalibrationSampleCount != 0 {
		t.Fatalf("expected no calibration samples for multi-lot target, got %+v", result)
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
		AppliedLots:                100,
		AppliedAmountHKD:           100_000,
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
			{
				StockCode:                  "ladder",
				PublicSubscriptionMultiple: 200,
				AppliedLots:                100,
				AppliedAmountHKD:           100_000,
				ActualAllocationRate:       0.020,
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
		},
	}
	result := EstimateAllocation(input)
	if result.AllocationSource != AllocationSourceCalibratedLadder {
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
	if result.AllocationSource != AllocationSourceCalibratedOneLotAnchor {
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
			AppliedLots:                100,
			AppliedAmountHKD:           100_000,
			ActualAllocationRate:       empiricalRate,
			Source:                     "actual_allocation_rate",
		})
	}
	return AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                100,
		AppliedAmountHKD:           100_000,
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		CalibrationSamples:         samples,
	}
}
