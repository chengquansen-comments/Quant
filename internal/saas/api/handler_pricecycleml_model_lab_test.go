package api

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"

	"quantsaas/internal/saas/auth"

	"github.com/gin-gonic/gin"
)

func TestPriceCycleMLModelLabTrainCreatesArtifacts(t *testing.T) {
	db := newSystemStatusTestDB(t)
	seedBacktestKLines(t, db, "BTCUSDT", 620)
	outputDir := filepath.Join(t.TempDir(), "pricecycleml")
	handler := newPriceCycleMLModelLabHandlerWithOutputDir(db, outputDir)

	reqBody, err := json.Marshal(map[string]any{
		"symbol":        "BTCUSDT",
		"interval":      "1d",
		"min_rows":      100,
		"warmup_bars":   120,
		"short_bars":    10,
		"medium_bars":   25,
		"long_bars":     50,
		"epochs":        20,
		"learning_rate": 0.01,
		"l2":            0.002,
	})
	if err != nil {
		t.Fatalf("marshal request: %v", err)
	}

	recorder := httptest.NewRecorder()
	c, _ := ginTestContext(recorder, http.MethodPost, "/api/v1/pricecycleml/model-lab/train", reqBody)
	handler.Train(c)

	if recorder.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var payload priceCycleMLModelLabResponse
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if !payload.Available || payload.DatasetRows == 0 || payload.LatestScores == nil || payload.ResearchMatrix == nil {
		t.Fatalf("unexpected train payload: %+v", payload)
	}
	if payload.Models["tcn"].MeanValidationMAE == 0 || payload.Models["patchtst"].MeanValidationMAE == 0 {
		t.Fatalf("expected model metrics in response: %+v", payload.Models)
	}
	for _, name := range []string{"dataset.json", "model_bundle.json", "training_report.json", "latest_scores.json", "score_series.json", "replay_report.json", "research_matrix.json"} {
		if _, err := os.Stat(filepath.Join(outputDir, name)); err != nil {
			t.Fatalf("expected artifact %s: %v", name, err)
		}
	}

	statusRecorder := httptest.NewRecorder()
	statusCtx, _ := ginTestContext(statusRecorder, http.MethodGet, "/api/v1/pricecycleml/model-lab", nil)
	handler.Status(statusCtx)
	if statusRecorder.Code != http.StatusOK {
		t.Fatalf("expected status 200 from status endpoint, got %d body=%s", statusRecorder.Code, statusRecorder.Body.String())
	}
	var statusPayload priceCycleMLModelLabResponse
	if err := json.Unmarshal(statusRecorder.Body.Bytes(), &statusPayload); err != nil {
		t.Fatalf("decode status response: %v", err)
	}
	if !statusPayload.Available || statusPayload.LatestScores == nil || statusPayload.ResearchMatrix == nil || statusPayload.KLineCount != 620 {
		t.Fatalf("unexpected status payload: %+v", statusPayload)
	}
}

func TestModelReplayPromoteGateSkipsOtherStrategies(t *testing.T) {
	if err := validatePriceCycleMLModelReplayPromoteGate("cyclepivot-btc-spot"); err != nil {
		t.Fatalf("non-pricecycleml strategy should not be blocked by model replay gate: %v", err)
	}
}

func ginTestContext(recorder *httptest.ResponseRecorder, method, path string, body []byte) (*gin.Context, *gin.Engine) {
	gin.SetMode(gin.TestMode)
	c, router := gin.CreateTestContext(recorder)
	requestBody := bytes.NewReader(body)
	c.Request = httptest.NewRequest(method, path, requestBody)
	c.Request.Header.Set("Content-Type", "application/json")
	c.Set(claimsContextKey, &auth.Claims{UserID: 1, Role: "user"})
	return c, router
}
