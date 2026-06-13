package api

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"quantsaas/internal/adapters/backtest"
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

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

type BacktestHandler struct {
	db      *store.DB
	counter atomic.Uint64
	runs    sync.Map
}

type backtestRun struct {
	ID         string            `json:"id"`
	Status     string            `json:"status"`
	InstanceID *uint             `json:"instance_id,omitempty"`
	StrategyID string            `json:"strategy_id"`
	Symbol     string            `json:"symbol"`
	CreatedAt  time.Time         `json:"created_at"`
	Error      string            `json:"error,omitempty"`
	Result     *backtest.Metrics `json:"result,omitempty"`
}

type createBacktestRequest struct {
	InstanceID  uint              `json:"instance_id,omitempty"`
	StrategyID  string            `json:"strategy_id"`
	Symbol      string            `json:"symbol"`
	Months      int               `json:"months,omitempty"`
	FromMS      int64             `json:"from_ms,omitempty"`
	ToMS        int64             `json:"to_ms,omitempty"`
	ParamPack   json.RawMessage   `json:"param_pack"`
	GenomeID    *uint             `json:"genome_id,omitempty"`
	SpawnPoint  *quant.SpawnPoint `json:"spawn_point,omitempty"`
	UseChampion bool              `json:"use_champion,omitempty"`
}

type backtestBarWindow struct {
	Months     int
	FromMS     int64
	ToMS       int64
	WarmupDays int
}

var errInsufficientBacktestData = errors.New("insufficient historical bars for requested backtest range")

const (
	defaultBacktestWarmupDays     = 1200
	maxBacktestStartDataGapMillis = int64(36 * time.Hour / time.Millisecond)
)

func NewBacktestHandler(db *store.DB) *BacktestHandler {
	return &BacktestHandler{db: db}
}

func (h *BacktestHandler) Create(c *gin.Context) {
	var req createBacktestRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}

	inst, err := h.loadBacktestInstance(c.Request.Context(), currentUserID(c), req.InstanceID)
	if err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			c.JSON(http.StatusNotFound, gin.H{"error": "instance not found"})
			return
		}
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	if inst != nil {
		req.StrategyID = inst.Template.StrategyID
		req.Symbol = inst.Symbol
	}
	req.StrategyID = strings.TrimSpace(req.StrategyID)
	if req.StrategyID == "" {
		req.StrategyID = sigbalance.StrategyID
	}
	if req.Symbol == "" {
		req.Symbol = "BTCUSDT"
	}

	runID := strconv.FormatUint(h.counter.Add(1), 10)
	run := backtestRun{
		ID:         runID,
		Status:     "running",
		InstanceID: instanceIDPointer(inst),
		StrategyID: req.StrategyID,
		Symbol:     req.Symbol,
		CreatedAt:  time.Now().UTC(),
	}
	h.runs.Store(runID, run)

	params, err := h.resolveParams(c.Request.Context(), req, inst)
	if err != nil {
		run.Status = "failed"
		run.Error = err.Error()
		h.runs.Store(runID, run)
		c.JSON(http.StatusBadRequest, run)
		return
	}
	if inst != nil {
		params, err = applyBacktestInstanceSpawnPoint(params, *inst)
		if err != nil {
			run.Status = "failed"
			run.Error = err.Error()
			h.runs.Store(runID, run)
			c.JSON(http.StatusBadRequest, run)
			return
		}
	}

	window, err := normalizeBacktestBarWindow(req)
	if err != nil {
		run.Status = "failed"
		run.Error = err.Error()
		h.runs.Store(runID, run)
		c.JSON(http.StatusBadRequest, run)
		return
	}

	bars, err := h.loadBars(c.Request.Context(), req.Symbol, window)
	if err != nil {
		run.Status = "failed"
		run.Error = err.Error()
		h.runs.Store(runID, run)
		if errors.Is(err, errInsufficientBacktestData) {
			c.JSON(http.StatusBadRequest, run)
			return
		}
		c.JSON(http.StatusInternalServerError, run)
		return
	}
	if len(bars) == 0 {
		run.Status = "failed"
		run.Error = "no historical bars available"
		h.runs.Store(runID, run)
		c.JSON(http.StatusBadRequest, run)
		return
	}

	metrics, err := runBacktestForStrategy(c.Request.Context(), req.StrategyID, bars, backtestEvalStartMS(bars, window), params)
	if err != nil {
		run.Status = "failed"
		run.Error = err.Error()
		h.runs.Store(runID, run)
		c.JSON(http.StatusInternalServerError, run)
		return
	}
	if inst != nil {
		if err := h.saveInstanceBacktestSummary(c.Request.Context(), *inst, runID, metrics); err != nil {
			run.Status = "failed"
			run.Error = err.Error()
			h.runs.Store(runID, run)
			c.JSON(http.StatusInternalServerError, run)
			return
		}
	}

	run.Status = "succeeded"
	run.Result = &metrics
	h.runs.Store(runID, run)
	c.JSON(http.StatusAccepted, run)
}

