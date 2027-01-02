package rebalance

// The audit process never inserts attestation data or migrates the production
// database. Only the owning server components may persist their normalized
// projections. In particular the rehearsal database cannot act as the source.
import (
	"bytes"
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"gorm.io/driver/postgres"
	"gorm.io/gorm"
	"gorm.io/gorm/logger"
	"os"
	"time"
)

type SourceRecord struct {
	ID                                                            uint64
	Environment, Account, Instance, Release, Ledger, Registration string
	Producer, Kind                                                string
	EventID                                                       string
	Body                                                          []byte
	ObservedMS                                                    int64
}

func (SourceRecord) TableName() string { return "rebalance_audit_sources" }

// Each case is bound to the independent owners of its inputs. Each body is
// compared by value; "passed" flags and the file digest alone carry no authority.
var origins = map[string][]string{
	"TestPortfolioLiveReadOnlySource":           {"agent.account", "server.identity"},
	"TestPortfolioLiveScheduleAndNoProjection":  {"scheduler.observations", "server.observations"},
	"TestPortfolioLiveHistoryCoverage":          {"agent.history", "server.observations"},
	"TestPortfolioLivePairedReviews":            {"reference.observations", "server.observations"},
	"TestPortfolioLiveDatedCapitalAndRisk":      {"settlement.periods", "server.observations"},
	"TestPortfolioLiveFrontendParity":           {"web.ui", "server.observations"},
	"TestPortfolioLiveProductionIsolation":      {"controller.rehearsal", "agent.rehearsal"},
	"TestPortfolioLiveCapabilityMatrix":         {"agent.rehearsal", "server.rehearsal"},
	"TestPortfolioLivePostgresReservations":     {"journal.rehearsal", "server.rehearsal"},
	"TestPortfolioLiveEmergencyStopAndRollback": {"supervisor.rehearsal", "journal.rehearsal"},
	"TestPortfolioLiveExplicitScope":            {"identity.approval", "journal.approval"},
	"TestPortfolioLiveStaleApprovalAndReplay":   {"journal.approval", "server.observations"},
	"TestPortfolioLiveMakerAndUnknownOrder":     {"agent.orders", "venue.orders"},
	"TestPortfolioLiveActualFillsAndLimits":     {"venue.orders", "journal.approval"},
	"TestPortfolioLiveTerminalSettlement":       {"venue.orders", "account.settlement", "journal.settlement"},
	"TestPortfolioLiveNextReviewNoDuplicate":    {"scheduler.settlement", "account.settlement", "journal.settlement"},
}

