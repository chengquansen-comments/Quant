package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"time"

	"quantsaas/internal/strategies/hkipo"
)

func main() {
	inputPath := flag.String("input", "data/hkipo/allocation_ladder_results.tsv", "allocation ladder TSV path")
	eventsPath := flag.String("events", "data/hkipo_recent_events.json", "HK IPO event JSON path used to join actual day-1 returns")
	mdPath := flag.String("md", "data/hkipo/allocation_calibration_evaluation_report.md", "markdown report output path")
	jsonPath := flag.String("json", "data/hkipo/allocation_calibration_evaluation_summary.json", "json summary output path")
	mode := flag.String("mode", "ordinary", "evaluation mode: ordinary or walk_forward")
	failOnGuard := flag.Bool("fail-on-guard", false, "exit 1 when production guard fails")
	flag.Parse()

	if err := runEvaluation(*inputPath, *eventsPath, *mdPath, *jsonPath, *mode, *failOnGuard); err != nil {
		fmt.Fprintf(os.Stderr, "evaluate allocation calibration: %v\n", err)
		os.Exit(1)
	}
}

func runEvaluation(inputPath, eventsPath, mdPath, jsonPath, mode string, failOnGuard bool) error {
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
	returnSamples, err := loadAllocationEvaluationReturnSamples(eventsPath)
	if err != nil {
		return err
	}
	report := hkipo.EvaluateAllocationCalibrationWithOptions(results, returnSamples, hkipo.AllocationCalibrationEvaluationOptions{Mode: mode})
	report.ProductionGuardFailFastEnabled = failOnGuard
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

	fmt.Printf("mode=%s total_rows=%d evaluated_rows=%d skipped_rows=%d profit_error_day1_return_rows=%d profit_error_fallback_rows=%d\n",
		report.Mode,
		report.TotalRows,
		report.EvaluatedRows,
		report.SkippedRows,
		report.ProfitErrorDay1ReturnRows,
		report.ProfitErrorFallbackRows,
	)
	for _, model := range []string{
		hkipo.AllocationEvaluationModelRuleOnly,
		hkipo.AllocationEvaluationModelBucketEmpirical,
		hkipo.AllocationEvaluationModelWeightedHistory,
		hkipo.AllocationEvaluationModelSelectorManaged,
		hkipo.AllocationEvaluationModelResidualProduction,
		hkipo.AllocationEvaluationModelHighCapitalV14,
		hkipo.AllocationEvaluationModelResidualSurface,
		hkipo.AllocationEvaluationModelExposureRouter,
		hkipo.AllocationEvaluationModelBCurveExpert,
		hkipo.AllocationEvaluationModelWeightedV2,
		hkipo.AllocationEvaluationModelWeightedV3,
	} {
		metrics := report.Models[model]
		fmt.Printf("%s clipped_mape=%.6f profit_error_hkd=%.2f mae=%.8f rmse=%.8f bias=%.8f calibrated=%d fallback=%d\n",
			model,
			metrics.ClippedMAPE,
			metrics.ProfitErrorHKD,
			metrics.MAE,
			metrics.RMSE,
			metrics.Bias,
			metrics.CalibratedCount,
			metrics.RuleFallbackCount,
		)
	}
	fmt.Printf("selector_selected rule_only=%d history=%d empirical=%d v2=%d v3=%d selector_vs_rule=%.2f%%\n",
		report.SelectorSelectedRuleOnlyCount,
		report.SelectorSelectedHistoryCount,
		report.SelectorSelectedEmpiricalCount,
		report.SelectorSelectedV2Count,
		report.SelectorSelectedV3Count,
		report.SelectorVsRuleImprovementPct,
	)
	fmt.Printf("residual_surface active=%d fallback=%d active_pct=%.2f%% avg_neighbors=%.2f avg_effective_neighbors=%.2f avg_shrink=%.4f avg_residual=%.6f clipped=%d residual_vs_rule=%.2f%% residual_vs_selector=%.2f%% promotion_candidate=%t reason=%s fallback_reason=%s\n",
		report.ResidualSurfaceActiveCount,
		report.ResidualSurfaceFallbackCount,
		report.ResidualSurfaceActivePct*100,
		report.ResidualSurfaceAvgNeighbors,
		report.ResidualSurfaceAvgEffectiveNeighbors,
		report.ResidualSurfaceAvgShrink,
		report.ResidualSurfaceAvgResidual,
		report.ResidualSurfaceClippedCount,
		report.ResidualVsRuleImprovementPct,
		report.ResidualVsSelectorImprovementPct,
		report.ResidualSurfacePromotionCandidate,
		report.ResidualSurfacePromotionReason,
		report.ResidualSurfaceFallbackReason,
	)
	fmt.Printf("residual_promotion_guard pass=%t reason=%s segment_win_selector=%.2f%% segment_win_rule=%.2f%% bad_segments=%d high_clip_segments=%d clip_pct=%.2f%% clipped_vs_selector=%.2f%% unclipped_vs_selector=%.2f%% clip_risk=%t\n",
		report.ResidualSurfacePromotionGuardPass,
		report.ResidualSurfacePromotionGuardReason,
		report.ResidualSurfaceSegmentWinRateVsSelector*100,
		report.ResidualSurfaceSegmentWinRateVsRule*100,
		report.ResidualSurfaceBadSegmentCount,
		report.ResidualSurfaceHighClipSegmentCount,
		report.ResidualSurfaceClipDiagnostics.ResidualClipPct*100,
		report.ResidualSurfaceClipDiagnostics.ClippedRowsVsSelectorImprovementPct,
		report.ResidualSurfaceClipDiagnostics.UnclippedRowsVsSelectorImprovementPct,
		report.ResidualSurfaceClipDiagnostics.ClipDrivenGainRisk,
	)
	fmt.Printf("residual_production active=%d fallback_selector=%d fallback_rule=%d active_pct=%.2f%% production_vs_selector=%.2f%% production_vs_rule=%.2f%%\n",
		report.ResidualSurfaceProductionActiveCount,
		report.ResidualSurfaceProductionFallbackSelectorCount,
		report.ResidualSurfaceProductionFallbackRuleCount,
		report.ResidualSurfaceProductionActivePct*100,
		report.ResidualSurfaceProductionVsSelectorImprovementPct,
		report.ResidualSurfaceProductionVsRuleImprovementPct,
	)
	fmt.Printf("production_guard_pass=%t production_guard_reason=%s external_model_name=%s actual_production_model=%s selector_policy_version=%s\n",
		report.ProductionGuardPass,
		report.ProductionGuardReason,
		report.ExternalModelName,
		report.ActualProductionModel,
		report.SelectorPolicyVersion,
	)
	fmt.Printf("bucket_tuning_recommendations=%d promote_candidates=%d\n", len(report.BucketTuningRecommendations), len(report.BucketTuningPromoteCandidates))
	fmt.Printf("wrote %s\n", mdPath)
	fmt.Printf("wrote %s\n", jsonPath)
	if failOnGuard && !report.ProductionGuardPass {
		return fmt.Errorf("production guard failed: production_guard_pass=%t production_guard_reason=%s", report.ProductionGuardPass, report.ProductionGuardReason)
	}
	return nil
}

