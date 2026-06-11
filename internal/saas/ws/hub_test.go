package ws

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"quantsaas/internal/protocol"
	"quantsaas/internal/saas/auth"
	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
	"github.com/gorilla/websocket"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
)

func TestHandleConnectionClosesUnauthenticatedSocket(t *testing.T) {
	hub := NewHub(newWSTestDB(t), nil, nil)
	server := newWSTestServer(hub)
	defer server.Close()
	defer hub.Close()

	conn := dialTestWS(t, server.URL)
	defer conn.Close()

	start := time.Now()
	_ = conn.SetReadDeadline(time.Now().Add(firstMessageTimeout + 3*time.Second))
	_, _, err := conn.ReadMessage()
	if err == nil {
		t.Fatal("expected unauthenticated websocket to be closed by server")
	}
	if elapsed := time.Since(start); elapsed < firstMessageTimeout-500*time.Millisecond {
		t.Fatalf("expected close after about %s, got %s", firstMessageTimeout, elapsed)
	}
}

func TestDeltaReportUpdatesPortfolioState(t *testing.T) {
	if err := auth.Configure("phase11-test-secret", time.Hour, "phase11-test"); err != nil {
		t.Fatalf("configure auth: %v", err)
	}

	db := newWSTestDB(t)
	userID, executionID, instanceID := seedDeltaReportFixture(t, db)
	hub := NewHub(db, nil, nil)
	server := newWSTestServer(hub)
	defer server.Close()
	defer hub.Close()

	token, err := auth.SignToken(userID, "user")
	if err != nil {
		t.Fatalf("sign token: %v", err)
	}

	conn := dialTestWS(t, server.URL)
	defer conn.Close()
	mustWriteWSMessage(t, conn, protocol.MessageTypeAuth, protocol.AuthMessage{Token: token})

	authResult := readAuthResult(t, conn)
	if !authResult.Success {
		t.Fatalf("expected websocket auth to succeed, error=%s", authResult.Error)
	}
	if !hub.IsConnected(userID) {
		t.Fatal("expected hub to register authenticated agent connection")
	}

	executedAt := time.Now().Add(-time.Second).UnixMilli()
	mustWriteWSMessage(t, conn, protocol.MessageTypeDeltaReport, protocol.DeltaReport{
		ClientOrderID: executionID,
		Execution: &protocol.Execution{
			ClientOrderID: executionID,
			Symbol:        "BTCUSDT",
			Action:        "BUY",
			FilledQty:     0.2,
			FilledPrice:   25000,
			Fee:           0.0002,
			FeeAsset:      "BTC",
			ExecutedAtMS:  executedAt,
		},
		Balances: []protocol.Balance{
			{Asset: "USDT", Available: 500},
			{Asset: "BTC", Available: 0.2},
			{Asset: "BGB", Available: 12.5, Frozen: 0.25},
		},
	})

	ack := readReportAck(t, conn)
	if ack.ClientOrderID != executionID {
		t.Fatalf("expected report ack for %s, got %s", executionID, ack.ClientOrderID)
	}

	var portfolio store.PortfolioState
	if err := db.Where("instance_id = ?", instanceID).First(&portfolio).Error; err != nil {
		t.Fatalf("load portfolio: %v", err)
	}
	if portfolio.USDTBalance != 500 {
		t.Fatalf("expected USDT balance to update to 500, got %.2f", portfolio.USDTBalance)
	}
	if portfolio.FloatBTC != 0.2 {
		t.Fatalf("expected float BTC to update to 0.2, got %.8f", portfolio.FloatBTC)
	}
	if portfolio.TotalEquity != 5500 {
		t.Fatalf("expected total equity to update to 5500, got %.2f", portfolio.TotalEquity)
	}

	var execution store.SpotExecution
	if err := db.Where("client_order_id = ?", executionID).First(&execution).Error; err != nil {
		t.Fatalf("load execution: %v", err)
	}
	if execution.Status != store.ExecutionStatusFilled {
		t.Fatalf("expected execution status filled, got %s", execution.Status)
	}

	var lots []store.SpotLot
	if err := db.Where("instance_id = ?", instanceID).Find(&lots).Error; err != nil {
		t.Fatalf("load lots: %v", err)
	}
	if len(lots) != 1 || lots[0].LotType != store.SpotLotTypeFloating || lots[0].Amount != 0.2 {
		t.Fatalf("expected one floating lot of 0.2 BTC, got %+v", lots)
	}

	var balances []store.AccountBalance
	if err := db.Where("user_id = ?", userID).Order("asset ASC").Find(&balances).Error; err != nil {
		t.Fatalf("load account balances: %v", err)
	}
	if len(balances) != 3 {
		t.Fatalf("expected three account balances, got %+v", balances)
	}
	bgb := findAccountBalance(balances, "BGB")
	if bgb == nil || bgb.Available != 12.5 || bgb.Frozen != 0.25 || bgb.LastSyncedAtMS == 0 {
		t.Fatalf("expected BGB account balance to be synced, got %+v", bgb)
	}
}

