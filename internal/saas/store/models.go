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
	Instances        []StrategyInstance `gorm:"foreignKey:UserID;references:ID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
}

type StrategyTemplate struct {
	BaseModel
	StrategyID string             `gorm:"size:128;not null;uniqueIndex:ux_strategy_template_strategy_version"`
	Name       string             `gorm:"size:255;not null"`
	Version    string             `gorm:"size:64;not null;uniqueIndex:ux_strategy_template_strategy_version"`
	IsSpot     bool               `gorm:"not null;default:true"`
	Manifest   []byte             `gorm:"type:jsonb;not null;default:'{}'"`
	Instances  []StrategyInstance `gorm:"foreignKey:TemplateID;references:ID;constraint:OnUpdate:CASCADE,OnDelete:RESTRICT;"`
}

type StrategyTemplateTombstone struct {
	BaseModel
	StrategyID string `gorm:"size:128;not null;uniqueIndex:ux_strategy_template_tombstone_strategy_version"`
	Version    string `gorm:"size:64;not null;uniqueIndex:ux_strategy_template_tombstone_strategy_version"`
	Reason     string `gorm:"size:255;not null;default:'permanent_delete'"`
}

type StrategyInstance struct {
	BaseModel
	UserID            uint             `gorm:"not null;index"`
	User              User             `gorm:"foreignKey:UserID;references:ID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	TemplateID        uint             `gorm:"not null;index"`
	Template          StrategyTemplate `gorm:"foreignKey:TemplateID;references:ID;constraint:OnUpdate:CASCADE,OnDelete:RESTRICT;"`
	ActiveGeneID      *uint            `gorm:"index"`
	ActiveGene        *GeneRecord      `gorm:"foreignKey:ActiveGeneID;references:ID;constraint:OnUpdate:CASCADE,OnDelete:SET NULL;"`
	Name              string           `gorm:"size:255;not null"`
	Symbol            string           `gorm:"size:64;not null;index"`
	Status            string           `gorm:"size:16;not null;default:'STOPPED';index"`
	CapitalQuotaUSDT  float64          `gorm:"not null;default:0"`
	MonthlyInjectUSDT float64          `gorm:"not null;default:0"`
	ColdSealedBTC     float64          `gorm:"not null;default:0"`
	LastError         string           `gorm:"type:text"`
	StartedAt         *time.Time
	StoppedAt         *time.Time
	BacktestSummary   *InstanceBacktestSummary `gorm:"foreignKey:InstanceID;references:ID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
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

type InstanceBacktestSummary struct {
	BaseModel
	InstanceID           uint             `gorm:"not null;uniqueIndex"`
	Instance             StrategyInstance `gorm:"constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	StrategyID           string           `gorm:"size:128;not null;index"`
	Symbol               string           `gorm:"size:64;not null;index"`
	Source               string           `gorm:"size:32;not null;default:'instance_backtest'"`
	RunID                string           `gorm:"size:64;not null;default:''"`
	FinalEquity          float64          `gorm:"not null;default:0"`
	TotalInjected        float64          `gorm:"not null;default:0"`
	ROI                  float64          `gorm:"not null;default:0"`
	AnnualizedROI        float64          `gorm:"not null;default:0"`
	MaxDrawdown          float64          `gorm:"not null;default:0"`
	AlphaROI             float64          `gorm:"not null;default:0"`
	DCAROI               float64          `gorm:"not null;default:0"`
	DCAMaxDrawdown       float64          `gorm:"not null;default:0"`
	AverageMonthlyROI    float64          `gorm:"not null;default:0"`
	WorstMonthlyROI      float64          `gorm:"not null;default:0"`
	MonthlyTargetHitRate float64          `gorm:"not null;default:0"`
	DecisionCount        int              `gorm:"not null;default:0"`
	MonthCount           int              `gorm:"not null;default:0"`
	EvaluatedFromMS      int64            `gorm:"not null;default:0"`
	EvaluatedToMS        int64            `gorm:"not null;default:0"`
}

