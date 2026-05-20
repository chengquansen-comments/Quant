package hkipo

import (
	"math"
	"testing"
)

func TestEstimateAllocationScenariosStayBounded(t *testing.T) {
	for _, multiple := range []float64{700, 200, 250} {
		result := EstimateAllocation(AllocationInput{
			StockCode:                  "test",
			OfferPriceHKD:              10,
			LotSize:                    100,
			AppliedLots:                1000,
			AppliedAmountHKD:           1_000_000,
			PublicSubscriptionMultiple: multiple,
			PublicOfferRatio:           0.10,
			HasRealLadder:              true,
		})
		if result.ExpectedAllocationRate < 0.001 || result.ExpectedAllocationRate > 1 {
			t.Fatalf("expected bounded allocation rate for %.0fx, got %.6f", multiple, result.ExpectedAllocationRate)
		}
		if result.FinalAllocationRate != result.ExpectedAllocationRate {
			t.Fatalf("expected final and expected rates to match, got %+v", result)
		}
	}
}

func TestEstimateAllocationUsesOneLotAnchor(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                10,
		AppliedAmountHKD:           10_000,
		PublicSubscriptionMultiple: 100,
		PublicOfferRatio:           0.10,
		OneLotSuccessRate:          0.50,
		HasRealLadder:              true,
	}
	result := EstimateAllocation(input)
	expectedOneLotRate := 0.50 * 1_000 / 10_000
	expectedBaseRate := 0.10 * 3.5 / 100

	if math.Abs(result.OneLotAnchoredRate-expectedOneLotRate) > 1e-9 {
		t.Fatalf("expected one-lot anchored rate %.6f, got %.6f", expectedOneLotRate, result.OneLotAnchoredRate)
	}
	if math.Abs(result.BaseAllocationRate-expectedBaseRate) > 1e-9 {
		t.Fatalf("expected base rate %.6f, got %.6f", expectedBaseRate, result.BaseAllocationRate)
	}
	if result.FinalAllocationRate != math.Max(result.BaseAllocationRate, result.OneLotAnchoredRate) {
		t.Fatalf("expected final=max(base, one-lot), got %+v", result)
	}
}
