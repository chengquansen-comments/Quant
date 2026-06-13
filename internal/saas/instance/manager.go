package instance

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"sort"
	"strings"
	"sync"
	"time"

	"quantsaas/internal/protocol"
	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/cyclebreak"
	"quantsaas/internal/strategies/cyclepivot"
	"quantsaas/internal/strategies/cyclesig"
	"quantsaas/internal/strategies/cyclesigdonchian"
	"quantsaas/internal/strategies/donchian"
	"quantsaas/internal/strategies/researchspot"
	"quantsaas/internal/strategies/sigbalance"
	"quantsaas/internal/strategies/trendvol"

	"github.com/redis/go-redis/v9"
	"go.uber.org/zap"
	"gorm.io/gorm"
)

const (
	defaultBarInterval = "1d"
	defaultBarLimit    = 2048
	championCacheTTL   = time.Hour
)

var (
	ErrAgentNotConnected   = errors.New("agent not connected")
	ErrUnsupportedStrategy = errors.New("unsupported strategy template")
	ErrTemplateInTrash     = errors.New("strategy template is in trash")
)

type CommandDispatcher interface {
	SendToAgent(ctx context.Context, userID uint, cmd protocol.TradeCommand) error
}

type MarketDataSource interface {
	LatestClosedBarTime(ctx context.Context, symbol, interval string) (int64, error)
	LoadRecentBars(ctx context.Context, symbol, interval string, limit int) ([]quant.Bar, error)
}

type CreateInstanceRequest struct {
	UserID            uint
	TemplateID        uint
	ActiveGeneID      *uint
	Name              string
	Symbol            string
	CapitalQuotaUSDT  float64
	MonthlyInjectUSDT float64
	ColdSealedBTC     float64
}

type Manager struct {
	db         *store.DB
	redis      *store.Redis
	logger     *zap.Logger
	marketData MarketDataSource
	dispatcher CommandDispatcher

	active   sync.Map
	inFlight sync.Map

	barInterval string
	barLimit    int
}

type noopDispatcher struct{}

type DBKLineSource struct {
	db *store.DB
}

func NewManager(db *store.DB, redis *store.Redis, logger *zap.Logger, marketData MarketDataSource, dispatcher CommandDispatcher) *Manager {
	if logger == nil {
		logger = zap.NewNop()
	}
	if marketData == nil {
		marketData = &DBKLineSource{db: db}
	}
	if dispatcher == nil {
		dispatcher = noopDispatcher{}
	}
	return &Manager{
		db:          db,
		redis:       redis,
		logger:      logger,
		marketData:  marketData,
		dispatcher:  dispatcher,
		barInterval: defaultBarInterval,
		barLimit:    defaultBarLimit,
	}
}

func (m *Manager) RestoreRunning(ctx context.Context) error {
	var instances []store.StrategyInstance
	if err := m.db.WithContext(ctx).
		Where("status = ?", store.InstanceStatusRunning).
		Find(&instances).Error; err != nil {
		return fmt.Errorf("load running instances: %w", err)
	}
	for _, inst := range instances {
		m.active.Store(inst.ID, struct{}{})
	}
	return nil
}

func (m *Manager) ActiveInstanceIDs() []uint {
	ids := make([]uint, 0)
	m.active.Range(func(key, _ any) bool {
		id, ok := key.(uint)
		if ok {
			ids = append(ids, id)
		}
		return true
	})
	sort.Slice(ids, func(i, j int) bool { return ids[i] < ids[j] })
	return ids
}

