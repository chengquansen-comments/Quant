package api

import (
	"bytes"
	"encoding/json"
	"fmt"
	"gorm.io/driver/postgres"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
	"gorm.io/gorm/logger"
	"net/http/httptest"
	"os"
	"path/filepath"
	"quantsaas/internal/agent/exchange"
	"quantsaas/internal/protocol"
	pb "quantsaas/internal/quant/positionbasis"
	pp "quantsaas/internal/saas/portfoliopaper"
	rb "quantsaas/internal/saas/rebalance"
	"quantsaas/internal/saas/store"
	"strconv"
	"sync"
	"testing"
	"time"
)

func scopeReview(t *testing.T, sym string, reduce bool) (time.Time, rb.Authority, rb.Approval, pb.Review) {
	t.Helper()
	at := time.Date(2027, 1, 5, 21, 20, 0, 0, time.UTC)
	short := sym == "SOXSUSDT"
	side := "BUY"
	if reduce != short {
		side = "SELL"
	}
	held, w := "1", "0.02"
	if reduce {
		held = "3"
	}
	if short {
		held = "-" + held
		w = "-" + w
	}
	spec := pb.Limits{QuoteSide: side, Limit: "100", Minimum: "5", MinimumQty: "0.01", InitialRate: 1, Shock: -.35, Tiers: [][3]float64{{1000000, .01, 0}}, BookMS: at.UnixMilli() - 10}
	if short {
		spec.Shock = .45
	}
	f := pb.Frame{Version: pb.Version, Strategy: "Z8.MS275E@0.1.0", Registration: "415035a8f0b359939dc2e959a9c3dae3b1a8d3ae41812fa285389347cb6d3d65", Receipt: "review-proof", Day: "2027-01-05", Equity: "10000", Available: "7000", AsOf: at.UnixMilli() - 100,
		Legs: []pb.Leg{{Symbol: sym, Weight: w, Mark: "100", Step: "0.01", Held: held, Pending: "0"}}, Review: &pb.ReviewInputs{Limits: map[string]pb.Limits{sym: spec}}}
	p, e := pb.BuildReview(f, pb.DefaultPolicy(), "100", 3, "17:9")
	if e != nil {
		t.Fatal(e)
	}
	s := rb.Scope{Owner: 17, Account: "test-account", Instance: "instance-a", Registration: f.Registration, Release: "build-a", Revision: p.Revision}
	l := rb.Limit{Symbol: sym, Side: side, Quantity: "1", Suggested: "100", Low: "99.7", High: "100.3", Tick: "0.1", Step: "0.01", Cap: "101", ReduceOnly: reduce}
	a := rb.Approval{Mode: "LIVE", Source: "USER_CONFIRMED", Scope: s, EnableID: "enable", ConsentID: "one-grant-" + sym, Batch: "one-batch-" + sym, Preview: p.PreviewID, Receipt: p.Receipt, At: at.UnixMilli(), Until: at.Add(time.Minute).UnixMilli(), Lines: []rb.Limit{l}, Budget: "101"}
	auth := rb.Authority{ApprovedReview: rb.Digest(p), Enabled: true, Scope: s, EnableID: a.EnableID, ConsentID: a.ConsentID, ApprovedDigest: rb.Digest(a), EnabledAt: at.UnixMilli() - 1000}
	if e = rb.Verify(a, auth, p, at); e != nil {
		t.Fatal(sym, side, e)
	}
	return at, auth, a, p
}
func specFor(sym string) exchange.BatchInstrument {
	return exchange.BatchInstrument{Symbol: sym, Tick: "0.1", Step: "0.01", MinQty: "0.01", MaxQty: "10", MinNotional: "5", OneWay: true, PostOnly: true, Trading: true, ExistingShort: sym == "SOXSUSDT"}
}
func TestPortfolioLiveProductionIsolation(t *testing.T) {
	f := fixture(t)
	cmd := approved(t, f)
	// Neither a client-side mode change nor an untrusted field enables the gateway.
	injected := cmd
	injected.Policy.Mode = "automatic"
	if status, _ := f.call("paper", injected); status != 400 {
		t.Fatal("mode privilege escalation")
	}
	for _, name := range []string{"paper", "live", "submit"} {
		req := httptest.NewRequest("POST", "/api/v1/portfolio-review/"+name, bytes.NewBufferString(`{"orders_enabled":true,"revision":1,"mode":"LIVE"}`))
		req.RemoteAddr = "127.0.0.1:4040"
		req.Header.Set("Content-Type", "application/json")
		res := httptest.NewRecorder()
		f.api.ServeHTTP(res, req)
		if res.Code < 400 {
			t.Fatal("simulation accepted an exchange write")
		}
	}
	if status, b := f.call("paper", cmd); status != 200 {
		t.Fatal(status)
	} else {
		var result struct {
			Status string
			Review pb.Review
		}
		if json.Unmarshal(b, &result) != nil || result.Status != "SIMULATED" || result.Review.OrdersEnabled {
			t.Fatal("unsafe response")
		}
	}
	for _, m := range []any{&store.TradingRequest{}, &store.ManualUMOrder{}, &store.ManualSOXSOrder{}, &store.TradeRecord{}, &store.PortfolioState{}} {
		var n int64
		if f.db.Unscoped().Model(m).Count(&n).Error != nil || n != 0 {
			t.Fatal("unexpected write", n)
		}
	}
	finishLiveCheck(t)
}
func TestPortfolioLiveCapabilityMatrix(t *testing.T) {
	n := 0
	for _, sym := range []string{"ETHUSDT", "SOLUSDT", "HYPEUSDT", "SOXSUSDT"} {
		for _, reduce := range []bool{false, true} {
			at, _, a, p := scopeReview(t, sym, reduce)
			line := a.Lines[0]
			b := line.Bound(a, line.Quantity)
			q := protocol.BatchBook{Bid: "99.9", Ask: "100.1", MS: at.UnixMilli()}
			spec := specFor(sym)
			draft, e := exchange.CheckBatchLimit(b, a.Scope.Account, "id", at.UnixMilli(), q, nil, spec)
			if e != nil || draft.Price != "100" || draft.TimeInForce != "GTX" || draft.Action != "LIMIT" || b.ReduceOnly != p.Lines[0].ReduceOnly {
				t.Fatal(sym, e)
			}
			for _, invalid := range []func(*exchange.BatchInstrument){func(m *exchange.BatchInstrument) { m.PostOnly = false }, func(m *exchange.BatchInstrument) { m.OneWay = false }, func(m *exchange.BatchInstrument) { m.MaxQty = "0.1" }, func(m *exchange.BatchInstrument) { m.Tick = "0.05" }} {
				bad := spec
				invalid(&bad)
				if _, e = exchange.CheckBatchLimit(b, a.Scope.Account, "id", at.UnixMilli(), q, nil, bad); e == nil {
					t.Fatal("invalid contract")
				}
			}
			if sym == "SOXSUSDT" {
				spec.ExistingShort = false
				if _, e = exchange.CheckBatchLimit(b, a.Scope.Account, "id", at.UnixMilli(), q, nil, spec); e == nil {
					t.Fatal("unapproved new short")
				}
			}
			b.ReduceOnly = !reduce
			if _, e = exchange.CheckBatchLimit(b, a.Scope.Account, "id", at.UnixMilli(), q, nil, specFor(sym)); e == nil {
				t.Fatal("wrong direction")
			}
			n++
		}
	}
	if n != 8 || rb.Capable("BZUSDT", "BUY", false) {
		t.Fatal("unapproved instrument")
	}
	finishLiveCheck(t)
}

