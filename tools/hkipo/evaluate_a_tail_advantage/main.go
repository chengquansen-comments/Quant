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
	mdPath := flag.String("md", "data/hkipo/a_tail_advantage_model_report.md", "markdown report output path")
	jsonPath := flag.String("json", "data/hkipo/a_tail_advantage_model_summary.json", "json summary output path")
	mode := flag.String("mode", "walk_forward", "evaluation mode: ordinary or walk_forward")
	flag.Parse()

	if err := run(*inputPath, *mdPath, *jsonPath, *mode); err != nil {
		fmt.Fprintf(os.Stderr, "evaluate a-tail advantage: %v\n", err)
		os.Exit(1)
	}
}

func run(inputPath, mdPath, jsonPath, mode string) error {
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
	report := hkipo.EvaluateATailAdvantage(results, hkipo.ATailAdvantageEvaluationOptions{Mode: mode})
	if err := writeFile(mdPath, []byte(hkipo.RenderATailAdvantageMarkdown(report))); err != nil {
		return err
	}
	jsonBytes, err := json.MarshalIndent(report, "", "  ")
	if err != nil {
		return fmt.Errorf("marshal summary json: %w", err)
	}
	jsonBytes = append(jsonBytes, '\n')
	if err := writeFile(jsonPath, jsonBytes); err != nil {
		return err
	}
	fmt.Printf("mode=%s observations=%d skipped_stocks=%d b_head_accuracy=%.4f b_head_precision=%.4f b_head_recall=%.4f b_head_ratio_mae=%.4f b_head_near_recall=%.4f b_second_accuracy=%.4f b_second_precision=%.4f b_second_recall=%.4f b_second_ratio_mae=%.4f b_second_near_recall=%.4f\n",
		report.Mode,
		report.ObservationCount,
		report.SkippedStockCount,
		report.BHeadMetrics.Accuracy,
		report.BHeadMetrics.Precision,
		report.BHeadMetrics.Recall,
		report.BHeadMetrics.RatioMAE,
		report.BHeadMetrics.NearZoneRecall,
		report.BSecondMetrics.Accuracy,
		report.BSecondMetrics.Precision,
		report.BSecondMetrics.Recall,
		report.BSecondMetrics.RatioMAE,
		report.BSecondMetrics.NearZoneRecall,
	)
	return nil
}

func writeFile(path string, data []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return fmt.Errorf("mkdir %q: %w", filepath.Dir(path), err)
	}
	if err := os.WriteFile(path, data, 0o644); err != nil {
		return fmt.Errorf("write %q: %w", path, err)
	}
	return nil
}
