package hkipo

import (
	"math"
	"strings"
	"testing"
)

func TestParseAllocationLadderResultsTSVLoadsFixture(t *testing.T) {
	results, report, err := ParseAllocationLadderResultsTSV(strings.NewReader(strings.Join([]string{
		allocationLadderTestHeader(),
		"09999\tExample\t2024-01-02\t10\t100\t200\t210\t0.1\t3.5\t100\t\t12\t1\t1000\t0.01\t1 lot\tmanual_import\tnote",
		"08888\tNoRate\t2024-01-03\t20\t50\t70\t\t0.1\t2.5\t200\t200000\t\t\t\t\tbasis\tmanual_import\tmissing rate is allowed",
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
	if results[1].ActualAllocationRate != 0 {
		t.Fatalf("expected missing actual allocation rate to stay empty, got %+v", results[1])
	}
}

func TestParseAllocationLadderResultsTSVSkipsInvalidRows(t *testing.T) {
	results, report, err := ParseAllocationLadderResultsTSV(strings.NewReader(strings.Join([]string{
		allocationLadderTestHeader(),
		"09999\tBadNumber\t2024-01-02\tbad\t100\t200\t\t0.1\t3.5\t100\t\t\t\t\t0.01\tbasis\tmanual_import\t",
		"08888\tBadAmount\t2024-01-02\t10\t100\t200\t\t0.1\t3.5\t100\t500000\t\t\t\t0.01\tbasis\tmanual_import\t",
		"07777\tGood\t2024-01-02\t10\t100\t200\t\t0.1\t3.5\t100\t100000\t\t\t\t0.01\tbasis\tmanual_import\t",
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
			PublicSubscriptionMultiple: 200,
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
	bucket := AllocationCalibrationBucketFor(samples[0].PublicSubscriptionMultiple, samples[0].AppliedAmountHKD)
	if bucket.ApplicationBucket != AllocationAmountLarge {
		t.Fatalf("expected large application bucket, got %+v", bucket)
	}
}

func TestAllocationCalibrationCoverageSummary(t *testing.T) {
	samples := []AllocationCalibrationSample{
		{
			PublicSubscriptionMultiple: 200,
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
	if coverage.BucketCounts[AllocationDemandExtreme+":"+AllocationAmountLarge] != 1 {
		t.Fatalf("expected extreme/large bucket count, got %+v", coverage.BucketCounts)
	}
	if coverage.SourceCounts[AllocationLadderSourceOfficialAllotmentResult] != 1 {
		t.Fatalf("expected source count, got %+v", coverage.SourceCounts)
	}
}

func TestApplicationAmountTolerance(t *testing.T) {
	results, report, err := ParseAllocationLadderResultsTSV(strings.NewReader(strings.Join([]string{
		allocationLadderTestHeader(),
		"09999\tCloseAmount\t2024-01-02\t10\t100\t200\t\t0.1\t3.5\t100\t100050\t\t\t\t0.01\tbasis\tmanual_import\t",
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

func allocationLadderTestHeader() string {
	return "stock_code\tstock_name\tlisting_date\toffer_price\tlot_size\tpublic_subscription_multiple\tmargin_subscription_multiple\tpublic_offer_ratio\tclawback_ratio\tapplication_lots\tapplication_amount_hkd\tvalid_applications\tactual_allocated_lots\tactual_allocated_amount_hkd\tactual_allocation_rate\tbasis_of_allocation\tsource\tsource_note"
}
