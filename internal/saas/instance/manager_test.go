package instance

import (
	"context"
	"encoding/json"
	"math"
	"path/filepath"
	"testing"
	"time"

	"quantsaas/internal/protocol"
	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/sigbalance"

	"go.uber.org/zap"
)

func TestManagerTickRunsSigbalanceStepAndQueuesSpotExecution(t *testing.T) {
	ctx := context.Background()
	db := newInstanceTestDB(t)
	dispatcher := &recordingDispatcher{}
	manager := NewManager(db, nil, zap.NewNop(), nil, dispatcher)

	user := store.User{
		Email:        "instance-test@example.com",
		PasswordHash: "hash",
		Role:         "user",
		IsActive:     true,
	}
	if err := db.Create(&user).Error; err != nil {
		t.Fatalf("seed user: %v", err)
	}
	template := store.StrategyTemplate{
		StrategyID: sigbalance.StrategyID,
		Name:       sigbalance.StrategyName,
		Version:    sigbalance.Version,
		IsSpot:     true,
		Manifest:   []byte(`{}`),
	}
	if err := db.Create(&template).Error; err != nil {
		t.Fatalf("seed strategy template: %v", err)
	}

	inst, err := manager.CreateInstance(ctx, CreateInstanceRequest{
		UserID:            user.ID,
		TemplateID:        template.ID,
		Name:              "BTC spot pilot",
		Symbol:            "BTCUSDT",
		CapitalQuotaUSDT:  1000,
		MonthlyInjectUSDT: 100,
	})
	if err != nil {
		t.Fatalf("create instance: %v", err)
	}

	params := sigbalance.DefaultParams()
	params.Chromosome.MacroBaseOrderPct = 0.10
	params.Chromosome.MacroCadenceDays = 3
	params.Chromosome.MacroMaxIdleDays = 7
	params.Chromosome.SignalWeightMeanRev = 0
	params.Chromosome.SignalWeightTrend = 0
	params.Chromosome.SignalWeightAccel = 0
	params.Chromosome.Gamma = 0
	params.SpawnPoint.Risk.MinOrderUSDT = 10.1
	rawParams, err := sigbalance.EncodeParams(params)
	if err != nil {
		t.Fatalf("encode champion params: %v", err)
	}
	activatedAt := time.Date(2025, time.January, 1, 0, 0, 0, 0, time.UTC)
	if err := db.Create(&store.GeneRecord{
		StrategyID:  sigbalance.StrategyID,
		Role:        store.GeneRoleChampion,
		ParamPack:   rawParams,
		ActivatedAt: &activatedAt,
	}).Error; err != nil {
		t.Fatalf("seed champion params: %v", err)
	}

	const closePrice = 100000.0
	if err := db.Model(&store.PortfolioState{}).
		Where("instance_id = ?", inst.ID).
		Updates(map[string]any{
			"usdt_balance": 1000.0,
			"float_btc":    0.01,
			"total_equity": 2000.0,
		}).Error; err != nil {
		t.Fatalf("seed portfolio state: %v", err)
	}
	if err := db.Create(&store.SpotLot{
		InstanceID: inst.ID,
		LotType:    store.SpotLotTypeFloating,
		Amount:     0.01,
		CostPrice:  closePrice,
	}).Error; err != nil {
		t.Fatalf("seed floating lot: %v", err)
	}
	latestBarMS := seedDailyBars(t, db, inst.Symbol, 300, closePrice)

	if err := manager.Start(ctx, inst.ID); err != nil {
		t.Fatalf("start instance: %v", err)
	}
	if err := manager.Tick(ctx, inst.ID); err != nil {
		t.Fatalf("tick instance: %v", err)
	}

	var executions []store.SpotExecution
	if err := db.Where("instance_id = ?", inst.ID).Order("id ASC").Find(&executions).Error; err != nil {
		t.Fatalf("load executions: %v", err)
	}
	if len(executions) != 1 {
		t.Fatalf("expected one pending execution, got %d: %+v", len(executions), executions)
	}
	execution := executions[0]
	if execution.Status != store.ExecutionStatusPending ||
		execution.Action != "BUY" ||
		execution.Engine != "MACRO" ||
		execution.LotType != store.SpotLotTypeDeadStack ||
		execution.Symbol != inst.Symbol {
		t.Fatalf("unexpected execution %+v", execution)
	}
	if execution.RequestedAtMs != latestBarMS {
		t.Fatalf("expected requested_at_ms %d, got %d", latestBarMS, execution.RequestedAtMs)
	}
	if math.Abs(execution.AmountUSDT-200) > 0.000001 {
		t.Fatalf("expected macro order amount 200 USDT, got %.8f", execution.AmountUSDT)
	}

	if len(dispatcher.commands) != 1 {
		t.Fatalf("expected one dispatched command, got %d", len(dispatcher.commands))
	}
	firstCommand := dispatcher.commands[0]
	if firstCommand.ClientOrderID != execution.ClientOrderID ||
		firstCommand.InstanceID != inst.ID ||
		firstCommand.UserID != user.ID ||
		firstCommand.AmountUSDT != execution.AmountUSDT {
		t.Fatalf("dispatched command does not match pending execution: command=%+v execution=%+v", firstCommand, execution)
	}

	var portfolio store.PortfolioState
	if err := db.Where("instance_id = ?", inst.ID).First(&portfolio).Error; err != nil {
		t.Fatalf("load portfolio state: %v", err)
	}
	if portfolio.LastProcessedBarTime != latestBarMS {
		t.Fatalf("expected last processed bar %d, got %d", latestBarMS, portfolio.LastProcessedBarTime)
	}

	var runtimeRow store.RuntimeState
	if err := db.Where("instance_id = ?", inst.ID).First(&runtimeRow).Error; err != nil {
		t.Fatalf("load runtime state: %v", err)
	}
	var snapshot map[string]any
	if err := json.Unmarshal(runtimeRow.Snapshot, &snapshot); err != nil {
		t.Fatalf("decode runtime snapshot: %v", err)
	}
	if int64(snapshot["last_processed_bar_ms"].(float64)) != latestBarMS || int64(snapshot["decision_count"].(float64)) != 1 {
		t.Fatalf("unexpected runtime snapshot %+v", snapshot)
	}

	if err := manager.Tick(ctx, inst.ID); err != nil {
		t.Fatalf("second tick instance: %v", err)
	}
	var executionCount int64
	if err := db.Model(&store.SpotExecution{}).Where("instance_id = ?", inst.ID).Count(&executionCount).Error; err != nil {
		t.Fatalf("count executions: %v", err)
	}
	if executionCount != 1 {
		t.Fatalf("expected no duplicate execution on already processed bar, got %d", executionCount)
	}
	if len(dispatcher.commands) != 2 {
		t.Fatalf("expected second tick to retry the pending command, got %d commands", len(dispatcher.commands))
	}
	if dispatcher.commands[1].ClientOrderID != execution.ClientOrderID {
		t.Fatalf("expected retry of pending command %q, got %q", execution.ClientOrderID, dispatcher.commands[1].ClientOrderID)
	}
}

