package api

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"quantsaas/internal/saas/auth"
	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
)

func TestSystemStatusUsesSyncedAccountBalancesForAPIConfigured(t *testing.T) {
	db := newSystemStatusTestDB(t)
	now := time.Now().UTC()
	user := store.User{
		BaseModel:        store.BaseModel{CreatedAt: now, UpdatedAt: now},
		Email:            "system-status@example.com",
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
	gin.SetMode(gin.TestMode)
	recorder := httptest.NewRecorder()
	c, _ := gin.CreateTestContext(recorder)
	c.Request = httptest.NewRequest(http.MethodGet, "/api/v1/system/status", nil)
	c.Set(claimsContextKey, &auth.Claims{UserID: user.ID, Role: "user"})

	NewSystemHandler(db, nil, saasconfig.AppRoleSaaS).Get(c)

	if recorder.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var payload struct {
		APIConfigured         bool                 `json:"api_configured"`
		AccountBalanceCount   int                  `json:"account_balance_count"`
		LastBalanceSyncedAtMS int64                `json:"last_balance_synced_at_ms"`
		AccountBalances       []accountBalanceView `json:"account_balances"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if !payload.APIConfigured {
		t.Fatal("expected synced account balance to mark API configured")
	}
	if payload.AccountBalanceCount != 1 || payload.LastBalanceSyncedAtMS != 1710000000000 {
		t.Fatalf("unexpected balance sync metadata: %+v", payload)
	}
	if len(payload.AccountBalances) != 1 || payload.AccountBalances[0].Asset != "BGB" || payload.AccountBalances[0].Total != 219.61685169 {
		t.Fatalf("unexpected account balances: %+v", payload.AccountBalances)
	}
}

func newSystemStatusTestDB(t *testing.T) *store.DB {
	t.Helper()

	dsn := fmt.Sprintf("file:%s?mode=memory&cache=shared", strings.ReplaceAll(t.Name(), "/", "_"))
	gormDB, err := gorm.Open(sqlite.Dialector{DriverName: "sqlite", DSN: dsn}, &gorm.Config{})
	if err != nil {
		t.Fatalf("open sqlite db: %v", err)
	}
	if err := gormDB.AutoMigrate(
		&store.User{},
		&store.StrategyTemplate{},
		&store.StrategyTemplateTombstone{},
		&store.GeneRecord{},
		&store.StrategyInstance{},
		&store.PortfolioState{},
		&store.InstanceBacktestSummary{},
		&store.RuntimeState{},
		&store.SpotLot{},
		&store.SpotExecution{},
		&store.TradeRecord{},
		&store.AuditLog{},
		&store.AccountBalance{},
		&store.KLine{},
	); err != nil {
		t.Fatalf("auto migrate test db: %v", err)
	}
	return &store.DB{DB: gormDB}
}
