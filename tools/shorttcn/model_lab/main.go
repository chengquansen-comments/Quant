package main

import (
	"context"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/shorttcnlab"
	"quantsaas/internal/saas/store"
)

func main() {
	var (
		mode       = flag.String("mode", "all", "one of all, train, replay, wfo, baselines, controls, cost-stress, compare, diagnostics, diagnostics-compare, validation, validation-compare, decomposition, go-no-go, go-no-go-compare")
		configPath = flag.String("config", "config.yaml", "path to SaaS/Lab config")
		symbol     = flag.String("symbol", "BTCUSDT", "spot trading pair")
		symbols    = flag.String("symbols", "BTCUSDT,ETHUSDT,BNBUSDT,SOLUSDT", "comma-separated spot trading pairs for optional multi-symbol validation")
		interval   = flag.String("interval", "4h", "local kline interval")
		outDir     = flag.String("out", filepath.Join("data", "local", "shorttcn", "4h"), "output directory")
		minRows    = flag.Int("min-rows", 0, "minimum kline rows required")
	)
	flag.Parse()
	if err := run(context.Background(), *mode, *configPath, *symbol, *symbols, *interval, *outDir, *minRows); err != nil {
		fmt.Fprintf(os.Stderr, "shorttcn model lab: %v\n", err)
		os.Exit(1)
	}
}

