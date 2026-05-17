package api

import (
	"time"

	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/epoch"
	"quantsaas/internal/saas/instance"
	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
)

type WebSocketHandler interface {
	HandleConnection(c *gin.Context)
	IsConnected(userID uint) bool
}

type RouterDeps struct {
	DB              *store.DB
	Redis           *store.Redis
	AppRole         saasconfig.AppRole
	InstanceManager *instance.Manager
	EpochService    *epoch.Service
	WebSocketHub    WebSocketHandler
}

func NewRouter(deps RouterDeps) *gin.Engine {
	router := gin.New()
	router.Use(gin.Logger(), gin.Recovery(), injectAppRole(deps.AppRole))

	authHandler := NewAuthHandler(deps.DB)
	strategyHandler := NewStrategyHandler(deps.DB)
	instanceHandler := NewInstanceHandler(deps.DB, deps.InstanceManager)
	dashboardHandler := NewDashboardHandler(deps.DB, deps.WebSocketHub)
	agentsHandler := NewAgentsHandler(deps.WebSocketHub)
	evolutionHandler := NewEvolutionHandler(deps.DB, deps.Redis, deps.EpochService, deps.AppRole)
	backtestHandler := NewBacktestHandler(deps.DB)

	apiV1 := router.Group("/api/v1")
	{
		apiV1.POST("/auth/register", authHandler.Register)
		apiV1.POST("/auth/login", authHandler.Login)
	}

	if deps.WebSocketHub != nil {
		router.GET("/ws/agent", deps.WebSocketHub.HandleConnection)
	}

	authed := apiV1.Group("/")
	authed.Use(AuthRequired())
	{
		authed.GET("/strategies", strategyHandler.List)
		authed.GET("/strategies/:id", strategyHandler.Get)

		authed.GET("/instances", instanceHandler.List)
		authed.POST("/instances", instanceHandler.Create)
		authed.POST("/instances/:id/start", instanceHandler.Start)
		authed.POST("/instances/:id/stop", instanceHandler.Stop)
		authed.DELETE("/instances/:id", instanceHandler.Delete)
		authed.GET("/instances/:id/lots", instanceHandler.GetLots)
		authed.GET("/instances/:id/trades", instanceHandler.GetTrades)

		authed.GET("/dashboard", dashboardHandler.Get)
		authed.GET("/agents/status", agentsHandler.Status)
	}

	lab := authed.Group("/")
	lab.Use(AppRoleRequired(saasconfig.AppRoleLab))
	{
		lab.POST("/evolution/tasks", evolutionHandler.CreateTask)
		lab.GET("/evolution/tasks", evolutionHandler.ListTasks)
		lab.POST("/evolution/tasks/:taskID/promote", evolutionHandler.PromoteTask)
		lab.GET("/genome/champion", evolutionHandler.GetChampion)
		lab.GET("/genome/challengers", evolutionHandler.ListChallengers)
		lab.POST("/backtests", backtestHandler.Create)
		lab.GET("/backtests/:id", backtestHandler.Get)
	}

	return router
}

func injectAppRole(role saasconfig.AppRole) gin.HandlerFunc {
	return func(c *gin.Context) {
		c.Set("app_role", role)
		c.Next()
	}
}

func init() {
	gin.SetMode(gin.ReleaseMode)
	time.Local = time.UTC
}
