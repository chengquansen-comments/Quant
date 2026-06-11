package api

import (
	"errors"
	"fmt"
	"net/http"

	"quantsaas/internal/saas/store"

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
