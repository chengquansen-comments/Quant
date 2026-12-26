// Package p04lab tests precommitted risk paths using the P03 historical fill ledger.
package p04lab

import (
	"math"
	p "quantsaas/internal/saas/p03lab"
)

type Opportunity struct {
	Fast, Slow, DailyVol, Up, Down float64
}
type State struct {
	Leg, Direction int
	Gross          float64
}

// Step uses the prior close only. Zero gross retains the choice for attribution.
func Step(mode string, cap, risk float64, perp bool, inputs []Opportunity, prior State) State {
	next := State{Leg: -1}
	best := 0.
	for i, s := range inputs {
		sign := 1
		if s.Fast < 0 {
			sign = -1
		}
		if sign < 0 && (!perp || mode == "leader" || mode == "long") {
			continue
		}
		if sign > 0 && mode == "short" {
			continue
		}
		if mode != "leader" && float64(sign)*s.Slow <= 0 {
			continue
		}
		score := math.Abs(s.Fast)
		if mode == "filter" && ((sign > 0 && s.Up <= 0) || (sign < 0 && s.Down <= 0)) {
			continue
		}
		if score <= best {
			continue
		}
		best = score
		gross := math.Min(cap, risk/s.DailyVol)
		if i != prior.Leg || sign != prior.Direction {
			gross *= .5
		} else {
			gross = math.Min(gross, prior.Gross+.5*cap)
		}
		next = State{i, sign, gross}
	}
	return next
}

// Match accepts the fixed daily gross path. There is only one nonzero rank
// and never a synthetic return or balance used by the account itself.
func Run(tape []p.Session, signals [][]Opportunity, start int, c p.Config, risk float64) p.Result {
	schedule := make([]p.Session, len(tape))
	targets := make([]p.Point, 0, len(tape)-start)
	state := State{Leg: -1}
	for i := start; i < len(tape); i++ {
		state = Step(c.Mode, c.Cap, risk, c.Perp, signals[i-c.Delay], state)
		scores := make([]p.Signal, len(signals[i]))
		if state.Leg >= 0 {
			scores[state.Leg].Trend = float64(state.Direction)
		}
		schedule[i] = p.Session{Day: tape[i].Day, Quotes: tape[i].Quotes, Scores: scores}
		targets = append(targets, p.Point{Nominal: state.Gross, Equity: 1})
	}
	mechanical := c
	mechanical.Delay = 0
	out := p.Match(p.Result{Config: mechanical, Rows: targets}, schedule, start)
	out.Config = c
	return out
}
