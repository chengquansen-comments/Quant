package shorttcnlab

import (
	"math"
	"os"
	"path/filepath"
	"reflect"
	"testing"
	"time"
)

func TestFeatureAuditAndNoLookahead(t *testing.T) {
	bars := syntheticBars(160, "4h")
	points, schema, err := BuildFeaturePoints("BTCUSDT", "4h", bars)
	if err != nil {
		t.Fatalf("build features: %v", err)
	}
	audit := AuditFeatureSchema(schema)
	if !audit.Passed {
		t.Fatalf("feature audit failed: %+v", audit)
	}
	mutated := append([]PriceBar(nil), bars...)
	for i := 81; i < len(mutated); i++ {
		mutated[i].Open *= 4
		mutated[i].High *= 4
		mutated[i].Low *= 4
		mutated[i].Close *= 4
	}
	mutatedPoints, _, err := BuildFeaturePoints("BTCUSDT", "4h", mutated)
	if err != nil {
		t.Fatalf("build mutated features: %v", err)
	}
	if !reflect.DeepEqual(points[80].Values, mutatedPoints[80].Values) {
		t.Fatalf("future OHLC changed past feature")
	}
}

func TestTripleBarrierLabels(t *testing.T) {
	cfg := DefaultConfig("4h")
	cfg.ATRWindow = 1
	cfg.TakeProfitATR = 1
	cfg.StopLossATR = 1
	cfg.MaxHoldBars = 3
	winBars := barrierBars([]PriceBar{
		barAt(0, 100, 101, 99, 100),
		barAt(1, 100, 103, 99, 102),
		barAt(2, 100, 101, 99, 100),
		barAt(3, 100, 101, 99, 100),
	})
	label, ok := BuildTripleBarrierLabel(winBars, 0, cfg)
	if !ok || label.LabelLongWin != 1 || label.LabelLongLoss != 0 || label.LabelNeutral != 0 {
		t.Fatalf("expected long win label, got %+v ok=%t", label, ok)
	}
	lossBars := barrierBars([]PriceBar{
		barAt(0, 100, 101, 99, 100),
		barAt(1, 100, 101, 97, 98),
		barAt(2, 100, 101, 99, 100),
		barAt(3, 100, 101, 99, 100),
	})
	label, ok = BuildTripleBarrierLabel(lossBars, 0, cfg)
	if !ok || label.LabelLongLoss != 1 {
		t.Fatalf("expected long loss label, got %+v ok=%t", label, ok)
	}
	sameBar := barrierBars([]PriceBar{
		barAt(0, 100, 101, 99, 100),
		barAt(1, 100, 103, 97, 100),
		barAt(2, 100, 101, 99, 100),
		barAt(3, 100, 101, 99, 100),
	})
	label, ok = BuildTripleBarrierLabel(sameBar, 0, cfg)
	if !ok || label.LabelLongLoss != 1 || label.LabelLongWin != 0 {
		t.Fatalf("expected same-bar stop-first label, got %+v ok=%t", label, ok)
	}
	neutralBars := barrierBars([]PriceBar{
		barAt(0, 100, 101, 99, 100),
		barAt(1, 100, 101, 99, 100),
		barAt(2, 100, 101, 99, 100),
		barAt(3, 100, 101, 99, 100),
	})
	label, ok = BuildTripleBarrierLabel(neutralBars, 0, cfg)
	if !ok || label.LabelNeutral != 1 {
		t.Fatalf("expected neutral label, got %+v ok=%t", label, ok)
	}
}

func TestDatasetDropsTailWithoutTrainingLabel(t *testing.T) {
	cfg := DefaultConfig("4h")
	cfg.InputLength = 4
	cfg.MaxHoldBars = 3
	cfg.ATRWindow = 2
	dataset, err := BuildDataset("BTCUSDT", "4h", syntheticBars(12, "4h"), cfg)
	if err != nil {
		t.Fatalf("build dataset: %v", err)
	}
	for _, row := range dataset.Rows {
		if row.Index > 8 {
			t.Fatalf("tail row without full label horizon leaked into training: %+v", row)
		}
		for _, column := range dataset.FeatureColumns {
			if column == "label_long_win" || column == "expected_edge_after_cost" {
				t.Fatalf("label column leaked into features: %s", column)
			}
		}
	}
}

