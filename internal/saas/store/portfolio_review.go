package store

import (
	"encoding/json"
	"time"
)

// Policy revisions are immutable. An insert collision rejects concurrent saves.
type PortfolioFundingRevision struct {
	ID            uint            `gorm:"primaryKey"`
	UserID        uint            `gorm:"not null;uniqueIndex:ux_funding_revision,priority:1"`
	AccountUID    int64           `gorm:"not null;uniqueIndex:ux_funding_revision,priority:2"`
	Revision      uint64          `gorm:"not null;uniqueIndex:ux_funding_revision,priority:3"`
	Strategy      string          `gorm:"not null;size:128"`
	Registration  string          `gorm:"not null;size:128"`
	Policy        json.RawMessage `gorm:"not null;type:jsonb"`
	CarriedFrom   uint64
	SourcePreview string `gorm:"size:64;not null"`
	CreatedAt     time.Time
}

// Only the newest verified capital for this revision may be carried forward.
type PortfolioCapitalMark struct {
	FundingID uint   `gorm:"primaryKey;autoIncrement:false"`
	Day       string `gorm:"size:10;not null"`
	AsOf      int64  `gorm:"not null"`
	Capital   string `gorm:"size:100;not null"`
	Receipt   string `gorm:"size:128;not null"`
}

type PortfolioPaperBatch struct {
	ID         uint            `gorm:"primaryKey"`
	UserID     uint            `gorm:"not null;uniqueIndex:ux_plan_request,priority:1;uniqueIndex:ux_plan_snapshot,priority:1"`
	AccountUID int64           `gorm:"not null;uniqueIndex:ux_plan_request,priority:2;uniqueIndex:ux_plan_snapshot,priority:2"`
	RequestID  string          `gorm:"size:64;not null;uniqueIndex:ux_plan_request,priority:3"`
	PreviewID  string          `gorm:"size:64;not null;uniqueIndex:ux_plan_snapshot,priority:3"`
	FundingID  uint            `gorm:"not null"`
	Result     json.RawMessage `gorm:"not null;type:jsonb"`
	CreatedAt  time.Time
}
