package api

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"quantsaas/internal/quant"
	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/epoch"
	"quantsaas/internal/saas/ga"
	"quantsaas/internal/saas/pricecyclemllab"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/saas/strategyregistry"
	"quantsaas/internal/strategies/pricecycleml"

	"github.com/gin-gonic/gin"
	"github.com/redis/go-redis/v9"
	"gorm.io/gorm"
)

const championCacheTTL = time.Hour

type EvolutionHandler struct {
	db      *store.DB
	redis   *store.Redis
	service *epoch.Service
	appRole saasconfig.AppRole
}

type challengerView struct {
	ID            uint                   `json:"id"`
	StrategyID    string                 `json:"strategy_id"`
	Role          string                 `json:"role"`
	ParamPack     json.RawMessage        `json:"param_pack,omitempty"`
	ScoreTotal    float64                `json:"score_total"`
	MaxDrawdown   float64                `json:"max_drawdown"`
	WindowScores  []quant.CrucibleResult `json:"window_scores"`
	OverfitReport *ga.OverfitReport      `json:"overfit_report,omitempty"`
	CreatedAt     time.Time              `json:"created_at"`
	ActivatedAt   *time.Time             `json:"activated_at,omitempty"`
	PromoteTaskID *uint                  `json:"promote_task_id,omitempty"`
}

type evolutionTaskView struct {
	ID           uint            `json:"id"`
	StrategyID   string          `json:"strategy_id"`
	Status       string          `json:"status"`
	Progress     float64         `json:"progress"`
	Config       json.RawMessage `json:"config,omitempty"`
	ResultGeneID *uint           `json:"result_gene_id,omitempty"`
	CreatedAt    time.Time       `json:"created_at"`
	StartedAt    *time.Time      `json:"started_at,omitempty"`
	FinishedAt   *time.Time      `json:"finished_at,omitempty"`
	ErrorMessage string          `json:"error_message,omitempty"`
}

func NewEvolutionHandler(db *store.DB, redis *store.Redis, service *epoch.Service, appRole saasconfig.AppRole) *EvolutionHandler {
	return &EvolutionHandler{
		db:      db,
		redis:   redis,
		service: service,
		appRole: appRole,
	}
}

func (h *EvolutionHandler) CreateTask(c *gin.Context) {
	if !epoch.CanMutateEvolution(h.appRole) {
		c.JSON(http.StatusForbidden, gin.H{"error": "evolution task creation is only available in lab/dev mode"})
		return
	}

	var req epoch.CreateTaskRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}

	task, err := h.service.CreateAndRunTask(c.Request.Context(), req)
	if err != nil {
		c.JSON(http.StatusConflict, gin.H{"error": err.Error()})
		return
	}

	c.JSON(http.StatusAccepted, taskToView(task))
}

func (h *EvolutionHandler) StopTask(c *gin.Context) {
	if !epoch.CanMutateEvolution(h.appRole) {
		c.JSON(http.StatusForbidden, gin.H{"error": "evolution task stop is only available in lab/dev mode"})
		return
	}

	taskID, err := strconv.ParseUint(c.Param("taskID"), 10, 64)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid task id"})
		return
	}

	if err := h.service.StopTask(c.Request.Context(), uint(taskID)); err != nil {
		c.JSON(http.StatusConflict, gin.H{"error": err.Error()})
		return
	}

	c.JSON(http.StatusOK, gin.H{"status": "ok"})
}

func (h *EvolutionHandler) ListTasks(c *gin.Context) {
	strategyID := requestedStrategyID(c)
	currentTask, err := h.latestTask(c.Request.Context(), strategyID)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}

	var challengers []store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ? AND role = ?", strategyID, store.GeneRoleChallenger).
		Order("score_total DESC, id DESC").
		Find(&challengers).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load challenger records: %v", err)})
		return
	}

	items := make([]challengerView, 0, len(challengers))
	for _, row := range challengers {
		items = append(items, challengerToView(row))
	}

	c.JSON(http.StatusOK, gin.H{
		"current_task": taskToView(currentTask),
		"challengers":  items,
	})
}

func (h *EvolutionHandler) ListChallengers(c *gin.Context) {
	strategyID := requestedStrategyID(c)
	var challengers []store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ? AND role = ?", strategyID, store.GeneRoleChallenger).
		Order("score_total DESC, id DESC").
		Find(&challengers).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load challenger records: %v", err)})
		return
	}

	items := make([]challengerView, 0, len(challengers))
	for _, row := range challengers {
		items = append(items, challengerToView(row))
	}
	c.JSON(http.StatusOK, gin.H{"challengers": items})
}

