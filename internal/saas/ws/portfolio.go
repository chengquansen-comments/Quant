package ws

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"

	"quantsaas/internal/protocol"
	"quantsaas/internal/saas/store"

	"gorm.io/gorm"
	"gorm.io/gorm/clause"
)

func (h *Hub) processDeltaReport(ctx context.Context, userID uint, report protocol.DeltaReport) error {
	if report.ClientOrderID == "" {
		return h.applyInitialBalanceSnapshot(ctx, userID, report)
	}

	rawReport, err := json.Marshal(report)
	if err != nil {
		return fmt.Errorf("marshal delta report: %w", err)
	}

	return h.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		var execution store.SpotExecution
		if err := tx.Preload("Instance").
			Where("client_order_id = ?", report.ClientOrderID).
			First(&execution).Error; err != nil {
			return fmt.Errorf("load pending execution: %w", err)
		}
		if execution.Instance.UserID != userID {
			return errors.New("delta report does not belong to authenticated user")
		}

		var portfolio store.PortfolioState
		if err := tx.Where("instance_id = ?", execution.InstanceID).First(&portfolio).Error; err != nil {
			return fmt.Errorf("load portfolio state: %w", err)
		}

		var lots []store.SpotLot
		if err := tx.Where("instance_id = ?", execution.InstanceID).
			Order("created_at ASC, id ASC").
			Find(&lots).Error; err != nil {
			return fmt.Errorf("load spot lots: %w", err)
		}

		nowMS := time.Now().UnixMilli()
		if err := upsertAccountBalances(tx, userID, report.Balances, nowMS); err != nil {
			return err
		}
		usdtBalance, btcBalance := extractBalances(report.Balances)
		executionQty, executionPrice, executionFee, executionFeeAsset, executedAtMS := resolveExecutionFields(report.Execution, execution, nowMS)
		if executionQty <= 0 {
			executionQty = inferFilledQty(execution.Action, portfolio, usdtBalance, btcBalance)
		}

		status := store.ExecutionStatusFilled
		if report.Error != "" && report.Execution == nil {
			status = store.ExecutionStatusFailed
		}

		if err := tx.Model(&store.SpotExecution{}).
			Where("id = ?", execution.ID).
			Updates(map[string]any{
				"status":        status,
				"filled_at_ms":  executedAtMS,
				"qty_asset":     nonZeroFloat(execution.QtyAsset, executionQty),
				"raw_execution": rawReport,
			}).Error; err != nil {
			return fmt.Errorf("update spot execution: %w", err)
		}

		if status == store.ExecutionStatusFilled {
			updatedLots, err := applyFilledExecutionLots(tx, execution, lots, executionQty, executionPrice, executedAtMS)
			if err != nil {
				return err
			}
			lots = updatedLots
		}

		deadBTC, floatBTC := recalcBalancesFromLots(lots)
		totalEquity := portfolio.TotalEquity
		if executionPrice > 0 {
			totalEquity = usdtBalance + (deadBTC+floatBTC+portfolio.ColdSealedBTC)*executionPrice
		}

		if err := tx.Model(&store.PortfolioState{}).
			Where("instance_id = ?", execution.InstanceID).
			Updates(map[string]any{
				"usdt_balance":             usdtBalance,
				"dead_btc":                 deadBTC,
				"float_btc":                floatBTC,
				"total_equity":             totalEquity,
				"last_balance_synced_time": nowMS,
			}).Error; err != nil {
			return fmt.Errorf("update portfolio state: %w", err)
		}

		if status == store.ExecutionStatusFilled {
			record := store.TradeRecord{
				InstanceID:     execution.InstanceID,
				ClientOrderID:  execution.ClientOrderID,
				Action:         execution.Action,
				Engine:         execution.Engine,
				Symbol:         execution.Symbol,
				FilledQty:      executionQty,
				FilledPrice:    executionPrice,
				Fee:            executionFee,
				FeeAsset:       executionFeeAsset,
				ExecutedAtMs:   executedAtMS,
				ExecutionExtra: rawReport,
			}
			if err := tx.Create(&record).Error; err != nil {
				return fmt.Errorf("write trade record: %w", err)
			}
		}

		logRow := store.AuditLog{
			UserID:     &execution.Instance.UserID,
			InstanceID: &execution.InstanceID,
			EventType:  "agent.delta_report",
			Payload:    rawReport,
		}
		if status == store.ExecutionStatusFailed {
			logRow.EventType = "agent.delta_report.failed"
		}
		if err := tx.Create(&logRow).Error; err != nil {
			return fmt.Errorf("write audit log: %w", err)
		}

		return nil
	})
}

func (h *Hub) applyInitialBalanceSnapshot(ctx context.Context, userID uint, report protocol.DeltaReport) error {
	rawReport, err := json.Marshal(report)
	if err != nil {
		return fmt.Errorf("marshal snapshot delta report: %w", err)
	}
	usdtBalance, _ := extractBalances(report.Balances)
	nowMS := time.Now().UnixMilli()

	return h.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		if err := upsertAccountBalances(tx, userID, report.Balances, nowMS); err != nil {
			return err
		}

		var instances []store.StrategyInstance
		if err := tx.Where("user_id = ?", userID).Find(&instances).Error; err != nil {
			return fmt.Errorf("load user instances: %w", err)
		}
		for _, inst := range instances {
			if err := tx.Model(&store.PortfolioState{}).
				Where("instance_id = ?", inst.ID).
				Updates(map[string]any{
					"usdt_balance":             usdtBalance,
					"last_balance_synced_time": nowMS,
				}).Error; err != nil {
				return fmt.Errorf("update initial balance snapshot: %w", err)
			}
		}

		logRow := store.AuditLog{
			UserID:    &userID,
			EventType: "agent.delta_report.snapshot",
			Payload:   rawReport,
		}
		return tx.Create(&logRow).Error
	})
}

