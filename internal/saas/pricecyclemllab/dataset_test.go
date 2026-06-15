package pricecyclemllab

import (
	"context"
	"testing"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/pricecycleml"
)

func TestBuildDatasetUsesFutureOnlyForLabels(t *testing.T) {
	rows := syntheticKLines(720)
	cfg := DatasetConfig{
		WarmupBars: 120,
		Horizons: LabelHorizons{
			ShortBars:  10,
			MediumBars: 20,
			LongBars:   40,
		},
	}
	base, err := BuildDatasetFromKLines("BTCUSDT", "1d", rows, pricecycleml.DefaultConfig(), cfg)
	if err != nil {
		t.Fatal(err)
	}
	mutated := append([]store.KLine(nil), rows...)
	mutated[350].Close *= 0.55
	mutated[350].Open = mutated[350].Close
	mutated[350].High = mutated[350].Close
	mutated[350].Low = mutated[350].Close
	got, err := BuildDatasetFromKLines("BTCUSDT", "1d", mutated, pricecycleml.DefaultConfig(), cfg)
	if err != nil {
		t.Fatal(err)
	}
	rowIndex := -1
	for i, row := range base.Rows {
		if row.BarIndex == 320 {
			rowIndex = i
			break
		}
	}
	if rowIndex == -1 {
		t.Fatal("expected row at bar index 320")
	}
	if !sameFloatSlice(base.Rows[rowIndex].TCNFeatures, got.Rows[rowIndex].TCNFeatures) {
		t.Fatal("future price mutation changed current feature vector")
	}
	if base.Rows[rowIndex].Labels.DrawdownRiskScore == got.Rows[rowIndex].Labels.DrawdownRiskScore {
		t.Fatal("future price mutation should affect future-risk label")
	}
	if !AuditDatasetFeaturePolicy(base) {
		t.Fatal("expected allowed BTC OHLC and cycle feature names")
	}
	if base.Rows[rowIndex].ResidualLabels.LabelTeacherTargetPosition < 0 || base.Rows[rowIndex].ResidualLabels.LabelTeacherTargetPosition > 1 {
		t.Fatalf("expected residual teacher target in [0,1], got %.4f", base.Rows[rowIndex].ResidualLabels.LabelTeacherTargetPosition)
	}
	if base.Rows[rowIndex].ResidualLabels.LabelShouldIncreaseVsRule &&
		base.Rows[rowIndex].ResidualLabels.LabelShouldReduceVsRule {
		t.Fatal("residual labels cannot request both increase and reduce")
	}
}

func TestTrainBundlePredictLatestProducesRuntimeScores(t *testing.T) {
	rows := syntheticKLines(780)
	cfg := DatasetConfig{
		WarmupBars: 140,
		Horizons: LabelHorizons{
			ShortBars:  10,
			MediumBars: 25,
			LongBars:   50,
		},
	}
	dataset, err := BuildDatasetFromKLines("BTCUSDT", "1d", rows, pricecycleml.DefaultConfig(), cfg)
	if err != nil {
		t.Fatal(err)
	}
	bundle, err := TrainBundle(dataset, TrainerConfig{
		TrainRatio:   0.80,
		Epochs:       90,
		LearningRate: 0.05,
		L2:           0.001,
	})
	if err != nil {
		t.Fatal(err)
	}
	points, err := BuildFeaturePointsFromKLines(rows, pricecycleml.DefaultConfig(), cfg)
	if err != nil {
		t.Fatal(err)
	}
	inference, err := PredictLatest(bundle, points)
	if err != nil {
		t.Fatal(err)
	}
	assertScoreLayer(t, inference.TCNScores)
	assertScoreLayer(t, inference.PatchTSTScores)
	if _, ok := inference.RuntimeStatePatch["tcn_scores"]; !ok {
		t.Fatalf("expected tcn_scores in runtime patch: %#v", inference.RuntimeStatePatch)
	}
	if _, ok := inference.RuntimeStatePatch["patchtst_scores"]; !ok {
		t.Fatalf("expected patchtst_scores in runtime patch: %#v", inference.RuntimeStatePatch)
	}
}

