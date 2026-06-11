package api

import (
	"bytes"
	"encoding/json"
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
