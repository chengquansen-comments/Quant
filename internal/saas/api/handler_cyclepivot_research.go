package api

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/cyclepivot"

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

const (
	cyclePivotResearchLotStep = 0.000001
	cyclePivotResearchLotMin  = 0.000001
)

type CyclePivotResearchHandler struct {
	db *store.DB
}

type cyclePivotResearchBacktestRequest struct {
	StrategyID string          `json:"strategy_id,omitempty"`
	Symbol     string          `json:"symbol"`
	Interval   string          `json:"interval"`
	FromMS     int64           `json:"from_ms,omitempty"`
	ToMS       int64           `json:"to_ms,omitempty"`
	ParamPack  json.RawMessage `json:"param_pack"`
}

type cyclePivotResearchBacktestResponse struct {
	Status      string            `json:"status"`
	StrategyID  string            `json:"strategy_id"`
	Symbol      string            `json:"symbol"`
	Interval    string            `json:"interval"`
	RowCount    int               `json:"row_count"`
	EvalStartMS int64             `json:"eval_start_ms"`
	StartTime   string            `json:"start_time,omitempty"`
	EndTime     string            `json:"end_time,omitempty"`
	Error       string            `json:"error,omitempty"`
	Result      *backtest.Metrics `json:"result,omitempty"`
}

type cyclePivotResearchOHLCRequest struct {
	Symbol   string `json:"symbol"`
	Interval string `json:"interval"`
	FromMS   int64  `json:"from_ms,omitempty"`
	ToMS     int64  `json:"to_ms,omitempty"`
}

type cyclePivotResearchOHLCBar struct {
	OpenTime int64   `json:"open_time"`
	Open     float64 `json:"open"`
	High     float64 `json:"high"`
	Low      float64 `json:"low"`
	Close    float64 `json:"close"`
}

type cyclePivotResearchOHLCResponse struct {
	Status    string                      `json:"status"`
	Symbol    string                      `json:"symbol"`
	Interval  string                      `json:"interval"`
	RowCount  int                         `json:"row_count"`
	StartTime string                      `json:"start_time,omitempty"`
	EndTime   string                      `json:"end_time,omitempty"`
	Error     string                      `json:"error,omitempty"`
	Bars      []cyclePivotResearchOHLCBar `json:"bars,omitempty"`
}

func NewCyclePivotResearchHandler(db *store.DB) *CyclePivotResearchHandler {
	return &CyclePivotResearchHandler{db: db}
}

func (h *CyclePivotResearchHandler) Backtest(c *gin.Context) {
	var req cyclePivotResearchBacktestRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}
	req = normalizeCyclePivotResearchBacktestRequest(req)
	if req.StrategyID != cyclepivot.StrategyID {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("unsupported strategy %q", req.StrategyID)})
		return
	}
	if req.FromMS > 0 && req.ToMS > 0 && req.ToMS < req.FromMS {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid backtest date range"})
		return
	}
	params, err := cyclepivot.DecodeParams(req.ParamPack)
	if err != nil {
		c.JSON(http.StatusBadRequest, cyclePivotResearchBacktestResponse{
			Status:     "failed",
			StrategyID: req.StrategyID,
			Symbol:     req.Symbol,
			Interval:   req.Interval,
			Error:      err.Error(),
		})
		return
	}
	window := backtestBarWindow{
		FromMS:     req.FromMS,
		ToMS:       req.ToMS,
		WarmupDays: defaultBacktestWarmupDays,
	}
	bars, err := h.loadOHLCBars(c.Request.Context(), req.Symbol, req.Interval, window)
	if err != nil {
		status := http.StatusInternalServerError
		if errors.Is(err, errInsufficientBacktestData) {
			status = http.StatusBadRequest
		}
		c.JSON(status, cyclePivotResearchBacktestResponse{
			Status:     "failed",
			StrategyID: req.StrategyID,
			Symbol:     req.Symbol,
			Interval:   req.Interval,
			Error:      err.Error(),
		})
		return
	}
	if len(bars) == 0 {
		c.JSON(http.StatusBadRequest, cyclePivotResearchBacktestResponse{
			Status:     "failed",
			StrategyID: req.StrategyID,
			Symbol:     req.Symbol,
			Interval:   req.Interval,
			Error:      "no historical bars available",
		})
		return
	}
	evalStartMS := backtestEvalStartMS(bars, window)
	metrics, err := backtest.RunCyclePivotBacktest(c.Request.Context(), bars, evalStartMS, params, cyclePivotResearchLotStep, cyclePivotResearchLotMin)
	if err != nil {
		c.JSON(http.StatusInternalServerError, cyclePivotResearchBacktestResponse{
			Status:     "failed",
			StrategyID: req.StrategyID,
			Symbol:     req.Symbol,
			Interval:   req.Interval,
			RowCount:   len(bars),
			Error:      err.Error(),
		})
		return
	}
	c.JSON(http.StatusOK, cyclePivotResearchBacktestResponse{
		Status:      "succeeded",
		StrategyID:  req.StrategyID,
		Symbol:      req.Symbol,
		Interval:    req.Interval,
		RowCount:    len(bars),
		EvalStartMS: evalStartMS,
		StartTime:   time.UnixMilli(bars[0].OpenTime).UTC().Format(time.RFC3339),
		EndTime:     time.UnixMilli(bars[len(bars)-1].OpenTime).UTC().Format(time.RFC3339),
		Result:      &metrics,
	})
}

