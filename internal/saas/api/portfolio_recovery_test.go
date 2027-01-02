package api

import (
	"context"
	"encoding/json"
	pp "quantsaas/internal/saas/portfoliopaper"
	"testing"
	"time"
)

func TestPortfolioSystemAgentOfflineAndRestart(t *testing.T) {
	f := fixture(t)
	ctx := context.Background()
	before := f.preview(t, trial())
	cmd := trial()
	cmd.PreviewID = before.PreviewID
	f.now = time.Date(2027, 1, 5, 21, 20, 0, 0, time.UTC)
	f.offline = true
	if _, e := f.Tick(ctx); e == nil {
		t.Fatal("offline")
	}
	f.offline = false
	for i, mutate := range []func(*pp.Bundle){
		func(b *pp.Bundle) { b.Closes = nil },
		func(b *pp.Bundle) { b.Closes = b.Closes[:1] },
		func(b *pp.Bundle) { b.Current.Scope.UID++ },
		func(b *pp.Bundle) { b.Current.Expected++ },
		func(b *pp.Bundle) { b.Current.AsOf -= 900000 },
		func(b *pp.Bundle) { b.Current.Scope.Registration = "other" },
		func(b *pp.Bundle) { b.Current.Conditional = false },
	} {
		f.modify = mutate
		if status, _ := f.call("preview", trial()); status == 200 {
			t.Fatalf("stale plan accepted %d", i)
		}
		if status, _ := f.call("funding", cmd); status == 200 {
			t.Fatal("stale approval")
		}
	}
	var n int64
	if f.db.Model(&pp.Receipt{}).Count(&n).Error != nil || n != 1 {
		t.Fatal("partial journal")
	}
	f.modify = nil
	f.attach(t, simWorker)
	r, e := f.Tick(ctx)
	if e != nil || r.Day != "2027-01-05" {
		t.Fatal("recovery", e)
	}
	if f.db.Model(&pp.Receipt{}).Count(&n).Error != nil || n != 3 {
		t.Fatal("missing close")
	}
	f.attach(t, simWorker)
	if status, _ := f.call("funding", cmd); status == 200 {
		t.Fatal("previous approval after restart")
	}
	if p := f.preview(t, trial()); p.Receipt != r.Receipt {
		t.Fatal("new receipt")
	}
	if e = f.db.Model(&pp.Receipt{}).Count(&n).Error; e != nil || n != 3 {
		t.Fatal("repeated")
	}
}
func TestPortfolioSystemShortCloseAndHoliday(t *testing.T) {
	f := fixture(t)
	ctx := context.Background()
	f.now = time.Date(2027, 1, 1, 21, 20, 0, 0, time.UTC)
	f.modify = func(b *pp.Bundle) {
		a := &b.Current
		a.Equity = "80500"
		a.Positions[1].Limits.QuoteSide = "BUY"
		a.Positions[1].Held = "1"
		a.Positions[1].Entry = "1999"
		a.Positions[1].Age = 1
		a.Orders = []pp.Order{{Symbol: "ETHUSDT", Side: "BUY", ID: "p", State: "PARTIAL", Limit: "2000", Qty: "1.5", Filled: "1", Created: a.AsOf - 2000}}
		x := pp.Fill{Order: "p", Symbol: "ETHUSDT", ID: "f", Side: "BUY", Qty: "1", Price: "1999", Fee: "1", MS: a.AsOf - 1000}
		a.Fills = []pp.Fill{x, x}
	}
	r, e := f.Tick(ctx)
	if e != nil || r.Day != "2026-12-31" || r.Equity != "80500" || r.Lines[1].Pending != "0.5" {
		t.Fatal("holiday", e)
	}
	var a pp.Checked
	var d pp.Daily
	var count int64
	if f.db.Model(&pp.Receipt{}).Count(&count).Error != nil || count != 1 || f.db.First(&d).Error != nil || json.Unmarshal(d.Activity, &a) != nil || a.FilledNotional != "1999" || a.OpenNotional != "1000" || len(a.Fills) != 1 {
		t.Fatal("holiday activity")
	}
	for _, v := range []struct{ at, day string }{
		{"2026-11-27T18:01:00Z", "2026-11-25"}, {"2026-11-27T20:00:00Z", "2026-11-27"},
		{"2026-07-06T19:59:59Z", "2026-07-02"}, {"2026-07-06T20:00:00Z", "2026-07-06"},
		{"2027-01-04T20:59:59Z", "2026-12-31"}, {"2027-01-04T21:00:00Z", "2027-01-04"},
	} {
		at, _ := time.Parse(time.RFC3339, v.at)
		day, e := simWorker.Latest(ctx, at)
		if e != nil || day != v.day {
			t.Fatal(v.at, day, e)
		}
	}
}
