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
	"quantsaas/internal/strategies/sigbalance"

	"github.com/gin-gonic/gin"
)

type BacktestHandler struct {
	db      *store.DB
	counter atomic.Uint64
	runs    sync.Map
}

type backtestRun struct {
	ID        string            `json:"id"`
	Status    string            `json:"status"`
	CreatedAt time.Time         `json:"created_at"`
	Error     string            `json:"error,omitempty"`
	Result    *backtest.Metrics `json:"result,omitempty"`
}

type createBacktestRequest struct {
	StrategyID  string            `json:"strategy_id"`
	Symbol      string            `json:"symbol"`
	ParamPack   json.RawMessage   `json:"param_pack"`
	SpawnPoint  *quant.SpawnPoint `json:"spawn_point,omitempty"`
	UseChampion bool              `json:"use_champion,omitempty"`
}

func NewBacktestHandler(db *store.DB) *BacktestHandler {
	return &BacktestHandler{db: db}
}

func (h *BacktestHandler) Create(c *gin.Context) {
	var req createBacktestRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}
	if req.StrategyID == "" {
		req.StrategyID = sigbalance.StrategyID
	}
	if req.Symbol == "" {
		req.Symbol = "BTCUSDT"
	}

	runID := strconv.FormatUint(h.counter.Add(1), 10)
	run := backtestRun{
		ID:        runID,
		Status:    "running",
		CreatedAt: time.Now().UTC(),
	}
	h.runs.Store(runID, run)

	params, err := h.resolveParams(c.Request.Context(), req)
	if err != nil {
		run.Status = "failed"
		run.Error = err.Error()
		h.runs.Store(runID, run)
		c.JSON(http.StatusBadRequest, run)
		return
	}

	bars, err := h.loadBars(c.Request.Context(), req.Symbol)
	if err != nil {
		run.Status = "failed"
		run.Error = err.Error()
		h.runs.Store(runID, run)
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

	metrics, err := backtest.RunSigbalanceBacktest(c.Request.Context(), bars, bars[0].OpenTime, params, 0.000001, 0.000001)
	if err != nil {
		run.Status = "failed"
		run.Error = err.Error()
		h.runs.Store(runID, run)
		c.JSON(http.StatusInternalServerError, run)
		return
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

func (h *BacktestHandler) resolveParams(ctx context.Context, req createBacktestRequest) (sigbalance.Params, error) {
	if req.StrategyID != sigbalance.StrategyID {
		return sigbalance.Params{}, errors.New("unsupported strategy")
	}

	if len(req.ParamPack) > 0 && string(req.ParamPack) != "null" {
		params, err := sigbalance.DecodeParams(req.ParamPack)
		if err != nil {
			return sigbalance.Params{}, err
		}
		if req.SpawnPoint != nil {
			params.SpawnPoint = *req.SpawnPoint
		}
		return params, nil
	}

	if req.UseChampion {
		var champion store.GeneRecord
		err := h.db.WithContext(ctx).
			Where("strategy_id = ? AND role = ?", sigbalance.StrategyID, store.GeneRoleChampion).
			Order("activated_at DESC, id DESC").
			First(&champion).Error
		if err == nil {
			params, decodeErr := sigbalance.DecodeParams(champion.ParamPack)
			if decodeErr == nil {
				if req.SpawnPoint != nil {
					params.SpawnPoint = *req.SpawnPoint
				}
				return params, nil
			}
		}
	}

	params := sigbalance.DefaultParams()
	if req.SpawnPoint != nil {
		params.SpawnPoint = *req.SpawnPoint
	}
	return params, nil
}

func (h *BacktestHandler) loadBars(ctx context.Context, symbol string) ([]quant.Bar, error) {
	var rows []store.KLine
	if err := h.db.WithContext(ctx).
		Where("symbol = ? AND interval = ?", strings.TrimSpace(symbol), "1d").
		Order("open_time ASC").
		Find(&rows).Error; err != nil {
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
