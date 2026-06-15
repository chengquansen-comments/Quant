package epoch

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"math/rand"
	"strings"
	"sync"
	"time"

	"quantsaas/internal/quant"
	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/ga"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/saas/strategyregistry"

	"go.uber.org/zap"
	"gorm.io/gorm"
)

const (
	SpawnModeInherit    = "inherit"
	SpawnModeRandomOnce = "random_once"
	SpawnModeManual     = "manual"

	staleEvolutionTaskMessage   = "marked failed because SaaS was restarted before the evolution goroutine finished"
	stoppedEvolutionTaskMessage = "stopped by user request"
)

type Service struct {
	db                *store.DB
	engines           map[string]*ga.EvolutionEngine
	defaultStrategyID string
	logger            *zap.Logger

	mu                 sync.Mutex
	currentTask        *uint
	currentCancel      context.CancelFunc
	currentStopMessage string
}

type CreateTaskRequest struct {
	StrategyID             string            `json:"strategy_id,omitempty"`
	PopSize                int               `json:"pop_size"`
	MaxGenerations         int               `json:"max_generations"`
	OptimizationMode       string            `json:"optimization_mode,omitempty"`
	ScreeningPopSize       int               `json:"screening_pop_size,omitempty"`
	ScreeningGenerations   int               `json:"screening_generations,omitempty"`
	ScreeningTopN          int               `json:"screening_top_n,omitempty"`
	WalkForwardEnabled     bool              `json:"walk_forward_enabled,omitempty"`
	WalkForwardFolds       int               `json:"walk_forward_folds,omitempty"`
	WalkForwardTrainDays   int               `json:"walk_forward_train_days,omitempty"`
	WalkForwardForwardDays int               `json:"walk_forward_forward_days,omitempty"`
	WalkForwardPopSize     int               `json:"walk_forward_pop_size,omitempty"`
	WalkForwardGenerations int               `json:"walk_forward_generations,omitempty"`
	SpawnMode              string            `json:"spawn_mode"`
	SpawnPoint             *quant.SpawnPoint `json:"spawn_point,omitempty"`
	TestMode               bool              `json:"test_mode,omitempty"`
}

func NewService(db *store.DB, engine *ga.EvolutionEngine, logger *zap.Logger) *Service {
	if logger == nil {
		logger = zap.NewNop()
	}
	service := &Service{
		db:                db,
		engines:           make(map[string]*ga.EvolutionEngine),
		defaultStrategyID: strategyregistry.DefaultStrategyID,
		logger:            logger,
	}
	if engine != nil {
		service.engines[strategyregistry.DefaultStrategyID] = engine
	}
	return service
}

func (s *Service) RegisterEngine(strategyID string, engine *ga.EvolutionEngine) {
	if s == nil || engine == nil {
		return
	}
	if s.engines == nil {
		s.engines = make(map[string]*ga.EvolutionEngine)
	}
	strategyID = strings.TrimSpace(strategyID)
	if strategyID == "" {
		return
	}
	s.engines[strategyID] = engine
}

func (s *Service) RestoreRunning(ctx context.Context) error {
	if s == nil || s.db == nil {
		return errors.New("epoch service is not initialized")
	}

	s.mu.Lock()
	defer s.mu.Unlock()

	if s.currentTask != nil {
		return nil
	}

	finishedAt := time.Now().UTC()
	result := s.db.WithContext(ctx).
		Model(&store.EvolutionTask{}).
		Where("status = ?", store.EvolutionTaskStatusRunning).
		Updates(map[string]any{
			"status":        store.EvolutionTaskStatusFailed,
			"finished_at":   &finishedAt,
			"error_message": staleEvolutionTaskMessage,
		})
	if result.Error != nil {
		return fmt.Errorf("restore running evolution tasks: %w", result.Error)
	}
	if result.RowsAffected > 0 {
		s.logger.Warn("marked stale running evolution tasks failed", zap.Int64("count", result.RowsAffected))
	}
	return nil
}

