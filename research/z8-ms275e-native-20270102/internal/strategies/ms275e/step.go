// Package ms275e is a deterministic daily controller. It cannot access the account or the broker.
package ms275e

import (
	"encoding/json"
	"errors"
	"math"
)

const eps = 1e-10

func clip(x, l, h float64) float64 { return max(l, min(x, h)) }
func sign(x float64) float64 {
	if x < 0 {
		return -1
	}
	if x > 0 {
		return 1
	}
	return 0
}
func sum(v []float64) float64 {
	var x float64
	for _, y := range v {
		x += y
	}
	return x
}
func gap(plan, hold, pending float64) float64 {
	covered := 0.
	if plan*hold > 0 {
		covered = math.Abs(hold)
	}
	return max(0, math.Abs(plan)-covered-math.Abs(pending))
}

// Step accepts only the next phase. Failed validation leaves the previous state untouched.
func Step(prior State, e Event, p Params) (State, Result, error) {
	invalid := errors.New("MS275E 版本、交易日、阶段或输入不符")
	fail := func() (State, Result, error) { return prior, Result{}, invalid }
	s := prior
	var y Result
	if p.ID != Version || len(e.Day) != 10 || e.Day[4] != '-' || e.Day[7] != '-' || e.Phase == "" {
		return fail()
	}
	fields := 0
	for _, set := range []bool{e.Market != nil, e.Recall != nil, e.Release != nil, e.Grant != nil, e.Protect != nil} {
		if set {
			fields++
		}
	}
	if fields != 1 {
		return fail()
	}
	if _, err := json.Marshal(prior); err != nil {
		return fail()
	}
	if _, err := json.Marshal(e); err != nil {
		return fail()
	}
	if s.Phase == "" {
		s.Phase = "basket"
	}
	if s.Phase != e.Phase {
		return fail()
	}
	if e.Phase == "basket" {
		if s.Day != e.Previous || e.Day <= s.Day {
			return fail()
		}
		s.Day = e.Day
	} else if e.Day != s.Day {
		return fail()
	}
	switch e.Phase {
	case "basket":
		if e.Market == nil {
			return fail()
		}
		a := e.Market
		for i, v := range a.Base {
			if min(v, a.Demand[i], a.Hold[i]) < 0 || (!a.Valid[i] && v > eps) {
				return fail()
			}
		}
		basket(&s, a, &y)
		s.Phase = "recall"
	case "recall":
		a := e.Recall
		if a == nil || len(a.Old) == 0 || len(a.Goal) != len(a.Old) {
			return fail()
		}
		for i, v := range a.Goal {
			if v < 0 || a.Old[i] < 0 {
				return fail()
			}
		}
		recall(&s, a, &y)
		s.Phase = "release"
	case "release":
		a := e.Release
		if a == nil || a.Gap < 0 || a.Passive < 0 {
			return fail()
		}
		pace := .025
		if s.Returned {
			pace = .05
		}
		y.Back = min(a.Gap, max(0., a.Passive-.025), pace)
		s.Returned = y.Back > eps
		s.Phase = "grant"
	case "grant":
		if e.Grant == nil || !grant(&s, e.Grant, &y) {
			return fail()
		}
		s.Phase = "protect"
	case "protect":
		a := e.Protect
		if a == nil {
			return fail()
		}
		for i, v := range a.Base {
			if min(v, a.Want[i], a.Hold[i], a.Price[i], a.Variance[i]) < -eps {
				return fail()
			}
		}
		protect(&s, a, &y)
		s.Phase = "basket"
	default:
		return fail()
	}
	if _, err := json.Marshal(y); err != nil {
		return fail()
	}
	return s, y, nil
}
func basket(s *State, a *Market, y *Result) {
	var next, delta Alt
	var largest, vote, count float64
	for i, w := range a.Base {
		if a.Valid[i] {
			q := a.Efficiency[i]
			vote += (sign(q[0]) + sign(q[1]) + sign(q[2])) / 3
			count++
		}
		if w <= eps || !a.Valid[i] {
			s.Trend[i] = 0
			s.Concede[i] = 0
			continue
		}
		p := a.Panel[i]
		mid := p[2]
		fast := clip(mid+math.Atanh(clip(p[1], -.9999999999, .9999999999)), -1, 1)
		slope := (p[0] + mid + p[3]) / 3
		rate := 0.
		if a.Prior[i] {
			rate = min(.25*max(0, min(mid, fast))*min(w, a.Hold[i]), max(0, a.Profit[i])/.52) / w
		}
		t := s.Trend[i]
		s.Trend[i] = min(rate, clip(t+clip(rate-.25*max(0, -slope)-t, -.10, .05), -.25, .25))
		wood := w * (1 + s.Trend[i])
		y.Wood[i] = wood
		u := wood
		if a.Demand[i] < w {
			u = min(wood, max(a.Demand[i], a.Hold[i]))
		}
		aim := max(-.25, (u-wood)/w)
		next[i] = max(aim, min(0, s.Concede[i]))
		delta[i] = aim - next[i]
		largest = max(largest, -delta[i])
	}
	for i, v := range next {
		s.Concede[i] = v + min(1, .1/max(largest, 1e-12))*delta[i]
		y.Pre[i] = y.Wood[i] + a.Base[i]*s.Concede[i]
	}
	total := sum(y.Pre[:])
	if count == 0 || total <= eps || sum(a.Base[:]) <= eps {
		s.Tilt = 0
		y.Target = y.Pre
		return
	}
	aim := .1 * clip(vote/count-a.Centre, -1., 1.)
	step := .025
	if s.Tilt*aim > 0 {
		step = .05
	}
	s.Tilt += clip(aim-s.Tilt, -step, step)
	if s.Tilt*aim < 0 {
		s.Tilt = 0
	}
	for i, v := range y.Pre {
		y.Target[i] = v * (total * (1 + s.Tilt) / total)
	}
}
func recall(s *State, a *Recall, y *Result) {
	var g Pair
	for i, v := range a.Plan {
		j := 0
		if i >= 4 {
			j = 1
		}
		g[j] += gap(v, a.Hold[i], a.Pending[i])
	}
	y.Third = append([]float64(nil), a.Goal...)
	ask := min(g[0], g[1])
	if ask <= eps {
		s.Recalled = false
		return
	}
	pace := .025
	if s.Recalled {
		pace = .05
	}
	limit := min(pace, max(0, 2*ask-max(0, sum(a.Old)-sum(a.Goal))))
	var inc float64
	for i, v := range a.Goal {
		inc += max(0, v-a.Old[i])
	}
	stop := min(inc, limit)
	for i, v := range a.Goal {
		y.Third[i] -= max(0, v-a.Old[i]) * (stop / max(1e-12, inc))
	}
	total := sum(y.Third)
	back := 0.
	if s.Recalled {
		back = min(total, max(0, limit-stop))
	}
	for i, v := range y.Third {
		y.Third[i] = max(0, v*max(0, 1-back/max(1e-12, total)))
	}
	y.Detail = [3]float64{1, stop, back}
	s.Recalled = stop+back > eps
}
func protect(s *State, p *Protect, y *Result) {
	var old, up, down, premium, lo, locks, extra Alt
	var startUp float64
	active := false
	for i, w := range p.Want {
		h, px := p.Hold[i], p.Price[i]
		lo[i] = min(w, p.Base[i])
		premium[i] = w - lo[i]
		if min(h, px, p.Base[i], premium[i]) <= eps {
			continue
		}
		e := p.Efficiency[i]
		slow := .5 * (max(0, e[1]) + max(0, e[2]))
		fade := min(1, 2*min(slow, max(0, slow-e[0])))
		signal := 0.
		if p.Peak[i] > eps {
			signal = min(1, max(0, p.Peak[i]-max(0, p.Pnl[i]))/max(1e-12, p.Peak[i]+h*math.Sqrt(max(0, p.Variance[i])))) * fade
		}
		live := s.Discount[i] > eps
		if live {
			active = true
			old[i] = min(s.Discount[i], premium[i])
			locks[i] = s.Lock[i]
		} else {
			if min(h, w)-lo[i] <= eps || signal <= eps {
				continue
			}
			locks[i] = min(h, w) / max(px, 1e-12)
		}
		ref := min(w, max(lo[i], px*locks[i]))
		target := w - ref + min(1, signal)*(ref-lo[i])
		if live && p.Repair[i] && (signal <= eps || signal*(ref-lo[i]) < old[i]) {
			target = min(target, signal*(ref-lo[i]))
		}
		if live && !p.Repair[i] {
			target = max(old[i], target)
		}
		up[i] = max(0, target-old[i])
		down[i] = max(0, old[i]-target)
		if !live {
			startUp += up[i]
		}
	}
	step := .05
	if !active || startUp > eps {
		step = .025
	}
	sellStep := .05
	for i, w := range p.Want {
		d := clip(old[i]+up[i]*min(1, step/max(1e-12, sum(up[:])))-down[i]*min(1, .025/max(1e-12, sum(down[:]))), 0, premium[i])
		if d <= eps {
			d = 0
			locks[i] = 0
		}
		s.Discount[i] = d
		s.Lock[i] = locks[i]
		y.Protected[i] = w - d
		h := p.Hold[i]
		pause := max(w-d, min(h, w))
		degree := 0.
		if p.Efficiency[i][0] < 0 && w <= h {
			if p.LastFast[i] < 0 {
				degree += .5
			}
			if p.Efficiency[i][1] < 0 {
				degree += .5
			}
		}
		aim := max(0, pause-y.Protected[i]) * degree
		carried := min(aim, max(0, s.Sold[i]))
		extra[i] = aim - carried
		if s.Sold[i] <= eps && extra[i] > eps {
			sellStep = .025
		}
		s.Sold[i] = carried
		y.Target[i] = pause
	}
	for i, v := range extra {
		s.Sold[i] += v * min(1, sellStep/max(1e-12, sum(extra[:])))
		y.Target[i] -= s.Sold[i]
	}
}
