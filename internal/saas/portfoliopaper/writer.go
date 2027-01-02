package portfoliopaper

import (
	"errors"
	"gorm.io/gorm"
	"gorm.io/gorm/clause"
	"time"
)

// One paper database, one writer per account even when the strategy changes.
// Use wall time, independently of the replay clock. Epoch is never reset.
type Writer struct {
	Account int64 `gorm:"primaryKey;autoIncrement:false"`
	Epoch   uint64
	UntilMS int64
}

var ErrStandby = errors.New("模拟账户已有写入方或本实例租约已失效")

const leaseWindow = 90 * time.Second

func (s *Service) acquire() error {
	if err := s.db.AutoMigrate(&Writer{}); err != nil {
		return err
	}
	return s.db.Transaction(func(tx *gorm.DB) error {
		now := s.wall()
		r := Writer{Account: s.scope.UID}
		if e := tx.Clauses(clause.OnConflict{DoNothing: true}).Create(&r).Error; e != nil {
			return e
		}
		changed := tx.Model(&Writer{}).Where("account = ? AND until_ms <= ?", r.Account, now.UnixMilli()).Updates(map[string]any{"epoch": gorm.Expr("epoch + 1"), "until_ms": now.Add(leaseWindow).UnixMilli()})
		if changed.Error != nil {
			return changed.Error
		}
		if changed.RowsAffected != 1 {
			return ErrStandby
		}
		if e := tx.Where("account = ?", r.Account).Take(&r).Error; e != nil {
			return e
		}
		s.epoch = r.Epoch
		return nil
	})
}

// Fence must be the first write in every transaction, including API approvals.
func (s *Service) Fence(tx *gorm.DB) error {
	now := s.wall()
	x := tx.Model(&Writer{}).Where("account = ? AND epoch = ? AND until_ms > ?", s.scope.UID, s.epoch, now.UnixMilli()).Update("until_ms", now.Add(leaseWindow).UnixMilli())
	if x.Error != nil {
		return x.Error
	}
	if x.RowsAffected != 1 {
		return ErrStandby
	}
	return nil
}
func (s *Service) write(tx *gorm.DB, fn func(*gorm.DB) error) error {
	return tx.Transaction(func(t *gorm.DB) error {
		if e := s.Fence(t); e != nil {
			return e
		}
		return fn(t)
	})
}
func (s *Service) Release() error {
	x := s.db.Model(&Writer{}).Where("account = ? AND epoch = ?", s.scope.UID, s.epoch).Update("until_ms", 0)
	if x.Error != nil {
		return x.Error
	}
	if x.RowsAffected != 1 {
		return ErrStandby
	}
	return nil
}
