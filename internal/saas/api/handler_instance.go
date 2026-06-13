package api

import (
	"errors"
	"fmt"
	"net/http"

	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/instance"
	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

type InstanceHandler struct {
	db      *store.DB
	manager *instance.Manager
	appRole saasconfig.AppRole
}

type createInstanceRequest struct {
	TemplateID        uint    `json:"template_id" binding:"required"`
	ActiveGeneID      *uint   `json:"active_gene_id,omitempty"`
	Name              string  `json:"name"`
	Symbol            string  `json:"symbol" binding:"required"`
	CapitalQuotaUSDT  float64 `json:"capital_quota_usdt"`
	MonthlyInjectUSDT float64 `json:"monthly_inject_usdt"`
	ColdSealedBTC     float64 `json:"cold_sealed_btc"`
}

type bindActiveGeneRequest struct {
	GeneID *uint `json:"gene_id,omitempty"`
}

func NewInstanceHandler(db *store.DB, manager *instance.Manager, appRole saasconfig.AppRole) *InstanceHandler {
	return &InstanceHandler{db: db, manager: manager, appRole: appRole}
}

func (h *InstanceHandler) List(c *gin.Context) {
	userID := currentUserID(c)

	var rows []store.StrategyInstance
	if err := h.db.WithContext(c.Request.Context()).
		Preload("Template", func(db *gorm.DB) *gorm.DB { return db.Unscoped() }).
		Preload("BacktestSummary").
		Where("user_id = ?", userID).
		Order("id ASC").
		Find(&rows).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load instances: %v", err)})
		return
	}

	c.JSON(http.StatusOK, instanceViews(rows))
}

func (h *InstanceHandler) Create(c *gin.Context) {
	userID := currentUserID(c)
	var req createInstanceRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}

	var user store.User
	if err := h.db.WithContext(c.Request.Context()).First(&user, userID).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "failed to load user"})
		return
	}

	var count int64
	if err := h.db.WithContext(c.Request.Context()).
		Model(&store.StrategyInstance{}).
		Where("user_id = ?", userID).
		Count(&count).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "failed to count instances"})
		return
	}
	if count >= int64(h.effectiveInstanceQuota(user)) {
		c.JSON(http.StatusForbidden, gin.H{"error": "instance quota exceeded"})
		return
	}

	inst, err := h.manager.CreateInstance(c.Request.Context(), instance.CreateInstanceRequest{
		UserID:            userID,
		TemplateID:        req.TemplateID,
		ActiveGeneID:      req.ActiveGeneID,
		Name:              req.Name,
		Symbol:            req.Symbol,
		CapitalQuotaUSDT:  req.CapitalQuotaUSDT,
		MonthlyInjectUSDT: req.MonthlyInjectUSDT,
		ColdSealedBTC:     req.ColdSealedBTC,
	})
	if err != nil {
		switch {
		case errors.Is(err, gorm.ErrRecordNotFound):
			c.JSON(http.StatusNotFound, gin.H{"error": "strategy template not found"})
		case errors.Is(err, instance.ErrUnsupportedStrategy):
			c.JSON(http.StatusBadRequest, gin.H{"error": "strategy template does not support live spot instances"})
		default:
			c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		}
		return
	}
	c.JSON(http.StatusCreated, instanceToView(*inst))
}

func (h *InstanceHandler) effectiveInstanceQuota(user store.User) int {
	quota := user.InstanceQuota
	if h.appRole == saasconfig.AppRoleDev && quota < 64 {
		return 64
	}
	return quota
}

func (h *InstanceHandler) Start(c *gin.Context) {
	inst, err := h.requireOwnedInstance(c)
	if err != nil {
		handleOwnedInstanceError(c, err)
		return
	}
	if err := h.manager.Start(c.Request.Context(), inst.ID); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"status": "running"})
}

func (h *InstanceHandler) Stop(c *gin.Context) {
	inst, err := h.requireOwnedInstance(c)
	if err != nil {
		handleOwnedInstanceError(c, err)
		return
	}
	if err := h.manager.Stop(c.Request.Context(), inst.ID); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"status": "stopped"})
}

