package portfoliopaper

import (
	"context"
	"encoding/json"
	"fmt"
	"gorm.io/gorm"
	"math/big"
	pb "quantsaas/internal/quant/positionbasis"
	"quantsaas/internal/saas/store"
	"strconv"
)

type Quote struct {
	Bid, Ask, Tick string
	MS             int64
}
type Update struct {
	Event, Client string
	Book          Quote
	Created       int64
	Absent        bool
	Trades        []Fill
}
type Attempt struct {
	Client, Price, Qty, Result, TIF string
	MS, Created                     int64
}
type Record struct {
	Attempts                                       []Attempt
	Fills                                          map[string]Fill
	Filled, Notional, Remaining, Open, First, Tick string
}

func ticks(v, t *big.Rat) bool { return new(big.Rat).Quo(v, t).IsInt() }
func (r *Record) send(line *Instruction, q Quote, now int64) error {
	i := len(r.Attempts)
	if line.State != "QUEUED" || i >= 3 || now < q.MS || now-q.MS > 2000 || !positive(q.Bid) || !positive(q.Ask) || !positive(q.Tick) {
		return invalid
	}
	bid, ask, t, px := rat(q.Bid), rat(q.Ask), rat(q.Tick), rat(line.Limit)
	if bid.Cmp(ask) >= 0 || !ticks(bid, t) || !ticks(ask, t) || !ticks(px, t) {
		return invalid
	}
	buy := line.Side == "BUY"
	if i > 0 && (q.MS <= r.Attempts[i-1].MS || q.Tick != r.Tick) {
		return invalid
	}
	// Reposting a confirmed remainder starts at the suggested maker limit.
	// Only an explicit post-only rejection consumes the next retry offset.
	if i == 0 || r.Attempts[i-1].Result == "CANCELED" {
		if buy && px.Cmp(ask) >= 0 {
			px = bid
		}
		if !buy && px.Cmp(bid) <= 0 {
			px = ask
		}
		if i == 0 {
			r.First = show(px)
			r.Tick = q.Tick
		}
	} else {
		k := int64(1)
		for j := i - 1; j >= 0 && r.Attempts[j].Result == "REJECTED"; j-- {
			k++
		}
		offset := new(big.Rat).Mul(t, big.NewRat(k, 1))
		if buy {
			px = new(big.Rat).Sub(ask, offset)
			if px.Cmp(bid) > 0 {
				px = bid
			}
		} else {
			px = new(big.Rat).Add(bid, offset)
			if px.Cmp(ask) < 0 {
				px = ask
			}
		}
	}
	adverse := new(big.Rat).Sub(px, rat(r.First))
	if !buy {
		adverse.Neg(adverse)
	}
	if px.Sign() <= 0 || adverse.Cmp(new(big.Rat).Mul(t, big.NewRat(3, 1))) > 0 {
		return invalid
	}
	client := line.Client
	if i > 0 {
		client += "-" + strconv.Itoa(i)
	}
	r.Attempts = append(r.Attempts, Attempt{Client: client, Qty: r.Remaining, Price: show(px), MS: q.MS, TIF: "GTX", Result: "SENT"})
	line.State = "SENT"
	r.Open = show(new(big.Rat).Mul(px, rat(r.Remaining)))
	return nil
}
func (r *Record) apply(line *Instruction, u Update, now int64) error {
	if u.Event == "SEND" {
		return r.send(line, u.Book, now)
	}
	if len(r.Attempts) == 0 {
		return invalid
	}
	a := &r.Attempts[len(r.Attempts)-1]
	if u.Event == "FILL" && len(u.Trades) > 0 {
		all := true
		for _, f := range u.Trades {
			if old, ok := r.Fills[f.ID]; !ok || old != f || f.Order != u.Client {
				all = false
				break
			}
		}
		if all {
			return nil
		}
	}
	if a.Client != u.Client {
		return invalid
	}
	switch u.Event {
	case "REPLACE":
		if line.State != "CANCELED" || !positive(r.Remaining) {
			return invalid
		}
		line.State = "QUEUED"
		return r.send(line, u.Book, now)
	case "EXPIRE":
		if line.State != "WORKING" && line.State != "PARTIAL" {
			return invalid
		}
		line.State = "EXPIRED"
		r.Open = "0"
	case "TIMEOUT":
		if line.State != "SENT" {
			return invalid
		}
		line.State = "UNKNOWN"
	case "POST_ONLY":
		if line.State != "SENT" || !u.Absent {
			return invalid
		}
		a.Result = "REJECTED"
		line.State = "QUEUED"
		r.Open = "0"
		if len(r.Attempts) == 3 {
			line.State = "REVIEW"
		}
		return nil
	case "ACK":
		if line.State != "SENT" && line.State != "UNKNOWN" || u.Created < a.MS || u.Created > now {
			return invalid
		}
		a.Created = u.Created
		line.State = "WORKING"
	case "CANCELED":
		if line.State != "WORKING" && line.State != "PARTIAL" {
			return invalid
		}
		line.State = "CANCELED"
		r.Open = "0"
	case "FILL":
		if a.Created == 0 || len(u.Trades) == 0 {
			return invalid
		}
		for _, f := range u.Trades {
			if prior, ok := r.Fills[f.ID]; ok {
				if prior != f {
					return invalid
				}
				continue
			}
			if line.State != "WORKING" && line.State != "PARTIAL" || f.Order != a.Client || f.ID == "" || f.MS < a.Created || f.MS > now || f.Symbol != line.Symbol || f.Side != line.Side ||
				!positive(f.Price) || !positive(f.Qty) || !ticks(rat(f.Qty), rat(line.Step)) || rat(f.Fee) == nil || side(f.Side)*rat(f.Price).Cmp(rat(a.Price)) > 0 {
				return invalid
			}
			left := new(big.Rat).Sub(rat(r.Remaining), rat(f.Qty))
			if left.Sign() < 0 {
				return invalid
			}
			r.Remaining = show(left)
			r.Filled = show(new(big.Rat).Sub(rat(line.Qty), left))
			r.Open = show(new(big.Rat).Mul(left, rat(a.Price)))
			r.Notional = show(new(big.Rat).Add(rat(r.Notional), new(big.Rat).Mul(rat(f.Price), rat(f.Qty))))
			r.Fills[f.ID] = f
			line.State = "PARTIAL"
			if left.Sign() == 0 {
				line.State = "FILLED"
			}
		}
	default:
		return invalid
	}
	a.Result = line.State
	return nil
}

