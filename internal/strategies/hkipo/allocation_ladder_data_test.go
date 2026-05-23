package hkipo

import (
	"encoding/json"
	"math"
	"strings"
	"testing"
)

func TestParseAllocationLadderResultsTSVLoadsFixture(t *testing.T) {
	results, report, err := ParseAllocationLadderResultsTSV(strings.NewReader(strings.Join([]string{
		allocationLadderTestHeader(),
		"09999\tExample\t2024-01-02\t10\t100\t200\t210\t0.1\t3.5\tA\t\t100\t\t12\t1\t1000\t0.01\t1 lot\tmanual_import\tnote",
		"08888\tNoRate\t2024-01-03\t20\t50\t70\t\t0.1\t2.5\tA\t\t200\t200000\t\t\t\t\tbasis\tmanual_import\tmissing rate is allowed",
	}, "\n")))
	if err != nil {
		t.Fatalf("parse tsv: %v", err)
	}
	if report.TotalRows != 2 || report.LoadedRows != 2 || report.SkippedRows != 0 {
		t.Fatalf("unexpected report: %+v", report)
	}
	if len(results) != 2 {
		t.Fatalf("expected 2 rows, got %+v", results)
	}
	if results[0].ApplicationAmountHKD != 100_000 {
		t.Fatalf("expected computed application amount, got %+v", results[0])
	}
	if results[0].AllocationPool != allocationApplicationGroupA {
		t.Fatalf("expected allocation pool A, got %+v", results[0])
	}
	if results[0].PublicFinalPct <= 0 || results[0].ClawbackRatio != 3.5 {
		t.Fatalf("expected public final pct to be derived from offer ratio and clawback ratio, got %+v", results[0])
	}
	if results[1].ActualAllocationRate != 0 {
		t.Fatalf("expected missing actual allocation rate to stay empty, got %+v", results[1])
	}
}

func TestParseAllocationLadderResultsTSVSkipsInvalidRows(t *testing.T) {
	results, report, err := ParseAllocationLadderResultsTSV(strings.NewReader(strings.Join([]string{
		allocationLadderTestHeader(),
		"09999\tBadNumber\t2024-01-02\tbad\t100\t200\t\t0.1\t3.5\tA\t\t100\t\t\t\t\t0.01\tbasis\tmanual_import\t",
		"08888\tBadAmount\t2024-01-02\t10\t100\t200\t\t0.1\t3.5\tA\t\t100\t500000\t\t\t\t0.01\tbasis\tmanual_import\t",
		"07777\tGood\t2024-01-02\t10\t100\t200\t\t0.1\t3.5\tA\t\t100\t100000\t\t\t\t0.01\tbasis\tmanual_import\t",
	}, "\n")))
	if err != nil {
		t.Fatalf("parse tsv: %v", err)
	}
	if len(results) != 1 || results[0].StockCode != "07777" {
		t.Fatalf("expected only valid row, got %+v", results)
	}
	if report.SkippedRows != 2 || len(report.SkipReasons) != 2 {
		t.Fatalf("expected readable skip reasons, got %+v", report)
	}
}

func TestBuildAllocationCalibrationSamplesFromLadders(t *testing.T) {
	results := []AllocationLadderResult{
		{
			StockCode:                  "09999",
			OfferPrice:                 10,
			LotSize:                    100,
			PublicSubscriptionMultiple: 3000,
			PublicOfferRatio:           0.10,
			InitialPublicOfferShares:   1_000_000,
			FinalPublicOfferShares:     3_500_000,
			PoolPublicOfferShares:      1_750_000,
			AllocationPool:             allocationApplicationGroupB,
			BPosition:                  AllocationBPositionHead,
			ApplicationLots:            2000,
			ApplicationAmountHKD:       2_000_000,
			ActualAllocationRate:       0.004,
			Source:                     AllocationLadderSourceOfficialAllotmentResult,
		},
		{
			StockCode:            "08888",
			ApplicationLots:      2000,
			ApplicationAmountHKD: 2_000_000,
		},
	}
	samples := BuildAllocationCalibrationSamplesFromLadders(results)
	if len(samples) != 1 {
		t.Fatalf("expected only rows with actual allocation rate to become samples, got %+v", samples)
	}
	if samples[0].Source != AllocationLadderSourceOfficialAllotmentResult {
		t.Fatalf("expected source preserved, got %+v", samples[0])
	}
	if samples[0].ClawbackRatio != 0 || math.Abs(samplePublicFinalPct(samples[0])-0.35) > 1e-9 {
		t.Fatalf("expected final public pct to flow into calibration sample, got %+v", samples[0])
	}
	if samples[0].AllocationPool != allocationApplicationGroupB {
		t.Fatalf("expected allocation pool to flow into calibration sample, got %+v", samples[0])
	}
	if samples[0].BPosition != AllocationBPositionHead {
		t.Fatalf("expected B position to flow into calibration sample, got %+v", samples[0])
	}
	if samples[0].LotSize != 100 {
		t.Fatalf("expected lot size to flow into calibration sample for pool share weighting, got %+v", samples[0])
	}
	bucket := AllocationCalibrationBucketFor(samples[0].PublicSubscriptionMultiple, samples[0].AppliedAmountHKD)
	if bucket.ApplicationBucket != AllocationAmountLarge {
		t.Fatalf("expected large application bucket, got %+v", bucket)
	}
}