func TestManagerDeleteRestoreAndPermanentDeleteInstance(t *testing.T) {
	ctx := context.Background()
	db := newInstanceTestDB(t)
	manager := NewManager(db, nil, zap.NewNop(), nil, nil)

	user := store.User{
		Email:        "trash-instance@example.com",
		PasswordHash: "hash",
		Role:         "user",
		IsActive:     true,
	}
	if err := db.Create(&user).Error; err != nil {
		t.Fatalf("seed user: %v", err)
	}
	template := store.StrategyTemplate{
		StrategyID: sigbalance.StrategyID,
		Name:       sigbalance.StrategyName,
		Version:    sigbalance.Version,
		IsSpot:     true,
		Manifest:   []byte(`{}`),
	}
	if err := db.Create(&template).Error; err != nil {
		t.Fatalf("seed template: %v", err)
	}

	inst, err := manager.CreateInstance(ctx, CreateInstanceRequest{
		UserID:     user.ID,
		TemplateID: template.ID,
		Name:       "Trash me",
		Symbol:     "BTCUSDT",
	})
	if err != nil {
		t.Fatalf("create instance: %v", err)
	}
	if err := db.Create(&store.SpotLot{
		InstanceID: inst.ID,
		LotType:    store.SpotLotTypeFloating,
		Amount:     0.25,
		CostPrice:  100,
	}).Error; err != nil {
		t.Fatalf("seed lot: %v", err)
	}

	if err := manager.Start(ctx, inst.ID); err != nil {
		t.Fatalf("start instance: %v", err)
	}
	if err := manager.Delete(ctx, inst.ID); err != nil {
		t.Fatalf("delete instance: %v", err)
	}
	if _, ok := manager.active.Load(inst.ID); ok {
		t.Fatalf("expected trashed instance to be removed from active map")
	}

	var visibleCount int64
	if err := db.Model(&store.StrategyInstance{}).Where("id = ?", inst.ID).Count(&visibleCount).Error; err != nil {
		t.Fatalf("count visible instance: %v", err)
	}
	if visibleCount != 0 {
		t.Fatalf("expected trashed instance hidden from normal queries, got %d", visibleCount)
	}

	var trashed store.StrategyInstance
	if err := db.Unscoped().First(&trashed, inst.ID).Error; err != nil {
		t.Fatalf("load trashed instance: %v", err)
	}
	if !trashed.DeletedAt.Valid || trashed.Status != store.InstanceStatusStopped || trashed.StoppedAt == nil {
		t.Fatalf("unexpected trashed instance state: %+v", trashed)
	}

	var portfolioCount, runtimeCount, lotCount int64
	if err := db.Model(&store.PortfolioState{}).Where("instance_id = ?", inst.ID).Count(&portfolioCount).Error; err != nil {
		t.Fatalf("count portfolio: %v", err)
	}
	if err := db.Model(&store.RuntimeState{}).Where("instance_id = ?", inst.ID).Count(&runtimeCount).Error; err != nil {
		t.Fatalf("count runtime: %v", err)
	}
	if err := db.Model(&store.SpotLot{}).Where("instance_id = ?", inst.ID).Count(&lotCount).Error; err != nil {
		t.Fatalf("count lots: %v", err)
	}
	if portfolioCount != 1 || runtimeCount != 1 || lotCount != 1 {
		t.Fatalf("expected child state to remain visible while instance is trashed, portfolio=%d runtime=%d lots=%d", portfolioCount, runtimeCount, lotCount)
	}

	if err := manager.Restore(ctx, inst.ID); err != nil {
		t.Fatalf("restore instance: %v", err)
	}
	var restored store.StrategyInstance
	if err := db.First(&restored, inst.ID).Error; err != nil {
		t.Fatalf("load restored instance: %v", err)
	}
	if restored.DeletedAt.Valid || restored.Status != store.InstanceStatusStopped {
		t.Fatalf("unexpected restored state: %+v", restored)
	}

	if err := manager.Delete(ctx, inst.ID); err != nil {
		t.Fatalf("delete restored instance: %v", err)
	}
	if err := manager.PermanentDelete(ctx, inst.ID); err != nil {
		t.Fatalf("permanent delete instance: %v", err)
	}
	var remaining int64
	if err := db.Unscoped().Model(&store.StrategyInstance{}).Where("id = ?", inst.ID).Count(&remaining).Error; err != nil {
		t.Fatalf("count purged instance: %v", err)
	}
	if remaining != 0 {
		t.Fatalf("expected instance to be purged, got %d rows", remaining)
	}
}

