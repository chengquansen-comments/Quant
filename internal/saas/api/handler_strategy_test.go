package api

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"testing"

	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
)

func TestStrategyListEnsuresCycleSigTemplate(t *testing.T) {
	db := newSystemStatusTestDB(t)

	gin.SetMode(gin.TestMode)
	recorder := httptest.NewRecorder()
	c, _ := gin.CreateTestContext(recorder)
	c.Request = httptest.NewRequest(http.MethodGet, "/api/v1/strategies", nil)

	NewStrategyHandler(db).List(c)

	if recorder.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var payload []templateView
	if err := json.Unmarshal(recorder.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode response: %v", err)
	}

	for _, template := range payload {
		if template.StrategyID == "cyclesig-btc-spot" {
			return
		}
	}
	t.Fatalf("expected cyclesig-btc-spot in strategy template list, got %+v", payload)
}

func TestStrategyTemplateDeleteRestoreAndInUseGuard(t *testing.T) {
	db := newSystemStatusTestDB(t)
	handler := NewStrategyHandler(db)

	template := store.StrategyTemplate{
		StrategyID: "trash-test-btc-spot",
		Name:       "Trash Test",
		Version:    "v1",
		IsSpot:     true,
		Manifest:   []byte(`{}`),
	}
	if err := db.Create(&template).Error; err != nil {
		t.Fatalf("seed template: %v", err)
	}
	user := store.User{
		Email:        "template-guard@example.com",
		PasswordHash: "hash",
		Role:         "user",
		IsActive:     true,
	}
	if err := db.Create(&user).Error; err != nil {
		t.Fatalf("seed user: %v", err)
	}
	instance := store.StrategyInstance{
		UserID:     user.ID,
		TemplateID: template.ID,
		Name:       "Uses template",
		Symbol:     "BTCUSDT",
		Status:     store.InstanceStatusStopped,
	}
	if err := db.Create(&instance).Error; err != nil {
		t.Fatalf("seed instance: %v", err)
	}

	recorder := performStrategyHandlerRequest(http.MethodDelete, "/api/v1/strategies/1", "id", template.ID, handler.Delete)
	if recorder.Code != http.StatusConflict {
		t.Fatalf("expected in-use delete status 409, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	if err := db.Delete(&instance).Error; err != nil {
		t.Fatalf("trash instance: %v", err)
	}
	recorder = performStrategyHandlerRequest(http.MethodDelete, "/api/v1/strategies/1", "id", template.ID, handler.Delete)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected delete status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var visibleCount int64
	if err := db.Model(&store.StrategyTemplate{}).Where("id = ?", template.ID).Count(&visibleCount).Error; err != nil {
		t.Fatalf("count visible template: %v", err)
	}
	if visibleCount != 0 {
		t.Fatalf("expected deleted template hidden from normal queries, got %d", visibleCount)
	}

	recorder = performStrategyHandlerRequest(http.MethodPost, "/api/v1/trash/strategies/1/restore", "id", template.ID, handler.Restore)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected restore status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	if err := db.First(&store.StrategyTemplate{}, template.ID).Error; err != nil {
		t.Fatalf("load restored template: %v", err)
	}
}

func performStrategyHandlerRequest(method, target, paramName string, paramValue uint, handler gin.HandlerFunc) *httptest.ResponseRecorder {
	gin.SetMode(gin.TestMode)
	recorder := httptest.NewRecorder()
	c, _ := gin.CreateTestContext(recorder)
	c.Params = gin.Params{{Key: paramName, Value: fmt.Sprintf("%d", paramValue)}}
	c.Request = httptest.NewRequest(method, target, nil)
	handler(c)
	return recorder
}
