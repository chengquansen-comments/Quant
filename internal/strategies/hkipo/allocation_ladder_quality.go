package hkipo

import (
	"fmt"
	"io"
	"sort"
	"strings"
	"time"
)

type AllocationLadderDataQualityReport struct {
	TotalRows                       int            `json:"total_rows"`
	UsableRows                      int            `json:"usable_rows"`
	SkippedRows                     int            `json:"skipped_rows"`
	InvalidRows                     int            `json:"invalid_rows"`
	BucketCounts                    map[string]int `json:"bucket_counts"`
	SourceCounts                    map[string]int `json:"source_counts"`
	DemandBucketCounts              map[string]int `json:"demand_bucket_counts"`
	ApplicationBucketCounts         map[string]int `json:"application_bucket_counts"`
	AllocationPoolCounts            map[string]int `json:"allocation_pool_counts"`
	BPositionCounts                 map[string]int `json:"b_position_counts"`
	StockSampleCounts               map[string]int `json:"stock_sample_counts"`
	SkipReasonCounts                map[string]int `json:"skip_reason_counts"`
	LatestListingDate               string         `json:"latest_listing_date,omitempty"`
	MediumApplicationSamples        int            `json:"medium_application_samples"`
	LargeApplicationSamples         int            `json:"large_application_samples"`
	ExtremeDemandLargeSamples       int            `json:"extreme_demand_large_application_samples"`
	Warnings                        []string       `json:"warnings"`
	Recommendations                 []string       `json:"recommendations"`
	TotalParsedRows                 int            `json:"total_parsed_rows"`
	RowsWithoutActualAllocationRate int            `json:"rows_without_actual_allocation_rate"`
}

func ValidateAllocationLadderDataTSV(r io.Reader) (AllocationLadderDataQualityReport, []AllocationLadderResult, error) {
	results, loadReport, err := ParseAllocationLadderResultsTSV(r)
	if err != nil {
		return AllocationLadderDataQualityReport{}, nil, err
	}
	report := BuildAllocationLadderDataQualityReport(results, loadReport)
	return report, results, nil
}

func BuildAllocationLadderDataQualityReport(results []AllocationLadderResult, loadReport AllocationLadderLoadReport) AllocationLadderDataQualityReport {
	report := AllocationLadderDataQualityReport{
		TotalRows:               loadReport.TotalRows,
		SkippedRows:             loadReport.SkippedRows,
		InvalidRows:             loadReport.SkippedRows,
		BucketCounts:            map[string]int{},
		SourceCounts:            map[string]int{},
		DemandBucketCounts:      map[string]int{},
		ApplicationBucketCounts: map[string]int{},
		AllocationPoolCounts:    map[string]int{},
		BPositionCounts:         map[string]int{},
		StockSampleCounts:       map[string]int{},
		SkipReasonCounts:        map[string]int{},
		Warnings:                []string{},
		Recommendations:         []string{},
		TotalParsedRows:         len(results),
	}
	for _, reason := range loadReport.SkipReasons {
		report.Warnings = append(report.Warnings, reason)
		report.SkipReasonCounts[classifyAllocationLadderSkipReason(reason)]++
	}

	var latest time.Time
	for _, result := range results {
		source := normalizedAllocationLadderSource(result.Source)
		report.SourceCounts[source]++
		if result.StockCode == "" {
			report.InvalidRows++
			report.SkippedRows++
			report.SkipReasonCounts["missing_stock_code"]++
			report.Warnings = append(report.Warnings, "stock_code is required")
			continue
		}
		if !isValidAllocationLadderSource(source) {
			report.InvalidRows++
			report.SkippedRows++
			report.SkipReasonCounts["invalid_source"]++
			report.Warnings = append(report.Warnings, fmt.Sprintf("%s: invalid source %q", result.StockCode, result.Source))
			continue
		}
		if result.ActualAllocationRate < 0 || result.ActualAllocationRate > 1 {
			report.InvalidRows++
			report.SkippedRows++
			report.SkipReasonCounts["invalid_actual_allocation_rate"]++
			report.Warnings = append(report.Warnings, fmt.Sprintf("%s: actual_allocation_rate %.6f outside [0,1]", result.StockCode, result.ActualAllocationRate))
			continue
		}
		if result.ActualAllocationRate <= 0 {
			report.RowsWithoutActualAllocationRate++
			report.SkippedRows++
			report.SkipReasonCounts["missing_actual_allocation_rate"]++
			report.Warnings = append(report.Warnings, fmt.Sprintf("%s: actual_allocation_rate missing, row kept for future display but not usable for calibration", result.StockCode))
			continue
		}
		bucket := AllocationCalibrationBucketForPoolPosition(
			calibrationDemandMultiple(result.PublicSubscriptionMultiple, result.MarginSubscriptionMultiple),
			result.ApplicationAmountHKD,
			result.AllocationPool,
			result.BPosition,
		)
		report.BucketCounts[bucket.Key]++
		report.DemandBucketCounts[bucket.DemandBucket]++
		report.ApplicationBucketCounts[bucket.ApplicationBucket]++
		report.AllocationPoolCounts[bucket.AllocationPool]++
		if bucket.BPosition != "" {
			report.BPositionCounts[bucket.BPosition]++
		}
		report.StockSampleCounts[result.StockCode]++
		report.UsableRows++
		if bucket.ApplicationBucket == AllocationAmountMedium {
			report.MediumApplicationSamples++
		}
		if bucket.ApplicationBucket == AllocationAmountLarge {
			report.LargeApplicationSamples++
		}
		if bucket.DemandBucket == AllocationDemandExtreme && bucket.ApplicationBucket == AllocationAmountLarge {
			report.ExtremeDemandLargeSamples++
		}
		if !result.ListingDate.IsZero() && (latest.IsZero() || result.ListingDate.After(latest)) {
			latest = result.ListingDate
		}
	}
	if !latest.IsZero() {
		report.LatestListingDate = latest.Format("2006-01-02")
	}
	report.Recommendations = allocationLadderDataRecommendations(report)
	sort.Strings(report.Warnings)
	sort.Strings(report.Recommendations)
	return report
}

