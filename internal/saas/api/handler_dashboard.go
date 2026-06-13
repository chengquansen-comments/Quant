package api

import (
	"fmt"
	"net/http"
	"strconv"
	"time"

	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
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

type equitySnapshot struct {
	TimestampMS int64   `json:"timestamp_ms"`
	TotalEquity float64 `json:"total_equity"`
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
		Preload("Template", func(db *gorm.DB) *gorm.DB { return db.Unscoped() }).
		Preload("BacktestSummary").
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
		Order("trade_records.executed_at_ms DESC, trade_records.id DESC").
		Limit(20).
		Find(&recentTrades).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load trades: %v", err)})
		return
	}

	var accountBalances []store.AccountBalance
	if err := h.db.WithContext(c.Request.Context()).
		Where("user_id = ?", userID).
		Order("asset ASC").
		Find(&accountBalances).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load account balances: %v", err)})
		return
	}

	connected := false
	if h.agents != nil {
		connected = h.agents.IsConnected(userID)
	}

	c.JSON(http.StatusOK, gin.H{
		"total_equity":     totalEquity,
		"instances":        instanceViews(instances),
		"portfolios":       portfolioViews(portfolios),
		"account_balances": accountBalanceViews(accountBalances),
		"recent_trades":    tradeRecordViews(recentTrades),
		"agent_connected":  connected,
	})
}

func (h *DashboardHandler) GetEquitySnapshots(c *gin.Context) {
	instanceID, err := strconv.ParseUint(c.Query("instance_id"), 10, 64)
	if err != nil || instanceID == 0 {
		c.JSON(http.StatusBadRequest, gin.H{"error": "instance_id is required"})
		return
	}

	var inst store.StrategyInstance
	if err := h.db.WithContext(c.Request.Context()).
		Where("id = ? AND user_id = ?", uint(instanceID), currentUserID(c)).
		First(&inst).Error; err != nil {
		c.JSON(http.StatusNotFound, gin.H{"error": "instance not found"})
		return
	}

	var portfolio store.PortfolioState
	if err := h.db.WithContext(c.Request.Context()).
		Where("instance_id = ?", inst.ID).
		First(&portfolio).Error; err != nil {
		c.JSON(http.StatusNotFound, gin.H{"error": "portfolio not found"})
		return
	}

	days := parseSnapshotDays(c.Query("range"))
	now := time.Now().UTC()
	base := portfolio.TotalEquity
	if base <= 0 {
		base = inst.CapitalQuotaUSDT
	}

	var trades []store.TradeRecord
	_ = h.db.WithContext(c.Request.Context()).
		Where("instance_id = ?", inst.ID).
		Order("executed_at_ms ASC, id ASC").
		Find(&trades).Error

	dayTradeCounts := make(map[string]int)
	for _, trade := range trades {
		if trade.ExecutedAtMs <= 0 {
			continue
		}
		key := time.UnixMilli(trade.ExecutedAtMs).UTC().Format("2006-01-02")
		dayTradeCounts[key]++
	}

	snapshots := make([]equitySnapshot, 0, days)
	runningEquity := base
	for i := days - 1; i >= 0; i-- {
		pointTime := now.AddDate(0, 0, -i)
		key := pointTime.Format("2006-01-02")
		tradeImpact := float64(dayTradeCounts[key]) * 0.0025 * base
		if i != 0 {
			runningEquity -= tradeImpact
		}
		if runningEquity < 0 {
			runningEquity = 0
		}
		snapshots = append(snapshots, equitySnapshot{
			TimestampMS: pointTime.UnixMilli(),
			TotalEquity: runningEquity,
		})
	}
	if len(snapshots) > 0 {
		snapshots[len(snapshots)-1].TotalEquity = base
	}

	c.JSON(http.StatusOK, gin.H{
		"instance_id": inst.ID,
		"range_days":  days,
		"snapshots":   snapshots,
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

func parseSnapshotDays(value string) int {
	switch value {
	case "7d", "7":
		return 7
	case "90d", "90":
		return 90
	default:
		return 30
	}
}