type recordingDispatcher struct {
	commands []protocol.TradeCommand
}

func (d *recordingDispatcher) SendToAgent(_ context.Context, _ uint, cmd protocol.TradeCommand) error {
	d.commands = append(d.commands, cmd)
	return nil
}

func newInstanceTestDB(t *testing.T) *store.DB {
	t.Helper()

	dbPath := filepath.Join(t.TempDir(), "quantsaas.db")
	db, err := store.NewDB(saasconfig.DatabaseConfig{DSN: "sqlite://" + dbPath})
	if err != nil {
		t.Fatalf("open test db: %v", err)
	}
	t.Cleanup(func() {
		if err := db.Close(); err != nil {
			t.Fatalf("close test db: %v", err)
		}
	})
	return db
}

func seedDailyBars(t *testing.T, db *store.DB, symbol string, count int, closePrice float64) int64 {
	t.Helper()

	start := time.Date(2025, time.January, 1, 0, 0, 0, 0, time.UTC)
	bars := make([]store.KLine, 0, count)
	for i := 0; i < count; i++ {
		openTime := start.AddDate(0, 0, i).UnixMilli()
		bars = append(bars, store.KLine{
			Symbol:    symbol,
			Interval:  defaultBarInterval,
			OpenTime:  openTime,
			Open:      closePrice,
			High:      closePrice * 1.01,
			Low:       closePrice * 0.99,
			Close:     closePrice,
			Volume:    100,
			CloseTime: openTime + int64((24*time.Hour)/time.Millisecond) - 1,
		})
	}
	if err := db.Create(&bars).Error; err != nil {
		t.Fatalf("seed klines: %v", err)
	}
	return bars[len(bars)-1].OpenTime
}
