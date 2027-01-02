package portfoliopaper

import (
	"context"
	"path/filepath"
	"quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"
	"testing"
	"time"
)

type workerFeed struct{ a Snapshot }

func (w workerFeed) Read(context.Context, Scope, string, time.Time) (Bundle, error) {
	return Bundle{Current: w.a}, nil
}
func TestPortfolioSystemOneWriterRecovery(t *testing.T) {
	cfg := config.DatabaseConfig{DSN: "sqlite://" + filepath.ToSlash(filepath.Join(t.TempDir(), "upgraded.db"))}
	open := func() *store.DB {
		db, e := store.NewDB(cfg)
		if e != nil {
			t.Fatal(e)
		}
		t.Cleanup(func() { db.Close() })
		return db
	}
	one, two := open(), open()
	at := time.Date(2027, 1, 5, 21, 20, 0, 0, time.UTC)
	a := example(at.UnixMilli())
	scope := a.Scope
	n := &Native{}
	now := func() time.Time { return at }
	f := workerFeed{a}
	if e := one.AutoMigrate(&Instruction{}, &Receipt{}, &Daily{}); e != nil {
		t.Fatal(e)
	}
	// A durable intent created by the preceding schema was sent before failure.
	pending := Instruction{Partition: hash(scope), Batch: 1, Symbol: "ETHUSDT", Client: "resume", Qty: "1", Side: "BUY", Limit: "2000", Step: "0.01", State: "UNKNOWN",
		Tape: []byte(`{"Attempts":[{"Client":"resume","Price":"2000","Qty":"1","Result":"UNKNOWN","TIF":"GTX","MS":1799184000000}],"Fills":{},"Remaining":"1","Open":"2000","Filled":"0","Notional":"0"}`)}
	if e := one.Create(&pending).Error; e != nil {
		t.Fatal(e)
	}
	first, e := newAt(one.DB, n, scope, f, now, now)
	if e != nil {
		t.Fatal(e)
	}
	if _, e = newAt(two.DB, n, scope, f, now, now); e != ErrStandby {
		t.Fatal("second live writer accepted")
	}
	if rows, e := first.Instructions(); e != nil || len(rows) != 1 {
		t.Fatal("migration lost old order")
	}
	at = at.Add(leaseWindow + time.Second)
	second, e := newAt(two.DB, n, scope, f, now, now)
	if e != nil {
		t.Fatal(e)
	}
	ack := Update{Event: "ACK", Client: "resume", Created: 1799184000000}
	if _, e = first.Advance(pending.ID, ack); e != ErrStandby || first.Release() != ErrStandby {
		t.Fatal("stale writer not fenced")
	}
	if _, e = second.Advance(pending.ID, ack); e != nil {
		t.Fatal("could not reconcile original", e)
	}
	if e = second.Release(); e != nil {
		t.Fatal(e)
	}
	back, e := newAt(one.DB, n, scope, f, now, now)
	if e != nil || back.epoch <= second.epoch {
		t.Fatal("rollback", e)
	}
	if _, e = second.Advance(pending.ID, Update{Event: "CANCELED", Client: "resume"}); e != ErrStandby {
		t.Fatal("writer survived rollback")
	}
	if rows, e := back.Instructions(); e != nil || len(rows) != 1 || rows[0].State != "WORKING" || rows[0].Version != 1 {
		t.Fatal("pending state lost")
	}
	if _, e = back.Advance(pending.ID, Update{Event: "CANCELED", Client: "resume"}); e != nil {
		t.Fatal(e)
	}
	if e = back.Release(); e != nil {
		t.Fatal(e)
	}
}