func (s *Service) StopTask(ctx context.Context, taskID uint) error {
	if s == nil || s.db == nil {
		return errors.New("epoch service is not initialized")
	}
	if taskID == 0 {
		return errors.New("invalid evolution task id")
	}

	var cancel context.CancelFunc
	s.mu.Lock()
	if s.currentTask != nil && *s.currentTask == taskID {
		s.currentStopMessage = stoppedEvolutionTaskMessage
		cancel = s.currentCancel
	}
	s.mu.Unlock()

	if cancel != nil {
		cancel()
		return nil
	}

	finishedAt := time.Now().UTC()
	result := s.db.WithContext(ctx).
		Model(&store.EvolutionTask{}).
		Where("id = ? AND status = ?", taskID, store.EvolutionTaskStatusRunning).
		Updates(map[string]any{
			"status":        store.EvolutionTaskStatusFailed,
			"finished_at":   &finishedAt,
			"error_message": stoppedEvolutionTaskMessage,
		})
	if result.Error != nil {
		return fmt.Errorf("stop evolution task: %w", result.Error)
	}
	if result.RowsAffected == 0 {
		return errors.New("evolution task is not running")
	}
	return nil
}

func (s *Service) CreateAndRunTask(ctx context.Context, req CreateTaskRequest) (*store.EvolutionTask, error) {
	if s == nil || s.db == nil {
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
	if _, err := s.engineFor(req.StrategyID); err != nil {
		return nil, err
	}
	spawnPoint, err := s.resolveSpawnPoint(ctx, req)
	if err != nil {
		return nil, err
	}

	configPayload, err := taskConfigPayload(req, spawnPoint, nil)
	if err != nil {
		return nil, fmt.Errorf("marshal evolution task config: %w", err)
	}

	now := time.Now().UTC()
	task := &store.EvolutionTask{
		StrategyID: req.StrategyID,
		Status:     store.EvolutionTaskStatusRunning,
		Progress:   0,
		Config:     configPayload,
		StartedAt:  &now,
	}
	if err := s.db.WithContext(ctx).Create(task).Error; err != nil {
		return nil, fmt.Errorf("create evolution task: %w", err)
	}

	runCtx, cancel := context.WithCancel(context.Background())
	s.currentTask = &task.ID
	s.currentCancel = cancel
	s.currentStopMessage = ""
	go s.runEpoch(runCtx, task.ID, req, spawnPoint)

	return task, nil
}

func (s *Service) runEpoch(ctx context.Context, taskID uint, req CreateTaskRequest, spawnPoint quant.SpawnPoint) {
	defer func() {
		s.mu.Lock()
		defer s.mu.Unlock()
		if s.currentTask != nil && *s.currentTask == taskID {
			s.currentTask = nil
			s.currentCancel = nil
			s.currentStopMessage = ""
		}
	}()

	engine, err := s.engineFor(req.StrategyID)
	if err != nil {
		s.logger.Error("resolve evolution engine", zap.Uint("task_id", taskID), zap.String("strategy_id", req.StrategyID), zap.Error(err))
		finishedAt := time.Now().UTC()
		_ = s.db.Model(&store.EvolutionTask{}).Where("id = ?", taskID).Updates(map[string]any{
			"status":        store.EvolutionTaskStatusFailed,
			"finished_at":   &finishedAt,
			"error_message": err.Error(),
		}).Error
		return
	}

	result, err := engine.RunEpoch(ctx, ga.EpochConfig{
		PopSize:                req.PopSize,
		MaxGenerations:         req.MaxGenerations,
		OptimizationMode:       req.OptimizationMode,
		ScreeningPopSize:       req.ScreeningPopSize,
		ScreeningGenerations:   req.ScreeningGenerations,
		ScreeningTopN:          req.ScreeningTopN,
		WalkForwardEnabled:     req.WalkForwardEnabled,
		WalkForwardFolds:       req.WalkForwardFolds,
		WalkForwardTrainDays:   req.WalkForwardTrainDays,
		WalkForwardForwardDays: req.WalkForwardForwardDays,
		WalkForwardPopSize:     req.WalkForwardPopSize,
		WalkForwardGenerations: req.WalkForwardGenerations,
		SpawnPointOverride:     &spawnPoint,
		OnProgress: func(update ga.ProgressUpdate) {
			progress := 0.0
			if req.MaxGenerations > 0 {
				progress = float64(update.Generation+1) / float64(req.MaxGenerations)
			}
			if progress > 0.99 {
				progress = 0.99
			}
			diagnostics := update.Diagnostics
			configPayload, _ := taskConfigPayload(req, spawnPoint, &diagnostics)
			updates := map[string]any{
				"progress": progress,
			}
			if len(configPayload) > 0 {
				updates["config"] = configPayload
			}
			_ = s.db.Model(&store.EvolutionTask{}).Where("id = ?", taskID).Updates(updates).Error
		},
	})
	if err != nil {
		s.logger.Error("run evolution epoch", zap.Uint("task_id", taskID), zap.Error(err))
		finishedAt := time.Now().UTC()
		errorMessage := s.taskFailureMessage(taskID, err)
		_ = s.db.Model(&store.EvolutionTask{}).Where("id = ?", taskID).Updates(map[string]any{
			"status":        store.EvolutionTaskStatusFailed,
			"finished_at":   &finishedAt,
			"error_message": errorMessage,
		}).Error
		return
	}

	finishedAt := time.Now().UTC()
	diagnostics := result.Diagnostics
	configPayload, _ := taskConfigPayload(req, spawnPoint, &diagnostics)
	_ = s.db.Model(&store.EvolutionTask{}).Where("id = ?", taskID).Updates(map[string]any{
		"status":         store.EvolutionTaskStatusSucceeded,
		"progress":       1.0,
		"result_gene_id": result.ChallengerID,
		"finished_at":    &finishedAt,
		"error_message":  "",
		"config":         configPayload,
	}).Error
}

func (s *Service) taskFailureMessage(taskID uint, err error) string {
	if !errors.Is(err, context.Canceled) {
		return err.Error()
	}

	s.mu.Lock()
	defer s.mu.Unlock()
	if s.currentTask != nil && *s.currentTask == taskID && s.currentStopMessage != "" {
		return s.currentStopMessage
	}
	return err.Error()
}

func (s *Service) resolveSpawnPoint(ctx context.Context, req CreateTaskRequest) (quant.SpawnPoint, error) {
	switch req.SpawnMode {
	case SpawnModeRandomOnce:
		return randomSpawnPoint(req.StrategyID, rand.New(rand.NewSource(time.Now().UnixNano()))), nil
	case SpawnModeManual:
		if req.SpawnPoint == nil {
			return quant.SpawnPoint{}, errors.New("spawn_point is required when spawn_mode=manual")
		}
		return *req.SpawnPoint, nil
	case SpawnModeInherit, "":
		var champion store.GeneRecord
		err := s.db.WithContext(ctx).
			Where("strategy_id = ? AND role = ?", req.StrategyID, store.GeneRoleChampion).
			Order("activated_at DESC, id DESC").
			First(&champion).Error
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return defaultSpawnPoint(req.StrategyID), nil
		}
		if err != nil {
			return quant.SpawnPoint{}, fmt.Errorf("load champion spawn point: %w", err)
		}
		spawn, decodeErr := decodeSpawnPoint(req.StrategyID, champion.ParamPack)
		if decodeErr != nil {
			return defaultSpawnPoint(req.StrategyID), nil
		}
		return spawn, nil
	default:
		return quant.SpawnPoint{}, fmt.Errorf("invalid spawn_mode %q", req.SpawnMode)
	}
}

