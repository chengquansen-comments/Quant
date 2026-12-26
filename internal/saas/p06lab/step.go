// Package p06lab routes market-wide signals to a core-only shadow account.
package p06lab

import (
	"math"
	p "quantsaas/internal/saas/p03lab"
	q "quantsaas/internal/saas/p04lab"
)

type Plan struct {
	p.Config
	Route     string
	Threshold float64
}

// Step knows only the prior signal and the prior intended gross, never realized fills.
func Step(plan Plan, signals []q.Opportunity, previous q.State) (q.State, int) {
	active, positive := 0, 0
	best, worst := 0, 0
	for i, s := range signals {
		if s.DailyVol <= 0 {
			continue
		}
		active++
		if s.Fast > 0 {
			positive++
		}
		if i < 3 && s.Fast > signals[best].Fast {
			best = i
		}
		if i < 3 && s.Fast < signals[worst].Fast {
			worst = i
		}
	}
	flat := q.State{Leg: -1}
	if plan.Route == "route" {
		state := q.Step("leader", plan.Cap, plan.Scale, true, signals, previous)
		return state, best
	}
	if positive == 0 && plan.Route == "any" {
		return flat, -1
	}
	share := float64(positive) / float64(active)
	if plan.Route == "any" {
		x := make([]q.Opportunity, 3)
		x[best] = signals[best]
		x[best].Fast = 1
		return q.Step("leader", plan.Cap, plan.Scale, true, x, previous), best
	}
	x := make([]q.Opportunity, 3)
	if share >= plan.Threshold && signals[best].Fast > 0 && plan.Route != "short" {
		x[best] = signals[best]
	}
	if share <= 1-plan.Threshold && signals[worst].Fast < 0 && (plan.Route == "two" || plan.Route == "short") {
		x[worst] = signals[worst]
	}
	// A zero slow value would add an unintended second direction filter.
	for i := range x {
		x[i].Slow = x[i].Fast
	}
	state := q.Step("two", plan.Cap, plan.Scale, true, x, previous)
	return state, state.Leg
}

func Run(tape []p.Session, signals [][]q.Opportunity, plan Plan) p.Result {
	states := make([]p.Point, 0, len(tape)-1)
	schedule := make([]p.Session, len(tape))
	prev := q.State{Leg: -1}
	for i := 1; i < len(tape); i++ {
		next, asset := Step(plan, signals[i-plan.Delay], prev)
		prev = next
		ranks := make([]p.Signal, 3)
		if asset >= 0 && next.Gross > 0 {
			ranks[asset].Trend = math.Copysign(1, float64(next.Direction))
		}
		schedule[i] = p.Session{Day: tape[i].Day, Quotes: tape[i].Quotes, Scores: ranks}
		states = append(states, p.Point{Nominal: next.Gross, Equity: 1})
	}
	cfg := plan.Config
	cfg.Delay = 0
	cfg.Scale = 1
	res := p.Match(p.Result{Config: cfg, Rows: states}, schedule, 1)
	res.Config = plan.Config
	return res
}
