package hkipo

import (
	"encoding/csv"
	"fmt"
	"io"
	"math"
	"strconv"
	"strings"
	"time"

	"quantsaas/internal/quant"
)

const (
	AllocationLadderSourceOfficialAllotmentResult = "official_allotment_result"
	AllocationLadderSourceManualImport            = "manual_import"
	AllocationLadderSourceTestFixture             = "test_fixture"
	AllocationLadderSourceOneLotAnchor            = "one_lot_anchor"
)

type AllocationLadderResult struct {
	StockCode                  string    `json:"stock_code"`
	StockName                  string    `json:"stock_name,omitempty"`
	ListingDate                time.Time `json:"listing_date,omitempty"`
	OfferPrice                 float64   `json:"offer_price,omitempty"`
	LotSize                    int       `json:"lot_size,omitempty"`
	PublicSubscriptionMultiple float64   `json:"public_subscription_multiple,omitempty"`
	MarginSubscriptionMultiple float64   `json:"margin_subscription_multiple,omitempty"`
	PublicOfferRatio           float64   `json:"public_offer_ratio,omitempty"`
	ClawbackRatio              float64   `json:"clawback_ratio,omitempty"`
	InitialPublicOfferShares   float64   `json:"initial_public_offer_shares,omitempty"`
	FinalPublicOfferShares     float64   `json:"final_public_offer_shares,omitempty"`
	PoolPublicOfferShares      float64   `json:"pool_public_offer_shares,omitempty"`
	PublicFinalPct             float64   `json:"public_final_pct,omitempty"`
	AllocationPool             string    `json:"allocation_pool,omitempty"`
	BPosition                  string    `json:"b_position,omitempty"`
	ApplicationLots            int       `json:"application_lots,omitempty"`
	ApplicationAmountHKD       float64   `json:"application_amount_hkd,omitempty"`
	ValidApplications          int       `json:"valid_applications,omitempty"`
	ActualAllocatedLots        float64   `json:"actual_allocated_lots,omitempty"`
	ActualAllocatedAmountHKD   float64   `json:"actual_allocated_amount_hkd,omitempty"`
	ActualAllocationRate       float64   `json:"actual_allocation_rate,omitempty"`
	BasisOfAllocation          string    `json:"basis_of_allocation,omitempty"`
	Source                     string    `json:"source,omitempty"`
	SourceNote                 string    `json:"source_note,omitempty"`
}

type AllocationLadderLoadReport struct {
	TotalRows   int      `json:"total_rows"`
	LoadedRows  int      `json:"loaded_rows"`
	SkippedRows int      `json:"skipped_rows"`
	SkipReasons []string `json:"skip_reasons,omitempty"`
}

type AllocationCalibrationCoverage struct {
	TotalLadderRows         int            `json:"total_ladder_rows"`
	UsableLadderSamples     int            `json:"usable_ladder_samples"`
	OneLotAnchorSamples     int            `json:"one_lot_anchor_samples"`
	SkippedRows             int            `json:"skipped_rows"`
	BucketCounts            map[string]int `json:"bucket_counts,omitempty"`
	DemandBucketCounts      map[string]int `json:"demand_bucket_counts,omitempty"`
	ApplicationBucketCounts map[string]int `json:"application_bucket_counts,omitempty"`
	AllocationPoolCounts    map[string]int `json:"allocation_pool_counts,omitempty"`
	BPositionCounts         map[string]int `json:"b_position_counts,omitempty"`
	LatestSampleListingDate time.Time      `json:"latest_sample_listing_date,omitempty"`
	SourceCounts            map[string]int `json:"source_counts,omitempty"`
}

