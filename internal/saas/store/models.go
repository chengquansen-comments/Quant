package store

import (
	"time"

	"gorm.io/gorm"
)

const (
	InstanceStatusRunning = "RUNNING"
	InstanceStatusStopped = "STOPPED"
	InstanceStatusError   = "ERROR"

	SpotLotTypeDeadStack   = "DEAD_STACK"
	SpotLotTypeFloating    = "FLOATING"
	SpotLotTypeColdSealed  = "COLD_SEALED"
	ExecutionStatusPending = "pending"
	ExecutionStatusFilled  = "filled"
	ExecutionStatusFailed  = "failed"

	GeneRoleChallenger = "challenger"
	GeneRoleChampion   = "champion"
	GeneRoleRetired    = "retired"

	EvolutionTaskStatusPending   = "pending"
	EvolutionTaskStatusRunning   = "running"
	EvolutionTaskStatusSucceeded = "succeeded"
	EvolutionTaskStatusFailed    = "failed"
)

type BaseModel struct {
	ID        uint           `gorm:"primaryKey"`
	CreatedAt time.Time      `gorm:"not null"`
	UpdatedAt time.Time      `gorm:"not null"`
	DeletedAt gorm.DeletedAt `gorm:"index"`
}

type User struct {
	BaseModel
	Email            string             `gorm:"size:255;not null;uniqueIndex"`
	PasswordHash     string             `gorm:"size:255;not null"`
	Role             string             `gorm:"size:32;not null;default:'user'"`
	SubscriptionPlan string             `gorm:"size:64;not null;default:'free'"`
	InstanceQuota    int                `gorm:"not null;default:1"`
	IsActive         bool               `gorm:"not null;default:true"`
	Instances        []StrategyInstance `gorm:"constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
}

type StrategyTemplate struct {
	BaseModel
	StrategyID string             `gorm:"size:128;not null;uniqueIndex:ux_strategy_template_strategy_version"`
	Name       string             `gorm:"size:255;not null"`
	Version    string             `gorm:"size:64;not null;uniqueIndex:ux_strategy_template_strategy_version"`
	IsSpot     bool               `gorm:"not null;default:true"`
	Manifest   []byte             `gorm:"type:jsonb;not null;default:'{}'"`
	Instances  []StrategyInstance `gorm:"constraint:OnUpdate:CASCADE,OnDelete:RESTRICT;"`
}

type StrategyInstance struct {
	BaseModel
	UserID            uint             `gorm:"not null;index"`
	User              User             `gorm:"constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	TemplateID        uint             `gorm:"not null;index"`
	Template          StrategyTemplate `gorm:"constraint:OnUpdate:CASCADE,OnDelete:RESTRICT;"`
	Name              string           `gorm:"size:255;not null"`
	Symbol            string           `gorm:"size:64;not null;index"`
	Status            string           `gorm:"size:16;not null;default:'STOPPED';index"`
	CapitalQuotaUSDT  float64          `gorm:"not null;default:0"`
	MonthlyInjectUSDT float64          `gorm:"not null;default:0"`
	ColdSealedBTC     float64          `gorm:"not null;default:0"`
	LastError         string           `gorm:"type:text"`
	StartedAt         *time.Time
	StoppedAt         *time.Time
}

type PortfolioState struct {
	BaseModel
	InstanceID            uint             `gorm:"not null;uniqueIndex"`
	Instance              StrategyInstance `gorm:"constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	USDTBalance           float64          `gorm:"not null;default:0"`
	DeadBTC               float64          `gorm:"not null;default:0"`
	FloatBTC              float64          `gorm:"not null;default:0"`
	ColdSealedBTC         float64          `gorm:"not null;default:0"`
	TotalEquity           float64          `gorm:"not null;default:0"`
	LastProcessedBarTime  int64            `gorm:"not null;default:0"`
	LastBalanceSyncedTime int64            `gorm:"not null;default:0"`
}

type RuntimeState struct {
	BaseModel
	InstanceID uint             `gorm:"not null;uniqueIndex"`
	Instance   StrategyInstance `gorm:"constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	Snapshot   []byte           `gorm:"type:jsonb;not null;default:'{}'"`
}