func TestInitialDeltaReportSyncsAllAccountBalances(t *testing.T) {
	db := newWSTestDB(t)
	userID, _, instanceID := seedDeltaReportFixture(t, db)
	hub := NewHub(db, nil, nil)
	defer hub.Close()

	if err := hub.processDeltaReport(context.Background(), userID, protocol.DeltaReport{
		Balances: []protocol.Balance{
			{Asset: "BGB", Available: 219.61685169},
			{Asset: "USDT", Available: 88.25, Frozen: 1.75},
		},
	}); err != nil {
		t.Fatalf("process initial delta report: %v", err)
	}

	var portfolio store.PortfolioState
	if err := db.Where("instance_id = ?", instanceID).First(&portfolio).Error; err != nil {
		t.Fatalf("load portfolio: %v", err)
	}
	if portfolio.USDTBalance != 90 {
		t.Fatalf("expected initial snapshot to update USDT balance to 90, got %.2f", portfolio.USDTBalance)
	}
	if portfolio.LastBalanceSyncedTime == 0 {
		t.Fatal("expected portfolio balance sync timestamp to be set")
	}

	var balances []store.AccountBalance
	if err := db.Where("user_id = ?", userID).Order("asset ASC").Find(&balances).Error; err != nil {
		t.Fatalf("load account balances: %v", err)
	}
	if len(balances) != 2 {
		t.Fatalf("expected two account balances, got %+v", balances)
	}
	bgb := findAccountBalance(balances, "BGB")
	if bgb == nil || bgb.Available != 219.61685169 || bgb.Frozen != 0 || bgb.LastSyncedAtMS == 0 {
		t.Fatalf("expected BGB account balance to be synced, got %+v", bgb)
	}
}