// The loop supplies a fresh temporary cluster. Plain Go runs exercise the same
// GORM transitions in SQLite but cannot satisfy the PostgreSQL acceptance gate.
func preflightJournal(t *testing.T) (*rb.Journal, func() *rb.Journal) {
	t.Helper()
	file := filepath.ToSlash(filepath.Join(t.TempDir(), "journal.db"))
	open := func() *rb.Journal {
		var dial gorm.Dialector = sqlite.Dialector{DriverName: "sqlite", DSN: file}
		pg := os.Getenv("RB_EPHEMERAL_PG") == "1"
		if pg {
			port, e := strconv.Atoi(os.Getenv("PGPORT"))
			if e != nil || port < 1024 || port > 65535 || os.Getenv("PGUSER") != "paper_observer" || os.Getenv("OBSERVER_LOCAL_REHEARSAL") != "1" || os.Getenv("PGHOST") != "127.0.0.1" || os.Getenv("PGPASSWORD") == "" || os.Getenv("PGDATABASE") != "postgres" {
				t.Fatal("unsafe database target")
			}
			dial = postgres.Open(fmt.Sprintf("host=127.0.0.1 port=%d user=paper_observer dbname=postgres sslmode=disable connect_timeout=3", port))
		}
		db, e := gorm.Open(dial, &gorm.Config{Logger: logger.Default.LogMode(logger.Silent)})
		if e != nil {
			t.Fatal("database unavailable")
		}
		sql, e := db.DB()
		if e != nil {
			t.Fatal(e)
		}
		t.Cleanup(func() { sql.Close() })
		if pg {
			sql.SetMaxOpenConns(5)
		} else {
			sql.SetMaxOpenConns(1)
		}
		repo, e := rb.Open(db)
		if e != nil {
			t.Fatal(e)
		}
		return repo
	}
	return open(), open
}
func TestPortfolioLivePostgresReservations(t *testing.T) {
	repo, _ := preflightJournal(t)
	at, u, a, p := scopeReview(t, "ETHUSDT", false)
	if e := repo.Start(a.Scope.Account, "150"); e != nil {
		t.Fatal(e)
	}
	type answer struct {
		index   int
		created bool
		err     error
	}
	var wg sync.WaitGroup
	results := make(chan answer, 8)
	variants := []string{"ETHUSDT", "SOLUSDT", "HYPEUSDT", "SOXSUSDT"}
	for i := 0; i < 8; i++ {
		_, auth, grant, v := scopeReview(t, variants[i%4], i >= 4)
		grant.Batch = fmt.Sprint("batch", i)
		grant.ConsentID = fmt.Sprint("consent", i)
		auth.ConsentID = grant.ConsentID
		auth.ApprovedDigest = rb.Digest(grant)
		wg.Add(1)
		go func(index int) {
			defer wg.Done()
			created, e := repo.Reserve(1, auth, grant, v, at)
			results <- answer{index, created, e}
		}(i)
	}
	wg.Wait()
	close(results)
	winner := -1
	for r := range results {
		if r.created {
			if winner != -1 || r.err != nil {
				t.Fatal("duplicate reservation")
			}
			winner = r.index
		} else if r.err != rb.ErrBlocked {
			t.Fatal("unclassified failure", r.err)
		}
	}
	if winner < 0 {
		t.Fatal("no winner")
	}
	_, u, a, p = scopeReview(t, variants[winner%4], winner >= 4)
	a.Batch = fmt.Sprint("batch", winner)
	a.ConsentID = fmt.Sprint("consent", winner)
	u.ConsentID = a.ConsentID
	u.ApprovedDigest = rb.Digest(a)
	if again, e := repo.Reserve(1, u, a, p, at); e != nil || again {
		t.Fatal("idempotence")
	}
	b, e := repo.Balance(a.Scope.Account)
	if e != nil || b.Reserved != "101" {
		t.Fatal("not exactly once")
	}
	if os.Getenv("RB_EPHEMERAL_PG") == "1" {
		t.Log("RB_POSTGRES_OK")
	}
	finishLiveCheck(t)
}
func TestPortfolioLiveEmergencyStopAndRollback(t *testing.T) {
	j, reopen := preflightJournal(t)
	at, u, a, p := scopeReview(t, "ETHUSDT", false)
	a.Scope.Account = "recovery"
	u.Scope = a.Scope
	u.ApprovedDigest = rb.Digest(a)
	if e := j.Start(a.Scope.Account, "1000"); e != nil {
		t.Fatal(e)
	}
	if ok, e := j.Reserve(1, u, a, p, at); !ok || e != nil {
		t.Fatal("initial reserve")
	}
	if j.Fence("recovery", 1, true) != nil {
		t.Fatal("stop failed")
	}
	if _, e := j.Reserve(2, u, a, p, at); e != rb.ErrBlocked {
		t.Fatal("stopped writer")
	}
	newOwner := reopen()
	if _, e := j.Reserve(1, u, a, p, at); e != rb.ErrBlocked {
		t.Fatal("stale writer")
	}
	b, e := newOwner.Balance("recovery")
	if e != nil || b.Reserved != "101" || !b.Stopped || b.Epoch != 2 {
		t.Fatal("lost pending")
	}
	if e = newOwner.Fence("recovery", 2, false); e != nil {
		t.Fatal("resume")
	}
	if e = j.Fence("recovery", 2, true); e != rb.ErrBlocked {
		t.Fatal("superseded rollback")
	}
	if fresh, e := newOwner.Reserve(3, u, a, p, at); fresh || e != nil {
		t.Fatal("double reserve on recovery")
	}
	if os.Getenv("RB_EPHEMERAL_PG") == "1" {
		t.Log("RB_POSTGRES_OK")
	}
	finishLiveCheck(t)
}
func TestPortfolioLiveExplicitScope(t *testing.T) {
	for i, mutate := range []func(*rb.Approval){
		func(a *rb.Approval) { a.Scope.Owner++ }, func(a *rb.Approval) { a.Scope.Account = "other" },
		func(a *rb.Approval) { a.Scope.Instance = "other" }, func(a *rb.Approval) { a.Scope.Release = "old" },
		func(a *rb.Approval) { a.Mode = "PAPER" }, func(a *rb.Approval) { a.Source = "CRON" }, func(a *rb.Approval) { a.Scope.Registration = "wrong" },
		func(a *rb.Approval) { a.ConsentID = a.EnableID }, func(a *rb.Approval) { a.Budget = "99" }, func(a *rb.Approval) { a.Lines[0].Side = "SELL" },
		func(a *rb.Approval) { a.Lines[0].Quantity = "2" }, func(a *rb.Approval) { a.Lines[0].Symbol = "BZUSDT" },
		func(a *rb.Approval) { a.Lines[0].High = "102" }, func(a *rb.Approval) { a.Lines = append(a.Lines, a.Lines[0]) },
	} {
		at, u, a, p := scopeReview(t, "ETHUSDT", false)
		mutate(&a)
		u.ApprovedDigest = rb.Digest(a)
		if rb.Verify(a, u, p, at) == nil {
			t.Fatal("accepted out of scope", i)
		}
	}
	at, u, a, p := scopeReview(t, "HYPEUSDT", true)
	u.Enabled = false
	if rb.Verify(a, u, p, at) == nil {
		t.Fatal("no live enable")
	}
	u.Enabled = true
	u.RevokedAt = at.UnixMilli()
	if rb.Verify(a, u, p, at) == nil {
		t.Fatal("revoked")
	}
	finishLiveCheck(t)
}
func TestPortfolioLiveStaleApprovalAndReplay(t *testing.T) {
	at, u, a, p := scopeReview(t, "ETHUSDT", false)
	altered := p
	altered.Equity = "1"
	if rb.Verify(a, u, altered, at) == nil {
		t.Fatal("payload changed under identical preview id")
	}
	if rb.Verify(a, u, p, at.Add(time.Minute)) == nil {
		t.Fatal("expired batch")
	}
	b := p
	b.PreviewID = "new"
	if rb.Verify(a, u, b, at) == nil {
		t.Fatal("stale preview")
	}
	b = p
	b.Revision++
	if rb.Verify(a, u, b, at) == nil {
		t.Fatal("stale funding")
	}
	b = p
	b.Receipt = "new"
	if rb.Verify(a, u, b, at) == nil {
		t.Fatal("stale receipt")
	}
	a.Lines[0].Quantity = "0.5"
	if rb.Verify(a, u, p, at) == nil {
		t.Fatal("mutation after approval")
	}
	f := fixture(t)
	cmd := approved(t, f)
	f.modify = func(z *pp.Bundle) { z.Current.Equity = "62000" }
	if status, _ := f.call("paper", cmd); status != 409 {
		t.Fatal("old HTTP approval")
	}
	if r, e := f.Instructions(); e != nil || len(r) != 0 {
		t.Fatal("stale orders")
	}
	finishLiveCheck(t)
}