func (m *Manager) CreateInstance(ctx context.Context, req CreateInstanceRequest) (*store.StrategyInstance, error) {
	if m == nil || m.db == nil {
		return nil, errors.New("instance manager is not initialized")
	}

	var template store.StrategyTemplate
	if err := m.db.WithContext(ctx).First(&template, req.TemplateID).Error; err != nil {
		return nil, fmt.Errorf("load strategy template: %w", err)
	}
	if !template.IsSpot || !isSupportedSpotStrategy(template.StrategyID) {
		return nil, ErrUnsupportedStrategy
	}

	activeGeneID, err := m.resolveInitialActiveGeneID(ctx, template.StrategyID, req.ActiveGeneID)
	if err != nil {
		return nil, err
	}

	inst := &store.StrategyInstance{
		UserID:            req.UserID,
		TemplateID:        req.TemplateID,
		ActiveGeneID:      activeGeneID,
		Name:              strings.TrimSpace(req.Name),
		Symbol:            strings.TrimSpace(req.Symbol),
		Status:            store.InstanceStatusStopped,
		CapitalQuotaUSDT:  req.CapitalQuotaUSDT,
		MonthlyInjectUSDT: req.MonthlyInjectUSDT,
		ColdSealedBTC:     req.ColdSealedBTC,
	}
	if inst.Name == "" {
		inst.Name = inst.Symbol
	}

	if err := m.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		if err := tx.Create(inst).Error; err != nil {
			return err
		}
		portfolio := store.PortfolioState{
			InstanceID:    inst.ID,
			ColdSealedBTC: req.ColdSealedBTC,
		}
		if err := tx.Create(&portfolio).Error; err != nil {
			return err
		}
		runtimeState := store.RuntimeState{
			InstanceID: inst.ID,
			Snapshot:   []byte(`{}`),
		}
		return tx.Create(&runtimeState).Error
	}); err != nil {
		return nil, fmt.Errorf("create instance: %w", err)
	}

	return inst, nil
}

func (m *Manager) Start(ctx context.Context, instanceID uint) error {
	now := time.Now().UTC()
	if err := m.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		var inst store.StrategyInstance
		if err := tx.First(&inst, instanceID).Error; err != nil {
			return err
		}
		if inst.DeletedAt.Valid {
			return gorm.ErrRecordNotFound
		}

		if err := tx.Model(&store.StrategyInstance{}).
			Where("id = ?", instanceID).
			Updates(map[string]any{
				"status":     store.InstanceStatusRunning,
				"started_at": &now,
				"stopped_at": nil,
				"last_error": "",
			}).Error; err != nil {
			return err
		}

		var portfolio store.PortfolioState
		if err := tx.Unscoped().Where("instance_id = ?", instanceID).First(&portfolio).Error; err != nil {
			if !errors.Is(err, gorm.ErrRecordNotFound) {
				return err
			}
			if err := tx.Create(&store.PortfolioState{InstanceID: instanceID}).Error; err != nil {
				return err
			}
		} else if portfolio.DeletedAt.Valid {
			if err := tx.Unscoped().
				Model(&store.PortfolioState{}).
				Where("id = ?", portfolio.ID).
				Update("deleted_at", nil).Error; err != nil {
				return err
			}
		}

		var runtimeState store.RuntimeState
		if err := tx.Unscoped().Where("instance_id = ?", instanceID).First(&runtimeState).Error; err != nil {
			if !errors.Is(err, gorm.ErrRecordNotFound) {
				return err
			}
			if err := tx.Create(&store.RuntimeState{InstanceID: instanceID, Snapshot: []byte(`{}`)}).Error; err != nil {
				return err
			}
		} else if runtimeState.DeletedAt.Valid {
			if err := tx.Unscoped().
				Model(&store.RuntimeState{}).
				Where("id = ?", runtimeState.ID).
				Update("deleted_at", nil).Error; err != nil {
				return err
			}
		}

		if err := tx.Unscoped().
			Model(&store.SpotLot{}).
			Where("instance_id = ? AND deleted_at IS NOT NULL", instanceID).
			Update("deleted_at", nil).Error; err != nil {
			return err
		}
		if err := tx.Unscoped().
			Model(&store.InstanceBacktestSummary{}).
			Where("instance_id = ? AND deleted_at IS NOT NULL", instanceID).
			Update("deleted_at", nil).Error; err != nil {
			return err
		}
		return nil
	}); err != nil {
		return fmt.Errorf("start instance: %w", err)
	}

	m.active.Store(instanceID, struct{}{})
	return nil
}

func (m *Manager) Stop(ctx context.Context, instanceID uint) error {
	now := time.Now().UTC()
	if err := m.db.WithContext(ctx).
		Model(&store.StrategyInstance{}).
		Where("id = ?", instanceID).
		Updates(map[string]any{
			"status":     store.InstanceStatusStopped,
			"stopped_at": &now,
		}).Error; err != nil {
		return fmt.Errorf("stop instance: %w", err)
	}
	m.active.Delete(instanceID)
	return nil
}

func (m *Manager) Delete(ctx context.Context, instanceID uint) error {
	if err := m.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		now := time.Now().UTC()
		if err := tx.Model(&store.StrategyInstance{}).
			Where("id = ?", instanceID).
			Updates(map[string]any{
				"status":     store.InstanceStatusStopped,
				"stopped_at": &now,
			}).Error; err != nil {
			return err
		}
		return tx.Delete(&store.StrategyInstance{}, instanceID).Error
	}); err != nil {
		return fmt.Errorf("delete instance: %w", err)
	}

	m.active.Delete(instanceID)
	return nil
}

