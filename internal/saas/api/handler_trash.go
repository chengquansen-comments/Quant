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

	var templateRows []store.StrategyTemplate
	if err := h.db.WithContext(c.Request.Context()).
		Unscoped().
		Where("deleted_at IS NOT NULL").
		Order("deleted_at DESC, id DESC").
		Find(&templateRows).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load trashed templates: %v", err)})
		return
	}
	templates, err := h.trashTemplateViews(c, templateRows)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load trashed template references: %v", err)})
		return
	}

	c.JSON(http.StatusOK, trashView{
		Instances: instanceViews(instances),
		Templates: templates,
	})
}

func (h *TrashHandler) trashTemplateViews(c *gin.Context, rows []store.StrategyTemplate) ([]templateView, error) {
	if len(rows) == 0 {
		return []templateView{}, nil
	}

	var tombstones []store.StrategyTemplateTombstone
	if err := h.db.WithContext(c.Request.Context()).Find(&tombstones).Error; err != nil {
		return nil, err
	}
	tombstoned := make(map[string]struct{}, len(tombstones))
	for _, row := range tombstones {
		tombstoned[row.StrategyID+"\x00"+row.Version] = struct{}{}
	}

	views := make([]templateView, 0, len(rows))
	for _, row := range rows {
		if _, ok := tombstoned[row.StrategyID+"\x00"+row.Version]; ok {
			continue
		}
		view := templateToView(row)
		if err := h.db.WithContext(c.Request.Context()).
			Model(&store.StrategyInstance{}).
			Where("template_id = ?", row.ID).
			Count(&view.InstanceCount).Error; err != nil {
			return nil, err
		}
		if err := h.db.WithContext(c.Request.Context()).
			Unscoped().
			Model(&store.StrategyInstance{}).
			Where("template_id = ? AND deleted_at IS NOT NULL", row.ID).
			Count(&view.TrashedInstanceCount).Error; err != nil {
			return nil, err
		}
		views = append(views, view)
	}
	return views, nil
}
