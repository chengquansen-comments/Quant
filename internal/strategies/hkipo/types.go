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

	ApplicationLotTiersSourceHKEXProspectus        = "hkex_prospectus"
	ApplicationLotTiersSourceDuetopia              = "duetopia"
	ApplicationLotTiersSourceOfficialProspectus    = "official_prospectus"
	ApplicationLotTiersSourceOfficialAllotment     = "official_allotment_result"
	ApplicationLotTiersSourceManualImport          = "manual_import"
	ApplicationLotTiersSourceDerivedPublicOfferCap = "derived_public_offer_cap"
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
	NameZH    string `json:"name_zh,omitempty"`
	Industry  string `json:"industry,omitempty"`
	Stage     string `json:"stage,omitempty"`
	Sponsors  string `json:"sponsors,omitempty"`

	OfferPriceHKD float64 `json:"offer_price_hkd"`
	BoardLotSize  int     `json:"board_lot_size"`
	DaysLocked    int     `json:"days_locked"`
	DecisionMS    int64   `json:"decision_ms,omitempty"`
	ListingMS     int64   `json:"listing_ms,omitempty"`
	CashReleaseMS int64   `json:"cash_release_ms,omitempty"`
	// ApplicationLotTiers is the valid IPO application ladder in board lots.
	// When present, sizing must snap to one of these tiers instead of any lot count.
	ApplicationLotTiers       []int  `json:"application_lot_tiers,omitempty"`
	ApplicationLotTiersSource string `json:"application_lot_tiers_source,omitempty"`

	OfferSizeHKD             float64 `json:"offer_size_hkd,omitempty"`
	MarketCapHKD             float64 `json:"market_cap_hkd,omitempty"`
	OfferToMarketCapPct      float64 `json:"offer_to_market_cap_pct,omitempty"`
	PublicOfferPct           float64 `json:"public_offer_pct,omitempty"`
	InitialPublicOfferShares float64 `json:"initial_public_offer_shares,omitempty"`
	FinalPublicOfferShares   float64 `json:"final_public_offer_shares,omitempty"`
	PoolPublicOfferShares    float64 `json:"pool_public_offer_shares,omitempty"`
	CornerstonePct           float64 `json:"cornerstone_pct,omitempty"`
	OldSharePct              float64 `json:"old_share_pct,omitempty"`
	AShareListed             bool    `json:"a_share_listed,omitempty"`
	AShareCode               string  `json:"a_share_code,omitempty"`
	ASharePriceCNY           float64 `json:"a_share_price_cny,omitempty"`
	HAPremiumPct             float64 `json:"h_a_premium_pct,omitempty"`

	PriceToSales            float64 `json:"price_to_sales,omitempty"`
	PriceToEarnings         float64 `json:"price_to_earnings,omitempty"`
	RevenueGrowth           float64 `json:"revenue_growth,omitempty"`
	GrossMargin             float64 `json:"gross_margin,omitempty"`
	NetMargin               float64 `json:"net_margin,omitempty"`
	OperatingCashFlowMargin float64 `json:"operating_cash_flow_margin,omitempty"`

	SponsorScore                float64 `json:"sponsor_score,omitempty"`
	UnderwriterScore            float64 `json:"underwriter_score,omitempty"`
	SponsorHistoryAvgDay1Return float64 `json:"sponsor_history_avg_day1_return,omitempty"`
	SponsorHistoryAlpha         float64 `json:"sponsor_history_alpha,omitempty"`
	SponsorHistoryWinRate       float64 `json:"sponsor_history_win_rate,omitempty"`
	SponsorHistoryBreakRate     float64 `json:"sponsor_history_break_rate,omitempty"`
	SponsorHistorySampleCount   float64 `json:"sponsor_history_sample_count,omitempty"`
	SponsorHistoryDecayedCount  float64 `json:"sponsor_history_decayed_count,omitempty"`
	SponsorHistoryRecentCount   float64 `json:"sponsor_history_recent_count,omitempty"`
	SponsorHistoryConfidence    float64 `json:"sponsor_history_confidence,omitempty"`
	SponsorSyndicateTopScore    float64 `json:"sponsor_syndicate_top_score,omitempty"`
	SponsorSyndicateAvgScore    float64 `json:"sponsor_syndicate_avg_score,omitempty"`
	SponsorSyndicateCount       float64 `json:"sponsor_syndicate_count,omitempty"`

	HSI20DLogReturn     float64 `json:"hsi_20d_log_return,omitempty"`
	HSTECH20DLogReturn  float64 `json:"hstech_20d_log_return,omitempty"`
	Sector20DLogReturn  float64 `json:"sector_20d_log_return,omitempty"`
	MarketVolatility21D float64 `json:"market_volatility_21d,omitempty"`

	RecentIPOAvgReturn               float64 `json:"recent_ipo_avg_return,omitempty"`
	RecentIPOWinRate                 float64 `json:"recent_ipo_win_rate,omitempty"`
	RecentIPOBreakRate               float64 `json:"recent_ipo_break_rate,omitempty"`
	RecentIPOMomentum                float64 `json:"recent_ipo_momentum,omitempty"`
	RecentIPOReturnVolatility        float64 `json:"recent_ipo_return_volatility,omitempty"`
	RecentIPOCount30D                float64 `json:"recent_ipo_count_30d,omitempty"`
	RecentPublicSubscriptionMedian   float64 `json:"recent_public_subscription_median,omitempty"`
	RecentPublicSubscriptionP75      float64 `json:"recent_public_subscription_p75,omitempty"`
	RecentPublicSubscriptionMax      float64 `json:"recent_public_subscription_max,omitempty"`
	RecentPublicSubscriptionHotRate  float64 `json:"recent_public_subscription_hot_rate,omitempty"`
	RecentPublicSubscriptionMomentum float64 `json:"recent_public_subscription_momentum,omitempty"`
	RecentPublicSubscriptionCount    float64 `json:"recent_public_subscription_count,omitempty"`
	RecentPublicDemandMedianHKD      float64 `json:"recent_public_demand_median_hkd,omitempty"`
	RecentPublicDemandP75HKD         float64 `json:"recent_public_demand_p75_hkd,omitempty"`
	RecentPublicDemandMaxHKD         float64 `json:"recent_public_demand_max_hkd,omitempty"`
	RecentPublicDemandPoolHKD        float64 `json:"recent_public_demand_pool_hkd,omitempty"`
	RecentPublicDemandCount          float64 `json:"recent_public_demand_count,omitempty"`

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

	SameBatchIPOCount                      float64 `json:"same_batch_ipo_count,omitempty"`
	SameBatchTotalOfferSizeHKD             float64 `json:"same_batch_total_offer_size_hkd,omitempty"`
	SameBatchOfferSizeShare                float64 `json:"same_batch_offer_size_share,omitempty"`
	SameBatchPublicSubscriptionRankPct     float64 `json:"same_batch_public_subscription_rank_pct,omitempty"`
	SameBatchPublicSubscriptionRelative    float64 `json:"same_batch_public_subscription_relative,omitempty"`
	SameBatchMaxPublicSubscriptionMultiple float64 `json:"same_batch_max_public_subscription_multiple,omitempty"`
	SameBatchHotIPOCount                   float64 `json:"same_batch_hot_ipo_count,omitempty"`
	SameBatchPublicDemandHKD               float64 `json:"same_batch_public_demand_hkd,omitempty"`
	SameBatchTotalPublicDemandHKD          float64 `json:"same_batch_total_public_demand_hkd,omitempty"`

	InitialPublicOfferHKD        float64 `json:"initial_public_offer_hkd,omitempty"`
	EstimatedFinalPublicOfferPct float64 `json:"estimated_final_public_offer_pct,omitempty"`
	EstimatedFinalPublicOfferHKD float64 `json:"estimated_final_public_offer_hkd,omitempty"`
	TopHeadApplicationLots       int     `json:"top_head_application_lots,omitempty"`
	TopHeadApplicationAmountHKD  float64 `json:"top_head_application_amount_hkd,omitempty"`
	TopHeadToOfferSizePct        float64 `json:"top_head_to_offer_size_pct,omitempty"`
}