func TestScalerFitsTrainOnly(t *testing.T) {
	rows := []DatasetRow{
		{OpenTime: 1, Features: []float64{1, 10}},
		{OpenTime: 2, Features: []float64{3, 14}},
		{OpenTime: 3, Features: []float64{100, 100}},
	}
	scaler := FitStandardScaler(rows[:2], "hash")
	if scaler.FitStart != 1 || scaler.FitEnd != 2 || scaler.FitSampleCount != 2 {
		t.Fatalf("unexpected scaler metadata: %+v", scaler)
	}
	_ = scaler.Transform(rows[2].Features)
	if scaler.FitSampleCount != 2 {
		t.Fatalf("transform changed scaler fit metadata: %+v", scaler)
	}
	if math.Abs(scaler.Means[0]-2) > 1e-9 {
		t.Fatalf("expected train-only mean 2, got %.6f", scaler.Means[0])
	}
}

func TestReplayExecutionAndRiskRules(t *testing.T) {
	cfg := DefaultConfig("4h")
	cfg.Replay.MinTradeDelta = 0.10
	cfg.Replay.CooldownBars4H = 2
	cfg.Replay.MaxPosition = 0.50
	bars := syntheticBars(12, "4h")
	scores := []ScorePoint{
		testScore(bars[0].OpenTime, bars[1].OpenTime, 0.50, ActionLongMedium, 0.02, 20),
		testScore(bars[1].OpenTime, bars[2].OpenTime, 0.75, ActionLongMedium, 0.02, 20),
		testScore(bars[2].OpenTime, bars[3].OpenTime, -0.50, "short", 0.02, 20),
		testScore(bars[4].OpenTime, bars[5].OpenTime, 0.50, ActionLongMedium, 0.02, 90),
		testScore(bars[6].OpenTime, bars[7].OpenTime, 0.55, ActionLongMedium, 0.02, 20),
	}
	run, _ := runReplay(bars, scores, cfg)
	if len(run.Trades) == 0 || run.Trades[0].Time != bars[1].OpenTime {
		t.Fatalf("score did not execute at t+1 open: trades=%+v", run.Trades)
	}
	for _, point := range run.EquityCurve {
		if point.Position < -1e-9 || point.Position > cfg.Replay.MaxPosition+1e-9 {
			t.Fatalf("position outside long-only max-position bounds: %+v", point)
		}
	}
	if len(run.Trades) > 1 && run.Trades[1].Time == bars[2].OpenTime {
		t.Fatalf("cooldown failed, got trades %+v", run.Trades)
	}
}

func TestControlsAndCostStressAreDeterministic(t *testing.T) {
	cfg := DefaultConfig("4h")
	bars := syntheticBars(80, "4h")
	scores := make([]ScorePoint, 0, len(bars)-1)
	for i := 0; i < len(bars)-1; i++ {
		scores = append(scores, testScore(bars[i].OpenTime, bars[i+1].OpenTime, 0.25, ActionLongSmall, 0.01, 20))
	}
	modelRun, _ := runReplay(bars, scores, cfg)
	controlsA := BuildControls(bars, scores, modelRun.Metrics, cfg)
	controlsB := BuildControls(bars, scores, modelRun.Metrics, cfg)
	if !reflect.DeepEqual(controlsA.ShuffledShortScores.ROIs, controlsB.ShuffledShortScores.ROIs) {
		t.Fatalf("multi-seed shuffled control is not reproducible")
	}
	if len(controlsA.LaggedShortScores) != 3 || len(controlsA.ShuffledShortScores.ROIs) != 50 {
		t.Fatalf("missing controls: %+v", controlsA)
	}
	cost := BuildCostStress(bars, scores, cfg)
	if _, ok := cost.Runs["fee_slippage_x2"]; !ok {
		t.Fatalf("missing x2 cost stress: %+v", cost)
	}
	if _, ok := cost.Runs["fee_slippage_x3"]; !ok {
		t.Fatalf("missing x3 cost stress: %+v", cost)
	}
}

