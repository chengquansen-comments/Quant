package api

import (
	"os"
	"quantsaas/internal/agent/exchange"
	"quantsaas/internal/protocol"
	rb "quantsaas/internal/saas/rebalance"
	"testing"
	"time"
)

func TestPortfolioLiveMakerAndUnknownOrder(t *testing.T) {
	for _, sell := range []bool{false, true} {
		at, _, a, _ := scopeReview(t, "ETHUSDT", sell)
		ts := at.UnixMilli()
		b := a.Lines[0].Bound(a, "1")
		spec := specFor(b.Symbol)
		q := protocol.BatchBook{Bid: "99.9", Ask: "100.1", MS: ts}
		draft := func(id string, book protocol.BatchBook, h ...protocol.BatchAttempt) (protocol.BatchDraft, error) {
			return exchange.CheckBatchLimit(b, b.Account, id, ts, book, h, spec)
		}
		initial, e := draft("one", q)
		if e != nil || initial.Price != "100" || initial.TimeInForce != "GTX" {
			t.Fatal("preferred maker limit")
		}
		fallback := q
		if sell {
			fallback.Bid = "100"
		} else {
			fallback.Ask = "100"
		}
		x, e := draft("one", fallback)
		if e != nil || x.Price != map[bool]string{true: "100.1", false: "99.9"}[sell] {
			t.Fatal("price fallback")
		}
		stale := q
		stale.MS -= 2001
		if _, e = draft("one", stale); e == nil {
			t.Fatal("stale book")
		}
		first := protocol.BatchAttempt{State: "UNKNOWN", Price: "100", Client: "one", QuoteMS: ts - 20, EndMS: ts - 16}
		u, e := draft("two", q, first)
		if e != nil || u.Action != "LOOKUP" || u.Client != "one" || u.Price != "" {
			t.Fatal("unknown resubmitted")
		}
		first.State = "POST_ONLY_REJECTED"
		first.Code = -5022
		if _, e = draft("two", q, first); e == nil {
			t.Fatal("retry without lookup")
		}
		first.AbsentByOriginalID = true
		x, e = draft("two", fallback, first)
		if e != nil || x.Price != map[bool]string{true: "100.2", false: "99.8"}[sell] {
			t.Fatal("two tick protection", e)
		}
		second := protocol.BatchAttempt{State: first.State, Price: x.Price, Client: "two", QuoteMS: ts - 12, EndMS: ts - 8, Code: -5022, AbsentByOriginalID: true}
		x, e = draft("three", fallback, first, second)
		if e != nil || x.Price != map[bool]string{true: "100.3", false: "99.7"}[sell] {
			t.Fatal("three tick protection")
		}
		third := second
		third.Client = "three"
		third.QuoteMS = ts - 6
		third.EndMS = ts - 3
		if _, e = draft("four", q, first, second, third); e == nil {
			t.Fatal("retry cap")
		}
		if _, e = draft("one", q, first); e == nil {
			t.Fatal("client id reused")
		}
		first.Code = -2015
		if _, e = draft("two", q, first); e == nil {
			t.Fatal("wrong rejection retried")
		}
	}
	finishLiveCheck(t)
}

