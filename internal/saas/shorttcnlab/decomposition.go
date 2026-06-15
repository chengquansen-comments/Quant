package shorttcnlab

import (
	"fmt"
	"math"
	"math/rand"
	"os"
	"path/filepath"
	"sort"
	"time"
)

const (
	GoNoGoCompareReportName   = "short_research_go_no_go_compare_report.json"
	GoNoGoCompareManifestName = "short_research_go_no_go_compare_manifest.json"
)

func GoNoGoCompareReportPath(rootDir string) string {
	return filepath.Join(rootDir, GoNoGoCompareReportName)
}

func GoNoGoCompareManifestPath(rootDir string) string {
	return filepath.Join(rootDir, GoNoGoCompareManifestName)
}

func BuildAlphaDecompositionReport(bars []PriceBar, result PipelineResult) (AlphaDecompositionReport, error) {
	cfg := result.Config.Normalize()
	generated := time.Now().UTC().Format(time.RFC3339)
	fullRun, _ := runReplay(bars, result.ScoreSeries, cfg)
	full := decompositionScenario("full_current", "Frozen current surrogate scores with existing risk gate.", fullRun, bars, result.ScoreSeries, cfg, true, nil)

	audit := BaselineSemanticsAudit{
		Status: "pass",
		CheckedItems: []string{
			"same_symbol_interval",
			"same_bars",
			"same_fee_slippage",
			"same_execution_policy",
			"fixed_seed_controls",
			"no_parameter_selection",
		},
	}
	riskGroup, ok := riskFilterFeatureGroup(result.ModelBundle.FeatureSchema)
	if !ok {
		audit.Status = "unknown"
		audit.UnknownItems = append(audit.UnknownItems, "risk_filter_features")
		audit.Reason = "feature_schema contains no risk_filter_features group"
	}
	points, _, err := BuildFeaturePoints(cfg.Symbol, cfg.Timeframe, bars)
	if err != nil {
		audit.Status = "unknown"
		audit.UnknownItems = append(audit.UnknownItems, "feature_points")
		audit.Reason = err.Error()
	}

	riskOnly := DecompositionScenario{Name: "risk_filter_only_comparable", Comparable: false, Warnings: []string{"risk_filter_baseline_unavailable"}}
	scoreOnly := DecompositionScenario{Name: "score_only_no_risk_filter", Comparable: false, Warnings: []string{"score_only_baseline_unavailable"}}
	conditional := ConditionalScoreCalibration{RiskFilterSample: "risk_filter_on", Status: "unknown", UsableSignalHint: "unknown", Reason: "risk filter comparable sample unavailable"}
	if ok && err == nil {
		values := riskGroupValues(points, featureGroupIndexes(result.ModelBundle.FeatureSchema, riskGroup))
		riskScores := riskFilterOnlyScores(result.ScoreSeries, bars, values)
		riskRun, _ := runReplay(bars, riskScores, cfg)
		riskOnly = decompositionScenario("risk_filter_only_comparable", "Median risk-filter gate applied to the same frozen score stream.", riskRun, bars, riskScores, cfg, true, nil)

		masked := result.ModelBundle
		for _, idx := range featureGroupIndexes(result.ModelBundle.FeatureSchema, riskGroup) {
			if idx >= 0 && idx < len(masked.Weights) {
				masked.Weights[idx] = 0
			}
		}
		maskedScores, predictErr := PredictScoreSeries(masked, points)
		if predictErr != nil {
			scoreOnly.Warnings = []string{predictErr.Error()}
		} else {
			scoreRun, _ := runReplay(bars, maskedScores, cfg)
			scoreOnly = decompositionScenario("score_only_no_risk_filter", "Frozen model replay after zeroing risk_filter feature weights; no config writeback.", scoreRun, bars, maskedScores, cfg, true, nil)
		}
		conditional = conditionalScoreCalibration(bars, result.ScoreSeries, points, values)
	}

	randomScores := randomizedScoreSeries(result.ScoreSeries, 93017)
	randomRun, _ := runReplay(bars, randomScores, cfg)
	randomScenario := decompositionScenario("random_score", "Fixed-seed random score control preserving timestamps.", randomRun, bars, randomScores, cfg, true, nil)
	shuffledScores := shuffledScoreSeries(result.ScoreSeries, 93018)
	shuffledRun, _ := runReplay(bars, shuffledScores, cfg)
	shuffledScenario := decompositionScenario("shuffled_score", "Fixed-seed shuffled score control preserving score distribution and timestamps.", shuffledRun, bars, shuffledScores, cfg, true, nil)

	fullMinusRisk := full.Metrics.ROI - riskOnly.Metrics.ROI
	fullMinusRandom := full.Metrics.ROI - randomScenario.Metrics.ROI
	fullMinusShuffled := full.Metrics.ROI - shuffledScenario.Metrics.ROI
	scoreSpecificity := assessScoreSpecificity(full.Metrics.ROI, randomScenario.Metrics.ROI, shuffledScenario.Metrics.ROI)
	riskDominance := assessRiskDominance(full.Metrics.ROI, riskOnly.Metrics.ROI, result.Validation.RiskFilterAudit.Assessment.DependencyLevel)
	independentAlpha := assessIndependentAlpha(fullMinusRisk, scoreOnly.Metrics.ROI, scoreSpecificity, conditional.Status, audit.Status)
	blockers := decompositionBlockers(audit.Status, riskDominance, fullMinusRisk, scoreOnly.Metrics.ROI, scoreSpecificity, independentAlpha, conditional.Status)
	promotionBlockers := BasePromotionBlockers()
	for _, source := range [][]string{result.Verdict.PromotionBlockers, result.Validation.ValidationBlockers, blockers} {
		for _, blocker := range source {
			promotionBlockers = appendUnique(promotionBlockers, blocker)
		}
	}

	return AlphaDecompositionReport{
		Module:                      "shorttcn_model_lab",
		Symbol:                      cfg.Symbol,
		Interval:                    cfg.Timeframe,
		GeneratedAt:                 generated,
		ProductionEnabled:           false,
		PromoteAllowed:              false,
		ShadowOnly:                  true,
		IsDeepModel:                 false,
		DiagnosticsOnly:             true,
		ValidationOnly:              true,
		DecompositionOnly:           true,
		Verdict:                     "research",
		DecompositionVersion:        1,
		Note:                        "Research-only alpha decomposition. Fixed controls are not used for parameter selection.",
		BaselineSemanticsAudit:      audit,
		FullCurrent:                 full,
		RiskFilterOnlyComparable:    riskOnly,
		ScoreOnlyNoRiskFilter:       scoreOnly,
		RandomScore:                 randomScenario,
		ShuffledScore:               shuffledScenario,
		ConditionalScoreCalibration: conditional,
		FullMinusRiskFilterOnlyROI:  fullMinusRisk,
		FullMinusRandomScoreROI:     fullMinusRandom,
		FullMinusShuffledScoreROI:   fullMinusShuffled,
		ScoreIncrementalLiftROI:     fullMinusRisk,
		ScoreSpecificity:            scoreSpecificity,
		IndependentShortTCNAlpha:    independentAlpha,
		RiskFilterDominance:         riskDominance,
		DecompositionBlockers:       blockers,
		PromotionBlockers:           promotionBlockers,
	}, nil
}