func ParseAllocationLadderResultsTSV(r io.Reader) ([]AllocationLadderResult, AllocationLadderLoadReport, error) {
	reader := csv.NewReader(r)
	reader.Comma = '\t'
	reader.FieldsPerRecord = -1

	header, err := reader.Read()
	if err == io.EOF {
		return nil, AllocationLadderLoadReport{}, nil
	}
	if err != nil {
		return nil, AllocationLadderLoadReport{}, fmt.Errorf("read allocation ladder header: %w", err)
	}
	index := make(map[string]int, len(header))
	for i, column := range header {
		index[strings.TrimSpace(column)] = i
	}
	for _, required := range []string{"stock_code", "application_lots"} {
		if _, ok := index[required]; !ok {
			return nil, AllocationLadderLoadReport{}, fmt.Errorf("allocation ladder tsv missing required column %q", required)
		}
	}

	report := AllocationLadderLoadReport{}
	results := []AllocationLadderResult{}
	rowNumber := 1
	for {
		record, err := reader.Read()
		if err == io.EOF {
			break
		}
		rowNumber++
		if err != nil {
			report.SkippedRows++
			report.SkipReasons = append(report.SkipReasons, fmt.Sprintf("row %d: read tsv row: %v", rowNumber, err))
			continue
		}
		if isEmptyOrCommentTSVRow(record) {
			continue
		}
		report.TotalRows++
		result, skipReason := parseAllocationLadderRecord(index, record)
		if skipReason != "" {
			report.SkippedRows++
			report.SkipReasons = append(report.SkipReasons, fmt.Sprintf("row %d: %s", rowNumber, skipReason))
			continue
		}
		results = append(results, result)
		report.LoadedRows++
	}
	return results, report, nil
}

func BuildAllocationCalibrationSamplesFromLadders(results []AllocationLadderResult) []AllocationCalibrationSample {
	samples := make([]AllocationCalibrationSample, 0, len(results))
	for _, result := range results {
		if result.ActualAllocationRate <= 0 || result.ApplicationAmountHKD <= 0 || result.ApplicationLots <= 0 {
			continue
		}
		source := strings.TrimSpace(result.Source)
		if source == "" {
			source = AllocationLadderSourceManualImport
		}
		samples = append(samples, AllocationCalibrationSample{
			StockCode:                  result.StockCode,
			PublicSubscriptionMultiple: result.PublicSubscriptionMultiple,
			MarginSubscriptionMultiple: result.MarginSubscriptionMultiple,
			PublicOfferRatio:           result.PublicOfferRatio,
			ClawbackRatio:              result.ClawbackRatio,
			InitialPublicOfferShares:   result.InitialPublicOfferShares,
			FinalPublicOfferShares:     result.FinalPublicOfferShares,
			PoolPublicOfferShares:      result.PoolPublicOfferShares,
			PublicFinalPct:             result.PublicFinalPct,
			AllocationPool:             result.AllocationPool,
			BPosition:                  result.BPosition,
			LotSize:                    result.LotSize,
			AppliedLots:                result.ApplicationLots,
			AppliedAmountHKD:           result.ApplicationAmountHKD,
			ActualAllocationRate:       quant.ClipFloat64(result.ActualAllocationRate, allocationRateFloor, 1),
			ActualAllocatedLots:        result.ActualAllocatedLots,
			ActualAllocatedAmountHKD:   result.ActualAllocatedAmountHKD,
			BasisOfAllocation:          result.BasisOfAllocation,
			ListingDate:                result.ListingDate,
			Source:                     source,
		})
	}
	return samples
}