func TestAllocationCalibrationCoverageSummary(t *testing.T) {
	samples := []AllocationCalibrationSample{
		{
			PublicSubscriptionMultiple: 3000,
			AllocationPool:             allocationApplicationGroupB,
			BPosition:                  AllocationBPositionHead,
			AppliedLots:                2000,
			AppliedAmountHKD:           2_000_000,
			ActualAllocationRate:       0.004,
			Source:                     AllocationLadderSourceOfficialAllotmentResult,
		},
		{
			PublicSubscriptionMultiple: 30,
			AppliedLots:                1,
			AppliedAmountHKD:           5_000,
			ActualAllocationRate:       0.1,
			OneLotSuccessRate:          0.1,
			Source:                     AllocationLadderSourceOneLotAnchor,
		},
	}
	coverage := BuildAllocationCalibrationCoverage(3, 1, samples)
	if coverage.TotalLadderRows != 3 || coverage.SkippedRows != 1 {
		t.Fatalf("unexpected total/skipped coverage: %+v", coverage)
	}
	if coverage.UsableLadderSamples != 1 || coverage.OneLotAnchorSamples != 1 {
		t.Fatalf("unexpected sample coverage: %+v", coverage)
	}
	if coverage.BucketCounts[AllocationDemandExtreme+":"+AllocationAmountLarge+":"+allocationApplicationGroupB+":"+AllocationBPositionHead] != 1 {
		t.Fatalf("expected extreme/large bucket count, got %+v", coverage.BucketCounts)
	}
	if coverage.SourceCounts[AllocationLadderSourceOfficialAllotmentResult] != 1 {
		t.Fatalf("expected source count, got %+v", coverage.SourceCounts)
	}
}

func TestApplicationAmountTolerance(t *testing.T) {
	results, report, err := ParseAllocationLadderResultsTSV(strings.NewReader(strings.Join([]string{
		allocationLadderTestHeader(),
		"09999\tCloseAmount\t2024-01-02\t10\t100\t200\t\t0.1\t3.5\tA\t\t100\t100050\t\t\t\t0.01\tbasis\tmanual_import\t",
	}, "\n")))
	if err != nil {
		t.Fatalf("parse tsv: %v", err)
	}
	if len(results) != 1 || report.SkippedRows != 0 {
		t.Fatalf("expected tolerance to allow small amount difference, results=%+v report=%+v", results, report)
	}
	if math.Abs(results[0].ApplicationAmountHKD-100050) > 1e-9 {
		t.Fatalf("expected original in-tolerance amount preserved, got %+v", results[0])
	}
}

func TestAllocationLadderDataQualityEmptyTemplate(t *testing.T) {
	report, _, err := ValidateAllocationLadderDataTSV(strings.NewReader(allocationLadderTestHeader() + "\n"))
	if err != nil {
		t.Fatalf("validate empty template: %v", err)
	}
	if report.TotalRows != 0 || report.UsableRows != 0 || report.InvalidRows != 0 {
		t.Fatalf("expected empty template to pass with no usable rows, got %+v", report)
	}
	if report.MediumApplicationSamples != 0 || report.LargeApplicationSamples != 0 {
		t.Fatalf("expected no medium/large coverage, got %+v", report)
	}
}