func BuildResearchGoNoGoReport(result PipelineResult) ResearchGoNoGoReport {
	cfg := result.Config.Normalize()
	decomp := result.Decomposition
	oosStatus := result.Validation.OOSHoldout.HoldoutPassHint
	if oosStatus == "" {
		oosStatus = "unknown"
	}
	scoreMarginalEdge := assessScoreMarginalEdge(decomp.ScoreIncrementalLiftROI)
	conditions := []GoNoGoCondition{
		condition("baseline_semantics_no_fail", statusFromBool(decomp.BaselineSemanticsAudit.Status == "pass"), "baseline semantics audit status="+decomp.BaselineSemanticsAudit.Status),
		condition("full_current_beats_risk_filter_only", statusFromBool(decomp.FullMinusRiskFilterOnlyROI > 0.05), fmt.Sprintf("full_minus_risk_filter_only_roi=%.6f", decomp.FullMinusRiskFilterOnlyROI)),
		condition("score_only_not_fail", statusFromBool(decomp.ScoreOnlyNoRiskFilter.Metrics.ROI > -0.05), fmt.Sprintf("score_only_roi=%.6f", decomp.ScoreOnlyNoRiskFilter.Metrics.ROI)),
		condition("full_beats_random_score", statusFromBool(decomp.FullMinusRandomScoreROI > 0.05), fmt.Sprintf("full_minus_random_score_roi=%.6f", decomp.FullMinusRandomScoreROI)),
		condition("conditional_score_edge_exists", statusFromBool(decomp.ConditionalScoreCalibration.Status == "strong" || decomp.ConditionalScoreCalibration.Status == "weak"), "conditional_score_edge="+decomp.ConditionalScoreCalibration.Status),
		condition("score_incremental_lift_positive", statusFromBool(decomp.ScoreIncrementalLiftROI > 0), fmt.Sprintf("score_incremental_lift_roi=%.6f", decomp.ScoreIncrementalLiftROI)),
		condition("score_specificity_not_weak", statusFromBool(decomp.ScoreSpecificity == "pass"), "score_specificity="+decomp.ScoreSpecificity),
		condition("independent_alpha_proven_or_weak", statusFromBool(decomp.IndependentShortTCNAlpha == "weak"), "independent_shorttcn_alpha="+decomp.IndependentShortTCNAlpha),
		condition("oos_not_fail", statusFromBool(oosStatus != "fail"), "oos_status="+oosStatus),
	}
	noGo := goNoGoReasons(result, scoreMarginalEdge)
	recommendation := researchRecommendation(result, scoreMarginalEdge, noGo)
	promotionBlockers := BasePromotionBlockers()
	for _, source := range [][]string{result.Verdict.PromotionBlockers, result.Validation.ValidationBlockers, decomp.DecompositionBlockers, noGo} {
		for _, blocker := range source {
			promotionBlockers = appendUnique(promotionBlockers, blocker)
		}
	}

	return ResearchGoNoGoReport{
		Module:                   "shorttcn_model_lab",
		Symbol:                   cfg.Symbol,
		Interval:                 cfg.Timeframe,
		GeneratedAt:              time.Now().UTC().Format(time.RFC3339),
		ProductionEnabled:        false,
		PromoteAllowed:           false,
		ShadowOnly:               true,
		IsDeepModel:              false,
		DiagnosticsOnly:          true,
		ValidationOnly:           true,
		DecompositionOnly:        true,
		GoNoGoOnly:               true,
		Verdict:                  "research",
		ResearchRecommendation:   recommendation,
		IndependentShortTCNAlpha: decomp.IndependentShortTCNAlpha,
		RiskFilterDominance:      decomp.RiskFilterDominance,
		ScoreMarginalEdge:        scoreMarginalEdge,
		ScoreSpecificity:         decomp.ScoreSpecificity,
		OOSStatus:                oosStatus,
		BaselineSemanticsStatus:  decomp.BaselineSemanticsAudit.Status,
		DecisionInputs: GoNoGoDecisionInputs{
			FullCurrentROI:             decomp.FullCurrent.Metrics.ROI,
			RiskFilterOnlyROI:          decomp.RiskFilterOnlyComparable.Metrics.ROI,
			ScoreOnlyROI:               decomp.ScoreOnlyNoRiskFilter.Metrics.ROI,
			RandomScoreROI:             decomp.RandomScore.Metrics.ROI,
			ShuffledScoreROI:           decomp.ShuffledScore.Metrics.ROI,
			FullMinusRiskFilterOnlyROI: decomp.FullMinusRiskFilterOnlyROI,
			FullMinusRandomScoreROI:    decomp.FullMinusRandomScoreROI,
			ScoreIncrementalLiftROI:    decomp.ScoreIncrementalLiftROI,
			ConditionalScoreEdge:       decomp.ConditionalScoreCalibration.Status,
			OOSHoldoutROI:              result.Validation.OOSHoldout.HoldoutROI,
			RiskFilterDependencyLevel:  result.Validation.RiskFilterAudit.Assessment.DependencyLevel,
		},
		GoConditions:          conditions,
		NoGoReasons:           noGo,
		RecommendedNextAction: recommendedNextActions(recommendation),
		PromotionBlockers:     promotionBlockers,
	}
}