func TestPredictScoreSeriesAndReplayReport(t *testing.T) {
	rows := syntheticKLines(780)
	cfg := DatasetConfig{
		WarmupBars: 140,
		Horizons: LabelHorizons{
			ShortBars:  10,
			MediumBars: 25,
			LongBars:   50,
		},
	}
	dataset, err := BuildDatasetFromKLines("BTCUSDT", "1d", rows, pricecycleml.DefaultConfig(), cfg)
	if err != nil {
		t.Fatal(err)
	}
	bundle, err := TrainBundle(dataset, TrainerConfig{
		TrainRatio:   0.80,
		Epochs:       60,
		LearningRate: 0.05,
		L2:           0.001,
	})
	if err != nil {
		t.Fatal(err)
	}
	points, err := BuildFeaturePointsFromKLines(rows, pricecycleml.DefaultConfig(), cfg)
	if err != nil {
		t.Fatal(err)
	}
	series, err := PredictScoreSeries(bundle, points)
	if err != nil {
		t.Fatal(err)
	}
	if len(series.Points) != len(points) {
		t.Fatalf("score series point count mismatch: got %d want %d", len(series.Points), len(points))
	}
	if series.Metadata.ModelType != ModelTypeGoLinearSurrogate || series.Metadata.IsDeepModel {
		t.Fatalf("expected score series to identify Go surrogate metadata: %#v", series.Metadata)
	}
	if series.ExecutionMode != ExecutionModeNextBarOpen {
		t.Fatalf("expected t+1 execution mode, got %q", series.ExecutionMode)
	}
	if len(series.Points) > 1 && series.Points[0].AsOf.DecisionForOpenTimeMS != series.Points[1].OpenTimeMS {
		t.Fatalf("expected first score to execute on next bar")
	}
	if series.Points[0].RawModelConfidence != series.Points[0].ModelConfidence {
		t.Fatalf("raw model confidence should retain original value: raw=%.6f model=%.6f", series.Points[0].RawModelConfidence, series.Points[0].ModelConfidence)
	}
	if series.Points[0].CalibratedConfidence <= 0 || series.Points[0].CalibratedConfidence > 1 {
		t.Fatalf("calibrated confidence out of range: %.6f", series.Points[0].CalibratedConfidence)
	}
	report, err := BuildReplayReport(context.Background(), rows, dataset, bundle, series, pricecycleml.DefaultParams())
	if err != nil {
		t.Fatal(err)
	}
	if report.ScorePointCount != len(points) {
		t.Fatalf("replay score count mismatch: got %d want %d", report.ScorePointCount, len(points))
	}
	if report.RuleOnly.DecisionCount == 0 || report.ModelReplay.DecisionCount == 0 {
		t.Fatalf("expected replay decisions, got rule=%d model=%d", report.RuleOnly.DecisionCount, report.ModelReplay.DecisionCount)
	}
	if !report.NoLookaheadPassed {
		t.Fatal("expected no-lookahead validation to pass")
	}
	if !report.FeatureAuditPassed {
		t.Fatal("expected feature audit to pass")
	}
	if report.NegativeControls == nil {
		t.Fatal("expected negative controls report")
	}
	if report.Attribution == nil {
		t.Fatal("expected replay attribution")
	}
	if report.PromoteReview == nil {
		t.Fatal("expected model replay promote review")
	}
	if report.NegativeControlDiagnosis == nil {
		t.Fatal("expected negative control diagnosis")
	}
	if report.ExposureMatchedControls == nil {
		t.Fatal("expected exposure-matched controls")
	}
	if report.MultiSeedShuffledTest == nil || report.MultiSeedShuffledTest.SeedCount != 50 {
		t.Fatal("expected 50-seed shuffled significance report")
	}
	if report.ExposureMatchThreshold == nil {
		t.Fatal("expected exposure match threshold audit")
	}
	if report.LabelPurgeAudit == nil {
		t.Fatal("expected label purge audit")
	}
	if report.WalkForward != nil && report.WalkForward.FoldFailureDiagnosis == nil {
		t.Fatal("expected walk-forward fold failure diagnosis")
	}
	if report.WalkForward == nil || report.WalkForward.Leaderboard == nil || len(report.WalkForward.Leaderboard.Candidates) == 0 {
		t.Fatal("expected WFO-first leaderboard candidates")
	}
	if report.ModelWeightAblation == nil || len(report.ModelWeightAblation.Runs) == 0 {
		t.Fatal("expected model weight ablation runs")
	}
	if report.ResidualOverrideExperiment == nil || len(report.ResidualOverrideExperiment.Runs) != 3 {
		t.Fatal("expected residual override experiment matrix")
	}
	if findWFOCandidate(report.WalkForward, "residual_conservative_v2") == nil {
		t.Fatal("expected residual_conservative_v2 in WFO leaderboard")
	}
	if report.WalkForward != nil && len(report.WalkForward.Folds) > 0 && len(report.WalkForward.DecisionAttribution) == 0 {
		t.Fatal("expected WFO decision attribution")
	}
	if report.ConfidenceBinAnalysis == nil || len(report.ConfidenceBinAnalysis.Bins) != 5 {
		t.Fatal("expected five confidence bins")
	}
	if report.RuleAlphaMatrix == nil || len(report.RuleAlphaMatrix.Runs) == 0 {
		t.Fatal("expected rule alpha matrix runs")
	}
	if report.RuleAlphaMatrix.BaselineStrategyID != "cyclepivot-btc-spot" || report.RuleAlphaMatrix.BestCandidate == "" {
		t.Fatalf("expected rule alpha summary: %#v", report.RuleAlphaMatrix)
	}
	baselineRuleRun := findRuleAlphaRun(report.RuleAlphaMatrix.Runs, "cyclepivot-btc-spot")
	if baselineRuleRun == nil || baselineRuleRun.WalkForward == nil {
		t.Fatalf("expected cyclepivot baseline rule alpha WFO: %#v", baselineRuleRun)
	}
	if !report.RuleAlphaMatrix.NoLookaheadPassed {
		t.Fatal("expected rule alpha no-lookahead audit to pass")
	}
	if report.ActionPolicyMatrix == nil || len(report.ActionPolicyMatrix.Runs) == 0 {
		t.Fatal("expected action policy matrix runs")
	}
	if report.ActionPolicyMatrix.DefaultPolicy != actionPolicyDefault || report.ActionPolicyMatrix.BestPolicy == "" {
		t.Fatalf("expected action policy summary: %#v", report.ActionPolicyMatrix)
	}
	if findWFOCandidate(report.WalkForward, actionPolicyDefault) == nil {
		t.Fatal("expected default action policy in WFO leaderboard")
	}
	defaultActionRun := findActionPolicyRun(report.ActionPolicyMatrix.Runs, actionPolicyDefault)
	if defaultActionRun == nil || len(defaultActionRun.BinAttribution) != 5 {
		t.Fatalf("expected default action policy bin attribution: %#v", defaultActionRun)
	}
	if defaultActionRun.MinActiveBinSamples != actionPolicyMinActiveBinSamples || defaultActionRun.ActiveSampleCount == 0 {
		t.Fatalf("expected action policy activation audit: %#v", defaultActionRun)
	}
	if report.WalkForward != nil && len(report.WalkForward.Folds) > 0 && defaultActionRun.WalkForward == nil {
		t.Fatal("expected default action policy WFO summary")
	}
	bars := barsFromKLines(rows)
	firstMultiSeed, err := buildMultiSeedShuffledTest(context.Background(), bars, report.EvalStartMS, pricecycleml.DefaultParams(), series, modelReplayMetricsFromView(report.ModelReplay), 5, 1000)
	if err != nil {
		t.Fatal(err)
	}
	secondMultiSeed, err := buildMultiSeedShuffledTest(context.Background(), bars, report.EvalStartMS, pricecycleml.DefaultParams(), series, modelReplayMetricsFromView(report.ModelReplay), 5, 1000)
	if err != nil {
		t.Fatal(err)
	}
	if len(firstMultiSeed.Runs) != len(secondMultiSeed.Runs) {
		t.Fatal("expected reproducible multi-seed run count")
	}
	for i := range firstMultiSeed.Runs {
		if firstMultiSeed.Runs[i].ROI != secondMultiSeed.Runs[i].ROI || firstMultiSeed.Runs[i].MAR != secondMultiSeed.Runs[i].MAR {
			t.Fatalf("multi-seed run %d is not reproducible", i)
		}
	}
}

