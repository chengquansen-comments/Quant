package api

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"quantsaas/internal/strategies/cyclepivot"
)

func TestCyclePivotResearchBacktestUsesServiceOHLCWithoutVolume(t *testing.T) {
	db := newSystemStatusTestDB(t)
	seedBacktestKLines(t, db, "BTCUSDT", 1500)
	handler := NewCyclePivotResearchHandler(db)

	bars, err := handler.loadOHLCBars(context.Background(), "BTCUSDT", "1d", backtestBarWindow{})
	if err != nil {
		t.Fatalf("load OHLC bars: %v", err)
	}
	if len(bars) != 1500 {
		t.Fatalf("bars len = %d, want 1500", len(bars))
	}
	for _, bar := range bars {
		if bar.Volume != 0 {
			t.Fatalf("research OHLC loader must not populate volume: %+v", bar)
		}
	}

	params := cyclepivot.DefaultParams()
	params.Config.Mode = cyclepivot.ModeAdaptive
	rawParams, err := cyclepivot.EncodeParams(params)
	if err != nil {
		t.Fatalf("encode params: %v", err)
	}
	reqBody, err := json.Marshal(cyclePivotResearchBacktestRequest{
		StrategyID: cyclepivot.StrategyID,
		Symbol:     "BTCUSDT",
		Interval:   "1d",
		ParamPack:  rawParams,
	})
	if err != nil {
		t.Fatalf("marshal request: %v", err)
	}

	recorder := httptest.NewRecorder()
	c, _ := ginTestContext(recorder, http.MethodPost, "/api/v1/research/cyclepivot/backtests", reqBody)
	handler.Backtest(c)

	if recorder.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	var payload cyclePivotResearchBacktestResponse
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if payload.Result == nil || payload.Result.DataQuality != "ohlc" || payload.Result.CloseOnlyWarning {
		t.Fatalf("expected OHLC result without close-only warning: %+v", payload.Result)
	}
	if payload.Result.AdaptiveDiagnostics == nil {
		t.Fatalf("expected adaptive diagnostics in cyclepivot research response")
	}
}

func TestCyclePivotResearchOHLCBarsEndpointOmitsVolume(t *testing.T) {
	db := newSystemStatusTestDB(t)
	seedBacktestKLines(t, db, "BTCUSDT", 20)
	handler := NewCyclePivotResearchHandler(db)

	reqBody, err := json.Marshal(cyclePivotResearchOHLCRequest{
		Symbol:   "BTCUSDT",
		Interval: "1d",
	})
	if err != nil {
		t.Fatalf("marshal request: %v", err)
	}
	recorder := httptest.NewRecorder()
	c, _ := ginTestContext(recorder, http.MethodPost, "/api/v1/research/cyclepivot/ohlc-bars", reqBody)
	handler.OHLCBars(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	var payload cyclePivotResearchOHLCResponse
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if payload.RowCount != 20 || len(payload.Bars) != 20 {
		t.Fatalf("unexpected OHLC rows: count=%d len=%d", payload.RowCount, len(payload.Bars))
	}
	raw := recorder.Body.String()
	if strings.Contains(strings.ToLower(raw), "volume") {
		t.Fatalf("OHLC research endpoint must not expose volume: %s", raw)
	}
}
