package api

import (
	"context"
	"encoding/json"
	pp "quantsaas/internal/saas/portfoliopaper"
	"quantsaas/internal/saas/store"
	"testing"
	"time"
)

// The feed only supplies observations and responses. It cannot supply the target
// or directly change the approval, account, receipts or paper order table.
func (f *isolatedFeed) PaperQuote(ctx context.Context, sym string) (pp.Quote, error) {
	if f.offline {
		return pp.Quote{}, context.DeadlineExceeded
	}
	return book(f), nil
}
func (f *isolatedFeed) PaperReport(ctx context.Context, r pp.Instruction, a pp.Attempt) (pp.Update, error) {
	if f.offline {
		return pp.Update{}, context.DeadlineExceeded
	}
	if r.State == "SENT" || r.State == "UNKNOWN" {
		return pp.Update{Event: "ACK", Client: a.Client, Created: a.MS}, nil
	}
	if r.State == "WORKING" && r.Symbol == "ETHUSDT" {
		tr := fill(f, r, "0.01")
		return pp.Update{Event: "FILL", Client: a.Client, Trades: []pp.Fill{tr, tr}}, nil
	}
	return pp.Update{}, nil
}
func TestPortfolioSystemNoChatEndToEnd(t *testing.T) {
	f := fixture(t)
	ctx := context.Background()
	f.now = time.Date(2027, 1, 5, 21, 20, 0, 0, time.UTC)
	if r, e := f.Tick(ctx); e != nil || r == nil || r.OrdersEnabled {
		t.Fatal(e)
	}
	if e := f.ProcessPaper(ctx); e != nil {
		t.Fatal(e)
	}
	if r, e := f.Instructions(); e != nil || len(r) != 0 {
		t.Fatal("intent before approval")
	}
	cmd := approved(t, f)
	if st, _ := f.call("paper", cmd); st != 200 {
		t.Fatal(st)
	}
	if e := f.ProcessPaper(ctx); e != nil {
		t.Fatal(e)
	}
	f.attach(t, simWorker)
	for i := 0; i < 2; i++ {
		if e := f.ProcessPaper(ctx); e != nil {
			t.Fatal(e)
		}
	}
	orders, e := f.Instructions()
	if e != nil || len(orders) != 4 || orders[0].State != "PARTIAL" || orders[1].State != "WORKING" {
		t.Fatal("did not advance after confirmation")
	}
	f.now = f.now.Add(time.Minute)
	cmd.RequestID = "new-approval-002"
	cmd.PreviewID = f.preview(t, cmd).PreviewID
	if st, _ := f.call("paper", cmd); st != 409 {
		t.Fatal("duplicate batch under new preview")
	}
	f.now = time.Date(2027, 1, 7, 8, 0, 0, 0, pp.Beijing)
	if e = f.ProcessPaper(ctx); e != nil {
		t.Fatal(e)
	}
	orders, e = f.Instructions()
	if e != nil || len(orders) != 4 {
		t.Fatal("batch repeated")
	}
	for _, r := range orders {
		var tape pp.Record
		if r.State != "EXPIRED" || json.Unmarshal(r.Tape, &tape) != nil || tape.Open != "0" || len(tape.Attempts) != 1 || tape.Attempts[0].TIF != "GTX" {
			t.Fatal("expiry", r.Symbol, r.State)
		}
		if r.Symbol == "ETHUSDT" && (tape.Notional != "20" || tape.Filled != "0.01") {
			t.Fatal("fill not reconciled")
		}
	}
	var n int64
	for model, num := range map[any]int64{&store.PortfolioPaperBatch{}: 1, &store.TradingRequest{}: 0, &store.ManualUMOrder{}: 0, &store.ManualSOXSOrder{}: 0} {
		if e = f.db.Model(model).Count(&n).Error; e != nil || n != num {
			t.Fatal("paper leaked")
		}
	}
}
func TestPortfolioSystemDisabledThirdAndObligations(t *testing.T) {
	f := fixture(t)
	cmd := approved(t, f)
	for _, held := range []string{"0", "1"} {
		f.modify = func(b *pp.Bundle) {
			x := b.Current.Positions[1]
			x.Symbol = "BZUSDT"
			x.Held = held
			b.Current.Positions = append(b.Current.Positions, x)
			if held == "0" {
				b.Current.Orders = []pp.Order{{ID: "outside", Symbol: "BZUSDT", Created: b.Current.AsOf, Qty: "1", Filled: "0", Limit: "60", Side: "BUY", State: "NEW"}}
			}
		}
		if status, _ := f.call("preview", cmd); status != 409 {
			t.Fatal("old third obligation ignored")
		}
		if status, _ := f.call("paper", cmd); status != 409 {
			t.Fatal("unauthorized third")
		}
	}
	f.modify = nil
	if status, _ := f.call("paper", cmd); status != 200 {
		t.Fatal("core blocked after recovery")
	}
	rows, e := f.Instructions()
	if e != nil || len(rows) != 4 {
		t.Fatal("core queue")
	}
	for _, r := range rows {
		if r.Symbol == "BZUSDT" {
			t.Fatal("third opened")
		}
	}
}
