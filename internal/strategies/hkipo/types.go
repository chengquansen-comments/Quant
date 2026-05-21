package hkipo

import "time"

const (
	StagePreSubscription = "pre_subscription"
	StagePostAllocation  = "post_allocation"
	StageGreyMarket      = "grey_market"

	ActionSubscribe = "SUBSCRIBE"
	ActionSkip      = "SKIP"

	ExecutionModeFinancing = "financing"
	ExecutionModeCash      = "cash"
)

type Input struct {
	NowMS              int64               `json:"now_ms"`
	AvailableCashHKD   float64             `json:"available_cash_hkd"`
	Candidates         []CandidateSnapshot `json:"candidates"`
	RuntimeState       map[string]any      `json:"runtime_state,omitempty"`
	MaxOpenNotionalHKD float64             `json:"max_open_notional_hkd,omitempty"`
}

type CandidateSnapshot struct {
	StockCode string `json:"stock_code"`
	Name      string `json:"name,omitempty"`
	Industry  string `json:"industry,omitempty"`
	Stage     string `json:"stage,omitempty"`

	OfferPriceHKD float64 `json:"offer_price_hkd"`
	BoardLotSize  int     `json:"board_lot_size"`
	DaysLocked    int     `json:"days_locked"`
	// ApplicationLotTiers is the valid IPO application ladder in board lots.
	// When present, sizing must snap to one of these tiers instead of any lot count.
	ApplicationLotTiers []int `json:"application_lot_tiers,omitempty"`

	OfferSizeHKD        float64 `json:"offer_size_hkd,omitempty"`
	MarketCapHKD        float64 `json:"market_cap_hkd,omitempty"`
	OfferToMarketCapPct float64 `json:"offer_to_market_cap_pct,omitempty"`
	PublicOfferPct      float64 `json:"public_offer_pct,omitempty"`
	CornerstonePct      float64 `json:"cornerstone_pct,omitempty"`
	OldSharePct         float64 `json:"old_share_pct,omitempty"`

	PriceToSales            float64 `json:"price_to_sales,omitempty"`
	PriceToEarnings         float64 `json:"price_to_earnings,omitempty"`
	RevenueGrowth           float64 `json:"revenue_growth,omitempty"`
	GrossMargin             float64 `json:"gross_margin,omitempty"`
	NetMargin               float64 `json:"net_margin,omitempty"`
	OperatingCashFlowMargin float64 `json:"operating_cash_flow_margin,omitempty"`

	SponsorScore     float64 `json:"sponsor_score,omitempty"`
	UnderwriterScore float64 `json:"underwriter_score,omitempty"`

	HSI20DLogReturn     float64 `json:"hsi_20d_log_return,omitempty"`
	HSTECH20DLogReturn  float64 `json:"hstech_20d_log_return,omitempty"`
	Sector20DLogReturn  float64 `json:"sector_20d_log_return,omitempty"`
	MarketVolatility21D float64 `json:"market_volatility_21d,omitempty"`

	RecentIPOAvgReturn        float64 `json:"recent_ipo_avg_return,omitempty"`
	RecentIPOWinRate          float64 `json:"recent_ipo_win_rate,omitempty"`
	RecentIPOBreakRate        float64 `json:"recent_ipo_break_rate,omitempty"`
	RecentIPOMomentum         float64 `json:"recent_ipo_momentum,omitempty"`
	RecentIPOReturnVolatility float64 `json:"recent_ipo_return_volatility,omitempty"`
	RecentIPOCount30D         float64 `json:"recent_ipo_count_30d,omitempty"`

	MarginSubscriptionMultiple        float64 `json:"margin_subscription_multiple,omitempty"`
	PublicSubscriptionMultiple        float64 `json:"public_subscription_multiple,omitempty"`
	InternationalSubscriptionMultiple float64 `json:"international_subscription_multiple,omitempty"`
	OneLotSuccessRate                 float64 `json:"one_lot_success_rate,omitempty"`
	GreyMarketReturn                  float64 `json:"grey_market_return,omitempty"`

	FinancingAPR float64 `json:"financing_apr,omitempty"`
	FeePct       float64 `json:"fee_pct,omitempty"`
	FXCostPct    float64 `json:"fx_cost_pct,omitempty"`

	AllocationCalibrationSamples     []AllocationCalibrationSample `json:"-"`
	AllocationCalibrationListingDate time.Time                     `json:"-"`
	AllocationMechanism              string                        `json:"allocation_mechanism,omitempty"`
	IsSpecialist18C                  bool                          `json:"is_specialist_18c,omitempty"`
}

