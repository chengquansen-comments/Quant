package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os/signal"
	"syscall"
	"time"

	"quantsaas/internal/saas/api"
	"quantsaas/internal/saas/auth"
	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/cron"
	"quantsaas/internal/saas/epoch"
	"quantsaas/internal/saas/ga"
	"quantsaas/internal/saas/instance"
	"quantsaas/internal/saas/store"
	saasws "quantsaas/internal/saas/ws"
	"quantsaas/internal/strategies/hkipo"
	"quantsaas/internal/strategies/sigbalance"
	"quantsaas/internal/strategies/trendvol"
	"quantsaas/internal/strategy"

	"go.uber.org/zap"
	"gorm.io/gorm"
)

const shutdownTimeout = 30 * time.Second

func main() {
	logger, _ := zap.NewProduction()
	defer func() { _ = logger.Sync() }()

	cfg, err := saasconfig.Load("config.yaml")
	if err != nil {
		logger.Fatal("load config", zap.Error(err))
	}

	if err := auth.Configure(cfg.JWT.Secret, time.Duration(cfg.JWT.TTLMinutes)*time.Minute, cfg.JWT.Issuer); err != nil {
		logger.Fatal("configure auth service", zap.Error(err))
	}

	db, err := store.NewDB(cfg.Database)
	if err != nil {
		logger.Fatal("open database", zap.Error(err))
	}
	defer func() { _ = db.Close() }()

	redisClient, err := store.NewRedis(cfg.Redis)
	if err != nil {
		logger.Fatal("open redis", zap.Error(err))
	}
	defer func() { _ = redisClient.Close() }()

	if err := ensureStrategyTemplate(db); err != nil {
		logger.Fatal("ensure strategy template", zap.Error(err))
	}

	hub := saasws.NewHub(db, redisClient, logger)
	manager := instance.NewManager(db, redisClient, logger, nil, hub)
	if err := manager.RestoreRunning(context.Background()); err != nil {
		logger.Fatal("restore running instances", zap.Error(err))
	}

	evolutionEngine := ga.NewEvolutionEngine(db, ga.NewSigbalanceEvolvable())
	epochService := epoch.NewService(db, evolutionEngine, logger)
	router := api.NewRouter(api.RouterDeps{
		DB:              db,
		Redis:           redisClient,
		AppRole:         cfg.AppRole,
		InstanceManager: manager,
		EpochService:    epochService,
		WebSocketHub:    hub,
		FrontendDist:    "web-frontend/dist",
	})

	scheduler := cron.NewScheduler(manager, logger)
	runCtx, stopRun := context.WithCancel(context.Background())
	defer stopRun()
	go scheduler.Start(runCtx)

	server := &http.Server{
		Addr:         cfg.Server.Address(),
		Handler:      router,
		ReadTimeout:  time.Duration(cfg.Server.ReadTimeoutSeconds) * time.Second,
		WriteTimeout: time.Duration(cfg.Server.WriteTimeoutSeconds) * time.Second,
		IdleTimeout:  time.Duration(cfg.Server.IdleTimeoutSeconds) * time.Second,
	}

	serverErrCh := make(chan error, 1)
	go func() {
		logger.Info("start saas server", zap.String("addr", server.Addr), zap.String("app_role", string(cfg.AppRole)))
		if err := server.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			serverErrCh <- err
		}
	}()

	sigCtx, stopSignals := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stopSignals()

	select {
	case <-sigCtx.Done():
		logger.Info("shutdown signal received")
	case err := <-serverErrCh:
		logger.Fatal("http server crashed", zap.Error(err))
	}

	stopRun()

	shutdownCtx, cancel := context.WithTimeout(context.Background(), shutdownTimeout)
	defer cancel()

	if err := server.Shutdown(shutdownCtx); err != nil {
		logger.Warn("shutdown http server", zap.Error(err))
	}

	scheduler.Wait()
	hub.Close()
	logger.Info("shutdown complete")
}

func ensureStrategyTemplate(db *store.DB) error {
	for _, manifest := range []strategy.Manifest{
		sigbalance.Manifest,
		trendvol.Manifest,
		hkipo.Manifest,
	} {
		if err := ensureOneStrategyTemplate(db, manifest); err != nil {
			return err
		}
	}
	return nil
}

func ensureOneStrategyTemplate(db *store.DB, manifest strategy.Manifest) error {
	manifestBytes, err := json.Marshal(manifest)
	if err != nil {
		return fmt.Errorf("marshal strategy manifest: %w", err)
	}

	template := store.StrategyTemplate{
		StrategyID: manifest.StrategyID,
		Name:       manifest.Name,
		Version:    manifest.Version,
		IsSpot:     manifest.IsSpot,
		Manifest:   manifestBytes,
	}

	var existing store.StrategyTemplate
	tx := db.Where("strategy_id = ? AND version = ?", template.StrategyID, template.Version).First(&existing)
	if tx.Error == nil {
		return db.Model(&existing).Updates(map[string]any{
			"name":     template.Name,
			"is_spot":  template.IsSpot,
			"manifest": template.Manifest,
		}).Error
	}
	if !errors.Is(tx.Error, gorm.ErrRecordNotFound) {
		return tx.Error
	}
	return db.Create(&template).Error
}