func BuildAllocationCalibrationCoverage(totalLadderRows, skippedRows int, samples []AllocationCalibrationSample) AllocationCalibrationCoverage {
	coverage := AllocationCalibrationCoverage{
		TotalLadderRows:         totalLadderRows,
		SkippedRows:             skippedRows,
		BucketCounts:            map[string]int{},
		DemandBucketCounts:      map[string]int{},
		ApplicationBucketCounts: map[string]int{},
		AllocationPoolCounts:    map[string]int{},
		BPositionCounts:         map[string]int{},
		SourceCounts:            map[string]int{},
	}
	for _, sample := range samples {
		source := strings.TrimSpace(sample.Source)
		if source == "" {
			source = AllocationLadderSourceManualImport
		}
		coverage.SourceCounts[source]++
		if isOneLotAnchorSample(sample) {
			coverage.OneLotAnchorSamples++
		} else if isLadderHistorySample(sample) {
			coverage.UsableLadderSamples++
		}
		bucket := AllocationCalibrationBucketForPoolPosition(
			calibrationDemandMultiple(sample.PublicSubscriptionMultiple, sample.MarginSubscriptionMultiple),
			sample.AppliedAmountHKD,
			sample.AllocationPool,
			sample.BPosition,
		)
		coverage.BucketCounts[bucket.Key]++
		coverage.DemandBucketCounts[bucket.DemandBucket]++
		coverage.ApplicationBucketCounts[bucket.ApplicationBucket]++
		coverage.AllocationPoolCounts[bucket.AllocationPool]++
		if bucket.BPosition != "" {
			coverage.BPositionCounts[bucket.BPosition]++
		}
		if !sample.ListingDate.IsZero() && (coverage.LatestSampleListingDate.IsZero() || sample.ListingDate.After(coverage.LatestSampleListingDate)) {
			coverage.LatestSampleListingDate = sample.ListingDate
		}
	}
	return coverage
}

func parseAllocationLadderRecord(index map[string]int, record []string) (AllocationLadderResult, string) {
	value := func(column string) string {
		i, ok := index[column]
		if !ok || i >= len(record) {
			return ""
		}
		return strings.TrimSpace(record[i])
	}
	parseFloat := func(column string) (float64, string) {
		parsed, err := parseOptionalFloat(value(column))
		if err != nil {
			return 0, fmt.Sprintf("%s: %v", column, err)
		}
		return parsed, ""
	}
	parseInt := func(column string) (int, string) {
		parsed, err := parseOptionalInt(value(column))
		if err != nil {
			return 0, fmt.Sprintf("%s: %v", column, err)
		}
		return parsed, ""
	}

	stockCode := value("stock_code")
	if stockCode == "" {
		return AllocationLadderResult{}, "stock_code is required"
	}
	listingDate, err := parseOptionalDate(value("listing_date"))
	if err != nil {
		return AllocationLadderResult{}, fmt.Sprintf("listing_date: %v", err)
	}
	offerPrice, reason := parseFloat("offer_price")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	lotSize, reason := parseInt("lot_size")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	applicationLots, reason := parseInt("application_lots")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	if applicationLots <= 0 {
		return AllocationLadderResult{}, "application_lots must be greater than 0"
	}
	applicationAmount, reason := parseFloat("application_amount_hkd")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	computedApplicationAmount := 0.0
	if offerPrice > 0 && lotSize > 0 {
		computedApplicationAmount = float64(applicationLots*lotSize) * offerPrice
	}
	if applicationAmount <= 0 {
		applicationAmount = computedApplicationAmount
	} else if computedApplicationAmount > 0 && !amountWithinTolerance(applicationAmount, computedApplicationAmount) {
		return AllocationLadderResult{}, fmt.Sprintf("application_amount_hkd %.2f differs from lots*lot_size*offer_price %.2f", applicationAmount, computedApplicationAmount)
	}
	if applicationAmount <= 0 {
		return AllocationLadderResult{}, "application_amount_hkd is required or computable from application_lots, lot_size, and offer_price"
	}
	validApplications, reason := parseInt("valid_applications")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	actualAllocatedLots, reason := parseFloat("actual_allocated_lots")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	actualAllocatedAmount, reason := parseFloat("actual_allocated_amount_hkd")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	actualAllocationRate, reason := parseFloat("actual_allocation_rate")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	publicMultiple, reason := parseFloat("public_subscription_multiple")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	marginMultiple, reason := parseFloat("margin_subscription_multiple")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	publicOfferRatio, reason := parseFloat("public_offer_ratio")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	clawbackRatio, reason := parseFloat("clawback_ratio")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	initialPublicOfferShares, reason := parseFloat("initial_public_offer_shares")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	finalPublicOfferShares, reason := parseFloat("final_public_offer_shares")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	poolPublicOfferShares, reason := parseFloat("pool_public_offer_shares")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	publicFinalPct, reason := parseFloat("public_final_pct")
	if reason != "" {
		return AllocationLadderResult{}, reason
	}
	if clawbackRatio <= 0 && initialPublicOfferShares > 0 && finalPublicOfferShares > 0 {
		clawbackRatio = finalPublicOfferShares / initialPublicOfferShares
	}
	if publicFinalPct <= 0 && publicOfferRatio > 0 && clawbackRatio > 0 {
		publicFinalPct = publicOfferRatio * clawbackRatio
	}
	allocationPool := normalizedAllocationPool(value("allocation_pool"), applicationAmount)
	bPosition := ""
	if allocationPool == allocationApplicationGroupB {
		bPosition = normalizedBPosition(value("b_position"))
	}
	if poolPublicOfferShares <= 0 && finalPublicOfferShares > 0 && allocationPool != "" {
		poolPublicOfferShares = finalPublicOfferShares / 2
	}

	return AllocationLadderResult{
		StockCode:                  stockCode,
		StockName:                  value("stock_name"),
		ListingDate:                listingDate,
		OfferPrice:                 offerPrice,
		LotSize:                    lotSize,
		PublicSubscriptionMultiple: publicMultiple,
		MarginSubscriptionMultiple: marginMultiple,
		PublicOfferRatio:           publicOfferRatio,
		ClawbackRatio:              clawbackRatio,
		InitialPublicOfferShares:   initialPublicOfferShares,
		FinalPublicOfferShares:     finalPublicOfferShares,
		PoolPublicOfferShares:      poolPublicOfferShares,
		PublicFinalPct:             publicFinalPct,
		AllocationPool:             allocationPool,
		BPosition:                  bPosition,
		ApplicationLots:            applicationLots,
		ApplicationAmountHKD:       applicationAmount,
		ValidApplications:          validApplications,
		ActualAllocatedLots:        actualAllocatedLots,
		ActualAllocatedAmountHKD:   actualAllocatedAmount,
		ActualAllocationRate:       actualAllocationRate,
		BasisOfAllocation:          value("basis_of_allocation"),
		Source:                     value("source"),
		SourceNote:                 value("source_note"),
	}, ""
}