func (h *InstanceHandler) BindActiveGene(c *gin.Context) {
	inst, err := h.requireOwnedInstance(c)
	if err != nil {
		handleOwnedInstanceError(c, err)
		return
	}

	var req bindActiveGeneRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}

	var gene store.GeneRecord
	query := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ?", inst.Template.StrategyID)
	if req.GeneID != nil {
		query = query.Where("id = ?", *req.GeneID)
	} else {
		query = query.Where("role = ?", store.GeneRoleChampion).Order("activated_at DESC, id DESC")
	}
	if err := query.First(&gene).Error; err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			c.JSON(http.StatusNotFound, gin.H{"error": "gene not found"})
			return
		}
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load gene: %v", err)})
		return
	}
	if gene.Role != store.GeneRoleChampion && gene.Role != store.GeneRoleRetired {
		c.JSON(http.StatusBadRequest, gin.H{"error": "only approved genes can be bound to live instances"})
		return
	}

	if err := h.db.WithContext(c.Request.Context()).
		Model(&store.StrategyInstance{}).
		Where("id = ?", inst.ID).
		Update("active_gene_id", gene.ID).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("bind active gene: %v", err)})
		return
	}
	inst.ActiveGeneID = &gene.ID
	c.JSON(http.StatusOK, instanceToView(*inst))
}

func (h *InstanceHandler) Delete(c *gin.Context) {
	inst, err := h.requireOwnedInstance(c)
	if err != nil {
		handleOwnedInstanceError(c, err)
		return
	}
	if err := h.manager.Delete(c.Request.Context(), inst.ID); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"status": "deleted"})
}

func (h *InstanceHandler) Restore(c *gin.Context) {
	inst, err := h.requireOwnedTrashedInstance(c)
	if err != nil {
		handleOwnedInstanceError(c, err)
		return
	}
	if err := h.manager.Restore(c.Request.Context(), inst.ID); err != nil {
		if errors.Is(err, instance.ErrTemplateInTrash) {
			c.JSON(http.StatusConflict, gin.H{"error": "strategy template must be restored before restoring the instance"})
			return
		}
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}

	restored, err := h.requireOwnedInstance(c)
	if err != nil {
		handleOwnedInstanceError(c, err)
		return
	}
	c.JSON(http.StatusOK, instanceToView(*restored))
}

func (h *InstanceHandler) PermanentDelete(c *gin.Context) {
	inst, err := h.requireOwnedTrashedInstance(c)
	if err != nil {
		handleOwnedInstanceError(c, err)
		return
	}
	if err := h.manager.PermanentDelete(c.Request.Context(), inst.ID); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"status": "purged"})
}

func (h *InstanceHandler) GetLots(c *gin.Context) {
	inst, err := h.requireOwnedInstance(c)
	if err != nil {
		handleOwnedInstanceError(c, err)
		return
	}

	var lots []store.SpotLot
	if err := h.db.WithContext(c.Request.Context()).
		Where("instance_id = ?", inst.ID).
		Order("created_at ASC, id ASC").
		Find(&lots).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load lots: %v", err)})
		return
	}
	c.JSON(http.StatusOK, spotLotViews(lots))
}

func (h *InstanceHandler) GetTrades(c *gin.Context) {
	inst, err := h.requireOwnedInstance(c)
	if err != nil {
		handleOwnedInstanceError(c, err)
		return
	}

	var trades []store.TradeRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("instance_id = ?", inst.ID).
		Order("executed_at_ms DESC, id DESC").
		Limit(200).
		Find(&trades).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load trades: %v", err)})
		return
	}
	c.JSON(http.StatusOK, tradeRecordViews(trades))
}

func (h *InstanceHandler) requireOwnedInstance(c *gin.Context) (*store.StrategyInstance, error) {
	var inst store.StrategyInstance
	err := h.db.WithContext(c.Request.Context()).
		Preload("Template", func(db *gorm.DB) *gorm.DB { return db.Unscoped() }).
		Where("id = ? AND user_id = ?", c.Param("id"), currentUserID(c)).
		First(&inst).Error
	if err != nil {
		return nil, err
	}
	return &inst, nil
}

func (h *InstanceHandler) requireOwnedTrashedInstance(c *gin.Context) (*store.StrategyInstance, error) {
	var inst store.StrategyInstance
	err := h.db.WithContext(c.Request.Context()).
		Unscoped().
		Where("id = ? AND user_id = ?", c.Param("id"), currentUserID(c)).
		First(&inst).Error
	if err != nil {
		return nil, err
	}
	if !inst.DeletedAt.Valid {
		return nil, gorm.ErrRecordNotFound
	}
	return &inst, nil
}

func handleOwnedInstanceError(c *gin.Context, err error) {
	if errors.Is(err, gorm.ErrRecordNotFound) {
		c.JSON(http.StatusNotFound, gin.H{"error": "instance not found"})
		return
	}
	c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
}