type AccountBalance struct {
	BaseModel
	UserID         uint    `gorm:"not null;index;uniqueIndex:ux_account_balance_user_asset"`
	User           User    `gorm:"foreignKey:UserID;references:ID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	Asset          string  `gorm:"size:32;not null;uniqueIndex:ux_account_balance_user_asset"`
	Available      float64 `gorm:"not null;default:0"`
	Frozen         float64 `gorm:"not null;default:0"`
	LastSyncedAtMS int64   `gorm:"not null;default:0;index"`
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
	StrategyID    string  `gorm:"size:128;not null;index"`
	ModelType     string  `gorm:"size:32;not null;default:'';index"`
	SourceModels  string  `gorm:"size:128;not null;default:''"`
	Role          string  `gorm:"size:32;not null;index"`
	ParamPack     []byte  `gorm:"type:jsonb;not null;default:'{}'"`
	ScoreTotal    float64 `gorm:"not null;default:0"`
	MaxDrawdown   float64 `gorm:"not null;default:0"`
	WindowScores  []byte  `gorm:"type:jsonb;not null;default:'{}'"`
	OverfitReport []byte  `gorm:"type:jsonb;not null;default:'{}'"`
	ActivatedAt   *time.Time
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

type HKIPOEvent struct {
	BaseModel
	StockCode string `gorm:"size:32;not null;uniqueIndex:ux_hk_ipo_stock_decision"`
	Name      string `gorm:"size:255"`
	NameZH    string `gorm:"size:255"`
	Industry  string `gorm:"size:128;index"`
	Stage     string `gorm:"size:32;not null;default:'pre_subscription';index"`

	DecisionMS int64  `gorm:"not null;uniqueIndex:ux_hk_ipo_stock_decision;index"`
	ListingMS  int64  `gorm:"not null;default:0;index"`
	DataAsOfMS int64  `gorm:"not null;default:0;index"`
	Source     string `gorm:"size:128"`
	Sponsors   string `gorm:"type:text"`

	OfferPriceHKD float64 `gorm:"not null;default:0"`
	BoardLotSize  int     `gorm:"not null;default:0"`
	DaysLocked    int     `gorm:"not null;default:0"`
	// ApplicationLotTiersJSON stores the published application ladder in board lots.
	ApplicationLotTiersJSON   string `gorm:"type:text"`
	ApplicationLotTiersSource string `gorm:"size:64"`

	OfferSizeHKD        float64 `gorm:"not null;default:0"`
	MarketCapHKD        float64 `gorm:"not null;default:0"`
	OfferToMarketCapPct float64 `gorm:"not null;default:0"`
	PublicOfferPct      float64 `gorm:"not null;default:0"`
	CornerstonePct      float64 `gorm:"not null;default:0"`
	OldSharePct         float64 `gorm:"not null;default:0"`
	AShareListed        bool    `gorm:"not null;default:false;index"`
	AShareCode          string  `gorm:"size:32"`
	ASharePriceCNY      float64 `gorm:"not null;default:0"`
	HAPremiumPct        float64 `gorm:"not null;default:0"`

	PriceToSales            float64 `gorm:"not null;default:0"`
	PriceToEarnings         float64 `gorm:"not null;default:0"`
	RevenueGrowth           float64 `gorm:"not null;default:0"`
	GrossMargin             float64 `gorm:"not null;default:0"`
	NetMargin               float64 `gorm:"not null;default:0"`
	OperatingCashFlowMargin float64 `gorm:"not null;default:0"`

	SponsorScore     float64 `gorm:"not null;default:0"`
	UnderwriterScore float64 `gorm:"not null;default:0"`

	HSI20DLogReturn     float64 `gorm:"not null;default:0"`
	HSTECH20DLogReturn  float64 `gorm:"not null;default:0"`
	Sector20DLogReturn  float64 `gorm:"not null;default:0"`
	MarketVolatility21D float64 `gorm:"not null;default:0"`

	RecentIPOAvgReturn        float64 `gorm:"not null;default:0"`
	RecentIPOWinRate          float64 `gorm:"not null;default:0"`
	RecentIPOBreakRate        float64 `gorm:"not null;default:0"`
	RecentIPOMomentum         float64 `gorm:"not null;default:0"`
	RecentIPOReturnVolatility float64 `gorm:"not null;default:0"`
	RecentIPOCount30D         float64 `gorm:"not null;default:0"`

	MarginSubscriptionMultiple        float64 `gorm:"not null;default:0"`
	PublicSubscriptionMultiple        float64 `gorm:"not null;default:0"`
	InternationalSubscriptionMultiple float64 `gorm:"not null;default:0"`
	OneLotSuccessRate                 float64 `gorm:"not null;default:0"`
	GreyMarketReturn                  float64 `gorm:"not null;default:0"`

	FinancingAPR float64 `gorm:"not null;default:0"`
	FeePct       float64 `gorm:"not null;default:0"`
	FXCostPct    float64 `gorm:"not null;default:0"`

	ActualAllocationRate float64 `gorm:"not null;default:0"`
	ActualExitReturnPct  float64 `gorm:"not null;default:0"`
	ActualWeek1ReturnPct float64 `gorm:"not null;default:0"`
	ActualCostPct        float64 `gorm:"not null;default:0"`
}

type HKIPOUnlistedSubscription struct {
	BaseModel
	StockCode string `gorm:"size:32;not null;uniqueIndex:ux_hk_ipo_unlisted_stock_decision"`
	Name      string `gorm:"size:255"`
	NameZH    string `gorm:"size:255"`
	Industry  string `gorm:"size:128;index"`
	Stage     string `gorm:"size:32;not null;default:'pre_subscription';index"`
	Status    string `gorm:"size:32;not null;default:'pending_listing';index"`

	DecisionMS int64  `gorm:"not null;uniqueIndex:ux_hk_ipo_unlisted_stock_decision;index"`
	ListingMS  int64  `gorm:"not null;default:0;index"`
	DataAsOfMS int64  `gorm:"not null;default:0;index"`
	Source     string `gorm:"size:128"`
	Sponsors   string `gorm:"type:text"`

	OfferPriceHKD float64 `gorm:"not null;default:0"`
	BoardLotSize  int     `gorm:"not null;default:0"`

	CandidateJSON   []byte `gorm:"type:jsonb;not null;default:'{}'"`
	PredictionJSON  []byte `gorm:"type:jsonb;not null;default:'{}'"`
	ModelBundleJSON []byte `gorm:"type:jsonb;not null;default:'{}'"`

	PredictedAction          string  `gorm:"size:32"`
	PredictedApplicationHKD  float64 `gorm:"not null;default:0"`
	PredictedApplicationLots int     `gorm:"not null;default:0"`
	PredictedExpectedNetHKD  float64 `gorm:"not null;default:0"`
	PredictedDay1ReturnPct   float64 `gorm:"not null;default:0"`
	PredictedScore           float64 `gorm:"not null;default:0"`

	ModelPublicSubscriptionMultiple     float64 `gorm:"not null;default:0"`
	ManualPublicSubscriptionMultiple    float64 `gorm:"not null;default:0"`
	EffectivePublicSubscriptionMultiple float64 `gorm:"not null;default:0"`
	PublicSubscriptionMultipleSource    string  `gorm:"size:32"`

	ActualAllocationRate float64 `gorm:"not null;default:0"`
	ActualExitReturnPct  float64 `gorm:"not null;default:0"`
	ActualWeek1ReturnPct float64 `gorm:"not null;default:0"`
	ActualCostPct        float64 `gorm:"not null;default:0"`

	FirstPredictedAt *time.Time
	LastPredictedAt  *time.Time
	ListedAt         *time.Time
	ResultUpdatedAt  *time.Time
}

func allModels() []any {
	return []any{
		&User{},
		&PortfolioFundingRevision{}, &PortfolioCapitalMark{}, &PortfolioPaperBatch{},
		&StrategyTemplate{},
		&StrategyTemplateTombstone{},
		&GeneRecord{},
		&StrategyInstance{},
		&PortfolioState{},
		&InstanceBacktestSummary{},
		&AccountBalance{},
		&RuntimeState{},
		&SpotLot{},
		&TradeRecord{},
		&SpotExecution{},
		&AuditLog{},
		&EvolutionTask{},
		&KLine{},
		&HKIPOEvent{},
		&HKIPOUnlistedSubscription{},
	}
}
