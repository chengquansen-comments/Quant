package p06lab

import (
	"math"
	p "quantsaas/internal/saas/p03lab"
	q "quantsaas/internal/saas/p04lab"
	"testing"
)

func TestRouteUsesDifferentAssetForExposure(t *testing.T) {
	plan := Plan{Config: p.Config{Cap: 2, Scale: .015}, Route: "route"}
	data := []q.Opportunity{{Fast: -.05, DailyVol: .01}, {Fast: -.03, DailyVol: .01}, {Fast: -.01, DailyVol: .01}, {Fast: .2, DailyVol: .05}}
	first, a := Step(plan, data, q.State{Leg: -1})
	if a != 2 || first.Leg != 3 || math.Abs(first.Gross-.15) > 1e-9 {
		t.Fatal(first, a)
	}
	next, _ := Step(plan, data, first)
	if math.Abs(next.Gross-.30) > 1e-9 {
		t.Fatal(next)
	}
	plan.Route = "breadth"
	plan.Threshold = .5
	if signal, _ := Step(plan, data, first); signal.Gross != 0 {
		t.Fatal(signal)
	}
}

func TestMissingAndShort(t *testing.T) {
	plan := Plan{Config: p.Config{Cap: 2, Scale: .015}, Route: "short", Threshold: .6}
	data := []q.Opportunity{{Fast: -.05, DailyVol: .02}, {Fast: -.1, DailyVol: .02}, {Fast: .01, DailyVol: .02}, {}}
	s, a := Step(plan, data, q.State{Leg: -1})
	if a != 1 || s.Direction != -1 {
		t.Fatal(a, s)
	}
}