func WriteGoNoGoCompareReport(rootDir, symbol string, intervals []string) (ResearchGoNoGoCompareReport, error) {
	if err := os.MkdirAll(rootDir, 0755); err != nil {
		return ResearchGoNoGoCompareReport{}, err
	}
	report, err := BuildGoNoGoCompareReport(rootDir, symbol, intervals)
	if err != nil {
		return ResearchGoNoGoCompareReport{}, err
	}
	if err := writeJSON(GoNoGoCompareReportPath(rootDir), report); err != nil {
		return ResearchGoNoGoCompareReport{}, err
	}
	if err := writeGoNoGoCompareManifest(rootDir, report); err != nil {
		return ResearchGoNoGoCompareReport{}, err
	}
	return report, nil
}

func BuildGoNoGoCompareReport(rootDir, symbol string, intervals []string) (ResearchGoNoGoCompareReport, error) {
	generated := time.Now().UTC().Format(time.RFC3339)
	reports := make(map[string]ResearchGoNoGoReport, len(intervals))
	missing := make([]string, 0)
	for _, interval := range intervals {
		path := ArtifactPaths(filepath.Join(rootDir, interval))["go_no_go"]
		var report ResearchGoNoGoReport
		if err := ReadJSON(path, &report); err != nil {
			if os.IsNotExist(err) {
				missing = append(missing, filepath.ToSlash(path))
				continue
			}
			return ResearchGoNoGoCompareReport{}, err
		}
		reports[interval] = report
	}
	intervalRecommendations := make(map[string]string, len(intervals))
	blockers := BasePromotionBlockers()
	for _, interval := range intervals {
		if report, ok := reports[interval]; ok {
			intervalRecommendations[interval] = report.ResearchRecommendation
			for _, blocker := range report.PromotionBlockers {
				blockers = appendUnique(blockers, blocker)
			}
		} else {
			intervalRecommendations[interval] = "data_needed_retest"
			blockers = appendUnique(blockers, "data_needed_retest")
		}
	}
	overall, reasons := overallGoNoGoRecommendation(reports, missing)
	return ResearchGoNoGoCompareReport{
		Module:                        "shorttcn_model_lab",
		Symbol:                        symbol,
		Intervals:                     intervals,
		GeneratedAt:                   generated,
		ProductionEnabled:             false,
		PromoteAllowed:                false,
		ShadowOnly:                    true,
		IsDeepModel:                   false,
		DiagnosticsOnly:               true,
		ValidationOnly:                true,
		DecompositionOnly:             true,
		GoNoGoOnly:                    true,
		Verdict:                       "research",
		MissingArtifacts:              missing,
		IntervalRecommendations:       intervalRecommendations,
		OverallResearchRecommendation: overall,
		DecisionSummary:               goNoGoDecisionSummary(reports),
		StopOrContinueReason:          reasons,
		PromotionBlockers:             blockers,
	}, nil
}