func RenderAllocationLadderDataQualityMarkdown(report AllocationLadderDataQualityReport) string {
	var b strings.Builder
	b.WriteString("# HKIPO Allocation Ladder Data Quality Report\n\n")
	b.WriteString("## Coverage Overview\n\n")
	b.WriteString(fmt.Sprintf("- total_rows: %d\n", report.TotalRows))
	b.WriteString(fmt.Sprintf("- usable_rows: %d\n", report.UsableRows))
	b.WriteString(fmt.Sprintf("- skipped_rows: %d\n", report.SkippedRows))
	b.WriteString(fmt.Sprintf("- invalid_rows: %d\n", report.InvalidRows))
	b.WriteString(fmt.Sprintf("- latest_listing_date: %s\n", emptyDash(report.LatestListingDate)))
	b.WriteString("\n## Medium / Large Coverage\n\n")
	b.WriteString(fmt.Sprintf("- medium_application: %d\n", report.MediumApplicationSamples))
	b.WriteString(fmt.Sprintf("- large_application: %d\n", report.LargeApplicationSamples))
	b.WriteString(fmt.Sprintf("- extreme_demand/large_application: %d\n", report.ExtremeDemandLargeSamples))
	b.WriteString("\n## Bucket Counts\n\n")
	writeMarkdownMap(&b, report.BucketCounts)
	b.WriteString("\n## Source Counts\n\n")
	writeMarkdownMap(&b, report.SourceCounts)
	b.WriteString("\n## Demand Bucket Counts\n\n")
	writeMarkdownMap(&b, report.DemandBucketCounts)
	b.WriteString("\n## Application Bucket Counts\n\n")
	writeMarkdownMap(&b, report.ApplicationBucketCounts)
	b.WriteString("\n## Allocation Pool Counts\n\n")
	writeMarkdownMap(&b, report.AllocationPoolCounts)
	b.WriteString("\n## B Position Counts\n\n")
	writeMarkdownMap(&b, report.BPositionCounts)
	b.WriteString("\n## Stock Sample Counts\n\n")
	writeMarkdownMap(&b, report.StockSampleCounts)
	b.WriteString("\n## Skip Reason Counts\n\n")
	writeMarkdownMap(&b, report.SkipReasonCounts)
	b.WriteString("\n## Warnings\n\n")
	writeMarkdownList(&b, report.Warnings)
	b.WriteString("\n## Next Data Fill Priorities\n\n")
	writeMarkdownList(&b, report.Recommendations)
	return b.String()
}

func normalizedAllocationLadderSource(source string) string {
	source = strings.TrimSpace(source)
	if source == "" {
		return AllocationLadderSourceManualImport
	}
	return source
}

func isValidAllocationLadderSource(source string) bool {
	switch source {
	case AllocationLadderSourceOfficialAllotmentResult, AllocationLadderSourceManualImport, AllocationLadderSourceTestFixture, AllocationLadderSourceOneLotAnchor:
		return true
	default:
		return false
	}
}

func classifyAllocationLadderSkipReason(reason string) string {
	switch {
	case strings.Contains(reason, "application_amount_hkd"):
		return "invalid_application_amount_hkd"
	case strings.Contains(reason, "listing_date"):
		return "invalid_listing_date"
	case strings.Contains(reason, "stock_code"):
		return "missing_stock_code"
	case strings.Contains(reason, "actual_allocation_rate"):
		return "invalid_actual_allocation_rate"
	case strings.Contains(reason, "source"):
		return "invalid_source"
	default:
		return "parse_or_required_field_error"
	}
}

func allocationLadderDataRecommendations(report AllocationLadderDataQualityReport) []string {
	recommendations := []string{}
	if report.UsableRows == 0 {
		recommendations = append(recommendations, "Add official allotment result rows with actual_allocation_rate before relying on ladder calibration.")
	}
	if report.MediumApplicationSamples == 0 {
		recommendations = append(recommendations, "Prioritize medium_application rows between HK$500k and HK$2m.")
	}
	if report.LargeApplicationSamples == 0 {
		recommendations = append(recommendations, "Prioritize large_application rows at or above HK$2m.")
	}
	if report.ExtremeDemandLargeSamples == 0 {
		recommendations = append(recommendations, "Prioritize extreme_demand/large_application rows for highly oversubscribed IPOs.")
	}
	if report.RowsWithoutActualAllocationRate > 0 {
		recommendations = append(recommendations, "Fill actual_allocation_rate for rows that currently only have basis_of_allocation text.")
	}
	return recommendations
}

func writeMarkdownMap(b *strings.Builder, values map[string]int) {
	if len(values) == 0 {
		b.WriteString("- none\n")
		return
	}
	keys := sortedMapKeys(values)
	for _, key := range keys {
		b.WriteString(fmt.Sprintf("- %s: %d\n", key, values[key]))
	}
}

func writeMarkdownList(b *strings.Builder, values []string) {
	if len(values) == 0 {
		b.WriteString("- none\n")
		return
	}
	for _, value := range values {
		b.WriteString(fmt.Sprintf("- %s\n", value))
	}
}

func sortedMapKeys(values map[string]int) []string {
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}

func emptyDash(value string) string {
	if strings.TrimSpace(value) == "" {
		return "-"
	}
	return value
}