func (m *Manager) Restore(ctx context.Context, instanceID uint) error {
	if err := m.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		var inst store.StrategyInstance
		if err := tx.Unscoped().Preload("Template").First(&inst, instanceID).Error; err != nil {
			return err
		}
		if !inst.DeletedAt.Valid {
			return nil
		}
		if inst.Template.ID == 0 || inst.Template.DeletedAt.Valid {
			return ErrTemplateInTrash
		}

		now := time.Now().UTC()
		if err := tx.Unscoped().
			Model(&store.StrategyInstance{}).
			Where("id = ?", instanceID).
			Updates(map[string]any{
				"deleted_at": nil,
				"status":     store.InstanceStatusStopped,
				"stopped_at": &now,
				"last_error": "",
			}).Error; err != nil {
			return err
		}
		if err := tx.FirstOrCreate(&store.PortfolioState{}, store.PortfolioState{InstanceID: instanceID}).Error; err != nil {
			return err
		}
		if err := tx.FirstOrCreate(&store.RuntimeState{}, store.RuntimeState{InstanceID: instanceID, Snapshot: []byte(`{}`)}).Error; err != nil {
			return err
		}
		return nil
	}); err != nil {
		return fmt.Errorf("restore instance: %w", err)
	}

	m.active.Delete(instanceID)
	return nil
}

func (m *Manager) PermanentDelete(ctx context.Context, instanceID uint) error {
	if err := m.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		var inst store.StrategyInstance
		if err := tx.Unscoped().First(&inst, instanceID).Error; err != nil {
			return err
		}
		if !inst.DeletedAt.Valid {
			return errors.New("instance must be moved to trash before permanent deletion")
		}
		return purgeInstanceRows(tx, instanceID)
	}); err != nil {
		return fmt.Errorf("permanent delete instance: %w", err)
	}

	m.active.Delete(instanceID)
	return nil
}

