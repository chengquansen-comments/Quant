package api

import (
	"net/http"
	"os"
	"path/filepath"
	"strings"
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
	FrontendDist    string
}

func NewRouter(deps RouterDeps) *gin.Engine {
	router := gin.New()
	router.Use(gin.Logger(), gin.Recovery(), injectAppRole(deps.AppRole))

	authHandler := NewAuthHandler(deps.DB)
	strategyHandler := NewStrategyHandler(deps.DB)
	instanceHandler := NewInstanceHandler(deps.DB, deps.InstanceManager, deps.AppRole)
	trashHandler := NewTrashHandler(deps.DB)
	dashboardHandler := NewDashboardHandler(deps.DB, deps.WebSocketHub)
	agentsHandler := NewAgentsHandler(deps.WebSocketHub)
	evolutionHandler := NewEvolutionHandler(deps.DB, deps.Redis, deps.EpochService, deps.AppRole)
	backtestHandler := NewBacktestHandler(deps.DB)
	hkipoResearchHandler := NewHKIPOResearchHandler(deps.DB)
	priceCycleMLModelLabHandler := NewPriceCycleMLModelLabHandler(deps.DB)
	shortTCNModelLabHandler := NewShortTCNModelLabHandler(deps.DB)
	cyclePivotResearchHandler := NewCyclePivotResearchHandler(deps.DB)
	systemHandler := NewSystemHandler(deps.DB, deps.WebSocketHub, deps.AppRole)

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
		authed.GET("/auth/me", authHandler.Me)
		authed.GET("/strategies", strategyHandler.List)
		authed.GET("/strategies/:id", strategyHandler.Get)
		authed.DELETE("/strategies/:id", strategyHandler.Delete)

		authed.GET("/instances", instanceHandler.List)
		authed.POST("/instances", instanceHandler.Create)
		authed.POST("/instances/:id/start", instanceHandler.Start)
		authed.POST("/instances/:id/stop", instanceHandler.Stop)
		authed.POST("/instances/:id/active-gene", instanceHandler.BindActiveGene)
		authed.DELETE("/instances/:id", instanceHandler.Delete)
		authed.GET("/instances/:id/lots", instanceHandler.GetLots)
		authed.GET("/instances/:id/trades", instanceHandler.GetTrades)

		authed.GET("/trash", trashHandler.List)
		authed.POST("/trash/instances/:id/restore", instanceHandler.Restore)
		authed.DELETE("/trash/instances/:id", instanceHandler.PermanentDelete)
		authed.POST("/trash/strategies/:id/restore", strategyHandler.Restore)
		authed.DELETE("/trash/strategies/:id", strategyHandler.PermanentDelete)

		authed.GET("/dashboard", dashboardHandler.Get)
		registerPositionBasis(authed, deps.WebSocketHub, ".")
		registerPortfolioReview(authed, deps.DB, deps.WebSocketHub, ".")
		authed.GET("/dashboard/equity-snapshots", dashboardHandler.GetEquitySnapshots)
		authed.GET("/agents/status", agentsHandler.Status)
		authed.GET("/system/status", systemHandler.Get)
	}

	lab := authed.Group("/")
	lab.Use(AppRoleRequired(saasconfig.AppRoleLab))
	{
		lab.POST("/evolution/tasks", evolutionHandler.CreateTask)
		lab.GET("/evolution/tasks", evolutionHandler.ListTasks)
		lab.POST("/evolution/tasks/:taskID/stop", evolutionHandler.StopTask)
		lab.POST("/evolution/tasks/:taskID/promote", evolutionHandler.PromoteTask)
		lab.GET("/evolution/genomes", evolutionHandler.ListGenomes)
		lab.GET("/genome/champion", evolutionHandler.GetChampion)
		lab.GET("/genome/challengers", evolutionHandler.ListChallengers)
		lab.POST("/backtests", backtestHandler.Create)
		lab.GET("/backtests/:id", backtestHandler.Get)
		lab.POST("/research/cyclepivot/backtests", cyclePivotResearchHandler.Backtest)
		lab.POST("/research/cyclepivot/ohlc-bars", cyclePivotResearchHandler.OHLCBars)
		lab.GET("/pricecycleml/model-lab", priceCycleMLModelLabHandler.Status)
		lab.POST("/pricecycleml/model-lab/train", priceCycleMLModelLabHandler.Train)
		lab.GET("/shorttcn/model-lab/status", shortTCNModelLabHandler.Status)
		lab.GET("/shorttcn/model-lab/report", shortTCNModelLabHandler.Report)
		lab.POST("/shorttcn/model-lab/train", shortTCNModelLabHandler.Train)
		lab.POST("/shorttcn/model-lab/replay", shortTCNModelLabHandler.Replay)
		lab.POST("/shorttcn/model-lab/wfo", shortTCNModelLabHandler.WalkForward)
		lab.POST("/research/hkipo/events", hkipoResearchHandler.UpsertEvents)
		lab.GET("/research/hkipo/events", hkipoResearchHandler.ListEvents)
		lab.GET("/research/hkipo/unlisted-subscriptions", hkipoResearchHandler.ListUnlistedSubscriptions)
		lab.PATCH("/research/hkipo/unlisted-subscriptions/public-subscription-multiples", hkipoResearchHandler.UpdateUnlistedPublicSubscriptionMultiples)
		lab.GET("/research/hkipo/models", hkipoResearchHandler.ListModels)
		lab.GET("/research/hkipo/model-components", hkipoResearchHandler.ListModelComponents)
		lab.POST("/research/hkipo/model-components/:id/promote", hkipoResearchHandler.PromoteModelComponent)
		lab.GET("/research/hkipo/model-bundle", hkipoResearchHandler.ModelBundle)
		lab.GET("/research/hkipo/summary", hkipoResearchHandler.Summary)
		lab.GET("/research/hkipo/calibration", hkipoResearchHandler.Calibration)
		lab.POST("/research/hkipo/calibrate", hkipoResearchHandler.Calibrate)
		lab.GET("/research/hkipo/live-comparison", hkipoResearchHandler.LiveComparison)
		lab.GET("/research/hkipo/predictions", hkipoResearchHandler.Predictions)
		lab.POST("/research/hkipo/backtests", hkipoResearchHandler.Backtest)
	}

	registerFrontendFallback(router, deps.FrontendDist)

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

func registerFrontendFallback(router *gin.Engine, dist string) {
	dist = strings.TrimSpace(dist)
	if dist == "" {
		return
	}

	indexPath := filepath.Join(dist, "index.html")
	if _, err := os.Stat(indexPath); err != nil {
		return
	}

	router.NoRoute(func(c *gin.Context) {
		if strings.HasPrefix(c.Request.URL.Path, "/api/") || strings.HasPrefix(c.Request.URL.Path, "/ws/") {
			c.JSON(http.StatusNotFound, gin.H{"error": "route not found"})
			return
		}

		requested := filepath.Clean(strings.TrimPrefix(c.Request.URL.Path, "/"))
		if requested != "." && requested != "" {
			candidate := filepath.Join(dist, requested)
			if info, err := os.Stat(candidate); err == nil && !info.IsDir() {
				c.File(candidate)
				return
			}
		}

		c.File(indexPath)
	})
}
