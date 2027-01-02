// Package reviewobserver is a read-only SaaS lane. A hold is never a zero-sized approval.
package reviewobserver

import (
	"errors"
	"math/big"
	pb "quantsaas/internal/quant/positionbasis"
	paper "quantsaas/internal/saas/portfoliopaper"
	"regexp"
	"time"
)

const Strategy = "Z8.MS275E@0.1.0"
const Registration = "415035a8f0b359939dc2e959a9c3dae3b1a8d3ae41812fa285389347cb6d3d65"

var hash = regexp.MustCompile("^[a-f0-9]{64}$")
var ErrInvalid = errors.New("review blocked")

type Request struct {
	Account, Snapshot                                     string
	Session                                               paper.Session
	DecisionMS, SignalThrough, BeginMS, EndMS, OriginalMS int64
	Frame                                                 pb.Frame
	Reference                                             map[string]string
}
type Report struct {
	Status        string
	OrdersEnabled bool
	Conflicts     []string
	Matched       int
	Review        *pb.Review
}

func Audit(r Request, now time.Time) (Report, error) {
	out := Report{Status: "BLOCKED", Conflicts: []string{}}
	f := r.Frame
	cut, e := r.Session.Decision()
	if e != nil || !hash.MatchString(r.Account) || !hash.MatchString(r.Snapshot) || !hash.MatchString(f.Receipt) ||
		f.Strategy != Strategy || f.Registration != Registration || f.Day != r.Session.Day || cut != r.DecisionMS || r.SignalThrough != cut ||
		cut > r.OriginalMS || r.OriginalMS > r.BeginMS || r.BeginMS > r.EndMS || r.EndMS != f.AsOf || r.EndMS-r.BeginMS > 60000 ||
		now.UnixMilli() < r.EndMS || now.UnixMilli()-r.EndMS >= 900000 || len(f.Legs) == 0 || len(f.Legs) != len(r.Reference) {
		return out, ErrInvalid
	}
	// Native weights were recomputed from the original closed-day inputs, while
	// positions, working orders, balances and available margin are observed later.
	seen := map[string]bool{}
	for _, l := range f.Legs {
		expect, ok := r.Reference[l.Symbol]
		if !ok || seen[l.Symbol] {
			return out, ErrInvalid
		}
		seen[l.Symbol] = true
		switch l.Symbol {
		case "BTCUSDT", "ETHUSDT", "SOLUSDT", "HYPEUSDT", "SOXSUSDT", "SOXLUSDT", "SPYUSDT":
		default:
			return out, ErrInvalid
		}
		part := f
		part.Legs = []pb.Leg{l}
		p, e := pb.Calculate(part, pb.Selection{Mode: pb.Unified})
		if expect == "CONFLICT" {
			if e == nil {
				return out, ErrInvalid
			}
			// Prove the working quantity alone causes the conflict.
			part.Legs[0].Pending = "0"
			if _, e = pb.Calculate(part, pb.Selection{Mode: pb.Unified}); e != nil {
				return out, ErrInvalid
			}
			if q, ok := new(big.Rat).SetString(l.Pending); !ok || q.Sign() == 0 {
				return out, ErrInvalid
			}
			out.Conflicts = append(out.Conflicts, l.Symbol)
		} else {
			if e != nil {
				return out, ErrInvalid
			}
			q, ok := new(big.Rat).SetString(p.Legs[0].Delta)
			v, ok2 := new(big.Rat).SetString(expect)
			if !ok || !ok2 || q.Cmp(v) != 0 {
				return out, ErrInvalid
			}
		}
		out.Matched++
	}
	if len(out.Conflicts) > 0 {
		out.Status = "HOLD_EXISTING_ORDER"
		return out, nil
	}
	plan, e := pb.BuildReview(f, pb.DefaultPolicy(), "100", 0, r.Account)
	if e != nil || plan.OrdersEnabled {
		return out, ErrInvalid
	}
	out.Status = "READ_ONLY"
	out.Review = &plan
	return out, nil
}