type AllocationLadderStructure struct {
	ApplicationGroup             string  `json:"application_group,omitempty"`
	ApplicationGroupThresholdHKD float64 `json:"application_group_threshold_hkd,omitempty"`
	EffectiveBHeadLots           int     `json:"effective_b_head_lots,omitempty"`
	EffectiveBHeadAmountHKD      float64 `json:"effective_b_head_amount_hkd,omitempty"`
	BPositionRatio               float64 `json:"b_position_ratio,omitempty"`
	BLogPosition                 float64 `json:"b_log_position,omitempty"`
	BRankPct                     float64 `json:"b_rank_pct,omitempty"`
	BAmountLog                   float64 `json:"b_amount_log,omitempty"`
	InitialHongKongOfferShares   float64 `json:"initial_hk_offer_shares,omitempty"`
	TopHeadPctOfInitialHKOffer   float64 `json:"top_head_pct_of_initial_hk_offer,omitempty"`
	TopHeadSharesCap             float64 `json:"top_head_shares_cap,omitempty"`
	TopHeadLotsCap               int     `json:"top_head_lots_cap,omitempty"`
	TopHeadAmountHKD             float64 `json:"top_head_amount_hkd,omitempty"`
}

type SubscriptionIntent struct {
	Action                            string                    `json:"action"`
	StockCode                         string                    `json:"stock_code"`
	ApplicationAmountHKD              float64                   `json:"application_amount_hkd,omitempty"`
	CashRequiredHKD                   float64                   `json:"cash_required_hkd,omitempty"`
	ExecutionMode                     string                    `json:"execution_mode,omitempty"`
	ExpectedAllocationHKD             float64                   `json:"expected_allocation_hkd,omitempty"`
	ExpectedAllocatedLots             float64                   `json:"expected_allocated_lots,omitempty"`
	ExpectedGrossHKD                  float64                   `json:"expected_gross_hkd,omitempty"`
	FinancingCostHKD                  float64                   `json:"financing_cost_hkd,omitempty"`
	AllocationCostHKD                 float64                   `json:"allocation_cost_hkd,omitempty"`
	FixedFeeHKD                       float64                   `json:"fixed_fee_hkd,omitempty"`
	TailRiskCostHKD                   float64                   `json:"tail_risk_cost_hkd,omitempty"`
	ExpectedNetHKD                    float64                   `json:"expected_net_hkd"`
	ExpectedNetPct                    float64                   `json:"expected_net_pct"`
	ExpectedCashROI                   float64                   `json:"expected_cash_roi"`
	ExpectedReturnPct                 float64                   `json:"expected_return_pct"`
	PredictedReturnP05                float64                   `json:"predicted_return_p05"`
	PredictedReturnP50                float64                   `json:"predicted_return_p50"`
	PredictedReturnP95                float64                   `json:"predicted_return_p95"`
	ExpectedNetProfitP05              float64                   `json:"expected_net_profit_p05"`
	ExpectedNetProfitP50              float64                   `json:"expected_net_profit_p50"`
	ExpectedNetProfitP95              float64                   `json:"expected_net_profit_p95"`
	AllocationRate                    float64                   `json:"allocation_rate"`
	OneLotSuccessRate                 float64                   `json:"one_lot_success_rate,omitempty"`
	GuaranteedOneLotLots              int                       `json:"guaranteed_one_lot_lots,omitempty"`
	GuaranteedOneLotAmountHKD         float64                   `json:"guaranteed_one_lot_amount_hkd,omitempty"`
	GuaranteedOneLotSource            string                    `json:"guaranteed_one_lot_source,omitempty"`
	GuaranteedOneLotReason            string                    `json:"guaranteed_one_lot_reason,omitempty"`
	LotsToGuaranteedOneLot            int                       `json:"lots_to_guaranteed_one_lot,omitempty"`
	BaseAllocationRate                float64                   `json:"base_allocation_rate,omitempty"`
	OneLotAnchoredRate                float64                   `json:"one_lot_anchored_rate,omitempty"`
	FinalAllocationRate               float64                   `json:"final_allocation_rate,omitempty"`
	AllocationSource                  string                    `json:"allocation_source,omitempty"`
	AllocationConfidence              string                    `json:"allocation_confidence,omitempty"`
	AllocationReason                  string                    `json:"allocation_reason,omitempty"`
	CalibratedAllocationRate          float64                   `json:"calibrated_allocation_rate,omitempty"`
	CalibrationBucket                 string                    `json:"calibration_bucket,omitempty"`
	CalibrationSampleCount            int                       `json:"calibration_sample_count,omitempty"`
	CalibrationShrinkageWeight        float64                   `json:"calibration_shrinkage_weight,omitempty"`
	EmpiricalAllocationRate           float64                   `json:"empirical_allocation_rate,omitempty"`
	RuleAllocationRate                float64                   `json:"rule_allocation_rate,omitempty"`
	AllocationGroup                   string                    `json:"allocation_group,omitempty"`
	AllocationRegime                  string                    `json:"allocation_regime,omitempty"`
	PublicFinalPct                    float64                   `json:"public_final_pct,omitempty"`
	EffectiveBHeadLots                int                       `json:"effective_b_head_lots,omitempty"`
	EffectiveBHeadAmountHKD           float64                   `json:"effective_b_head_amount_hkd,omitempty"`
	BPositionRatio                    float64                   `json:"b_position_ratio,omitempty"`
	BLogPosition                      float64                   `json:"b_log_position,omitempty"`
	BRankPct                          float64                   `json:"b_rank_pct,omitempty"`
	BAmountLog                        float64                   `json:"b_amount_log,omitempty"`
	PublicFinalPctSource              string                    `json:"public_final_pct_source,omitempty"`
	DemandBucket                      string                    `json:"demand_bucket,omitempty"`
	DemandBucketSource                string                    `json:"demand_bucket_source,omitempty"`
	DemandBucketP25                   float64                   `json:"demand_bucket_p25,omitempty"`
	DemandBucketP60                   float64                   `json:"demand_bucket_p60,omitempty"`
	DemandBucketP85                   float64                   `json:"demand_bucket_p85,omitempty"`
	BucketSelectedModel               string                    `json:"bucket_selected_model,omitempty"`
	BucketSelectorReason              string                    `json:"bucket_selector_reason,omitempty"`
	BucketSelectorSampleCount         int                       `json:"bucket_selector_sample_count,omitempty"`
	BucketSelectorTrainProfitErrorHKD float64                   `json:"bucket_selector_train_profit_error_hkd,omitempty"`
	BucketSelectorTrainClippedMAPE    float64                   `json:"bucket_selector_train_clipped_mape,omitempty"`
	BucketSelectorTrainMAE            float64                   `json:"bucket_selector_train_mae,omitempty"`
	TopHeadLotsCap                    int                       `json:"top_head_lots_cap,omitempty"`
	TopHeadAmountHKD                  float64                   `json:"top_head_amount_hkd,omitempty"`
	AllocationLadderStructure         AllocationLadderStructure `json:"allocation_ladder_structure,omitempty"`
	LossProbability                   float64                   `json:"loss_probability"`
	Score                             float64                   `json:"score"`
	Reason                            string                    `json:"reason,omitempty"`
	Metadata                          map[string]any            `json:"metadata,omitempty"`
	LadderEvaluations                 []LadderEvaluation        `json:"ladder_evaluations,omitempty"`
}

