package api

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strconv"
	"time"

	"quantsaas/internal/quant"
	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/epoch"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/sigbalance"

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
	ScoreTotal    float64                `json:"score_total"`
	MaxDrawdown   float64                `json:"max_drawdown"`
	WindowScores  []quant.CrucibleResult `json:"window_scores"`
	CreatedAt     time.Time              `json:"created_at"`
	ActivatedAt   *time.Time             `json:"activated_at,omitempty"`
	PromoteTaskID *uint                  `json:"promote_task_id,omitempty"`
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

	c.JSON(http.StatusAccepted, task)
}

func (h *EvolutionHandler) ListTasks(c *gin.Context) {
	currentTask, err := h.latestTask(c.Request.Context())
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}

	var challengers []store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ? AND role = ?", sigbalance.StrategyID, store.GeneRoleChallenger).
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
		"current_task": currentTask,
		"challengers":  items,
	})
}

func (h *EvolutionHandler) ListChallengers(c *gin.Context) {
	var challengers []store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ? AND role = ?", sigbalance.StrategyID, store.GeneRoleChallenger).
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
	var genes []store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ?", sigbalance.StrategyID).
		Order("created_at DESC, id DESC").
		Find(&genes).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load genome records: %v", err)})
		return
	}

	var tasks []store.EvolutionTask
	if err := h.db.WithContext(c.Request.Context()).
		Where("result_gene_id IS NOT NULL").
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

	err = h.db.WithContext(c.Request.Context()).Transaction(func(tx *gorm.DB) error {
		var task store.EvolutionTask
		if err := tx.First(&task, uint(taskID)).Error; err != nil {
			return err
		}
		if task.ResultGeneID == nil {
			return errors.New("task has no challenger result to promote")
		}

		var challenger store.GeneRecord
		if err := tx.Where("id = ? AND strategy_id = ?", *task.ResultGeneID, task.StrategyID).First(&challenger).Error; err != nil {
			return err
		}
		if challenger.Role != store.GeneRoleChallenger {
			return errors.New("target gene is not a challenger")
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
			Where("id = ?", challenger.ID).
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
		_ = h.redis.Del(c.Request.Context(), championCacheKey(sigbalance.StrategyID))
	}

	c.JSON(http.StatusOK, gin.H{"status": "ok"})
}

func (h *EvolutionHandler) GetChampion(c *gin.Context) {
	strategyID := c.Query("strategy_id")
	if strategyID == "" {
		strategyID = sigbalance.StrategyID
	}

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
		"id":           gene.ID,
		"strategy_id":  gene.StrategyID,
		"role":         gene.Role,
		"score_total":  gene.ScoreTotal,
		"max_drawdown": gene.MaxDrawdown,
		"param_pack":   json.RawMessage(gene.ParamPack),
		"created_at":   gene.CreatedAt,
		"activated_at": gene.ActivatedAt,
	}
	payload, err := json.Marshal(response)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("marshal champion response: %v", err)})
		return
	}

	if h.redis != nil {
		_ = h.redis.Set(context.Background(), cacheKey, payload, championCacheTTL)
	}

	c.Data(http.StatusOK, "application/json", payload)
}

func (h *EvolutionHandler) latestTask(ctx context.Context) (*store.EvolutionTask, error) {
	var task store.EvolutionTask
	err := h.db.WithContext(ctx).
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

func challengerToView(row store.GeneRecord) challengerView {
	var windowScores []quant.CrucibleResult
	_ = json.Unmarshal(row.WindowScores, &windowScores)
	return challengerView{
		ID:           row.ID,
		StrategyID:   row.StrategyID,
		Role:         row.Role,
		ScoreTotal:   row.ScoreTotal,
		MaxDrawdown:  row.MaxDrawdown,
		WindowScores: windowScores,
		CreatedAt:    row.CreatedAt,
		ActivatedAt:  row.ActivatedAt,
	}
}

func championCacheKey(strategyID string) string {
	return "champion:" + strategyID
}
