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
	mdPath := flag.String("md", "data/hkipo/allocation_calibration_evaluation_report.md", "markdown report output path")
	jsonPath := flag.String("json", "data/hkipo/allocation_calibration_evaluation_summary.json", "json summary output path")
	flag.Parse()

	if err := runEvaluation(*inputPath, *mdPath, *jsonPath); err != nil {
		fmt.Fprintf(os.Stderr, "evaluate allocation calibration: %v\n", err)
		os.Exit(1)
	}
}

func runEvaluation(inputPath, mdPath, jsonPath string) error {
	file, err := os.Open(inputPath)
	if err != nil {
		return fmt.Errorf("open input TSV %q: %w", inputPath, err)
	}
	defer file.Close()

	results, loadReport, err := hkipo.ParseAllocationLadderResultsTSV(file)
	if err != nil {
		return fmt.Errorf("parse input TSV: %w", err)
	}
	if loadReport.SkippedRows > 0 {
		return fmt.Errorf("input TSV has %d skipped rows; run validator first", loadReport.SkippedRows)
	}
	report := hkipo.EvaluateAllocationCalibration(results)
	if err := writeEvaluationFile(mdPath, []byte(hkipo.RenderAllocationCalibrationEvaluationMarkdown(report))); err != nil {
		return err
	}
	jsonBytes, err := json.MarshalIndent(report, "", "  ")
	if err != nil {
		return fmt.Errorf("marshal evaluation json: %w", err)
	}
	jsonBytes = append(jsonBytes, '\n')
	if err := writeEvaluationFile(jsonPath, jsonBytes); err != nil {
		return err
	}

	fmt.Printf("total_rows=%d evaluated_rows=%d skipped_rows=%d\n", report.TotalRows, report.EvaluatedRows, report.SkippedRows)
	for _, model := range []string{
		hkipo.AllocationEvaluationModelRuleOnly,
		hkipo.AllocationEvaluationModelBucketEmpirical,
		hkipo.AllocationEvaluationModelWeightedHistory,
		hkipo.AllocationEvaluationModelWeightedV2,
	} {
		metrics := report.Models[model]
		fmt.Printf("%s mae=%.8f rmse=%.8f bias=%.8f calibrated=%d fallback=%d\n",
			model,
			metrics.MAE,
			metrics.RMSE,
			metrics.Bias,
			metrics.CalibratedCount,
			metrics.RuleFallbackCount,
		)
	}
	fmt.Printf("bucket_tuning_recommendations=%d promote_candidates=%d\n", len(report.BucketTuningRecommendations), len(report.BucketTuningPromoteCandidates))
	fmt.Printf("wrote %s\n", mdPath)
	fmt.Printf("wrote %s\n", jsonPath)
	return nil
}

func writeEvaluationFile(path string, contents []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return fmt.Errorf("create output dir for %q: %w", path, err)
	}
	if err := os.WriteFile(path, contents, 0o644); err != nil {
		return fmt.Errorf("write %q: %w", path, err)
	}
	return nil
}