func decompositionScenario(name, description string, run replayRun, bars []PriceBar, scores []ScorePoint, cfg Config, comparable bool, warnings []string) DecompositionScenario {
	x2 := replayWithCostOnly(bars, scores, cfg, 2, 2)
	x3 := replayWithCostOnly(bars, scores, cfg, 3, 3)
	return DecompositionScenario{
		Name:        name,
		Description: description,
		Metrics:     run.Metrics,
		CostX2ROI:   x2.Metrics.ROI,
		CostX3ROI:   x3.Metrics.ROI,
		Comparable:  comparable,
		Warnings:    warnings,
	}
}

func replayWithCostOnly(bars []PriceBar, scores []ScorePoint, cfg Config, feeMultiplier, slippageMultiplier float64) replayRun {
	stressed := cfg.Normalize()
	stressed.Replay.FeeRate *= feeMultiplier
	stressed.Replay.Slippage *= slippageMultiplier
	run, _ := runReplay(bars, scores, stressed)
	return run
}

func riskFilterFeatureGroup(schema FeatureSchema) (FeatureGroup, bool) {
	for _, group := range featureGroups(schema) {
		if group.Name == "risk_filter_features" && len(group.Features) > 0 {
			return group, true
		}
	}
	return FeatureGroup{}, false
}

