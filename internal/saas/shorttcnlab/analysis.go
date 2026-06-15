package shorttcnlab

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"
)

func RunPipeline(symbol, timeframe string, bars []PriceBar, cfg Config) (PipelineResult, error) {
	cfg.Symbol = symbol
	cfg.Timeframe = timeframe
	cfg = cfg.Normalize()
	bars = normalizeBars(cfg.Symbol, cfg.Timeframe, bars)
	dataset, err := BuildDataset(cfg.Symbol, cfg.Timeframe, bars, cfg)
	if err != nil {
		return PipelineResult{}, err
	}
	bundle, err := TrainBundle(dataset, TrainerConfig{TrainRatio: cfg.TrainRatio})
	if err != nil {
		return PipelineResult{}, err
	}
	points, _, err := BuildFeaturePoints(cfg.Symbol, cfg.Timeframe, bars)
	if err != nil {
		return PipelineResult{}, err
	}
	scoreSeries, err := PredictScoreSeries(bundle, points)
	if err != nil {
		return PipelineResult{}, err
	}
	replay := BuildReplayReport(bars, bundle, scoreSeries)
	baselines := BuildBaselines(bars, cfg)
	controls := BuildControls(bars, scoreSeries, replay.ReplaySummary, cfg)
	costStress := BuildCostStress(bars, scoreSeries, cfg)
	wfo := BuildWalkForwardReport(bars, cfg)
	verdict := BuildResearchVerdict(replay, baselines, wfo, costStress, replay.FeatureAudit)
	result := PipelineResult{
		Config:       cfg,
		Metadata:     bundle.Metadata,
		Dataset:      dataset,
		ModelBundle:  bundle,
		ScoreSeries:  scoreSeries,
		ReplayReport: replay,
		Baselines:    baselines,
		Controls:     controls,
		CostStress:   costStress,
		WFOReport:    wfo,
		Verdict:      verdict,
	}
	diagnostics, err := BuildDiagnosticsReport(bars, result)
	if err != nil {
		return PipelineResult{}, err
	}
	result.Diagnostics = diagnostics
	validation, err := BuildValidationReport(bars, result)
	if err != nil {
		return PipelineResult{}, err
	}
	result.Validation = validation
	decomposition, err := BuildAlphaDecompositionReport(bars, result)
	if err != nil {
		return PipelineResult{}, err
	}
	result.Decomposition = decomposition
	result.GoNoGo = BuildResearchGoNoGoReport(result)
	return result, nil
}

func ArtifactPaths(outDir string) map[string]string {
	return map[string]string{
		"config_snapshot":        filepath.Join(outDir, "config_snapshot.json"),
		"feature_schema":         filepath.Join(outDir, "feature_schema.json"),
		"dataset":                filepath.Join(outDir, "short_dataset.json"),
		"model_bundle":           filepath.Join(outDir, "short_model_bundle.json"),
		"score_series":           filepath.Join(outDir, "short_score_series.json"),
		"replay":                 filepath.Join(outDir, "short_replay_report.json"),
		"wfo":                    filepath.Join(outDir, "short_wfo_report.json"),
		"baselines":              filepath.Join(outDir, "short_baselines_report.json"),
		"controls":               filepath.Join(outDir, "short_controls_report.json"),
		"cost_stress":            filepath.Join(outDir, "short_cost_stress_report.json"),
		"verdict":                filepath.Join(outDir, "short_verdict.json"),
		"diagnostics":            filepath.Join(outDir, "short_diagnostics_report.json"),
		"wfo_folds":              filepath.Join(outDir, "short_wfo_folds.json"),
		"time_attribution":       filepath.Join(outDir, "short_time_attribution.json"),
		"score_diagnostics":      filepath.Join(outDir, "short_score_diagnostics.json"),
		"regime_diagnostics":     filepath.Join(outDir, "short_regime_diagnostics.json"),
		"feature_diagnostics":    filepath.Join(outDir, "short_feature_diagnostics.json"),
		"threshold_sensitivity":  filepath.Join(outDir, "short_threshold_sensitivity.json"),
		"leakage_checks":         filepath.Join(outDir, "short_leakage_checks.json"),
		"validation":             filepath.Join(outDir, "short_validation_report.json"),
		"frozen_baseline":        filepath.Join(outDir, "short_frozen_baseline.json"),
		"oos_holdout":            filepath.Join(outDir, "short_oos_holdout_report.json"),
		"split_robustness":       filepath.Join(outDir, "short_split_robustness_report.json"),
		"execution_delay":        filepath.Join(outDir, "short_execution_delay_report.json"),
		"temporal_integrity":     filepath.Join(outDir, "short_temporal_integrity_report.json"),
		"threshold_perturbation": filepath.Join(outDir, "short_threshold_perturbation_report.json"),
		"joint_stress":           filepath.Join(outDir, "short_joint_stress_report.json"),
		"risk_filter_audit":      filepath.Join(outDir, "short_risk_filter_audit.json"),
		"alpha_decomposition":    filepath.Join(outDir, "short_alpha_decomposition_report.json"),
		"go_no_go":               filepath.Join(outDir, "short_research_go_no_go_report.json"),
		"manifest":               filepath.Join(outDir, "artifact_manifest.json"),
	}
}

