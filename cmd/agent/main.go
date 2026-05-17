package main

import (
	"context"
	"os/signal"
	"syscall"

	agentconfig "quantsaas/internal/agent/config"
	"quantsaas/internal/agent/exchange"
	agentws "quantsaas/internal/agent/ws"

	"go.uber.org/zap"
)

func main() {
	logger, _ := zap.NewProduction()
	defer func() { _ = logger.Sync() }()

	cfg, err := agentconfig.Load("config.agent.yaml")
	if err != nil {
		logger.Fatal("load agent config", zap.Error(err))
	}

	bitgetClient, err := exchange.NewBitgetClient(cfg.Exchange)
	if err != nil {
		logger.Fatal("init exchange client", zap.Error(err))
	}

	client := agentws.NewAgentClient(*cfg, bitgetClient, logger)
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	logger.Info("start local agent", zap.String("saas_url", cfg.SaaSURL), zap.String("exchange", cfg.Exchange.Name))
	client.Run(ctx)
	logger.Info("agent stopped")
}
