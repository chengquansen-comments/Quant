package api

import (
	"context"
	"encoding/json"
	pp "quantsaas/internal/saas/portfoliopaper"
	"testing"
	"time"
)

func TestPortfolioSystemExpiryByExchangeCreation(t *testing.T) {
	f, rows := batch(t)
	ctx := context.Background()
	f.now = time.Date(2027, 1, 6, 7, 59, 0, 0, pp.Beijing)
	for _, r := range rows {
		open(t, f, r)
	}
	f.now = f.now.Add(time.Minute)
	if n, e := f.Sweep(ctx); e != nil || n != 0 {
		t.Fatal("same-day order removed", n, e)
	}
	f.attach(t, simWorker)
	f.now = f.now.Add(24 * time.Hour)
	f.offline = true
	if _, e := f.Sweep(ctx); e == nil {
		t.Fatal("offline must not pretend to expire")
	}
	f.offline = false
	if n, e := f.Sweep(ctx); e != nil || n != 4 {
		t.Fatal("three crypto plus independently due V7", n, e)
	}
	if n, e := f.Sweep(ctx); e != nil || n != 0 {
		t.Fatal("repeated expiry")
	}
	rows, _ = f.Instructions()
	for _, r := range rows {
		var tape pp.Record
		if r.State != "EXPIRED" || json.Unmarshal(r.Tape, &tape) != nil || tape.Open != "0" || tape.Remaining != r.Qty {
			t.Fatal("bad expiry ledger")
		}
	}
	fri := time.Date(2026, 12, 31, 21, 1, 0, 0, time.UTC)
	if d, e := simWorker.NextClose(ctx, fri); e != nil || !d.Equal(time.Date(2027, 1, 4, 21, 0, 0, 0, time.UTC)) {
		t.Fatal("V7 holiday", d, e)
	}
}
func TestPortfolioSystemReplacementAndRestart(t *testing.T) {
	f, rows := batch(t)
	r := rows[1]
	open(t, f, r)
	first := fill(f, r, "0.01")
	u := pp.Update{Event: "FILL", Client: r.Client, Trades: []pp.Fill{first}}
	z := event(t, f, r, u)
	if _, e := f.Advance(r.ID, pp.Update{Event: "REPLACE", Client: r.Client, Book: book(f)}); e == nil {
		t.Fatal("old still working")
	}
	event(t, f, r, pp.Update{Event: "CANCELED", Client: r.Client})
	f.now = f.now.Add(time.Second)
	f.attach(t, simWorker)
	f.modify = func(b *pp.Bundle) { b.Current.Positions[2].Held = "4.99" }
	z2 := event(t, f, r, pp.Update{Event: "REPLACE", Client: r.Client, Book: book(f)})
	if len(z2.Attempts) != 2 || z2.Attempts[1].Qty != z.Remaining || z2.Attempts[1].Client == r.Client {
		t.Fatal("replacement size")
	}
	id := z2.Attempts[1].Client
	event(t, f, r, pp.Update{Event: "ACK", Client: id, Created: f.now.UnixMilli()})
	second := fill(f, r, "0.01")
	second.ID = "next"
	second.Order = id
	event(t, f, r, pp.Update{Event: "FILL", Client: id, Trades: []pp.Fill{second}})
	f.attach(t, simWorker)
	z = event(t, f, r, u)
	if z.Filled != "0.02" || len(z.Fills) != 2 || z.Notional != "40" {
		t.Fatal("duplicate across replacements")
	}
}
func TestPortfolioSystemCoverageAndNoDoubleCount(t *testing.T) {
	f, rows := batch(t)
	r := rows[0]
	open(t, f, r)
	a := fill(f, r, "0.01")
	u := pp.Update{Event: "FILL", Client: r.Client, Trades: []pp.Fill{a, a}}
	event(t, f, r, u)
	f.now = f.now.Add(24 * time.Hour)
	f.modify = func(b *pp.Bundle) { b.Current.Pages-- }
	if _, e := f.Sweep(context.Background()); e == nil {
		t.Fatal("missing page")
	}
	f.modify = nil
	if n, e := f.Sweep(context.Background()); n != 0 || e != nil {
		t.Fatal("before 08:00")
	}
	f.now = f.now.Add(3 * time.Hour)
	if n, e := f.Sweep(context.Background()); n != 1 || e != nil {
		t.Fatal("crypto expiry", n, e)
	}
	z := event(t, f, r, u)
	if z.Notional != "20" || z.Open != "0" || z.Filled != "0.01" {
		t.Fatal("partial expiry")
	}
	u.Trades[0].Price = "999"
	if _, e := f.Advance(r.ID, u); e == nil {
		t.Fatal("conflicting fill")
	}
}