func WriteArtifacts(outDir string, result PipelineResult) (map[string]string, error) {
	if err := os.MkdirAll(outDir, 0755); err != nil {
		return nil, err
	}
	paths := ArtifactPaths(outDir)
	if err := writeJSON(paths["config_snapshot"], result.Config); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["feature_schema"], result.ModelBundle.FeatureSchema); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["dataset"], result.Dataset); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["model_bundle"], result.ModelBundle); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["score_series"], result.ScoreSeries); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["replay"], result.ReplayReport); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["wfo"], result.WFOReport); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["baselines"], result.Baselines); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["controls"], result.Controls); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["cost_stress"], result.CostStress); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["verdict"], result.Verdict); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["diagnostics"], result.Diagnostics); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["wfo_folds"], result.Diagnostics.WFODiagnostics); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["time_attribution"], result.Diagnostics.TimeAttribution); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["score_diagnostics"], result.Diagnostics.ScoreDiagnostics); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["regime_diagnostics"], result.Diagnostics.RegimeDiagnostics); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["feature_diagnostics"], result.Diagnostics.FeatureDiagnostics); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["threshold_sensitivity"], result.Diagnostics.ThresholdSensitivity); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["leakage_checks"], result.Diagnostics.LeakageChecks); err != nil {
		return nil, err
	}
	if err := writeValidationFiles(paths, result.Validation); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["alpha_decomposition"], result.Decomposition); err != nil {
		return nil, err
	}
	if err := writeJSON(paths["go_no_go"], result.GoNoGo); err != nil {
		return nil, err
	}
	manifest, err := buildArtifactManifest(paths, result)
	if err != nil {
		return nil, err
	}
	if err := writeJSON(paths["manifest"], manifest); err != nil {
		return nil, err
	}
	out := make(map[string]string, len(paths))
	for key, value := range paths {
		out[key] = filepath.ToSlash(value)
	}
	return out, nil
}

func writeJSON(path string, value any) error {
	raw, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, append(raw, '\n'), 0644)
}

func ReadJSON(path string, value any) error {
	raw, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	return json.Unmarshal(raw, value)
}

func ReadPipelineResultArtifacts(outDir string) (PipelineResult, error) {
	paths := ArtifactPaths(outDir)
	var result PipelineResult
	if err := ReadJSON(paths["config_snapshot"], &result.Config); err != nil {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["dataset"], &result.Dataset); err != nil {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["model_bundle"], &result.ModelBundle); err != nil {
		return PipelineResult{}, err
	}
	result.Metadata = result.ModelBundle.Metadata
	if err := ReadJSON(paths["score_series"], &result.ScoreSeries); err != nil {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["replay"], &result.ReplayReport); err != nil {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["baselines"], &result.Baselines); err != nil {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["controls"], &result.Controls); err != nil {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["cost_stress"], &result.CostStress); err != nil {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["wfo"], &result.WFOReport); err != nil {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["verdict"], &result.Verdict); err != nil {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["diagnostics"], &result.Diagnostics); err != nil && !errors.Is(err, os.ErrNotExist) {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["validation"], &result.Validation); err != nil && !errors.Is(err, os.ErrNotExist) {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["alpha_decomposition"], &result.Decomposition); err != nil && !errors.Is(err, os.ErrNotExist) {
		return PipelineResult{}, err
	}
	if err := ReadJSON(paths["go_no_go"], &result.GoNoGo); err != nil && !errors.Is(err, os.ErrNotExist) {
		return PipelineResult{}, err
	}
	return result, nil
}

