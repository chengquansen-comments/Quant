package protocol

import (
	"errors"
	"math/big"
	"regexp"
	"strings"
)

// BatchBound is the immutable subset of an approved limit sent to a LocalAgent.
// Only the user-confirmed range may narrow the first-price protection.
type BatchBound struct {
	Account, Batch, Symbol, Side, Quantity, Suggested, Tick, Step, Low, High, Cap string
	ReduceOnly                                                                    bool
	Expires                                                                       int64
}
type BatchBook struct {
	Bid, Ask string
	MS       int64
}
type BatchAttempt struct {
	Client, Price, State string
	Code                 int
	AbsentByOriginalID   bool
	QuoteMS, EndMS       int64
}
type BatchDraft struct {
	Client, Action, Price, TimeInForce string
}

var ErrBatch = errors.New("委托范围、盘口或原单状态待核")
var boundDecimal = regexp.MustCompile("^(0|[1-9][0-9]{0,20})([.][0-9]{1,24})?$")

func batchNumber(v string) *big.Rat {
	if !boundDecimal.MatchString(v) {
		return nil
	}
	q, _ := new(big.Rat).SetString(v)
	if q == nil || q.Sign() <= 0 {
		return nil
	}
	return q
}
func batchPrice(p *big.Rat) string {
	return strings.TrimRight(strings.TrimRight(p.FloatString(24), "0"), ".")
}

// MakerDraft is pure. A timeout authorizes a lookup of exactly the old ID,
// never a new submission. The caller must persist every attempt before dispatch.
func MakerDraft(b BatchBound, account, client string, now int64, q BatchBook, history []BatchAttempt) (BatchDraft, error) {
	var empty BatchDraft
	if account == "" || b.Account != account || b.Batch == "" || b.Symbol == "" || client == "" || len(history) > 3 {
		return empty, ErrBatch
	}
	if n := len(history); n > 0 {
		prev := history[n-1]
		if prev.Client == "" {
			return empty, ErrBatch
		}
		if prev.State == "UNKNOWN" || prev.State == "SENT" || prev.State == "WORKING" || prev.State == "PARTIAL" {
			return BatchDraft{Action: "LOOKUP", Client: prev.Client}, nil
		}
	}
	if len(history) >= 3 || now >= b.Expires || q.MS <= 0 || q.MS > now || now-q.MS > 2000 || b.Side != "BUY" && b.Side != "SELL" {
		return empty, ErrBatch
	}
	tick, step, volume, limit, lo, hi, cap, bid, ask := batchNumber(b.Tick), batchNumber(b.Step), batchNumber(b.Quantity), batchNumber(b.Suggested), batchNumber(b.Low), batchNumber(b.High), batchNumber(b.Cap), batchNumber(q.Bid), batchNumber(q.Ask)
	if tick == nil || step == nil || volume == nil || limit == nil || lo == nil || hi == nil || cap == nil || bid == nil || ask == nil || bid.Cmp(ask) >= 0 || !new(big.Rat).Quo(volume, step).IsInt() || new(big.Rat).Mul(volume, hi).Cmp(cap) > 0 || limit.Cmp(lo) < 0 || limit.Cmp(hi) > 0 {
		return empty, ErrBatch
	}
	valid := func(px *big.Rat) bool {
		return px != nil && px.Cmp(lo) >= 0 && px.Cmp(hi) <= 0 && new(big.Rat).Quo(px, tick).IsInt()
	}
	if !valid(limit) || !new(big.Rat).Quo(ask, tick).IsInt() || !new(big.Rat).Quo(bid, tick).IsInt() {
		return empty, ErrBatch
	}
	buy := b.Side == "BUY"
	seen := map[string]bool{client: true}
	var terminal int64
	for _, a := range history {
		if a.State != "POST_ONLY_REJECTED" || !a.AbsentByOriginalID || a.Code != -5022 || a.Client == "" || seen[a.Client] ||
			a.QuoteMS <= terminal || a.EndMS < a.QuoteMS || a.EndMS > q.MS || !valid(batchNumber(a.Price)) {
			return empty, ErrBatch
		}
		seen[a.Client] = true
		terminal = a.EndMS
	}
	if len(history) == 0 {
		if buy && limit.Cmp(ask) >= 0 {
			limit = bid
		}
		if !buy && limit.Cmp(bid) <= 0 {
			limit = ask
		}
	} else {
		offset := new(big.Rat).Mul(tick, big.NewRat(int64(len(history)+1), 1))
		if buy {
			limit = new(big.Rat).Sub(ask, offset)
			if limit.Cmp(bid) > 0 {
				limit = bid
			}
		} else {
			limit = new(big.Rat).Add(bid, offset)
			if limit.Cmp(ask) < 0 {
				limit = ask
			}
		}
		move := new(big.Rat).Sub(limit, batchNumber(history[0].Price))
		if !buy {
			move.Neg(move)
		}
		if move.Cmp(new(big.Rat).Mul(tick, big.NewRat(3, 1))) > 0 {
			return empty, ErrBatch
		}
	}
	if !valid(limit) {
		return empty, ErrBatch
	}
	return BatchDraft{Client: client, Action: "LIMIT", TimeInForce: "GTX", Price: batchPrice(limit)}, nil
}

func BatchSizeAllowed(b BatchBound, d BatchDraft, low, high, minimum string) bool {
	qty, px, minQty, maxQty, minUsd := batchNumber(b.Quantity), batchNumber(d.Price), batchNumber(low), batchNumber(high), batchNumber(minimum)
	return qty != nil && px != nil && minQty != nil && maxQty != nil && minUsd != nil && qty.Cmp(minQty) >= 0 && qty.Cmp(maxQty) <= 0 && (b.ReduceOnly || new(big.Rat).Mul(px, qty).Cmp(minUsd) >= 0)
}
