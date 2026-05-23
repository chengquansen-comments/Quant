package hkipo

import (
	"math"
	"strings"
	"testing"
	"time"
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
		if result.ExpectedAllocationRate < allocationRateFloor || result.ExpectedAllocationRate > 1 {
			t.Fatalf("expected bounded allocation rate for %.0fx, got %.6f", multiple, result.ExpectedAllocationRate)
		}
		if result.FinalAllocationRate != result.ExpectedAllocationRate {
			t.Fatalf("expected final and expected rates to match, got %+v", result)
		}
	}
}

func TestEstimateAllocationExtremeBGroupCanStayBelowOldFloor(t *testing.T) {
	result := EstimateAllocation(AllocationInput{
		StockCode:                  "03310",
		OfferPriceHKD:              20.81,
		LotSize:                    200,
		AppliedLots:                2000,
		AppliedAmountHKD:           8_324_000,
		ApplicationLotTiers:        []int{1, 2, 5, 10, 100, 1000, 2000},
		PublicSubscriptionMultiple: 2015,
		ListingDate:                time.Date(2026, 5, 27, 0, 0, 0, 0, time.UTC),
		Mechanism:                  allocationMechanismA,
		HasRealLadder:              true,
	})
	want := 0.35 / (2015 * 1.5) * 0.9
	if math.Abs(result.ExpectedAllocationRate-want) > 1e-9 {
		t.Fatalf("expected extreme B group rate %.9f, got %+v", want, result)
	}
	if result.ExpectedAllocationRate >= 0.001 {
		t.Fatalf("expected extreme B group rate below old 0.1%% floor, got %+v", result)
	}
}