func projection(kind string, d map[string]any) any {
	switch kind {
	case "server.identity":
		return []any{d["account"], d["instance"], d["registration"], d["release"], d["ledger"]}
	case "agent.account", "agent.history", "settlement.periods", "web.ui", "reference.observations", "server.observations", "scheduler.observations":
		list, _ := d["observations"].([]any)
		if len(list) == 0 {
			return nil
		}
		names := map[string][]string{
			"agent.account":          {"account", "snapshot", "agent_online", "begin_ms", "end_ms", "equity", "available", "margin_verified"},
			"agent.history":          {"snapshot", "ordinary", "conditional", "history", "trades", "risk_age", "costs", "complete_pages", "raw_hash"},
			"scheduler.observations": {"trigger", "scheduled_ms", "decision_ms", "day", "new_receipt", "snapshot", "review_ms"},
			"settlement.periods":     {"mode", "seed", "effective", "requested_day", "periods", "capital", "funding_revision"},
			"web.ui":                 {"preview", "ui", "capital", "equity", "portion", "funding_revision"},
			"reference.observations": {"snapshot", "reference_input", "reference_proof", "reference", "day"},
			"server.observations":    {"snapshot", "preview", "decision_receipt", "saas_proof", "saas_input", "saas", "day", "mode", "capital", "funding_revision", "margin", "stress", "risk_cap"},
		}[kind]
		out := []map[string]any{}
		for _, x := range list {
			v, ok := x.(map[string]any)
			if !ok {
				return nil
			}
			v2 := map[string]any{}
			for _, n := range names {
				if val, ok := v[n]; ok {
					v2[n] = val
				}
			}
			if len(v2) == 0 {
				return nil
			}
			out = append(out, v2)
		}
		return out
	default:
		for i, ch := range kind {
			if ch == '.' {
				return d[kind[i+1:]]
			}
		}
	}
	return nil
}
func matching(row SourceRecord, kind string, doc map[string]any, now int64) error {
	if row.Environment != "PRODUCTION" || row.Account == "" || row.Account != doc["account"] || row.Instance == "" || row.Instance != doc["instance"] ||
		row.Release == "" || row.Release != doc["release"] || row.Ledger == "" || row.Ledger != doc["ledger"] ||
		row.Registration == "" || row.Registration != doc["registration"] || row.Producer+"."+row.Kind != kind ||
		row.ObservedMS <= 0 || row.ObservedMS > now || row.EventID == "" {
		return ErrBlocked
	}
	projected := projection(kind, doc)
	if projected == nil {
		return ErrPending
	}
	if !json.Valid(row.Body) {
		return ErrBlocked
	}
	var actual any
	dec := json.NewDecoder(bytes.NewReader(row.Body))
	dec.UseNumber()
	if dec.Decode(&actual) != nil || Digest(projected) != Digest(actual) {
		return ErrBlocked
	}
	return nil
}
func VerifyArchive(test string, b []byte) error {
	keys := origins[test]
	if len(keys) < 2 || !json.Valid(b) {
		return ErrBlocked
	}
	var doc map[string]any
	dec := json.NewDecoder(bytes.NewReader(b))
	dec.UseNumber()
	if dec.Decode(&doc) != nil || doc["environment"] != "PRODUCTION" || doc["source"] != "SAAS_POSTGRES_AGENT" {
		return ErrBlocked
	}
	for _, key := range []string{"account", "instance", "release", "ledger", "registration"} {
		if v, ok := doc[key].(string); !ok || len(v) != 64 {
			return ErrBlocked
		}
	}
	for _, k := range keys {
		if projection(k, doc) == nil {
			return ErrPending
		}
	}
	dsn := os.Getenv("RB_AUDIT_READONLY_DSN")
	if dsn == "" {
		return ErrPending
	}
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	db, e := gorm.Open(postgres.Open(dsn), &gorm.Config{Logger: logger.Default.LogMode(logger.Silent), DisableAutomaticPing: true})
	if e != nil {
		return ErrBlocked
	}
	conn, e := db.DB()
	if e != nil {
		return ErrBlocked
	}
	defer conn.Close()
	return db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		var readonly bool
		if tx.Raw("SELECT current_setting('transaction_read_only') = 'on' AND current_user <> 'paper_observer' AND NOT has_table_privilege(current_user, 'rebalance_audit_sources', 'INSERT,UPDATE,DELETE,TRUNCATE')").Scan(&readonly).Error != nil || !readonly {
			return ErrBlocked
		}
		events := map[string]bool{}
		for _, key := range keys {
			var r SourceRecord
			e := tx.Where("environment = ? AND account = ? AND instance = ? AND release = ? AND ledger = ? AND producer || '.' || kind = ?", "PRODUCTION", doc["account"], doc["instance"], doc["release"], doc["ledger"], key).Order("id DESC").Take(&r).Error
			if errors.Is(e, gorm.ErrRecordNotFound) {
				return ErrPending
			}
			if e != nil || events[r.EventID] {
				return ErrBlocked
			}
			if err := matching(r, key, doc, time.Now().UnixMilli()); err != nil {
				return err
			}
			events[r.EventID] = true
		}
		return nil
	}, &sql.TxOptions{ReadOnly: true, Isolation: sql.LevelRepeatableRead})
}