func TestFutureOHLCDoesNotChangePastModelReplayScore(t *testing.T) {
	rows := syntheticKLines(780)
	cfg := DatasetConfig{
		WarmupBars: 140,
		Horizons: LabelHorizons{
			ShortBars:  10,
			MediumBars: 25,
			LongBars:   50,
		},
	}
	dataset, err := BuildDatasetFromKLines("BTCUSDT", "1d", rows, pricecycleml.DefaultConfig(), cfg)
	if err != nil {
		t.Fatal(err)
	}
	bundle, err := TrainBundle(dataset, TrainerConfig{
		TrainRatio:   0.80,
		Epochs:       40,
		LearningRate: 0.05,
		L2:           0.001,
	})
	if err != nil {
		t.Fatal(err)
	}
	basePoints, err := BuildFeaturePointsFromKLines(rows, pricecycleml.DefaultConfig(), cfg)
	if err != nil {
		t.Fatal(err)
	}
	mutated := append([]store.KLine(nil), rows...)
	mutated[360].Close *= 0.40
	mutated[360].Open = mutated[360].Close
	mutated[360].High = mutated[360].Close
	mutated[360].Low = mutated[360].Close
	gotPoints, err := BuildFeaturePointsFromKLines(mutated, pricecycleml.DefaultConfig(), cfg)
	if err != nil {
		t.Fatal(err)
	}
	baseSeries, err := PredictScoreSeries(bundle, basePoints)
	if err != nil {
		t.Fatal(err)
	}
	gotSeries, err := PredictScoreSeries(bundle, gotPoints)
	if err != nil {
		t.Fatal(err)
	}
	basePoint, ok := scorePointByOpenTime(baseSeries, rows[320].OpenTime)
	if !ok {
		t.Fatal("missing base score point")
	}
	gotPoint, ok := scorePointByOpenTime(gotSeries, rows[320].OpenTime)
	if !ok {
		t.Fatal("missing mutated score point")
	}
	if basePoint.TCNBuyScore != gotPoint.TCNBuyScore || basePoint.PatchBuyScore != gotPoint.PatchBuyScore {
		t.Fatalf("future OHLC mutation changed past model score: base=(%.6f, %.6f) got=(%.6f, %.6f)",
			basePoint.TCNBuyScore, basePoint.PatchBuyScore, gotPoint.TCNBuyScore, gotPoint.PatchBuyScore)
	}
}

