package reviewobserver

import (
	pb "quantsaas/internal/quant/positionbasis"
	pp "quantsaas/internal/saas/portfoliopaper"
	"strings"
	"testing"
	"time"
)

func example(sym string, held, weight, net, side string) Request {
	t := time.Date(2026, 12, 31, 21, 0, 0, 0, time.UTC)
	cut := t.UnixMilli()
	end := t.Add(20 * time.Minute).UnixMilli()
	limit := pb.Limits{QuoteSide: side, Limit: "100", BookMS: end - 200, Minimum: "5", MinimumQty: "0.01", InitialRate: 1, Shock: -.35, Tiers: [][3]float64{{1000000, .01, 0}}}
	if sym == "SOXSUSDT" {
		limit.Shock = .45
	}
	l := pb.Leg{Symbol: sym, Weight: weight, Mark: "100", Held: held, Step: "0.01", Pending: "0"}
	frame := pb.Frame{Version: pb.Version, Strategy: Strategy, Registration: Registration, AsOf: end, Receipt: strings.Repeat("b", 64), Day: "2026-12-31", Equity: "10000", Available: "6000", Legs: []pb.Leg{l}, Review: &pb.ReviewInputs{Limits: map[string]pb.Limits{sym: limit}}}
	return Request{Account: strings.Repeat("a", 64), Snapshot: strings.Repeat("c", 64), Session: pp.Session{Day: frame.Day, Previous: "2026-12-30", CloseMS: cut}, DecisionMS: cut, SignalThrough: cut, OriginalMS: cut + 500, BeginMS: end - 1000, EndMS: end, Frame: frame, Reference: map[string]string{sym: net}}
}
func TestObserverEightCoreSizingCases(t *testing.T) {
	for _, sym := range []string{"ETHUSDT", "SOLUSDT", "HYPEUSDT", "SOXSUSDT"} {
		for _, reduce := range []bool{true, false} {
			side, held, weight, net := "BUY", "1", "0.02", "1"
			if reduce {
				side, held, net = "SELL", "3", "-1"
			}
			if sym == "SOXSUSDT" {
				held = "-" + held
				weight = "-" + weight
				if reduce {
					side, net = "BUY", "1"
				} else {
					side, net = "SELL", "-1"
				}
			}
			r := example(sym, held, weight, net, side)
			x, e := Audit(r, time.UnixMilli(r.EndMS))
			if e != nil || x.Status != "READ_ONLY" || x.OrdersEnabled || x.Review == nil || x.Review.OrdersEnabled {
				t.Fatal(sym, e)
			}
			leg := x.Review.Lines[0]
			if leg.Side != side || leg.ReduceOnly != reduce || leg.Allowed != net || leg.Notional != "100" {
				t.Fatal(sym, leg)
			}
		}
	}
}
func TestObserverClocks(t *testing.T) {
	for i, mutate := range []func(*Request){
		func(x *Request) { x.SignalThrough++ }, func(x *Request) { x.DecisionMS++ }, func(x *Request) { x.BeginMS = x.EndMS - 60001 },
		func(x *Request) { x.Account = "" }, func(x *Request) { x.Frame.Registration = "old" }, func(x *Request) { x.OriginalMS = x.BeginMS + 1 },
		func(x *Request) { x.Frame.AsOf++ }, func(x *Request) { x.Reference["ETHUSDT"] = "2" }, func(x *Request) { x.Frame.Legs[0].Symbol = "BZUSDT" },
	} {
		r := example("ETHUSDT", "1", "0.02", "1", "BUY")
		mutate(&r)
		if _, e := Audit(r, time.UnixMilli(r.EndMS)); e == nil {
			t.Fatal(i)
		}
	}
	r := example("ETHUSDT", "1", "0.02", "1", "BUY")
	if _, e := Audit(r, time.UnixMilli(r.EndMS).Add(15*time.Minute)); e == nil {
		t.Fatal("expired")
	}
}
func TestObserverExistingSell(t *testing.T) {
	r := example("HYPEUSDT", "3", "0.02", "CONFLICT", "SELL")
	r.Frame.Legs[0].Pending = "-1.5"
	held, e := Audit(r, time.UnixMilli(r.EndMS))
	if e != nil || held.Status != "HOLD_EXISTING_ORDER" || held.Review != nil || len(held.Conflicts) != 1 {
		t.Fatal(e)
	}
	r.Frame.Legs[0].Pending = "-0.5"
	if _, e = Audit(r, time.UnixMilli(r.EndMS)); e == nil {
		t.Fatal("unconfirmed conflict")
	}
	r.Reference["HYPEUSDT"] = "-0.5"
	partial, e := Audit(r, time.UnixMilli(r.EndMS))
	if e != nil || partial.Review.Lines[0].Allowed != "-0.5" {
		t.Fatal(e)
	}
	r.Frame.Legs[0].Pending = "-0.3"
	r.Frame.Legs[0].Held = "2.8"
	moved, e := Audit(r, time.UnixMilli(r.EndMS))
	if e != nil || moved.Review.Lines[0].Allowed != "-0.5" {
		t.Fatal(e)
	}
}
