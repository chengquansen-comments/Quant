package ms275e

import (
	"math"
	"testing"
)

func TestOrderingAndNoCarryFromInventory(t *testing.T) {
	p := DefaultParams()
	day := "2026-01-02"
	s := State{Day: "2025-12-31"}
	first := Event{Day: day, Previous: s.Day, Phase: "basket", Market: &Market{Base: Alt{.3, .1, 0}, Valid: [3]bool{true, true, false}, Hold: Alt{0, 0, .7}, Profit: Alt{0, 0, 1}}}
	n, y, err := Step(s, first, p)
	if err != nil || y.Target[2] != 0 || s.Day == day || n.Day != day {
		t.Fatal("unapproved inventory entered target", err)
	}
	if _, _, err = Step(n, first, p); err == nil {
		t.Fatal("duplicate")
	}
	first.Previous = "2025-12-30"
	if _, _, err = Step(s, first, p); err == nil {
		t.Fatal("gap")
	}
	first.Previous = s.Day
	first.Market.Centre = math.NaN()
	if _, _, err = Step(s, first, p); err == nil {
		t.Fatal("NaN")
	}
}
func TestRecallAndUnsettled(t *testing.T) {
	s := State{Phase: "recall", Day: "2026-01-02"}
	a := Recall{Goal: []float64{.3}, Old: []float64{.2}, Plan: Core{.1, 0, 0, 0, -.2}}
	e := Event{Phase: "recall", Day: s.Day, Recall: &a}
	n, y, err := Step(s, e, DefaultParams())
	if err != nil || !n.Recalled || math.Abs(y.Third[0]-.275) > 1e-12 {
		t.Fatal(err, y)
	}
	a.Pending[0] = .1
	n, y, err = Step(s, e, DefaultParams())
	if err != nil || n.Recalled || y.Third[0] != .3 {
		t.Fatal("double reservation")
	}
	if math.Abs(credit(&Grant{Credit: []Pair{{.08, 0}, {.03, .09}}, Weak: 1}, 0)-.02) > 1e-12 {
		t.Fatal("credit FIFO")
	}
}
func TestSymmetricBasket(t *testing.T) {
	a := Market{Base: Alt{.3, .1, .2}, Demand: Alt{.1, .12, .2}, Valid: [3]bool{true, true, true}, Prior: [3]bool{true, true, true}, Efficiency: [3]Alt{{1, 1, -1}, {-1, -1, -1}, {1, 1, 1}}}
	b := a
	b.Base[0], b.Base[1] = a.Base[1], a.Base[0]
	b.Demand[0], b.Demand[1] = a.Demand[1], a.Demand[0]
	b.Efficiency[0], b.Efficiency[1] = a.Efficiency[1], a.Efficiency[0]
	var x, y Result
	basket(&State{}, &a, &x)
	basket(&State{}, &b, &y)
	if x.Target[0] != y.Target[1] || x.Target[1] != y.Target[0] || x.Target[2] != y.Target[2] {
		t.Fatal("component ordering bias")
	}
}
