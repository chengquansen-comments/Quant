package api

import (
	"encoding/json"
	"time"

	"quantsaas/internal/saas/store"
)

type templateView struct {
	ID                   uint            `json:"id"`
	StrategyID           string          `json:"strategy_id"`
	Name                 string          `json:"name"`
	Version              string          `json:"version"`
	IsSpot               bool            `json:"is_spot"`
	Manifest             json.RawMessage `json:"manifest"`
	CreatedAt            time.Time       `json:"created_at"`
	UpdatedAt            time.Time       `json:"updated_at"`
	DeletedAt            *time.Time      `json:"deleted_at,omitempty"`
	InstanceCount        int64           `json:"instance_count,omitempty"`
	TrashedInstanceCount int64           `json:"trashed_instance_count,omitempty"`
}

type instanceView struct {
	ID                uint                 `json:"id"`
	TemplateID        uint                 `json:"template_id"`
	ActiveGeneID      *uint                `json:"active_gene_id,omitempty"`
	Name              string               `json:"name"`
	Symbol            string               `json:"symbol"`
	Status            string               `json:"status"`
	CapitalQuotaUSDT  float64              `json:"capital_quota_usdt"`
	MonthlyInjectUSDT float64              `json:"monthly_inject_usdt"`
	ColdSealedBTC     float64              `json:"cold_sealed_btc"`
	LastError         string               `json:"last_error,omitempty"`
	CreatedAt         time.Time            `json:"created_at"`
	UpdatedAt         time.Time            `json:"updated_at"`
	DeletedAt         *time.Time           `json:"deleted_at,omitempty"`
	StartedAt         *time.Time           `json:"started_at,omitempty"`
	StoppedAt         *time.Time           `json:"stopped_at,omitempty"`
	Template          *templateView        `json:"template,omitempty"`
	BacktestSummary   *backtestSummaryView `json:"backtest_summary,omitempty"`
}

type backtestSummaryView struct {
	Source               string    `json:"source"`
	StrategyID           string    `json:"strategy_id"`
	Symbol               string    `json:"symbol,omitempty"`
	GeneID               *uint     `json:"gene_id,omitempty"`
	RunID                string    `json:"run_id,omitempty"`
	Window               string    `json:"window,omitempty"`
	FinalEquity          float64   `json:"final_equity"`
	TotalInjected        float64   `json:"total_injected"`
	ROI                  float64   `json:"roi"`
	AnnualizedROI        float64   `json:"annualized_roi"`
	MaxDrawdown          float64   `json:"max_drawdown"`
	AlphaROI             float64   `json:"alpha_roi"`
	DCAROI               float64   `json:"dca_roi"`
	DCAMaxDrawdown       float64   `json:"dca_max_drawdown"`
	AverageMonthlyROI    float64   `json:"average_monthly_roi"`
	WorstMonthlyROI      float64   `json:"worst_monthly_roi"`
	MonthlyTargetHitRate float64   `json:"monthly_target_hit_rate"`
	DecisionCount        int       `json:"decision_count"`
	MonthCount           int       `json:"month_count"`
	EvaluatedFromMS      int64     `json:"evaluated_from_ms"`
	EvaluatedToMS        int64     `json:"evaluated_to_ms"`
	UpdatedAt            time.Time `json:"updated_at"`
}

type portfolioView struct {
	InstanceID            uint    `json:"instance_id"`
	USDTBalance           float64 `json:"usdt_balance"`
	DeadBTC               float64 `json:"dead_btc"`
	FloatBTC              float64 `json:"float_btc"`
	ColdSealedBTC         float64 `json:"cold_sealed_btc"`
	TotalEquity           float64 `json:"total_equity"`
	LastProcessedBarTime  int64   `json:"last_processed_bar_time"`
	LastBalanceSyncedTime int64   `json:"last_balance_synced_time"`
}

type tradeRecordView struct {
	ID            uint      `json:"id"`
	InstanceID    uint      `json:"instance_id"`
	ClientOrderID string    `json:"client_order_id"`
	Action        string    `json:"action"`
	Engine        string    `json:"engine"`
	Symbol        string    `json:"symbol"`
	FilledQty     float64   `json:"filled_qty"`
	FilledPrice   float64   `json:"filled_price"`
	Fee           float64   `json:"fee"`
	FeeAsset      string    `json:"fee_asset"`
	ExecutedAtMS  int64     `json:"executed_at_ms"`
	CreatedAt     time.Time `json:"created_at"`
}

type spotLotView struct {
	ID            uint       `json:"id"`
	InstanceID    uint       `json:"instance_id"`
	LotType       string     `json:"lot_type"`
	Amount        float64    `json:"amount"`
	CostPrice     float64    `json:"cost_price"`
	IsColdSealed  bool       `json:"is_cold_sealed"`
	ReleasedAt    *time.Time `json:"released_at,omitempty"`
	ReleasedToLot *uint      `json:"released_to_lot,omitempty"`
	CreatedAt     time.Time  `json:"created_at"`
}

