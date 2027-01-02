package ms275e

import "math"

// Risk uses signed adverse shocks. Opposite orders never release existing collateral.
func (a *Grant) risk(w Core, third float64) float64 {
	var loss float64
	for i, v := range w {
		loss += math.Abs(v) * math.Abs(a.Shock[i]) * 1.3
	}
	for i, v := range w {
		amount := math.Abs(v*(1+1.3*a.Shock[i])) * a.Equity
		found := false
		for _, tier := range a.Tiers[i] {
			if amount <= tier[0] {
				loss += 1.05 * (amount*tier[1] - tier[2]) / a.Equity
				found = true
				break
			}
		}
		if !found {
			return math.Inf(1)
		}
	}
	return loss + third*(.45+1.05*.15*(1-.45)+.01)
}
func (a *Grant) envelope(target Core) Core {
	var v Core
	for i, x := range target {
		fixed := max(math.Abs(a.Hold[i]), math.Abs(a.Carry[i]))
		rev := a.Hold[i]*x < 0 || a.Carry[i]*x < 0
		if i >= 4 {
			fixed = max(fixed, math.Abs(a.Net[i-4]))
			rev = rev || a.Net[i-4]*x < 0
		}
		v[i] = max(fixed, math.Abs(x)) + math.Abs(a.Pending[i])
		if rev {
			v[i] = fixed + math.Abs(x) + math.Abs(a.Pending[i])
		}
	}
	return v
}
func credit(a *Grant, previous float64) float64 {
	var lots [5]float64
	for i, f := range a.Credit {
		lots[i] = max(f[0], 0)
		due := f[1]
		for j := 0; j <= i; j++ {
			cost := min(due, lots[j])
			lots[j] -= cost
			due -= cost
		}
	}
	if len(a.Credit) == 0 {
		return 0
	}
	n := len(a.Credit) - 1
	old, fresh := sum(lots[:n]), lots[n]
	usable := old*(1-a.Weak) + fresh
	return min(old+fresh, max(0, usable-max(0, usable-previous)*a.Sync))
}
func grant(s *State, a *Grant, y *Result) bool {
	if a.Equity <= 0 || a.Reserve < 0 || a.Reserve >= 1 || a.Owed < 0 || len(a.Credit) > 5 ||
		min(a.Sync, a.Weak, a.Space) < 0 || max(a.Sync, a.Weak, a.Space) > 1 {
		return false
	}
	for i, levels := range a.Tiers {
		if len(levels) == 0 || a.Shock[i] == 0 {
			return false
		}
		last := 0.
		for _, t := range levels {
			if t[0] <= last || t[1] < 0 || t[1] > 1 || t[2] < 0 {
				return false
			}
			last = t[0]
		}
	}
	y.Limit = credit(a, s.Used)
	wish := a.Baseline
	if (a.Votes[0]-.5)*(a.Votes[2]-.5) > 0 {
		j := 0
		if a.Votes[0] < .5 {
			j = 1
		}
		if wish[j] >= 1.25-1e-9 {
			dec := clip(1+a.Energy[0][j]-max(0, a.Energy[1][j]), 0, 1)
			inc := .15 + (.10+(.45-.25)*a.Space)*dec
			wish[j] = 1 + inc
			y.Feature = [5]float64{float64(j + 1), 1, dec, inc, inc - .25}
		}
	}
	y.Desired = wish
	for i, u := range wish {
		bad := clip(-max(a.Energy[0][i], a.Energy[1][i]), 0, 1)
		wish[i] -= min(.05, max(0, u-1)*bad)
	}
	if a.Profit && a.Baseline[1] > 1 && y.Desired[1] > 1 {
		slope := clip(min(a.Energy[0][1], a.Energy[1][1]), 0, 1)
		gap := max(0, min(1.25+.20*a.Space, a.Baseline[1])-wish[1])
		wish[1] += min(.025, slope*gap, gap)
	}
	y.Native = wish
	var start, only, held Core
	gross := 0.
	for i, v := range a.Common {
		j := 0
		if i >= 4 {
			j = 1
			gross += math.Abs(v)
		}
		start[i] = v * wish[j] * (1 - a.Reserve)
	}
	gross *= 1 - a.Reserve
	base := a.envelope(start)
	before := a.risk(base, a.Owed)
	for i := 0; i < 4; i++ {
		only[i] = base[i]
		held[i] = math.Abs(a.Hold[i])
	}
	enc := a.risk(only, 0) - a.risk(held, 0)
	available := max(0, y.Limit-max(0, enc))
	strong := 0.
	if min(a.Energy[0][1], a.Energy[1][1]) > 0 {
		strong = 1
	}
	top := min(1.25+.20*a.Space, 1.45)
	extra := max(0, top-wish[1])
	prev := s.Boost
	s.Boost = 0
	s.Used = 0
	after := before
	if strong > 0 && gross > eps && available > eps && before < .85 && extra > eps {
		step := .025
		if prev > eps {
			step = .05
		}
		hi := min(extra, (prev+step)/gross)
		lo := 0.
		cost := a.risk(start, a.Owed)
		test := func(d float64) (float64, float64) {
			target := start
			for i := 4; i < 7; i++ {
				target[i] = a.Common[i] * (wish[1] + d) * (1 - a.Reserve)
			}
			return max(0, a.risk(target, a.Owed)-cost), a.risk(a.envelope(target), a.Owed)
		}
		if v, q := test(hi); v <= available && q <= .85 {
			lo = hi
		} else {
			for n := 0; n < 15; n++ {
				mid := (lo + hi) / 2
				if v, q := test(mid); v <= available && q <= .85 {
					lo = mid
				} else {
					hi = mid
				}
			}
		}
		if lo > eps {
			s.Used, after = test(lo)
			s.Boost = lo * gross
			wish[1] += lo
		}
	}
	y.Enhanced = wish
	y.Offer = [13]float64{gross, y.Native[1], wish[1], strong, before, after, y.Limit, max(0, enc), available, s.Boost, s.Used, a.Space, top}
	return s.Used <= available+1e-9 && max(wish[0], wish[1]) <= 1.45+1e-9
}
