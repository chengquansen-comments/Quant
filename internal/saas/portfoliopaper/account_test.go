package portfoliopaper

import (
	pb "quantsaas/internal/quant/positionbasis"
	"testing"
)

func example(t int64) Snapshot {
	return Snapshot{Scope: Scope{17, 42, "Z8.MS275E@0.1.0", "415035a8f0b359939dc2e959a9c3dae3b1a8d3ae41812fa285389347cb6d3d65"}, From: t - 60000, AsOf: t, Equity: "80000", Available: "65000", Ordinary: true, Conditional: true, Trades: true, Pages: 1, Expected: 1,
		Positions: []Position{{"ETHUSDT", "2", "2000", "2000", "0.01", 3, pb.Limits{}}}, Orders: []Order{{"ETHUSDT", "a", "BUY", "3", "2", "1999", "PARTIAL", t - 30000, false}},
		Fills: []Fill{{"ETHUSDT", "a", "1", "BUY", "2", "1998", "1", t - 2000}}}
}
func TestPortfolioLoopAccount(t *testing.T) {
	now := ts("2027-01-04T21:20:00Z")
	a := example(now)
	a.Fills = append(a.Fills, a.Fills[0])
	a.Orders = append(a.Orders, a.Orders[0])
	c, e := Reconcile(a, a.Scope, now)
	if e != nil || c.Pending["ETHUSDT"] != "1" || len(c.Fills) != 1 || c.FilledNotional != "3996" || c.OpenNotional != "1999" {
		t.Error("partial/dedup", e)
	}
	for i, change := range []func(*Snapshot){
		func(a *Snapshot) { a.Expected++ }, func(a *Snapshot) { a.Scope.UID++ }, func(a *Snapshot) { a.Conditional = false },
		func(a *Snapshot) { a.AsOf -= 900000 }, func(a *Snapshot) { a.Orders[0].State = "UNKNOWN" },
		func(a *Snapshot) { a.Fills[0].MS++; a.Fills = append(a.Fills, example(now).Fills[0]) },
		func(a *Snapshot) { a.Orders[0].Filled = "1" }, func(a *Snapshot) { a.Orders[0].Conditional = true },
	} {
		b := example(now)
		change(&b)
		if _, e := Reconcile(b, a.Scope, now); e == nil {
			t.Error("bad snapshot accepted", i)
		}
	}
}