func (h *BacktestHandler) Get(c *gin.Context) {
	value, ok := h.runs.Load(c.Param("id"))
	if !ok {
		c.JSON(http.StatusNotFound, gin.H{"error": "backtest not found"})
		return
	}
	c.JSON(http.StatusOK, value)
}

func (h *BacktestHandler) resolveParams(ctx context.Context, req createBacktestRequest, inst *store.StrategyInstance) (any, error) {
	if req.GenomeID != nil {
		params, err := h.loadGeneParams(ctx, *req.GenomeID, req.StrategyID)
		if err != nil {
			return nil, err
		}
		return withBacktestSpawnPoint(params, req.SpawnPoint)
	}

	if len(req.ParamPack) > 0 && string(req.ParamPack) != "null" {
		params, err := decodeBacktestParams(req.StrategyID, req.ParamPack)
		if err != nil {
			return nil, err
		}
		return withBacktestSpawnPoint(params, req.SpawnPoint)
	}

	if req.UseChampion {
		if inst != nil && inst.ActiveGeneID != nil {
			params, err := h.loadGeneParams(ctx, *inst.ActiveGeneID, req.StrategyID)
			if err != nil {
				return nil, err
			}
			return withBacktestSpawnPoint(params, req.SpawnPoint)
		}

		var champion store.GeneRecord
		err := h.db.WithContext(ctx).
			Where("strategy_id = ? AND role = ?", req.StrategyID, store.GeneRoleChampion).
			Order("activated_at DESC, id DESC").
			First(&champion).Error
		if err == nil {
			params, decodeErr := decodeBacktestParams(req.StrategyID, champion.ParamPack)
			if decodeErr == nil {
				return withBacktestSpawnPoint(params, req.SpawnPoint)
			}
		}
	}

	params, err := defaultBacktestParams(req.StrategyID)
	if err != nil {
		return nil, err
	}
	return withBacktestSpawnPoint(params, req.SpawnPoint)
}

func (h *BacktestHandler) loadBacktestInstance(ctx context.Context, userID uint, instanceID uint) (*store.StrategyInstance, error) {
	if instanceID == 0 {
		return nil, nil
	}
	var inst store.StrategyInstance
	err := h.db.WithContext(ctx).
		Preload("Template", func(db *gorm.DB) *gorm.DB { return db.Unscoped() }).
		Where("id = ? AND user_id = ?", instanceID, userID).
		First(&inst).Error
	if err != nil {
		return nil, err
	}
	return &inst, nil
}

func (h *BacktestHandler) loadGeneParams(ctx context.Context, geneID uint, strategyID string) (any, error) {
	var gene store.GeneRecord
	err := h.db.WithContext(ctx).
		Where("id = ? AND strategy_id = ?", geneID, strategyID).
		First(&gene).Error
	if err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return nil, errors.New("genome not found")
		}
		return nil, err
	}
	return decodeBacktestParams(strategyID, gene.ParamPack)
}