func (m *Manager) Tick(ctx context.Context, instanceID uint) error {
	if _, ok := m.active.Load(instanceID); !ok {
		return nil
	}
	if _, loaded := m.inFlight.LoadOrStore(instanceID, struct{}{}); loaded {
		return nil
	}
	defer m.inFlight.Delete(instanceID)

	var inst store.StrategyInstance
	if err := m.db.WithContext(ctx).
		Preload("Template", func(db *gorm.DB) *gorm.DB { return db.Unscoped() }).
		First(&inst, instanceID).Error; err != nil {
		return fmt.Errorf("load instance: %w", err)
	}
	if inst.Status != store.InstanceStatusRunning {
		m.active.Delete(instanceID)
		return nil
	}
	if !isSupportedSpotStrategy(inst.Template.StrategyID) {
		return ErrUnsupportedStrategy
	}

	if err := m.retryPendingExecutions(ctx, inst); err != nil && !errors.Is(err, ErrAgentNotConnected) {
		m.logger.Warn("retry pending executions", zap.Uint("instance_id", inst.ID), zap.Error(err))
	}

	var portfolio store.PortfolioState
	if err := m.db.WithContext(ctx).Where("instance_id = ?", inst.ID).First(&portfolio).Error; err != nil {
		return fmt.Errorf("load portfolio state: %w", err)
	}

	latestBarMS, err := m.marketData.LatestClosedBarTime(ctx, inst.Symbol, m.barInterval)
	if err != nil {
		return fmt.Errorf("load latest closed bar: %w", err)
	}
	if latestBarMS <= portfolio.LastProcessedBarTime {
		return nil
	}

	var runtimeRow store.RuntimeState
	if err := m.db.WithContext(ctx).Where("instance_id = ?", inst.ID).First(&runtimeRow).Error; err != nil {
		return fmt.Errorf("load runtime state: %w", err)
	}

	params, err := m.loadInstanceParams(ctx, inst)
	if err != nil {
		return err
	}
	params, err = applyInstanceSpawnPointToParams(params, inst)
	if err != nil {
		return err
	}

	bars, err := m.marketData.LoadRecentBars(ctx, inst.Symbol, m.barInterval, m.barLimit)
	if err != nil {
		return fmt.Errorf("load recent bars: %w", err)
	}
	if len(bars) == 0 {
		return nil
	}

	var lotRows []store.SpotLot
	if err := m.db.WithContext(ctx).
		Where("instance_id = ?", inst.ID).
		Order("created_at ASC, id ASC").
		Find(&lotRows).Error; err != nil {
		return fmt.Errorf("load spot lots: %w", err)
	}

	runtimeSnapshot := decodeRuntimeSnapshot(runtimeRow.Snapshot)
	output, err := runSpotStrategyStep(inst.Template.StrategyID, quant.StrategyInput{
		InstanceID: inst.ID,
		Symbol:     inst.Symbol,
		Closes:     quant.ExtractCloses(bars),
		Timestamps: quant.ExtractTimestamps(bars),
		Portfolio: quant.PortfolioSnapshot{
			USDTBalance:   portfolio.USDTBalance,
			DeadBTC:       portfolio.DeadBTC,
			FloatBTC:      portfolio.FloatBTC,
			ColdSealedBTC: portfolio.ColdSealedBTC,
		},
		Lots:         toQuantLots(lotRows),
		RuntimeState: runtimeSnapshot,
		NowMS:        latestBarMS,
	}, params)
	if err != nil {
		return err
	}

	commands := make([]protocol.TradeCommand, 0, len(output.Orders))
	if err := m.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		snapshotBytes, err := json.Marshal(output.RuntimeStateNext)
		if err != nil {
			return err
		}
		if err := tx.Model(&store.RuntimeState{}).
			Where("instance_id = ?", inst.ID).
			Update("snapshot", snapshotBytes).Error; err != nil {
			return err
		}

		updatedLots, lotAuditLogs, err := applyLotTransitions(tx, inst, lotRows, output.LotTransitions, latestBarMS)
		if err != nil {
			return err
		}
		for _, logRow := range lotAuditLogs {
			if err := tx.Create(&logRow).Error; err != nil {
				return err
			}
		}

		executions, orderAuditLogs := buildPendingExecutions(inst, output.Orders, latestBarMS)
		for i := range executions {
			if err := tx.Create(&executions[i]).Error; err != nil {
				return err
			}
			commands = append(commands, protocol.TradeCommand{
				ClientOrderID: executions[i].ClientOrderID,
				InstanceID:    inst.ID,
				UserID:        inst.UserID,
				Symbol:        executions[i].Symbol,
				Action:        executions[i].Action,
				Engine:        executions[i].Engine,
				LotType:       executions[i].LotType,
				AmountUSDT:    executions[i].AmountUSDT,
				QtyAsset:      executions[i].QtyAsset,
				RequestedAtMS: executions[i].RequestedAtMs,
			})
		}
		for _, logRow := range orderAuditLogs {
			if err := tx.Create(&logRow).Error; err != nil {
				return err
			}
		}

		deadBTC, floatBTC := recalcLotBalances(updatedLots)
		lastClose := bars[len(bars)-1].Close
		totalEquity := portfolio.USDTBalance + (deadBTC+floatBTC+portfolio.ColdSealedBTC)*lastClose
		if err := tx.Model(&store.PortfolioState{}).
			Where("instance_id = ?", inst.ID).
			Updates(map[string]any{
				"dead_btc":                deadBTC,
				"float_btc":               floatBTC,
				"total_equity":            totalEquity,
				"last_processed_bar_time": latestBarMS,
			}).Error; err != nil {
			return err
		}

		return tx.Model(&store.StrategyInstance{}).
			Where("id = ?", inst.ID).
			Update("last_error", "").Error
	}); err != nil {
		_ = m.markInstanceError(ctx, inst.ID, err)
		return fmt.Errorf("tick transaction: %w", err)
	}

	for _, cmd := range commands {
		if err := m.dispatcher.SendToAgent(ctx, inst.UserID, cmd); err != nil {
			if errors.Is(err, ErrAgentNotConnected) {
				m.logger.Warn("agent offline; keep pending execution", zap.Uint("instance_id", inst.ID), zap.String("client_order_id", cmd.ClientOrderID))
				continue
			}
			m.logger.Warn("dispatch command", zap.Uint("instance_id", inst.ID), zap.String("client_order_id", cmd.ClientOrderID), zap.Error(err))
		}
	}

	return nil
}

