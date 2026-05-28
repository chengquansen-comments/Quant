package main

import (
	"fmt"
	"strings"
	"time"

	"quantsaas/internal/strategies/hkipo"
)

type r44PromotionReport struct {
	GeneratedAt             time.Time                     `json:"generated_at"`
	Mode                    string                        `json:"mode"`
	ModelKey                string                        `json:"model_key"`
	SourceExperimentKey     string                        `json:"source_experiment_key"`
	PromotionTarget         string                        `json:"promotion_target"`
	LeakageGuardPass        bool                          `json:"leakage_guard_pass"`
	LiveFeatureAllowlist    []string                      `json:"live_feature_allowlist"`
	BaselineMetrics         map[string]returnModelMetrics `json:"baseline_metrics"`
	R40Metrics              returnModelMetrics            `json:"r40_metrics"`
	R41Metrics              returnModelMetrics            `json:"r41_metrics"`
	R44Metrics              returnModelMetrics            `json:"r44_metrics"`
	Diagnostics             r44PromotionDiagnostics       `json:"diagnostics"`
	SelectedNegativeProfile []expSelectedNegativeProfile  `json:"selected_negative_profile,omitempty"`
	AbsoluteR39Pass         bool                          `json:"absolute_r39_pass"`
	AbsoluteR39GuardReason  string                        `json:"absolute_r39_guard_reason"`
	OverfitGuardPass        bool                          `json:"overfit_guard_pass"`
	OverfitGuardReason      string                        `json:"overfit_guard_reason"`
	BeatsR39                bool                          `json:"beats_r39"`
	BeatsMarketRegimePrior  bool                          `json:"beats_market_regime_prior_v2"`
	PromotionCandidate      bool                          `json:"promotion_candidate"`
	PromotionReason         string                        `json:"promotion_reason"`
	NextStep                string                        `json:"next_step"`
}

type r44PromotionDiagnostics struct {
	BatchCount                  int     `json:"batch_count"`
	RiskPenaltyCount            int     `json:"risk_penalty_count"`
	TailBonusCount              int     `json:"tail_bonus_count"`
	AdjustedRows                int     `json:"adjusted_rows"`
	ActiveBatchCount            int     `json:"active_batch_count"`
	MaxAdjustedRowsPerBatch     int     `json:"max_adjusted_rows_per_batch"`
	R41SelectedNegativeIPOCount int     `json:"r41_selected_negative_ipo_count"`
	R44SelectedNegativeIPOCount int     `json:"r44_selected_negative_ipo_count"`
	RemovedFalsePositivesCount  int     `json:"removed_false_positives_count"`
	SacrificedWinnersCount      int     `json:"sacrificed_winners_count"`
	TopKOverlapWithR41          float64 `json:"top_k_overlap_with_r41"`
	TopKOverlapWithActual       float64 `json:"top_k_overlap_with_actual"`
}

func runR44Promotion(inputPath, allocationPath, mode string) (r44PromotionReport, error) {
	expReport, err := runExpRankScoreSidecar(inputPath, allocationPath, mode)
	if err != nil {
		return r44PromotionReport{}, err
	}
	runtimeMetrics, runtimeDiagnostics, err := evaluateR44RuntimeReport(inputPath, allocationPath, mode)
	if err != nil {
		return r44PromotionReport{}, err
	}
	report := r44PromotionReport{
		GeneratedAt:             expReport.GeneratedAt,
		Mode:                    expReport.Mode,
		ModelKey:                modelR44,
		SourceExperimentKey:     expReport.ModelKey,
		PromotionTarget:         "R44",
		LeakageGuardPass:        expReport.LeakageGuardPass,
		LiveFeatureAllowlist:    expReport.LiveFeatureAllowlist,
		BaselineMetrics:         expReport.BaselineMetrics,
		R40Metrics:              expReport.R40Metrics,
		R41Metrics:              expReport.R41Metrics,
		R44Metrics:              runtimeMetrics,
		Diagnostics:             r44DiagnosticsFromExperiment(runtimeDiagnostics),
		SelectedNegativeProfile: expReport.SelectedNegativeProfile,
	}
	report.AbsoluteR39Pass, report.AbsoluteR39GuardReason = absoluteR39Guard(report.BaselineMetrics[modelR39], report.R44Metrics, report.LeakageGuardPass)
	report.OverfitGuardPass, report.OverfitGuardReason = expRankSidecarOverfitGuard(runtimeDiagnostics, report.LeakageGuardPass)
	report.BeatsR39 = r44StrictlyDominatesR39(report.BaselineMetrics[modelR39], report.R44Metrics)
	report.BeatsMarketRegimePrior = beatsBaseline(report.R44Metrics, report.BaselineMetrics[modelMarketPriorV2])
	report.PromotionCandidate, report.PromotionReason = r44FormalPromotionGuard(report)
	report.NextStep = "If this report remains stable after segmented/rolling-window review, freeze the R44 param_pack and create a return challenger gene_records row; do not activate champion automatically."
	return report, nil
}

