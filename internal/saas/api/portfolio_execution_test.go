package api

import (
	pp "quantsaas/internal/saas/portfoliopaper"
	"testing"
	"time"
)

func batch(t *testing.T) (*isolatedFeed, []pp.Instruction) {
	t.Helper()
	f := fixture(t)
	cmd := approved(t, f)
	if status, b := f.call("paper", cmd); status != 200 {
		t.Fatal(status, string(b))
	}
	rows, e := f.Instructions()
	if e != nil || len(rows) != 4 {
		t.Fatal(e, len(rows))
	}
	return f, rows
}
func book(f *isolatedFeed) pp.Quote {
	return pp.Quote{Bid: "1999.9", Ask: "2000.1", Tick: "0.1", MS: f.now.UnixMilli()}
}
func event(t *testing.T, f *isolatedFeed, r pp.Instruction, u pp.Update) pp.Record {
	t.Helper()
	z, e := f.Advance(r.ID, u)
	if e != nil {
		t.Fatal(r.Symbol, u.Event, e)
	}
	return z
}
func open(t *testing.T, f *isolatedFeed, r pp.Instruction) pp.Record {
	z := event(t, f, r, pp.Update{Event: "SEND", Book: book(f)})
	if len(z.Attempts) != 1 || z.Attempts[0].Price != r.Limit || z.Attempts[0].Client != r.Client {
		t.Fatal("lost recommendation")
	}
	return event(t, f, r, pp.Update{Event: "ACK", Client: r.Client, Created: f.now.UnixMilli()})
}
func fill(f *isolatedFeed, r pp.Instruction, qty string) pp.Fill {
	return pp.Fill{ID: "trade-1", Order: r.Client, Symbol: r.Symbol, Qty: qty, Price: r.Limit, Fee: "0", Side: r.Side, MS: f.now.UnixMilli()}
}
func TestPortfolioSystemFourLegPaperLifecycle(t *testing.T) {
	f, rows := batch(t)
	for _, r := range rows {
		if (r.Symbol == "ETHUSDT" || r.Symbol == "SOLUSDT") != r.Reduce || (r.Symbol == "HYPEUSDT") != (r.Side == "BUY") {
			t.Fatal(r.Symbol, r.Side, r.Reduce)
		}
		if r.Symbol == "ETHUSDT" {
			stale := book(f)
			stale.MS -= 2001
			if _, e := f.Advance(r.ID, pp.Update{Event: "SEND", Book: stale}); e == nil {
				t.Fatal("stale book")
			}
		}
		z := open(t, f, r)
		if z.Remaining != r.Qty || z.Open == "0" {
			t.Fatal("outstanding")
		}
		tr := fill(f, r, r.Qty)
		if r.Symbol == "SOLUSDT" {
			tr.Qty = "0.01"
		}
		u := pp.Update{Event: "FILL", Client: r.Client, Trades: []pp.Fill{tr, tr}}
		z = event(t, f, r, u)
		again := event(t, f, r, u)
		if z.Filled != tr.Qty || z.Notional == "0" || again.Notional != z.Notional || len(again.Fills) != 1 {
			t.Fatal("duplicate")
		}
		if r.Symbol == "SOLUSDT" {
			if z.Notional != "20" || z.Open == "0" {
				t.Fatal("partial")
			}
			z = event(t, f, r, pp.Update{Event: "CANCELED", Client: r.Client})
			if z.Open != "0" || z.Remaining == "0" {
				t.Fatal("cancel lost unfilled")
			}
		} else if z.Open != "0" || z.Remaining != "0" {
			t.Fatal("terminal")
		}
	}
}
func TestPortfolioSystemUnknownOrderRecovery(t *testing.T) {
	f, rows := batch(t)
	r := rows[0]
	event(t, f, r, pp.Update{Event: "SEND", Book: book(f)})
	event(t, f, r, pp.Update{Event: "TIMEOUT", Client: r.Client})
	f.attach(t, simWorker)
	for _, u := range []pp.Update{{Event: "SEND", Book: book(f)}, {Event: "POST_ONLY", Client: r.Client, Absent: true}, {Event: "ACK", Client: "alien", Created: f.now.UnixMilli()}} {
		if _, e := f.Advance(r.ID, u); e == nil {
			t.Fatal("duplicated or wrong ID")
		}
	}
	z := event(t, f, r, pp.Update{Event: "ACK", Client: r.Client, Created: f.now.UnixMilli()})
	if len(z.Attempts) != 1 {
		t.Fatal("resubmitted unknown")
	}
	r = rows[1]
	z = event(t, f, r, pp.Update{Event: "SEND", Book: book(f)})
	for j := 0; j < 3; j++ {
		last := z.Attempts[len(z.Attempts)-1]
		if _, err := f.Advance(r.ID, pp.Update{Event: "POST_ONLY", Client: last.Client}); err == nil {
			t.Fatal("unreconciled retry")
		}
		event(t, f, r, pp.Update{Event: "POST_ONLY", Client: last.Client, Absent: true})
		f.now = f.now.Add(200 * time.Millisecond)
		q := book(f)
		q.Bid = "2000"
		q.Ask = "2000.1"
		if j < 2 {
			z = event(t, f, r, pp.Update{Event: "SEND", Book: q})
			if z.Attempts[j+1].Price != []string{"2000.2", "2000.3"}[j] || z.Attempts[j+1].Client == last.Client {
				t.Fatal("maker retry")
			}
		} else if _, e := f.Advance(r.ID, pp.Update{Event: "SEND", Book: q}); e == nil {
			t.Fatal("retry cap")
		}
	}
}