type hkipoRecentEventsFile struct {
	Events []hkipoRecentEvent `json:"events"`
}

type hkipoRecentEvent struct {
	ListingMS           int64                `json:"listing_ms"`
	Source              string               `json:"source"`
	Candidate           hkipoRecentCandidate `json:"candidate"`
	ActualExitReturnPct float64              `json:"actual_exit_return_pct"`
}

type hkipoRecentCandidate struct {
	StockCode string `json:"stock_code"`
}

func loadAllocationEvaluationReturnSamples(path string) ([]hkipo.AllocationEvaluationReturnSample, error) {
	path = strings.TrimSpace(path)
	if path == "" {
		return nil, nil
	}
	file, err := os.Open(path)
	if err != nil {
		if os.IsNotExist(err) {
			return nil, nil
		}
		return nil, fmt.Errorf("open event JSON %q: %w", path, err)
	}
	defer file.Close()
	return parseAllocationEvaluationReturnSamples(file)
}

func parseAllocationEvaluationReturnSamples(r io.Reader) ([]hkipo.AllocationEvaluationReturnSample, error) {
	var payload hkipoRecentEventsFile
	if err := json.NewDecoder(r).Decode(&payload); err != nil {
		return nil, fmt.Errorf("parse event JSON: %w", err)
	}
	out := make([]hkipo.AllocationEvaluationReturnSample, 0, len(payload.Events))
	for _, event := range payload.Events {
		code := strings.ToUpper(strings.TrimSpace(event.Candidate.StockCode))
		if code == "" {
			continue
		}
		sample := hkipo.AllocationEvaluationReturnSample{
			StockCode:     code,
			Day1ReturnPct: event.ActualExitReturnPct,
			Source:        event.Source,
		}
		if event.ListingMS > 0 {
			sample.ListingDate = time.UnixMilli(event.ListingMS).UTC()
		}
		out = append(out, sample)
	}
	return out, nil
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