func TestBuildResearchMatrixIncludesFeatureAblations(t *testing.T) {
	rows := syntheticKLines(900)
	cfg := DatasetConfig{
		WarmupBars: 140,
		Horizons: LabelHorizons{
			ShortBars:  10,
			MediumBars: 25,
			LongBars:   50,
		},
		LabelMode: LabelModeTeacherBlend,
	}
	trainer := TrainerConfig{
		TrainRatio:   0.80,
		Epochs:       12,
		LearningRate: 0.05,
		L2:           0.001,
	}
	matrix, err := BuildResearchMatrix(context.Background(), "BTCUSDT", "1d", rows, pricecycleml.DefaultConfig(), pricecycleml.DefaultParams(), cfg, trainer)
	if err != nil {
		t.Fatal(err)
	}
	if matrix.DataPolicy != DataPolicyBTCOHLCCycleOnly || matrix.ExecutionMode != ExecutionModeNextBarOpen {
		t.Fatalf("unexpected matrix policy: data=%q exec=%q", matrix.DataPolicy, matrix.ExecutionMode)
	}
	if matrix.ModelMetadata.ModelType != ModelTypeGoLinearSurrogate || matrix.ModelMetadata.IsDeepModel {
		t.Fatalf("expected surrogate metadata, got %#v", matrix.ModelMetadata)
	}
	if len(matrix.Runs) < 6 {
		t.Fatalf("expected label and feature ablation runs, got %d", len(matrix.Runs))
	}
	baseline := findResearchRun(matrix.Runs, "teacher_blend_all_features")
	cycleOnly := findResearchRun(matrix.Runs, "teacher_blend_cycle_only")
	future := findResearchRun(matrix.Runs, "future_outcomes_all_features")
	if baseline == nil || cycleOnly == nil || future == nil {
		t.Fatalf("missing required runs: baseline=%t cycle=%t future=%t", baseline != nil, cycleOnly != nil, future != nil)
	}
	if baseline.IncludedTCNFeatures != baseline.TotalTCNFeatures {
		t.Fatalf("baseline should include all TCN features: %#v", baseline)
	}
	if baseline.ControlAttribution == nil || baseline.ControlAttribution.ControlsTotal == 0 {
		t.Fatalf("expected baseline control attribution: %#v", baseline.ControlAttribution)
	}
	if cycleOnly.IncludedTCNFeatures <= 0 || cycleOnly.IncludedTCNFeatures >= baseline.IncludedTCNFeatures {
		t.Fatalf("cycle-only mask should reduce feature count: baseline=%d cycle=%d", baseline.IncludedTCNFeatures, cycleOnly.IncludedTCNFeatures)
	}
	for _, run := range matrix.Runs {
		if run.ModelType != ModelTypeGoLinearSurrogate || run.IsDeepModel {
			t.Fatalf("run %s lost surrogate metadata: %#v", run.Name, run)
		}
		if !run.NoLookaheadPassed {
			t.Fatalf("run %s failed no-lookahead guard", run.Name)
		}
		if !run.FeatureAuditPassed {
			t.Fatalf("run %s failed feature audit", run.Name)
		}
		if run.WalkForward.AggregateVerdict == "" {
			t.Fatalf("run %s missing WFO summary", run.Name)
		}
		if run.ScoreUtility.ValidationMode == "" || run.ScoreUtility.Status == "" {
			t.Fatalf("run %s missing score utility summary: %#v", run.Name, run.ScoreUtility)
		}
		if run.ScoreUtility.SampleCount <= 0 || len(run.ScoreUtility.Bins) == 0 {
			t.Fatalf("run %s missing score utility samples or bins: %#v", run.Name, run.ScoreUtility)
		}
	}
	if matrix.Summary.Verdict != ResearchMatrixVerdictDiagnosticOnly || matrix.Summary.BestRun == "" {
		t.Fatalf("unexpected matrix summary: %#v", matrix.Summary)
	}
	if matrix.Summary.CandidateReview == nil || matrix.Summary.CandidateReview.CandidateRun != matrix.Summary.BestRun {
		t.Fatalf("expected candidate review for best run: %#v", matrix.Summary)
	}
	if matrix.Summary.CandidateReview.ScoreUtilityStatus == "" || matrix.Summary.CandidateReview.ScoreUtilityGateRecommendation == "" {
		t.Fatalf("expected candidate score utility review fields: %#v", matrix.Summary.CandidateReview)
	}
	candidate := findResearchRun(matrix.Runs, matrix.Summary.BestRun)
	if candidate == nil || !candidate.IsCandidate {
		t.Fatalf("expected best run to be marked candidate: %#v", candidate)
	}
	if !candidate.NegativeControlsPassed && candidate.ControlAttribution != nil && candidate.ControlAttribution.PrimaryFailure == "" {
		t.Fatalf("expected primary failure for failed controls: %#v", candidate.ControlAttribution)
	}
}