func TestWalkForwardPurgeAndResearchOnlyVerdict(t *testing.T) {
	cfg := DefaultConfig("4h")
	cfg.InputLength = 24
	cfg.MaxHoldBars = 6
	cfg.PurgeBars = 12
	cfg.EmbargoBars = 3
	cfg.WalkForward = WFOConfig{TrainMonths: 2, TestMonths: 1, StepMonths: 1, PurgeBars: 12, EmbargoBars: 3}
	report := BuildWalkForwardReport(syntheticBars(720, "4h"), cfg)
	if len(report.Folds) == 0 {
		t.Fatalf("expected at least one WFO fold")
	}
	for _, fold := range report.Folds {
		if fold.TrainEffectiveEndAfterPurge >= fold.TestStart {
			t.Fatalf("purged train end crosses test start: %+v", fold)
		}
	}
	replay := ReplayReport{ReplaySummary: MetricView{ROI: 0.05, Trades: 12}}
	baselines := BaselineReport{Runs: map[string]MetricView{
		"buy_and_hold": {ROI: 0.04},
		"flat":         {ROI: 0},
		"ma_crossover": {ROI: 0.03},
	}}
	verdict := BuildResearchVerdict(replay, baselines, report, CostStressReport{Passed: true}, FeatureAudit{Passed: true})
	if verdict.ProductionEnabled || verdict.PromoteAllowed || !verdict.ResearchOnly || !verdict.ShadowOnly {
		t.Fatalf("shorttcn must stay research-only: %+v", verdict)
	}
	if len(verdict.PromotionBlockers) == 0 {
		t.Fatalf("expected explicit promotion blockers")
	}
}

