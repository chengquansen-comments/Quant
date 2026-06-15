package api

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
	"time"

	"quantsaas/internal/saas/store"
)

func TestShortTCNModelLabStatusWithoutArtifacts(t *testing.T) {
	db := newSystemStatusTestDB(t)
	outputRoot := filepath.Join(t.TempDir(), "shorttcn")
	handler := newShortTCNModelLabHandlerWithOutputRoot(db, outputRoot)

	recorder := httptest.NewRecorder()
	c, _ := ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/status", nil)
	handler.Status(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	var payload shortTCNModelLabResponse
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if payload.Available || !payload.ResearchOnly || payload.ProductionEnabled || payload.IsDeepModel {
		t.Fatalf("unexpected empty status payload: %+v", payload)
	}
	if payload.PromoteAllowed || !payload.ShadowOnly || len(payload.PromotionBlockers) == 0 {
		t.Fatalf("expected explicit shadow-only blockers: %+v", payload)
	}
}

func TestShortTCNModelLabTrainCreatesArtifacts(t *testing.T) {
	db := newSystemStatusTestDB(t)
	seedShortTCNKLines(t, db, "BTCUSDT", "4h", 360)
	outputRoot := filepath.Join(t.TempDir(), "shorttcn")
	handler := newShortTCNModelLabHandlerWithOutputRoot(db, outputRoot)

	reqBody, err := json.Marshal(map[string]any{
		"symbol":   "BTCUSDT",
		"interval": "4h",
		"min_rows": 300,
	})
	if err != nil {
		t.Fatalf("marshal request: %v", err)
	}
	recorder := httptest.NewRecorder()
	c, _ := ginTestContext(recorder, http.MethodPost, "/api/v1/shorttcn/model-lab/train", reqBody)
	handler.Train(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	var payload shortTCNModelLabResponse
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if !payload.Available || payload.DatasetRows == 0 || payload.LatestScore == nil || payload.ReplayReport == nil || payload.WFOReport == nil || payload.Verdict == nil {
		t.Fatalf("unexpected train payload: %+v", payload)
	}
	if payload.ArtifactManifest == nil || payload.LatestManifestSummary == nil || payload.CompareReport == nil {
		t.Fatalf("expected manifest and compare payload: %+v", payload)
	}
	if payload.Diagnostics == nil || payload.DiagnosticsCompare == nil || !payload.Diagnostics.DiagnosticsOnly {
		t.Fatalf("expected diagnostics payload: %+v", payload)
	}
	if payload.Validation == nil || payload.ValidationCompare == nil || !payload.Validation.ValidationOnly || !payload.Validation.DiagnosticsOnly {
		t.Fatalf("expected validation payload: %+v", payload)
	}
	if payload.Decomposition == nil || payload.GoNoGo == nil || payload.GoNoGoCompare == nil {
		t.Fatalf("expected decomposition and go/no-go payload: %+v", payload)
	}
	if payload.GoNoGo.Verdict != "research" || payload.GoNoGo.ProductionEnabled || payload.GoNoGo.PromoteAllowed || !payload.GoNoGo.ShadowOnly || payload.GoNoGo.IsDeepModel || !payload.GoNoGo.DiagnosticsOnly || !payload.GoNoGo.ValidationOnly || !payload.GoNoGo.DecompositionOnly || !payload.GoNoGo.GoNoGoOnly {
		t.Fatalf("unexpected go/no-go flags: %+v", payload.GoNoGo)
	}
	if payload.Verdict.Verdict != "research" && payload.Verdict.Verdict != "reject" {
		t.Fatalf("unexpected research verdict: %+v", payload.Verdict)
	}
	if payload.Verdict.ProductionEnabled || payload.Verdict.PromoteAllowed || !payload.Verdict.ShadowOnly || len(payload.Verdict.PromotionBlockers) == 0 {
		t.Fatalf("shorttcn verdict must stay shadow-only: %+v", payload.Verdict)
	}
	if payload.Metadata == nil || payload.Metadata.ModelType != "go_short_tcn_surrogate" || payload.Metadata.IsDeepModel || payload.Metadata.ProductionEnabled {
		t.Fatalf("unexpected metadata: %+v", payload.Metadata)
	}
	for _, name := range []string{
		"config_snapshot.json",
		"feature_schema.json",
		"short_score_series.json",
		"short_replay_report.json",
		"short_wfo_report.json",
		"short_baselines_report.json",
		"short_controls_report.json",
		"short_cost_stress_report.json",
		"short_diagnostics_report.json",
		"short_wfo_folds.json",
		"short_score_diagnostics.json",
		"short_leakage_checks.json",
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
		"artifact_manifest.json",
	} {
		if _, err := os.Stat(filepath.Join(outputRoot, "4h", name)); err != nil {
			t.Fatalf("expected artifact %s: %v", name, err)
		}
	}
	if _, err := os.Stat(filepath.Join(outputRoot, "short_interval_compare_report.json")); err != nil {
		t.Fatalf("expected compare report: %v", err)
	}
	if _, err := os.Stat(filepath.Join(outputRoot, "short_diagnostics_compare_report.json")); err != nil {
		t.Fatalf("expected diagnostics compare report: %v", err)
	}
	if _, err := os.Stat(filepath.Join(outputRoot, "short_validation_compare_report.json")); err != nil {
		t.Fatalf("expected validation compare report: %v", err)
	}
	if _, err := os.Stat(filepath.Join(outputRoot, "short_research_go_no_go_compare_report.json")); err != nil {
		t.Fatalf("expected go/no-go compare report: %v", err)
	}

	recorder = httptest.NewRecorder()
	c, _ = ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/report?interval=4h&view=diagnostics", nil)
	handler.Report(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected diagnostics report 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	var diagnosticsPayload shortTCNModelLabResponse
	if err := json.Unmarshal(recorder.Body.Bytes(), &diagnosticsPayload); err != nil {
		t.Fatalf("decode diagnostics response: %v", err)
	}
	if diagnosticsPayload.Diagnostics == nil || !diagnosticsPayload.Diagnostics.DiagnosticsOnly || diagnosticsPayload.Diagnostics.ProductionEnabled || diagnosticsPayload.Diagnostics.PromoteAllowed || !diagnosticsPayload.Diagnostics.ShadowOnly || diagnosticsPayload.Diagnostics.IsDeepModel {
		t.Fatalf("unexpected diagnostics response: %+v", diagnosticsPayload.Diagnostics)
	}

	recorder = httptest.NewRecorder()
	c, _ = ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/report?interval=4h&view=validation", nil)
	handler.Report(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected validation report 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	var validationPayload shortTCNModelLabResponse
	if err := json.Unmarshal(recorder.Body.Bytes(), &validationPayload); err != nil {
		t.Fatalf("decode validation response: %v", err)
	}
	if validationPayload.Validation == nil || !validationPayload.Validation.ValidationOnly || !validationPayload.Validation.DiagnosticsOnly || validationPayload.Validation.ProductionEnabled || validationPayload.Validation.PromoteAllowed || !validationPayload.Validation.ShadowOnly || validationPayload.Validation.IsDeepModel {
		t.Fatalf("unexpected validation response: %+v", validationPayload.Validation)
	}
	if validationPayload.Validation.FrozenBaseline.ConfigSHA256 == "" || validationPayload.TemporalIntegrityWarningCount < 0 {
		t.Fatalf("validation status missing metadata: %+v", validationPayload)
	}

	recorder = httptest.NewRecorder()
	c, _ = ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/report?interval=compare&view=diagnostics", nil)
	handler.Report(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected diagnostics compare 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	recorder = httptest.NewRecorder()
	c, _ = ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/report?interval=compare&view=validation", nil)
	handler.Report(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected validation compare 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	recorder = httptest.NewRecorder()
	c, _ = ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/report?interval=4h&view=decomposition", nil)
	handler.Report(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected decomposition report 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	var decompositionPayload shortTCNModelLabResponse
	if err := json.Unmarshal(recorder.Body.Bytes(), &decompositionPayload); err != nil {
		t.Fatalf("decode decomposition response: %v", err)
	}
	if decompositionPayload.Decomposition == nil || !decompositionPayload.Decomposition.DecompositionOnly || decompositionPayload.Decomposition.ProductionEnabled || decompositionPayload.Decomposition.PromoteAllowed || !decompositionPayload.Decomposition.ShadowOnly || decompositionPayload.Decomposition.IsDeepModel {
		t.Fatalf("unexpected decomposition response: %+v", decompositionPayload.Decomposition)
	}

	recorder = httptest.NewRecorder()
	c, _ = ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/report?interval=4h&view=go-no-go", nil)
	handler.Report(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected go/no-go report 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	var goNoGoPayload shortTCNModelLabResponse
	if err := json.Unmarshal(recorder.Body.Bytes(), &goNoGoPayload); err != nil {
		t.Fatalf("decode go/no-go response: %v", err)
	}
	if goNoGoPayload.GoNoGo == nil || !goNoGoPayload.GoNoGo.GoNoGoOnly || goNoGoPayload.GoNoGo.Verdict != "research" || goNoGoPayload.GoNoGo.ProductionEnabled || goNoGoPayload.GoNoGo.PromoteAllowed || !goNoGoPayload.GoNoGo.ShadowOnly || goNoGoPayload.GoNoGo.IsDeepModel {
		t.Fatalf("unexpected go/no-go response: %+v", goNoGoPayload.GoNoGo)
	}

	recorder = httptest.NewRecorder()
	c, _ = ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/report?interval=compare&view=go-no-go", nil)
	handler.Report(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected go/no-go compare 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
}

func TestShortTCNModelLabReportMissingInterval(t *testing.T) {
	db := newSystemStatusTestDB(t)
	outputRoot := filepath.Join(t.TempDir(), "shorttcn")
	handler := newShortTCNModelLabHandlerWithOutputRoot(db, outputRoot)

	recorder := httptest.NewRecorder()
	c, _ := ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/report?interval=1h", nil)
	handler.Report(c)
	if recorder.Code != http.StatusNotFound {
		t.Fatalf("expected 404, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	recorder = httptest.NewRecorder()
	c, _ = ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/report?interval=1h&view=diagnostics", nil)
	handler.Report(c)
	if recorder.Code != http.StatusNotFound {
		t.Fatalf("expected diagnostics 404, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	recorder = httptest.NewRecorder()
	c, _ = ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/report?interval=1h&view=validation", nil)
	handler.Report(c)
	if recorder.Code != http.StatusNotFound {
		t.Fatalf("expected validation 404, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	recorder = httptest.NewRecorder()
	c, _ = ginTestContext(recorder, http.MethodGet, "/api/v1/shorttcn/model-lab/report?interval=1h&view=go-no-go", nil)
	handler.Report(c)
	if recorder.Code != http.StatusNotFound {
		t.Fatalf("expected go/no-go 404, got %d body=%s", recorder.Code, recorder.Body.String())
	}
}

func seedShortTCNKLines(t *testing.T, db *store.DB, symbol, interval string, count int) {
	t.Helper()
	start := time.Date(2024, time.January, 1, 0, 0, 0, 0, time.UTC)
	step := 4 * time.Hour
	if interval == "1h" {
		step = time.Hour
	}
	price := 100.0
	rows := make([]store.KLine, 0, count)
	for i := 0; i < count; i++ {
		price *= 1.001 + float64(i%11-5)*0.0005
		openTime := start.Add(time.Duration(i) * step).UnixMilli()
		rows = append(rows, store.KLine{
			Symbol:    symbol,
			Interval:  interval,
			OpenTime:  openTime,
			Open:      price * 0.999,
			High:      price * 1.01,
			Low:       price * 0.99,
			Close:     price,
			Volume:    999999,
			CloseTime: openTime + int64(step/time.Millisecond) - 1,
		})
	}
	if err := db.Create(&rows).Error; err != nil {
		t.Fatalf("seed shorttcn klines: %v", err)
	}
}
