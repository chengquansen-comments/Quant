// Package rebalance provides side-effect-free verification of a user-scoped
// portfolio batch. No exchange transport or key material belongs in this package.
package rebalance

import (
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"math/big"
	pb "quantsaas/internal/quant/positionbasis"
	"regexp"
	"time"
)

var ErrBlocked = errors.New("调仓批次需重新核对")
var ErrPending = errors.New("等待独立委托或成交证据")
var decimal = regexp.MustCompile("^-?(0|[1-9][0-9]{0,20})([.][0-9]{1,30})?$")

func num(s string) *big.Rat {
	if !decimal.MatchString(s) {
		return nil
	}
	q, _ := new(big.Rat).SetString(s)
	return q
}
func positive(v string) bool         { q := num(v); return q != nil && q.Sign() > 0 }
func same(x, y string) bool          { a, b := num(x), num(y); return a != nil && b != nil && a.Cmp(b) == 0 }
func abs(a *big.Rat) *big.Rat        { return new(big.Rat).Abs(a) }
func multiple(q, step *big.Rat) bool { return step.Sign() > 0 && new(big.Rat).Quo(q, step).IsInt() }
func Digest(v any) string {
	b, e := json.Marshal(v)
	if e != nil {
		return ""
	}
	return fmt.Sprintf("%x", sha256.Sum256(b))
}

// Scope is supplied by the authenticated server context, never by form data.
type Scope struct {
	Owner                                    uint
	Account, Instance, Registration, Release string
	Revision                                 uint64
}
type Limit struct {
	Symbol, Side, Quantity, Suggested, Tick, Step, Low, High, Cap string
	ReduceOnly                                                    bool
}
type Approval struct {
	Scope                                                              Scope
	Mode, Source, Batch, Preview, Receipt, EnableID, ConsentID, Budget string
	At, Until                                                          int64
	Lines                                                              []Limit
}
type Authority struct {
	ApprovedReview                      string
	Scope                               Scope
	Enabled                             bool
	Stopped                             bool
	EnableID, ConsentID, ApprovedDigest string
	EnabledAt, RevokedAt                int64
}

func Capable(symbol, side string, reduce bool) bool {
	if side != "BUY" && side != "SELL" {
		return false
	}
	switch symbol {
	case "ETHUSDT", "SOLUSDT", "HYPEUSDT":
		return reduce == (side == "SELL")
	case "SOXSUSDT":
		return reduce == (side == "BUY")
	}
	return false
}

func (l Limit) valid() bool {
	if !Capable(l.Symbol, l.Side, l.ReduceOnly) {
		return false
	}
	for _, s := range []string{l.Quantity, l.Suggested, l.Step, l.Tick, l.Low, l.High, l.Cap} {
		if !positive(s) {
			return false
		}
	}
	q, p, step, tick := num(l.Quantity), num(l.Suggested), num(l.Step), num(l.Tick)
	return multiple(q, step) && multiple(p, tick) && num(l.Low).Cmp(p) <= 0 && num(l.High).Cmp(p) >= 0 && new(big.Rat).Mul(q, num(l.High)).Cmp(num(l.Cap)) <= 0
}

// Verify compares the server-computed current preview with an existing approval.
// A new preview (including a transfer or reservation change) must be confirmed anew.
func Verify(a Approval, auth Authority, current pb.Review, now time.Time) error {
	s := auth.Scope
	if a.Mode != "LIVE" || a.Source != "USER_CONFIRMED" || current.Policy.Mode != pb.Manual ||
		auth.ApprovedReview == "" || auth.ApprovedReview != Digest(current) || current.Policy.Validate() != nil ||
		current.Strategy != "Z8.MS275E@0.1.0" || current.Registration != "415035a8f0b359939dc2e959a9c3dae3b1a8d3ae41812fa285389347cb6d3d65" ||
		!auth.Enabled || auth.Stopped || a.Scope != s || s.Owner == 0 || s.Account == "" || s.Release == "" || s.Instance == "" ||
		s.Registration == "" || s.Registration != current.Registration || s.Revision == 0 || current.Revision != s.Revision ||
		a.Preview == "" || a.Preview != current.PreviewID || a.Receipt == "" || a.Receipt != current.Receipt || a.Batch == "" ||
		a.EnableID == "" || a.ConsentID == "" || a.EnableID == a.ConsentID || a.Batch == a.ConsentID || a.Batch == a.EnableID ||
		a.EnableID != auth.EnableID || a.ConsentID != auth.ConsentID || auth.ApprovedDigest == "" || auth.ApprovedDigest != Digest(a) ||
		auth.EnabledAt <= 0 || a.At < auth.EnabledAt || auth.RevokedAt != 0 || a.At < current.AsOf || a.At > now.UnixMilli() ||
		now.UnixMilli() >= a.Until || current.AsOf <= 0 || now.UnixMilli()-current.AsOf >= 900000 || !positive(a.Budget) || len(a.Lines) == 0 {
		return ErrBlocked
	}
	by := map[string]pb.OrderLine{}
	for _, l := range current.Lines {
		if _, ok := by[l.Symbol]; ok {
			return ErrBlocked
		}
		by[l.Symbol] = l
	}
	total := new(big.Rat)
	for _, v := range a.Lines {
		line, ok := by[v.Symbol]
		delete(by, v.Symbol)
		if !ok || !v.valid() || line.Side != v.Side || line.ReduceOnly != v.ReduceOnly || !same(v.Step, line.Step) || !same(v.Suggested, line.Limit) {
			return ErrBlocked
		}
		qty, held, res, pending := num(line.Allowed), num(line.AccountHeld), num(line.Reserved), num(line.Pending)
		if qty == nil || held == nil || res == nil || pending == nil || qty.Sign() == 0 || (qty.Sign() > 0) != (v.Side == "BUY") ||
			num(v.Quantity).Cmp(abs(qty)) > 0 || v.ReduceOnly != (qty.Sign()*held.Sign() < 0) ||
			v.Symbol == "SOXSUSDT" && held.Sign() >= 0 {
			return ErrBlocked
		}
		if v.ReduceOnly {
			remaining := new(big.Rat).Sub(abs(held), abs(res))
			if pending.Sign() == qty.Sign() {
				remaining.Sub(remaining, abs(pending))
			}
			if num(v.Quantity).Cmp(remaining) > 0 {
				return ErrBlocked
			}
		}
		total.Add(total, num(v.Cap))
	}
	if total.Cmp(num(a.Budget)) > 0 {
		return ErrBlocked
	}
	return nil
}
