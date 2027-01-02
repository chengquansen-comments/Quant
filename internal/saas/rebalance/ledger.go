package rebalance

import (
	"encoding/json"
	"errors"
	"gorm.io/gorm"
	"gorm.io/gorm/clause"
	"math/big"
	pb "quantsaas/internal/quant/positionbasis"
	"time"
)

// Book is locked by the exchange account, not by strategy or symbol. A stop
// prevents additions; reconciliation still has to resolve existing obligations.
type Book struct {
	Account           string `gorm:"primaryKey;size:128"`
	Epoch             int64
	Stopped           bool
	Ceiling, Reserved string
}
type Batch struct {
	ID                             uint
	Account                        string `gorm:"uniqueIndex:ux_rb_batch;uniqueIndex:ux_rb_preview;uniqueIndex:ux_rb_grant"`
	Request                        string `gorm:"uniqueIndex:ux_rb_batch"`
	Preview                        string `gorm:"uniqueIndex:ux_rb_preview"`
	Grant                          string `gorm:"column:consent_id;uniqueIndex:ux_rb_grant"`
	Digest, Amount, State, Outcome string
	ApprovalJSON                   []byte
	PreviewJSON                    []byte
	PreviewDigest                  string
	CreatedAt                      time.Time
}
type Journal struct{ db *gorm.DB }

func Open(db *gorm.DB) (*Journal, error) {
	if db == nil {
		return nil, ErrBlocked
	}
	if e := db.AutoMigrate(&Book{}, &Batch{}); e != nil {
		return nil, e
	}
	return &Journal{db}, nil
}
func (j *Journal) Start(account, cap string) error {
	if !positive(cap) || account == "" {
		return ErrBlocked
	}
	return j.db.Create(&Book{Account: account, Epoch: 1, Ceiling: cap, Reserved: "0"}).Error
}
func (j *Journal) Balance(account string) (Book, error) {
	var b Book
	e := j.db.Where("account = ?", account).Take(&b).Error
	return b, e
}
func (j *Journal) locked(account string, epoch int64, fn func(*gorm.DB, *Book) error) error {
	return j.db.Transaction(func(tx *gorm.DB) error {
		var b Book
		if e := tx.Clauses(clause.Locking{Strength: "UPDATE"}).Where("account = ?", account).Take(&b).Error; e != nil {
			return e
		}
		if b.Epoch != epoch || epoch < 1 || num(b.Reserved) == nil || !positive(b.Ceiling) {
			return ErrBlocked
		}
		if e := fn(tx, &b); e != nil {
			return e
		}
		x := num(b.Reserved)
		if x == nil || x.Sign() < 0 || x.Cmp(num(b.Ceiling)) > 0 {
			return ErrBlocked
		}
		return tx.Save(&b).Error
	})
}
func (j *Journal) Fence(account string, epoch int64, stop bool) error {
	return j.locked(account, epoch, func(_ *gorm.DB, b *Book) error {
		if !stop && !b.Stopped {
			return ErrBlocked
		}
		b.Epoch++
		b.Stopped = stop
		return nil
	})
}
func amount(x *big.Rat) string {
	if x.IsInt() {
		return x.Num().String()
	}
	return trim(x.FloatString(30))
}
func (j *Journal) Reserve(epoch int64, auth Authority, a Approval, current pb.Review, now time.Time) (bool, error) {
	if e := Verify(a, auth, current, now); e != nil {
		return false, e
	}
	created := false
	e := j.locked(a.Scope.Account, epoch, func(tx *gorm.DB, b *Book) error {
		if b.Stopped {
			return ErrBlocked
		}
		var prior Batch
		e := tx.Where("account = ? AND (request = ? OR preview = ? OR consent_id = ?)", b.Account, a.Batch, a.Preview, a.ConsentID).Take(&prior).Error
		if e == nil {
			if prior.Request != a.Batch || prior.Digest != Digest(a) || prior.PreviewDigest != Digest(current) {
				return ErrBlocked
			}
			return nil
		}
		if !errors.Is(e, gorm.ErrRecordNotFound) {
			return e
		}
		// Overlapping live obligations in a symbol must be reconciled before a new
		// batch can spend it. Previously confirmed venue orders stay in the preview.
		var outstanding []Batch
		if e = tx.Where("account = ? AND state <> ?", b.Account, "SETTLED").Find(&outstanding).Error; e != nil {
			return e
		}
		for _, other := range outstanding {
			var old Approval
			if json.Unmarshal(other.ApprovalJSON, &old) != nil || Digest(old) != other.Digest {
				return ErrBlocked
			}
			for _, p := range old.Lines {
				for _, l := range a.Lines {
					if l.Symbol == p.Symbol {
						return ErrBlocked
					}
				}
			}
		}
		sum := new(big.Rat)
		for _, v := range a.Lines {
			sum.Add(sum, num(v.Cap))
		}
		total := new(big.Rat).Add(num(b.Reserved), sum)
		if total.Cmp(num(b.Ceiling)) > 0 {
			return ErrBlocked
		}
		raw, e := json.Marshal(a)
		if e != nil {
			return e
		}
		detail, e := json.Marshal(current)
		if e != nil {
			return e
		}
		if e = tx.Create(&Batch{Account: b.Account, Request: a.Batch, Preview: a.Preview, Grant: a.ConsentID, Digest: Digest(a), PreviewJSON: detail, PreviewDigest: Digest(current),
			Amount: amount(sum), State: "RESERVED", ApprovalJSON: raw}).Error; e != nil {
			return e
		}
		b.Reserved = amount(total)
		created = true
		return nil
	})
	return created && e == nil, e
}
func (j *Journal) Settle(epoch int64, a Approval, orders []Order, z Settlement) error {
	return j.locked(a.Scope.Account, epoch, func(tx *gorm.DB, b *Book) error {
		var row Batch
		if e := tx.Where("account = ? AND request = ?", b.Account, a.Batch).Take(&row).Error; e != nil {
			return e
		}
		if row.Digest != Digest(a) || !positive(row.Amount) {
			return ErrBlocked
		}
		var previous pb.Review
		if json.Unmarshal(row.PreviewJSON, &previous) != nil || Digest(previous) != row.PreviewDigest ||
			!same(previous.Equity, z.Before) || len(previous.Lines) != len(z.Positions) || previous.PreviewID != z.Preview {
			return ErrBlocked
		}
		for _, line := range previous.Lines {
			pos, ok := z.Positions[line.Symbol]
			if !ok || !same(pos.Before, line.AccountHeld) {
				return ErrBlocked
			}
		}
		key := Digest([]any{orders, z})
		if row.State == "SETTLED" {
			if key != row.Outcome {
				return ErrBlocked
			}
			return nil
		}
		if e := Reconcile(a, orders, z); e != nil {
			return e
		}
		row.State = "SETTLED"
		row.Outcome = key
		b.Reserved = amount(new(big.Rat).Sub(num(b.Reserved), num(row.Amount)))
		return tx.Save(&row).Error
	})
}
