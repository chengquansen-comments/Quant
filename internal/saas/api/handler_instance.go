package api

import (
	"errors"
	"fmt"
	"net/http"

	"quantsaas/internal/saas/instance"
	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

type InstanceHandler struct {
	db      *store.DB
	manager *instance.Manager
}

type createInstanceRequest struct {
	TemplateID        uint    `json:"template_id" binding:"required"`
	Name              string  `json:"name"`
	Symbol            string  `json:"symbol" binding:"required"`
	CapitalQuotaUSDT  float64 `json:"capital_quota_usdt"`
	MonthlyInjectUSDT float64 `json:"monthly_inject_usdt"`
	ColdSealedBTC     float64 `json:"cold_sealed_btc"`
}

func NewInstanceHandler(db *store.DB, manager *instance.Manager) *InstanceHandler {
	return &InstanceHandler{db: db, manager: manager}
}

func (h *InstanceHandler) List(c *gin.Context) {
	userID := currentUserID(c)

	var rows []store.StrategyInstance
	if err := h.db.WithContext(c.Request.Context()).
		Preload("Template").
		Where("user_id = ?", userID).
		Order("id ASC").
		Find(&rows).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load instances: %v", err)})
		return
	}

	c.JSON(http.StatusOK, rows)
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
	if count >= int64(user.InstanceQuota) {
		c.JSON(http.StatusForbidden, gin.H{"error": "instance quota exceeded"})
		return
	}

	inst, err := h.manager.CreateInstance(c.Request.Context(), instance.CreateInstanceRequest{
		UserID:            userID,
		TemplateID:        req.TemplateID,
		Name:              req.Name,
		Symbol:            req.Symbol,
		CapitalQuotaUSDT:  req.CapitalQuotaUSDT,
		MonthlyInjectUSDT: req.MonthlyInjectUSDT,
		ColdSealedBTC:     req.ColdSealedBTC,
	})
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusCreated, inst)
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
	c.JSON(http.StatusOK, lots)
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
	c.JSON(http.StatusOK, trades)
}

func (h *InstanceHandler) requireOwnedInstance(c *gin.Context) (*store.StrategyInstance, error) {
	var inst store.StrategyInstance
	err := h.db.WithContext(c.Request.Context()).
		Where("id = ? AND user_id = ?", c.Param("id"), currentUserID(c)).
		First(&inst).Error
	if err != nil {
		return nil, err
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
