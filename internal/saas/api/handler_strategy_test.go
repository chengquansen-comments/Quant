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

func TestStrategyTemplateDeleteRestoreIgnoresInstanceReferences(t *testing.T) {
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
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected in-use soft delete status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	var instanceCount int64
	if err := db.Model(&store.StrategyInstance{}).Where("id = ?", instance.ID).Count(&instanceCount).Error; err != nil {
		t.Fatalf("count instance: %v", err)
	}
	if instanceCount != 1 {
		t.Fatalf("expected instance to remain after template soft delete, got %d", instanceCount)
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

func TestPermanentDeleteTemplateInvalidatesActiveInstances(t *testing.T) {
	db := newSystemStatusTestDB(t)
	handler := NewStrategyHandler(db)

	template := store.StrategyTemplate{
		StrategyID: "purge-with-active-instance",
		Name:       "Purge With Active Instance",
		Version:    "v1",
		IsSpot:     true,
		Manifest:   []byte(`{}`),
	}
	if err := db.Create(&template).Error; err != nil {
		t.Fatalf("seed template: %v", err)
	}
	user := store.User{
		Email:        "purge-active-template@example.com",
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
		Name:       "Active child",
		Symbol:     "BTCUSDT",
		Status:     store.InstanceStatusRunning,
	}
	if err := db.Create(&instance).Error; err != nil {
		t.Fatalf("seed instance: %v", err)
	}

	recorder := performStrategyHandlerRequest(http.MethodDelete, "/api/v1/strategies/1", "id", template.ID, handler.Delete)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected soft delete status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	recorder = performStrategyHandlerRequest(http.MethodDelete, "/api/v1/trash/strategies/1", "id", template.ID, handler.PermanentDelete)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected permanent delete status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var updated store.StrategyInstance
	if err := db.First(&updated, instance.ID).Error; err != nil {
		t.Fatalf("load invalidated instance: %v", err)
	}
	if updated.Status != store.InstanceStatusError || updated.LastError == "" || updated.StoppedAt == nil {
		t.Fatalf("expected active instance invalidated, got %+v", updated)
	}

	var tombstoneCount int64
	if err := db.Model(&store.StrategyTemplateTombstone{}).
		Where("strategy_id = ? AND version = ?", template.StrategyID, template.Version).
		Count(&tombstoneCount).Error; err != nil {
		t.Fatalf("count tombstone: %v", err)
	}
	if tombstoneCount != 1 {
		t.Fatalf("expected tombstone for visually purged template, got %d", tombstoneCount)
	}
}

func TestPermanentDeleteBuiltinTemplatePreventsReseed(t *testing.T) {
	db := newSystemStatusTestDB(t)
	handler := NewStrategyHandler(db)

	recorder := httptest.NewRecorder()
	c, _ := gin.CreateTestContext(recorder)
	c.Request = httptest.NewRequest(http.MethodGet, "/api/v1/strategies", nil)
	handler.List(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected initial list status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var template store.StrategyTemplate
	if err := db.Where("strategy_id = ?", "cyclesig-btc-spot").First(&template).Error; err != nil {
		t.Fatalf("load builtin template: %v", err)
	}

	recorder = performStrategyHandlerRequest(http.MethodDelete, "/api/v1/strategies/1", "id", template.ID, handler.Delete)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected soft delete status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	recorder = performStrategyHandlerRequest(http.MethodDelete, "/api/v1/trash/strategies/1", "id", template.ID, handler.PermanentDelete)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected permanent delete status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	recorder = httptest.NewRecorder()
	c, _ = gin.CreateTestContext(recorder)
	c.Request = httptest.NewRequest(http.MethodGet, "/api/v1/strategies", nil)
	handler.List(c)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected list after purge status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var templates []templateView
	if err := json.Unmarshal(recorder.Body.Bytes(), &templates); err != nil {
		t.Fatalf("decode list after purge: %v", err)
	}
	for _, row := range templates {
		if row.StrategyID == "cyclesig-btc-spot" {
			t.Fatalf("expected purged builtin template not to be reseeded, got %+v", row)
		}
	}
}

func TestPermanentDeleteTemplatePurgesTrashedInstances(t *testing.T) {
	db := newSystemStatusTestDB(t)
	handler := NewStrategyHandler(db)

	template := store.StrategyTemplate{
		StrategyID: "purge-with-trashed-instance",
		Name:       "Purge With Trashed Instance",
		Version:    "v1",
		IsSpot:     true,
		Manifest:   []byte(`{}`),
	}
	if err := db.Create(&template).Error; err != nil {
		t.Fatalf("seed template: %v", err)
	}
	user := store.User{
		Email:        "purge-template@example.com",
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
		Name:       "Trashed child",
		Symbol:     "BTCUSDT",
		Status:     store.InstanceStatusStopped,
	}
	if err := db.Create(&instance).Error; err != nil {
		t.Fatalf("seed instance: %v", err)
	}
	if err := db.Create(&store.PortfolioState{InstanceID: instance.ID}).Error; err != nil {
		t.Fatalf("seed portfolio: %v", err)
	}
	if err := db.Delete(&instance).Error; err != nil {
		t.Fatalf("trash instance: %v", err)
	}

	recorder := performStrategyHandlerRequest(http.MethodDelete, "/api/v1/strategies/1", "id", template.ID, handler.Delete)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected soft delete status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}
	recorder = performStrategyHandlerRequest(http.MethodDelete, "/api/v1/trash/strategies/1", "id", template.ID, handler.PermanentDelete)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected permanent delete status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var instanceCount int64
	if err := db.Unscoped().Model(&store.StrategyInstance{}).Where("id = ?", instance.ID).Count(&instanceCount).Error; err != nil {
		t.Fatalf("count purged instance: %v", err)
	}
	if instanceCount != 0 {
		t.Fatalf("expected trashed instance to be purged with template, got %d", instanceCount)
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
