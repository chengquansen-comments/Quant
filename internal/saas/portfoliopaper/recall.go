package portfoliopaper

import (
	"fmt"
	"math"
	"quantsaas/internal/saas/strategyregistry"
	"quantsaas/internal/strategies/ms275e"
)

type Demand struct {
	Scope       Scope
	Session     Session
	Core        [7]float64
	Requested   [4]float64
	PriorRecall bool
}
type RecallFeed interface{ RecallDemand() Demand }
type ObligationHold struct {
	Blocked, Returned, Committed, Uncovered float64
	NextRecall                              bool
}

func (h *ObligationHold) Error() string {
	return fmt.Sprintf("第三仓义务占用 %.2f U，暂停新增并核对原单", h.Committed)
}

// This isolated diagnostic enters the same registered recall phase with
// upstream requests. Its result is a hold, never a new execution permission.
func assessThird(d Demand, a Checked, day string) error {
	at, e := d.Session.Decision()
	if e != nil || d.Session.Day != day || at > a.AsOf || d.Scope != a.Scope {
		return invalid
	}
	eq, _ := rat(a.Equity).Float64()
	positions := map[string]Position{}
	for _, p := range a.Positions {
		positions[p.Symbol] = p
	}
	exposure := func(p Position) (float64, float64) {
		m, _ := rat(p.Mark).Float64()
		q, _ := rat(p.Held).Float64()
		pending, _ := rat(a.Pending[p.Symbol]).Float64()
		return q * m / eq, pending * m / eq
	}
	req := ms275e.Recall{Old: make([]float64, 4), Goal: d.Requested[:], Plan: d.Core}
	for i, name := range []string{"BTCUSDT", "ETHUSDT", "SOLUSDT", "HYPEUSDT", "SOXSUSDT", "SOXLUSDT", "SPYUSDT"} {
		p, ok := positions[name]
		if !ok {
			return invalid
		}
		delete(positions, name)
		q, pending := exposure(p)
		req.Hold[i] = q
		// Pending reductions do not finance demand. Only same-direction adds cover it.
		if pending*d.Core[i] > 0 {
			req.Pending[i] = math.Abs(pending)
		}
	}
	var pending [4]float64
	hold := &ObligationHold{}
	for i, name := range []string{"LLYUSDT", "XAUUSDT", "XAGUSDT", "BZUSDT"} {
		if p, ok := positions[name]; ok {
			delete(positions, name)
			q, w := exposure(p)
			if q < 0 || q+w < -1e-12 {
				return invalid
			}
			req.Old[i] = q
			pending[i] = w
			hold.Committed += (q + math.Max(0, w)) * eq
		}
	}
	if len(positions) > 0 {
		return invalid
	}
	prior := ms275e.State{Phase: "recall", Day: day, Recalled: d.PriorRecall}
	next, result, e := strategyregistry.RunMS275EEvent(prior, ms275e.Event{Day: day, Phase: "recall", Recall: &req}, ms275e.DefaultParams())
	if e != nil || next.Phase != "release" {
		return invalid
	}
	hold.Blocked = result.Detail[1] * eq
	hold.Returned = result.Detail[2] * eq
	hold.NextRecall = next.Recalled
	for i, w := range result.Third {
		hold.Uncovered += math.Max(0, req.Old[i]-w+math.Min(0, pending[i])) * eq
	}
	return hold
}