func TestArtifactsManifestAndIntervalCompare(t *testing.T) {
	rootDir := t.TempDir()
	for _, timeframe := range []string{"1h", "4h"} {
		cfg := DefaultConfig(timeframe)
		cfg.InputLength = 24
		cfg.MaxHoldBars = 6
		cfg.PurgeBars = 12
		cfg.EmbargoBars = 3
		cfg.WalkForward = WFOConfig{TrainMonths: 2, TestMonths: 1, StepMonths: 1, PurgeBars: 12, EmbargoBars: 3}
		result, err := RunPipeline("BTCUSDT", timeframe, syntheticBars(3000, timeframe), cfg)
		if err != nil {
			t.Fatalf("run pipeline %s: %v", timeframe, err)
		}
		if _, err := WriteArtifacts(filepath.Join(rootDir, timeframe), result); err != nil {
			t.Fatalf("write artifacts %s: %v", timeframe, err)
		}
		var manifest ArtifactManifest
		if err := ReadJSON(filepath.Join(rootDir, timeframe, "artifact_manifest.json"), &manifest); err != nil {
			t.Fatalf("read manifest %s: %v", timeframe, err)
		}
		if manifest.Interval != timeframe || manifest.ProductionEnabled || manifest.PromoteAllowed || !manifest.ShadowOnly || manifest.IsDeepModel {
			t.Fatalf("unexpected manifest %s: %+v", timeframe, manifest)
		}
		if manifest.FeatureSchemaSHA256 == "" || manifest.ConfigSnapshotSHA256 == "" || manifest.ModelSnapshotSHA256 == "" {
			t.Fatalf("manifest missing hashes: %+v", manifest)
		}
		if artifactHash(manifest, "short_diagnostics_report.json") == "" || artifactHash(manifest, "short_wfo_folds.json") == "" {
			t.Fatalf("manifest missing diagnostics hashes: %+v", manifest.Artifacts)
		}
		for _, name := range []string{
			"short_validation_report.json",
			"short_frozen_baseline.json",
			"short_oos_holdout_report.json",
			"short_split_robustness_report.json",
			"short_execution_delay_report.json",
			"short_temporal_integrity_report.json",
			"short_threshold_perturbation_report.json",
			"short_joint_stress_report.json",
			"short_risk_filter_audit.json",
			"short_alpha_decomposition_report.json",
			"short_research_go_no_go_report.json",
		} {
			if artifactHash(manifest, name) == "" {
				t.Fatalf("manifest missing validation/decomposition hash for %s: %+v", name, manifest.Artifacts)
			}
		}
		if len(manifest.PromotionBlockers) == 0 {
			t.Fatalf("manifest missing promotion blockers")
		}
		var diagnostics DiagnosticsReport
		if err := ReadJSON(filepath.Join(rootDir, timeframe, "short_diagnostics_report.json"), &diagnostics); err != nil {
			t.Fatalf("read diagnostics %s: %v", timeframe, err)
		}
		if diagnostics.Verdict != "research" || diagnostics.ProductionEnabled || diagnostics.PromoteAllowed || !diagnostics.ShadowOnly || diagnostics.IsDeepModel || !diagnostics.DiagnosticsOnly {
			t.Fatalf("unexpected diagnostics flags: %+v", diagnostics)
		}
		if len(diagnostics.WFODiagnostics.Folds) == 0 {
			t.Fatalf("expected WFO fold details")
		}
		if got := len(diagnostics.ScoreDiagnostics.ScoreBuckets); got < 5 {
			t.Fatalf("expected score buckets, got %d", got)
		}
		if diagnostics.LeakageChecks.FeatureFutureShiftCheck.Status != "unknown" || diagnostics.LeakageChecks.FeatureFutureShiftCheck.Reason == "" {
			t.Fatalf("expected explicit unknown leakage reason: %+v", diagnostics.LeakageChecks.FeatureFutureShiftCheck)
		}
		var validation ValidationReport
		if err := ReadJSON(filepath.Join(rootDir, timeframe, "short_validation_report.json"), &validation); err != nil {
			t.Fatalf("read validation %s: %v", timeframe, err)
		}
		if validation.Verdict != "research" || validation.ProductionEnabled || validation.PromoteAllowed || !validation.ShadowOnly || validation.IsDeepModel || !validation.DiagnosticsOnly || !validation.ValidationOnly {
			t.Fatalf("unexpected validation flags: %+v", validation)
		}
		if validation.FrozenBaseline.ConfigSHA256 == "" || validation.FrozenBaseline.FeatureSchemaSHA256 == "" || validation.FrozenBaseline.ModelSnapshotSHA256 == "" {
			t.Fatalf("validation missing frozen hashes: %+v", validation.FrozenBaseline)
		}
		if !validation.FrozenBaseline.FrozenPolicy.NoParameterSelection || !validation.FrozenBaseline.FrozenPolicy.NoConfigWriteback {
			t.Fatalf("frozen policy did not lock selection/writeback: %+v", validation.FrozenBaseline.FrozenPolicy)
		}
		if validation.OOSHoldout.HoldoutRows == 0 || validation.OOSHoldout.HoldoutPassHint == "" {
			t.Fatalf("oos holdout missing fields: %+v", validation.OOSHoldout)
		}
		if got := len(validation.SplitRobustness.Splits); got != 3 {
			t.Fatalf("expected three split families, got %d", got)
		}
		if got := len(validation.ExecutionDelay.Grid); got != 4 {
			t.Fatalf("expected delay grid 0/1/2/3, got %d", got)
		}
		for i, point := range validation.ExecutionDelay.Grid {
			if point.DelayBars != i {
				t.Fatalf("unexpected delay grid: %+v", validation.ExecutionDelay.Grid)
			}
		}
		if validation.TemporalIntegrity.Status == "" || len(validation.TemporalIntegrity.CheckedItems) == 0 {
			t.Fatalf("temporal integrity missing checks: %+v", validation.TemporalIntegrity)
		}
		if got := len(validation.ThresholdPerturbation.Grid); got != 5 {
			t.Fatalf("expected threshold perturbation grid, got %d", got)
		}
		if got := len(validation.JointStress.Grid); got != 18 {
			t.Fatalf("expected 3x2x3 joint stress grid, got %d", got)
		}
		if validation.RiskFilterAudit.Status == "" {
			t.Fatalf("risk filter audit missing status")
		}
		var decomposition AlphaDecompositionReport
		if err := ReadJSON(filepath.Join(rootDir, timeframe, "short_alpha_decomposition_report.json"), &decomposition); err != nil {
			t.Fatalf("read decomposition %s: %v", timeframe, err)
		}
		if decomposition.Verdict != "research" || decomposition.ProductionEnabled || decomposition.PromoteAllowed || !decomposition.ShadowOnly || decomposition.IsDeepModel || !decomposition.DiagnosticsOnly || !decomposition.ValidationOnly || !decomposition.DecompositionOnly {
			t.Fatalf("unexpected decomposition flags: %+v", decomposition)
		}
		if decomposition.BaselineSemanticsAudit.Status == "" || decomposition.FullCurrent.Name == "" || decomposition.RandomScore.Name == "" {
			t.Fatalf("decomposition missing MVD rows: %+v", decomposition)
		}
		var goNoGo ResearchGoNoGoReport
		if err := ReadJSON(filepath.Join(rootDir, timeframe, "short_research_go_no_go_report.json"), &goNoGo); err != nil {
			t.Fatalf("read go/no-go %s: %v", timeframe, err)
		}
		if goNoGo.Verdict != "research" || goNoGo.ProductionEnabled || goNoGo.PromoteAllowed || !goNoGo.ShadowOnly || goNoGo.IsDeepModel || !goNoGo.DiagnosticsOnly || !goNoGo.ValidationOnly || !goNoGo.DecompositionOnly || !goNoGo.GoNoGoOnly {
			t.Fatalf("unexpected go/no-go flags: %+v", goNoGo)
		}
		if goNoGo.ResearchRecommendation == "" || len(goNoGo.GoConditions) == 0 || len(goNoGo.RecommendedNextAction) == 0 {
			t.Fatalf("go/no-go missing decision fields: %+v", goNoGo)
		}
		beforeConfigHash, beforeFeatureHash := manifest.ConfigSnapshotSHA256, manifest.FeatureSchemaSHA256
		if _, err := WriteValidationArtifacts(filepath.Join(rootDir, timeframe), result); err != nil {
			t.Fatalf("write validation artifacts %s: %v", timeframe, err)
		}
		var refreshed ArtifactManifest
		if err := ReadJSON(filepath.Join(rootDir, timeframe, "artifact_manifest.json"), &refreshed); err != nil {
			t.Fatalf("read refreshed manifest: %v", err)
		}
		if refreshed.ConfigSnapshotSHA256 != beforeConfigHash || refreshed.FeatureSchemaSHA256 != beforeFeatureHash {
			t.Fatalf("validation write changed frozen source hashes before=%s/%s after=%s/%s", beforeConfigHash, beforeFeatureHash, refreshed.ConfigSnapshotSHA256, refreshed.FeatureSchemaSHA256)
		}
	}
	compare, err := WriteIntervalCompareReport(rootDir, "BTCUSDT", []string{"1h", "4h"})
	if err != nil {
		t.Fatalf("write compare: %v", err)
	}
	if _, err := os.Stat(filepath.Join(rootDir, CompareReportName)); err != nil {
		t.Fatalf("expected compare report: %v", err)
	}
	if compare.Verdict != "research" || compare.ProductionEnabled || compare.PromoteAllowed || !compare.ShadowOnly || compare.IsDeepModel {
		t.Fatalf("unexpected compare flags: %+v", compare)
	}
	if !compare.Metrics["1h"].Available || !compare.Metrics["4h"].Available {
		t.Fatalf("expected both interval metrics: %+v", compare.Metrics)
	}
	diagnosticsCompare, err := WriteDiagnosticsCompareReport(rootDir, "BTCUSDT", []string{"1h", "4h"})
	if err != nil {
		t.Fatalf("write diagnostics compare: %v", err)
	}
	if diagnosticsCompare.Verdict != "research" || diagnosticsCompare.ProductionEnabled || diagnosticsCompare.PromoteAllowed || !diagnosticsCompare.ShadowOnly || diagnosticsCompare.IsDeepModel || !diagnosticsCompare.DiagnosticsOnly {
		t.Fatalf("unexpected diagnostics compare flags: %+v", diagnosticsCompare)
	}
	validationCompare, err := WriteValidationCompareReport(rootDir, "BTCUSDT", []string{"1h", "4h"})
	if err != nil {
		t.Fatalf("write validation compare: %v", err)
	}
	if validationCompare.Verdict != "research" || validationCompare.ProductionEnabled || validationCompare.PromoteAllowed || !validationCompare.ShadowOnly || validationCompare.IsDeepModel || !validationCompare.DiagnosticsOnly || !validationCompare.ValidationOnly {
		t.Fatalf("unexpected validation compare flags: %+v", validationCompare)
	}
	if _, err := os.Stat(filepath.Join(rootDir, ValidationCompareManifestName)); err != nil {
		t.Fatalf("expected validation compare manifest: %v", err)
	}
	goNoGoCompare, err := WriteGoNoGoCompareReport(rootDir, "BTCUSDT", []string{"1h", "4h"})
	if err != nil {
		t.Fatalf("write go/no-go compare: %v", err)
	}
	if goNoGoCompare.Verdict != "research" || goNoGoCompare.ProductionEnabled || goNoGoCompare.PromoteAllowed || !goNoGoCompare.ShadowOnly || goNoGoCompare.IsDeepModel || !goNoGoCompare.DiagnosticsOnly || !goNoGoCompare.ValidationOnly || !goNoGoCompare.DecompositionOnly || !goNoGoCompare.GoNoGoOnly {
		t.Fatalf("unexpected go/no-go compare flags: %+v", goNoGoCompare)
	}
	if goNoGoCompare.OverallResearchRecommendation == "" || len(goNoGoCompare.IntervalRecommendations) == 0 {
		t.Fatalf("go/no-go compare missing recommendation: %+v", goNoGoCompare)
	}
	if _, err := os.Stat(filepath.Join(rootDir, GoNoGoCompareManifestName)); err != nil {
		t.Fatalf("expected go/no-go compare manifest: %v", err)
	}
	partialRoot := t.TempDir()
	if _, err := WriteDiagnosticsCompareReport(partialRoot, "BTCUSDT", []string{"1h", "4h"}); err != nil {
		t.Fatalf("partial diagnostics compare should be writable: %v", err)
	}
	var partial DiagnosticsCompareReport
	if err := ReadJSON(filepath.Join(partialRoot, DiagnosticsCompareReportName), &partial); err != nil {
		t.Fatalf("read partial diagnostics compare: %v", err)
	}
	if len(partial.MissingArtifacts) == 0 {
		t.Fatalf("expected partial compare missing artifacts")
	}
	if _, err := WriteValidationCompareReport(partialRoot, "BTCUSDT", []string{"1h", "4h"}); err != nil {
		t.Fatalf("partial validation compare should be writable: %v", err)
	}
	var partialValidation ValidationCompareReport
	if err := ReadJSON(filepath.Join(partialRoot, ValidationCompareReportName), &partialValidation); err != nil {
		t.Fatalf("read partial validation compare: %v", err)
	}
	if len(partialValidation.MissingArtifacts) == 0 {
		t.Fatalf("expected partial validation compare missing artifacts")
	}
	if _, err := WriteGoNoGoCompareReport(partialRoot, "BTCUSDT", []string{"1h", "4h"}); err != nil {
		t.Fatalf("partial go/no-go compare should be writable: %v", err)
	}
	var partialGoNoGo ResearchGoNoGoCompareReport
	if err := ReadJSON(filepath.Join(partialRoot, GoNoGoCompareReportName), &partialGoNoGo); err != nil {
		t.Fatalf("read partial go/no-go compare: %v", err)
	}
	if len(partialGoNoGo.MissingArtifacts) == 0 || partialGoNoGo.OverallResearchRecommendation != "data_needed_retest" {
		t.Fatalf("expected partial go/no-go compare missing artifacts: %+v", partialGoNoGo)
	}
	multi := BuildMultiSymbolValidationReport([]string{"BTCUSDT", "ETHUSDT"}, "4h", map[string][]PriceBar{
		"BTCUSDT": syntheticBars(3000, "4h"),
	}, 300)
	if multi.Status != "partial_missing_data" || len(multi.MissingSymbols) == 0 {
		t.Fatalf("expected partial multisymbol validation, got %+v", multi)
	}
}

