package api

import (
	"errors"
	"fmt"
	"net/http"
	"time"

	"quantsaas/internal/saas/store"
	saastemplates "quantsaas/internal/saas/templates"

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

type StrategyHandler struct {
	db *store.DB
}

func NewStrategyHandler(db *store.DB) *StrategyHandler {
	return &StrategyHandler{db: db}
}

func (h *StrategyHandler) List(c *gin.Context) {
	if err := saastemplates.EnsureBuiltin(c.Request.Context(), h.db); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("ensure strategy templates: %v", err)})
		return
	}

	var templates []store.StrategyTemplate
	if err := h.db.WithContext(c.Request.Context()).
		Order("id ASC").
		Find(&templates).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load strategy templates: %v", err)})
		return
	}
	c.JSON(http.StatusOK, templateViews(templates))
}

func (h *StrategyHandler) Get(c *gin.Context) {
	if err := saastemplates.EnsureBuiltin(c.Request.Context(), h.db); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("ensure strategy templates: %v", err)})
		return
	}

	var template store.StrategyTemplate
	if err := h.db.WithContext(c.Request.Context()).
		First(&template, c.Param("id")).Error; err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			c.JSON(http.StatusNotFound, gin.H{"error": "strategy template not found"})
			return
		}
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load strategy template: %v", err)})
		return
	}
	c.JSON(http.StatusOK, templateToView(template))
}

func (h *StrategyHandler) Delete(c *gin.Context) {
	if err := h.db.WithContext(c.Request.Context()).Transaction(func(tx *gorm.DB) error {
		var template store.StrategyTemplate
		if err := tx.First(&template, c.Param("id")).Error; err != nil {
			return err
		}

		return tx.Delete(&template).Error
	}); err != nil {
		switch {
		case errors.Is(err, gorm.ErrRecordNotFound):
			c.JSON(http.StatusNotFound, gin.H{"error": "strategy template not found"})
		default:
			c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("delete strategy template: %v", err)})
		}
		return
	}

	c.JSON(http.StatusOK, gin.H{"status": "deleted"})
}

func (h *StrategyHandler) Restore(c *gin.Context) {
	if err := saastemplates.EnsureBuiltin(c.Request.Context(), h.db); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("ensure strategy templates: %v", err)})
		return
	}

	if err := h.db.WithContext(c.Request.Context()).Transaction(func(tx *gorm.DB) error {
		var template store.StrategyTemplate
		if err := tx.Unscoped().First(&template, c.Param("id")).Error; err != nil {
			return err
		}
		if err := tx.Unscoped().
			Where("strategy_id = ? AND version = ?", template.StrategyID, template.Version).
			Delete(&store.StrategyTemplateTombstone{}).Error; err != nil {
			return err
		}
		return tx.Unscoped().
			Model(&store.StrategyTemplate{}).
			Where("id = ?", template.ID).
			Update("deleted_at", nil).Error
	}); err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			c.JSON(http.StatusNotFound, gin.H{"error": "strategy template not found"})
			return
		}
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("restore strategy template: %v", err)})
		return
	}

	var template store.StrategyTemplate
	if err := h.db.WithContext(c.Request.Context()).First(&template, c.Param("id")).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load restored strategy template: %v", err)})
		return
	}
	c.JSON(http.StatusOK, templateToView(template))
}

func (h *StrategyHandler) PermanentDelete(c *gin.Context) {
	if err := h.db.WithContext(c.Request.Context()).Transaction(func(tx *gorm.DB) error {
		var template store.StrategyTemplate
		if err := tx.Unscoped().First(&template, c.Param("id")).Error; err != nil {
			return err
		}
		if !template.DeletedAt.Valid {
			return errTemplateNotTrashed
		}

		var instanceCount int64
		if err := tx.Model(&store.StrategyInstance{}).
			Where("template_id = ?", template.ID).
			Count(&instanceCount).Error; err != nil {
			return err
		}

		var trashedInstances []store.StrategyInstance
		if err := tx.Unscoped().
			Where("template_id = ? AND deleted_at IS NOT NULL", template.ID).
			Find(&trashedInstances).Error; err != nil {
			return err
		}
		for _, inst := range trashedInstances {
			if err := purgeInstanceRows(tx, inst.ID); err != nil {
				return err
			}
		}

		tombstone := store.StrategyTemplateTombstone{
			StrategyID: template.StrategyID,
			Version:    template.Version,
			Reason:     "permanent_delete",
		}
		if err := tx.FirstOrCreate(&tombstone, store.StrategyTemplateTombstone{
			StrategyID: template.StrategyID,
			Version:    template.Version,
		}).Error; err != nil {
			return err
		}
		if instanceCount > 0 {
			now := time.Now().UTC()
			return tx.Model(&store.StrategyInstance{}).
				Where("template_id = ?", template.ID).
				Updates(map[string]any{
					"status":     store.InstanceStatusError,
					"stopped_at": &now,
					"last_error": "strategy template was permanently deleted",
				}).Error
		}
		return tx.Unscoped().Delete(&template).Error
	}); err != nil {
		switch {
		case errors.Is(err, gorm.ErrRecordNotFound):
			c.JSON(http.StatusNotFound, gin.H{"error": "strategy template not found"})
		case errors.Is(err, errTemplateNotTrashed):
			c.JSON(http.StatusBadRequest, gin.H{"error": "strategy template must be moved to trash before permanent deletion"})
		default:
			c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("permanent delete strategy template: %v", err)})
		}
		return
	}

	c.JSON(http.StatusOK, gin.H{"status": "purged"})
}

var errTemplateNotTrashed = errors.New("strategy template not trashed")

func purgeInstanceRows(tx *gorm.DB, instanceID uint) error {
	if err := tx.Unscoped().Delete(&store.PortfolioState{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Unscoped().Delete(&store.RuntimeState{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Unscoped().Delete(&store.SpotLot{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Unscoped().Delete(&store.SpotExecution{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Unscoped().Delete(&store.TradeRecord{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Unscoped().Delete(&store.InstanceBacktestSummary{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Model(&store.AuditLog{}).
		Where("instance_id = ?", instanceID).
		Update("instance_id", nil).Error; err != nil {
		return err
	}
	return tx.Unscoped().Delete(&store.StrategyInstance{}, instanceID).Error
}