func (m *Manager) retryPendingExecutions(ctx context.Context, inst store.StrategyInstance) error {
	var pending []store.SpotExecution
	if err := m.db.WithContext(ctx).
		Where("instance_id = ? AND status = ?", inst.ID, store.ExecutionStatusPending).
		Order("requested_at_ms ASC, id ASC").
		Find(&pending).Error; err != nil {
		return fmt.Errorf("load pending executions: %w", err)
	}
	for _, execution := range pending {
		err := m.dispatcher.SendToAgent(ctx, inst.UserID, protocol.TradeCommand{
			ClientOrderID: execution.ClientOrderID,
			InstanceID:    inst.ID,
			UserID:        inst.UserID,
			Symbol:        execution.Symbol,
			Action:        execution.Action,
			Engine:        execution.Engine,
			LotType:       execution.LotType,
			AmountUSDT:    execution.AmountUSDT,
			QtyAsset:      execution.QtyAsset,
			RequestedAtMS: execution.RequestedAtMs,
		})
		if err != nil {
			return err
		}
	}
	return nil
}

func (m *Manager) resolveInitialActiveGeneID(ctx context.Context, strategyID string, requested *uint) (*uint, error) {
	if requested != nil {
		var gene store.GeneRecord
		err := m.db.WithContext(ctx).
			Where("id = ? AND strategy_id = ?", *requested, strategyID).
			First(&gene).Error
		if err != nil {
			if errors.Is(err, gorm.ErrRecordNotFound) {
				return nil, errors.New("active gene not found")
			}
			return nil, fmt.Errorf("load active gene: %w", err)
		}
		id := gene.ID
		return &id, nil
	}

	var champion store.GeneRecord
	err := m.db.WithContext(ctx).
		Where("strategy_id = ? AND role = ?", strategyID, store.GeneRoleChampion).
		Order("activated_at DESC, id DESC").
		First(&champion).Error
	if errors.Is(err, gorm.ErrRecordNotFound) {
		return nil, nil
	}
	if err != nil {
		return nil, fmt.Errorf("load current champion gene: %w", err)
	}
	id := champion.ID
	return &id, nil
}

func (m *Manager) loadInstanceParams(ctx context.Context, inst store.StrategyInstance) (any, error) {
	if inst.ActiveGeneID == nil {
		return m.loadChampionParams(ctx, inst.Template.StrategyID)
	}
	if !isSupportedSpotStrategy(inst.Template.StrategyID) {
		return nil, ErrUnsupportedStrategy
	}

	var gene store.GeneRecord
	if err := m.db.WithContext(ctx).
		Where("id = ? AND strategy_id = ?", *inst.ActiveGeneID, inst.Template.StrategyID).
		First(&gene).Error; err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return nil, errors.New("bound active gene not found")
		}
		return nil, fmt.Errorf("load bound active gene: %w", err)
	}
	params, err := decodeStrategyParams(inst.Template.StrategyID, gene.ParamPack)
	if err != nil {
		return nil, fmt.Errorf("decode bound active gene: %w", err)
	}
	return params, nil
}

func (m *Manager) loadChampionParams(ctx context.Context, strategyID string) (any, error) {
	if !isSupportedSpotStrategy(strategyID) {
		return nil, ErrUnsupportedStrategy
	}

	cacheKey := "champion:" + strategyID
	if m.redis != nil {
		payload, err := m.redis.Get(ctx, cacheKey)
		if err == nil && payload != "" {
			params, decodeErr := decodeChampionCache(strategyID, []byte(payload))
			if decodeErr == nil {
				return params, nil
			}
		}
		if err != nil && !errors.Is(err, redis.Nil) {
			m.logger.Warn("read champion cache", zap.String("strategy_id", strategyID), zap.Error(err))
		}
	}

	var gene store.GeneRecord
	if err := m.db.WithContext(ctx).
		Where("strategy_id = ? AND role = ?", strategyID, store.GeneRoleChampion).
		Order("activated_at DESC, id DESC").
		First(&gene).Error; err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return defaultStrategyParams(strategyID), nil
		}
		return nil, fmt.Errorf("load champion gene: %w", err)
	}

	params, err := decodeStrategyParams(strategyID, gene.ParamPack)
	if err != nil {
		return defaultStrategyParams(strategyID), nil
	}

	if m.redis != nil {
		payload, marshalErr := json.Marshal(map[string]any{
			"id":           gene.ID,
			"strategy_id":  gene.StrategyID,
			"role":         gene.Role,
			"score_total":  gene.ScoreTotal,
			"max_drawdown": gene.MaxDrawdown,
			"param_pack":   json.RawMessage(gene.ParamPack),
			"created_at":   gene.CreatedAt,
			"activated_at": gene.ActivatedAt,
		})
		if marshalErr == nil {
			_ = m.redis.Set(context.Background(), cacheKey, payload, championCacheTTL)
		}
	}

	return params, nil
}

