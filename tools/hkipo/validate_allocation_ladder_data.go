package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"

	"quantsaas/internal/strategies/hkipo"
)

func main() {
	inputPath := flag.String("input", "data/hkipo/allocation_ladder_results.tsv", "allocation ladder TSV path")
	mdPath := flag.String("md", "data/hkipo/allocation_ladder_data_quality_report.md", "markdown report output path")
	jsonPath := flag.String("json", "data/hkipo/allocation_ladder_data_quality_summary.json", "json summary output path")
	flag.Parse()

	if err := run(*inputPath, *mdPath, *jsonPath); err != nil {
		fmt.Fprintf(os.Stderr, "validate allocation ladder data: %v\n", err)
		os.Exit(1)
	}
}

func run(inputPath, mdPath, jsonPath string) error {
	file, err := os.Open(inputPath)
	if err != nil {
		return fmt.Errorf("open input TSV %q: %w", inputPath, err)
	}
	defer file.Close()

	report, _, err := hkipo.ValidateAllocationLadderDataTSV(file)
	if err != nil {
		return fmt.Errorf("validate input TSV: %w", err)
	}
	if err := writeFile(mdPath, []byte(hkipo.RenderAllocationLadderDataQualityMarkdown(report))); err != nil {
		return err
	}
	jsonBytes, err := json.MarshalIndent(report, "", "  ")
	if err != nil {
		return fmt.Errorf("marshal quality summary json: %w", err)
	}
	jsonBytes = append(jsonBytes, '\n')
	if err := writeFile(jsonPath, jsonBytes); err != nil {
		return err
	}

	fmt.Printf("total_rows=%d usable_rows=%d skipped_rows=%d invalid_rows=%d\n", report.TotalRows, report.UsableRows, report.SkippedRows, report.InvalidRows)
	fmt.Printf("medium_application=%d large_application=%d extreme_demand_large_application=%d latest_listing_date=%s\n", report.MediumApplicationSamples, report.LargeApplicationSamples, report.ExtremeDemandLargeSamples, report.LatestListingDate)
	fmt.Printf("wrote %s\n", mdPath)
	fmt.Printf("wrote %s\n", jsonPath)
	if len(report.Warnings) > 0 {
		fmt.Printf("warnings=%d\n", len(report.Warnings))
	}
	return nil
}

func writeFile(path string, contents []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return fmt.Errorf("create output dir for %q: %w", path, err)
	}
	if err := os.WriteFile(path, contents, 0o644); err != nil {
		return fmt.Errorf("write %q: %w", path, err)
	}
	return nil
}
