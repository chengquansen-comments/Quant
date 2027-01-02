package api

import (
	"context"
	pb "quantsaas/internal/quant/positionbasis"
	pp "quantsaas/internal/saas/portfoliopaper"
	"testing"
	"time"
)

func (f *isolatedFeed) History(_ context.Context, s pp.Scope, sel pb.Selection, end string) ([]pp.Interval, error) {
	var out []pp.Interval
	for i, m := range f.days {
		d := m.Session.Day
		if d < sel.Date || d > end {
			continue
		}
		at, _ := m.Session.Decision()
		marks := map[string]string{}
		for _, p := range f.sample(at).Positions {
			marks[p.Symbol] = "2000"
		}
		period := pp.Interval{Market: m, Marks: marks, Funding: "0", AsOf: at, Complete: true}
		if len(out) > 0 {
			period.Funding = "-2"
			period.Fills = []pp.Fill{{Symbol: "ETHUSDT", Order: "p", ID: d, Side: "BUY", Qty: "1", Price: "1900", Fee: "0.38", MS: out[len(out)-1].AsOf + 120000}}
		}
		if f.missing == i+1 {
			continue
		}
		out = append(out, period)
	}
	return out, nil
}
func from(date, seed string) portfolioCommand {
	cmd := trial()
	cmd.Policy.Selection = pb.Selection{Mode: pb.Dated, Date: date, Seed: seed}
	return cmd
}
func TestPortfolioSystemReplayFromFlatTwoSeeds(t *testing.T) {
	f := fixture(t)
	f.now = time.Date(2027, 1, 5, 21, 20, 0, 0, time.UTC)
	for _, v := range []struct{ date, seed, effective, want string }{
		{"2026-12-31", "80000", "2026-12-31", "80195.24"},
		{"2027-01-01", "120000", "2027-01-04", "120097.62"},
	} {
		cmd := from(v.date, v.seed)
		p := f.preview(t, cmd)
		if p.Capital != v.want || p.Effective != v.effective || p.Equity != "80000" || p.Lines[1].TargetUSDT == "0" {
			t.Fatal("path", p.Capital, p.Effective)
		}
		f.modify = func(b *pp.Bundle) { b.Current.Equity = "62000"; b.Current.Available = "50000" }
		q := f.preview(t, cmd)
		if q.PreviewID == p.PreviewID || q.Equity != "62000" || q.Capital != v.want || q.Total != p.Total || q.Lines[1].TargetQuantity != p.Lines[1].TargetQuantity {
			t.Fatal("external transfer")
		}
		f.modify = nil
	}
	cmd := from("2026-12-31", "80000")
	p := f.preview(t, cmd)
	cmd.PreviewID = p.PreviewID
	if status, b := f.call("funding", cmd); status != 200 {
		t.Fatal("save", status, string(b))
	}
	daily, err := f.Tick(context.Background())
	if err != nil || daily.Capital != p.Capital || daily.Total != p.Total {
		t.Fatal("daily saved setting", err)
	}
}
func TestPortfolioSystemMissingSettlementStops(t *testing.T) {
	f := fixture(t)
	f.now = time.Date(2027, 1, 5, 21, 20, 0, 0, time.UTC)
	cmd := from("2026-12-31", "80000")
	p := f.preview(t, cmd)
	cmd.PreviewID = p.PreviewID
	for _, f.missing = range []int{1, 2, 3} {
		for _, act := range []string{"preview", "funding"} {
			if status, _ := f.call(act, cmd); status != 409 {
				t.Fatal("missing settlement accepted", act)
			}
		}
	}
}