func isSupportedSpotStrategy(strategyID string) bool {
	switch strategyID {
	case sigbalance.StrategyID, cyclesig.StrategyID, cyclesigdonchian.StrategyID, cyclebreak.StrategyID, cyclepivot.StrategyID, trendvol.StrategyID, donchian.StrategyID:
		return true
	default:
		return researchspot.IsStrategyID(strategyID)
	}
}

func defaultStrategyParams(strategyID string) any {
	switch strategyID {
	case cyclesig.StrategyID:
		return cyclesig.DefaultParams()
	case cyclesigdonchian.StrategyID:
		return cyclesigdonchian.DefaultParams()
	case cyclebreak.StrategyID:
		return cyclebreak.DefaultParams()
	case cyclepivot.StrategyID:
		return cyclepivot.DefaultParams()
	case donchian.StrategyID:
		return donchian.DefaultParams()
	case trendvol.StrategyID:
		return trendvol.DefaultParams()
	default:
		if researchspot.IsStrategyID(strategyID) {
			return researchspot.DefaultTrendvolParams(strategyID)
		}
		return sigbalance.DefaultParams()
	}
}

func decodeStrategyParams(strategyID string, raw []byte) (any, error) {
	switch strategyID {
	case sigbalance.StrategyID:
		return sigbalance.DecodeParams(raw)
	case cyclesig.StrategyID:
		return cyclesig.DecodeParams(raw)
	case cyclesigdonchian.StrategyID:
		return cyclesigdonchian.DecodeParams(raw)
	case cyclebreak.StrategyID:
		return cyclebreak.DecodeParams(raw)
	case cyclepivot.StrategyID:
		return cyclepivot.DecodeParams(raw)
	case donchian.StrategyID:
		return donchian.DecodeParams(raw)
	case trendvol.StrategyID:
		return trendvol.DecodeParams(raw)
	default:
		if researchspot.IsStrategyID(strategyID) {
			return researchspot.DecodeTrendvolParams(strategyID, raw)
		}
		return nil, ErrUnsupportedStrategy
	}
}

func applyInstanceSpawnPointToParams(params any, inst store.StrategyInstance) (any, error) {
	apply := func(point *quant.SpawnPoint) {
		point.Policy.InitialCapitalUSDT = inst.CapitalQuotaUSDT
		point.Policy.MonthlyInjectUSDT = inst.MonthlyInjectUSDT
		point.Policy.ColdSealedBTC = inst.ColdSealedBTC
		if point.Risk.MinOrderUSDT <= 0 {
			point.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
		}
	}

	switch typed := params.(type) {
	case sigbalance.Params:
		apply(&typed.SpawnPoint)
		return typed, nil
	case cyclesig.Params:
		apply(&typed.SpawnPoint)
		return typed, nil
	case cyclesigdonchian.Params:
		apply(&typed.SpawnPoint)
		return typed, nil
	case cyclebreak.Params:
		apply(&typed.SpawnPoint)
		return typed, nil
	case cyclepivot.Params:
		apply(&typed.SpawnPoint)
		return typed, nil
	case donchian.Params:
		apply(&typed.SpawnPoint)
		return typed, nil
	case trendvol.Params:
		apply(&typed.SpawnPoint)
		return typed, nil
	default:
		return nil, ErrUnsupportedStrategy
	}
}