func TestPromoteReviewRejectsFailedLabelPurge(t *testing.T) {
	report := ReplayReport{
		ModelMetadata:            newModelMetadata(LabelModeTeacherBlend, "feature", "config"),
		NoLookaheadPassed:        true,
		FeatureAuditPassed:       true,
		RuleOnly:                 ReplayMetricView{ROI: 0.10, MAR: 1, MaxDrawdown: 0.10},
		ModelReplay:              ReplayMetricView{ROI: 0.20, MAR: 2, MaxDrawdown: 0.10},
		NegativeControls:         &NegativeControlReport{Passed: true},
		NegativeControlDiagnosis: &NegativeControlDiagnosis{Status: PromoteStatusPromote},
		ExposureMatchedControls:  &ExposureMatchedControls{Passed: true},
		LabelPurgeAudit:          &LabelPurgeAudit{Passed: false},
		WalkForward: &WalkForwardReplay{
			Folds:                     []WalkForwardFoldResult{{FoldID: "wf_1"}, {FoldID: "wf_2"}, {FoldID: "wf_3"}},
			PositiveROIDeltaFoldRatio: 1,
			PositiveMARDeltaFoldRatio: 1,
		},
	}
	review := EvaluateModelReplayPromoteReview(report, DefaultPromoteGateConfig())
	if review.PromoteStatus != PromoteStatusReject {
		t.Fatalf("expected failed label purge to reject, got %s", review.PromoteStatus)
	}
}