type LadderEvaluation struct {
	Lots                              int                       `json:"lots"`
	ApplicationAmountHKD              float64                   `json:"application_amount_hkd"`
	CashRequiredHKD                   float64                   `json:"cash_required_hkd"`
	ExpectedAllocationRate            float64                   `json:"expected_allocation_rate"`
	ExpectedAllocatedAmountHKD        float64                   `json:"expected_allocated_amount_hkd"`
	ExpectedAllocatedLots             float64                   `json:"expected_allocated_lots"`
	OneLotSuccessRate                 float64                   `json:"one_lot_success_rate,omitempty"`
	GuaranteedOneLotLots              int                       `json:"guaranteed_one_lot_lots,omitempty"`
	GuaranteedOneLotAmountHKD         float64                   `json:"guaranteed_one_lot_amount_hkd,omitempty"`
	GuaranteedOneLotSource            string                    `json:"guaranteed_one_lot_source,omitempty"`
	GuaranteedOneLotReason            string                    `json:"guaranteed_one_lot_reason,omitempty"`
	LotsToGuaranteedOneLot            int                       `json:"lots_to_guaranteed_one_lot,omitempty"`
	PredictedFirstDayReturn           float64                   `json:"predicted_first_day_return"`
	PredictedReturnP05                float64                   `json:"predicted_return_p05"`
	PredictedReturnP50                float64                   `json:"predicted_return_p50"`
	PredictedReturnP95                float64                   `json:"predicted_return_p95"`
	LossProbability                   float64                   `json:"loss_probability"`
	GrossProfitHKD                    float64                   `json:"gross_profit_hkd"`
	FixedFeeHKD                       float64                   `json:"fixed_fee_hkd"`
	TradingFeeHKD                     float64                   `json:"trading_fee_hkd"`
	TailRiskCostHKD                   float64                   `json:"tail_risk_cost_hkd"`
	FinancingCostHKD                  float64                   `json:"financing_cost_hkd"`
	ExpectedNetProfitHKD              float64                   `json:"expected_net_profit_hkd"`
	ExpectedNetProfitP05              float64                   `json:"expected_net_profit_p05"`
	ExpectedNetProfitP50              float64                   `json:"expected_net_profit_p50"`
	ExpectedNetProfitP95              float64                   `json:"expected_net_profit_p95"`
	MarginalNetProfitHKD              float64                   `json:"marginal_net_profit_hkd"`
	SelectedByOptimizer               bool                      `json:"selected_by_optimizer"`
	SkipReason                        string                    `json:"skip_reason,omitempty"`
	AllocationSource                  string                    `json:"allocation_source,omitempty"`
	AllocationReason                  string                    `json:"allocation_reason,omitempty"`
	AllocationConfidence              string                    `json:"allocation_confidence,omitempty"`
	CalibratedAllocationRate          float64                   `json:"calibrated_allocation_rate,omitempty"`
	CalibrationBucket                 string                    `json:"calibration_bucket,omitempty"`
	CalibrationSampleCount            int                       `json:"calibration_sample_count,omitempty"`
	CalibrationShrinkageWeight        float64                   `json:"calibration_shrinkage_weight,omitempty"`
	EmpiricalAllocationRate           float64                   `json:"empirical_allocation_rate,omitempty"`
	RuleAllocationRate                float64                   `json:"rule_allocation_rate,omitempty"`
	AllocationGroup                   string                    `json:"allocation_group,omitempty"`
	AllocationRegime                  string                    `json:"allocation_regime,omitempty"`
	PublicFinalPct                    float64                   `json:"public_final_pct,omitempty"`
	EffectiveBHeadLots                int                       `json:"effective_b_head_lots,omitempty"`
	EffectiveBHeadAmountHKD           float64                   `json:"effective_b_head_amount_hkd,omitempty"`
	BPositionRatio                    float64                   `json:"b_position_ratio,omitempty"`
	BLogPosition                      float64                   `json:"b_log_position,omitempty"`
	BRankPct                          float64                   `json:"b_rank_pct,omitempty"`
	BAmountLog                        float64                   `json:"b_amount_log,omitempty"`
	PublicFinalPctSource              string                    `json:"public_final_pct_source,omitempty"`
	DemandBucket                      string                    `json:"demand_bucket,omitempty"`
	DemandBucketSource                string                    `json:"demand_bucket_source,omitempty"`
	DemandBucketP25                   float64                   `json:"demand_bucket_p25,omitempty"`
	DemandBucketP60                   float64                   `json:"demand_bucket_p60,omitempty"`
	DemandBucketP85                   float64                   `json:"demand_bucket_p85,omitempty"`
	BucketSelectedModel               string                    `json:"bucket_selected_model,omitempty"`
	BucketSelectorReason              string                    `json:"bucket_selector_reason,omitempty"`
	BucketSelectorSampleCount         int                       `json:"bucket_selector_sample_count,omitempty"`
	BucketSelectorTrainProfitErrorHKD float64                   `json:"bucket_selector_train_profit_error_hkd,omitempty"`
	BucketSelectorTrainClippedMAPE    float64                   `json:"bucket_selector_train_clipped_mape,omitempty"`
	BucketSelectorTrainMAE            float64                   `json:"bucket_selector_train_mae,omitempty"`
	TopHeadLotsCap                    int                       `json:"top_head_lots_cap,omitempty"`
	TopHeadAmountHKD                  float64                   `json:"top_head_amount_hkd,omitempty"`
	AllocationLadderStructure         AllocationLadderStructure `json:"allocation_ladder_structure,omitempty"`
}

type Output struct {
	Subscriptions    []SubscriptionIntent `json:"subscriptions"`
	RuntimeStateNext map[string]any       `json:"runtime_state_next"`
	Diagnostics      map[string]any       `json:"diagnostics,omitempty"`
}
