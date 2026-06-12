package api

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"quantsaas/internal/saas/auth"
	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
)

func TestDashboardReturnsAccountBalances(t *testing.T) {
	db := newSystemStatusTestDB(t)
	now := time.Now().UTC()
	user := store.User{
		BaseModel:        store.BaseModel{CreatedAt: now, UpdatedAt: now},
		Email:            "dashboard@example.com",
		PasswordHash:     "not-used",
		Role:             "user",
		SubscriptionPlan: "free",
		InstanceQuota:    1,
		IsActive:         true,
	}
	if err := db.Create(&user).Error; err != nil {
		t.Fatalf("create user: %v", err)
	}
	if err := db.Create(&store.AccountBalance{
		UserID:         user.ID,
		Asset:          "BGB",
		Available:      219.61685169,
		LastSyncedAtMS: 1710000000000,
	}).Error; err != nil {
		t.Fatalf("create account balance: %v", err)
	}
	template := store.StrategyTemplate{
		BaseModel:  store.BaseModel{CreatedAt: now, UpdatedAt: now},
		StrategyID: "trendvol-btc-spot",
		Name:       "TrendVol",
		Version:    "v1",
		IsSpot:     true,
		Manifest:   []byte(`{}`),
	}
	if err := db.Create(&template).Error; err != nil {
		t.Fatalf("create template: %v", err)
	}
	inst := store.StrategyInstance{
		BaseModel:  store.BaseModel{CreatedAt: now, UpdatedAt: now},
		UserID:     user.ID,
		TemplateID: template.ID,
		Name:       "BTC pilot",
		Symbol:     "BTCUSDT",
		Status:     store.InstanceStatusStopped,
	}
	if err := db.Create(&inst).Error; err != nil {
		t.Fatalf("create instance: %v", err)
	}
	if err := db.Create(&store.InstanceBacktestSummary{
		InstanceID:      inst.ID,
		StrategyID:      template.StrategyID,
		Symbol:          inst.Symbol,
		Source:          "instance_backtest",
		RunID:           "run-1",
		ROI:             0.42,
		AnnualizedROI:   0.18,
		MaxDrawdown:     0.12,
		AlphaROI:        0.08,
		EvaluatedFromMS: 1700000000000,
		EvaluatedToMS:   1710000000000,
	}).Error; err != nil {
		t.Fatalf("create backtest summary: %v", err)
	}

	gin.SetMode(gin.TestMode)
	recorder := httptest.NewRecorder()
	c, _ := gin.CreateTestContext(recorder)
	c.Request = httptest.NewRequest(http.MethodGet, "/api/v1/dashboard", nil)
	c.Set(claimsContextKey, &auth.Claims{UserID: user.ID, Role: "user"})

	NewDashboardHandler(db, nil).Get(c)

	if recorder.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var payload struct {
		AccountBalances []accountBalanceView `json:"account_balances"`
		Instances       []instanceView       `json:"instances"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if len(payload.AccountBalances) != 1 || payload.AccountBalances[0].Asset != "BGB" || payload.AccountBalances[0].Total != 219.61685169 {
		t.Fatalf("unexpected account balances: %+v", payload.AccountBalances)
	}
	if len(payload.Instances) != 1 || payload.Instances[0].BacktestSummary == nil {
		t.Fatalf("expected instance backtest summary, got %+v", payload.Instances)
	}
	if payload.Instances[0].BacktestSummary.ROI != 0.42 || payload.Instances[0].BacktestSummary.AnnualizedROI != 0.18 {
		t.Fatalf("unexpected instance backtest summary: %+v", payload.Instances[0].BacktestSummary)
	}
}

func TestDashboardOmitsBacktestSummaryForUnbacktestedInstance(t *testing.T) {
	db := newSystemStatusTestDB(t)
	now := time.Now().UTC()
	user := store.User{
		BaseModel:        store.BaseModel{CreatedAt: now, UpdatedAt: now},
		Email:            "dashboard-champion@example.com",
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
		StrategyID: "trendvol-btc-spot",
		Name:       "TrendVol",
		Version:    "v1",
		IsSpot:     true,
		Manifest:   []byte(`{}`),
	}
	if err := db.Create(&template).Error; err != nil {
		t.Fatalf("create template: %v", err)
	}
	windowScores, err := json.Marshal([]map[string]any{{
		"window": "5y",
		"roi":    0.50,
		"max_dd": 0.22,
		"alpha":  0.14,
	}})
	if err != nil {
		t.Fatalf("marshal window scores: %v", err)
	}
	activatedAt := now.Add(-time.Hour)
	champion := store.GeneRecord{
		BaseModel:    store.BaseModel{CreatedAt: now, UpdatedAt: now},
		StrategyID:   template.StrategyID,
		Role:         store.GeneRoleChampion,
		WindowScores: windowScores,
		MaxDrawdown:  0.22,
		ActivatedAt:  &activatedAt,
	}
	if err := db.Create(&champion).Error; err != nil {
		t.Fatalf("create champion: %v", err)
	}
	if err := db.Create(&store.StrategyInstance{
		BaseModel:  store.BaseModel{CreatedAt: now, UpdatedAt: now},
		UserID:     user.ID,
		TemplateID: template.ID,
		Name:       "Global champion instance",
		Symbol:     "BTCUSDT",
		Status:     store.InstanceStatusStopped,
	}).Error; err != nil {
		t.Fatalf("create instance: %v", err)
	}

	gin.SetMode(gin.TestMode)
	recorder := httptest.NewRecorder()
	c, _ := gin.CreateTestContext(recorder)
	c.Request = httptest.NewRequest(http.MethodGet, "/api/v1/dashboard", nil)
	c.Set(claimsContextKey, &auth.Claims{UserID: user.ID, Role: "user"})

	NewDashboardHandler(db, nil).Get(c)

	if recorder.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var payload struct {
		Instances []instanceView `json:"instances"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if len(payload.Instances) != 1 {
		t.Fatalf("expected one instance, got %+v", payload.Instances)
	}
	if payload.Instances[0].BacktestSummary != nil {
		t.Fatalf("expected no backtest summary before user-run backtest, got %+v", payload.Instances[0].BacktestSummary)
	}
}