func (h *EvolutionHandler) ListGenomes(c *gin.Context) {
	strategyID := requestedStrategyID(c)
	var genes []store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ?", strategyID).
		Order("created_at DESC, id DESC").
		Find(&genes).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load genome records: %v", err)})
		return
	}

	var tasks []store.EvolutionTask
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ? AND result_gene_id IS NOT NULL", strategyID).
		Find(&tasks).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load evolution tasks: %v", err)})
		return
	}

	taskByGene := make(map[uint]uint, len(tasks))
	for _, task := range tasks {
		if task.ResultGeneID != nil {
			taskByGene[*task.ResultGeneID] = task.ID
		}
	}

	items := make([]challengerView, 0, len(genes))
	for _, gene := range genes {
		view := challengerToView(gene)
		if taskID, ok := taskByGene[gene.ID]; ok {
			view.PromoteTaskID = &taskID
		}
		items = append(items, view)
	}

	c.JSON(http.StatusOK, gin.H{"genomes": items})
}

func (h *EvolutionHandler) PromoteTask(c *gin.Context) {
	if !epoch.CanMutateEvolution(h.appRole) {
		c.JSON(http.StatusForbidden, gin.H{"error": "promote is only available in lab/dev mode"})
		return
	}

	taskID, err := strconv.ParseUint(c.Param("taskID"), 10, 64)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid task id"})
		return
	}

	promotedStrategyID := ""
	err = h.db.WithContext(c.Request.Context()).Transaction(func(tx *gorm.DB) error {
		var task store.EvolutionTask
		if err := tx.First(&task, uint(taskID)).Error; err != nil {
			return err
		}
		promotedStrategyID = task.StrategyID
		if task.ResultGeneID == nil {
			return errors.New("task has no challenger result to promote")
		}

		var targetGene store.GeneRecord
		if err := tx.Where("id = ? AND strategy_id = ?", *task.ResultGeneID, task.StrategyID).First(&targetGene).Error; err != nil {
			return err
		}
		if targetGene.Role == store.GeneRoleChampion {
			return errors.New("target gene is already champion")
		}
		if targetGene.Role != store.GeneRoleChallenger && targetGene.Role != store.GeneRoleRetired {
			return errors.New("target gene is not promotable")
		}
		if report := decodeOverfitReport(targetGene.OverfitReport); report != nil && !report.CanPromote {
			return fmt.Errorf("overfit guard rejected this gene: %s", report.Summary)
		}
		if err := validatePriceCycleMLModelReplayPromoteGate(task.StrategyID); err != nil {
			return err
		}

		now := time.Now().UTC()
		if err := tx.Model(&store.GeneRecord{}).
			Where("strategy_id = ? AND role = ?", task.StrategyID, store.GeneRoleChampion).
			Updates(map[string]any{
				"role":         store.GeneRoleRetired,
				"activated_at": nil,
			}).Error; err != nil {
			return err
		}

		if err := tx.Model(&store.GeneRecord{}).
			Where("id = ?", targetGene.ID).
			Updates(map[string]any{
				"role":         store.GeneRoleChampion,
				"activated_at": &now,
			}).Error; err != nil {
			return err
		}

		return nil
	})
	if err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			c.JSON(http.StatusNotFound, gin.H{"error": "task or challenger not found"})
			return
		}
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	if h.redis != nil {
		_ = h.redis.Del(c.Request.Context(), championCacheKey(promotedStrategyID))
	}

	c.JSON(http.StatusOK, gin.H{"status": "ok"})
}

func validatePriceCycleMLModelReplayPromoteGate(strategyID string) error {
	if strategyID != pricecycleml.StrategyID {
		return nil
	}
	var report pricecyclemllab.ReplayReport
	path := filepath.Join(defaultPriceCycleMLModelLabOutputDir, "replay_report.json")
	if err := readJSONFile(path, &report); err != nil {
		return fmt.Errorf("model replay promote gate unavailable: run PriceCycleML Model Lab first (%s): %w", filepath.ToSlash(path), err)
	}
	review := report.PromoteReview
	if review == nil {
		review = pricecyclemllab.EvaluateModelReplayPromoteReview(report, pricecyclemllab.DefaultPromoteGateConfig())
	}
	if review.PromoteStatus != pricecyclemllab.PromoteStatusPromote {
		return fmt.Errorf("model replay promote gate rejected this challenger: %s (%s)", review.PromoteStatus, review.Reason)
	}
	return nil
}

