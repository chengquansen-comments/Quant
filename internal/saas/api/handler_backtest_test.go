package api

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"quantsaas/internal/saas/auth"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/sigbalance"

	"github.com/gin-gonic/gin"
)

func TestBacktestCreateUsesInstanceContext(t *testing.T) {
	db := newSystemStatusTestDB(t)
	now := time.Now().UTC()

	user := store.User{
		BaseModel:        store.BaseModel{CreatedAt: now, UpdatedAt: now},
		Email:            "backtest-instance@example.com",
		PasswordHash:     "not-used",
		Role:             "user",
		SubscriptionPlan: "free",
		InstanceQuota:    1,
		IsActive:         true,
	}
	if err := db.Create(&user).Error; err != nil {
		t.Fatalf("create user: %v", err)
	}

	template := store.StrategyTemplate{
		BaseModel:  store.BaseModel{CreatedAt: now, UpdatedAt: now},
		StrategyID: sigbalance.StrategyID,
		Name:       sigbalance.StrategyName,
		Version:    sigbalance.Version,
		IsSpot:     true,
		Manifest:   []byte(`{}`),
	}
	if err := db.Create(&template).Error; err != nil {
		t.Fatalf("create template: %v", err)
	}

	params := sigbalance.DefaultParams()
	params.SpawnPoint.Policy.InitialCapitalUSDT = 777
	params.SpawnPoint.Policy.MonthlyInjectUSDT = 0
	rawParams, err := sigbalance.EncodeParams(params)
	if err != nil {
		t.Fatalf("encode params: %v", err)
	}
	activatedAt := now.Add(-time.Hour)
	champion := store.GeneRecord{
		BaseModel:   store.BaseModel{CreatedAt: now, UpdatedAt: now},
		StrategyID:  sigbalance.StrategyID,
		Role:        store.GeneRoleChampion,
		ParamPack:   rawParams,
		ActivatedAt: &activatedAt,
	}
	if err := db.Create(&champion).Error; err != nil {
		t.Fatalf("create champion: %v", err)
	}

	inst := store.StrategyInstance{
		BaseModel:         store.BaseModel{CreatedAt: now, UpdatedAt: now},
		UserID:            user.ID,
		TemplateID:        template.ID,
		ActiveGeneID:      &champion.ID,
		Name:              "BTC instance",
		Symbol:            "BTCUSDT",
		Status:            store.InstanceStatusStopped,
		CapitalQuotaUSDT:  2500,
		MonthlyInjectUSDT: 0,
		ColdSealedBTC:     0,
	}
	if err := db.Create(&inst).Error; err != nil {
		t.Fatalf("create instance: %v", err)
	}
	seedBacktestKLines(t, db, inst.Symbol, 320)

	reqBody, err := json.Marshal(map[string]any{
		"instance_id":  inst.ID,
		"use_champion": true,
	})
	if err != nil {
		t.Fatalf("marshal request: %v", err)
	}

	gin.SetMode(gin.TestMode)
	recorder := httptest.NewRecorder()
	c, _ := gin.CreateTestContext(recorder)
	c.Request = httptest.NewRequest(http.MethodPost, "/api/v1/backtests", bytes.NewReader(reqBody))
	c.Request.Header.Set("Content-Type", "application/json")
	c.Set(claimsContextKey, &auth.Claims{UserID: user.ID, Role: "user"})

	NewBacktestHandler(db).Create(c)

	if recorder.Code != http.StatusAccepted {
		t.Fatalf("expected status 202, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var payload backtestRun
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if payload.InstanceID == nil || *payload.InstanceID != inst.ID {
		t.Fatalf("expected instance id %d, got %+v", inst.ID, payload.InstanceID)
	}
	if payload.StrategyID != sigbalance.StrategyID || payload.Symbol != inst.Symbol {
		t.Fatalf("unexpected run context: %+v", payload)
	}
	if payload.Result == nil || payload.Result.TotalInjected != inst.CapitalQuotaUSDT {
		t.Fatalf("expected instance capital %.2f to drive backtest, got %+v", inst.CapitalQuotaUSDT, payload.Result)
	}

	var summary store.InstanceBacktestSummary
	if err := db.Where("instance_id = ?", inst.ID).First(&summary).Error; err != nil {
		t.Fatalf("load persisted backtest summary: %v", err)
	}
	if summary.StrategyID != sigbalance.StrategyID || summary.Symbol != inst.Symbol || summary.RunID != payload.ID {
		t.Fatalf("unexpected persisted summary identity: %+v", summary)
	}
	if summary.TotalInjected != inst.CapitalQuotaUSDT || summary.ROI != payload.Result.ROI || summary.MaxDrawdown != payload.Result.MaxDrawdown {
		t.Fatalf("persisted summary does not match metrics: summary=%+v metrics=%+v", summary, payload.Result)
	}
	if summary.EvaluatedFromMS == 0 || summary.EvaluatedToMS <= summary.EvaluatedFromMS {
		t.Fatalf("expected persisted evaluation bounds, got %+v", summary)
	}
}

func TestBacktestCreateUsesInstanceContextWithCapitalPolicyOverride(t *testing.T) {
	db := newSystemStatusTestDB(t)
	now := time.Now().UTC()

	user := store.User{
		BaseModel:        store.BaseModel{CreatedAt: now, UpdatedAt: now},
		Email:            "backtest-instance-override@example.com",
		PasswordHash:     "not-used",
		Role:             "user",
		SubscriptionPlan: "free",
		InstanceQuota:    1,
		IsActive:         true,
	}
	if err := db.Create(&user).Error; err != nil {
		t.Fatalf("create user: %v", err)
	}

	template := store.StrategyTemplate{
		BaseModel:  store.BaseModel{CreatedAt: now, UpdatedAt: now},
		StrategyID: sigbalance.StrategyID,
		Name:       sigbalance.StrategyName,
		Version:    sigbalance.Version,
		IsSpot:     true,
		Manifest:   []byte(`{}`),
	}
	if err := db.Create(&template).Error; err != nil {
		t.Fatalf("create template: %v", err)
	}

	params := sigbalance.DefaultParams()
	params.SpawnPoint.Policy.InitialCapitalUSDT = 777
	params.SpawnPoint.Policy.MonthlyInjectUSDT = 200
	rawParams, err := sigbalance.EncodeParams(params)
	if err != nil {
		t.Fatalf("encode params: %v", err)
	}
	activatedAt := now.Add(-time.Hour)
	champion := store.GeneRecord{
		BaseModel:   store.BaseModel{CreatedAt: now, UpdatedAt: now},
		StrategyID:  sigbalance.StrategyID,
		Role:        store.GeneRoleChampion,
		ParamPack:   rawParams,
		ActivatedAt: &activatedAt,
	}
	if err := db.Create(&champion).Error; err != nil {
		t.Fatalf("create champion: %v", err)
	}

	inst := store.StrategyInstance{
		BaseModel:         store.BaseModel{CreatedAt: now, UpdatedAt: now},
		UserID:            user.ID,
		TemplateID:        template.ID,
		ActiveGeneID:      &champion.ID,
		Name:              "Override instance",
		Symbol:            "OVERRIDEUSDT",
		Status:            store.InstanceStatusStopped,
		CapitalQuotaUSDT:  2500,
		MonthlyInjectUSDT: 500,
		ColdSealedBTC:     0,
	}
	if err := db.Create(&inst).Error; err != nil {
		t.Fatalf("create instance: %v", err)
	}
	seedBacktestKLines(t, db, inst.Symbol, 320)

	reqBody, err := json.Marshal(map[string]any{
		"instance_id":  inst.ID,
		"use_champion": true,
		"capital_policy": map[string]any{
			"initial_capital_usdt": 10000,
			"monthly_inject_usdt":  0,
			"cold_sealed_btc":      0,
		},
	})
	if err != nil {
		t.Fatalf("marshal request: %v", err)
	}

	gin.SetMode(gin.TestMode)
	recorder := httptest.NewRecorder()
	c, _ := gin.CreateTestContext(recorder)
	c.Request = httptest.NewRequest(http.MethodPost, "/api/v1/backtests", bytes.NewReader(reqBody))
	c.Request.Header.Set("Content-Type", "application/json")
	c.Set(claimsContextKey, &auth.Claims{UserID: user.ID, Role: "user"})

	NewBacktestHandler(db).Create(c)

	if recorder.Code != http.StatusAccepted {
		t.Fatalf("expected status 202, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var payload backtestRun
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if payload.InstanceID == nil || *payload.InstanceID != inst.ID {
		t.Fatalf("expected instance id %d, got %+v", inst.ID, payload.InstanceID)
	}
	if payload.StrategyID != sigbalance.StrategyID || payload.Symbol != inst.Symbol {
		t.Fatalf("expected instance strategy and symbol, got %+v", payload)
	}
	if payload.Result == nil || payload.Result.TotalInjected != 10000 {
		t.Fatalf("expected capital override to drive total injected 10000, got %+v", payload.Result)
	}

	var summaryCount int64
	if err := db.Model(&store.InstanceBacktestSummary{}).Where("instance_id = ?", inst.ID).Count(&summaryCount).Error; err != nil {
		t.Fatalf("count summaries: %v", err)
	}
	if summaryCount != 0 {
		t.Fatalf("expected comparison backtest not to persist instance summary, got %d", summaryCount)
	}
}

func TestBacktestLoadBarsAppliesDateRange(t *testing.T) {
	db := newSystemStatusTestDB(t)
	symbol := "RANGEUSDT"
	rows := []store.KLine{
		testKLine(symbol, time.Date(2025, time.January, 1, 0, 0, 0, 0, time.UTC), 100),
		testKLine(symbol, time.Date(2025, time.February, 1, 0, 0, 0, 0, time.UTC), 110),
		testKLine(symbol, time.Date(2025, time.March, 1, 0, 0, 0, 0, time.UTC), 120),
		testKLine(symbol, time.Date(2025, time.April, 1, 0, 0, 0, 0, time.UTC), 130),
	}
	if err := db.Create(&rows).Error; err != nil {
		t.Fatalf("seed klines: %v", err)
	}

	window := backtestBarWindow{
		FromMS: rows[1].OpenTime,
		ToMS:   rows[2].OpenTime,
	}
	window.WarmupDays = defaultBacktestWarmupDays
	bars, err := NewBacktestHandler(db).loadBars(context.Background(), symbol, window)
	if err != nil {
		t.Fatalf("load bars: %v", err)
	}
	if len(bars) != 3 {
		t.Fatalf("expected warmup plus 2 bars in date range, got %d", len(bars))
	}
	if got, want := bars[0].OpenTime, rows[0].OpenTime; got != want {
		t.Fatalf("expected warmup bar before range start %d, got %d", want, got)
	}
	if got, want := bars[1].OpenTime, rows[1].OpenTime; got != want {
		t.Fatalf("expected first eval bar at range start %d, got %d", want, got)
	}
	if got, want := bars[2].OpenTime, rows[2].OpenTime; got != want {
		t.Fatalf("expected last bar at range end %d, got %d", want, got)
	}
	if got, want := backtestEvalStartMS(bars, backtestBarWindow{FromMS: rows[1].OpenTime}), rows[1].OpenTime; got != want {
		t.Fatalf("expected eval start to stay at requested range start %d, got %d", want, got)
	}
}

func TestBacktestLoadBarsRejectsUncoveredDateRange(t *testing.T) {
	db := newSystemStatusTestDB(t)
	symbol := "SHORTUSDT"
	rows := []store.KLine{
		testKLine(symbol, time.Date(2020, time.January, 1, 0, 0, 0, 0, time.UTC), 100),
		testKLine(symbol, time.Date(2020, time.January, 2, 0, 0, 0, 0, time.UTC), 101),
	}
	if err := db.Create(&rows).Error; err != nil {
		t.Fatalf("seed klines: %v", err)
	}

	_, err := NewBacktestHandler(db).loadBars(context.Background(), symbol, backtestBarWindow{
		FromMS: time.Date(2014, time.June, 12, 0, 0, 0, 0, time.UTC).UnixMilli(),
		ToMS:   rows[1].OpenTime,
	})
	if !errors.Is(err, errInsufficientBacktestData) {
		t.Fatalf("expected insufficient coverage error, got %v", err)
	}
}

func seedBacktestKLines(t *testing.T, db *store.DB, symbol string, count int) {
	t.Helper()

	start := time.Date(2025, time.January, 1, 0, 0, 0, 0, time.UTC)
	price := 100.0
	rows := make([]store.KLine, 0, count)
	for i := 0; i < count; i++ {
		price += 0.15 + float64(i%9-4)*0.03
		openTime := start.AddDate(0, 0, i).UnixMilli()
		rows = append(rows, store.KLine{
			Symbol:    symbol,
			Interval:  "1d",
			OpenTime:  openTime,
			Open:      price,
			High:      price * 1.01,
			Low:       price * 0.99,
			Close:     price,
			Volume:    100,
			CloseTime: openTime + int64((24*time.Hour)/time.Millisecond) - 1,
		})
	}
	if err := db.Create(&rows).Error; err != nil {
		t.Fatalf("seed klines: %v", err)
	}
}

func testKLine(symbol string, openAt time.Time, close float64) store.KLine {
	openTime := openAt.UnixMilli()
	return store.KLine{
		Symbol:    symbol,
		Interval:  "1d",
		OpenTime:  openTime,
		Open:      close,
		High:      close * 1.01,
		Low:       close * 0.99,
		Close:     close,
		Volume:    100,
		CloseTime: openTime + int64((24*time.Hour)/time.Millisecond) - 1,
	}
}
