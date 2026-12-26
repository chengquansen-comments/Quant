package p04lab

import (
	"math"
	p "quantsaas/internal/saas/p03lab"
	"testing"
)

func TestRecoveryAndShortFilter(t *testing.T) {
	s := []Opportunity{{Fast: -.06, Slow: -.1, DailyVol: .02, Up: -.1, Down: .02}}
	if Step("two", 3, .03, false, s, State{}).Gross != 0 {
		t.Fatal("short ETF")
	}
	first := Step("two", 3, .03, true, s, State{})
	if first.Gross != .75 || first.Direction != -1 {
		t.Fatal(first)
	}
	if Step("two", 3, .03, true, s, first).Gross != 1.5 {
		t.Fatal("recovery")
	}
	s[0].Down = -1
	if Step("filter", 3, .03, true, s, first).Gross != 0 {
		t.Fatal("weak confirmation")
	}
}
func TestExposureAndOrder(t *testing.T) {
	x := p.Bar{Px: 1, Mark: 1, Low: .99, High: 1.01, Peak: 1.01}
	d := p.Session{Quotes: []p.Bar{x, x}}
	a := Opportunity{Fast: .1, Slow: .1, DailyVol: .02}
	b := Opportunity{Fast: .3, Slow: .2, DailyVol: .02}
	c := p.Config{Mode: "two", Perp: true, Cap: 2, Fraction: 1, Fee: .001}
	s := [][]Opportunity{{b, a}, {a, b}, {a, b}, {a, b}}
	sim := Run([]p.Session{d, d, d, d}, s, 0, c, .03)
	if sim.Rows[0].Asset != 0 || sim.Rows[1].Asset != 1 || math.Abs(sim.Rows[2].Nominal/sim.Rows[2].Equity-1.5) > 1e-9 {
		t.Fatal(sim)
	}
	c.Fraction = .5
	sim = Run([]p.Session{d, d, d, d}, s, 0, c, .03)
	if sim.Rows[1].Asset != 0 || sim.Rows[1].Reason != "partial_exit" || sim.Rows[2].Asset != 1 {
		t.Fatal(sim)
	}
}
