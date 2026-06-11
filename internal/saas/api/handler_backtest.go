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
	ParamPack   json.RawMessage   `json:"param_pack"`
	GenomeID    *uint             `json:"genome_id,omitempty"`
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
		applyInstanceSpawnPoint(&params, *inst)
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

func (h *BacktestHandler) resolveParams(ctx context.Context, req createBacktestRequest, inst *store.StrategyInstance) (sigbalance.Params, error) {
	if req.StrategyID != sigbalance.StrategyID {
		return sigbalance.Params{}, errors.New("unsupported strategy")
	}

	if req.GenomeID != nil {
		params, err := h.loadGeneParams(ctx, *req.GenomeID, req.StrategyID)
		if err != nil {
			return sigbalance.Params{}, err
		}
		if req.SpawnPoint != nil {
			params.SpawnPoint = *req.SpawnPoint
		}
		return params, nil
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
		if inst != nil && inst.ActiveGeneID != nil {
			params, err := h.loadGeneParams(ctx, *inst.ActiveGeneID, req.StrategyID)
			if err != nil {
				return sigbalance.Params{}, err
			}
			if req.SpawnPoint != nil {
				params.SpawnPoint = *req.SpawnPoint
			}
			return params, nil
		}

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

func (h *BacktestHandler) loadBacktestInstance(ctx context.Context, userID uint, instanceID uint) (*store.StrategyInstance, error) {
	if instanceID == 0 {
		return nil, nil
	}
	var inst store.StrategyInstance
	err := h.db.WithContext(ctx).
		Preload("Template").
		Where("id = ? AND user_id = ?", instanceID, userID).
		First(&inst).Error
	if err != nil {
		return nil, err
	}
	return &inst, nil
}

func (h *BacktestHandler) loadGeneParams(ctx context.Context, geneID uint, strategyID string) (sigbalance.Params, error) {
	var gene store.GeneRecord
	err := h.db.WithContext(ctx).
		Where("id = ? AND strategy_id = ?", geneID, strategyID).
		First(&gene).Error
	if err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return sigbalance.Params{}, errors.New("genome not found")
		}
		return sigbalance.Params{}, err
	}
	return sigbalance.DecodeParams(gene.ParamPack)
}

func applyInstanceSpawnPoint(params *sigbalance.Params, inst store.StrategyInstance) {
	params.SpawnPoint.Policy.InitialCapitalUSDT = inst.CapitalQuotaUSDT
	params.SpawnPoint.Policy.MonthlyInjectUSDT = inst.MonthlyInjectUSDT
	params.SpawnPoint.Policy.ColdSealedBTC = inst.ColdSealedBTC
	if params.SpawnPoint.Risk.MinOrderUSDT <= 0 {
		params.SpawnPoint.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
	}
}

func instanceIDPointer(inst *store.StrategyInstance) *uint {
	if inst == nil {
		return nil
	}
	id := inst.ID
	return &id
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