func decodeBacktestParams(strategyID string, raw []byte) (any, error) {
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
		return nil, fmt.Errorf("unsupported strategy %q", strategyID)
	}
}

func defaultBacktestParams(strategyID string) (any, error) {
	switch strategyID {
	case sigbalance.StrategyID:
		return sigbalance.DefaultParams(), nil
	case cyclesig.StrategyID:
		return cyclesig.DefaultParams(), nil
	case cyclesigdonchian.StrategyID:
		return cyclesigdonchian.DefaultParams(), nil
	case cyclebreak.StrategyID:
		return cyclebreak.DefaultParams(), nil
	case cyclepivot.StrategyID:
		return cyclepivot.DefaultParams(), nil
	case donchian.StrategyID:
		return donchian.DefaultParams(), nil
	case trendvol.StrategyID:
		return trendvol.DefaultParams(), nil
	default:
		if researchspot.IsStrategyID(strategyID) {
			return researchspot.DefaultTrendvolParams(strategyID), nil
		}
		return nil, fmt.Errorf("unsupported strategy %q", strategyID)
	}
}

func withBacktestSpawnPoint(params any, spawn *quant.SpawnPoint) (any, error) {
	if spawn == nil {
		return params, nil
	}
	switch typed := params.(type) {
	case sigbalance.Params:
		typed.SpawnPoint = *spawn
		return typed, nil
	case cyclesig.Params:
		typed.SpawnPoint = *spawn
		return typed, nil
	case cyclesigdonchian.Params:
		typed.SpawnPoint = *spawn
		return typed, nil
	case cyclebreak.Params:
		typed.SpawnPoint = *spawn
		return typed, nil
	case cyclepivot.Params:
		typed.SpawnPoint = *spawn
		return typed, nil
	case donchian.Params:
		typed.SpawnPoint = *spawn
		return typed, nil
	case trendvol.Params:
		typed.SpawnPoint = *spawn
		return typed, nil
	default:
		return nil, errors.New("unsupported strategy params")
	}
}

func applyBacktestInstanceSpawnPoint(params any, inst store.StrategyInstance) (any, error) {
	spawn := func(point *quant.SpawnPoint) {
		point.Policy.InitialCapitalUSDT = inst.CapitalQuotaUSDT
		point.Policy.MonthlyInjectUSDT = inst.MonthlyInjectUSDT
		point.Policy.ColdSealedBTC = inst.ColdSealedBTC
		if point.Risk.MinOrderUSDT <= 0 {
			point.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
		}
	}
	switch typed := params.(type) {
	case sigbalance.Params:
		spawn(&typed.SpawnPoint)
		return typed, nil
	case cyclesig.Params:
		spawn(&typed.SpawnPoint)
		return typed, nil
	case cyclesigdonchian.Params:
		spawn(&typed.SpawnPoint)
		return typed, nil
	case cyclebreak.Params:
		spawn(&typed.SpawnPoint)
		return typed, nil
	case cyclepivot.Params:
		spawn(&typed.SpawnPoint)
		return typed, nil
	case donchian.Params:
		spawn(&typed.SpawnPoint)
		return typed, nil
	case trendvol.Params:
		spawn(&typed.SpawnPoint)
		return typed, nil
	default:
		return nil, errors.New("unsupported strategy params")
	}
}

