package epoch

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"math/rand"
	"sync"
	"time"

	"quantsaas/internal/quant"
	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/ga"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/sigbalance"

	"go.uber.org/zap"
	"gorm.io/gorm"
)

const (
	SpawnModeInherit    = "inherit"
	SpawnModeRandomOnce = "random_once"
	SpawnModeManual     = "manual"
)

type Service struct {
	db     *store.DB
	engine *ga.EvolutionEngine
	logger *zap.Logger

	mu          sync.Mutex
	currentTask *uint
}

type CreateTaskRequest struct {
	PopSize        int               `json:"pop_size"`
	MaxGenerations int               `json:"max_generations"`
	SpawnMode      string            `json:"spawn_mode"`
	SpawnPoint     *quant.SpawnPoint `json:"spawn_point,omitempty"`
	TestMode       bool              `json:"test_mode,omitempty"`
}

func NewService(db *store.DB, engine *ga.EvolutionEngine, logger *zap.Logger) *Service {
	if logger == nil {
		logger = zap.NewNop()
	}
	return &Service{
		db:     db,
		engine: engine,
		logger: logger,
	}
}

func (s *Service) CreateAndRunTask(ctx context.Context, req CreateTaskRequest) (*store.EvolutionTask, error) {
	if s == nil || s.db == nil || s.engine == nil {
		return nil, errors.New("epoch service is not initialized")
	}

	s.mu.Lock()
	defer s.mu.Unlock()

	if s.currentTask != nil {
		return nil, errors.New("another evolution task is already running")
	}

	var runningCount int64
	if err := s.db.WithContext(ctx).
		Model(&store.EvolutionTask{}).
		Where("status = ?", store.EvolutionTaskStatusRunning).
		Count(&runningCount).Error; err != nil {
		return nil, fmt.Errorf("check running evolution task: %w", err)
	}
	if runningCount > 0 {
		return nil, errors.New("another evolution task is already running")
	}

	req = normalizeRequest(req)
	spawnPoint, err := s.resolveSpawnPoint(ctx, req)
	if err != nil {
		return nil, err
	}

	configPayload, err := json.Marshal(struct {
		PopSize        int              `json:"pop_size"`
		MaxGenerations int              `json:"max_generations"`
		SpawnMode      string           `json:"spawn_mode"`
		SpawnPoint     quant.SpawnPoint `json:"spawn_point"`
		TestMode       bool             `json:"test_mode,omitempty"`
	}{
		PopSize:        req.PopSize,
		MaxGenerations: req.MaxGenerations,
		SpawnMode:      req.SpawnMode,
		SpawnPoint:     spawnPoint,
		TestMode:       req.TestMode,
	})
	if err != nil {
		return nil, fmt.Errorf("marshal evolution task config: %w", err)
	}

	now := time.Now().UTC()
	task := &store.EvolutionTask{
		StrategyID: sigbalance.StrategyID,
		Status:     store.EvolutionTaskStatusRunning,
		Progress:   0,
		Config:     configPayload,
		StartedAt:  &now,
	}
	if err := s.db.WithContext(ctx).Create(task).Error; err != nil {
		return nil, fmt.Errorf("create evolution task: %w", err)
	}

	s.currentTask = &task.ID
	go s.runEpoch(context.Background(), task.ID, req, spawnPoint)

	return task, nil
}