func newWSTestDB(t *testing.T) *store.DB {
	t.Helper()

	dsn := fmt.Sprintf("file:%s?mode=memory&cache=shared", strings.ReplaceAll(t.Name(), "/", "_"))
	gormDB, err := gorm.Open(sqlite.Dialector{DriverName: "sqlite", DSN: dsn}, &gorm.Config{})
	if err != nil {
		t.Fatalf("open sqlite db: %v", err)
	}
	for _, stmt := range []string{
		`CREATE TABLE users (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			created_at DATETIME,
			updated_at DATETIME,
			deleted_at DATETIME,
			email TEXT NOT NULL,
			password_hash TEXT NOT NULL,
			role TEXT,
			subscription_plan TEXT,
			instance_quota INTEGER,
			is_active NUMERIC
		)`,
		`CREATE TABLE strategy_templates (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			created_at DATETIME,
			updated_at DATETIME,
			deleted_at DATETIME,
			strategy_id TEXT NOT NULL,
			name TEXT NOT NULL,
			version TEXT NOT NULL,
			is_spot NUMERIC,
			manifest BLOB
		)`,
		`CREATE TABLE strategy_instances (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			created_at DATETIME,
			updated_at DATETIME,
			deleted_at DATETIME,
			user_id INTEGER NOT NULL,
			template_id INTEGER NOT NULL,
			name TEXT NOT NULL,
			symbol TEXT NOT NULL,
			status TEXT NOT NULL,
			capital_quota_usdt REAL,
			monthly_inject_usdt REAL,
			cold_sealed_btc REAL,
			last_error TEXT,
			started_at DATETIME,
			stopped_at DATETIME
		)`,
		`CREATE TABLE portfolio_states (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			created_at DATETIME,
			updated_at DATETIME,
			deleted_at DATETIME,
			instance_id INTEGER NOT NULL,
			usdt_balance REAL,
			dead_btc REAL,
			float_btc REAL,
			cold_sealed_btc REAL,
			total_equity REAL,
			last_processed_bar_time INTEGER,
			last_balance_synced_time INTEGER
		)`,
		`CREATE TABLE account_balances (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			created_at DATETIME,
			updated_at DATETIME,
			deleted_at DATETIME,
			user_id INTEGER NOT NULL,
			asset TEXT NOT NULL,
			available REAL,
			frozen REAL,
			last_synced_at_ms INTEGER,
			UNIQUE(user_id, asset)
		)`,
		`CREATE TABLE spot_executions (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			created_at DATETIME,
			updated_at DATETIME,
			deleted_at DATETIME,
			instance_id INTEGER NOT NULL,
			client_order_id TEXT NOT NULL,
			action TEXT NOT NULL,
			engine TEXT NOT NULL,
			symbol TEXT NOT NULL,
			lot_type TEXT NOT NULL,
			amount_usdt REAL,
			qty_asset REAL,
			status TEXT NOT NULL,
			requested_at_ms INTEGER,
			filled_at_ms INTEGER,
			raw_execution BLOB
		)`,
		`CREATE TABLE spot_lots (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			created_at DATETIME,
			updated_at DATETIME,
			deleted_at DATETIME,
			instance_id INTEGER NOT NULL,
			lot_type TEXT NOT NULL,
			amount REAL,
			cost_price REAL,
			is_cold_sealed NUMERIC,
			released_at DATETIME,
			released_to_lot INTEGER
		)`,
		`CREATE TABLE trade_records (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			created_at DATETIME,
			updated_at DATETIME,
			deleted_at DATETIME,
			instance_id INTEGER NOT NULL,
			client_order_id TEXT NOT NULL,
			action TEXT NOT NULL,
			engine TEXT NOT NULL,
			symbol TEXT NOT NULL,
			filled_qty REAL,
			filled_price REAL,
			fee REAL,
			fee_asset TEXT,
			executed_at_ms INTEGER,
			execution_extra BLOB
		)`,
		`CREATE TABLE audit_logs (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			created_at DATETIME,
			updated_at DATETIME,
			deleted_at DATETIME,
			user_id INTEGER,
			instance_id INTEGER,
			event_type TEXT NOT NULL,
			payload BLOB
		)`,
	} {
		if err := gormDB.Exec(stmt).Error; err != nil {
			t.Fatalf("create sqlite fixture schema: %v", err)
		}
	}
	return &store.DB{DB: gormDB}
}

func newWSTestServer(hub *Hub) *httptest.Server {
	gin.SetMode(gin.TestMode)
	router := gin.New()
	router.GET("/ws/agent", hub.HandleConnection)
	return httptest.NewServer(router)
}

func dialTestWS(t *testing.T, serverURL string) *websocket.Conn {
	t.Helper()

	wsURL := "ws" + strings.TrimPrefix(serverURL, "http") + "/ws/agent"
	conn, _, err := websocket.DefaultDialer.Dial(wsURL, nil)
	if err != nil {
		t.Fatalf("dial websocket: %v", err)
	}
	return conn
}

func mustWriteWSMessage(t *testing.T, conn *websocket.Conn, messageType string, payload any) {
	t.Helper()

	raw, err := json.Marshal(payload)
	if err != nil {
		t.Fatalf("marshal payload: %v", err)
	}
	if err := conn.WriteJSON(protocol.Message{
		Type:    messageType,
		Payload: raw,
	}); err != nil {
		t.Fatalf("write websocket message: %v", err)
	}
}