func TestExposureMatchThresholdAuditCatchesHighError(t *testing.T) {
	model := ReplayMetricView{ROI: 0.20, MAR: 2, MaxDrawdown: 0.10, Turnover: 1, TimeInMarket: 0.80, AvgPosition: 0.50}
	control := ReplayMetricView{ROI: 0.21, MAR: 2.1, MaxDrawdown: 0.10, Turnover: 3, TimeInMarket: 0.20, AvgPosition: 0.10}
	metric := exposureMatchMetric(control, model)
	if metric.ThresholdPassed {
		t.Fatalf("expected high exposure mismatch to fail threshold: %#v", metric)
	}
	audit := buildExposureMatchThresholdAudit(&ExposureMatchedControls{
		Shuffled: metric,
		Lagged:   exposureMatchMetric(model, model),
		Neutral:  exposureMatchMetric(model, model),
	})
	if audit.AllControlsThresholdPassed || len(audit.FailedControls) != 1 || audit.FailedControls[0] != "shuffled" {
		t.Fatalf("expected shuffled exposure threshold failure: %#v", audit)
	}
}

func TestConservativeResidualV2ClipsAndProtectsBullWindow(t *testing.T) {
	reduction := ScorePoint{PredPositionResidual: -0.20}
	bullFeature := pricecycleml.FeatureSnapshot{Return90D: 0.25, Return180D: 0.10, DaysSinceHalving: 220}
	if got := conservativeResidualV2Value(reduction, bullFeature); got != 0 {
		t.Fatalf("expected bull-window reduction to be suppressed, got %.6f", got)
	}
	lateCycleFeature := pricecycleml.FeatureSnapshot{Return365D: 0.35, DaysSinceHalving: 950}
	if got := conservativeResidualV2Value(reduction, lateCycleFeature); got < -0.05 || got > 0 {
		t.Fatalf("expected clipped late-cycle reduction, got %.6f", got)
	}
	increase := ScorePoint{PredPositionResidual: 0.20}
	if got := conservativeResidualV2Value(increase, bullFeature); got <= 0 || got > 0.025 {
		t.Fatalf("expected conservative positive residual shrink, got %.6f", got)
	}
}

func TestScheduleMatchedRuntimeScoresUsesOnlyScheduledOpenTimes(t *testing.T) {
	source := map[int64]map[string]any{
		100: map[string]any{"kind": "unused"},
		200: map[string]any{"kind": "scheduled"},
	}
	got := scheduleMatchedRuntimeScoresByDecisionOpenTime(source, map[int64]bool{200: true, 300: true})
	if len(got) != 2 {
		t.Fatalf("expected exactly scheduled patches, got %#v", got)
	}
	if _, ok := got[100]; ok {
		t.Fatalf("unexpected unscheduled patch at 100: %#v", got)
	}
	if got[200]["kind"] != "scheduled" {
		t.Fatalf("expected scheduled source patch at 200: %#v", got[200])
	}
	if _, ok := got[300]["tcn_scores"]; !ok {
		t.Fatalf("expected neutral fallback patch at missing scheduled time: %#v", got[300])
	}
}