func upsertAccountBalances(tx *gorm.DB, userID uint, balances []protocol.Balance, syncedAtMS int64) error {
	for _, balance := range balances {
		asset := strings.ToUpper(strings.TrimSpace(balance.Asset))
		if asset == "" {
			continue
		}
		row := store.AccountBalance{
			UserID:         userID,
			Asset:          asset,
			Available:      balance.Available,
			Frozen:         balance.Frozen,
			LastSyncedAtMS: syncedAtMS,
		}
		if err := tx.Clauses(clause.OnConflict{
			Columns: []clause.Column{{Name: "user_id"}, {Name: "asset"}},
			DoUpdates: clause.AssignmentColumns([]string{
				"available",
				"frozen",
				"last_synced_at_ms",
				"updated_at",
			}),
		}).Create(&row).Error; err != nil {
			return fmt.Errorf("upsert account balance %s: %w", asset, err)
		}
	}
	return nil
}

func applyFilledExecutionLots(tx *gorm.DB, execution store.SpotExecution, lots []store.SpotLot, qty, price float64, executedAtMS int64) ([]store.SpotLot, error) {
	if qty <= 0 {
		return lots, nil
	}

	updated := append([]store.SpotLot(nil), lots...)
	executedAt := time.UnixMilli(executedAtMS).UTC()

	switch execution.Action {
	case "BUY":
		newLot := store.SpotLot{
			InstanceID:   execution.InstanceID,
			LotType:      execution.LotType,
			Amount:       qty,
			CostPrice:    price,
			IsColdSealed: execution.LotType == store.SpotLotTypeColdSealed,
			BaseModel: store.BaseModel{
				CreatedAt: executedAt,
				UpdatedAt: executedAt,
			},
		}
		if err := tx.Create(&newLot).Error; err != nil {
			return nil, fmt.Errorf("create filled buy lot: %w", err)
		}
		updated = append(updated, newLot)
	case "SELL":
		remaining := qty
		for i := range updated {
			if remaining <= 0 {
				break
			}
			lot := &updated[i]
			if lot.LotType != store.SpotLotTypeFloating || lot.Amount <= 0 {
				continue
			}
			take := minFloat(remaining, lot.Amount)
			lot.Amount -= take
			remaining -= take

			if lot.Amount <= 1e-12 {
				if err := tx.Delete(&store.SpotLot{}, lot.ID).Error; err != nil {
					return nil, fmt.Errorf("delete depleted floating lot: %w", err)
				}
				continue
			}
			if err := tx.Model(&store.SpotLot{}).Where("id = ?", lot.ID).Update("amount", lot.Amount).Error; err != nil {
				return nil, fmt.Errorf("update floating lot amount: %w", err)
			}
		}
		filtered := make([]store.SpotLot, 0, len(updated))
		for _, lot := range updated {
			if lot.Amount > 1e-12 {
				filtered = append(filtered, lot)
			}
		}
		updated = filtered
	}

	return updated, nil
}

func extractBalances(balances []protocol.Balance) (usdtTotal, btcTotal float64) {
	for _, balance := range balances {
		total := balance.Available + balance.Frozen
		switch balance.Asset {
		case "USDT":
			usdtTotal = total
		case "BTC":
			btcTotal = total
		}
	}
	return usdtTotal, btcTotal
}

func resolveExecutionFields(execution *protocol.Execution, row store.SpotExecution, fallbackMS int64) (qty, price, fee float64, feeAsset string, executedAtMS int64) {
	if execution != nil {
		qty = execution.FilledQty
		price = execution.FilledPrice
		fee = execution.Fee
		feeAsset = execution.FeeAsset
		executedAtMS = execution.ExecutedAtMS
	}
	if qty <= 0 && row.QtyAsset > 0 {
		qty = row.QtyAsset
	}
	if price <= 0 && qty > 0 && row.AmountUSDT > 0 {
		price = row.AmountUSDT / qty
	}
	if executedAtMS <= 0 {
		executedAtMS = fallbackMS
	}
	return qty, price, fee, feeAsset, executedAtMS
}

func inferFilledQty(action string, portfolio store.PortfolioState, usdtBalance, btcBalance float64) float64 {
	beforeBTC := portfolio.DeadBTC + portfolio.FloatBTC + portfolio.ColdSealedBTC
	switch action {
	case "BUY":
		if btcBalance > beforeBTC {
			return btcBalance - beforeBTC
		}
	case "SELL":
		if beforeBTC > btcBalance {
			return beforeBTC - btcBalance
		}
	}
	_ = usdtBalance
	return 0
}

func recalcBalancesFromLots(lots []store.SpotLot) (deadBTC, floatBTC float64) {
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

func nonZeroFloat(current, fallback float64) float64 {
	if current > 0 {
		return current
	}
	return fallback
}

func minFloat(a, b float64) float64 {
	if a < b {
		return a
	}
	return b
}