func readAuthResult(t *testing.T, conn *websocket.Conn) protocol.AuthResultMessage {
	t.Helper()

	_ = conn.SetReadDeadline(time.Now().Add(3 * time.Second))
	var message protocol.Message
	if err := conn.ReadJSON(&message); err != nil {
		t.Fatalf("read auth result: %v", err)
	}
	_ = conn.SetReadDeadline(time.Time{})
	if message.Type != protocol.MessageTypeAuthResult {
		t.Fatalf("expected auth_result message, got %s", message.Type)
	}

	var payload protocol.AuthResultMessage
	if err := json.Unmarshal(message.Payload, &payload); err != nil {
		t.Fatalf("decode auth result: %v", err)
	}
	return payload
}

func readReportAck(t *testing.T, conn *websocket.Conn) protocol.ReportAckMessage {
	t.Helper()

	_ = conn.SetReadDeadline(time.Now().Add(3 * time.Second))
	var message protocol.Message
	if err := conn.ReadJSON(&message); err != nil {
		t.Fatalf("read report ack: %v", err)
	}
	_ = conn.SetReadDeadline(time.Time{})
	if message.Type != protocol.MessageTypeReportAck {
		t.Fatalf("expected report_ack message, got %s", message.Type)
	}

	var payload protocol.ReportAckMessage
	if err := json.Unmarshal(message.Payload, &payload); err != nil {
		t.Fatalf("decode report ack: %v", err)
	}
	return payload
}

func seedDeltaReportFixture(t *testing.T, db *store.DB) (userID uint, clientOrderID string, instanceID uint) {
	t.Helper()

	now := time.Now().UTC()
	userID = 1
	templateID := uint(1)
	instanceID = 1

	mustExecFixture(t, db, `INSERT INTO users (id, created_at, updated_at, email, password_hash, role, subscription_plan, instance_quota, is_active)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		userID, now, now, "phase11@example.com", "not-used", "user", "free", 1, true)
	mustExecFixture(t, db, `INSERT INTO strategy_templates (id, created_at, updated_at, strategy_id, name, version, is_spot, manifest)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
		templateID, now, now, "sigbalance-btc-spot", "SigBalance", "test", true, []byte(`{}`))
	mustExecFixture(t, db, `INSERT INTO strategy_instances (id, created_at, updated_at, user_id, template_id, name, symbol, status, capital_quota_usdt, monthly_inject_usdt, cold_sealed_btc)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		instanceID, now, now, userID, templateID, "ws-test", "BTCUSDT", store.InstanceStatusRunning, 0, 0, 0)
	mustExecFixture(t, db, `INSERT INTO portfolio_states (id, created_at, updated_at, instance_id, usdt_balance, dead_btc, float_btc, cold_sealed_btc, total_equity, last_processed_bar_time, last_balance_synced_time)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		1, now, now, instanceID, 5500, 0, 0, 0, 5500, 0, 0)

	clientOrderID = "phase11-buy-1"
	mustExecFixture(t, db, `INSERT INTO spot_executions (id, created_at, updated_at, instance_id, client_order_id, action, engine, symbol, lot_type, amount_usdt, qty_asset, status, requested_at_ms, filled_at_ms, raw_execution)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		1, now, now, instanceID, clientOrderID, "BUY", "micro", "BTCUSDT", store.SpotLotTypeFloating, 5000, 0, store.ExecutionStatusPending, time.Now().Add(-2*time.Second).UnixMilli(), 0, []byte(`{}`))

	return userID, clientOrderID, instanceID
}

func findAccountBalance(balances []store.AccountBalance, asset string) *store.AccountBalance {
	for i := range balances {
		if balances[i].Asset == asset {
			return &balances[i]
		}
	}
	return nil
}

func mustExecFixture(t *testing.T, db *store.DB, query string, args ...any) {
	t.Helper()
	if err := db.Exec(query, args...).Error; err != nil {
		t.Fatalf("exec fixture query failed: %v", err)
	}
}