func artifactHash(manifest ArtifactManifest, name string) string {
	for _, artifact := range manifest.Artifacts {
		if artifact.Name == name {
			return artifact.SHA256
		}
	}
	return ""
}

func syntheticBars(count int, timeframe string) []PriceBar {
	start := time.Date(2023, time.January, 1, 0, 0, 0, 0, time.UTC)
	step := 4 * time.Hour
	if timeframe == "1h" {
		step = time.Hour
	}
	bars := make([]PriceBar, 0, count)
	price := 100.0
	for i := 0; i < count; i++ {
		price *= 1 + 0.001 + 0.004*math.Sin(float64(i)/9)
		open := price * (1 - 0.001)
		close := price
		high := math.Max(open, close) * 1.01
		low := math.Min(open, close) * 0.99
		bars = append(bars, PriceBar{
			Symbol:    "BTCUSDT",
			Timeframe: timeframe,
			OpenTime:  start.Add(time.Duration(i) * step).UnixMilli(),
			Open:      open,
			High:      high,
			Low:       low,
			Close:     close,
		})
	}
	return bars
}

func barrierBars(bars []PriceBar) []PriceBar {
	for i := range bars {
		bars[i].Symbol = "BTCUSDT"
		bars[i].Timeframe = "4h"
		bars[i].OpenTime = time.Date(2023, time.January, 1, 0, 0, 0, 0, time.UTC).Add(time.Duration(i) * 4 * time.Hour).UnixMilli()
	}
	return bars
}

func barAt(i int, open, high, low, close float64) PriceBar {
	return PriceBar{OpenTime: int64(i), Open: open, High: high, Low: low, Close: close}
}

func testScore(barTime, executionTime int64, target float64, action string, edge float64, risk float64) ScorePoint {
	return ScorePoint{
		Symbol:              "BTCUSDT",
		Timeframe:           "4h",
		BarTime:             barTime,
		AsOfBarTime:         barTime,
		ExecutionBarTime:    executionTime,
		ExecutionLagBars:    1,
		ModelType:           ModelType,
		IsDeepModel:         false,
		DataPolicy:          DataPolicy,
		FeatureSchemaHash:   BuildFeatureSchema().Hash,
		ConfigHash:          ConfigHash(DefaultConfig("4h")),
		ShortBuyScore:       80,
		ShortSellScore:      20,
		ShortHoldScore:      50,
		ShortRiskScore:      risk,
		ShortExpectedEdge:   edge,
		ShortTargetPosition: target,
		ShortAction:         action,
		ModelConfidence:     0.8,
	}
}