func (h *CyclePivotResearchHandler) OHLCBars(c *gin.Context) {
	var req cyclePivotResearchOHLCRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}
	req.Symbol = strings.ToUpper(strings.TrimSpace(req.Symbol))
	if req.Symbol == "" {
		req.Symbol = "BTCUSDT"
	}
	req.Interval = strings.TrimSpace(req.Interval)
	if req.Interval == "" {
		req.Interval = "1d"
	}
	if req.FromMS > 0 && req.ToMS > 0 && req.ToMS < req.FromMS {
		c.JSON(http.StatusBadRequest, cyclePivotResearchOHLCResponse{
			Status:   "failed",
			Symbol:   req.Symbol,
			Interval: req.Interval,
			Error:    "invalid backtest date range",
		})
		return
	}
	window := backtestBarWindow{
		FromMS:     req.FromMS,
		ToMS:       req.ToMS,
		WarmupDays: defaultBacktestWarmupDays,
	}
	bars, err := h.loadOHLCBars(c.Request.Context(), req.Symbol, req.Interval, window)
	if err != nil {
		status := http.StatusInternalServerError
		if errors.Is(err, errInsufficientBacktestData) {
			status = http.StatusBadRequest
		}
		c.JSON(status, cyclePivotResearchOHLCResponse{
			Status:   "failed",
			Symbol:   req.Symbol,
			Interval: req.Interval,
			Error:    err.Error(),
		})
		return
	}
	rows := make([]cyclePivotResearchOHLCBar, 0, len(bars))
	for _, bar := range bars {
		rows = append(rows, cyclePivotResearchOHLCBar{
			OpenTime: bar.OpenTime,
			Open:     bar.Open,
			High:     bar.High,
			Low:      bar.Low,
			Close:    bar.Close,
		})
	}
	resp := cyclePivotResearchOHLCResponse{
		Status:   "succeeded",
		Symbol:   req.Symbol,
		Interval: req.Interval,
		RowCount: len(rows),
		Bars:     rows,
	}
	if len(bars) > 0 {
		resp.StartTime = time.UnixMilli(bars[0].OpenTime).UTC().Format(time.RFC3339)
		resp.EndTime = time.UnixMilli(bars[len(bars)-1].OpenTime).UTC().Format(time.RFC3339)
	}
	c.JSON(http.StatusOK, resp)
}

func normalizeCyclePivotResearchBacktestRequest(req cyclePivotResearchBacktestRequest) cyclePivotResearchBacktestRequest {
	req.StrategyID = strings.TrimSpace(req.StrategyID)
	if req.StrategyID == "" {
		req.StrategyID = cyclepivot.StrategyID
	}
	req.Symbol = strings.ToUpper(strings.TrimSpace(req.Symbol))
	if req.Symbol == "" {
		req.Symbol = "BTCUSDT"
	}
	req.Interval = strings.TrimSpace(req.Interval)
	if req.Interval == "" {
		req.Interval = "1d"
	}
	return req
}

func (h *CyclePivotResearchHandler) loadOHLCBars(ctx context.Context, symbol, interval string, window backtestBarWindow) ([]quant.Bar, error) {
	querySymbol := strings.TrimSpace(symbol)
	queryInterval := strings.TrimSpace(interval)
	baseQuery := func() *gorm.DB {
		return h.db.WithContext(ctx).
			Model(&store.KLine{}).
			Select("symbol", "interval", "open_time", "open", "high", "low", "close").
			Where("symbol = ? AND interval = ?", querySymbol, queryInterval)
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
		})
	}
	return bars, nil
}