func (s *Service) runEpoch(ctx context.Context, taskID uint, req CreateTaskRequest, spawnPoint quant.SpawnPoint) {
	defer func() {
		s.mu.Lock()
		defer s.mu.Unlock()
		if s.currentTask != nil && *s.currentTask == taskID {
			s.currentTask = nil
		}
	}()

	result, err := s.engine.RunEpoch(ctx, ga.EpochConfig{
		PopSize:            req.PopSize,
		MaxGenerations:     req.MaxGenerations,
		SpawnPointOverride: &spawnPoint,
		OnProgress: func(update ga.ProgressUpdate) {
			progress := 0.0
			if req.MaxGenerations > 0 {
				progress = float64(update.Generation+1) / float64(req.MaxGenerations)
			}
			if progress > 0.99 {
				progress = 0.99
			}
			_ = s.db.Model(&store.EvolutionTask{}).Where("id = ?", taskID).Updates(map[string]any{
				"progress": progress,
			}).Error
		},
	})
	if err != nil {
		s.logger.Error("run evolution epoch", zap.Uint("task_id", taskID), zap.Error(err))
		finishedAt := time.Now().UTC()
		_ = s.db.Model(&store.EvolutionTask{}).Where("id = ?", taskID).Updates(map[string]any{
			"status":        store.EvolutionTaskStatusFailed,
			"finished_at":   &finishedAt,
			"error_message": err.Error(),
		}).Error
		return
	}

	finishedAt := time.Now().UTC()
	_ = s.db.Model(&store.EvolutionTask{}).Where("id = ?", taskID).Updates(map[string]any{
		"status":         store.EvolutionTaskStatusSucceeded,
		"progress":       1.0,
		"result_gene_id": result.ChallengerID,
		"finished_at":    &finishedAt,
		"error_message":  "",
	}).Error
}

func (s *Service) resolveSpawnPoint(ctx context.Context, req CreateTaskRequest) (quant.SpawnPoint, error) {
	switch req.SpawnMode {
	case SpawnModeRandomOnce:
		return randomSpawnPoint(rand.New(rand.NewSource(time.Now().UnixNano()))), nil
	case SpawnModeManual:
		if req.SpawnPoint == nil {
			return quant.SpawnPoint{}, errors.New("spawn_point is required when spawn_mode=manual")
		}
		return *req.SpawnPoint, nil
	case SpawnModeInherit, "":
		var champion store.GeneRecord
		err := s.db.WithContext(ctx).
			Where("strategy_id = ? AND role = ?", sigbalance.StrategyID, store.GeneRoleChampion).
			Order("activated_at DESC, id DESC").
			First(&champion).Error
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return sigbalance.DefaultSpawnPoint, nil
		}
		if err != nil {
			return quant.SpawnPoint{}, fmt.Errorf("load champion spawn point: %w", err)
		}
		params, decodeErr := sigbalance.DecodeParams(champion.ParamPack)
		if decodeErr != nil {
			return sigbalance.DefaultSpawnPoint, nil
		}
		return params.SpawnPoint, nil
	default:
		return quant.SpawnPoint{}, fmt.Errorf("invalid spawn_mode %q", req.SpawnMode)
	}
}

func normalizeRequest(req CreateTaskRequest) CreateTaskRequest {
	if req.SpawnMode == "" {
		req.SpawnMode = SpawnModeInherit
	}
	if req.TestMode {
		req.PopSize = 10
		req.MaxGenerations = 3
	}
	if req.PopSize <= 0 {
		req.PopSize = 300
	}
	if req.PopSize < 10 {
		req.PopSize = 10
	}
	if req.PopSize > 500 {
		req.PopSize = 500
	}
	if req.MaxGenerations <= 0 {
		req.MaxGenerations = 25
	}
	if req.MaxGenerations < 5 && !req.TestMode {
		req.MaxGenerations = 5
	}
	if req.MaxGenerations > 50 {
		req.MaxGenerations = 50
	}
	return req
}

func randomSpawnPoint(rng *rand.Rand) quant.SpawnPoint {
	return quant.SpawnPoint{
		Policy: quant.CapitalPolicy{
			InitialCapitalUSDT: 500 + rng.Float64()*4500,
			MonthlyInjectUSDT:  100 + rng.Float64()*900,
			ForceDeployPct:     0.10 + rng.Float64()*0.50,
			ColdSealedBTC:      0,
		},
		Risk: quant.RiskBounds{
			TakerFeeRate:       sigbalance.DefaultSpawnPoint.Risk.TakerFeeRate,
			GlobalStopDrawdown: sigbalance.DefaultSpawnPoint.Risk.GlobalStopDrawdown,
			MinOrderUSDT:       quant.DefaultMinOrderUSDT,
		},
	}
}

func CanMutateEvolution(appRole saasconfig.AppRole) bool {
	return appRole == saasconfig.AppRoleDev || appRole == saasconfig.AppRoleLab
}
