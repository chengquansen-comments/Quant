package api

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
)

func TestPromoteTaskAllowsRetiredGenome(t *testing.T) {
	db := newEvolutionHandlerTestDB(t)
	now := time.Now().UTC()
	strategyID := "cyclepivot-ma-btc-spot"

	currentChampion := store.GeneRecord{
		StrategyID:    strategyID,
		Role:          store.GeneRoleChampion,
		ParamPack:     []byte(`{}`),
		WindowScores:  []byte(`[]`),
		OverfitReport: []byte(`{"status":"pass","summary":"current champion","can_promote":true}`),
		ActivatedAt:   &now,
	}
	if err := db.Create(&currentChampion).Error; err != nil {
		t.Fatalf("create current champion: %v", err)
	}

	retiredChampion := store.GeneRecord{
		StrategyID:    strategyID,
		Role:          store.GeneRoleRetired,
		ParamPack:     []byte(`{}`),
		WindowScores:  []byte(`[]`),
		OverfitReport: []byte(`{"status":"pass","summary":"retired champion","can_promote":true}`),
	}
	if err := db.Create(&retiredChampion).Error; err != nil {
		t.Fatalf("create retired champion: %v", err)
	}

	task := store.EvolutionTask{
		StrategyID:   strategyID,
		Status:       store.EvolutionTaskStatusSucceeded,
		Config:       []byte(`{}`),
		ResultGeneID: &retiredChampion.ID,
	}
	if err := db.Create(&task).Error; err != nil {
		t.Fatalf("create promote task: %v", err)
	}

	handler := NewEvolutionHandler(db, nil, nil, saasconfig.AppRoleDev)
	router := gin.New()
	router.POST("/tasks/:taskID/promote", handler.PromoteTask)

	recorder := httptest.NewRecorder()
	request := httptest.NewRequest(http.MethodPost, fmt.Sprintf("/tasks/%d/promote", task.ID), nil)
	router.ServeHTTP(recorder, request)
	if recorder.Code != http.StatusOK {
		t.Fatalf("expected promote status 200, got %d body=%s", recorder.Code, recorder.Body.String())
	}

	var reloadedCurrent store.GeneRecord
	if err := db.First(&reloadedCurrent, currentChampion.ID).Error; err != nil {
		t.Fatalf("reload old champion: %v", err)
	}
	if reloadedCurrent.Role != store.GeneRoleRetired {
		t.Fatalf("expected old champion retired, got %q", reloadedCurrent.Role)
	}
	if reloadedCurrent.ActivatedAt != nil {
		t.Fatalf("expected old champion activation cleared, got %v", reloadedCurrent.ActivatedAt)
	}

	var reloadedRetired store.GeneRecord
	if err := db.First(&reloadedRetired, retiredChampion.ID).Error; err != nil {
		t.Fatalf("reload promoted retired champion: %v", err)
	}
	if reloadedRetired.Role != store.GeneRoleChampion {
		t.Fatalf("expected retired genome promoted to champion, got %q", reloadedRetired.Role)
	}
	if reloadedRetired.ActivatedAt == nil {
		t.Fatal("expected promoted genome activation time")
	}
}

func newEvolutionHandlerTestDB(t *testing.T) *store.DB {
	t.Helper()
	gin.SetMode(gin.TestMode)

	dsn := fmt.Sprintf("file:%s?mode=memory&cache=shared", strings.ReplaceAll(t.Name(), "/", "_"))
	gormDB, err := gorm.Open(sqlite.Dialector{DriverName: "sqlite", DSN: dsn}, &gorm.Config{})
	if err != nil {
		t.Fatalf("open sqlite db: %v", err)
	}
	sqlDB, err := gormDB.DB()
	if err != nil {
		t.Fatalf("unwrap sqlite db: %v", err)
	}
	t.Cleanup(func() {
		_ = sqlDB.Close()
	})
	if err := gormDB.AutoMigrate(&store.GeneRecord{}, &store.EvolutionTask{}); err != nil {
		t.Fatalf("auto migrate test db: %v", err)
	}
	return &store.DB{DB: gormDB}
}