func normalizeRequest(req CreateTaskRequest) CreateTaskRequest {
	req.StrategyID = strings.TrimSpace(req.StrategyID)
	if req.StrategyID == "" {
		req.StrategyID = strategyregistry.DefaultStrategyID
	}
	if req.SpawnMode == "" {
		req.SpawnMode = SpawnModeInherit
	}
	req.OptimizationMode = strings.TrimSpace(req.OptimizationMode)
	if req.OptimizationMode == "" {
		req.OptimizationMode = ga.OptimizationModeQuick
	}
	if req.OptimizationMode != ga.OptimizationModeQuick && req.OptimizationMode != ga.OptimizationModeFull {
		req.OptimizationMode = ga.OptimizationModeQuick
	}
	if req.TestMode {
		req.PopSize = 10
		req.MaxGenerations = 3
		req.ScreeningPopSize = 10
		req.ScreeningGenerations = 2
		req.ScreeningTopN = 5
		if req.WalkForwardEnabled {
			req.WalkForwardFolds = 1
			req.WalkForwardTrainDays = 365
			req.WalkForwardForwardDays = 90
			req.WalkForwardPopSize = 10
			req.WalkForwardGenerations = 1
		}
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
	if req.ScreeningPopSize <= 0 {
		req.ScreeningPopSize = minInt(req.PopSize, 100)
	}
	if req.ScreeningPopSize < 10 {
		req.ScreeningPopSize = 10
	}
	if req.ScreeningPopSize > req.PopSize {
		req.ScreeningPopSize = req.PopSize
	}
	if req.ScreeningGenerations <= 0 {
		req.ScreeningGenerations = minInt(req.MaxGenerations, 8)
	}
	if req.ScreeningGenerations > req.MaxGenerations {
		req.ScreeningGenerations = req.MaxGenerations
	}
	if req.ScreeningTopN <= 0 {
		req.ScreeningTopN = minInt(req.ScreeningPopSize, 20)
	}
	if req.ScreeningTopN > req.ScreeningPopSize {
		req.ScreeningTopN = req.ScreeningPopSize
	}
	if req.WalkForwardEnabled {
		if req.WalkForwardFolds <= 0 {
			req.WalkForwardFolds = 3
		}
		if req.WalkForwardFolds > 8 {
			req.WalkForwardFolds = 8
		}
		if req.WalkForwardTrainDays <= 0 {
			req.WalkForwardTrainDays = 1825
		}
		if req.WalkForwardTrainDays < 183 {
			req.WalkForwardTrainDays = 183
		}
		if req.WalkForwardForwardDays <= 0 {
			req.WalkForwardForwardDays = 183
		}
		if req.WalkForwardForwardDays < 30 {
			req.WalkForwardForwardDays = 30
		}
		if req.WalkForwardPopSize <= 0 {
			req.WalkForwardPopSize = minInt(req.PopSize, 80)
		}
		if req.WalkForwardPopSize < 10 {
			req.WalkForwardPopSize = 10
		}
		if req.WalkForwardPopSize > req.PopSize {
			req.WalkForwardPopSize = req.PopSize
		}
		if req.WalkForwardGenerations <= 0 {
			req.WalkForwardGenerations = minInt(req.MaxGenerations, 5)
		}
		if req.WalkForwardGenerations < 1 {
			req.WalkForwardGenerations = 1
		}
		if req.WalkForwardGenerations > req.MaxGenerations {
			req.WalkForwardGenerations = req.MaxGenerations
		}
	}
	return req
}

func taskConfigPayload(req CreateTaskRequest, spawnPoint quant.SpawnPoint, diagnostics *ga.EpochDiagnostics) ([]byte, error) {
	payload := struct {
		StrategyID             string               `json:"strategy_id"`
		PopSize                int                  `json:"pop_size"`
		MaxGenerations         int                  `json:"max_generations"`
		OptimizationMode       string               `json:"optimization_mode"`
		ScreeningPopSize       int                  `json:"screening_pop_size,omitempty"`
		ScreeningGenerations   int                  `json:"screening_generations,omitempty"`
		ScreeningTopN          int                  `json:"screening_top_n,omitempty"`
		WalkForwardEnabled     bool                 `json:"walk_forward_enabled,omitempty"`
		WalkForwardFolds       int                  `json:"walk_forward_folds,omitempty"`
		WalkForwardTrainDays   int                  `json:"walk_forward_train_days,omitempty"`
		WalkForwardForwardDays int                  `json:"walk_forward_forward_days,omitempty"`
		WalkForwardPopSize     int                  `json:"walk_forward_pop_size,omitempty"`
		WalkForwardGenerations int                  `json:"walk_forward_generations,omitempty"`
		SpawnMode              string               `json:"spawn_mode"`
		SpawnPoint             quant.SpawnPoint     `json:"spawn_point"`
		TestMode               bool                 `json:"test_mode,omitempty"`
		Diagnostics            *ga.EpochDiagnostics `json:"diagnostics,omitempty"`
	}{
		StrategyID:             req.StrategyID,
		PopSize:                req.PopSize,
		MaxGenerations:         req.MaxGenerations,
		OptimizationMode:       req.OptimizationMode,
		ScreeningPopSize:       req.ScreeningPopSize,
		ScreeningGenerations:   req.ScreeningGenerations,
		ScreeningTopN:          req.ScreeningTopN,
		WalkForwardEnabled:     req.WalkForwardEnabled,
		WalkForwardFolds:       req.WalkForwardFolds,
		WalkForwardTrainDays:   req.WalkForwardTrainDays,
		WalkForwardForwardDays: req.WalkForwardForwardDays,
		WalkForwardPopSize:     req.WalkForwardPopSize,
		WalkForwardGenerations: req.WalkForwardGenerations,
		SpawnMode:              req.SpawnMode,
		SpawnPoint:             spawnPoint,
		TestMode:               req.TestMode,
		Diagnostics:            diagnostics,
	}
	return json.Marshal(payload)
}

func (s *Service) engineFor(strategyID string) (*ga.EvolutionEngine, error) {
	strategyID = strings.TrimSpace(strategyID)
	if strategyID == "" {
		strategyID = s.defaultStrategyID
	}
	engine := s.engines[strategyID]
	if engine == nil {
		return nil, fmt.Errorf("unsupported strategy %q", strategyID)
	}
	return engine, nil
}

func defaultSpawnPoint(strategyID string) quant.SpawnPoint {
	spawn, err := strategyregistry.DefaultSpawnPoint(strategyID)
	if err != nil {
		fallback, fallbackErr := strategyregistry.DefaultSpawnPoint(strategyregistry.DefaultStrategyID)
		if fallbackErr != nil {
			return quant.SpawnPoint{}
		}
		return fallback
	}
	return spawn
}

func decodeSpawnPoint(strategyID string, raw []byte) (quant.SpawnPoint, error) {
	params, err := strategyregistry.DecodeParams(strategyID, raw)
	if err != nil {
		return quant.SpawnPoint{}, err
	}
	return strategyregistry.SpawnPointFromParams(strategyID, params)
}

func randomSpawnPoint(strategyID string, rng *rand.Rand) quant.SpawnPoint {
	base := defaultSpawnPoint(strategyID)
	return quant.SpawnPoint{
		Policy: quant.CapitalPolicy{
			InitialCapitalUSDT: 500 + rng.Float64()*4500,
			MonthlyInjectUSDT:  100 + rng.Float64()*900,
			ForceDeployPct:     0.10 + rng.Float64()*0.50,
			ColdSealedBTC:      0,
		},
		Risk: quant.RiskBounds{
			TakerFeeRate:       base.Risk.TakerFeeRate,
			GlobalStopDrawdown: base.Risk.GlobalStopDrawdown,
			MinOrderUSDT:       quant.DefaultMinOrderUSDT,
		},
	}
}

func CanMutateEvolution(appRole saasconfig.AppRole) bool {
	return appRole == saasconfig.AppRoleDev || appRole == saasconfig.AppRoleLab
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}