// Advance is a deterministic paper exchange. There is no credential, network or
// trading interface. Persist intent before accepting an exchange event.
func (s *Service) Advance(id uint, u Update) (Record, error) {
	return s.advance(id, u, false)
}
func (s *Service) advance(id uint, u Update, expire bool) (Record, error) {
	if (u.Event == "EXPIRE") != expire {
		return Record{}, invalid
	}
	var r Record
	err := s.db.Transaction(func(tx *gorm.DB) error {
		var line Instruction
		if e := tx.Where("id = ? AND partition = ?", id, s.id).Take(&line).Error; e != nil {
			return e
		}
		r = Record{Fills: map[string]Fill{}, Filled: "0", Notional: "0", Open: "0", Remaining: line.Qty}
		if len(line.Tape) > 0 && json.Unmarshal(line.Tape, &r) != nil {
			return invalid
		}
		if u.Event == "SEND" || u.Event == "REPLACE" {
			if err := s.checkCurrent(tx, line, r); err != nil {
				return err
			}
		}
		if e := r.apply(&line, u, s.now().UnixMilli()); e != nil {
			return e
		}
		raw, e := json.Marshal(r)
		if e != nil {
			return e
		}
		result := tx.Model(&line).Where("version = ?", line.Version).Updates(map[string]any{"state": line.State, "version": line.Version + 1, "tape": raw})
		if result.Error != nil || result.RowsAffected != 1 {
			return invalid
		}
		return nil
	})
	if err != nil {
		return Record{}, err
	}
	return r, nil
}

func (s *Service) checkCurrent(tx *gorm.DB, line Instruction, r Record) error {
	var b store.PortfolioPaperBatch
	var config store.PortfolioFundingRevision
	var prior pb.Review
	if tx.Where("id = ? AND user_id = ? AND account_uid = ?", line.Batch, s.scope.User, s.scope.UID).Take(&b).Error != nil ||
		b.PreviewID != line.Preview || json.Unmarshal(b.Result, &prior) != nil ||
		tx.Where("user_id = ? AND account_uid = ?", s.scope.User, s.scope.UID).Order("revision DESC").Take(&config).Error != nil || config.ID != b.FundingID {
		return invalid
	}
	frame, e := s.ReviewFrame(context.Background(), tx, s.scope.User, s.scope.UID, prior.Policy.Selection)
	if e != nil || frame.Receipt != line.Receipt {
		return invalid
	}
	p, e := pb.BuildReview(frame, prior.Policy, "100", prior.Revision, fmt.Sprintf("%d:%d", s.scope.User, s.scope.UID))
	if e != nil {
		return e
	}
	for _, l := range p.Lines {
		if l.Symbol != line.Symbol || l.Side != line.Side || l.ReduceOnly != line.Reduce {
			continue
		}
		q := rat(l.Allowed)
		if q != nil && q.Abs(q).Cmp(rat(r.Remaining)) >= 0 {
			return nil
		}
	}
	return invalid
}
