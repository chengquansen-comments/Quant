package cron

import (
	"context"
	"sync"
	"time"

	"quantsaas/internal/saas/instance"

	"go.uber.org/zap"
)

type Scheduler struct {
	manager *instance.Manager
	logger  *zap.Logger
	every   time.Duration

	wg sync.WaitGroup
}

func NewScheduler(manager *instance.Manager, logger *zap.Logger) *Scheduler {
	if logger == nil {
		logger = zap.NewNop()
	}
	return &Scheduler{
		manager: manager,
		logger:  logger,
		every:   time.Minute,
	}
}

func (s *Scheduler) Start(ctx context.Context) {
	if s == nil || s.manager == nil {
		return
	}

	s.scanOnce(ctx)
	ticker := time.NewTicker(s.every)
	defer ticker.Stop()

	for {
		select {
		case <-ctx.Done():
			s.wg.Wait()
			return
		case <-ticker.C:
			s.scanOnce(ctx)
		}
	}
}

func (s *Scheduler) scanOnce(ctx context.Context) {
	for _, instanceID := range s.manager.ActiveInstanceIDs() {
		s.wg.Add(1)
		go func(id uint) {
			defer s.wg.Done()
			if err := s.manager.Tick(ctx, id); err != nil {
				s.logger.Warn("tick instance", zap.Uint("instance_id", id), zap.Error(err))
			}
		}(instanceID)
	}
}

func (s *Scheduler) Wait() {
	if s == nil {
		return
	}
	s.wg.Wait()
}