type accountBalanceView struct {
	Asset          string  `json:"asset"`
	Available      float64 `json:"available"`
	Frozen         float64 `json:"frozen"`
	Total          float64 `json:"total"`
	LastSyncedAtMS int64   `json:"last_synced_at_ms"`
}

func accountBalanceViews(rows []store.AccountBalance) []accountBalanceView {
	views := make([]accountBalanceView, 0, len(rows))
	for _, row := range rows {
		views = append(views, accountBalanceView{
			Asset:          row.Asset,
			Available:      row.Available,
			Frozen:         row.Frozen,
			Total:          row.Available + row.Frozen,
			LastSyncedAtMS: row.LastSyncedAtMS,
		})
	}
	return views
}

func templateViews(rows []store.StrategyTemplate) []templateView {
	views := make([]templateView, 0, len(rows))
	for _, row := range rows {
		views = append(views, templateToView(row))
	}
	return views
}

func templateToView(row store.StrategyTemplate) templateView {
	view := templateView{
		ID:         row.ID,
		StrategyID: row.StrategyID,
		Name:       row.Name,
		Version:    row.Version,
		IsSpot:     row.IsSpot,
		Manifest:   rawJSONObject(row.Manifest),
		CreatedAt:  row.CreatedAt,
		UpdatedAt:  row.UpdatedAt,
	}
	if row.DeletedAt.Valid {
		deletedAt := row.DeletedAt.Time
		view.DeletedAt = &deletedAt
	}
	return view
}

func instanceViews(rows []store.StrategyInstance) []instanceView {
	views := make([]instanceView, 0, len(rows))
	for _, row := range rows {
		views = append(views, instanceToView(row))
	}
	return views
}

func instanceToView(row store.StrategyInstance) instanceView {
	view := instanceView{
		ID:                row.ID,
		TemplateID:        row.TemplateID,
		ActiveGeneID:      row.ActiveGeneID,
		Name:              row.Name,
		Symbol:            row.Symbol,
		Status:            row.Status,
		CapitalQuotaUSDT:  row.CapitalQuotaUSDT,
		MonthlyInjectUSDT: row.MonthlyInjectUSDT,
		ColdSealedBTC:     row.ColdSealedBTC,
		LastError:         row.LastError,
		CreatedAt:         row.CreatedAt,
		UpdatedAt:         row.UpdatedAt,
		StartedAt:         row.StartedAt,
		StoppedAt:         row.StoppedAt,
	}
	if row.DeletedAt.Valid {
		deletedAt := row.DeletedAt.Time
		view.DeletedAt = &deletedAt
	}
	if row.TemplateID != 0 && row.Template.ID != 0 {
		template := templateToView(row.Template)
		view.Template = &template
	}
	if row.BacktestSummary != nil && row.BacktestSummary.ID != 0 {
		summary := instanceBacktestSummaryToView(*row.BacktestSummary)
		view.BacktestSummary = &summary
	}
	return view
}

func portfolioViews(rows []store.PortfolioState) []portfolioView {
	views := make([]portfolioView, 0, len(rows))
	for _, row := range rows {
		views = append(views, portfolioView{
			InstanceID:            row.InstanceID,
			USDTBalance:           row.USDTBalance,
			DeadBTC:               row.DeadBTC,
			FloatBTC:              row.FloatBTC,
			ColdSealedBTC:         row.ColdSealedBTC,
			TotalEquity:           row.TotalEquity,
			LastProcessedBarTime:  row.LastProcessedBarTime,
			LastBalanceSyncedTime: row.LastBalanceSyncedTime,
		})
	}
	return views
}

func tradeRecordViews(rows []store.TradeRecord) []tradeRecordView {
	views := make([]tradeRecordView, 0, len(rows))
	for _, row := range rows {
		views = append(views, tradeRecordView{
			ID:            row.ID,
			InstanceID:    row.InstanceID,
			ClientOrderID: row.ClientOrderID,
			Action:        row.Action,
			Engine:        row.Engine,
			Symbol:        row.Symbol,
			FilledQty:     row.FilledQty,
			FilledPrice:   row.FilledPrice,
			Fee:           row.Fee,
			FeeAsset:      row.FeeAsset,
			ExecutedAtMS:  row.ExecutedAtMs,
			CreatedAt:     row.CreatedAt,
		})
	}
	return views
}

func spotLotViews(rows []store.SpotLot) []spotLotView {
	views := make([]spotLotView, 0, len(rows))
	for _, row := range rows {
		views = append(views, spotLotView{
			ID:            row.ID,
			InstanceID:    row.InstanceID,
			LotType:       row.LotType,
			Amount:        row.Amount,
			CostPrice:     row.CostPrice,
			IsColdSealed:  row.IsColdSealed,
			ReleasedAt:    row.ReleasedAt,
			ReleasedToLot: row.ReleasedToLot,
			CreatedAt:     row.CreatedAt,
		})
	}
	return views
}

func rawJSONObject(raw []byte) json.RawMessage {
	if len(raw) == 0 || string(raw) == "null" {
		return json.RawMessage(`{}`)
	}
	return json.RawMessage(raw)
}
