package portfoliopaper

import (
	"errors"
	"math/big"
	pb "quantsaas/internal/quant/positionbasis"
	"regexp"
	"strings"
)

type Scope struct {
	User                   uint
	UID                    int64
	Strategy, Registration string
}
type Position struct {
	Symbol, Held, Entry, Mark, Step string
	Age                             float64
	Limits                          pb.Limits
}
type Fill struct {
	Symbol, Order, ID, Side, Qty, Price, Fee string
	MS                                       int64
}
type Order struct {
	Symbol, ID, Side, Qty, Filled, Limit, State string
	Created                                     int64
	Conditional                                 bool
}
type Snapshot struct {
	Scope                         Scope
	From, AsOf                    int64
	Equity, Available             string
	Positions                     []Position
	Orders                        []Order
	Fills                         []Fill
	Pages, Expected               int
	Ordinary, Conditional, Trades bool
}
type Checked struct {
	Snapshot
	Pending                      map[string]string
	FilledNotional, OpenNotional string
}

var invalid = errors.New("账户快照、成交或在途覆盖不符")
var dec = regexp.MustCompile("^-?[0-9]{1,18}([.][0-9]{1,18})?$")

func rat(s string) *big.Rat {
	if !dec.MatchString(s) {
		return nil
	}
	v, _ := new(big.Rat).SetString(s)
	return v
}
func show(v *big.Rat) string {
	s := strings.TrimRight(strings.TrimRight(v.FloatString(36), "0"), ".")
	if s == "-0" {
		return "0"
	}
	return s
}
func positive(s string) bool { v := rat(s); return v != nil && v.Sign() > 0 }
func side(s string) int {
	if s == "SELL" {
		return -1
	}
	if s == "BUY" {
		return 1
	}
	return 0
}

// Quantities in Positions already include fills. Only the live remainder is deducted.
func Reconcile(a Snapshot, scope Scope, now int64) (Checked, error) {
	var zero Checked
	if a.Scope != scope || scope.User == 0 || scope.UID <= 0 || scope.Strategy == "" || scope.Registration == "" ||
		a.From <= 0 || a.From > a.AsOf || now < a.AsOf || now-a.AsOf >= 900000 || !a.Ordinary || !a.Conditional || !a.Trades ||
		a.Expected <= 0 || a.Pages != a.Expected || len(a.Positions) == 0 || !positive(a.Equity) || rat(a.Available) == nil {
		return zero, invalid
	}
	c := Checked{Snapshot: a, Pending: map[string]string{}}
	c.Fills = nil
	c.Orders = nil
	for _, p := range a.Positions {
		q := rat(p.Held)
		if p.Symbol == "" || c.Pending[p.Symbol] != "" || !positive(p.Mark) || !positive(p.Step) || q == nil || p.Age < 0 ||
			(q.Sign() != 0 && !positive(p.Entry)) {
			return zero, invalid
		}
		c.Pending[p.Symbol] = "0"
	}
	type key struct{ symbol, id string }
	fills := map[key]Fill{}
	orders := map[key]Order{}
	executed, open := new(big.Rat), new(big.Rat)
	for _, o := range a.Orders {
		k := key{o.Symbol, o.ID}
		if old, ok := orders[k]; ok {
			if old != o {
				return zero, invalid
			}
			continue
		}
		if c.Pending[o.Symbol] == "" || o.ID == "" || o.Created <= 0 || o.Created > a.AsOf || !positive(o.Qty) || side(o.Side) == 0 {
			return zero, invalid
		}
		q, done := rat(o.Qty), rat(o.Filled)
		if done == nil || done.Sign() < 0 || done.Cmp(q) > 0 {
			return zero, invalid
		}
		left := new(big.Rat).Sub(q, done)
		switch o.State {
		case "NEW", "PARTIAL":
			if o.Conditional || !positive(o.Limit) || left.Sign() == 0 || (done.Sign() == 0) != (o.State == "NEW") {
				return zero, invalid
			}
			open.Add(open, new(big.Rat).Mul(left, rat(o.Limit)))
			prior := rat(c.Pending[o.Symbol])
			if prior.Sign()*side(o.Side) < 0 {
				return zero, invalid
			}
			if side(o.Side) < 0 {
				left.Neg(left)
			}
			c.Pending[o.Symbol] = show(prior.Add(prior, left))
		case "FILLED":
			if left.Sign() != 0 {
				return zero, invalid
			}
		case "CANCELED", "EXPIRED", "REJECTED":
			if o.State == "REJECTED" && done.Sign() != 0 {
				return zero, invalid
			}
		default:
			return zero, invalid
		}
		orders[k] = o
		c.Orders = append(c.Orders, o)
	}
	sums := map[key]*big.Rat{}
	for _, f := range a.Fills {
		k := key{f.Symbol, f.ID}
		if old, ok := fills[k]; ok {
			if old != f {
				return zero, invalid
			}
			continue
		}
		oid := key{f.Symbol, f.Order}
		o, ok := orders[oid]
		if !ok || f.ID == "" || f.MS <= a.From || f.MS < o.Created || f.MS > a.AsOf || f.Side != o.Side || !positive(f.Qty) || !positive(f.Price) || rat(f.Fee) == nil {
			return zero, invalid
		}
		if sums[oid] == nil {
			sums[oid] = new(big.Rat)
		}
		sums[oid].Add(sums[oid], rat(f.Qty))
		executed.Add(executed, new(big.Rat).Mul(rat(f.Qty), rat(f.Price)))
		fills[k] = f
		c.Fills = append(c.Fills, f)
	}
	for k, o := range orders {
		total := sums[k]
		if total == nil {
			total = new(big.Rat)
		}
		if diff := total.Cmp(rat(o.Filled)); diff > 0 || o.Created > a.From && diff != 0 {
			return zero, invalid
		}
	}
	c.OpenNotional = show(open)
	c.FilledNotional = show(executed)
	return c, nil
}
