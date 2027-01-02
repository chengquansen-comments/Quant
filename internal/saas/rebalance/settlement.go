package rebalance

import (
	"math/big"
	"quantsaas/internal/protocol"
	"strings"
	"time"
)

func trim(x string) string { return strings.TrimRight(strings.TrimRight(x, "0"), ".") }

type Trade struct {
	ID, Order, Symbol, Side, Price, Quantity, Quote, FeeUSDT string
	At                                                       int64
	Maker                                                    bool
}
type Order struct {
	Account, Batch, Client, Previous, Exchange, Symbol, Side, Type, TIF, Status string
	Quantity, Price, Cumulative, Quote, Unfilled                                string
	Sent, Created, Terminal, CancelMS                                           int64
	ReduceOnly                                                                  bool
	CancelOrder, CancelBatch, CancelReason                                      string
	NextV7Close                                                                 int64
	Book                                                                        protocol.BatchBook
	Code                                                                        int
	NoOrder, Rechecked                                                          bool
	Trades                                                                      []Trade
}
type Summary struct {
	Quantity       map[string]*big.Rat
	Notional, Fees *big.Rat
	Last           int64
	Trades         int
}
type Position struct{ Before, Other, After string }
type Settlement struct {
	Scope                                                  Scope
	Batch, Preview, Snapshot, AfterSnapshot, NextSnapshot  string
	At, NextReview                                         int64
	Before, End, Gross, Funding, Transfers, Fees, Notional string
	Positions                                              map[string]Position
	Unknown, Working, Duplicate                            int
	Automatic                                              bool
}

func Due(symbol string, created, at, next int64) bool {
	if created <= 0 || at < created {
		return false
	}
	if symbol == "SOXSUSDT" {
		return next > created && at >= next
	}
	if symbol != "ETHUSDT" && symbol != "SOLUSDT" && symbol != "HYPEUSDT" {
		return false
	}
	zone := time.FixedZone("Beijing", 8*3600)
	a, b := time.UnixMilli(created).In(zone), time.UnixMilli(at).In(zone)
	return b.Hour() >= 8 && a.AddDate(0, 0, 1).Format(time.DateOnly) == b.Format(time.DateOnly)
}
func (l Limit) Bound(a Approval, qty string) protocol.BatchBound {
	return protocol.BatchBound{Account: a.Scope.Account, Batch: a.Batch, Symbol: l.Symbol, Side: l.Side, Quantity: qty, ReduceOnly: l.ReduceOnly,
		Suggested: l.Suggested, Tick: l.Tick, Step: l.Step, Low: l.Low, High: l.High, Cap: l.Cap, Expires: a.Until}
}
func CheckOrders(a Approval, orders []Order, now int64) (Summary, error) {
	s := Summary{Quantity: map[string]*big.Rat{}, Notional: new(big.Rat), Fees: new(big.Rat)}
	if a.Batch == "" || a.Scope.Account == "" || a.At <= 0 || a.Until <= a.At || !positive(a.Budget) || len(a.Lines) == 0 {
		return s, ErrBlocked
	}
	limits := map[string]Limit{}
	exposure := new(big.Rat)
	spent := map[string]*big.Rat{}
	for _, l := range a.Lines {
		if !l.valid() || limits[l.Symbol].Symbol != "" {
			return s, ErrBlocked
		}
		limits[l.Symbol] = l
		s.Quantity[l.Symbol] = new(big.Rat)
		spent[l.Symbol] = new(big.Rat)
		exposure.Add(exposure, num(l.Cap))
	}
	if exposure.Cmp(num(a.Budget)) > 0 {
		return s, ErrBlocked
	}
	seen, ids := map[string]bool{}, map[[2]string]bool{}
	last := map[string]Order{}
	history := map[string][]protocol.BatchAttempt{}
	trades := map[[2]string]Trade{}
	for _, o := range orders {
		sym := o.Symbol
		l, ok := limits[sym]
		if !ok || o.Account != a.Scope.Account || o.Batch != a.Batch || o.Client == "" || seen[o.Client] || o.Type != "LIMIT" || o.TIF != "GTX" ||
			o.Side != l.Side || o.ReduceOnly != l.ReduceOnly || o.Sent < a.At || o.Sent > now || !positive(o.Quantity) || !positive(o.Price) {
			return s, ErrBlocked
		}
		seen[o.Client] = true
		old := last[sym]
		if o.Previous != old.Client || o.Sent < old.Terminal {
			return s, ErrBlocked
		}
		if old.Client != "" && old.Status != "POST_ONLY_REJECTED" {
			if old.Status != "CANCELED" || old.CancelReason != "REPLACE" || !o.Rechecked {
				return s, ErrBlocked
			}
			history[sym] = nil
		}
		draft, e := protocol.MakerDraft(l.Bound(a, o.Quantity), o.Account, o.Client, o.Sent, o.Book, history[sym])
		if e != nil || draft.Action != "LIMIT" || !same(draft.Price, o.Price) || new(big.Rat).Add(s.Quantity[sym], num(o.Quantity)).Cmp(num(l.Quantity)) > 0 ||
			new(big.Rat).Add(spent[sym], new(big.Rat).Mul(num(o.Quantity), num(o.Price))).Cmp(num(l.Cap)) > 0 {
			return s, ErrBlocked
		}
		if o.Status == "UNKNOWN" || o.Status == "NEW" || o.Status == "PARTIALLY_FILLED" {
			return s, ErrPending
		}
		if o.Terminal < o.Sent || o.Terminal > now {
			return s, ErrBlocked
		}
		s.Last = max(s.Last, o.Terminal)
		last[sym] = o
		if o.Status == "POST_ONLY_REJECTED" {
			if o.Code != -5022 || !o.NoOrder || o.Exchange != "" || len(o.Trades) != 0 || !same(o.Cumulative, "0") || !same(o.Quote, "0") || !same(o.Unfilled, o.Quantity) {
				return s, ErrBlocked
			}
			history[sym] = append(history[sym], protocol.BatchAttempt{Client: o.Client, Price: o.Price, State: o.Status, Code: o.Code, AbsentByOriginalID: true, QuoteMS: o.Book.MS, EndMS: o.Terminal})
			continue
		}
		key := [2]string{sym, o.Exchange}
		if o.Exchange == "" || ids[key] || o.Created < o.Sent || o.Created > o.Terminal {
			return s, ErrBlocked
		}
		ids[key] = true
		if o.Status == "CANCELED" {
			if o.CancelBatch != a.Batch || o.CancelOrder != o.Exchange || o.CancelMS < o.Created || o.CancelMS > o.Terminal {
				return s, ErrBlocked
			}
			switch o.CancelReason {
			case "EXPIRY":
				if !Due(sym, o.Created, o.CancelMS, o.NextV7Close) {
					return s, ErrBlocked
				}
			case "USER_CANCEL", "RISK_STOP", "REPLACE":
			default:
				return s, ErrBlocked
			}
		} else if o.Status != "FILLED" && o.Status != "EXPIRED" {
			return s, ErrBlocked
		}
		q, cost := new(big.Rat), new(big.Rat)
		for _, t := range o.Trades {
			k := [2]string{sym, t.ID}
			if v, ok := trades[k]; ok {
				if t != v {
					return s, ErrBlocked
				}
				continue
			}
			if t.ID == "" || t.Order != o.Exchange || !t.Maker || t.Symbol != sym || t.Side != o.Side || t.At < o.Created || t.At > o.Terminal ||
				!positive(t.Quantity) || !positive(t.Price) || !positive(t.Quote) || num(t.FeeUSDT) == nil ||
				!multiple(num(t.Quantity), num(l.Step)) || !multiple(num(t.Price), num(l.Tick)) ||
				new(big.Rat).Mul(num(t.Quantity), num(t.Price)).Cmp(num(t.Quote)) != 0 {
				return s, ErrBlocked
			}
			cmp := num(t.Price).Cmp(num(o.Price))
			if (o.Side == "BUY" && cmp > 0) || (o.Side == "SELL" && cmp < 0) {
				return s, ErrBlocked
			}
			trades[k] = t
			q.Add(q, num(t.Quantity))
			cost.Add(cost, num(t.Quote))
			s.Fees.Add(s.Fees, num(t.FeeUSDT))
		}
		left := new(big.Rat).Sub(num(o.Quantity), q)
		if left.Sign() < 0 || (o.Status == "FILLED") != (left.Sign() == 0) || !same(o.Cumulative, amount(q)) ||
			!same(o.Quote, amount(cost)) || !same(o.Unfilled, amount(left)) {
			return s, ErrBlocked
		}
		s.Quantity[sym].Add(s.Quantity[sym], q)
		spent[sym].Add(spent[sym], cost)
		if spent[sym].Cmp(num(l.Cap)) > 0 {
			return s, ErrBlocked
		}
		s.Notional.Add(s.Notional, cost)
	}
	if len(last) != len(limits) {
		return s, ErrPending
	}
	s.Trades = len(trades)
	return s, nil
}

