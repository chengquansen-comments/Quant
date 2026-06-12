package epoch

import (
	"context"
	"fmt"
	"testing"

	"quantsaas/internal/saas/store"

	"go.uber.org/zap"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
)

func TestRestoreRunningMarksStaleTasksFailed(t *testing.T) {
	db := newEpochTestDB(t)
	running := store.EvolutionTask{
		StrategyID: "trendvol-btc-spot",
		Status:     store.EvolutionTaskStatusRunning,
		Progress:   0.4,
	}
	done := store.EvolutionTask{
		StrategyID: "donchian-vol-btc-spot",
		Status:     store.EvolutionTaskStatusSucceeded,
		Progress:   1,
	}
	if err := db.Create(&running).Error; err != nil {
		t.Fatalf("seed running task: %v", err)
	}
	if err := db.Create(&done).Error; err != nil {
		t.Fatalf("seed completed task: %v", err)
	}

	service := NewService(db, nil, zap.NewNop())
	if err := service.RestoreRunning(context.Background()); err != nil {
		t.Fatalf("restore running tasks: %v", err)
	}

	var restored store.EvolutionTask
	if err := db.First(&restored, running.ID).Error; err != nil {
		t.Fatalf("load restored task: %v", err)
	}
	if restored.Status != store.EvolutionTaskStatusFailed {
		t.Fatalf("expected stale task to be failed, got %q", restored.Status)
	}
	if restored.FinishedAt == nil {
		t.Fatalf("expected stale task to have finished_at")
	}
	if restored.ErrorMessage != staleEvolutionTaskMessage {
		t.Fatalf("unexpected stale task message %q", restored.ErrorMessage)
	}

	var untouched store.EvolutionTask
	if err := db.First(&untouched, done.ID).Error; err != nil {
		t.Fatalf("load completed task: %v", err)
	}
	if untouched.Status != store.EvolutionTaskStatusSucceeded {
		t.Fatalf("expected completed task to remain succeeded, got %q", untouched.Status)
	}
}

func TestStopTaskCancelsActiveTask(t *testing.T) {
	db := newEpochTestDB(t)
	task := store.EvolutionTask{
		StrategyID: "trendvol-btc-spot",
		Status:     store.EvolutionTaskStatusRunning,
	}
	if err := db.Create(&task).Error; err != nil {
		t.Fatalf("seed running task: %v", err)
	}

	runCtx, cancel := context.WithCancel(context.Background())
	service := NewService(db, nil, zap.NewNop())
	service.currentTask = &task.ID
	service.currentCancel = cancel

	if err := service.StopTask(context.Background(), task.ID); err != nil {
		t.Fatalf("stop active task: %v", err)
	}

	select {
	case <-runCtx.Done():
	default:
		t.Fatalf("expected active task context to be canceled")
	}
	if service.currentStopMessage != stoppedEvolutionTaskMessage {
		t.Fatalf("expected stop message %q, got %q", stoppedEvolutionTaskMessage, service.currentStopMessage)
	}
}

func TestStopTaskMarksStaleRunningTaskFailed(t *testing.T) {
	db := newEpochTestDB(t)
	task := store.EvolutionTask{
		StrategyID: "trendvol-btc-spot",
		Status:     store.EvolutionTaskStatusRunning,
	}
	if err := db.Create(&task).Error; err != nil {
		t.Fatalf("seed running task: %v", err)
	}

	service := NewService(db, nil, zap.NewNop())
	if err := service.StopTask(context.Background(), task.ID); err != nil {
		t.Fatalf("stop stale task: %v", err)
	}

	var stopped store.EvolutionTask
	if err := db.First(&stopped, task.ID).Error; err != nil {
		t.Fatalf("load stopped task: %v", err)
	}
	if stopped.Status != store.EvolutionTaskStatusFailed {
		t.Fatalf("expected stopped task to be failed, got %q", stopped.Status)
	}
	if stopped.FinishedAt == nil {
		t.Fatalf("expected stopped task to have finished_at")
	}
	if stopped.ErrorMessage != stoppedEvolutionTaskMessage {
		t.Fatalf("unexpected stopped task message %q", stopped.ErrorMessage)
	}
}

func newEpochTestDB(t *testing.T) *store.DB {
	t.Helper()

	dsn := fmt.Sprintf("file:%s?mode=memory&cache=shared", t.Name())
	gormDB, err := gorm.Open(sqlite.Dialector{DriverName: "sqlite", DSN: dsn}, &gorm.Config{})
	if err != nil {
		t.Fatalf("open sqlite db: %v", err)
	}
	if err := gormDB.AutoMigrate(&store.EvolutionTask{}); err != nil {
		t.Fatalf("auto migrate sqlite db: %v", err)
	}
	return &store.DB{DB: gormDB}
}