func TestEstimateAllocationExposesBHeadAndTopHeadStructure(t *testing.T) {
	result := EstimateAllocation(AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              50,
		OfferSizeHKD:               1_000_000_000,
		LotSize:                    100,
		AppliedLots:                2000,
		AppliedAmountHKD:           10_000_000,
		ApplicationLotTiers:        []int{1, 1000, 1500, 2000, 2500, 3000, 3500, 4000},
		PublicSubscriptionMultiple: 200,
		PublicOfferRatio:           0.10,
		ListingDate:                time.Date(2026, 5, 27, 0, 0, 0, 0, time.UTC),
		Mechanism:                  allocationMechanismA,
		HasRealLadder:              true,
	})
	if result.AllocationGroup != allocationApplicationGroupB {
		t.Fatalf("expected B group, got %+v", result)
	}
	if result.EffectiveBHeadLots != 2000 {
		t.Fatalf("expected effective B head to use valid 2000-lot tier, got %+v", result)
	}
	if result.EffectiveBHeadAmountHKD != 10_000_000 {
		t.Fatalf("expected effective B head amount 10m, got %+v", result)
	}
	if result.TopHeadLotsCap != 10_000 {
		t.Fatalf("expected top-head cap to be 10,000 lots, got %+v", result)
	}
	if result.TopHeadAmountHKD != 50_000_000 {
		t.Fatalf("expected top-head amount 50m, got %+v", result)
	}
	if result.AllocationLadderStructure.TopHeadPctOfInitialHKOffer != topHeadPctOfInitialHKOffer {
		t.Fatalf("expected top-head pct %.2f, got %+v", topHeadPctOfInitialHKOffer, result)
	}
	for _, token := range []string{
		"effective_b_head_lots=2000",
		"top_head_pct_of_initial_hk_offer=0.500000",
		"top_head_lots_cap=10000",
		"top_head_amount_hkd=50000000.00",
	} {
		if !strings.Contains(result.AllocationReason, token) {
			t.Fatalf("expected reason to contain %q, got %s", token, result.AllocationReason)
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
	if result.OneLotSuccessRate != 0.50 {
		t.Fatalf("expected one-lot success rate to be exposed, got %+v", result)
	}
	if result.GuaranteedOneLotLots != 0 {
		t.Fatalf("one-lot anchor should not be treated as guaranteed allocation, got %+v", result)
	}
	if !strings.Contains(result.AllocationReason, "one_lot_success_rate=0.500000") {
		t.Fatalf("expected reason to expose one-lot success rate, got %s", result.AllocationReason)
	}
}

func TestEstimateAllocationExposesConfirmedGuaranteedOneLotTier(t *testing.T) {
	input := AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                200,
		AppliedAmountHKD:           200_000,
		PublicSubscriptionMultiple: 300,
		PublicOfferRatio:           0.10,
		CalibrationSamples: []AllocationCalibrationSample{
			{
				StockCode:                  "9999",
				PublicSubscriptionMultiple: 300,
				AppliedLots:                100,
				AppliedAmountHKD:           100_000,
				ActualAllocatedLots:        0.8,
				ActualAllocationRate:       0.008,
				BasisOfAllocation:          "80 out of 100 applicants to receive 100 Shares",
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
			{
				StockCode:                  "9999",
				PublicSubscriptionMultiple: 300,
				AppliedLots:                250,
				AppliedAmountHKD:           250_000,
				ActualAllocatedLots:        1,
				ActualAllocationRate:       0.004,
				BasisOfAllocation:          "100 Shares",
				Source:                     AllocationLadderSourceOfficialAllotmentResult,
			},
		},
	}

	result := EstimateAllocation(input)
	if result.GuaranteedOneLotLots != 250 {
		t.Fatalf("expected confirmed guaranteed-one-lot tier at 250 lots, got %+v", result)
	}
	if result.GuaranteedOneLotAmountHKD != 250_000 {
		t.Fatalf("expected guaranteed-one-lot amount to flow through, got %+v", result)
	}
	if result.LotsToGuaranteedOneLot != 50 {
		t.Fatalf("expected 50 lots to guaranteed-one-lot tier, got %+v", result)
	}
}

func TestEstimateAllocationPredictsGuaranteedOneLotTierFromValidLadder(t *testing.T) {
	result := EstimateAllocation(AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                50,
		AppliedAmountHKD:           50_000,
		ApplicationLotTiers:        []int{1, 50, 100, 200},
		PublicSubscriptionMultiple: 10,
		PublicOfferRatio:           0.10,
		HasRealLadder:              true,
	})
	if result.GuaranteedOneLotLots != 100 {
		t.Fatalf("expected predicted guaranteed-one-lot tier at 100 lots, got %+v", result)
	}
	if result.GuaranteedOneLotSource != "predicted_allocation_logic" {
		t.Fatalf("expected predicted allocation logic source, got %+v", result)
	}
	if result.LotsToGuaranteedOneLot != 50 {
		t.Fatalf("expected 50 lots to predicted guaranteed-one-lot tier, got %+v", result)
	}
	if !strings.Contains(result.AllocationReason, "guaranteed_one_lot_source=predicted_allocation_logic") {
		t.Fatalf("expected allocation reason to expose predicted guaranteed-one-lot source, got %s", result.AllocationReason)
	}
}

func TestEstimateAllocationDoesNotInventGuaranteedOneLotWhenLadderNeverReachesOneLot(t *testing.T) {
	result := EstimateAllocation(AllocationInput{
		StockCode:                  "9999",
		OfferPriceHKD:              10,
		LotSize:                    100,
		AppliedLots:                100,
		AppliedAmountHKD:           100_000,
		ApplicationLotTiers:        []int{1, 50, 100, 200},
		PublicSubscriptionMultiple: 3000,
		PublicOfferRatio:           0.10,
		HasRealLadder:              true,
	})
	if result.GuaranteedOneLotLots != 0 {
		t.Fatalf("expected no predicted guaranteed-one-lot tier, got %+v", result)
	}
	if result.GuaranteedOneLotSource != "not_available" {
		t.Fatalf("expected not_available source, got %+v", result)
	}
}