type SubscriptionIntent struct {
	Action                     string             `json:"action"`
	StockCode                  string             `json:"stock_code"`
	ApplicationAmountHKD       float64            `json:"application_amount_hkd,omitempty"`
	CashRequiredHKD            float64            `json:"cash_required_hkd,omitempty"`
	ExecutionMode              string             `json:"execution_mode,omitempty"`
	ExpectedAllocationHKD      float64            `json:"expected_allocation_hkd,omitempty"`
	ExpectedAllocatedLots      float64            `json:"expected_allocated_lots,omitempty"`
	ExpectedGrossHKD           float64            `json:"expected_gross_hkd,omitempty"`
	FinancingCostHKD           float64            `json:"financing_cost_hkd,omitempty"`
	AllocationCostHKD          float64            `json:"allocation_cost_hkd,omitempty"`
	FixedFeeHKD                float64            `json:"fixed_fee_hkd,omitempty"`
	TailRiskCostHKD            float64            `json:"tail_risk_cost_hkd,omitempty"`
	ExpectedNetHKD             float64            `json:"expected_net_hkd"`
	ExpectedNetPct             float64            `json:"expected_net_pct"`
	ExpectedCashROI            float64            `json:"expected_cash_roi"`
	ExpectedReturnPct          float64            `json:"expected_return_pct"`
	AllocationRate             float64            `json:"allocation_rate"`
	BaseAllocationRate         float64            `json:"base_allocation_rate,omitempty"`
	OneLotAnchoredRate         float64            `json:"one_lot_anchored_rate,omitempty"`
	FinalAllocationRate        float64            `json:"final_allocation_rate,omitempty"`
	AllocationSource           string             `json:"allocation_source,omitempty"`
	AllocationConfidence       string             `json:"allocation_confidence,omitempty"`
	AllocationReason           string             `json:"allocation_reason,omitempty"`
	CalibratedAllocationRate   float64            `json:"calibrated_allocation_rate,omitempty"`
	CalibrationBucket          string             `json:"calibration_bucket,omitempty"`
	CalibrationSampleCount     int                `json:"calibration_sample_count,omitempty"`
	CalibrationShrinkageWeight float64            `json:"calibration_shrinkage_weight,omitempty"`
	EmpiricalAllocationRate    float64            `json:"empirical_allocation_rate,omitempty"`
	RuleAllocationRate         float64            `json:"rule_allocation_rate,omitempty"`
	LossProbability            float64            `json:"loss_probability"`
	Score                      float64            `json:"score"`
	Reason                     string             `json:"reason,omitempty"`
	Metadata                   map[string]any     `json:"metadata,omitempty"`
	LadderEvaluations          []LadderEvaluation `json:"ladder_evaluations,omitempty"`
}

type LadderEvaluation struct {
	Lots                       int     `json:"lots"`
	ApplicationAmountHKD       float64 `json:"application_amount_hkd"`
	CashRequiredHKD            float64 `json:"cash_required_hkd"`
	ExpectedAllocationRate     float64 `json:"expected_allocation_rate"`
	ExpectedAllocatedAmountHKD float64 `json:"expected_allocated_amount_hkd"`
	ExpectedAllocatedLots      float64 `json:"expected_allocated_lots"`
	PredictedFirstDayReturn    float64 `json:"predicted_first_day_return"`
	LossProbability            float64 `json:"loss_probability"`
	GrossProfitHKD             float64 `json:"gross_profit_hkd"`
	FixedFeeHKD                float64 `json:"fixed_fee_hkd"`
	TradingFeeHKD              float64 `json:"trading_fee_hkd"`
	TailRiskCostHKD            float64 `json:"tail_risk_cost_hkd"`
	FinancingCostHKD           float64 `json:"financing_cost_hkd"`
	ExpectedNetProfitHKD       float64 `json:"expected_net_profit_hkd"`
	MarginalNetProfitHKD       float64 `json:"marginal_net_profit_hkd"`
	SelectedByOptimizer        bool    `json:"selected_by_optimizer"`
	SkipReason                 string  `json:"skip_reason,omitempty"`
	AllocationSource           string  `json:"allocation_source,omitempty"`
	AllocationReason           string  `json:"allocation_reason,omitempty"`
	AllocationConfidence       string  `json:"allocation_confidence,omitempty"`
	CalibratedAllocationRate   float64 `json:"calibrated_allocation_rate,omitempty"`
	CalibrationBucket          string  `json:"calibration_bucket,omitempty"`
	CalibrationSampleCount     int     `json:"calibration_sample_count,omitempty"`
	CalibrationShrinkageWeight float64 `json:"calibration_shrinkage_weight,omitempty"`
	EmpiricalAllocationRate    float64 `json:"empirical_allocation_rate,omitempty"`
	RuleAllocationRate         float64 `json:"rule_allocation_rate,omitempty"`
}

type Output struct {
	Subscriptions    []SubscriptionIntent `json:"subscriptions"`
	RuntimeStateNext map[string]any       `json:"runtime_state_next"`
	Diagnostics      map[string]any       `json:"diagnostics,omitempty"`
}
