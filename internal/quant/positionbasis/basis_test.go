package positionbasis

import (
	"testing"
)

func sample() Frame {
	return Frame{Version: Version, Strategy: "test@1", Registration: "v1", Receipt: "c", Day: "2026-12-30", AsOf: 100, Equity: "75000", Available: "7000",
		Curve: []Close{{"2026-12-28", "1", "2026-12-24"}, {"2026-12-29", "1.1", "2026-12-28"}, {"2026-12-30", "1.045", "2026-12-29"}},
		Legs:  []Leg{{"ETHUSDT", "0.2", "400", "0.01", "30", "2"}, {"SOXSUSDT", "-0.05", "40", "0.01", "-90", "-5"}}}
}
func TestDatedCompounding(t *testing.T) {
	f := sample()
	s := Selection{Dated, "2026-12-26", "80000"}
	p, e := Calculate(f, s)
	if e != nil || p.Effective != "2026-12-28" || p.Factor != "1.045" || p.Capital != "83600" || p.Gross != "20900" || p.OrdersEnabled {
		t.Fatal(p, e)
	}
	if p.Legs[0].TargetUSDT != "16720" || p.Legs[0].Delta != "9.8" || p.Legs[1].After != "-104.5" || p.Legs[1].Delta != "-9.5" {
		t.Fatal(p.Legs)
	}
	f.Equity = "30000"
	f.Available = "10"
	q, e := Calculate(f, s)
	if e != nil || q.BasisID != p.BasisID || q.GrossToEquity == p.GrossToEquity || q.Legs[1] != p.Legs[1] || q.OrdersEnabled {
		t.Fatal(q, e)
	}
	f.Equity = "150000"
	r, e := Calculate(f, s)
	if e != nil || r.Capital != p.Capital || r.Legs[0].TargetQuantity != p.Legs[0].TargetQuantity {
		t.Fatal(r, e)
	}
}
func TestUnifiedAndSwitch(t *testing.T) {
	f := sample()
	f.Legs = f.Legs[:1]
	s := Selection{Mode: Unified}
	a, err := Calculate(f, s)
	if err != nil || a.Capital != "75000" || a.Legs[0].Delta != "5.5" || a.GrossToEquity != "0.2" {
		t.Fatal(a, err)
	}
	f.Equity = "100000"
	b, err := Calculate(f, s)
	if err != nil || b.Capital != "100000" || b.Legs[0].Delta != "18" || a.BasisID == b.BasisID {
		t.Fatal(b, err)
	}
	d, err := Calculate(f, Selection{Dated, f.Day, "100000"})
	if err != nil || b.BasisID == d.BasisID || d.Factor != "1" || d.Capital != "100000" {
		t.Fatal(d, err)
	}
	f.Legs[0].Held = "31.5"
	f.Legs[0].Pending = "0.5"
	e, _ := Calculate(f, s)
	if e.Legs[0].Delta != b.Legs[0].Delta {
		t.Fatal("partial fill counted twice")
	}
}
func TestRejectUnknownOrGap(t *testing.T) {
	f := sample()
	for _, s := range []Selection{{}, {Unified, f.Day, "120"}, {Dated, "2026-12-24", "200"}, {Dated, "2026-12-31", "200"}, {Dated, "2026-02-30", "30"}, {Dated, f.Day, "1e4"}, {Dated, f.Day, "-1"}, {Dated, f.Day, "0"}, {Dated, f.Day, ""}} {
		if _, e := Calculate(f, s); e == nil {
			t.Fatal(s)
		}
	}
	for _, bad := range []func(*Frame){
		func(x *Frame) { x.Curve = nil }, func(x *Frame) { x.Curve[2].Previous = "2026-12-28" },
		func(x *Frame) { x.Curve[0].NAV = "0" }, func(x *Frame) { x.Curve = x.Curve[:2] },
		func(x *Frame) { x.Legs[0].Pending = "31" }, func(x *Frame) { x.Legs[1].Held = "50" },
		func(x *Frame) { x.Legs[0].Pending = "-0.1" }, func(x *Frame) { x.Legs[1].Mark = "0" },
		func(x *Frame) { x.Legs[0].Step = "0" }, func(x *Frame) { x.Legs[0].Symbol = "SOXSUSDT" },
		func(x *Frame) { x.Equity = "0" }, func(x *Frame) { x.Registration = "" }} {
		a := sample()
		bad(&a)
		if _, err := Calculate(a, Selection{Dated, "2026-12-26", "80000"}); err == nil {
			t.Fatal("invalid data accepted")
		}
	}
}
func TestRoundGapTowardsZero(t *testing.T) {
	f := sample()
	f.Legs = []Leg{{"A1USDT", "0.1", "3", "0.01", "4", "-0.10"}, {"A2USDT", "-0.1", "3", "0.01", "-4", "0.1"}}
	p, err := Calculate(f, Selection{Dated, f.Day, "100"})
	if err != nil || p.Legs[0].Delta != "-0.56" || p.Legs[1].Delta != "0.56" || p.Legs[0].After != "3.34" {
		t.Fatal(p, err)
	}
}

func TestRefreshKeepsOriginalSizing(t *testing.T) {
	f := sample()
	initial, err := Calculate(f, Selection{Dated, "2026-12-26", "80000"})
	if err != nil {
		t.Fatal(err)
	}
	f.AsOf++
	f.Equity = "120000"
	f.Legs[0].Held, f.Legs[0].Pending = "31", "1"
	next, err := Refresh(initial, f)
	if err != nil || next.BasisID != initial.BasisID || next.Legs[0].Delta != "9.8" ||
		next.Capital != "83600" || next.Equity != "120000" {
		t.Fatal(next, err)
	}
	f.Curve[2].NAV = "1.06"
	if _, err = Refresh(initial, f); err == nil {
		t.Fatal("changed net value allowed")
	}
	f.Receipt = "other"
	if _, err = Refresh(initial, f); err == nil {
		t.Fatal("stale approval allowed")
	}
}