func isEmptyOrCommentTSVRow(record []string) bool {
	for _, cell := range record {
		trimmed := strings.TrimSpace(cell)
		if trimmed == "" {
			continue
		}
		return strings.HasPrefix(trimmed, "#")
	}
	return true
}

func parseOptionalFloat(raw string) (float64, error) {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return 0, nil
	}
	percent := strings.HasSuffix(raw, "%")
	raw = strings.TrimSuffix(raw, "%")
	raw = strings.ReplaceAll(raw, ",", "")
	value, err := strconv.ParseFloat(raw, 64)
	if err != nil {
		return 0, err
	}
	if math.IsNaN(value) || math.IsInf(value, 0) {
		return 0, fmt.Errorf("invalid finite number %q", raw)
	}
	if percent {
		value /= 100
	}
	return value, nil
}

func parseOptionalInt(raw string) (int, error) {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return 0, nil
	}
	raw = strings.ReplaceAll(raw, ",", "")
	value, err := strconv.Atoi(raw)
	if err != nil {
		return 0, err
	}
	return value, nil
}

func parseOptionalDate(raw string) (time.Time, error) {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return time.Time{}, nil
	}
	for _, layout := range []string{"2006-01-02", time.RFC3339} {
		parsed, err := time.Parse(layout, raw)
		if err == nil {
			return parsed.UTC(), nil
		}
	}
	return time.Time{}, fmt.Errorf("unsupported date %q", raw)
}

func amountWithinTolerance(got, want float64) bool {
	tolerance := math.Max(1, math.Abs(want)*0.001)
	return math.Abs(got-want) <= tolerance
}