func runBacktestForStrategy(ctx context.Context, strategyID string, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
	switch strategyID {
	case sigbalance.StrategyID:
		typed, ok := params.(sigbalance.Params)
		if !ok {
			return backtest.Metrics{}, errors.New("invalid sigbalance params")
		}
		return backtest.RunSigbalanceBacktest(ctx, bars, evalStartMS, typed, 0.000001, 0.000001)
	case cyclesig.StrategyID:
		typed, ok := params.(cyclesig.Params)
		if !ok {
			return backtest.Metrics{}, errors.New("invalid cyclesig params")
		}
		return backtest.RunCycleSigBacktest(ctx, bars, evalStartMS, typed, 0.000001, 0.000001)
	case cyclesigdonchian.StrategyID:
		typed, ok := params.(cyclesigdonchian.Params)
		if !ok {
			return backtest.Metrics{}, errors.New("invalid cyclesig donchian params")
		}
		return backtest.RunCycleSigDonchianBacktest(ctx, bars, evalStartMS, typed, 0.000001, 0.000001)
	case cyclebreak.StrategyID:
		typed, ok := params.(cyclebreak.Params)
		if !ok {
			return backtest.Metrics{}, errors.New("invalid cyclebreak params")
		}
		return backtest.RunCyclebreakBacktest(ctx, bars, evalStartMS, typed, 0.000001, 0.000001)
	case cyclepivot.StrategyID:
		typed, ok := params.(cyclepivot.Params)
		if !ok {
			return backtest.Metrics{}, errors.New("invalid cyclepivot params")
		}
		return backtest.RunCyclePivotBacktest(ctx, bars, evalStartMS, typed, 0.000001, 0.000001)
	case donchian.StrategyID:
		typed, ok := params.(donchian.Params)
		if !ok {
			return backtest.Metrics{}, errors.New("invalid donchian params")
		}
		return backtest.RunDonchianBacktest(ctx, bars, evalStartMS, typed, 0.000001, 0.000001)
	case trendvol.StrategyID:
		typed, ok := params.(trendvol.Params)
		if !ok {
			return backtest.Metrics{}, errors.New("invalid trendvol params")
		}
		return backtest.RunTrendvolBacktest(ctx, bars, evalStartMS, typed, 0.000001, 0.000001)
	default:
		if researchspot.IsStrategyID(strategyID) {
			typed, ok := params.(trendvol.Params)
			if !ok {
				return backtest.Metrics{}, errors.New("invalid research spot params")
			}
			return backtest.RunTrendvolBacktest(ctx, bars, evalStartMS, typed, 0.000001, 0.000001)
		}
		return backtest.Metrics{}, fmt.Errorf("unsupported strategy %q", strategyID)
	}
}

func instanceIDPointer(inst *store.StrategyInstance) *uint {
	if inst == nil {
		return nil
	}
	id := inst.ID
	return &id
}

func normalizeBacktestBarWindow(req createBacktestRequest) (backtestBarWindow, error) {
	window := backtestBarWindow{
		Months:     req.Months,
		FromMS:     req.FromMS,
		ToMS:       req.ToMS,
		WarmupDays: defaultBacktestWarmupDays,
	}
	if window.FromMS > 0 && window.ToMS > 0 && window.ToMS < window.FromMS {
		return backtestBarWindow{}, errors.New("invalid backtest date range")
	}
	return window, nil
}

func backtestEvalStartMS(bars []quant.Bar, window backtestBarWindow) int64 {
	if window.FromMS > 0 {
		return window.FromMS
	}
	if len(bars) == 0 {
		return 0
	}
	return bars[0].OpenTime
}