func riskFilterOnlyScores(scores []ScorePoint, bars []PriceBar, values []float64) []ScorePoint {
	clean := finiteValues(values)
	sort.Float64s(clean)
	threshold := percentile(clean, 0.5)
	valueByTime := riskValueByTime(bars, values)
	out := make([]ScorePoint, 0, len(scores))
	for _, score := range scores {
		if valueByTime[score.ExecutionBarTime] < threshold {
			score.ShortTargetPosition = 0
			score.ShortAction = ActionFlat
			score.ShortRiskScore = 90
			score.ShortExpectedEdge = 0
		}
		out = append(out, score)
	}
	return out
}

func randomizedScoreSeries(scores []ScorePoint, seed int64) []ScorePoint {
	if len(scores) == 0 {
		return nil
	}
	rng := rand.New(rand.NewSource(seed))
	out := make([]ScorePoint, 0, len(scores))
	for _, score := range scores {
		r := rng.Float64()
		score.ShortExpectedEdge = (rng.Float64() - 0.5) * 0.02
		score.ShortRiskScore = 40 + rng.Float64()*45
		score.ShortBuyScore = 35 + rng.Float64()*45
		score.ShortSellScore = 35 + rng.Float64()*45
		score.ShortTargetPosition = 0
		score.ShortAction = ActionHold
		if r > 0.80 {
			score.ShortTargetPosition = 0.25
			score.ShortAction = ActionLongSmall
		}
		if r > 0.94 {
			score.ShortTargetPosition = 0.50
			score.ShortAction = ActionLongMedium
		}
		if r < 0.12 {
			score.ShortAction = ActionFlat
		}
		out = append(out, score)
	}
	return out
}

func shuffledScoreSeries(scores []ScorePoint, seed int64) []ScorePoint {
	out := append([]ScorePoint(nil), scores...)
	if len(out) < 2 {
		return out
	}
	rng := rand.New(rand.NewSource(seed))
	perm := rng.Perm(len(out))
	original := append([]ScorePoint(nil), scores...)
	for i := range out {
		src := original[perm[i]]
		out[i].ShortBuyScore = src.ShortBuyScore
		out[i].ShortSellScore = src.ShortSellScore
		out[i].ShortHoldScore = src.ShortHoldScore
		out[i].ShortRiskScore = src.ShortRiskScore
		out[i].ShortExpectedEdge = src.ShortExpectedEdge
		out[i].ShortTargetPosition = src.ShortTargetPosition
		out[i].ShortAction = src.ShortAction
		out[i].ModelConfidence = src.ModelConfidence
	}
	return out
}