func TestPromoteReviewIgnoresSingleReplayForDecision(t *testing.T) {
	report := ReplayReport{
		ModelMetadata:            newModelMetadata(LabelModeTeacherBlend, "feature", "config"),
		NoLookaheadPassed:        true,
		FeatureAuditPassed:       true,
		RuleOnly:                 ReplayMetricView{ROI: 0.10, MAR: 1, MaxDrawdown: 0.10, Turnover: 1},
		ModelReplay:              ReplayMetricView{ROI: 0.20, MAR: 2, MaxDrawdown: 0.10, Turnover: 1},
		NegativeControls:         &NegativeControlReport{Passed: true},
		NegativeControlDiagnosis: &NegativeControlDiagnosis{Status: PromoteStatusPromote},
		ExposureMatchedControls:  &ExposureMatchedControls{Passed: true},
		ExposureMatchThreshold:   &ExposureMatchThresholdAudit{AllControlsThresholdPassed: true},
		MultiSeedShuffledTest:    &MultiSeedShuffledTest{Verdict: multiSeedVerdictStrong, ModelROIPercentile: 1, ModelMARPercentile: 1},
		LabelPurgeAudit:          &LabelPurgeAudit{Passed: true},
		ConfidenceBinAnalysis:    &ConfidenceBinAnalysis{Verdict: confidenceVerdictUseful},
		WalkForward: &WalkForwardReplay{
			Folds:                     []WalkForwardFoldResult{{FoldID: "wf_1"}, {FoldID: "wf_2"}, {FoldID: "wf_3"}},
			PositiveROIDeltaFoldRatio: 1,
			PositiveMARDeltaFoldRatio: 1,
			FoldFailureDiagnosis:      &FoldFailureDiagnosis{FoldsModelBeatsAllControls: 3},
		},
	}
	review := EvaluateModelReplayPromoteReview(report, DefaultPromoteGateConfig())
	if !review.SingleReplayIgnoredForPromote || review.SourceOfDecision != "walk_forward_leaderboard" {
		t.Fatalf("expected promote source to be WFO-only: %#v", review)
	}
	if review.PromoteStatus != PromoteStatusReject || review.FailedGates[0] != "wfo_leaderboard_missing" {
		t.Fatalf("expected missing WFO leaderboard to reject regardless of single replay, got %s %q %#v", review.PromoteStatus, review.Reason, review.FailedGates)
	}
}

func TestPromoteReviewKeepsResidualConservativeV2OnWatchlist(t *testing.T) {
	folds := []WFOCandidateFoldResult{
		{FoldID: "wf_1"}, {FoldID: "wf_2"}, {FoldID: "wf_3"}, {FoldID: "wf_4"}, {FoldID: "wf_5"},
	}
	report := ReplayReport{
		ModelMetadata:            newModelMetadata(LabelModeTeacherBlend, "feature", "config"),
		NoLookaheadPassed:        true,
		FeatureAuditPassed:       true,
		RuleOnly:                 ReplayMetricView{ROI: 0.10, MAR: 1, MaxDrawdown: 0.10, Turnover: 1},
		ModelReplay:              ReplayMetricView{ROI: 0.20, MAR: 2, MaxDrawdown: 0.10, Turnover: 1},
		NegativeControls:         &NegativeControlReport{Passed: true},
		NegativeControlDiagnosis: &NegativeControlDiagnosis{Status: PromoteStatusPromote},
		ExposureMatchedControls:  &ExposureMatchedControls{Passed: true},
		ExposureMatchThreshold:   &ExposureMatchThresholdAudit{AllControlsThresholdPassed: true},
		MultiSeedShuffledTest:    &MultiSeedShuffledTest{Verdict: multiSeedVerdictStrong, ModelROIPercentile: 1, ModelMARPercentile: 1},
		LabelPurgeAudit:          &LabelPurgeAudit{Passed: true},
		ConfidenceBinAnalysis:    &ConfidenceBinAnalysis{Verdict: confidenceVerdictUseful},
		WalkForward: &WalkForwardReplay{
			Folds: foldsToWalkForwardResults(folds),
			Leaderboard: &WFOLeaderboard{
				SelectedCandidate: "residual_conservative_v2",
				Candidates: []WFOCandidateResult{{
					Name:                      "residual_conservative_v2",
					Folds:                     folds,
					PositiveROIDeltaFoldRatio: 1,
					PositiveMARDeltaFoldRatio: 1,
					FoldsBeatingAllControls:   5,
					MeanTurnoverDelta:         0,
				}},
			},
		},
	}
	review := EvaluateModelReplayPromoteReview(report, DefaultPromoteGateConfig())
	if review.PromoteStatus != PromoteStatusWatchlist {
		t.Fatalf("expected residual_conservative_v2 to remain watchlist, got %#v", review)
	}
}