func (h *EvolutionHandler) GetChampion(c *gin.Context) {
	strategyID := requestedStrategyID(c)

	cacheKey := championCacheKey(strategyID)
	if h.redis != nil {
		payload, err := h.redis.Get(c.Request.Context(), cacheKey)
		if err == nil && payload != "" {
			c.Data(http.StatusOK, "application/json", []byte(payload))
			return
		}
		if err != nil && !errors.Is(err, redis.Nil) {
			c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("read champion cache: %v", err)})
			return
		}
	}

	var gene store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ? AND role = ?", strategyID, store.GeneRoleChampion).
		Order("activated_at DESC, id DESC").
		First(&gene).Error; err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			c.JSON(http.StatusNotFound, gin.H{"error": "champion not found"})
			return
		}
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load champion gene: %v", err)})
		return
	}

	response := gin.H{
		"id":             gene.ID,
		"strategy_id":    gene.StrategyID,
		"role":           gene.Role,
		"score_total":    gene.ScoreTotal,
		"max_drawdown":   gene.MaxDrawdown,
		"window_scores":  decodeWindowScores(gene.WindowScores),
		"overfit_report": decodeOverfitReport(gene.OverfitReport),
		"param_pack":     rawJSON(gene.ParamPack),
		"created_at":     gene.CreatedAt,
		"activated_at":   gene.ActivatedAt,
	}
	payload, err := json.Marshal(response)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("marshal champion response: %v", err)})
		return
	}

	if h.redis != nil {
		_ = h.redis.Set(context.Background(), cacheKey, string(payload), championCacheTTL)
	}

	c.Data(http.StatusOK, "application/json", payload)
}

func (h *EvolutionHandler) latestTask(ctx context.Context, strategyID string) (*store.EvolutionTask, error) {
	var task store.EvolutionTask
	err := h.db.WithContext(ctx).
		Where("strategy_id = ?", strategyID).
		Order("id DESC").
		First(&task).Error
	if errors.Is(err, gorm.ErrRecordNotFound) {
		return nil, nil
	}
	if err != nil {
		return nil, fmt.Errorf("load latest evolution task: %w", err)
	}
	return &task, nil
}

func requestedStrategyID(c *gin.Context) string {
	strategyID := strings.TrimSpace(c.Query("strategy_id"))
	if strategyID == "" {
		return strategyregistry.DefaultStrategyID
	}
	return strategyID
}

func challengerToView(row store.GeneRecord) challengerView {
	return challengerView{
		ID:            row.ID,
		StrategyID:    row.StrategyID,
		Role:          row.Role,
		ParamPack:     rawJSON(row.ParamPack),
		ScoreTotal:    row.ScoreTotal,
		MaxDrawdown:   row.MaxDrawdown,
		WindowScores:  decodeWindowScores(row.WindowScores),
		OverfitReport: decodeOverfitReport(row.OverfitReport),
		CreatedAt:     row.CreatedAt,
		ActivatedAt:   row.ActivatedAt,
	}
}

func taskToView(task *store.EvolutionTask) *evolutionTaskView {
	if task == nil {
		return nil
	}
	return &evolutionTaskView{
		ID:           task.ID,
		StrategyID:   task.StrategyID,
		Status:       task.Status,
		Progress:     task.Progress,
		Config:       rawJSON(task.Config),
		ResultGeneID: task.ResultGeneID,
		CreatedAt:    task.CreatedAt,
		StartedAt:    task.StartedAt,
		FinishedAt:   task.FinishedAt,
		ErrorMessage: task.ErrorMessage,
	}
}

func decodeWindowScores(payload []byte) []quant.CrucibleResult {
	var windowScores []quant.CrucibleResult
	_ = json.Unmarshal(payload, &windowScores)
	if windowScores == nil {
		return []quant.CrucibleResult{}
	}
	return windowScores
}

func decodeOverfitReport(payload []byte) *ga.OverfitReport {
	if len(payload) == 0 {
		return nil
	}
	var report ga.OverfitReport
	if err := json.Unmarshal(payload, &report); err != nil {
		return nil
	}
	if report.Status == "" && report.Summary == "" {
		return nil
	}
	return &report
}

func rawJSON(payload []byte) json.RawMessage {
	if len(payload) == 0 {
		return nil
	}
	clone := make([]byte, len(payload))
	copy(clone, payload)
	return json.RawMessage(clone)
}

func championCacheKey(strategyID string) string {
	return "champion:" + strategyID
}
