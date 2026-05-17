package api

import (
	"fmt"
	"net/http"

	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
)

type AgentStatusProvider interface {
	IsConnected(userID uint) bool
}

type DashboardHandler struct {
	db     *store.DB
	agents AgentStatusProvider
}

type AgentsHandler struct {
	agents AgentStatusProvider
}

func NewDashboardHandler(db *store.DB, agents AgentStatusProvider) *DashboardHandler {
	return &DashboardHandler{db: db, agents: agents}
}

func NewAgentsHandler(agents AgentStatusProvider) *AgentsHandler {
	return &AgentsHandler{agents: agents}
}

func (h *DashboardHandler) Get(c *gin.Context) {
	userID := currentUserID(c)

	var instances []store.StrategyInstance
	if err := h.db.WithContext(c.Request.Context()).
		Where("user_id = ?", userID).
		Order("id ASC").
		Find(&instances).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load instances: %v", err)})
		return
	}

	var portfolios []store.PortfolioState
	if err := h.db.WithContext(c.Request.Context()).
		Joins("JOIN strategy_instances ON strategy_instances.id = portfolio_states.instance_id").
		Where("strategy_instances.user_id = ?", userID).
		Find(&portfolios).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load portfolios: %v", err)})
		return
	}

	var totalEquity float64
	for _, row := range portfolios {
		totalEquity += row.TotalEquity
	}

	var recentTrades []store.TradeRecord
	if err := h.db.WithContext(c.Request.Context()).
		Joins("JOIN strategy_instances ON strategy_instances.id = trade_records.instance_id").
		Where("strategy_instances.user_id = ?", userID).
		Order("executed_at_ms DESC, id DESC").
		Limit(20).
		Find(&recentTrades).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load trades: %v", err)})
		return
	}

	connected := false
	if h.agents != nil {
		connected = h.agents.IsConnected(userID)
	}

	c.JSON(http.StatusOK, gin.H{
		"total_equity":    totalEquity,
		"instances":       instances,
		"portfolios":      portfolios,
		"recent_trades":   recentTrades,
		"agent_connected": connected,
	})
}

func (h *AgentsHandler) Status(c *gin.Context) {
	connected := false
	if h.agents != nil {
		connected = h.agents.IsConnected(currentUserID(c))
	}
	c.JSON(http.StatusOK, gin.H{
		"connected": connected,
	})
}
