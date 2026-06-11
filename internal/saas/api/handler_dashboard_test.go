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
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if len(payload.AccountBalances) != 1 || payload.AccountBalances[0].Asset != "BGB" || payload.AccountBalances[0].Total != 219.61685169 {
		t.Fatalf("unexpected account balances: %+v", payload.AccountBalances)
	}
}
