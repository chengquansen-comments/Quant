// Package p07lab contains only deterministic historical SaaS logic.
package p07lab

import "math"

type Signal struct {
	T, Asset, Year, Sign             int
	Day                              string
	A, B, Finish, Basis, Amp, Volume float64
}
type Minute [5]float64
type Event struct {
	Signal
	Bars []Minute
}
type Rule struct {
	Family, Arm string
	K, Side     int
}
type Spec struct {
	ID, Cost, Tier string
	Rule
	Leverage, Share, Stop, Fee, Slip, Fill float64
	Hold, Entry, Exit                      int
}
type Trade struct {
	Index, Entry, Exit, Trigger              int
	Status                                   string
	Net, Low, Fees, Funding, Overrun, Buffer float64
}

// Step receives completed bars only. The caller locks the account for one hour.
func Step(r Rule, s Signal, simultaneous []Signal) bool {
	if math.Min(s.A, s.B) < float64(r.K) {
		return false
	}
	dir := s.Sign
	switch r.Family {
	case "basis":
		if math.Abs(s.Basis) < .001 {
			return false
		}
		if s.Basis > 0 {
			dir = 1
		} else {
			dir = -1
		}
	case "rejected":
		if s.Finish > .30 {
			return false
		}
	case "extended", "tail", "sync", "solo":
		if s.Finish < .80 {
			return false
		}
		if r.Family == "tail" && s.Amp < .02 {
			return false
		}
		if r.Family == "sync" || r.Family == "solo" {
			joint := false
			for _, other := range simultaneous {
				if other.Asset != s.Asset && other.Sign == dir && math.Min(other.A, other.B) >= float64(r.K) {
					joint = true
				}
			}
			if joint != (r.Family == "sync") {
				return false
			}
		}
	default:
		return false
	}
	if r.Arm == "fade" {
		dir = -dir
	}
	return dir == r.Side
}

func origins(events []Event, rule Rule) []int {
	var pick []int
	next := -1
	year := 0
	for i := 0; i < len(events); {
		t := events[i].T
		if events[i].Year != year {
			next = -1
			year = events[i].Year
		}
		j := i + 1
		for j < len(events) && events[j].T == t {
			j++
		}
		if t >= next {
			var group [3]Signal
			for k := i; k < j; k++ {
				group[k-i] = events[k].Signal
			}
			for k := i; k < j; k++ {
				if Step(rule, events[k].Signal, group[:j-i]) {
					pick = append(pick, k)
					next = t + 60
					break
				}
			}
		}
		i = j
	}
	return pick
}

// Replay uses mark extrema for stop detection and stress, trade opens for fills.
// Account and isolated collateral both include entry/exit fees and funding.
func Replay(s Spec, e Event) Trade {
	r := Trade{Trigger: -1, Exit: -1, Status: "ok", Buffer: 1}
	bars := e.Bars
	i := s.Entry
	for i < len(bars) && bars[i][0] <= 0 && i < s.Entry+2 {
		i++
	}
	if i >= len(bars) || bars[i][0] <= 0 {
		r.Status = "unfilled"
		return r
	}
	r.Entry = i
	side := float64(s.Side)
	entry := bars[i][0] * (1 + side*s.Slip)
	stop := entry * (1 - side*s.Stop)
	quantity := s.Share * s.Leverage * s.Fill / entry
	collateral := s.Share * s.Fill
	r.Fees = quantity * entry * s.Fee
	realized := -r.Fees
	when := i + s.Hold
	partial := s.Fill < 1
	first := true
	check := func(mark float64) bool {
		if mark <= 0 {
			r.Status = "missing_mark"
			return false
		}
		net := realized + side*quantity*(mark-entry)
		r.Low = math.Min(net, r.Low)
		r.Buffer = math.Min(r.Buffer, collateral+net-.03*quantity*mark)
		if r.Buffer <= 0 {
			r.Status = "margin_stress"
			return false
		}
		return true
	}
	for k := i; k < len(bars); k++ {
		b := bars[k]
		if k > i {
			paid := quantity * b[4] * side
			r.Funding += paid
			realized -= paid
		}
		if !check(b[1]) {
			return r
		}
		if k >= when {
			if b[0] > 0 {
				size := quantity
				if partial && first {
					size *= .5
				}
				px := b[0] * (1 - side*s.Slip)
				fee := px * size * s.Fee
				r.Fees += fee
				realized += side*size*(px-entry) - fee
				quantity -= size
				r.Low = math.Min(r.Low, realized)
				if r.Trigger >= 0 {
					r.Overrun = math.Max(r.Overrun, side*(stop-px)/entry)
				}
				if quantity == 0 {
					r.Net = realized
					r.Exit = k
					if collateral+realized <= 0 {
						r.Status = "collateral_exhausted"
					}
					return r
				}
				first = false
				when = k + 1
			} else if k >= when+2 {
				r.Status = "exit_missing"
				return r
			}
		}
		adverse := b[3]
		if side < 0 {
			adverse = b[2]
		}
		if !check(adverse) {
			return r
		}
		if r.Trigger < 0 && side*(adverse-stop) <= 0 {
			r.Trigger = k
			when = min(when, k+s.Exit)
		}
	}
	r.Status = "exit_missing"
	return r
}

type Batch struct {
	Spec   Spec
	Trades []Trade
}

func Batches(events []Event, specs []Spec, emit func(Batch) error) error {
	cache := make(map[Rule][]int)
	for _, s := range specs {
		indices, ok := cache[s.Rule]
		if !ok {
			indices = origins(events, s.Rule)
			cache[s.Rule] = indices
		}
		b := Batch{Spec: s, Trades: make([]Trade, len(indices))}
		for j, k := range indices {
			v := Replay(s, events[k])
			v.Index = k
			b.Trades[j] = v
		}
		if err := emit(b); err != nil {
			return err
		}
	}
	return nil
}
