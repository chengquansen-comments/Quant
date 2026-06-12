package hkipo

import (
	"strings"
	"testing"
	"time"
)

func TestEvaluateAllocationCalibrationAvoidsFutureSamples(t *testing.T) {
	results := []AllocationLadderResult{
		allocationEvaluationFixtureRow("future", time.Date(2026, 1, 2, 0, 0, 0, 0, time.UTC), 0.020),
		allocationEvaluationFixtureRow("target", time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC), 0.010),
	}

	report := EvaluateAllocationCalibration(results)
	if report.EvaluatedRows != 2 {
		t.Fatalf("expected two evaluated rows, got %+v", report)
	}
	bucketEmpirical := report.Segments["bucket"]["extreme_demand:small_application:A"].Models[AllocationEvaluationModelBucketEmpirical]
	if bucketEmpirical.CalibratedCount != 1 || bucketEmpirical.RuleFallbackCount != 1 {
		t.Fatalf("expected first row to fall back and second row to calibrate from past only, got %+v", bucketEmpirical)
	}
}

func TestEvaluateAllocationCalibrationComparesModelFamilies(t *testing.T) {
	results := []AllocationLadderResult{
		allocationEvaluationFixtureRow("hist", time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC), 0.020),
		allocationEvaluationFixtureRow("target", time.Date(2026, 1, 2, 0, 0, 0, 0, time.UTC), 0.018),
	}

	report := EvaluateAllocationCalibration(results)
	for _, model := range []string{
		AllocationEvaluationModelRuleOnly,
		AllocationEvaluationModelBucketEmpirical,
		AllocationEvaluationModelWeightedHistory,
		AllocationEvaluationModelWeightedV2,
		AllocationEvaluationModelWeightedV3,
	} {
		if report.Models[model].Count != 2 {
			t.Fatalf("expected model %s to cover both rows, got %+v", model, report.Models[model])
		}
	}
	if report.Models[AllocationEvaluationModelBucketEmpirical].CalibratedCount != 1 {
		t.Fatalf("expected bucket empirical to calibrate second row only, got %+v", report.Models[AllocationEvaluationModelBucketEmpirical])
	}
	if report.Models[AllocationEvaluationModelWeightedHistory].CalibratedCount+report.Models[AllocationEvaluationModelWeightedHistory].RuleFallbackCount != 2 {
		t.Fatalf("expected weighted history production model to account for both rows, got %+v", report.Models[AllocationEvaluationModelWeightedHistory])
	}
	if report.BestModel == "" || report.ProductionModel != AllocationEvaluationModelHighCapitalV14 {
		t.Fatalf("expected best/production model summary, got %+v", report)
	}
	if report.BestClippedMAPE <= 0 || report.BestProfitErrorHKD <= 0 {
		t.Fatalf("expected clipped MAPE and profit error to drive best summary, got %+v", report)
	}
	if report.BucketTuningRecommendations == nil {
		t.Fatalf("expected bucket tuning recommendations to be initialized, got nil")
	}
	md := RenderAllocationCalibrationEvaluationMarkdown(report)
	for _, token := range []string{"best_model", "primary_metric: amount_weighted_abs_error", "profit_error_hkd", "production_model", "rule_only", "bucket_empirical", "weighted_ladder_history", "residual_surface_production", "allocation_high_capital_structural_router_v14", "allocation_exposure_router", "allocation_b_curve_expert", "weighted_ladder_history_v2", "weighted_ladder_history_v3", "By demand"} {
		if !strings.Contains(md, token) {
			t.Fatalf("expected markdown to contain %q:\n%s", token, md)
		}
	}
}

func TestAllocationEvaluationUsesClippedMAPEAndProfitError(t *testing.T) {
	actual := 0.00000001
	predicted := 0.02000001
	mape := clippedAllocationMAPE(predicted, actual)
	if mape != allocationEvaluationMAPEClip {
		t.Fatalf("expected clipped MAPE %.2f, got %.8f", allocationEvaluationMAPEClip, mape)
	}
	result := allocationEvaluationFixtureRow("profit", time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC), actual)
	result.ApplicationAmountHKD = 1_000_000
	profitError := allocationProfitErrorHKD(predicted, actual, result, 0, false)
	if profitError < 19_999.99 || profitError > 20_000.01 {
		t.Fatalf("expected HKD profit/exposure error 20000, got %.2f", profitError)
	}
	pnlError := allocationProfitErrorHKD(predicted, actual, result, 0.25, true)
	if pnlError < 4_999.99 || pnlError > 5_000.01 {
		t.Fatalf("expected true PnL error 5000, got %.2f", pnlError)
	}
	report := EvaluateAllocationCalibrationWithReturns([]AllocationLadderResult{result}, []AllocationEvaluationReturnSample{{
		StockCode:     result.StockCode,
		Day1ReturnPct: 0.25,
	}})
	if report.ProfitErrorDay1ReturnRows != 1 || report.ProfitErrorFallbackRows != 0 || !report.ProfitErrorUsesDay1Return {
		t.Fatalf("expected profit error to use joined day-1 return, got %+v", report)
	}
}

func TestEvaluateAllocationCalibrationBucketTuningRecommendations(t *testing.T) {
	results := []AllocationLadderResult{}
	for day := 1; day <= 25; day++ {
		results = append(results, allocationEvaluationFixtureRow(
			"stock",
			time.Date(2026, 1, day, 0, 0, 0, 0, time.UTC),
			0.020,
		))
	}

	report := EvaluateAllocationCalibration(results)
	if len(report.BucketTuningRecommendations) == 0 {
		t.Fatalf("expected at least one bucket tuning recommendation, got %+v", report)
	}
	md := RenderAllocationCalibrationEvaluationMarkdown(report)
	if !strings.Contains(md, "Bucket Tuning Recommendations") {
		t.Fatalf("expected markdown to include bucket tuning section:\n%s", md)
	}
	for _, item := range report.BucketTuningRecommendations {
		if item.Count < 20 {
			t.Fatalf("bucket tuning should only include sufficiently covered buckets, got %+v", item)
		}
	}
}

func allocationEvaluationFixtureRow(stockCode string, listingDate time.Time, actualRate float64) AllocationLadderResult {
	return AllocationLadderResult{
		StockCode:                  stockCode,
		StockName:                  stockCode,
		ListingDate:                listingDate,
		OfferPrice:                 10,
		LotSize:                    100,
		PublicSubscriptionMultiple: 3000,
		PublicOfferRatio:           0.10,
		ClawbackRatio:              3.5,
		AllocationPool:             allocationApplicationGroupA,
		ApplicationLots:            100,
		ApplicationAmountHKD:       100_000,
		ValidApplications:          100,
		ActualAllocationRate:       actualRate,
		Source:                     AllocationLadderSourceOfficialAllotmentResult,
	}
}