func runSpotStrategyStep(strategyID string, input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
	switch strategyID {
	case sigbalance.StrategyID:
		typed, ok := params.(sigbalance.Params)
		if !ok {
			return quant.StrategyOutput{}, ErrUnsupportedStrategy
		}
		return sigbalance.Step(input, typed), nil
	case cyclesig.StrategyID:
		typed, ok := params.(cyclesig.Params)
		if !ok {
			return quant.StrategyOutput{}, ErrUnsupportedStrategy
		}
		return cyclesig.Step(input, typed), nil
	case cyclesigdonchian.StrategyID:
		typed, ok := params.(cyclesigdonchian.Params)
		if !ok {
			return quant.StrategyOutput{}, ErrUnsupportedStrategy
		}
		return cyclesigdonchian.Step(input, typed), nil
	case cyclebreak.StrategyID:
		typed, ok := params.(cyclebreak.Params)
		if !ok {
			return quant.StrategyOutput{}, ErrUnsupportedStrategy
		}
		return cyclebreak.Step(input, typed), nil
	case cyclepivot.StrategyID:
		typed, ok := params.(cyclepivot.Params)
		if !ok {
			return quant.StrategyOutput{}, ErrUnsupportedStrategy
		}
		return cyclepivot.Step(input, typed), nil
	case donchian.StrategyID:
		typed, ok := params.(donchian.Params)
		if !ok {
			return quant.StrategyOutput{}, ErrUnsupportedStrategy
		}
		return donchian.Step(input, typed), nil
	case trendvol.StrategyID:
		typed, ok := params.(trendvol.Params)
		if !ok {
			return quant.StrategyOutput{}, ErrUnsupportedStrategy
		}
		return trendvol.Step(input, typed), nil
	default:
		if researchspot.IsStrategyID(strategyID) {
			typed, ok := params.(trendvol.Params)
			if !ok {
				return quant.StrategyOutput{}, ErrUnsupportedStrategy
			}
			return trendvol.Step(input, typed), nil
		}
		return quant.StrategyOutput{}, ErrUnsupportedStrategy
	}
}

func (m *Manager) markInstanceError(ctx context.Context, instanceID uint, cause error) error {
	message := cause.Error()
	return m.db.WithContext(ctx).
		Model(&store.StrategyInstance{}).
		Where("id = ?", instanceID).
		Updates(map[string]any{
			"status":     store.InstanceStatusError,
			"last_error": message,
		}).Error
}

func (s *DBKLineSource) LatestClosedBarTime(ctx context.Context, symbol, interval string) (int64, error) {
	var row store.KLine
	if err := s.db.WithContext(ctx).
		Where("symbol = ? AND interval = ?", symbol, interval).
		Order("open_time DESC").
		First(&row).Error; err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return 0, nil
		}
		return 0, err
	}
	return row.OpenTime, nil
}

func (s *DBKLineSource) LoadRecentBars(ctx context.Context, symbol, interval string, limit int) ([]quant.Bar, error) {
	query := s.db.WithContext(ctx).
		Where("symbol = ? AND interval = ?", symbol, interval).
		Order("open_time DESC")
	if limit > 0 {
		query = query.Limit(limit)
	}

	var rows []store.KLine
	if err := query.Find(&rows).Error; err != nil {
		return nil, err
	}

	bars := make([]quant.Bar, 0, len(rows))
	for i := len(rows) - 1; i >= 0; i-- {
		row := rows[i]
		bars = append(bars, quant.Bar{
			OpenTime: row.OpenTime,
			Open:     row.Open,
			High:     row.High,
			Low:      row.Low,
			Close:    row.Close,
			Volume:   row.Volume,
		})
	}
	return bars, nil
}

func (noopDispatcher) SendToAgent(_ context.Context, _ uint, _ protocol.TradeCommand) error {
	return ErrAgentNotConnected
}

func decodeRuntimeSnapshot(raw []byte) map[string]any {
	if len(raw) == 0 {
		return map[string]any{}
	}
	var snapshot map[string]any
	if err := json.Unmarshal(raw, &snapshot); err != nil {
		return map[string]any{}
	}
	return snapshot
}

func toQuantLots(rows []store.SpotLot) []quant.SpotLot {
	lots := make([]quant.SpotLot, 0, len(rows))
	for _, row := range rows {
		lots = append(lots, quant.SpotLot{
			LotType:      row.LotType,
			Amount:       row.Amount,
			CostPrice:    row.CostPrice,
			CreatedAt:    row.CreatedAt,
			IsColdSealed: row.IsColdSealed,
		})
	}
	return lots
}

func decodeChampionCache(strategyID string, raw []byte) (any, error) {
	type envelope struct {
		ParamPack json.RawMessage `json:"param_pack"`
	}
	var env envelope
	if err := json.Unmarshal(raw, &env); err == nil && len(env.ParamPack) > 0 {
		return decodeStrategyParams(strategyID, env.ParamPack)
	}
	return decodeStrategyParams(strategyID, raw)
}