func conditionalScoreCalibration(bars []PriceBar, scores []ScorePoint, points []FeaturePoint, riskValues []float64) ConditionalScoreCalibration {
	clean := finiteValues(riskValues)
	if len(clean) < 10 {
		return ConditionalScoreCalibration{RiskFilterSample: "risk_filter_on", Status: "unknown", UsableSignalHint: "unknown", Reason: "insufficient risk filter values"}
	}
	sort.Float64s(clean)
	riskThreshold := percentile(clean, 0.5)
	valueByTime := riskValueByTime(bars, riskValues)
	barIndex := make(map[int64]int, len(bars))
	for i, bar := range bars {
		barIndex[bar.OpenTime] = i
	}
	type row struct {
		score float64
		ret   float64
	}
	rows := make([]row, 0, len(scores))
	for _, score := range scores {
		if valueByTime[score.ExecutionBarTime] < riskThreshold {
			continue
		}
		idx, ok := barIndex[score.ExecutionBarTime]
		if !ok || idx+1 >= len(bars) {
			continue
		}
		rows = append(rows, row{score: score.ShortExpectedEdge, ret: safeDiv(bars[idx+1].Open, bars[idx].Open) - 1})
	}
	if len(rows) < 30 {
		return ConditionalScoreCalibration{RiskFilterSample: "risk_filter_on", Status: "unknown", UsableSignalHint: "unknown", SampleCount: len(rows), Reason: "insufficient risk-filter-on score rows"}
	}
	sort.Slice(rows, func(i, j int) bool { return rows[i].score < rows[j].score })
	buckets := 5
	means := make([]float64, 0, buckets)
	for b := 0; b < buckets; b++ {
		start := b * len(rows) / buckets
		end := (b + 1) * len(rows) / buckets
		if start >= end {
			continue
		}
		returns := make([]float64, 0, end-start)
		for _, item := range rows[start:end] {
			returns = append(returns, item.ret)
		}
		means = append(means, average(returns))
	}
	if len(means) < 3 {
		return ConditionalScoreCalibration{RiskFilterSample: "risk_filter_on", Status: "unknown", UsableSignalHint: "unknown", SampleCount: len(rows), Reason: "insufficient score buckets"}
	}
	middle := means[len(means)/2]
	topEdge := means[len(means)-1] - middle
	bottomEdge := means[0] - middle
	status := "none"
	if topEdge > 0.002 {
		status = "strong"
	} else if topEdge > 0.0002 {
		status = "weak"
	}
	return ConditionalScoreCalibration{
		RiskFilterSample:         "risk_filter_on",
		Status:                   status,
		TopBucketEdgeVsMiddle:    topEdge,
		BottomBucketEdgeVsMiddle: bottomEdge,
		UsableSignalHint:         status,
		BucketCount:              len(means),
		SampleCount:              len(rows),
	}
}

func assessScoreSpecificity(full, random, shuffled float64) string {
	randomGap := full - random
	shuffledGap := full - shuffled
	if randomGap > 0.10 && shuffledGap > 0.10 {
		return "pass"
	}
	if randomGap > 0 && shuffledGap > 0 {
		return "weak"
	}
	return "fail"
}

func assessRiskDominance(full, riskOnly float64, validationDependency string) string {
	if validationDependency == "high" || (full > 0 && riskOnly >= full*0.90) || riskOnly > full {
		return "high"
	}
	if validationDependency == "medium" || math.Abs(full-riskOnly) < 0.10 {
		return "medium"
	}
	return "low"
}

func assessIndependentAlpha(lift, scoreOnlyROI float64, specificity, conditional, auditStatus string) string {
	if auditStatus == "unknown" {
		return "unknown"
	}
	if lift > 0.05 && scoreOnlyROI > -0.05 && specificity == "pass" && (conditional == "weak" || conditional == "strong") {
		return "weak"
	}
	return "not_proven"
}

func assessScoreMarginalEdge(lift float64) string {
	if lift > 0.05 {
		return "positive"
	}
	if lift > 0 {
		return "weak"
	}
	return "none"
}

