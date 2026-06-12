package api

import (
	"errors"
	"fmt"
	"net/http"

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
	if err := saastemplates.EnsureBuiltin(c.Request.Context(), h.db); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("ensure strategy templates: %v", err)})
		return
	}

	if err := h.db.WithContext(c.Request.Context()).Transaction(func(tx *gorm.DB) error {
		var template store.StrategyTemplate
		if err := tx.First(&template, c.Param("id")).Error; err != nil {
			return err
		}

		var instanceCount int64
		if err := tx.Model(&store.StrategyInstance{}).
			Where("template_id = ?", template.ID).
			Count(&instanceCount).Error; err != nil {
			return err
		}
		if instanceCount > 0 {
			return errTemplateInUse
		}
		return tx.Delete(&template).Error
	}); err != nil {
		switch {
		case errors.Is(err, gorm.ErrRecordNotFound):
			c.JSON(http.StatusNotFound, gin.H{"error": "strategy template not found"})
		case errors.Is(err, errTemplateInUse):
			c.JSON(http.StatusConflict, gin.H{"error": "strategy template is still used by active instances"})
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

	result := h.db.WithContext(c.Request.Context()).
		Unscoped().
		Model(&store.StrategyTemplate{}).
		Where("id = ?", c.Param("id")).
		Update("deleted_at", nil)
	if result.Error != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("restore strategy template: %v", result.Error)})
		return
	}
	if result.RowsAffected == 0 {
		c.JSON(http.StatusNotFound, gin.H{"error": "strategy template not found"})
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
		if err := tx.Unscoped().
			Model(&store.StrategyInstance{}).
			Where("template_id = ?", template.ID).
			Count(&instanceCount).Error; err != nil {
			return err
		}
		if instanceCount > 0 {
			return errTemplateInUse
		}
		return tx.Unscoped().Delete(&template).Error
	}); err != nil {
		switch {
		case errors.Is(err, gorm.ErrRecordNotFound):
			c.JSON(http.StatusNotFound, gin.H{"error": "strategy template not found"})
		case errors.Is(err, errTemplateNotTrashed):
			c.JSON(http.StatusBadRequest, gin.H{"error": "strategy template must be moved to trash before permanent deletion"})
		case errors.Is(err, errTemplateInUse):
			c.JSON(http.StatusConflict, gin.H{"error": "strategy template is still referenced by instances"})
		default:
			c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("permanent delete strategy template: %v", err)})
		}
		return
	}

	c.JSON(http.StatusOK, gin.H{"status": "purged"})
}

var (
	errTemplateInUse      = errors.New("strategy template in use")
	errTemplateNotTrashed = errors.New("strategy template not trashed")
)