type SpotLot struct {
	BaseModel
	InstanceID    uint             `gorm:"not null;index"`
	Instance      StrategyInstance `gorm:"constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	LotType       string           `gorm:"size:32;not null;index"`
	Amount        float64          `gorm:"not null;default:0"`
	CostPrice     float64          `gorm:"not null;default:0"`
	IsColdSealed  bool             `gorm:"not null;default:false"`
	ReleasedAt    *time.Time
	ReleasedToLot *uint
}

type TradeRecord struct {
	BaseModel
	InstanceID     uint             `gorm:"not null;index"`
	Instance       StrategyInstance `gorm:"constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	ClientOrderID  string           `gorm:"size:128;not null;index"`
	Action         string           `gorm:"size:8;not null"`
	Engine         string           `gorm:"size:16;not null"`
	Symbol         string           `gorm:"size:64;not null"`
	FilledQty      float64          `gorm:"not null;default:0"`
	FilledPrice    float64          `gorm:"not null;default:0"`
	Fee            float64          `gorm:"not null;default:0"`
	FeeAsset       string           `gorm:"size:32"`
	ExecutedAtMs   int64            `gorm:"not null;default:0"`
	ExecutionExtra []byte           `gorm:"type:jsonb;not null;default:'{}'"`
}

type SpotExecution struct {
	BaseModel
	InstanceID    uint             `gorm:"not null;index"`
	Instance      StrategyInstance `gorm:"constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	ClientOrderID string           `gorm:"size:128;not null;uniqueIndex"`
	Action        string           `gorm:"size:8;not null"`
	Engine        string           `gorm:"size:16;not null"`
	Symbol        string           `gorm:"size:64;not null"`
	LotType       string           `gorm:"size:32;not null"`
	AmountUSDT    float64          `gorm:"not null;default:0"`
	QtyAsset      float64          `gorm:"not null;default:0"`
	Status        string           `gorm:"size:16;not null;default:'pending';index"`
	RequestedAtMs int64            `gorm:"not null;default:0"`
	FilledAtMs    int64            `gorm:"not null;default:0"`
	RawExecution  []byte           `gorm:"type:jsonb;not null;default:'{}'"`
}

type AuditLog struct {
	BaseModel
	UserID     *uint             `gorm:"index"`
	InstanceID *uint             `gorm:"index"`
	Instance   *StrategyInstance `gorm:"constraint:OnUpdate:CASCADE,OnDelete:SET NULL;"`
	EventType  string            `gorm:"size:128;not null;index"`
	Payload    []byte            `gorm:"type:jsonb;not null;default:'{}'"`
}

type GeneRecord struct {
	BaseModel
	StrategyID   string  `gorm:"size:128;not null;index"`
	Role         string  `gorm:"size:32;not null;index"`
	ParamPack    []byte  `gorm:"type:jsonb;not null;default:'{}'"`
	ScoreTotal   float64 `gorm:"not null;default:0"`
	MaxDrawdown  float64 `gorm:"not null;default:0"`
	WindowScores []byte  `gorm:"type:jsonb;not null;default:'{}'"`
	ActivatedAt  *time.Time
}

type EvolutionTask struct {
	BaseModel
	StrategyID   string  `gorm:"size:128;not null;index"`
	Status       string  `gorm:"size:32;not null;default:'pending';index"`
	Progress     float64 `gorm:"not null;default:0"`
	Config       []byte  `gorm:"type:jsonb;not null;default:'{}'"`
	ResultGeneID *uint   `gorm:"index"`
	StartedAt    *time.Time
	FinishedAt   *time.Time
	ErrorMessage string `gorm:"type:text"`
}

type KLine struct {
	BaseModel
	Symbol    string  `gorm:"size:64;not null;uniqueIndex:ux_kline_symbol_interval_open_time"`
	Interval  string  `gorm:"size:16;not null;uniqueIndex:ux_kline_symbol_interval_open_time"`
	OpenTime  int64   `gorm:"not null;uniqueIndex:ux_kline_symbol_interval_open_time"`
	Open      float64 `gorm:"not null"`
	High      float64 `gorm:"not null"`
	Low       float64 `gorm:"not null"`
	Close     float64 `gorm:"not null"`
	Volume    float64 `gorm:"not null;default:0"`
	CloseTime int64   `gorm:"not null;default:0"`
}

func allModels() []any {
	return []any{
		&User{},
		&StrategyTemplate{},
		&StrategyInstance{},
		&PortfolioState{},
		&RuntimeState{},
		&SpotLot{},
		&TradeRecord{},
		&SpotExecution{},
		&AuditLog{},
		&GeneRecord{},
		&EvolutionTask{},
		&KLine{},
	}
}
