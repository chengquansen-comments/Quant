package portfoliopaper

import (
	"gorm.io/gorm"
	pb "quantsaas/internal/quant/positionbasis"
	"quantsaas/internal/saas/store"
)

type Instruction struct {
	Version                                                 uint
	Tape                                                    []byte
	ID                                                      uint   `gorm:"primaryKey"`
	Partition                                               string `gorm:"index"`
	Batch                                                   uint   `gorm:"uniqueIndex:ux_paper_line"`
	Symbol                                                  string `gorm:"uniqueIndex:ux_paper_line"`
	Side, Qty, Limit, Step, Receipt, Preview, Client, State string
	Reduce                                                  bool
}

func (s *Service) Instructions() ([]Instruction, error) {
	var rows []Instruction
	e := s.db.Where("partition = ?", s.id).Order("id").Find(&rows).Error
	return rows, e
}

// The approval and its intents commit atomically. This queue has no exchange transport.
func (s *Service) StagePaper(tx *gorm.DB, b store.PortfolioPaperBatch, p pb.Review) error {
	if e := s.Fence(tx); e != nil {
		return e
	}
	if b.ID == 0 || b.UserID != s.scope.User || b.AccountUID != s.scope.UID || p.Registration != s.scope.Registration || p.Strategy != s.scope.Strategy || p.OrdersEnabled || p.PreviewID != b.PreviewID || p.Policy.Mode != pb.Manual {
		return invalid
	}
	var intents []Instruction
	var active int64
	// A new preview ID alone cannot authorize a second use of the same capital.
	if err := tx.Model(&Instruction{}).Where("partition = ? AND state IN ?", s.id, []string{"QUEUED", "SENT", "UNKNOWN", "PARTIAL", "WORKING"}).Count(&active).Error; err != nil || active != 0 {
		return invalid
	}
	for _, l := range p.Lines {
		if l.Allowed == "0" {
			continue
		}
		q := rat(l.Allowed)
		if q == nil || side(l.Side) != q.Sign() || !positive(l.Limit) || !positive(l.Step) {
			return invalid
		}
		switch l.Symbol {
		case "ETHUSDT", "SOLUSDT", "HYPEUSDT":
			if l.ReduceOnly != (l.Side == "SELL") {
				return invalid
			}
		case "SOXSUSDT":
			if l.ReduceOnly != (l.Side == "BUY") || rat(l.AccountHeld).Sign() >= 0 {
				return invalid
			}
		default:
			return invalid
		}
		client := "paper-" + hash([]string{s.id, p.PreviewID, l.Symbol})[:24]
		intents = append(intents, Instruction{Partition: s.id, Batch: b.ID, Symbol: l.Symbol, Side: l.Side, Qty: show(q.Abs(q)), Step: l.Step, Reduce: l.ReduceOnly, Limit: l.Limit, Receipt: p.Receipt, Preview: p.PreviewID, Client: client, State: "QUEUED"})
	}
	if len(intents) == 0 {
		return invalid
	}
	return tx.Create(&intents).Error
}