func buildArtifactManifest(paths map[string]string, result PipelineResult) (ArtifactManifest, error) {
	artifactKeys := []string{
		"config_snapshot",
		"feature_schema",
		"dataset",
		"model_bundle",
		"score_series",
		"replay",
		"wfo",
		"baselines",
		"controls",
		"cost_stress",
		"verdict",
		"diagnostics",
		"wfo_folds",
		"time_attribution",
		"score_diagnostics",
		"regime_diagnostics",
		"feature_diagnostics",
		"threshold_sensitivity",
		"leakage_checks",
		"validation",
		"frozen_baseline",
		"oos_holdout",
		"split_robustness",
		"execution_delay",
		"temporal_integrity",
		"threshold_perturbation",
		"joint_stress",
		"risk_filter_audit",
		"alpha_decomposition",
		"go_no_go",
	}
	items := make([]ArtifactManifestItem, 0, len(artifactKeys))
	hashes := make(map[string]string, len(artifactKeys))
	for _, key := range artifactKeys {
		path := paths[key]
		hash, err := fileSHA256(path)
		if err != nil {
			return ArtifactManifest{}, fmt.Errorf("hash artifact %s: %w", filepath.ToSlash(path), err)
		}
		hashes[key] = hash
		items = append(items, ArtifactManifestItem{
			Name:   filepath.Base(path),
			Path:   filepath.ToSlash(path),
			SHA256: hash,
		})
	}
	return ArtifactManifest{
		Module:               "shorttcn_model_lab",
		Symbol:               result.Config.Symbol,
		Interval:             result.Config.Timeframe,
		GeneratedAt:          generatedAt(result),
		DataRange:            artifactDataRange(result),
		Artifacts:            items,
		FeatureSchemaSHA256:  hashes["feature_schema"],
		ConfigSnapshotSHA256: hashes["config_snapshot"],
		ModelSnapshotSHA256:  hashes["model_bundle"],
		ProductionEnabled:    false,
		PromoteAllowed:       false,
		ShadowOnly:           true,
		IsDeepModel:          false,
		Verdict:              result.Verdict.Verdict,
		PromotionBlockers:    result.Verdict.PromotionBlockers,
	}, nil
}

func fileSHA256(path string) (string, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return "", err
	}
	sum := sha256.Sum256(raw)
	return hex.EncodeToString(sum[:]), nil
}

func artifactDataRange(result PipelineResult) ArtifactDataRange {
	start, end := int64(0), int64(0)
	if len(result.Dataset.Rows) > 0 {
		start = result.Dataset.Rows[0].OpenTime
		end = result.Dataset.Rows[len(result.Dataset.Rows)-1].OpenTime
	} else if len(result.ScoreSeries) > 0 {
		start = result.ScoreSeries[0].BarTime
		end = result.ScoreSeries[len(result.ScoreSeries)-1].BarTime
	} else {
		start = result.ModelBundle.TrainStartMS
		end = result.ModelBundle.TrainEndMS
	}
	return ArtifactDataRange{
		Start:   formatUnixMilli(start),
		End:     formatUnixMilli(end),
		StartMS: start,
		EndMS:   end,
	}
}

func generatedAt(result PipelineResult) string {
	if strings.TrimSpace(result.ModelBundle.CreatedAt) != "" {
		return result.ModelBundle.CreatedAt
	}
	if strings.TrimSpace(result.Metadata.GeneratedAt) != "" {
		return result.Metadata.GeneratedAt
	}
	return time.Now().UTC().Format(time.RFC3339)
}

func formatUnixMilli(value int64) string {
	if value <= 0 {
		return ""
	}
	return time.UnixMilli(value).UTC().Format(time.RFC3339)
}
