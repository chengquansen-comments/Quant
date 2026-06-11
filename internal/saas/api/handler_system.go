package api

import (
	"fmt"
	"net/http"

	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
)

type SystemHandler struct {
	db      *store.DB
	agents  AgentStatusProvider
	appRole saasconfig.AppRole
}

func NewSystemHandler(db *store.DB, agents AgentStatusProvider, appRole saasconfig.AppRole) *SystemHandler {
	return &SystemHandler{
		db:      db,
		agents:  agents,
		appRole: appRole,
	}
}

func (h *SystemHandler) Get(c *gin.Context) {
	userID := currentUserID(c)

	var instances []store.StrategyInstance
	if err := h.db.WithContext(c.Request.Context()).
		Where("user_id = ?", userID).
		Order("id ASC").
		Find(&instances).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load instances: %v", err)})
		return
	}

	var syncedPortfolios int64
	if err := h.db.WithContext(c.Request.Context()).
		Model(&store.PortfolioState{}).
		Joins("JOIN strategy_instances ON strategy_instances.id = portfolio_states.instance_id").
		Where("strategy_instances.user_id = ? AND portfolio_states.last_balance_synced_time > 0", userID).
		Count(&syncedPortfolios).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load portfolio sync status: %v", err)})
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
	syncedBalances := 0
	lastBalanceSyncedAtMS := int64(0)
	for _, balance := range accountBalances {
		if balance.LastSyncedAtMS > 0 {
			syncedBalances++
			if balance.LastSyncedAtMS > lastBalanceSyncedAtMS {
				lastBalanceSyncedAtMS = balance.LastSyncedAtMS
			}
		}
	}

	apiConnected := false
	if h.agents != nil {
		apiConnected = h.agents.IsConnected(userID)
	}

	engineStatus := "paused"
	for _, inst := range instances {
		switch inst.Status {
		case store.InstanceStatusError:
			engineStatus = "halted"
		case store.InstanceStatusRunning:
			if engineStatus != "halted" {
				engineStatus = "running"
			}
		}
		if engineStatus == "halted" {
			break
		}
	}

	if len(instances) == 0 {
		engineStatus = "paused"
	}

	c.JSON(http.StatusOK, gin.H{
		"app_role":                  h.appRole,
		"features":                  featuresForRole(h.appRole),
		"api_connected":             apiConnected,
		"api_configured":            apiConnected || syncedPortfolios > 0 || syncedBalances > 0,
		"engine_status":             engineStatus,
		"account_balances":          accountBalanceViews(accountBalances),
		"account_balance_count":     syncedBalances,
		"last_balance_synced_at_ms": lastBalanceSyncedAtMS,
	})
}

func featuresForRole(role saasconfig.AppRole) []string {
	features := []string{"dashboard", "strategies", "agents", "settings"}
	if role == saasconfig.AppRoleLab || role == saasconfig.AppRoleDev {
		features = append(features, "evolution")
		features = append(features, "backtesting")
		features = append(features, "research")
		features = append(features, "risk")
	}
	return features
}