func decompositionBlockers(auditStatus, riskDominance string, lift, scoreOnlyROI float64, specificity, independentAlpha, conditional string) []string {
	blockers := []string{"decomposition_only_no_parameter_selection"}
	if auditStatus == "fail" {
		blockers = appendUnique(blockers, "baseline_semantics_fail")
	}
	if auditStatus == "unknown" {
		blockers = appendUnique(blockers, "baseline_semantics_unknown")
	}
	if riskDominance == "high" {
		blockers = appendUnique(blockers, "risk_filter_rule_dominance")
	}
	if lift <= 0 {
		blockers = appendUnique(blockers, "short_score_marginal_edge_unproven")
	}
	if scoreOnlyROI <= -0.05 {
		blockers = appendUnique(blockers, "score_only_edge_absent")
	}
	if specificity != "pass" {
		blockers = appendUnique(blockers, "score_specificity_weak")
	}
	if independentAlpha == "not_proven" {
		blockers = appendUnique(blockers, "independent_alpha_not_proven")
	}
	if conditional == "none" || conditional == "unknown" {
		blockers = appendUnique(blockers, "conditional_score_edge_absent")
	}
	return blockers
}

func goNoGoReasons(result PipelineResult, scoreMarginalEdge string) []string {
	reasons := make([]string, 0)
	for _, blocker := range append([]string{}, result.Validation.ValidationBlockers...) {
		switch blocker {
		case "weak_oos_holdout", "risk_filter_rule_dominance":
			reasons = appendUnique(reasons, blocker)
		}
	}
	for _, blocker := range result.Decomposition.DecompositionBlockers {
		switch blocker {
		case "short_score_marginal_edge_unproven", "score_only_edge_absent", "score_specificity_weak", "independent_alpha_not_proven", "conditional_score_edge_absent", "baseline_semantics_unknown", "baseline_semantics_fail":
			reasons = appendUnique(reasons, blocker)
		}
	}
	if scoreMarginalEdge == "none" {
		reasons = appendUnique(reasons, "short_score_marginal_edge_unproven")
	}
	return reasons
}

func researchRecommendation(result PipelineResult, scoreMarginalEdge string, noGo []string) string {
	decomp := result.Decomposition
	if decomp.BaselineSemanticsAudit.Status == "unknown" || decomp.BaselineSemanticsAudit.Status == "fail" {
		return "data_needed_retest"
	}
	if decomp.RiskFilterOnlyComparable.Metrics.ROI > decomp.FullCurrent.Metrics.ROI+0.05 && decomp.RiskFilterDominance == "high" && decomp.IndependentShortTCNAlpha == "not_proven" {
		return "pivot_to_risk_filter_baseline"
	}
	archiveSignals := 0
	for _, reason := range []string{"weak_oos_holdout", "risk_filter_rule_dominance", "short_score_marginal_edge_unproven", "score_only_edge_absent", "score_specificity_weak", "independent_alpha_not_proven", "conditional_score_edge_absent"} {
		if containsString(noGo, reason) {
			archiveSignals++
		}
	}
	if result.Config.Timeframe == "1h" && archiveSignals >= 4 {
		return "archive_shorttcn_surrogate"
	}
	if archiveSignals >= 6 {
		return "archive_shorttcn_surrogate"
	}
	if decomp.IndependentShortTCNAlpha == "not_proven" || decomp.RiskFilterDominance == "high" || result.Validation.OOSHoldout.HoldoutPassHint == "fail" || scoreMarginalEdge != "positive" {
		return "pause_shorttcn_score_research"
	}
	return "continue_shorttcn_score_research"
}

func recommendedNextActions(recommendation string) []string {
	actions := []string{"do_not_produce", "do_not_optimize_thresholds", "do_not_expand_model_complexity"}
	switch recommendation {
	case "pivot_to_risk_filter_baseline":
		actions = append(actions, "separate_risk_filter_research_baseline")
	case "archive_shorttcn_surrogate":
		actions = append(actions, "archive_or_pivot_based_on_decomposition")
	case "data_needed_retest":
		actions = append(actions, "refresh_data_and_retest_comparability")
	default:
		actions = append(actions, "archive_or_pivot_based_on_decomposition")
	}
	return actions
}

func condition(name, status, reason string) GoNoGoCondition {
	return GoNoGoCondition{Condition: name, Status: status, Reason: reason}
}

func statusFromBool(ok bool) string {
	if ok {
		return "pass"
	}
	return "fail"
}