func evaluateR44RuntimeReport(inputPath, allocationPath, mode string) (returnModelMetrics, expRankSidecarDiagnostics, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return returnModelMetrics{}, expRankSidecarDiagnostics{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return returnModelMetrics{}, expRankSidecarDiagnostics{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return returnModelMetrics{}, expRankSidecarDiagnostics{}, err
	}
	defer sqlDB.Close()
	gene, err := loadOptionalReturnGene(db, 39)
	if err != nil {
		return returnModelMetrics{}, expRankSidecarDiagnostics{}, err
	}
	if gene == nil {
		return returnModelMetrics{}, expRankSidecarDiagnostics{}, fmt.Errorf("R39 gene not found")
	}
	params, err := hkipo.DecodeParams(gene.ParamPack)
	if err != nil {
		return returnModelMetrics{}, expRankSidecarDiagnostics{}, fmt.Errorf("decode R39 param_pack: %w", err)
	}
	metrics, diagnostics := evaluateR44Runtime(events, allocationSamples, mode, map[string]hkipo.Params{modelR39: params})
	return metrics, diagnostics, nil
}

func r44DiagnosticsFromExperiment(d expRankSidecarDiagnostics) r44PromotionDiagnostics {
	return r44PromotionDiagnostics{
		BatchCount:                  d.BatchCount,
		RiskPenaltyCount:            d.RiskPenaltyCount,
		TailBonusCount:              d.TailBonusCount,
		AdjustedRows:                d.AdjustedRows,
		ActiveBatchCount:            d.ActiveBatchCount,
		MaxAdjustedRowsPerBatch:     d.MaxAdjustedRowsPerBatch,
		R41SelectedNegativeIPOCount: d.R41SelectedNegativeIPOCount,
		R44SelectedNegativeIPOCount: d.ExpSelectedNegativeIPOCount,
		RemovedFalsePositivesCount:  d.RemovedFalsePositivesCount,
		SacrificedWinnersCount:      d.SacrificedWinnersCount,
		TopKOverlapWithR41:          d.TopKOverlapWithR41,
		TopKOverlapWithActual:       d.TopKOverlapWithActual,
	}
}

func r44StrictlyDominatesR39(r39, r44 returnModelMetrics) bool {
	if r39.Count == 0 || r44.Count == 0 {
		return false
	}
	return r44.ReturnMAE <= r39.ReturnMAE &&
		r44.DirectionAccuracy+1e-9 >= r39.DirectionAccuracy &&
		r44.EVRankCorrelation+1e-9 >= r39.EVRankCorrelation*1.20 &&
		r44.TopKEVHitRate+1e-9 >= r39.TopKEVHitRate*1.05 &&
		r44.LossIPOAvoidanceRate+1e-9 >= r39.LossIPOAvoidanceRate &&
		r44.ExpectedNetProfitErrorHKD <= r39.ExpectedNetProfitErrorHKD &&
		r44.SameBatchBestPickRate+1e-9 >= r39.SameBatchBestPickRate &&
		r44.PairwiseAccuracy+1e-9 >= r39.PairwiseAccuracy
}

func r44FormalPromotionGuard(report r44PromotionReport) (bool, string) {
	r39 := report.BaselineMetrics[modelR39]
	prior := report.BaselineMetrics[modelMarketPriorV2]
	r44 := report.R44Metrics
	reasons := make([]string, 0)
	if !report.LeakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if !report.AbsoluteR39Pass || !report.BeatsR39 {
		reasons = append(reasons, "does_not_absolutely_dominate_r39")
	}
	if !report.BeatsMarketRegimePrior {
		reasons = append(reasons, "does_not_beat_market_regime_prior_v2")
	}
	if !report.OverfitGuardPass {
		reasons = append(reasons, "overfit_guard_failed:"+report.OverfitGuardReason)
	}
	if r44.EVRankCorrelation < 0.45 {
		reasons = append(reasons, "ev_rank_below_0_45")
	}
	if r44.TopKEVHitRate < 0.6875 {
		reasons = append(reasons, "top_k_below_r41_0_6875")
	}
	if r44.LossIPOAvoidanceRate < 0.50 {
		reasons = append(reasons, "loss_avoidance_below_0_50")
	}
	if r44.ExpectedNetProfitErrorHKD > r39.ExpectedNetProfitErrorHKD {
		reasons = append(reasons, "net_error_worse_than_r39")
	}
	if r44.ExpectedNetProfitErrorHKD > 370.31 {
		reasons = append(reasons, "net_error_above_r39_reference_370_31")
	}
	if r44.DirectionAccuracy+1e-9 < r39.DirectionAccuracy {
		reasons = append(reasons, "direction_accuracy_below_r39")
	}
	if r44.ReturnMAE > r39.ReturnMAE {
		reasons = append(reasons, "mae_worse_than_r39")
	}
	if prior.Count > 0 && r44.TopKEVHitRate+1e-9 < prior.TopKEVHitRate {
		reasons = append(reasons, "top_k_below_market_regime_prior_v2")
	}
	if report.Diagnostics.AdjustedRows > 45 {
		reasons = append(reasons, "adjusted_rows_above_45")
	}
	if report.Diagnostics.SacrificedWinnersCount > report.Diagnostics.RemovedFalsePositivesCount {
		reasons = append(reasons, "sacrificed_winners_exceed_removed_false_positives")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r44_formal_promotion_guard_pass"
}

func renderR44PromotionMarkdown(report r44PromotionReport) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Model R44 Promotion Round\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- source_experiment_key: `%s`\n", report.SourceExperimentKey)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- absolute_r39_pass: `%t`\n", report.AbsoluteR39Pass)
	fmt.Fprintf(&b, "- overfit_guard_pass: `%t`\n", report.OverfitGuardPass)
	fmt.Fprintf(&b, "- beats_r39: `%t`\n", report.BeatsR39)
	fmt.Fprintf(&b, "- beats_market_regime_prior_v2: `%t`\n", report.BeatsMarketRegimePrior)
	fmt.Fprintf(&b, "- promotion_candidate: `%t`\n", report.PromotionCandidate)
	fmt.Fprintf(&b, "- promotion_reason: `%s`\n\n", report.PromotionReason)
	fmt.Fprintf(&b, "## Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|\n")
	writeR40MetricRow(&b, modelR39, report.BaselineMetrics[modelR39])
	writeR40MetricRow(&b, modelR31, report.BaselineMetrics[modelR31])
	writeR40MetricRow(&b, modelR29, report.BaselineMetrics[modelR29])
	writeR40MetricRow(&b, modelMarketPriorV2, report.BaselineMetrics[modelMarketPriorV2])
	writeR40MetricRow(&b, modelR40, report.R40Metrics)
	writeR40MetricRow(&b, modelR41, report.R41Metrics)
	writeR40MetricRow(&b, modelR44, report.R44Metrics)
	d := report.Diagnostics
	fmt.Fprintf(&b, "\n## Promotion Diagnostics\n\n")
	fmt.Fprintf(&b, "- adjusted_rows: `%d`\n", d.AdjustedRows)
	fmt.Fprintf(&b, "- active_batch_count: `%d`\n", d.ActiveBatchCount)
	fmt.Fprintf(&b, "- max_adjusted_rows_per_batch: `%d`\n", d.MaxAdjustedRowsPerBatch)
	fmt.Fprintf(&b, "- risk_penalty_count: `%d`\n", d.RiskPenaltyCount)
	fmt.Fprintf(&b, "- tail_bonus_count: `%d`\n", d.TailBonusCount)
	fmt.Fprintf(&b, "- r41_selected_negative_ipo_count: `%d`\n", d.R41SelectedNegativeIPOCount)
	fmt.Fprintf(&b, "- r44_selected_negative_ipo_count: `%d`\n", d.R44SelectedNegativeIPOCount)
	fmt.Fprintf(&b, "- removed_false_positives_count: `%d`\n", d.RemovedFalsePositivesCount)
	fmt.Fprintf(&b, "- sacrificed_winners_count: `%d`\n", d.SacrificedWinnersCount)
	fmt.Fprintf(&b, "- top_k_overlap_with_r41: `%.4f`\n", d.TopKOverlapWithR41)
	fmt.Fprintf(&b, "- top_k_overlap_with_actual: `%.4f`\n\n", d.TopKOverlapWithActual)
	fmt.Fprintf(&b, "## Next Step\n\n%s\n", report.NextStep)
	return b.String()
}
