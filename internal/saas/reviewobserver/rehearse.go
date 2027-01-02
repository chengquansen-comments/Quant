package reviewobserver

// This rehearsal has no exchange client or order sink. It operates only on a
// throwaway loopback PostgreSQL cluster under an isolated database role.
import (
	"errors"
	"fmt"
	"gorm.io/driver/postgres"
	"gorm.io/gorm"
	"gorm.io/gorm/clause"
	"gorm.io/gorm/logger"
	"math/big"
	"os"
	"strconv"
	"sync"
	"sync/atomic"
	"time"
)

type Reserve struct {
	Account  string `gorm:"primaryKey;size:64"`
	Epoch    int64
	Stopped  bool
	Capacity int64
	Reserved int64
}
type Intent struct {
	ID      uint
	Account string `gorm:"uniqueIndex:ux_observer_request"`
	Request string `gorm:"uniqueIndex:ux_observer_request"`
	Epoch   int64
	Amount  int64
	Mode    string
	Settled bool
}
type Probe struct {
	Database                                                      string
	ConflictsHeld                                                 bool
	Winners                                                       int
	ReplaySafe, OldWriterBlocked, StopBlocked, Canceled, Rollback bool
	ExchangeWrites                                                int
}

func openPG() (*gorm.DB, error) {
	port, e := strconv.Atoi(os.Getenv("PGPORT"))
	if e != nil || port < 1024 || port > 65535 || os.Getenv("PGHOST") != "127.0.0.1" || os.Getenv("PGUSER") != "paper_observer" ||
		os.Getenv("PGDATABASE") != "postgres" || os.Getenv("PGPASSWORD") == "" || os.Getenv("OBSERVER_LOCAL_REHEARSAL") != "1" {
		return nil, ErrInvalid
	}
	cfg := postgres.New(postgres.Config{DSN: fmt.Sprintf("host=127.0.0.1 port=%d user=paper_observer dbname=postgres sslmode=disable connect_timeout=3", port)})
	db, e := gorm.Open(cfg, &gorm.Config{Logger: logger.Default.LogMode(logger.Silent)})
	if e != nil {
		return nil, e
	}
	sql, e := db.DB()
	if e != nil {
		return nil, e
	}
	sql.SetMaxOpenConns(5)
	sql.SetMaxIdleConns(2)
	return db, nil
}
func claim(tx *gorm.DB, id string, epoch int64, fn func(*gorm.DB, *Reserve) error) error {
	return tx.Transaction(func(t *gorm.DB) error {
		var r Reserve
		if err := t.Clauses(clause.Locking{Strength: "UPDATE"}).Where("account = ?", id).Take(&r).Error; err != nil {
			return err
		}
		if r.Epoch != epoch {
			return ErrInvalid
		}
		if e := fn(t, &r); e != nil {
			return e
		}
		if r.Reserved < 0 || r.Reserved > r.Capacity {
			return ErrInvalid
		}
		return t.Save(&r).Error
	})
}
func reserve(tx *gorm.DB, i Intent, blocked bool) (bool, error) {
	if i.Mode != "PAPER" || i.Amount <= 0 || i.Request == "" || blocked {
		return false, ErrInvalid
	}
	inserted := false
	e := claim(tx, i.Account, i.Epoch, func(t *gorm.DB, r *Reserve) error {
		if r.Stopped {
			return ErrInvalid
		}
		var old Intent
		e := t.Where("account = ? AND request = ?", i.Account, i.Request).Take(&old).Error
		if e == nil {
			if old.Amount != i.Amount || old.Mode != i.Mode || old.Epoch != i.Epoch {
				return ErrInvalid
			}
			return nil
		}
		if !errors.Is(e, gorm.ErrRecordNotFound) {
			return e
		}
		if i.Amount > r.Capacity-r.Reserved {
			return ErrInvalid
		}
		if e = t.Create(&i).Error; e != nil {
			return e
		}
		r.Reserved += i.Amount
		inserted = true
		return nil
	})
	return inserted && e == nil, e
}
func Rehearse(r Request) (Probe, error) {
	var p Probe
	audit, e := Audit(r, time.Now())
	if e != nil {
		return p, e
	}
	db, e := openPG()
	if e != nil {
		return p, e
	}
	sql, _ := db.DB()
	defer sql.Close()
	if e = db.AutoMigrate(&Reserve{}, &Intent{}); e != nil {
		return p, e
	}
	// Derive a test capacity in cents from the real available balance. Positive
	// contention cases are synthetic and never create a plan from a held account.
	available, ok := new(big.Rat).SetString(r.Frame.Available)
	if !ok || available.Sign() <= 0 {
		return p, ErrInvalid
	}
	available.Mul(available, big.NewRat(100, 1))
	cap := new(big.Int).Quo(available.Num(), available.Denom())
	if !cap.IsInt64() || cap.Int64() < 2 {
		return p, ErrInvalid
	}
	row := Reserve{Account: r.Account, Epoch: 1, Capacity: cap.Int64()}
	if e = db.Create(&row).Error; e != nil {
		return p, e
	}
	p.Database = "postgres"
	real := Intent{Account: r.Account, Request: "input", Epoch: 1, Amount: 1, Mode: "LIVE"}
	if _, e = reserve(db, real, false); e != ErrInvalid {
		return p, ErrInvalid
	}
	if audit.Status == "HOLD_EXISTING_ORDER" {
		real.Mode = "PAPER"
		if _, e = reserve(db, real, true); e != ErrInvalid {
			return p, ErrInvalid
		}
		p.ConflictsHeld = true
	}
	var winner atomic.Int32
	var failed atomic.Bool
	var wg sync.WaitGroup
	for j := 0; j < 8; j++ {
		wg.Add(1)
		go func(j int) {
			defer wg.Done()
			i := Intent{Account: r.Account, Epoch: 1, Mode: "PAPER", Amount: row.Capacity/2 + 1, Request: fmt.Sprintf("race-%d", j)}
			created, err := reserve(db, i, false)
			if created {
				winner.Add(1)
			}
			if err != nil && !errors.Is(err, ErrInvalid) {
				failed.Store(true)
			}
		}(j)
	}
	wg.Wait()
	if failed.Load() || winner.Load() != 1 {
		return p, ErrInvalid
	}
	p.Winners = int(winner.Load())
	var item Intent
	if e = db.First(&item).Error; e != nil {
		return p, e
	}
	more, e := reserve(db, item, false)
	if more || e != nil {
		return p, ErrInvalid
	}
	p.ReplaySafe = true
	if e = claim(db, r.Account, 1, func(_ *gorm.DB, a *Reserve) error { a.Stopped = true; return nil }); e != nil {
		return p, e
	}
	if _, e = reserve(db, item, false); e != ErrInvalid {
		return p, ErrInvalid
	}
	p.StopBlocked = true
	// Reconnect with no process state. Reject all stale epochs including the old owner.
	other, e := openPG()
	if e != nil {
		return p, e
	}
	sql2, _ := other.DB()
	defer sql2.Close()
	if e = claim(other, r.Account, 1, func(_ *gorm.DB, a *Reserve) error {
		if !a.Stopped || a.Reserved != item.Amount {
			return ErrInvalid
		}
		a.Epoch++
		return nil
	}); e != nil {
		return p, e
	}
	if e = claim(db, r.Account, 1, func(*gorm.DB, *Reserve) error { return nil }); e != ErrInvalid {
		return p, ErrInvalid
	}
	p.OldWriterBlocked = true
	if e = claim(other, r.Account, 2, func(t *gorm.DB, a *Reserve) error {
		u := t.Model(&Intent{}).Where("id = ? AND account = ? AND settled = ?", item.ID, r.Account, false).Update("settled", true)
		if u.Error != nil || u.RowsAffected != 1 {
			return ErrInvalid
		}
		a.Reserved -= item.Amount
		a.Epoch++
		return nil
	}); e != nil {
		return p, e
	}
	p.Canceled = true
	if e = claim(db, r.Account, 3, func(t *gorm.DB, a *Reserve) error {
		var count int64
		if t.Model(&Intent{}).Where("account = ? AND settled = ?", r.Account, true).Count(&count).Error != nil || count != 1 || !a.Stopped || a.Reserved != 0 {
			return ErrInvalid
		}
		return nil
	}); e != nil {
		return p, e
	}
	p.Rollback = true
	return p, nil
}