func run(ctx context.Context, mode, configPath, symbol, symbols, interval, outDir string, minRows int) error {
	switch mode {
	case "all", "train", "replay", "wfo", "baselines", "controls", "cost-stress", "compare", "diagnostics", "diagnostics-compare", "validation", "validation-compare", "validate-symbols", "decomposition", "go-no-go", "go-no-go-compare":
	default:
		return fmt.Errorf("unknown mode %q", mode)
	}
	if mode == "validation-compare" {
		compare, err := shorttcnlab.WriteValidationCompareReport(outDir, symbol, []string{"1h", "4h"})
		if err != nil {
			return err
		}
		fmt.Printf("shorttcn=%s symbol=%s validation_compare=%s intervals=%v verdict=%s production_enabled=%t promote_allowed=%t shadow_only=%t is_deep_model=%t diagnostics_only=%t validation_only=%t frozen_policy=no_parameter_selection\n", shorttcnlab.StrategyID, symbol, filepath.ToSlash(shorttcnlab.ValidationCompareReportPath(outDir)), compare.Intervals, compare.Verdict, compare.ProductionEnabled, compare.PromoteAllowed, compare.ShadowOnly, compare.IsDeepModel, compare.DiagnosticsOnly, compare.ValidationOnly)
		if len(compare.MissingArtifacts) > 0 {
			fmt.Printf("missing_artifacts=%v\n", compare.MissingArtifacts)
		}
		fmt.Printf("validation_comparison=%+v\n", compare.Comparison)
		fmt.Printf("promotion_blockers=%v\n", compare.PromotionBlockers)
		return nil
	}
	if mode == "go-no-go-compare" {
		compare, err := shorttcnlab.WriteGoNoGoCompareReport(outDir, symbol, []string{"1h", "4h"})
		if err != nil {
			return err
		}
		fmt.Printf("shorttcn=%s symbol=%s go_no_go_compare=%s intervals=%v verdict=%s production_enabled=%t promote_allowed=%t shadow_only=%t is_deep_model=%t diagnostics_only=%t validation_only=%t decomposition_only=%t go_no_go_only=%t\n", shorttcnlab.StrategyID, symbol, filepath.ToSlash(shorttcnlab.GoNoGoCompareReportPath(outDir)), compare.Intervals, compare.Verdict, compare.ProductionEnabled, compare.PromoteAllowed, compare.ShadowOnly, compare.IsDeepModel, compare.DiagnosticsOnly, compare.ValidationOnly, compare.DecompositionOnly, compare.GoNoGoOnly)
		if len(compare.MissingArtifacts) > 0 {
			fmt.Printf("missing_artifacts=%v\n", compare.MissingArtifacts)
		}
		fmt.Printf("interval_recommendations=%v overall_research_recommendation=%s\n", compare.IntervalRecommendations, compare.OverallResearchRecommendation)
		fmt.Printf("promotion_blockers=%v\n", compare.PromotionBlockers)
		return nil
	}
	if mode == "validate-symbols" {
		requested := splitSymbols(symbols)
		cfg := shorttcnlab.DefaultConfig(interval)
		if minRows <= 0 {
			minRows = cfg.InputLength + cfg.MaxHoldBars + 2
		}
		barsBySymbol := make(map[string][]shorttcnlab.PriceBar, len(requested))
		for _, item := range requested {
			rows, err := loadKLines(ctx, configPath, item, interval)
			if err != nil {
				return err
			}
			barsBySymbol[item] = kLinesToPriceBars(rows)
		}
		report := shorttcnlab.BuildMultiSymbolValidationReport(requested, interval, barsBySymbol, minRows)
		if err := shorttcnlab.WriteMultiSymbolValidationReport(outDir, report); err != nil {
			return err
		}
		fmt.Printf("shorttcn=%s symbols=%v interval=%s multisymbol_validation=%s status=%s verdict=%s production_enabled=%t promote_allowed=%t shadow_only=%t is_deep_model=%t diagnostics_only=%t validation_only=%t frozen_policy=no_parameter_selection\n", shorttcnlab.StrategyID, requested, interval, filepath.ToSlash(shorttcnlab.MultiSymbolValidationReportPath(outDir)), report.Status, report.Verdict, report.ProductionEnabled, report.PromoteAllowed, report.ShadowOnly, report.IsDeepModel, report.DiagnosticsOnly, report.ValidationOnly)
		fmt.Printf("available_symbols=%v missing_symbols=%v blockers=%v\n", report.AvailableSymbols, report.MissingSymbols, report.Blockers)
		return nil
	}
	if mode == "diagnostics-compare" {
		compare, err := shorttcnlab.WriteDiagnosticsCompareReport(outDir, symbol, []string{"1h", "4h"})
		if err != nil {
			return err
		}
		fmt.Printf("shorttcn=%s symbol=%s diagnostics_compare=%s intervals=%v verdict=%s production_enabled=%t promote_allowed=%t shadow_only=%t is_deep_model=%t diagnostics_only=%t\n", shorttcnlab.StrategyID, symbol, filepath.ToSlash(shorttcnlab.DiagnosticsCompareReportPath(outDir)), compare.Intervals, compare.Verdict, compare.ProductionEnabled, compare.PromoteAllowed, compare.ShadowOnly, compare.IsDeepModel, compare.DiagnosticsOnly)
		if len(compare.MissingArtifacts) > 0 {
			fmt.Printf("missing_artifacts=%v\n", compare.MissingArtifacts)
		}
		fmt.Printf("diagnostic_comparison=%+v\n", compare.DiagnosticComparison)
		fmt.Printf("promotion_blockers=%v\n", compare.PromotionBlockers)
		return nil
	}
	if mode == "compare" {
		compare, err := shorttcnlab.WriteIntervalCompareReport(outDir, symbol, []string{"1h", "4h"})
		if err != nil {
			return err
		}
		diagnosticsCompare, err := shorttcnlab.WriteDiagnosticsCompareReport(outDir, symbol, []string{"1h", "4h"})
		if err != nil {
			return err
		}
		validationCompare, err := shorttcnlab.WriteValidationCompareReport(outDir, symbol, []string{"1h", "4h"})
		if err != nil {
			return err
		}
		goNoGoCompare, err := shorttcnlab.WriteGoNoGoCompareReport(outDir, symbol, []string{"1h", "4h"})
		if err != nil {
			return err
		}
		fmt.Printf("shorttcn=%s symbol=%s compare=%s intervals=%v verdict=%s production_enabled=%t promote_allowed=%t shadow_only=%t is_deep_model=%t\n", shorttcnlab.StrategyID, symbol, filepath.ToSlash(shorttcnlab.CompareReportPath(outDir)), compare.Intervals, compare.Verdict, compare.ProductionEnabled, compare.PromoteAllowed, compare.ShadowOnly, compare.IsDeepModel)
		if len(compare.MissingArtifacts) > 0 {
			fmt.Printf("missing_artifacts=%v\n", compare.MissingArtifacts)
		}
		fmt.Printf("better_replay_mar=%s better_cost_resilience=%s better_wfo_stability=%s\n", compare.ComparisonSummary.BetterReplayMAR, compare.ComparisonSummary.BetterCostResilience, compare.ComparisonSummary.BetterWFOStability)
		fmt.Printf("diagnostics_compare=%s diagnostics_only=%t missing_artifacts=%d\n", filepath.ToSlash(shorttcnlab.DiagnosticsCompareReportPath(outDir)), diagnosticsCompare.DiagnosticsOnly, len(diagnosticsCompare.MissingArtifacts))
		fmt.Printf("validation_compare=%s validation_only=%t missing_artifacts=%d\n", filepath.ToSlash(shorttcnlab.ValidationCompareReportPath(outDir)), validationCompare.ValidationOnly, len(validationCompare.MissingArtifacts))
		fmt.Printf("go_no_go_compare=%s go_no_go_only=%t missing_artifacts=%d overall_research_recommendation=%s\n", filepath.ToSlash(shorttcnlab.GoNoGoCompareReportPath(outDir)), goNoGoCompare.GoNoGoOnly, len(goNoGoCompare.MissingArtifacts), goNoGoCompare.OverallResearchRecommendation)
		fmt.Printf("promotion_blockers=%v\n", compare.PromotionBlockers)
		return nil
	}
	cfg := shorttcnlab.DefaultConfig(interval)
	if minRows <= 0 {
		minRows = cfg.InputLength + cfg.MaxHoldBars + 2
	}
	rows, err := loadKLines(ctx, configPath, symbol, interval)
	if err != nil {
		return err
	}
	if len(rows) < minRows {
		return fmt.Errorf("%w: got %d rows, need at least %d", shorttcnlab.ErrInsufficientBars, len(rows), minRows)
	}
	bars := kLinesToPriceBars(rows)
	if mode == "validation" || mode == "decomposition" || mode == "go-no-go" {
		result, err := shorttcnlab.ReadPipelineResultArtifacts(outDir)
		if err != nil {
			return err
		}
		validation, err := shorttcnlab.BuildValidationReport(bars, result)
		if err != nil {
			return err
		}
		result.Validation = validation
		decomposition, err := shorttcnlab.BuildAlphaDecompositionReport(bars, result)
		if err != nil {
			return err
		}
		result.Decomposition = decomposition
		result.GoNoGo = shorttcnlab.BuildResearchGoNoGoReport(result)
		paths, err := shorttcnlab.WriteValidationArtifacts(outDir, result)
		if err != nil {
			return err
		}
		compareRoot := compareRootForOutput(outDir, interval)
		validationCompare, err := shorttcnlab.WriteValidationCompareReport(compareRoot, symbol, []string{"1h", "4h"})
		if err != nil {
			return err
		}
		goNoGoCompare, err := shorttcnlab.WriteGoNoGoCompareReport(compareRoot, symbol, []string{"1h", "4h"})
		if err != nil {
			return err
		}
		fmt.Printf("shorttcn=%s symbol=%s interval=%s rows=%d\n", shorttcnlab.StrategyID, symbol, interval, len(rows))
		fmt.Printf("validation=%s validation_only=%t frozen_baseline=%s oos_hint=%s temporal_status=%s joint_fail_count=%d\n", paths["validation"], result.Validation.ValidationOnly, paths["frozen_baseline"], result.Validation.OOSHoldout.HoldoutPassHint, result.Validation.TemporalIntegrity.Status, result.Validation.JointStress.Summary.FailCount)
		fmt.Printf("decomposition=%s decomposition_only=%t independent_shorttcn_alpha=%s risk_filter_dominance=%s score_specificity=%s\n", paths["alpha_decomposition"], result.Decomposition.DecompositionOnly, result.Decomposition.IndependentShortTCNAlpha, result.Decomposition.RiskFilterDominance, result.Decomposition.ScoreSpecificity)
		fmt.Printf("go_no_go=%s go_no_go_only=%t research_recommendation=%s\n", paths["go_no_go"], result.GoNoGo.GoNoGoOnly, result.GoNoGo.ResearchRecommendation)
		fmt.Printf("validation_compare=%s missing_artifacts=%d\n", filepath.ToSlash(shorttcnlab.ValidationCompareReportPath(compareRoot)), len(validationCompare.MissingArtifacts))
		fmt.Printf("go_no_go_compare=%s missing_artifacts=%d overall_research_recommendation=%s\n", filepath.ToSlash(shorttcnlab.GoNoGoCompareReportPath(compareRoot)), len(goNoGoCompare.MissingArtifacts), goNoGoCompare.OverallResearchRecommendation)
		fmt.Printf("validation_blockers=%v\n", result.Validation.ValidationBlockers)
		fmt.Printf("verdict=%s production_enabled=%t promote_allowed=%t shadow_only=%t is_deep_model=%t diagnostics_only=%t validation_only=%t decomposition_only=%t go_no_go_only=%t frozen_policy=no_parameter_selection\n", result.Validation.Verdict, result.Validation.ProductionEnabled, result.Validation.PromoteAllowed, result.Validation.ShadowOnly, result.Validation.IsDeepModel, result.Validation.DiagnosticsOnly, result.Validation.ValidationOnly, result.Decomposition.DecompositionOnly, result.GoNoGo.GoNoGoOnly)
		return nil
	}
	cfg.Symbol = symbol
	result, err := shorttcnlab.RunPipeline(symbol, interval, bars, cfg)
	if err != nil {
		return err
	}
	paths, err := shorttcnlab.WriteArtifacts(outDir, result)
	if err != nil {
		return err
	}
	compareRoot := compareRootForOutput(outDir, interval)
	compare, err := shorttcnlab.WriteIntervalCompareReport(compareRoot, symbol, []string{"1h", "4h"})
	if err != nil {
		return err
	}
	validationCompare, err := shorttcnlab.WriteValidationCompareReport(compareRoot, symbol, []string{"1h", "4h"})
	if err != nil {
		return err
	}
	diagnosticsCompare, err := shorttcnlab.WriteDiagnosticsCompareReport(compareRoot, symbol, []string{"1h", "4h"})
	if err != nil {
		return err
	}
	goNoGoCompare, err := shorttcnlab.WriteGoNoGoCompareReport(compareRoot, symbol, []string{"1h", "4h"})
	if err != nil {
		return err
	}
	fmt.Printf("shorttcn=%s symbol=%s interval=%s rows=%d dataset_rows=%d\n", shorttcnlab.StrategyID, symbol, interval, len(rows), len(result.Dataset.Rows))
	fmt.Printf("artifacts=%s\n", filepath.ToSlash(outDir))
	fmt.Printf("manifest=%s\n", paths["manifest"])
	fmt.Printf("score_series=%s points=%d\n", paths["score_series"], len(result.ScoreSeries))
	fmt.Printf("replay=%s roi=%.6f maxdd=%.6f mar=%.6f trades=%d\n", paths["replay"], result.ReplayReport.ReplaySummary.ROI, result.ReplayReport.ReplaySummary.MaxDD, result.ReplayReport.ReplaySummary.MAR, result.ReplayReport.ReplaySummary.Trades)
	fmt.Printf("wfo=%s folds=%d verdict=%s mean_roi_delta=%.6f\n", paths["wfo"], len(result.WFOReport.Folds), result.WFOReport.Verdict, result.WFOReport.MeanROIDelta)
	fmt.Printf("baselines=%s buy_hold_roi=%.6f flat_roi=%.6f best_simple_rule_roi=%.6f\n", paths["baselines"], result.Baselines.Runs["buy_and_hold"].ROI, result.Baselines.Runs["flat"].ROI, shorttcnlab.BestSimpleRuleROI(result.Baselines))
	fmt.Printf("controls=%s shuffled_mean_roi=%.6f neutral_roi=%.6f\n", paths["controls"], result.Controls.ShuffledShortScores.MeanROI, result.Controls.NeutralShortScores.Metrics.ROI)
	fmt.Printf("cost_stress=%s verdict=%s passed=%t\n", paths["cost_stress"], result.CostStress.Verdict, result.CostStress.Passed)
	fmt.Printf("compare=%s missing_artifacts=%d\n", filepath.ToSlash(shorttcnlab.CompareReportPath(compareRoot)), len(compare.MissingArtifacts))
	fmt.Printf("diagnostics=%s diagnostics_only=%t score_monotonicity=%s leakage_warnings=%d\n", paths["diagnostics"], result.Diagnostics.DiagnosticsOnly, result.Diagnostics.ScoreDiagnostics.Calibration.MonotonicityHint, len(result.Diagnostics.LeakageChecks.Warnings))
	fmt.Printf("diagnostics_compare=%s missing_artifacts=%d\n", filepath.ToSlash(shorttcnlab.DiagnosticsCompareReportPath(compareRoot)), len(diagnosticsCompare.MissingArtifacts))
	fmt.Printf("validation=%s validation_only=%t frozen_baseline=%s oos_hint=%s temporal_status=%s joint_fail_count=%d\n", paths["validation"], result.Validation.ValidationOnly, paths["frozen_baseline"], result.Validation.OOSHoldout.HoldoutPassHint, result.Validation.TemporalIntegrity.Status, result.Validation.JointStress.Summary.FailCount)
	fmt.Printf("validation_compare=%s missing_artifacts=%d\n", filepath.ToSlash(shorttcnlab.ValidationCompareReportPath(compareRoot)), len(validationCompare.MissingArtifacts))
	fmt.Printf("decomposition=%s decomposition_only=%t independent_shorttcn_alpha=%s risk_filter_dominance=%s score_specificity=%s\n", paths["alpha_decomposition"], result.Decomposition.DecompositionOnly, result.Decomposition.IndependentShortTCNAlpha, result.Decomposition.RiskFilterDominance, result.Decomposition.ScoreSpecificity)
	fmt.Printf("go_no_go=%s go_no_go_only=%t research_recommendation=%s\n", paths["go_no_go"], result.GoNoGo.GoNoGoOnly, result.GoNoGo.ResearchRecommendation)
	fmt.Printf("go_no_go_compare=%s missing_artifacts=%d overall_research_recommendation=%s\n", filepath.ToSlash(shorttcnlab.GoNoGoCompareReportPath(compareRoot)), len(goNoGoCompare.MissingArtifacts), goNoGoCompare.OverallResearchRecommendation)
	fmt.Printf("promotion_blockers=%v\n", result.Verdict.PromotionBlockers)
	fmt.Printf("verdict=%s production_enabled=%t promote_allowed=%t shadow_only=%t is_deep_model=%t diagnostics_only=%t validation_only=%t decomposition_only=%t go_no_go_only=%t frozen_policy=no_parameter_selection\n", result.Verdict.Verdict, result.Verdict.ProductionEnabled, result.Verdict.PromoteAllowed, result.Verdict.ShadowOnly, result.Metadata.IsDeepModel, result.Diagnostics.DiagnosticsOnly, result.Validation.ValidationOnly, result.Decomposition.DecompositionOnly, result.GoNoGo.GoNoGoOnly)
	return nil
}

