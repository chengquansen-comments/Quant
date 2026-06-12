package api

import (
	"fmt"
	"net/http"

	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

type TrashHandler struct {
	db *store.DB
}

type trashView struct {
	Instances []instanceView `json:"instances"`
	Templates []templateView `json:"templates"`
}

func NewTrashHandler(db *store.DB) *TrashHandler {
	return &TrashHandler{db: db}
}

func (h *TrashHandler) List(c *gin.Context) {
	userID := currentUserID(c)

	var instances []store.StrategyInstance
	if err := h.db.WithContext(c.Request.Context()).
		Unscoped().
		Preload("Template", func(db *gorm.DB) *gorm.DB { return db.Unscoped() }).
		Preload("BacktestSummary").
		Where("user_id = ? AND deleted_at IS NOT NULL", userID).
		Order("deleted_at DESC, id DESC").
		Find(&instances).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load trashed instances: %v", err)})
		return
	}

	var templates []store.StrategyTemplate
	if err := h.db.WithContext(c.Request.Context()).
		Unscoped().
		Where("deleted_at IS NOT NULL").
		Order("deleted_at DESC, id DESC").
		Find(&templates).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load trashed templates: %v", err)})
		return
	}

	c.JSON(http.StatusOK, trashView{
		Instances: instanceViews(instances),
		Templates: templateViews(templates),
	})
}