func foldsToWalkForwardResults(folds []WFOCandidateFoldResult) []WalkForwardFoldResult {
	out := make([]WalkForwardFoldResult, 0, len(folds))
	for _, fold := range folds {
		out = append(out, WalkForwardFoldResult{FoldID: fold.FoldID})
	}
	return out
}

func assertScoreLayer(t *testing.T, layer ScoreLayer) {
	t.Helper()
	if !layer.Available {
		t.Fatal("expected score layer to be available")
	}
	for name, value := range map[string]float64{
		"buy":      layer.BuyScore,
		"sell":     layer.SellScore,
		"trend":    layer.TrendScore,
		"drawdown": layer.DrawdownRiskScore,
	} {
		if value < 0 || value > 100 {
			t.Fatalf("%s score out of range: %.4f", name, value)
		}
	}
	if layer.Confidence <= 0 || layer.Confidence > 1 {
		t.Fatalf("confidence out of range: %.4f", layer.Confidence)
	}
}

func syntheticKLines(count int) []store.KLine {
	start := time.Date(2021, time.January, 1, 0, 0, 0, 0, time.UTC)
	rows := make([]store.KLine, 0, count)
	price := 10000.0
	for i := 0; i < count; i++ {
		switch {
		case i%220 < 80:
			price *= 1.006
		case i%220 < 150:
			price *= 0.996
		default:
			price *= 1.001
		}
		open := price * 0.998
		high := price * 1.015
		low := price * 0.985
		if i%53 == 0 {
			low = price * 0.94
		}
		openTime := start.AddDate(0, 0, i).UnixMilli()
		rows = append(rows, store.KLine{
			Symbol:    "BTCUSDT",
			Interval:  "1d",
			OpenTime:  openTime,
			Open:      open,
			High:      high,
			Low:       low,
			Close:     price,
			Volume:    1,
			CloseTime: openTime + 24*time.Hour.Milliseconds() - 1,
		})
	}
	return rows
}

func sameFloatSlice(a, b []float64) bool {
	if len(a) != len(b) {
		return false
	}
	for i := range a {
		if a[i] != b[i] {
			return false
		}
	}
	return true
}

func findResearchRun(runs []ResearchMatrixRun, name string) *ResearchMatrixRun {
	for i := range runs {
		if runs[i].Name == name {
			return &runs[i]
		}
	}
	return nil
}

func findActionPolicyRun(runs []ActionPolicyRun, name string) *ActionPolicyRun {
	for i := range runs {
		if runs[i].Name == name {
			return &runs[i]
		}
	}
	return nil
}

func findRuleAlphaRun(runs []RuleAlphaRun, strategyID string) *RuleAlphaRun {
	for i := range runs {
		if runs[i].StrategyID == strategyID {
			return &runs[i]
		}
	}
	return nil
}

func scorePointByOpenTime(series ScoreSeries, openTimeMS int64) (ScorePoint, bool) {
	for _, point := range series.Points {
		if point.OpenTimeMS == openTimeMS {
			return point, true
		}
	}
	return ScorePoint{}, false
}

func modelReplayMetricsFromView(view ReplayMetricView) backtest.Metrics {
	return backtest.Metrics{
		ROI:           view.ROI,
		AlphaROI:      view.AlphaROI,
		MaxDrawdown:   view.MaxDrawdown,
		Turnover:      view.Turnover,
		TradeCount:    view.Trades,
		DecisionCount: view.DecisionCount,
	}
}
