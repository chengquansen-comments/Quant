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
	})
	want := 0.10 * 3.5 / 200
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
	for _, token := range []string{"bucket=", "sample_count=3", "rule_rate=", "empirical_rate=", "final_rate="} {
		if !strings.Contains(result.AllocationReason, token) {
			t.Fatalf("expected reason to contain %q, got %s", token, result.AllocationReason)
		}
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
