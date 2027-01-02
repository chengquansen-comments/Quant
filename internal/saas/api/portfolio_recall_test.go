package api

import (
	"context"
	"errors"
	"math"
	pp "quantsaas/internal/saas/portfoliopaper"
	"testing"
	"time"
)

type recallFeed struct {
	*isolatedFeed
	proposal pp.Demand
}

func (f *recallFeed) RecallDemand() pp.Demand { return f.proposal }
func TestPortfolioSystemCrossSleeveRecall(t *testing.T) {
	f := fixture(t)
	f.now = time.Date(2027, 1, 4, 21, 20, 0, 0, time.UTC)
	feed := &recallFeed{f, pp.Demand{Scope: f.scope, Session: f.days[1].Session, Core: [7]float64{0, .3, .125, .0125, -.12}, Requested: [4]float64{.105}}}
	if err := f.Release(); err != nil {
		t.Fatal(err)
	}
	srv, err := pp.New(f.db.DB, simWorker, f.scope, feed, func() time.Time { return f.now })
	if err != nil {
		t.Fatal(err)
	}
	// 6400 U prior holding. Outstanding sells still tie up the full position.
	qty, side, left := "64", "SELL", "10"
	f.modify = func(b *pp.Bundle) {
		a := &b.Current
		a.Positions = append(a.Positions, pp.Position{Symbol: "LLYUSDT", Held: qty, Mark: "100", Entry: "95", Step: "1", Age: 4})
		if left != "0" {
			a.Orders = []pp.Order{{ID: "third", Symbol: "LLYUSDT", Side: side, State: "NEW", Created: a.AsOf, Qty: left, Filled: "0", Limit: "100"}}
		}
	}
	read := func() *pp.ObligationHold {
		t.Helper()
		_, e := srv.ReviewFrame(context.Background(), f.db.DB, 17, 9, trial().Policy.Selection)
		var hold *pp.ObligationHold
		if !errors.As(e, &hold) {
			t.Fatalf("missing recall evidence: %v", e)
		}
		return hold
	}
	check := func(actual, want float64) {
		t.Helper()
		if math.Abs(actual-want) > 1e-7 {
			t.Fatalf("%v != %v", actual, want)
		}
	}
	a := read()
	check(a.Blocked, 2000)
	check(a.Returned, 0)
	check(a.Committed, 6400)
	if !a.NextRecall {
		t.Fatal("missing continuation")
	}
	// Second verified adjacent demand. The working exit reduces the sell gap once.
	f.now = f.now.Add(24 * time.Hour)
	feed.proposal.Session = f.days[2].Session
	feed.proposal.PriorRecall = a.NextRecall
	feed.proposal.Requested[0] = .08
	b := read()
	check(b.Returned, 4000)
	check(b.Committed, 6400)
	check(b.Uncovered, 3000)
	qty, left = "60", "6"
	c := read()
	check(c.Committed, 6000)
	check(c.Uncovered, 3000)
	// Outstanding addition is charged even while the replacement stays disabled.
	side, left = "BUY", "5"
	d := read()
	check(d.Committed, 6500)
	// Covering one core via inventory or pending removes simultaneous demand.
	feed.proposal.Core[4] = -.00625
	e := read()
	check(e.Returned, 0)
	if e.NextRecall {
		t.Fatal("single gap triggered recall")
	}
	feed.proposal.Core[4] = -.12
	before := f.modify
	f.modify = func(b *pp.Bundle) {
		before(b)
		a := &b.Current
		a.Orders = append(a.Orders, pp.Order{ID: "core", Symbol: "SOXSUSDT", Side: "SELL", State: "NEW", Created: a.AsOf, Qty: "4.55", Filled: "0", Limit: "2000"})
	}
	check(read().Returned, 0)
	rows, e2 := srv.Instructions()
	if e2 != nil || len(rows) != 0 {
		t.Fatal("review created orders")
	}
}