func applyLotTransitions(tx *gorm.DB, inst store.StrategyInstance, lots []store.SpotLot, transitions []quant.LotTransitionIntent, atMS int64) ([]store.SpotLot, []store.AuditLog, error) {
	updated := append([]store.SpotLot(nil), lots...)
	logs := make([]store.AuditLog, 0, len(transitions))
	at := time.UnixMilli(atMS).UTC()

	for _, transition := range transitions {
		if transition.FromLotType != quant.SpotLotTypeDeadStack || transition.ToLotType != quant.SpotLotTypeFloating || transition.QtyBTC <= 0 {
			continue
		}

		remaining := transition.QtyBTC
		for i := range updated {
			if remaining <= 0 {
				break
			}
			lot := &updated[i]
			if lot.LotType != store.SpotLotTypeDeadStack || lot.IsColdSealed || lot.Amount <= 0 {
				continue
			}

			move := minFloat(lot.Amount, remaining)
			if move >= lot.Amount {
				lot.LotType = store.SpotLotTypeFloating
				lot.ReleasedAt = &at
				if err := tx.Model(&store.SpotLot{}).
					Where("id = ?", lot.ID).
					Updates(map[string]any{
						"lot_type":    store.SpotLotTypeFloating,
						"released_at": &at,
					}).Error; err != nil {
					return nil, nil, err
				}
			} else {
				lot.Amount -= move
				if err := tx.Model(&store.SpotLot{}).
					Where("id = ?", lot.ID).
					Update("amount", lot.Amount).Error; err != nil {
					return nil, nil, err
				}
				newLot := store.SpotLot{
					InstanceID:   inst.ID,
					LotType:      store.SpotLotTypeFloating,
					Amount:       move,
					CostPrice:    lot.CostPrice,
					IsColdSealed: false,
				}
				if err := tx.Create(&newLot).Error; err != nil {
					return nil, nil, err
				}
				updated = append(updated, newLot)
			}

			payload, _ := json.Marshal(transition)
			logs = append(logs, store.AuditLog{
				UserID:     &inst.UserID,
				InstanceID: &inst.ID,
				EventType:  "lot_transition.dead_to_floating",
				Payload:    payload,
			})
			remaining -= move
		}
	}

	return updated, logs, nil
}

func buildPendingExecutions(inst store.StrategyInstance, orders []quant.TradeIntent, ts int64) ([]store.SpotExecution, []store.AuditLog) {
	executions := make([]store.SpotExecution, 0, len(orders))
	logs := make([]store.AuditLog, 0, len(orders))

	for i, order := range orders {
		clientOrderID := fmt.Sprintf("inst%d-%s-%d", inst.ID, strings.ToLower(order.Engine), ts)
		if i > 0 {
			clientOrderID = fmt.Sprintf("%s-%d", clientOrderID, i)
		}

		execution := store.SpotExecution{
			InstanceID:    inst.ID,
			ClientOrderID: clientOrderID,
			Action:        order.Action,
			Engine:        order.Engine,
			Symbol:        inst.Symbol,
			LotType:       order.LotType,
			AmountUSDT:    order.AmountUSDT,
			QtyAsset:      order.QtyAsset,
			Status:        store.ExecutionStatusPending,
			RequestedAtMs: ts,
		}
		executions = append(executions, execution)

		payload, _ := json.Marshal(order)
		logs = append(logs, store.AuditLog{
			UserID:     &inst.UserID,
			InstanceID: &inst.ID,
			EventType:  "spot_execution.pending",
			Payload:    payload,
		})
	}

	return executions, logs
}

func recalcLotBalances(lots []store.SpotLot) (deadBTC, floatBTC float64) {
	for _, lot := range lots {
		switch lot.LotType {
		case store.SpotLotTypeDeadStack:
			if !lot.IsColdSealed {
				deadBTC += lot.Amount
			}
		case store.SpotLotTypeFloating:
			floatBTC += lot.Amount
		}
	}
	return deadBTC, floatBTC
}

func minFloat(a, b float64) float64 {
	if a < b {
		return a
	}
	return b
}

func purgeInstanceRows(tx *gorm.DB, instanceID uint) error {
	if err := tx.Unscoped().Delete(&store.PortfolioState{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Unscoped().Delete(&store.RuntimeState{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Unscoped().Delete(&store.SpotLot{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Unscoped().Delete(&store.SpotExecution{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Unscoped().Delete(&store.TradeRecord{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Unscoped().Delete(&store.InstanceBacktestSummary{}, "instance_id = ?", instanceID).Error; err != nil {
		return err
	}
	if err := tx.Model(&store.AuditLog{}).
		Where("instance_id = ?", instanceID).
		Update("instance_id", nil).Error; err != nil {
		return err
	}
	return tx.Unscoped().Delete(&store.StrategyInstance{}, instanceID).Error
}