func TestAllocationLadderDataQualityFixtureAndReports(t *testing.T) {
	report, _, err := ValidateAllocationLadderDataTSV(strings.NewReader(strings.Join([]string{
		allocationLadderTestHeader(),
		"09999\tMedium\t2024-01-02\t10\t100\t3000\t3000\t0.1\t3.5\tA\t\t1000\t1000000\t10\t10\t10000\t0.01\tbasis\tofficial_allotment_result\t",
		"08888\tLarge\t2024-01-03\t10\t100\t3000\t3000\t0.1\t3.5\tB\tb_head\t2000\t2000000\t10\t8\t8000\t0.004\tbasis\tmanual_import\t",
	}, "\n")))
	if err != nil {
		t.Fatalf("validate fixture: %v", err)
	}
	if report.UsableRows != 2 || report.MediumApplicationSamples != 1 || report.LargeApplicationSamples != 1 {
		t.Fatalf("unexpected usable coverage: %+v", report)
	}
	if report.ExtremeDemandLargeSamples != 1 {
		t.Fatalf("expected extreme demand large coverage, got %+v", report)
	}
	if report.BPositionCounts[AllocationBPositionHead] != 1 {
		t.Fatalf("expected B-head coverage, got %+v", report.BPositionCounts)
	}
	md := RenderAllocationLadderDataQualityMarkdown(report)
	if !strings.Contains(md, "## Medium / Large Coverage") || !strings.Contains(md, "extreme_demand:large_application:B:b_head: 1") {
		t.Fatalf("markdown report missing expected sections:\n%s", md)
	}
	if _, err := json.MarshalIndent(report, "", "  "); err != nil {
		t.Fatalf("json summary should marshal: %v", err)
	}
}

func TestAllocationLadderDataQualityWarnings(t *testing.T) {
	report, _, err := ValidateAllocationLadderDataTSV(strings.NewReader(strings.Join([]string{
		allocationLadderTestHeader(),
		"09999\tBadAmount\t2024-01-02\t10\t100\t200\t200\t0.1\t3.5\tA\t\t100\t500000\t10\t1\t1000\t0.01\tbasis\tmanual_import\t",
		"08888\tMissingRate\t2024-01-02\t10\t100\t200\t200\t0.1\t3.5\tA\t\t100\t100000\t10\t\t\t\tbasis\tmanual_import\t",
		"07777\tBadSource\t2024-01-02\t10\t100\t200\t200\t0.1\t3.5\tA\t\t100\t100000\t10\t1\t1000\t0.01\tbasis\tbad_source\t",
		"06666\tBadRate\t2024-01-02\t10\t100\t200\t200\t0.1\t3.5\tA\t\t100\t100000\t10\t1\t1000\t1.5\tbasis\tmanual_import\t",
	}, "\n")))
	if err != nil {
		t.Fatalf("validate warnings fixture: %v", err)
	}
	if report.UsableRows != 0 {
		t.Fatalf("expected no usable rows, got %+v", report)
	}
	if report.InvalidRows != 3 {
		t.Fatalf("expected bad amount, bad source, and bad rate invalid rows, got %+v", report)
	}
	if report.RowsWithoutActualAllocationRate != 1 {
		t.Fatalf("expected missing allocation rate to be skipped but not invalid, got %+v", report)
	}
	for _, key := range []string{"invalid_application_amount_hkd", "missing_actual_allocation_rate", "invalid_source", "invalid_actual_allocation_rate"} {
		if report.SkipReasonCounts[key] == 0 {
			t.Fatalf("expected skip reason %s in %+v", key, report.SkipReasonCounts)
		}
	}
}

func allocationLadderTestHeader() string {
	return "stock_code\tstock_name\tlisting_date\toffer_price\tlot_size\tpublic_subscription_multiple\tmargin_subscription_multiple\tpublic_offer_ratio\tclawback_ratio\tallocation_pool\tb_position\tapplication_lots\tapplication_amount_hkd\tvalid_applications\tactual_allocated_lots\tactual_allocated_amount_hkd\tactual_allocation_rate\tbasis_of_allocation\tsource\tsource_note\tinitial_public_offer_shares\tfinal_public_offer_shares\tpool_public_offer_shares\tpublic_final_pct"
}