// All events below are test inputs. They are never emitted as venue evidence.
func orderSample(a rb.Approval) ([]rb.Order, rb.Settlement) {
	ts := a.At
	o := rb.Order{Account: a.Scope.Account, Batch: a.Batch, Client: "c1", Exchange: "e1", Symbol: "ETHUSDT", Side: "BUY", Type: "LIMIT", TIF: "GTX", Status: "CANCELED", Quantity: "1", Price: "100", Cumulative: "0.4", Quote: "40", Unfilled: "0.6", Sent: ts + 100, Created: ts + 110, Terminal: ts + 500, CancelOrder: "e1", CancelBatch: a.Batch, CancelReason: "REPLACE", CancelMS: ts + 400, Book: protocol.BatchBook{Bid: "99.9", Ask: "100.1", MS: ts + 90}}
	f := rb.Trade{ID: "t1", Order: "e1", Symbol: "ETHUSDT", Side: "BUY", Quantity: "0.4", Price: "100", Quote: "40", FeeUSDT: "0.02", Maker: true, At: ts + 300}
	o.Trades = []rb.Trade{f, f}
	other := rb.Order{Account: a.Scope.Account, Batch: a.Batch, Client: "c2", Previous: "c1", Exchange: "e2", Rechecked: true, Symbol: "ETHUSDT", Side: "BUY", Type: "LIMIT", TIF: "GTX", Status: "FILLED", Quantity: "0.6", Price: "100", Cumulative: "0.6", Quote: "60", Unfilled: "0", Sent: ts + 700, Created: ts + 710, Terminal: ts + 1000, Book: protocol.BatchBook{Bid: "99.9", Ask: "100.1", MS: ts + 690}}
	f.ID = "t2"
	f.Order = "e2"
	f.At = ts + 900
	f.Quantity = "0.6"
	f.Quote = "60"
	f.FeeUSDT = "0.03"
	other.Trades = []rb.Trade{f}
	pos := map[string]rb.Position{"ETHUSDT": {Before: "1", After: "2", Other: "0"}}
	z := rb.Settlement{Scope: a.Scope, Batch: a.Batch, Preview: a.Preview, At: ts + 1100, NextReview: ts + 2000, Snapshot: "before", AfterSnapshot: "after", NextSnapshot: "next", Before: "10000", End: "10502.95", Gross: "5", Funding: "-2", Transfers: "500", Fees: "0.05", Notional: "100", Automatic: true, Positions: pos}
	return []rb.Order{o, other}, z
}
func TestPortfolioLiveActualFillsAndLimits(t *testing.T) {
	_, _, a, _ := scopeReview(t, "ETHUSDT", false)
	orders, z := orderSample(a)
	s, e := rb.CheckOrders(a, orders, z.At)
	if e != nil || s.Trades != 2 || s.Quantity["ETHUSDT"].RatString() != "1" || s.Notional.RatString() != "100" || s.Fees.RatString() != "1/20" {
		t.Fatal("cumulative and unique fill amounts", e)
	}
	for i, bad := range []func([]rb.Order){
		func(v []rb.Order) { v[1].Client = "c1" }, func(v []rb.Order) { v[1].Quantity = "1" },
		func(v []rb.Order) { v[1].Sent = v[0].Terminal - 1 }, func(v []rb.Order) { v[0].Trades[1].Quote = "30" },
		func(v []rb.Order) { v[1].Trades[0].Maker = false }, func(v []rb.Order) { v[1].Trades[0].At = z.At + 1 },
		func(v []rb.Order) { v[1].Trades[0].FeeUSDT = "" }, func(v []rb.Order) { v[1].Cumulative = "0.55" },
		func(v []rb.Order) { v[1].Symbol = "HYPEUSDT" }, func(v []rb.Order) { v[1].TIF = "GTC" },
		func(v []rb.Order) { v[1].Price = "99.9" }, func(v []rb.Order) { v[1].Trades[0].Order = "alien" },
		func(v []rb.Order) { v[1].Rechecked = false }, func(v []rb.Order) { v[0].CancelOrder = "other" },
		func(v []rb.Order) { v[1].Account = "other" }, func(v []rb.Order) { v[0].Trades[0].Side = "SELL" },
	} {
		v, _ := orderSample(a)
		bad(v)
		if _, e = rb.CheckOrders(a, v, z.At); e == nil {
			t.Fatal("invalid evidence accepted", i)
		}
	}
	orders[1].Status = "UNKNOWN"
	if _, e = rb.CheckOrders(a, orders, z.At); e != rb.ErrPending {
		t.Fatal("unknown terminal")
	}
	finishLiveCheck(t)
}
func TestPortfolioLiveTerminalSettlement(t *testing.T) {
	_, _, a, _ := scopeReview(t, "ETHUSDT", false)
	orders, z := orderSample(a)
	if e := rb.Reconcile(a, orders, z); e != nil {
		t.Fatal("valid settlement", e)
	}
	for i, edit := range []func(*rb.Settlement){
		func(z *rb.Settlement) { z.Fees = "0" }, func(z *rb.Settlement) { z.Transfers = "0" }, func(z *rb.Settlement) { z.Funding = "0" },
		func(z *rb.Settlement) { z.End = "9999" }, func(z *rb.Settlement) { z.Working = 1 }, func(z *rb.Settlement) { z.Unknown = 1 },
		func(z *rb.Settlement) { z.Positions["ETHUSDT"] = rb.Position{Before: "1", Other: "0", After: "3"} },
		func(z *rb.Settlement) { z.Automatic = false }, func(z *rb.Settlement) { z.At = orders[1].Terminal - 1 },
		func(z *rb.Settlement) { z.Scope.Owner++ }, func(z *rb.Settlement) { z.Notional = "100.01" },
	} {
		_, x := orderSample(a)
		edit(&x)
		if rb.Reconcile(a, orders, x) == nil {
			t.Fatal("ledger divergence", i)
		}
	}
	// 07:59 on the same Beijing day must survive. Only yesterday's order expires.
	bj := time.FixedZone("BJ", 8*3600)
	cutoff := time.Date(2027, 1, 7, 8, 0, 0, 0, bj)
	for _, hours := range []int{-33, -32, -9, -8, -1, 0} {
		created := cutoff.Add(time.Duration(hours) * time.Hour)
		if rb.Due("HYPEUSDT", created.UnixMilli(), cutoff.UnixMilli(), 0) != (hours == -32 || hours == -9) {
			t.Fatal("day boundary", hours)
		}
	}
	if rb.Due("ETHUSDT", cutoff.Add(-32*time.Hour-time.Millisecond).UnixMilli(), cutoff.UnixMilli(), 0) {
		t.Fatal("older than yesterday")
	}
	t0 := cutoff.Add(-time.Minute).UnixMilli()
	if rb.Due("ETHUSDT", t0, cutoff.UnixMilli(), 0) || rb.Due("SOXSUSDT", t0, cutoff.UnixMilli(), cutoff.Add(time.Hour).UnixMilli()) || !rb.Due("SOXSUSDT", t0, cutoff.UnixMilli(), cutoff.UnixMilli()) {
		t.Fatal("expiry clocks")
	}
	finishLiveCheck(t)
}
func TestPortfolioLiveNextReviewNoDuplicate(t *testing.T) {
	j, restart := preflightJournal(t)
	at, u, a, p := scopeReview(t, "ETHUSDT", false)
	a.Scope.Account = "settlement"
	u.Scope = a.Scope
	u.ApprovedDigest = rb.Digest(a)
	if j.Start(a.Scope.Account, "250") != nil {
		t.Fatal("setup")
	}
	if ok, e := j.Reserve(1, u, a, p, at); !ok || e != nil {
		t.Fatal(e)
	}
	orders, z := orderSample(a)
	z.Unknown = 1
	if e := j.Settle(1, a, orders, z); e != rb.ErrPending {
		t.Fatal("unknown released funds", e)
	}
	j = restart()
	b, e := j.Balance(a.Scope.Account)
	if e != nil || b.Reserved != "101" {
		t.Fatal("restart lost obligation")
	}
	z.Unknown = 0
	forged := z
	forged.Before = "11000"
	forged.End = "11502.95"
	if e = j.Settle(1, a, orders, forged); e != rb.ErrBlocked {
		t.Fatal("forged opening account reconciled")
	}
	forged = z
	forged.Positions = map[string]rb.Position{"ETHUSDT": {Before: "8", Other: "0", After: "9"}}
	if e = j.Settle(1, a, orders, forged); e != rb.ErrBlocked {
		t.Fatal("forged inventory reconciled")
	}
	if e = j.Settle(1, a, orders, z); e != nil {
		t.Fatal(e)
	}
	j = restart()
	if e = j.Settle(1, a, orders, z); e != nil {
		t.Fatal("reconciliation not idempotent", e)
	}
	b, e = j.Balance(a.Scope.Account)
	if e != nil || b.Reserved != "0" {
		t.Fatal("terminal reserve", b.Reserved)
	}
	if again, e := j.Reserve(1, u, a, p, at); e != nil || again {
		t.Fatal("replayed order")
	}
	z.NextSnapshot = z.AfterSnapshot
	if e := j.Settle(1, a, orders, z); e == nil {
		t.Fatal("rewrote settled snapshot")
	}
	if os.Getenv("RB_EPHEMERAL_PG") == "1" {
		t.Log("RB_POSTGRES_OK")
	}
	finishLiveCheck(t)
}