func Reconcile(a Approval, orders []Order, z Settlement) error {
	if z.Scope != a.Scope || z.Batch != a.Batch || z.Preview != a.Preview || !z.Automatic || z.Duplicate != 0 ||
		z.Snapshot == "" || z.AfterSnapshot == "" || z.NextSnapshot == "" || z.Snapshot == z.AfterSnapshot || z.AfterSnapshot == z.NextSnapshot || z.NextSnapshot == z.Snapshot {
		return ErrBlocked
	}
	if z.Unknown != 0 || z.Working != 0 || z.NextReview <= z.At {
		return ErrPending
	}
	s, e := CheckOrders(a, orders, z.At)
	if e != nil {
		return e
	}
	if !same(z.Notional, amount(s.Notional)) || !same(z.Fees, amount(s.Fees)) {
		return ErrBlocked
	}
	for _, l := range a.Lines {
		if _, ok := z.Positions[l.Symbol]; !ok {
			return ErrBlocked
		}
		if l.Side == "SELL" {
			s.Quantity[l.Symbol].Neg(s.Quantity[l.Symbol])
		}
	}
	for sym, p := range z.Positions {
		before, other, after := num(p.Before), num(p.Other), num(p.After)
		if before == nil || other == nil || after == nil {
			return ErrBlocked
		}
		before.Add(before, other)
		if n := s.Quantity[sym]; n != nil {
			before.Add(before, n)
		}
		if before.Cmp(after) != 0 {
			return ErrBlocked
		}
	}
	if !positive(z.Before) || !positive(z.End) {
		return ErrBlocked
	}
	end := num(z.Before)
	for _, n := range []string{z.Gross, z.Funding, z.Transfers} {
		if num(n) == nil {
			return ErrBlocked
		}
		end.Add(end, num(n))
	}
	if end.Sub(end, s.Fees).Cmp(num(z.End)) != 0 {
		return ErrBlocked
	}
	return nil
}