func (h *BacktestHandler) loadBars(ctx context.Context, symbol string, window backtestBarWindow) ([]quant.Bar, error) {
	querySymbol := strings.TrimSpace(symbol)
	baseQuery := func() *gorm.DB {
		return h.db.WithContext(ctx).
			Where("symbol = ? AND interval = ?", querySymbol, "1d")
	}
	query := baseQuery()
	if window.FromMS > 0 {
		fromMS := window.FromMS
		if window.WarmupDays > 0 {
			fromMS = time.UnixMilli(window.FromMS).UTC().AddDate(0, 0, -window.WarmupDays).UnixMilli()
		}
		query = query.Where("open_time >= ?", fromMS)
	}
	if window.ToMS > 0 {
		query = query.Where("open_time <= ?", window.ToMS)
	}
	if window.FromMS <= 0 && window.ToMS <= 0 && window.Months > 0 {
		var latest store.KLine
		if err := baseQuery().
			Order("open_time DESC").
			First(&latest).Error; err != nil {
			if errors.Is(err, gorm.ErrRecordNotFound) {
				return nil, nil
			}
			return nil, err
		}
		cutoff := time.UnixMilli(latest.OpenTime).UTC().AddDate(0, -window.Months, 0).UnixMilli()
		query = query.Where("open_time >= ?", cutoff)
	}

	var rows []store.KLine
	if err := query.Order("open_time ASC").Find(&rows).Error; err != nil {
		return nil, err
	}
	if err := validateBacktestBarCoverage(rows, window); err != nil {
		return nil, err
	}

	bars := make([]quant.Bar, 0, len(rows))
	for _, row := range rows {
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

func validateBacktestBarCoverage(rows []store.KLine, window backtestBarWindow) error {
	if window.FromMS <= 0 || len(rows) == 0 {
		return nil
	}
	for _, row := range rows {
		if row.OpenTime >= window.FromMS {
			if row.OpenTime-window.FromMS > maxBacktestStartDataGapMillis {
				return fmt.Errorf("%w: requested start=%s actual first bar=%s",
					errInsufficientBacktestData,
					formatBacktestDay(window.FromMS),
					formatBacktestDay(row.OpenTime),
				)
			}
			return nil
		}
	}
	return fmt.Errorf("%w: requested start=%s no bar at or after start",
		errInsufficientBacktestData,
		formatBacktestDay(window.FromMS),
	)
}

func formatBacktestDay(value int64) string {
	return time.UnixMilli(value).UTC().Format("2006-01-02")
}

func (h *BacktestHandler) saveInstanceBacktestSummary(ctx context.Context, inst store.StrategyInstance, runID string, metrics backtest.Metrics) error {
	evaluatedFromMS, evaluatedToMS := backtestTimeBounds(metrics)
	summary := store.InstanceBacktestSummary{
		InstanceID:           inst.ID,
		StrategyID:           inst.Template.StrategyID,
		Symbol:               inst.Symbol,
		Source:               "instance_backtest",
		RunID:                runID,
		FinalEquity:          metrics.FinalEquity,
		TotalInjected:        metrics.TotalInjected,
		ROI:                  metrics.ROI,
		AnnualizedROI:        annualizeROIByTime(metrics.ROI, evaluatedFromMS, evaluatedToMS),
		MaxDrawdown:          metrics.MaxDrawdown,
		AlphaROI:             metrics.AlphaROI,
		DCAROI:               metrics.DCABaseline.ROI,
		DCAMaxDrawdown:       metrics.DCABaseline.MaxDrawdown,
		AverageMonthlyROI:    metrics.AverageMonthlyROI,
		WorstMonthlyROI:      metrics.WorstMonthlyROI,
		MonthlyTargetHitRate: metrics.MonthlyTargetHitRate,
		DecisionCount:        metrics.DecisionCount,
		MonthCount:           metrics.MonthCount,
		EvaluatedFromMS:      evaluatedFromMS,
		EvaluatedToMS:        evaluatedToMS,
	}

	return h.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		var existing store.InstanceBacktestSummary
		err := tx.Where("instance_id = ?", inst.ID).First(&existing).Error
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return tx.Create(&summary).Error
		}
		if err != nil {
			return err
		}
		summary.ID = existing.ID
		summary.CreatedAt = existing.CreatedAt
		return tx.Save(&summary).Error
	})
}

func backtestTimeBounds(metrics backtest.Metrics) (int64, int64) {
	if len(metrics.EquityTimestamps) == 0 {
		return 0, 0
	}
	return metrics.EquityTimestamps[0], metrics.EquityTimestamps[len(metrics.EquityTimestamps)-1]
}