func overallGoNoGoRecommendation(reports map[string]ResearchGoNoGoReport, missing []string) (string, []string) {
	if len(missing) > 0 {
		return "data_needed_retest", []string{"missing go/no-go artifacts; retest after artifacts exist"}
	}
	one, hasOne := reports["1h"]
	four, hasFour := reports["4h"]
	if !hasOne || !hasFour {
		return "data_needed_retest", []string{"one or more interval recommendations are unavailable"}
	}
	reasons := []string{
		"1h recommendation=" + one.ResearchRecommendation,
		"4h recommendation=" + four.ResearchRecommendation,
	}
	if four.ResearchRecommendation == "pivot_to_risk_filter_baseline" {
		reasons = append(reasons, "4h decomposition is risk-filter dominated; score alpha is not independently proven")
		return "pivot_to_risk_filter_baseline", reasons
	}
	if one.ResearchRecommendation == "archive_shorttcn_surrogate" && four.ResearchRecommendation == "archive_shorttcn_surrogate" {
		reasons = append(reasons, "both intervals fail go/no-go criteria")
		return "archive_shorttcn_surrogate", reasons
	}
	if four.ResearchRecommendation == "continue_shorttcn_score_research" {
		reasons = append(reasons, "4h passes minimum score research continuation criteria")
		return "continue_shorttcn_score_research", reasons
	}
	if one.ResearchRecommendation == "data_needed_retest" || four.ResearchRecommendation == "data_needed_retest" {
		reasons = append(reasons, "data or comparability issue blocks a firm conclusion")
		return "data_needed_retest", reasons
	}
	return "pause_shorttcn_score_research", append(reasons, "minimum continuation criteria are not met")
}

func goNoGoDecisionSummary(reports map[string]ResearchGoNoGoReport) GoNoGoDecisionSummary {
	fourRole := "unknown"
	independent := "unknown"
	riskDominance := "unknown"
	if four, ok := reports["4h"]; ok {
		independent = four.IndependentShortTCNAlpha
		riskDominance = four.RiskFilterDominance
		switch {
		case four.RiskFilterDominance == "high":
			fourRole = "risk_filter_dominated_research"
		case four.IndependentShortTCNAlpha == "weak":
			fourRole = "independent_alpha_candidate"
		case four.ScoreMarginalEdge == "weak":
			fourRole = "weak_score_research"
		}
	}
	oneRole := "unknown"
	if one, ok := reports["1h"]; ok {
		if one.ResearchRecommendation == "archive_shorttcn_surrogate" || one.ResearchRecommendation == "pause_shorttcn_score_research" || one.ResearchRecommendation == "pivot_to_risk_filter_baseline" {
			oneRole = "weak_or_negative_evidence"
		}
	}
	return GoNoGoDecisionSummary{
		OneHourRole:              oneRole,
		FourHourRole:             fourRole,
		IndependentShortTCNAlpha: independent,
		RiskFilterDominance:      riskDominance,
		ProductionRecommendation: "do_not_produce",
	}
}

func writeGoNoGoCompareManifest(rootDir string, report ResearchGoNoGoCompareReport) error {
	hash, err := fileSHA256(GoNoGoCompareReportPath(rootDir))
	if err != nil {
		return fmt.Errorf("hash artifact %s: %w", filepath.ToSlash(GoNoGoCompareReportPath(rootDir)), err)
	}
	manifest := ArtifactManifest{
		Module:      "shorttcn_model_lab",
		Symbol:      report.Symbol,
		Interval:    "compare",
		GeneratedAt: report.GeneratedAt,
		Artifacts: []ArtifactManifestItem{{
			Name:   GoNoGoCompareReportName,
			Path:   filepath.ToSlash(GoNoGoCompareReportPath(rootDir)),
			SHA256: hash,
		}},
		ProductionEnabled: false,
		PromoteAllowed:    false,
		ShadowOnly:        true,
		IsDeepModel:       false,
		Verdict:           "research",
		PromotionBlockers: report.PromotionBlockers,
	}
	return writeJSON(GoNoGoCompareManifestPath(rootDir), manifest)
}