func compareRootForOutput(outDir, interval string) string {
	cleanOut := filepath.Clean(outDir)
	if filepath.Base(cleanOut) == interval {
		return filepath.Dir(cleanOut)
	}
	return cleanOut
}

func loadKLines(ctx context.Context, configPath, symbol, interval string) ([]store.KLine, error) {
	if os.Getenv("JWT_SECRET") == "" {
		if err := os.Setenv("JWT_SECRET", "local-shorttcn-model-lab-not-used"); err != nil {
			return nil, err
		}
	}
	cfg, err := saasconfig.Load(configPath)
	if err != nil {
		return nil, err
	}
	db, err := store.NewDB(cfg.Database)
	if err != nil {
		return nil, err
	}
	defer func() { _ = db.Close() }()
	var rows []store.KLine
	if err := db.WithContext(ctx).
		Select("symbol", "interval", "open_time", "open", "high", "low", "close").
		Where("symbol = ? AND interval = ?", symbol, interval).
		Order("open_time ASC").
		Find(&rows).Error; err != nil {
		return nil, err
	}
	return rows, nil
}

func kLinesToPriceBars(rows []store.KLine) []shorttcnlab.PriceBar {
	bars := make([]shorttcnlab.PriceBar, 0, len(rows))
	for _, row := range rows {
		bars = append(bars, shorttcnlab.PriceBar{
			Symbol:    row.Symbol,
			Timeframe: row.Interval,
			OpenTime:  row.OpenTime,
			Open:      row.Open,
			High:      row.High,
			Low:       row.Low,
			Close:     row.Close,
		})
	}
	return bars
}

func splitSymbols(raw string) []string {
	parts := strings.Split(raw, ",")
	out := make([]string, 0, len(parts))
	for _, part := range parts {
		symbol := strings.ToUpper(strings.TrimSpace(part))
		if symbol != "" {
			out = append(out, symbol)
		}
	}
	if len(out) == 0 {
		out = append(out, "BTCUSDT")
	}
	return out
}
