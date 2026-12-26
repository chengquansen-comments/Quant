package p03lab

import (
	"math"
	"testing"
)

func TestSideBudget(t *testing.T) {
	c := Config{Mode: "forecast", Perp: true, Cap: 3, Scale: 1, Budget: .35, Fee: .001}
	s := []Signal{{Long: .03, LossLong: .1}, {Short: .06, LossShort: .1}}
	first := Step(c, s, 0, Choice{Asset: -1})
	if first.Asset != 1 || first.Side != -1 || first.Exposure != 1.5 {
		t.Fatal(first)
	}
	if math.Abs(Step(c, s, 0, first).Exposure-1.75) > 1e-9 {
		t.Fatal("size")
	}
	if Step(c, s, .35, first).Asset != -1 {
		t.Fatal("locked")
	}
	c.Perp = false
	if Step(c, s, 0, first).Side != 1 {
		t.Fatal("stock short")
	}
}
func TestFunding(t *testing.T) {
	for _, side := range []float64{-1, 1} {
		s := Signal{Long: side, Short: -side}
		c := Config{Mode: "raw", Cap: 1, Perp: true, Scale: 1, Fraction: 1}
		tape := []Session{{Quotes: []Bar{{100, 100, 91, 101, 102, 1}}, Scores: []Signal{s}},
			{Quotes: []Bar{{110, 110, 110, 110, 110, 0}}, Scores: []Signal{s}}}
		r := Run(c, tape, 0)
		if math.Abs(r.Rows[1].Equity-(1+side*.09)) > 1e-12 || r.Rows[1].Asset != -1 {
			t.Fatal(r)
		}
	}
}
func TestStressReject(t *testing.T) {
	c := Config{Mode: "raw", Perp: true, Cap: 3, Scale: 1, Fraction: 1}
	b := Session{Quotes: []Bar{{100, 100, 67, 101, 101, 0}}, Scores: []Signal{{Long: .05}}}
	r := Run(c, []Session{b, b}, 0)
	if r.Status != "stress_failure" || len(r.Rows) != 1 {
		t.Fatal(r)
	}
}
