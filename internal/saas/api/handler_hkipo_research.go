package api

import (
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"strconv"
	"strings"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
	"gorm.io/gorm/clause"
)

type HKIPOResearchHandler struct {
	db *store.DB
}

type hkipoEventPayload struct {
	DecisionMS           int64                   `json:"decision_ms"`
	ListingMS            int64                   `json:"listing_ms,omitempty"`
	DataAsOfMS           int64                   `json:"data_as_of_ms,omitempty"`
	Source               string                  `json:"source,omitempty"`
	Sponsors             string                  `json:"sponsors,omitempty"`
	Candidate            hkipo.CandidateSnapshot `json:"candidate"`
	ActualAllocationRate float64                 `json:"actual_allocation_rate,omitempty"`
	ActualExitReturnPct  float64                 `json:"actual_exit_return_pct,omitempty"`
	ActualWeek1ReturnPct float64                 `json:"actual_week1_return_pct,omitempty"`
	ActualCostPct        float64                 `json:"actual_cost_pct,omitempty"`
}

type upsertHKIPOEventsRequest struct {
	Events []hkipoEventPayload `json:"events"`
}

type hkipoBacktestRequest struct {
	StartingCashHKD   float64         `json:"starting_cash_hkd"`
	FromMS            int64           `json:"from_ms,omitempty"`
	ToMS              int64           `json:"to_ms,omitempty"`
	ModelID           string          `json:"model_id,omitempty"`
	FinancingLeverage float64         `json:"financing_leverage,omitempty"`
	ParamPack         json.RawMessage `json:"param_pack,omitempty"`
}

type hkipoCalibrateRequest struct {
	FromMS      int64   `json:"from_ms,omitempty"`
	ToMS        int64   `json:"to_ms,omitempty"`
	RidgeLambda float64 `json:"ridge_lambda,omitempty"`
	TestRatio   float64 `json:"test_ratio,omitempty"`
}

type hkipoCalibrationResponse struct {
	ChampionID uint                       `json:"champion_id"`
	ParamPack  hkipo.CalibrationParamPack `json:"param_pack"`
	Report     hkipo.CalibrationReport    `json:"report"`
}

type hkipoPredictionView struct {
	DecisionMS                                int64   `json:"decision_ms"`
	ListingMS                                 int64   `json:"listing_ms,omitempty"`
	StockCode                                 string  `json:"stock_code"`
	Name                                      string  `json:"name,omitempty"`
	Industry                                  string  `json:"industry,omitempty"`
	Sponsors                                  string  `json:"sponsors,omitempty"`
	OfferPriceHKD                             float64 `json:"offer_price_hkd"`
	BoardLotSize                              int     `json:"board_lot_size"`
	DaysLocked                                int     `json:"days_locked,omitempty"`
	OfferSizeHKD                              float64 `json:"offer_size_hkd,omitempty"`
	MarketCapHKD                              float64 `json:"market_cap_hkd,omitempty"`
	OfferToMarketCapPct                       float64 `json:"offer_to_market_cap_pct,omitempty"`
	PublicOfferPct                            float64 `json:"public_offer_pct,omitempty"`
	CornerstonePct                            float64 `json:"cornerstone_pct,omitempty"`
	RevenueGrowth                             float64 `json:"revenue_growth,omitempty"`
	GrossMargin                               float64 `json:"gross_margin,omitempty"`
	NetMargin                                 float64 `json:"net_margin,omitempty"`
	SponsorScore                              float64 `json:"sponsor_score,omitempty"`
	UnderwriterScore                          float64 `json:"underwriter_score,omitempty"`
	SponsorHistoryAvgDay1Return               float64 `json:"sponsor_history_avg_day1_return,omitempty"`
	SponsorHistoryAlpha                       float64 `json:"sponsor_history_alpha,omitempty"`
	SponsorHistoryWinRate                     float64 `json:"sponsor_history_win_rate,omitempty"`
	SponsorHistoryBreakRate                   float64 `json:"sponsor_history_break_rate,omitempty"`
	SponsorHistorySampleCount                 float64 `json:"sponsor_history_sample_count,omitempty"`
	SponsorHistoryDecayedCount                float64 `json:"sponsor_history_decayed_count,omitempty"`
	SponsorHistoryRecentCount                 float64 `json:"sponsor_history_recent_count,omitempty"`
	SponsorHistoryConfidence                  float64 `json:"sponsor_history_confidence,omitempty"`
	SponsorSyndicateTopScore                  float64 `json:"sponsor_syndicate_top_score,omitempty"`
	SponsorSyndicateAvgScore                  float64 `json:"sponsor_syndicate_avg_score,omitempty"`
	SponsorSyndicateCount                     float64 `json:"sponsor_syndicate_count,omitempty"`
	MarginSubscriptionMultiple                float64 `json:"margin_subscription_multiple,omitempty"`
	PublicSubscriptionMultiple                float64 `json:"public_subscription_multiple,omitempty"`
	InternationalSubscriptionMultiple         float64 `json:"international_subscription_multiple,omitempty"`
	OneLotSuccessRate                         float64 `json:"one_lot_success_rate,omitempty"`
	ForecastMarginSubscriptionMultiple        float64 `json:"forecast_margin_subscription_multiple,omitempty"`
	ForecastPublicSubscriptionMultiple        float64 `json:"forecast_public_subscription_multiple,omitempty"`
	ForecastInternationalSubscriptionMultiple float64 `json:"forecast_international_subscription_multiple,omitempty"`
	ForecastOneLotSuccessRate                 float64 `json:"forecast_one_lot_success_rate,omitempty"`
	RecentIPOAvgReturn                        float64 `json:"recent_ipo_avg_return,omitempty"`
	RecentIPOWinRate                          float64 `json:"recent_ipo_win_rate,omitempty"`
	RecentIPOBreakRate                        float64 `json:"recent_ipo_break_rate,omitempty"`
	RecentIPOMomentum                         float64 `json:"recent_ipo_momentum,omitempty"`
	RecentIPOReturnVolatility                 float64 `json:"recent_ipo_return_volatility,omitempty"`
	RecentIPOCount30D                         float64 `json:"recent_ipo_count_30d,omitempty"`
	GreyMarketReturn                          float64 `json:"grey_market_return,omitempty"`
	FinancingAPR                              float64 `json:"financing_apr,omitempty"`
	FeePct                                    float64 `json:"fee_pct,omitempty"`
	ApplicationAmountHKD                      float64 `json:"application_amount_hkd,omitempty"`
	CashRequiredHKD                           float64 `json:"cash_required_hkd,omitempty"`
	ExecutionMode                             string  `json:"execution_mode,omitempty"`
	ApplicationLots                           int     `json:"application_lots,omitempty"`
	HasLotTiers                               bool    `json:"has_lot_tiers"`
	ApplicationTierCount                      int     `json:"application_tier_count,omitempty"`
	AllocationRate                            float64 `json:"allocation_rate"`
	ExpectedCashROI                           float64 `json:"expected_cash_roi"`
	ExpectedNetHKD                            float64 `json:"expected_net_hkd"`
	ExpectedDay1ReturnPct                     float64 `json:"expected_day1_return_pct"`
	PredictedReturnP05                        float64 `json:"predicted_return_p05,omitempty"`
	PredictedReturnP50                        float64 `json:"predicted_return_p50,omitempty"`
	PredictedReturnP95                        float64 `json:"predicted_return_p95,omitempty"`
	ExpectedNetProfitP05                      float64 `json:"expected_net_profit_p05,omitempty"`
	ExpectedNetProfitP50                      float64 `json:"expected_net_profit_p50,omitempty"`
	ExpectedNetProfitP95                      float64 `json:"expected_net_profit_p95,omitempty"`
	ExpectedWeek1ReturnPct                    float64 `json:"expected_week1_return_pct"`
	LossProbability                           float64 `json:"loss_probability"`
	Score                                     float64 `json:"score"`
	Action                                    string  `json:"action"`
	ActualAllocationRate                      float64 `json:"actual_allocation_rate,omitempty"`
	ActualDay1ReturnPct                       float64 `json:"actual_day1_return_pct,omitempty"`
	ActualWeek1ReturnPct                      float64 `json:"actual_week1_return_pct,omitempty"`
	ActualCostPct                             float64 `json:"actual_cost_pct,omitempty"`
}

type hkipoModelView struct {
	ID          string                   `json:"id"`
	Name        string                   `json:"name"`
	Role        string                   `json:"role"`
	IsDefault   bool                     `json:"is_default"`
	IsChampion  bool                     `json:"is_champion"`
	CreatedAt   *time.Time               `json:"created_at,omitempty"`
	ActivatedAt *time.Time               `json:"activated_at,omitempty"`
	Report      *hkipo.CalibrationReport `json:"report,omitempty"`
}

type hkipoDatasetSummary struct {
	Count                           int     `json:"count"`
	FromDecisionMS                  int64   `json:"from_decision_ms,omitempty"`
	ToDecisionMS                    int64   `json:"to_decision_ms,omitempty"`
	PublicSubscriptionMultipleCount int     `json:"public_subscription_multiple_count"`
	OneLotSuccessRateCount          int     `json:"one_lot_success_rate_count"`
	RecentIPOFeatureCount           int     `json:"recent_ipo_feature_count"`
	RecentIPOMomentumCount          int     `json:"recent_ipo_momentum_count"`
	RecentIPOVolatilityCount        int     `json:"recent_ipo_volatility_count"`
	RecentIPOCount30DCount          int     `json:"recent_ipo_count_30d_count"`
	OfferToMarketCapCount           int     `json:"offer_to_market_cap_count"`
	Day1LabelCount                  int     `json:"day1_label_count"`
	Week1LabelCount                 int     `json:"week1_label_count"`
	AverageDay1ReturnPct            float64 `json:"average_day1_return_pct"`
	AverageWeek1ReturnPct           float64 `json:"average_week1_return_pct"`
	Day1WinRate                     float64 `json:"day1_win_rate"`
	Day1BreakRate                   float64 `json:"day1_break_rate"`
}

type hkipoLiveComparisonResponse struct {
	AsOfMS                     int64                               `json:"as_of_ms"`
	StartingCashHKD            float64                             `json:"starting_cash_hkd"`
	CalibrationCoverageSummary hkipo.AllocationCalibrationCoverage `json:"calibration_coverage_summary"`
	Batches                    []hkipoLiveComparisonBatchView      `json:"batches"`
	Candidates                 []hkipoLiveCandidateView            `json:"candidates"`
	Plans                      []hkipoLiveComparisonPlanView       `json:"plans"`
}

type hkipoLiveComparisonBatchView struct {
	ID            string                        `json:"id"`
	DecisionMS    int64                         `json:"decision_ms"`
	ListingFromMS int64                         `json:"listing_from_ms,omitempty"`
	ListingToMS   int64                         `json:"listing_to_ms,omitempty"`
	Candidates    []hkipoLiveCandidateView      `json:"candidates"`
	Plans         []hkipoLiveComparisonPlanView `json:"plans"`
}

type hkipoLiveCandidateView struct {
	DecisionMS                                int64   `json:"decision_ms"`
	ListingMS                                 int64   `json:"listing_ms,omitempty"`
	StockCode                                 string  `json:"stock_code"`
	Name                                      string  `json:"name,omitempty"`
	Industry                                  string  `json:"industry,omitempty"`
	Sponsors                                  string  `json:"sponsors,omitempty"`
	OfferPriceHKD                             float64 `json:"offer_price_hkd"`
	BoardLotSize                              int     `json:"board_lot_size"`
	DaysLocked                                int     `json:"days_locked,omitempty"`
	OfferSizeHKD                              float64 `json:"offer_size_hkd,omitempty"`
	MarketCapHKD                              float64 `json:"market_cap_hkd,omitempty"`
	OfferToMarketCapPct                       float64 `json:"offer_to_market_cap_pct,omitempty"`
	PublicOfferPct                            float64 `json:"public_offer_pct,omitempty"`
	CornerstonePct                            float64 `json:"cornerstone_pct,omitempty"`
	RevenueGrowth                             float64 `json:"revenue_growth,omitempty"`
	GrossMargin                               float64 `json:"gross_margin,omitempty"`
	NetMargin                                 float64 `json:"net_margin,omitempty"`
	SponsorScore                              float64 `json:"sponsor_score,omitempty"`
	UnderwriterScore                          float64 `json:"underwriter_score,omitempty"`
	SponsorHistoryAvgDay1Return               float64 `json:"sponsor_history_avg_day1_return,omitempty"`
	SponsorHistoryAlpha                       float64 `json:"sponsor_history_alpha,omitempty"`
	SponsorHistoryWinRate                     float64 `json:"sponsor_history_win_rate,omitempty"`
	SponsorHistoryBreakRate                   float64 `json:"sponsor_history_break_rate,omitempty"`
	SponsorHistorySampleCount                 float64 `json:"sponsor_history_sample_count,omitempty"`
	SponsorHistoryDecayedCount                float64 `json:"sponsor_history_decayed_count,omitempty"`
	SponsorHistoryRecentCount                 float64 `json:"sponsor_history_recent_count,omitempty"`
	SponsorHistoryConfidence                  float64 `json:"sponsor_history_confidence,omitempty"`
	SponsorSyndicateTopScore                  float64 `json:"sponsor_syndicate_top_score,omitempty"`
	SponsorSyndicateAvgScore                  float64 `json:"sponsor_syndicate_avg_score,omitempty"`
	SponsorSyndicateCount                     float64 `json:"sponsor_syndicate_count,omitempty"`
	MarginSubscriptionMultiple                float64 `json:"margin_subscription_multiple,omitempty"`
	PublicSubscriptionMultiple                float64 `json:"public_subscription_multiple,omitempty"`
	InternationalSubscriptionMultiple         float64 `json:"international_subscription_multiple,omitempty"`
	OneLotSuccessRate                         float64 `json:"one_lot_success_rate,omitempty"`
	ForecastMarginSubscriptionMultiple        float64 `json:"forecast_margin_subscription_multiple,omitempty"`
	ForecastPublicSubscriptionMultiple        float64 `json:"forecast_public_subscription_multiple,omitempty"`
	ForecastInternationalSubscriptionMultiple float64 `json:"forecast_international_subscription_multiple,omitempty"`
	ForecastOneLotSuccessRate                 float64 `json:"forecast_one_lot_success_rate,omitempty"`
	RecentIPOAvgReturn                        float64 `json:"recent_ipo_avg_return,omitempty"`
	RecentIPOWinRate                          float64 `json:"recent_ipo_win_rate,omitempty"`
	RecentIPOBreakRate                        float64 `json:"recent_ipo_break_rate,omitempty"`
	RecentIPOMomentum                         float64 `json:"recent_ipo_momentum,omitempty"`
	RecentIPOReturnVolatility                 float64 `json:"recent_ipo_return_volatility,omitempty"`
	RecentIPOCount30D                         float64 `json:"recent_ipo_count_30d,omitempty"`
	GreyMarketReturn                          float64 `json:"grey_market_return,omitempty"`
	FinancingAPR                              float64 `json:"financing_apr,omitempty"`
	FeePct                                    float64 `json:"fee_pct,omitempty"`
	ApplicationTierCount                      int     `json:"application_tier_count"`
	ApplicationLotTiers                       []int   `json:"application_lot_tiers,omitempty"`
	ApplicationLotTiersSource                 string  `json:"application_lot_tiers_source,omitempty"`
	SameBatchIPOCount                         float64 `json:"same_batch_ipo_count,omitempty"`
	SameBatchTotalOfferSizeHKD                float64 `json:"same_batch_total_offer_size_hkd,omitempty"`
	SameBatchOfferSizeShare                   float64 `json:"same_batch_offer_size_share,omitempty"`
	SameBatchPublicSubscriptionRankPct        float64 `json:"same_batch_public_subscription_rank_pct,omitempty"`
	SameBatchPublicSubscriptionRelative       float64 `json:"same_batch_public_subscription_relative,omitempty"`
	SameBatchHotIPOCount                      float64 `json:"same_batch_hot_ipo_count,omitempty"`
	SameBatchPublicDemandHKD                  float64 `json:"same_batch_public_demand_hkd,omitempty"`
	SameBatchTotalPublicDemandHKD             float64 `json:"same_batch_total_public_demand_hkd,omitempty"`
	InitialPublicOfferHKD                     float64 `json:"initial_public_offer_hkd,omitempty"`
	EstimatedFinalPublicOfferPct              float64 `json:"estimated_final_public_offer_pct,omitempty"`
	EstimatedFinalPublicOfferHKD              float64 `json:"estimated_final_public_offer_hkd,omitempty"`
	TopHeadApplicationLots                    int     `json:"top_head_application_lots,omitempty"`
	TopHeadApplicationAmountHKD               float64 `json:"top_head_application_amount_hkd,omitempty"`
	TopHeadToOfferSizePct                     float64 `json:"top_head_to_offer_size_pct,omitempty"`
}

type hkipoLiveComparisonPlanView struct {
	ID      string                   `json:"id"`
	Name    string                   `json:"name"`
	Kind    string                   `json:"kind"`
	ModelID string                   `json:"model_id,omitempty"`
	Summary hkipoLivePlanSummaryView `json:"summary"`
	Legs    []hkipoLivePlanLegView   `json:"legs"`
}

type hkipoLivePlanSummaryView struct {
	SubscribeCount         int     `json:"subscribe_count"`
	SkipCount              int     `json:"skip_count"`
	TotalApplicationHKD    float64 `json:"total_application_hkd"`
	TotalCashRequiredHKD   float64 `json:"total_cash_required_hkd"`
	ExpectedNetHKD         float64 `json:"expected_net_hkd"`
	ExpectedCashROI        float64 `json:"expected_cash_roi"`
	AverageDay1ReturnPct   float64 `json:"average_day1_return_pct"`
	AverageLossProbability float64 `json:"average_loss_probability"`
}

type hkipoLivePlanLegView struct {
	StockCode                         string                          `json:"stock_code"`
	Name                              string                          `json:"name,omitempty"`
	Action                            string                          `json:"action"`
	Reason                            string                          `json:"reason,omitempty"`
	ExecutionMode                     string                          `json:"execution_mode,omitempty"`
	ApplicationAmountHKD              float64                         `json:"application_amount_hkd,omitempty"`
	CashRequiredHKD                   float64                         `json:"cash_required_hkd,omitempty"`
	ApplicationLots                   int                             `json:"application_lots,omitempty"`
	ExpectedAllocationHKD             float64                         `json:"expected_allocation_hkd,omitempty"`
	ExpectedAllocatedLots             float64                         `json:"expected_allocated_lots,omitempty"`
	ExpectedGrossHKD                  float64                         `json:"expected_gross_hkd,omitempty"`
	FinancingCostHKD                  float64                         `json:"financing_cost_hkd,omitempty"`
	AllocationCostHKD                 float64                         `json:"allocation_cost_hkd,omitempty"`
	FixedFeeHKD                       float64                         `json:"fixed_fee_hkd,omitempty"`
	TailRiskCostHKD                   float64                         `json:"tail_risk_cost_hkd,omitempty"`
	AllocationRate                    float64                         `json:"allocation_rate"`
	OneLotSuccessRate                 float64                         `json:"one_lot_success_rate,omitempty"`
	GuaranteedOneLotLots              int                             `json:"guaranteed_one_lot_lots,omitempty"`
	GuaranteedOneLotAmountHKD         float64                         `json:"guaranteed_one_lot_amount_hkd,omitempty"`
	GuaranteedOneLotSource            string                          `json:"guaranteed_one_lot_source,omitempty"`
	GuaranteedOneLotReason            string                          `json:"guaranteed_one_lot_reason,omitempty"`
	LotsToGuaranteedOneLot            int                             `json:"lots_to_guaranteed_one_lot,omitempty"`
	BaseAllocationRate                float64                         `json:"base_allocation_rate,omitempty"`
	OneLotAnchoredRate                float64                         `json:"one_lot_anchored_rate,omitempty"`
	FinalAllocationRate               float64                         `json:"final_allocation_rate,omitempty"`
	AllocationSource                  string                          `json:"allocation_source,omitempty"`
	AllocationConfidence              string                          `json:"allocation_confidence,omitempty"`
	AllocationReason                  string                          `json:"allocation_reason,omitempty"`
	CalibratedAllocationRate          float64                         `json:"calibrated_allocation_rate,omitempty"`
	CalibrationBucket                 string                          `json:"calibration_bucket,omitempty"`
	CalibrationSampleCount            int                             `json:"calibration_sample_count,omitempty"`
	CalibrationShrinkageWeight        float64                         `json:"calibration_shrinkage_weight,omitempty"`
	EmpiricalAllocationRate           float64                         `json:"empirical_allocation_rate,omitempty"`
	RuleAllocationRate                float64                         `json:"rule_allocation_rate,omitempty"`
	AllocationGroup                   string                          `json:"allocation_group,omitempty"`
	AllocationRegime                  string                          `json:"allocation_regime,omitempty"`
	PublicFinalPct                    float64                         `json:"public_final_pct,omitempty"`
	EffectiveBHeadLots                int                             `json:"effective_b_head_lots,omitempty"`
	EffectiveBHeadAmountHKD           float64                         `json:"effective_b_head_amount_hkd,omitempty"`
	BPositionRatio                    float64                         `json:"b_position_ratio,omitempty"`
	BLogPosition                      float64                         `json:"b_log_position,omitempty"`
	BRankPct                          float64                         `json:"b_rank_pct,omitempty"`
	BAmountLog                        float64                         `json:"b_amount_log,omitempty"`
	PublicFinalPctSource              string                          `json:"public_final_pct_source,omitempty"`
	DemandBucket                      string                          `json:"demand_bucket,omitempty"`
	DemandBucketSource                string                          `json:"demand_bucket_source,omitempty"`
	DemandBucketP25                   float64                         `json:"demand_bucket_p25,omitempty"`
	DemandBucketP60                   float64                         `json:"demand_bucket_p60,omitempty"`
	DemandBucketP85                   float64                         `json:"demand_bucket_p85,omitempty"`
	BucketSelectedModel               string                          `json:"bucket_selected_model,omitempty"`
	BucketSelectorReason              string                          `json:"bucket_selector_reason,omitempty"`
	BucketSelectorSampleCount         int                             `json:"bucket_selector_sample_count,omitempty"`
	BucketSelectorTrainProfitErrorHKD float64                         `json:"bucket_selector_train_profit_error_hkd,omitempty"`
	BucketSelectorTrainClippedMAPE    float64                         `json:"bucket_selector_train_clipped_mape,omitempty"`
	BucketSelectorTrainMAE            float64                         `json:"bucket_selector_train_mae,omitempty"`
	TopHeadLotsCap                    int                             `json:"top_head_lots_cap,omitempty"`
	TopHeadAmountHKD                  float64                         `json:"top_head_amount_hkd,omitempty"`
	AllocationLadderStructure         hkipo.AllocationLadderStructure `json:"allocation_ladder_structure,omitempty"`
	ExpectedDay1ReturnPct             float64                         `json:"expected_day1_return_pct"`
	PredictedReturnP05                float64                         `json:"predicted_return_p05,omitempty"`
	PredictedReturnP50                float64                         `json:"predicted_return_p50,omitempty"`
	PredictedReturnP95                float64                         `json:"predicted_return_p95,omitempty"`
	LossProbability                   float64                         `json:"loss_probability"`
	ExpectedNetHKD                    float64                         `json:"expected_net_hkd"`
	ExpectedNetProfitP05              float64                         `json:"expected_net_profit_p05,omitempty"`
	ExpectedNetProfitP50              float64                         `json:"expected_net_profit_p50,omitempty"`
	ExpectedNetProfitP95              float64                         `json:"expected_net_profit_p95,omitempty"`
	ExpectedCashROI                   float64                         `json:"expected_cash_roi"`
	Score                             float64                         `json:"score"`
	LadderEvaluations                 []hkipoLiveLadderEvaluationView `json:"ladder_evaluations,omitempty"`
}

type hkipoLiveLadderEvaluationView struct {
	Lots                              int                             `json:"lots"`
	ApplicationAmountHKD              float64                         `json:"application_amount_hkd"`
	CashRequiredHKD                   float64                         `json:"cash_required_hkd"`
	ExpectedAllocationRate            float64                         `json:"expected_allocation_rate"`
	ExpectedAllocatedAmountHKD        float64                         `json:"expected_allocated_amount_hkd"`
	ExpectedAllocatedLots             float64                         `json:"expected_allocated_lots"`
	OneLotSuccessRate                 float64                         `json:"one_lot_success_rate,omitempty"`
	GuaranteedOneLotLots              int                             `json:"guaranteed_one_lot_lots,omitempty"`
	GuaranteedOneLotAmountHKD         float64                         `json:"guaranteed_one_lot_amount_hkd,omitempty"`
	GuaranteedOneLotSource            string                          `json:"guaranteed_one_lot_source,omitempty"`
	GuaranteedOneLotReason            string                          `json:"guaranteed_one_lot_reason,omitempty"`
	LotsToGuaranteedOneLot            int                             `json:"lots_to_guaranteed_one_lot,omitempty"`
	PredictedFirstDayReturn           float64                         `json:"predicted_first_day_return"`
	PredictedReturnP05                float64                         `json:"predicted_return_p05,omitempty"`
	PredictedReturnP50                float64                         `json:"predicted_return_p50,omitempty"`
	PredictedReturnP95                float64                         `json:"predicted_return_p95,omitempty"`
	LossProbability                   float64                         `json:"loss_probability"`
	GrossProfitHKD                    float64                         `json:"gross_profit_hkd"`
	FixedFeeHKD                       float64                         `json:"fixed_fee_hkd"`
	TradingFeeHKD                     float64                         `json:"trading_fee_hkd"`
	TailRiskCostHKD                   float64                         `json:"tail_risk_cost_hkd"`
	FinancingCostHKD                  float64                         `json:"financing_cost_hkd"`
	ExpectedNetProfitHKD              float64                         `json:"expected_net_profit_hkd"`
	ExpectedNetProfitP05              float64                         `json:"expected_net_profit_p05,omitempty"`
	ExpectedNetProfitP50              float64                         `json:"expected_net_profit_p50,omitempty"`
	ExpectedNetProfitP95              float64                         `json:"expected_net_profit_p95,omitempty"`
	MarginalNetProfitHKD              float64                         `json:"marginal_net_profit_hkd"`
	SelectedByOptimizer               bool                            `json:"selected_by_optimizer"`
	SkipReason                        string                          `json:"skip_reason,omitempty"`
	AllocationSource                  string                          `json:"allocation_source,omitempty"`
	AllocationReason                  string                          `json:"allocation_reason,omitempty"`
	AllocationConfidence              string                          `json:"allocation_confidence,omitempty"`
	CalibratedAllocationRate          float64                         `json:"calibrated_allocation_rate,omitempty"`
	CalibrationBucket                 string                          `json:"calibration_bucket,omitempty"`
	CalibrationSampleCount            int                             `json:"calibration_sample_count,omitempty"`
	CalibrationShrinkageWeight        float64                         `json:"calibration_shrinkage_weight,omitempty"`
	EmpiricalAllocationRate           float64                         `json:"empirical_allocation_rate,omitempty"`
	RuleAllocationRate                float64                         `json:"rule_allocation_rate,omitempty"`
	AllocationGroup                   string                          `json:"allocation_group,omitempty"`
	AllocationRegime                  string                          `json:"allocation_regime,omitempty"`
	PublicFinalPct                    float64                         `json:"public_final_pct,omitempty"`
	EffectiveBHeadLots                int                             `json:"effective_b_head_lots,omitempty"`
	EffectiveBHeadAmountHKD           float64                         `json:"effective_b_head_amount_hkd,omitempty"`
	BPositionRatio                    float64                         `json:"b_position_ratio,omitempty"`
	BLogPosition                      float64                         `json:"b_log_position,omitempty"`
	BRankPct                          float64                         `json:"b_rank_pct,omitempty"`
	BAmountLog                        float64                         `json:"b_amount_log,omitempty"`
	PublicFinalPctSource              string                          `json:"public_final_pct_source,omitempty"`
	DemandBucket                      string                          `json:"demand_bucket,omitempty"`
	DemandBucketSource                string                          `json:"demand_bucket_source,omitempty"`
	DemandBucketP25                   float64                         `json:"demand_bucket_p25,omitempty"`
	DemandBucketP60                   float64                         `json:"demand_bucket_p60,omitempty"`
	DemandBucketP85                   float64                         `json:"demand_bucket_p85,omitempty"`
	BucketSelectedModel               string                          `json:"bucket_selected_model,omitempty"`
	BucketSelectorReason              string                          `json:"bucket_selector_reason,omitempty"`
	BucketSelectorSampleCount         int                             `json:"bucket_selector_sample_count,omitempty"`
	BucketSelectorTrainProfitErrorHKD float64                         `json:"bucket_selector_train_profit_error_hkd,omitempty"`
	BucketSelectorTrainClippedMAPE    float64                         `json:"bucket_selector_train_clipped_mape,omitempty"`
	BucketSelectorTrainMAE            float64                         `json:"bucket_selector_train_mae,omitempty"`
	TopHeadLotsCap                    int                             `json:"top_head_lots_cap,omitempty"`
	TopHeadAmountHKD                  float64                         `json:"top_head_amount_hkd,omitempty"`
	AllocationLadderStructure         hkipo.AllocationLadderStructure `json:"allocation_ladder_structure,omitempty"`
}

func NewHKIPOResearchHandler(db *store.DB) *HKIPOResearchHandler {
	return &HKIPOResearchHandler{db: db}
}

func (h *HKIPOResearchHandler) UpsertEvents(c *gin.Context) {
	var req upsertHKIPOEventsRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}
	if len(req.Events) == 0 {
		c.JSON(http.StatusBadRequest, gin.H{"error": "events is required"})
		return
	}

	rows := make([]store.HKIPOEvent, 0, len(req.Events))
	for i, event := range req.Events {
		row, err := payloadToHKIPOEvent(event)
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("events[%d]: %v", i, err)})
			return
		}
		rows = append(rows, row)
	}

	if err := h.db.WithContext(c.Request.Context()).
		Clauses(clause.OnConflict{
			Columns:   []clause.Column{{Name: "stock_code"}, {Name: "decision_ms"}},
			UpdateAll: true,
		}).
		Create(&rows).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("upsert hk ipo events: %v", err)})
		return
	}

	c.JSON(http.StatusCreated, gin.H{"upserted": len(rows)})
}

func (h *HKIPOResearchHandler) ListEvents(c *gin.Context) {
	rows, err := h.loadRows(c, 200)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	items := make([]hkipoEventPayload, 0, len(rows))
	for _, row := range rows {
		items = append(items, rowToPayload(row))
	}
	c.JSON(http.StatusOK, gin.H{"events": items})
}

func (h *HKIPOResearchHandler) ListModels(c *gin.Context) {
	models := []hkipoModelView{{
		ID:        "baseline",
		Name:      "Baseline",
		Role:      "builtin",
		IsDefault: true,
	}}

	var genes []store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ?", hkipo.StrategyID).
		Order("CASE WHEN activated_at IS NULL THEN 1 ELSE 0 END, activated_at DESC, id DESC").
		Limit(50).
		Find(&genes).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load hk ipo models: %v", err)})
		return
	}
	for _, gene := range genes {
		report := decodeCalibrationReport(gene.WindowScores)
		createdAt := gene.CreatedAt
		models = append(models, hkipoModelView{
			ID:          fmt.Sprintf("gene:%d", gene.ID),
			Name:        modelName(gene),
			Role:        gene.Role,
			IsChampion:  gene.Role == store.GeneRoleChampion,
			CreatedAt:   &createdAt,
			ActivatedAt: gene.ActivatedAt,
			Report:      report,
		})
	}

	c.JSON(http.StatusOK, gin.H{"models": models})
}

func (h *HKIPOResearchHandler) Backtest(c *gin.Context) {
	var req hkipoBacktestRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}
	if req.StartingCashHKD <= 0 {
		c.JSON(http.StatusBadRequest, gin.H{"error": "starting_cash_hkd must be greater than 0"})
		return
	}

	params := hkipo.DefaultParams()
	if len(req.ParamPack) > 0 && string(req.ParamPack) != "null" {
		decoded, err := hkipo.DecodeParams(req.ParamPack)
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("decode param_pack: %v", err)})
			return
		}
		params = decoded
	} else {
		decoded, err := h.resolveModelParams(c, req.ModelID)
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
			return
		}
		params = decoded
	}
	if req.FinancingLeverage > 0 {
		params.Config.FinancingLeverage = req.FinancingLeverage
		params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	}

	rows, err := h.loadResultRowsWithRange(c, req.FromMS, req.ToMS, 5000)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	if len(rows) == 0 {
		c.JSON(http.StatusBadRequest, gin.H{"error": "no hk ipo events available"})
		return
	}
	ladderResults, _, err := loadAllocationLadderResultsFromFile(allocationLadderResultsPath())
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load allocation ladder results: %v", err)})
		return
	}
	metrics, err := backtest.RunHKIPOBacktest(c.Request.Context(), rowsToBatchesWithActualAllocationRates(rows, buildActualAllocationRatesByStockLots(ladderResults)), req.StartingCashHKD, params)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("run hk ipo backtest: %v", err)})
		return
	}
	c.JSON(http.StatusOK, metrics)
}

func (h *HKIPOResearchHandler) LiveComparison(c *gin.Context) {
	startingCashHKD := 1_000_000.0
	if value, err := optionalFloat64Query(c, "starting_cash_hkd"); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	} else if value > 0 {
		startingCashHKD = value
	}
	financingLeverage := 10.0
	if value, err := optionalFloat64Query(c, "financing_leverage"); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	} else if value > 0 {
		financingLeverage = value
	}
	publicMultipleOverrides, err := parseStockFloatOverrides(c.Query("public_subscription_multiples"), "public_subscription_multiples")
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	now := time.Now().UTC()
	asOfMS := now.UnixMilli()
	asOfDateMS := time.Date(now.Year(), now.Month(), now.Day(), 0, 0, 0, 0, time.UTC).UnixMilli()
	rows, err := h.loadPendingRows(c, asOfDateMS, intQuery(c, "limit", 20, 1, 100))
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	calibrationSamples, calibrationCoverage, err := h.loadAllocationCalibrationSamples(c, asOfDateMS)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load allocation calibration samples: %v", err)})
		return
	}
	sponsorSamples, err := h.loadSponsorPerformanceSamples(c, asOfDateMS)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load sponsor performance samples: %v", err)})
		return
	}

	var genes []store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ?", hkipo.StrategyID).
		Order("CASE WHEN role = 'champion' THEN 0 ELSE 1 END, activated_at DESC, id DESC").
		Limit(10).
		Find(&genes).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load hk ipo models: %v", err)})
		return
	}

	batches := h.buildLiveComparisonBatches(rows, genes, startingCashHKD, financingLeverage, calibrationSamples, sponsorSamples, publicMultipleOverrides)
	candidateViews := make([]hkipoLiveCandidateView, 0, len(rows))
	for _, batch := range batches {
		candidateViews = append(candidateViews, batch.Candidates...)
	}
	plans := []hkipoLiveComparisonPlanView{}
	if len(batches) > 0 {
		plans = batches[0].Plans
	}
	if len(batches) == 0 {
		c.JSON(http.StatusOK, hkipoLiveComparisonResponse{
			AsOfMS:                     asOfMS,
			StartingCashHKD:            startingCashHKD,
			CalibrationCoverageSummary: calibrationCoverage,
			Batches:                    []hkipoLiveComparisonBatchView{},
			Candidates:                 candidateViews,
			Plans:                      []hkipoLiveComparisonPlanView{},
		})
		return
	}

	c.JSON(http.StatusOK, hkipoLiveComparisonResponse{
		AsOfMS:                     asOfMS,
		StartingCashHKD:            startingCashHKD,
		CalibrationCoverageSummary: calibrationCoverage,
		Batches:                    batches,
		Candidates:                 candidateViews,
		Plans:                      plans,
	})
}

func (h *HKIPOResearchHandler) Calibrate(c *gin.Context) {
	var req hkipoCalibrateRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}

	rows, err := h.loadResultRowsWithRange(c, req.FromMS, req.ToMS, 5000)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	if len(rows) == 0 {
		c.JSON(http.StatusBadRequest, gin.H{"error": "no hk ipo events available"})
		return
	}

	result, err := hkipo.Calibrate(rowsToCalibrationSamples(rows), hkipo.CalibrationOptions{
		RidgeLambda: req.RidgeLambda,
		TestRatio:   req.TestRatio,
	})
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("calibrate hk ipo model: %v", err)})
		return
	}

	paramPack, err := json.Marshal(result.Params)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("marshal calibrated params: %v", err)})
		return
	}
	reportBytes, err := json.Marshal(result.Report)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("marshal calibration report: %v", err)})
		return
	}

	var record store.GeneRecord
	err = h.db.WithContext(c.Request.Context()).Transaction(func(tx *gorm.DB) error {
		now := time.Now().UTC()
		if err := tx.Model(&store.GeneRecord{}).
			Where("strategy_id = ? AND role = ?", hkipo.StrategyID, store.GeneRoleChampion).
			Updates(map[string]any{
				"role":         store.GeneRoleRetired,
				"activated_at": nil,
			}).Error; err != nil {
			return err
		}
		record = store.GeneRecord{
			StrategyID:   hkipo.StrategyID,
			Role:         store.GeneRoleChampion,
			ParamPack:    paramPack,
			ScoreTotal:   result.Report.TestDirectionRate - result.Report.TestRMSE,
			MaxDrawdown:  0,
			WindowScores: reportBytes,
			ActivatedAt:  &now,
		}
		return tx.Create(&record).Error
	})
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("persist calibrated champion: %v", err)})
		return
	}

	c.JSON(http.StatusOK, hkipoCalibrationResponse{
		ChampionID: record.ID,
		ParamPack:  result.Params,
		Report:     result.Report,
	})
}

func (h *HKIPOResearchHandler) Calibration(c *gin.Context) {
	record, report, params, ok := h.loadChampionCalibration(c)
	if !ok {
		c.JSON(http.StatusNotFound, gin.H{"error": "calibrated hk ipo champion not found"})
		return
	}
	c.JSON(http.StatusOK, hkipoCalibrationResponse{
		ChampionID: record.ID,
		ParamPack:  hkipo.CalibrationParamPack{Config: params.Config},
		Report:     report,
	})
}

func (h *HKIPOResearchHandler) Summary(c *gin.Context) {
	rows, err := h.loadResultRows(c, 5000)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	summary := hkipoDatasetSummary{Count: len(rows)}
	if len(rows) == 0 {
		c.JSON(http.StatusOK, summary)
		return
	}

	summary.FromDecisionMS = rows[0].DecisionMS
	summary.ToDecisionMS = rows[len(rows)-1].DecisionMS
	var day1Sum, week1Sum float64
	var day1Wins, day1Breaks int
	for _, row := range rows {
		if row.PublicSubscriptionMultiple > 0 {
			summary.PublicSubscriptionMultipleCount++
		}
		if row.OneLotSuccessRate > 0 {
			summary.OneLotSuccessRateCount++
		}
		if row.RecentIPOAvgReturn != 0 || row.RecentIPOWinRate != 0 || row.RecentIPOBreakRate != 0 {
			summary.RecentIPOFeatureCount++
		}
		if row.RecentIPOMomentum != 0 {
			summary.RecentIPOMomentumCount++
		}
		if row.RecentIPOReturnVolatility != 0 {
			summary.RecentIPOVolatilityCount++
		}
		if row.RecentIPOCount30D != 0 {
			summary.RecentIPOCount30DCount++
		}
		if row.OfferToMarketCapPct != 0 {
			summary.OfferToMarketCapCount++
		}
		summary.Day1LabelCount++
		summary.Week1LabelCount++
		day1Sum += row.ActualExitReturnPct
		week1Sum += row.ActualWeek1ReturnPct
		if row.ActualExitReturnPct > 0 {
			day1Wins++
		}
		if row.ActualExitReturnPct < 0 {
			day1Breaks++
		}
	}
	if summary.Day1LabelCount > 0 {
		denominator := float64(summary.Day1LabelCount)
		summary.AverageDay1ReturnPct = day1Sum / denominator
		summary.AverageWeek1ReturnPct = week1Sum / denominator
		summary.Day1WinRate = float64(day1Wins) / denominator
		summary.Day1BreakRate = float64(day1Breaks) / denominator
	}
	c.JSON(http.StatusOK, summary)
}

func (h *HKIPOResearchHandler) Predictions(c *gin.Context) {
	rows, err := h.loadResultRows(c, 500)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	items := make([]hkipoPredictionView, 0, len(rows))
	params, err := h.resolveModelParams(c, c.Query("model_id"))
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	if leverage, err := optionalFloat64Query(c, "financing_leverage"); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	} else if leverage > 0 {
		params.Config.FinancingLeverage = leverage
		params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	}

	rowsByKey := make(map[string]store.HKIPOEvent, len(rows))
	for _, row := range rows {
		rowsByKey[hkipoEventKey(row.DecisionMS, row.StockCode)] = row
	}
	for _, batch := range rowsToBatches(rows) {
		candidates := make([]hkipo.CandidateSnapshot, 0, len(batch.Events))
		candidatesByCode := make(map[string]hkipo.CandidateSnapshot, len(batch.Events))
		for _, event := range batch.Events {
			candidates = append(candidates, event.Candidate)
			candidatesByCode[event.Candidate.StockCode] = event.Candidate
		}
		output := hkipo.Step(hkipo.Input{
			NowMS:            batch.DecisionMS,
			AvailableCashHKD: 1_000_000,
			Candidates:       candidates,
		}, params)
		for _, intent := range output.Subscriptions {
			row, ok := rowsByKey[hkipoEventKey(batch.DecisionMS, intent.StockCode)]
			if !ok {
				continue
			}
			candidate := rowToCandidate(row)
			if enriched, ok := candidatesByCode[row.StockCode]; ok {
				candidate = enriched
			}
			items = append(items, hkipoPredictionView{
				DecisionMS:                        row.DecisionMS,
				ListingMS:                         row.ListingMS,
				StockCode:                         row.StockCode,
				Name:                              row.Name,
				Industry:                          row.Industry,
				Sponsors:                          row.Sponsors,
				OfferPriceHKD:                     row.OfferPriceHKD,
				BoardLotSize:                      row.BoardLotSize,
				DaysLocked:                        row.DaysLocked,
				OfferSizeHKD:                      row.OfferSizeHKD,
				MarketCapHKD:                      row.MarketCapHKD,
				OfferToMarketCapPct:               row.OfferToMarketCapPct,
				PublicOfferPct:                    row.PublicOfferPct,
				CornerstonePct:                    row.CornerstonePct,
				RevenueGrowth:                     row.RevenueGrowth,
				GrossMargin:                       row.GrossMargin,
				NetMargin:                         row.NetMargin,
				SponsorScore:                      row.SponsorScore,
				UnderwriterScore:                  row.UnderwriterScore,
				SponsorHistoryAvgDay1Return:       candidate.SponsorHistoryAvgDay1Return,
				SponsorHistoryAlpha:               candidate.SponsorHistoryAlpha,
				SponsorHistoryWinRate:             candidate.SponsorHistoryWinRate,
				SponsorHistoryBreakRate:           candidate.SponsorHistoryBreakRate,
				SponsorHistorySampleCount:         candidate.SponsorHistorySampleCount,
				SponsorHistoryDecayedCount:        candidate.SponsorHistoryDecayedCount,
				SponsorHistoryRecentCount:         candidate.SponsorHistoryRecentCount,
				SponsorHistoryConfidence:          candidate.SponsorHistoryConfidence,
				SponsorSyndicateTopScore:          candidate.SponsorSyndicateTopScore,
				SponsorSyndicateAvgScore:          candidate.SponsorSyndicateAvgScore,
				SponsorSyndicateCount:             candidate.SponsorSyndicateCount,
				MarginSubscriptionMultiple:        row.MarginSubscriptionMultiple,
				PublicSubscriptionMultiple:        row.PublicSubscriptionMultiple,
				InternationalSubscriptionMultiple: row.InternationalSubscriptionMultiple,
				OneLotSuccessRate:                 row.OneLotSuccessRate,
				RecentIPOAvgReturn:                row.RecentIPOAvgReturn,
				RecentIPOWinRate:                  row.RecentIPOWinRate,
				RecentIPOBreakRate:                row.RecentIPOBreakRate,
				RecentIPOMomentum:                 row.RecentIPOMomentum,
				RecentIPOReturnVolatility:         row.RecentIPOReturnVolatility,
				RecentIPOCount30D:                 row.RecentIPOCount30D,
				GreyMarketReturn:                  row.GreyMarketReturn,
				FinancingAPR:                      row.FinancingAPR,
				FeePct:                            row.FeePct,
				ApplicationAmountHKD:              intent.ApplicationAmountHKD,
				CashRequiredHKD:                   intent.CashRequiredHKD,
				ExecutionMode:                     intent.ExecutionMode,
				ApplicationLots:                   metadataInt(intent.Metadata, "application_lots"),
				HasLotTiers:                       metadataBool(intent.Metadata, "has_lot_tiers"),
				ApplicationTierCount:              len(candidate.ApplicationLotTiers),
				AllocationRate:                    intent.AllocationRate,
				ExpectedCashROI:                   intent.ExpectedCashROI,
				ExpectedNetHKD:                    intent.ExpectedNetHKD,
				ExpectedDay1ReturnPct:             intent.ExpectedReturnPct,
				PredictedReturnP05:                intent.PredictedReturnP05,
				PredictedReturnP50:                intent.PredictedReturnP50,
				PredictedReturnP95:                intent.PredictedReturnP95,
				ExpectedNetProfitP05:              intent.ExpectedNetProfitP05,
				ExpectedNetProfitP50:              intent.ExpectedNetProfitP50,
				ExpectedNetProfitP95:              intent.ExpectedNetProfitP95,
				ExpectedWeek1ReturnPct:            intent.ExpectedReturnPct * 0.75,
				LossProbability:                   intent.LossProbability,
				Score:                             intent.Score,
				Action:                            intent.Action,
				ActualAllocationRate:              row.ActualAllocationRate,
				ActualDay1ReturnPct:               row.ActualExitReturnPct,
				ActualWeek1ReturnPct:              row.ActualWeek1ReturnPct,
				ActualCostPct:                     row.ActualCostPct,
			})
		}
	}
	c.JSON(http.StatusOK, gin.H{
		"predictions": items,
		"note":        "expected_week1_return_pct uses a baseline decay from the day-1 expected return until a calibrated week-1 model is introduced",
	})
}

func (h *HKIPOResearchHandler) loadRows(c *gin.Context, defaultLimit int) ([]store.HKIPOEvent, error) {
	fromMS, err := optionalInt64Query(c, "from_ms")
	if err != nil {
		return nil, err
	}
	toMS, err := optionalInt64Query(c, "to_ms")
	if err != nil {
		return nil, err
	}
	limit := intQuery(c, "limit", defaultLimit, 1, 1000)
	return h.loadRowsWithRange(c, fromMS, toMS, limit)
}

func (h *HKIPOResearchHandler) loadRowsWithRange(c *gin.Context, fromMS, toMS int64, limit int) ([]store.HKIPOEvent, error) {
	query := h.db.WithContext(c.Request.Context()).Model(&store.HKIPOEvent{})
	if fromMS > 0 {
		query = query.Where("decision_ms >= ?", fromMS)
	}
	if toMS > 0 {
		query = query.Where("decision_ms <= ?", toMS)
	}
	if stockCode := strings.TrimSpace(c.Query("stock_code")); stockCode != "" {
		query = query.Where("stock_code = ?", stockCode)
	}

	var rows []store.HKIPOEvent
	if err := query.Order("decision_ms ASC, stock_code ASC").Limit(limit).Find(&rows).Error; err != nil {
		return nil, fmt.Errorf("load hk ipo events: %w", err)
	}
	return rows, nil
}

func (h *HKIPOResearchHandler) loadResultRows(c *gin.Context, defaultLimit int) ([]store.HKIPOEvent, error) {
	fromMS, err := optionalInt64Query(c, "from_ms")
	if err != nil {
		return nil, err
	}
	toMS, err := optionalInt64Query(c, "to_ms")
	if err != nil {
		return nil, err
	}
	limit := intQuery(c, "limit", defaultLimit, 1, 1000)
	return h.loadResultRowsWithRange(c, fromMS, toMS, limit)
}

func (h *HKIPOResearchHandler) loadResultRowsWithRange(c *gin.Context, fromMS, toMS int64, limit int) ([]store.HKIPOEvent, error) {
	query := h.db.WithContext(c.Request.Context()).
		Model(&store.HKIPOEvent{}).
		Where("listing_ms > 0").
		Where("(actual_exit_return_pct <> 0 OR actual_week1_return_pct <> 0 OR actual_allocation_rate <> 0 OR actual_cost_pct <> 0)")
	if fromMS > 0 {
		query = query.Where("decision_ms >= ?", fromMS)
	}
	if toMS > 0 {
		query = query.Where("decision_ms <= ?", toMS)
	}
	if stockCode := strings.TrimSpace(c.Query("stock_code")); stockCode != "" {
		query = query.Where("stock_code = ?", stockCode)
	}

	var rows []store.HKIPOEvent
	if err := query.Order("decision_ms ASC, stock_code ASC").Limit(limit).Find(&rows).Error; err != nil {
		return nil, fmt.Errorf("load hk ipo result events: %w", err)
	}
	return rows, nil
}

func (h *HKIPOResearchHandler) loadPendingRows(c *gin.Context, asOfDateMS int64, limit int) ([]store.HKIPOEvent, error) {
	var rows []store.HKIPOEvent
	if err := h.db.WithContext(c.Request.Context()).
		Model(&store.HKIPOEvent{}).
		Where("(listing_ms >= ? AND actual_exit_return_pct = 0) OR (listing_ms = 0 AND actual_exit_return_pct = 0)", asOfDateMS).
		Order("listing_ms ASC, decision_ms ASC, stock_code ASC").
		Limit(limit).
		Find(&rows).Error; err != nil {
		return nil, fmt.Errorf("load pending hk ipo events: %w", err)
	}
	return rows, nil
}

func (h *HKIPOResearchHandler) loadAllocationCalibrationSamples(c *gin.Context, asOfDateMS int64) ([]hkipo.AllocationCalibrationSample, hkipo.AllocationCalibrationCoverage, error) {
	samples := []hkipo.AllocationCalibrationSample{}
	_, ladderReport, err := loadAllocationLadderResultsFromFile(allocationLadderResultsPath())
	if err != nil {
		ladderReport.SkippedRows++
	}
	coverage := hkipo.BuildAllocationCalibrationCoverage(ladderReport.TotalRows, ladderReport.SkippedRows, samples)
	return samples, coverage, nil
}

func (h *HKIPOResearchHandler) loadSponsorPerformanceSamples(c *gin.Context, asOfDateMS int64) ([]hkipo.CalibrationSample, error) {
	var rows []store.HKIPOEvent
	if err := h.db.WithContext(c.Request.Context()).
		Model(&store.HKIPOEvent{}).
		Where("listing_ms > 0 AND listing_ms < ?", asOfDateMS).
		Where("actual_exit_return_pct <> 0").
		Where("sponsors <> ''").
		Order("decision_ms ASC, stock_code ASC").
		Limit(5000).
		Find(&rows).Error; err != nil {
		return nil, fmt.Errorf("load hk ipo sponsor performance rows: %w", err)
	}
	return rowsToCalibrationSamples(rows), nil
}

func allocationLadderResultsPath() string {
	if path := strings.TrimSpace(os.Getenv("HKIPO_ALLOCATION_LADDER_RESULTS_PATH")); path != "" {
		return path
	}
	return "data/hkipo/allocation_ladder_results.tsv"
}

func loadAllocationLadderResultsFromFile(path string) ([]hkipo.AllocationLadderResult, hkipo.AllocationLadderLoadReport, error) {
	file, err := os.Open(path)
	if errors.Is(err, os.ErrNotExist) {
		return nil, hkipo.AllocationLadderLoadReport{}, nil
	}
	if err != nil {
		return nil, hkipo.AllocationLadderLoadReport{}, fmt.Errorf("open allocation ladder results: %w", err)
	}
	defer file.Close()
	results, report, err := hkipo.ParseAllocationLadderResultsTSV(file)
	if err != nil {
		return results, report, fmt.Errorf("parse allocation ladder results: %w", err)
	}
	return results, report, nil
}

func (h *HKIPOResearchHandler) buildLiveComparisonBatches(rows []store.HKIPOEvent, genes []store.GeneRecord, startingCashHKD, financingLeverage float64, calibrationSamples []hkipo.AllocationCalibrationSample, sponsorSamples []hkipo.CalibrationSample, publicMultipleOverrides map[string]float64) []hkipoLiveComparisonBatchView {
	displayParams := liveComparisonBaselineParams(genes)
	rowsByDecision := make(map[int64][]store.HKIPOEvent)
	decisionOrder := make([]int64, 0)
	for _, row := range rows {
		if _, ok := rowsByDecision[row.DecisionMS]; !ok {
			decisionOrder = append(decisionOrder, row.DecisionMS)
		}
		rowsByDecision[row.DecisionMS] = append(rowsByDecision[row.DecisionMS], row)
	}

	batches := make([]hkipoLiveComparisonBatchView, 0, len(decisionOrder))
	for _, decisionMS := range decisionOrder {
		batchRows := rowsByDecision[decisionMS]
		candidates := make([]hkipo.CandidateSnapshot, 0, len(batchRows))
		candidateViews := make([]hkipoLiveCandidateView, 0, len(batchRows))
		var listingFromMS int64
		var listingToMS int64
		for _, row := range batchRows {
			candidate := decisionTimeCandidate(row)
			if value, ok := publicMultipleOverrides[normalizeStockCode(candidate.StockCode)]; ok && value > 0 {
				candidate.PublicSubscriptionMultiple = value
			}
			candidate.AllocationCalibrationSamples = calibrationSamples
			candidates = append(candidates, candidate)
			if row.ListingMS > 0 && (listingFromMS == 0 || row.ListingMS < listingFromMS) {
				listingFromMS = row.ListingMS
			}
			if row.ListingMS > listingToMS {
				listingToMS = row.ListingMS
			}
		}
		candidates = hkipo.EnrichCandidatesWithSponsorHistory(candidates, sponsorSamples)
		candidates = hkipo.EnrichBatchCandidateFeatures(candidates)
		for i, row := range batchRows {
			candidateViews = append(candidateViews, rowToLiveCandidateView(row, candidates[i], displayParams))
		}
		batches = append(batches, hkipoLiveComparisonBatchView{
			ID:            fmt.Sprintf("%d", decisionMS),
			DecisionMS:    decisionMS,
			ListingFromMS: listingFromMS,
			ListingToMS:   listingToMS,
			Candidates:    candidateViews,
			Plans:         h.buildLiveComparisonPlans(candidates, genes, startingCashHKD, financingLeverage),
		})
	}
	return batches
}

func (h *HKIPOResearchHandler) buildLiveComparisonPlans(candidates []hkipo.CandidateSnapshot, genes []store.GeneRecord, startingCashHKD, financingLeverage float64) []hkipoLiveComparisonPlanView {
	if len(candidates) == 0 {
		return nil
	}
	baselineParams := liveComparisonBaselineParams(genes)
	baselineParams.Config.FinancingLeverage = financingLeverage
	baselineParams.Config.ApplicationPolicy = hkipo.ApplicationPolicyAll
	baselineParams.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	baselineParams.Config.MaxLossProbability = 1
	baselineParams.Config.MinExpectedNetPct = -1
	plans := []hkipoLiveComparisonPlanView{
		h.buildLiveComparisonPlan("baseline_equal", "Baseline 平分全申购", "baseline", "", candidates, startingCashHKD, baselineParams),
	}
	for _, candidate := range candidates {
		plans = append(plans, h.buildLiveComparisonPlan(
			"baseline_all_in_"+candidate.StockCode,
			fmt.Sprintf("Baseline all-in %s", candidate.StockCode),
			"baseline",
			"",
			[]hkipo.CandidateSnapshot{candidate},
			startingCashHKD,
			baselineParams,
		))
	}
	for _, gene := range genes {
		params, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			continue
		}
		params.Config.FinancingLeverage = financingLeverage
		params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
		modelID := fmt.Sprintf("gene:%d", gene.ID)
		plans = append(plans, h.buildLiveComparisonPlan(modelID, modelName(gene), "model", modelID, candidates, startingCashHKD, params))
	}
	return plans
}

func liveComparisonBaselineParams(genes []store.GeneRecord) hkipo.Params {
	for _, gene := range genes {
		if gene.Role != store.GeneRoleChampion {
			continue
		}
		params, err := hkipo.DecodeParams(gene.ParamPack)
		if err == nil {
			return params
		}
	}
	for _, gene := range genes {
		params, err := hkipo.DecodeParams(gene.ParamPack)
		if err == nil {
			return params
		}
	}
	return hkipo.DefaultParams()
}

func (h *HKIPOResearchHandler) buildLiveComparisonPlan(id, name, kind, modelID string, candidates []hkipo.CandidateSnapshot, startingCashHKD float64, params hkipo.Params) hkipoLiveComparisonPlanView {
	output := hkipo.Step(hkipo.Input{
		NowMS:            time.Now().UTC().UnixMilli(),
		AvailableCashHKD: startingCashHKD,
		Candidates:       candidates,
	}, params)

	nameByCode := make(map[string]string, len(candidates))
	for _, candidate := range candidates {
		nameByCode[candidate.StockCode] = candidate.Name
	}

	legs := make([]hkipoLivePlanLegView, 0, len(output.Subscriptions))
	for _, intent := range output.Subscriptions {
		legs = append(legs, hkipoLivePlanLegView{
			StockCode:                         intent.StockCode,
			Name:                              nameByCode[intent.StockCode],
			Action:                            intent.Action,
			Reason:                            intent.Reason,
			ExecutionMode:                     intent.ExecutionMode,
			ApplicationAmountHKD:              intent.ApplicationAmountHKD,
			CashRequiredHKD:                   intent.CashRequiredHKD,
			ApplicationLots:                   metadataInt(intent.Metadata, "application_lots"),
			ExpectedAllocationHKD:             intent.ExpectedAllocationHKD,
			ExpectedAllocatedLots:             intent.ExpectedAllocatedLots,
			ExpectedGrossHKD:                  intent.ExpectedGrossHKD,
			FinancingCostHKD:                  intent.FinancingCostHKD,
			AllocationCostHKD:                 intent.AllocationCostHKD,
			FixedFeeHKD:                       intent.FixedFeeHKD,
			TailRiskCostHKD:                   intent.TailRiskCostHKD,
			AllocationRate:                    intent.AllocationRate,
			OneLotSuccessRate:                 intent.OneLotSuccessRate,
			GuaranteedOneLotLots:              intent.GuaranteedOneLotLots,
			GuaranteedOneLotAmountHKD:         intent.GuaranteedOneLotAmountHKD,
			GuaranteedOneLotSource:            intent.GuaranteedOneLotSource,
			GuaranteedOneLotReason:            intent.GuaranteedOneLotReason,
			LotsToGuaranteedOneLot:            intent.LotsToGuaranteedOneLot,
			BaseAllocationRate:                intent.BaseAllocationRate,
			OneLotAnchoredRate:                intent.OneLotAnchoredRate,
			FinalAllocationRate:               intent.FinalAllocationRate,
			AllocationSource:                  intent.AllocationSource,
			AllocationConfidence:              intent.AllocationConfidence,
			AllocationReason:                  intent.AllocationReason,
			CalibratedAllocationRate:          intent.CalibratedAllocationRate,
			CalibrationBucket:                 intent.CalibrationBucket,
			CalibrationSampleCount:            intent.CalibrationSampleCount,
			CalibrationShrinkageWeight:        intent.CalibrationShrinkageWeight,
			EmpiricalAllocationRate:           intent.EmpiricalAllocationRate,
			RuleAllocationRate:                intent.RuleAllocationRate,
			AllocationGroup:                   intent.AllocationGroup,
			AllocationRegime:                  intent.AllocationRegime,
			PublicFinalPct:                    intent.PublicFinalPct,
			EffectiveBHeadLots:                intent.EffectiveBHeadLots,
			EffectiveBHeadAmountHKD:           intent.EffectiveBHeadAmountHKD,
			BPositionRatio:                    intent.BPositionRatio,
			BLogPosition:                      intent.BLogPosition,
			BRankPct:                          intent.BRankPct,
			BAmountLog:                        intent.BAmountLog,
			PublicFinalPctSource:              intent.PublicFinalPctSource,
			DemandBucket:                      intent.DemandBucket,
			DemandBucketSource:                intent.DemandBucketSource,
			DemandBucketP25:                   intent.DemandBucketP25,
			DemandBucketP60:                   intent.DemandBucketP60,
			DemandBucketP85:                   intent.DemandBucketP85,
			BucketSelectedModel:               intent.BucketSelectedModel,
			BucketSelectorReason:              intent.BucketSelectorReason,
			BucketSelectorSampleCount:         intent.BucketSelectorSampleCount,
			BucketSelectorTrainProfitErrorHKD: intent.BucketSelectorTrainProfitErrorHKD,
			BucketSelectorTrainClippedMAPE:    intent.BucketSelectorTrainClippedMAPE,
			BucketSelectorTrainMAE:            intent.BucketSelectorTrainMAE,
			TopHeadLotsCap:                    intent.TopHeadLotsCap,
			TopHeadAmountHKD:                  intent.TopHeadAmountHKD,
			AllocationLadderStructure:         intent.AllocationLadderStructure,
			ExpectedDay1ReturnPct:             intent.ExpectedReturnPct,
			PredictedReturnP05:                intent.PredictedReturnP05,
			PredictedReturnP50:                intent.PredictedReturnP50,
			PredictedReturnP95:                intent.PredictedReturnP95,
			LossProbability:                   intent.LossProbability,
			ExpectedNetHKD:                    intent.ExpectedNetHKD,
			ExpectedNetProfitP05:              intent.ExpectedNetProfitP05,
			ExpectedNetProfitP50:              intent.ExpectedNetProfitP50,
			ExpectedNetProfitP95:              intent.ExpectedNetProfitP95,
			ExpectedCashROI:                   intent.ExpectedCashROI,
			Score:                             intent.Score,
			LadderEvaluations:                 liveLadderEvaluationViews(intent.LadderEvaluations),
		})
	}

	return hkipoLiveComparisonPlanView{
		ID:      id,
		Name:    name,
		Kind:    kind,
		ModelID: modelID,
		Summary: summarizeLivePlan(legs),
		Legs:    legs,
	}
}

func summarizeLivePlan(legs []hkipoLivePlanLegView) hkipoLivePlanSummaryView {
	var summary hkipoLivePlanSummaryView
	var applicationWeight float64
	var weightedDay1Return float64
	var weightedLossProbability float64
	for _, leg := range legs {
		if leg.ApplicationAmountHKD > 0 {
			applicationWeight += leg.ApplicationAmountHKD
			weightedDay1Return += leg.ExpectedDay1ReturnPct * leg.ApplicationAmountHKD
			weightedLossProbability += leg.LossProbability * leg.ApplicationAmountHKD
		}
		if leg.Action != hkipo.ActionSubscribe {
			summary.SkipCount++
			continue
		}
		summary.SubscribeCount++
		summary.TotalApplicationHKD += leg.ApplicationAmountHKD
		summary.TotalCashRequiredHKD += leg.CashRequiredHKD
		summary.ExpectedNetHKD += leg.ExpectedNetHKD
	}
	if summary.TotalCashRequiredHKD > 0 {
		summary.ExpectedCashROI = summary.ExpectedNetHKD / summary.TotalCashRequiredHKD
	}
	if applicationWeight > 0 {
		summary.AverageDay1ReturnPct = weightedDay1Return / applicationWeight
		summary.AverageLossProbability = weightedLossProbability / applicationWeight
	}
	return summary
}

func liveLadderEvaluationViews(evaluations []hkipo.LadderEvaluation) []hkipoLiveLadderEvaluationView {
	if len(evaluations) == 0 {
		return nil
	}
	out := make([]hkipoLiveLadderEvaluationView, 0, len(evaluations))
	for _, evaluation := range evaluations {
		out = append(out, hkipoLiveLadderEvaluationView{
			Lots:                              evaluation.Lots,
			ApplicationAmountHKD:              evaluation.ApplicationAmountHKD,
			CashRequiredHKD:                   evaluation.CashRequiredHKD,
			ExpectedAllocationRate:            evaluation.ExpectedAllocationRate,
			ExpectedAllocatedAmountHKD:        evaluation.ExpectedAllocatedAmountHKD,
			ExpectedAllocatedLots:             evaluation.ExpectedAllocatedLots,
			OneLotSuccessRate:                 evaluation.OneLotSuccessRate,
			GuaranteedOneLotLots:              evaluation.GuaranteedOneLotLots,
			GuaranteedOneLotAmountHKD:         evaluation.GuaranteedOneLotAmountHKD,
			GuaranteedOneLotSource:            evaluation.GuaranteedOneLotSource,
			GuaranteedOneLotReason:            evaluation.GuaranteedOneLotReason,
			LotsToGuaranteedOneLot:            evaluation.LotsToGuaranteedOneLot,
			PredictedFirstDayReturn:           evaluation.PredictedFirstDayReturn,
			PredictedReturnP05:                evaluation.PredictedReturnP05,
			PredictedReturnP50:                evaluation.PredictedReturnP50,
			PredictedReturnP95:                evaluation.PredictedReturnP95,
			LossProbability:                   evaluation.LossProbability,
			GrossProfitHKD:                    evaluation.GrossProfitHKD,
			FixedFeeHKD:                       evaluation.FixedFeeHKD,
			TradingFeeHKD:                     evaluation.TradingFeeHKD,
			TailRiskCostHKD:                   evaluation.TailRiskCostHKD,
			FinancingCostHKD:                  evaluation.FinancingCostHKD,
			ExpectedNetProfitHKD:              evaluation.ExpectedNetProfitHKD,
			ExpectedNetProfitP05:              evaluation.ExpectedNetProfitP05,
			ExpectedNetProfitP50:              evaluation.ExpectedNetProfitP50,
			ExpectedNetProfitP95:              evaluation.ExpectedNetProfitP95,
			MarginalNetProfitHKD:              evaluation.MarginalNetProfitHKD,
			SelectedByOptimizer:               evaluation.SelectedByOptimizer,
			SkipReason:                        evaluation.SkipReason,
			AllocationSource:                  evaluation.AllocationSource,
			AllocationReason:                  evaluation.AllocationReason,
			AllocationConfidence:              evaluation.AllocationConfidence,
			CalibratedAllocationRate:          evaluation.CalibratedAllocationRate,
			CalibrationBucket:                 evaluation.CalibrationBucket,
			CalibrationSampleCount:            evaluation.CalibrationSampleCount,
			CalibrationShrinkageWeight:        evaluation.CalibrationShrinkageWeight,
			EmpiricalAllocationRate:           evaluation.EmpiricalAllocationRate,
			RuleAllocationRate:                evaluation.RuleAllocationRate,
			AllocationGroup:                   evaluation.AllocationGroup,
			AllocationRegime:                  evaluation.AllocationRegime,
			PublicFinalPct:                    evaluation.PublicFinalPct,
			EffectiveBHeadLots:                evaluation.EffectiveBHeadLots,
			EffectiveBHeadAmountHKD:           evaluation.EffectiveBHeadAmountHKD,
			BPositionRatio:                    evaluation.BPositionRatio,
			BLogPosition:                      evaluation.BLogPosition,
			BRankPct:                          evaluation.BRankPct,
			BAmountLog:                        evaluation.BAmountLog,
			PublicFinalPctSource:              evaluation.PublicFinalPctSource,
			DemandBucket:                      evaluation.DemandBucket,
			DemandBucketSource:                evaluation.DemandBucketSource,
			DemandBucketP25:                   evaluation.DemandBucketP25,
			DemandBucketP60:                   evaluation.DemandBucketP60,
			DemandBucketP85:                   evaluation.DemandBucketP85,
			BucketSelectedModel:               evaluation.BucketSelectedModel,
			BucketSelectorReason:              evaluation.BucketSelectorReason,
			BucketSelectorSampleCount:         evaluation.BucketSelectorSampleCount,
			BucketSelectorTrainProfitErrorHKD: evaluation.BucketSelectorTrainProfitErrorHKD,
			BucketSelectorTrainClippedMAPE:    evaluation.BucketSelectorTrainClippedMAPE,
			BucketSelectorTrainMAE:            evaluation.BucketSelectorTrainMAE,
			TopHeadLotsCap:                    evaluation.TopHeadLotsCap,
			TopHeadAmountHKD:                  evaluation.TopHeadAmountHKD,
			AllocationLadderStructure:         evaluation.AllocationLadderStructure,
		})
	}
	return out
}

func payloadToHKIPOEvent(payload hkipoEventPayload) (store.HKIPOEvent, error) {
	candidate := payload.Candidate
	stockCode := strings.TrimSpace(candidate.StockCode)
	if stockCode == "" {
		return store.HKIPOEvent{}, fmt.Errorf("candidate.stock_code is required")
	}
	if payload.DecisionMS <= 0 {
		return store.HKIPOEvent{}, fmt.Errorf("decision_ms must be greater than 0")
	}
	if candidate.OfferPriceHKD <= 0 {
		return store.HKIPOEvent{}, fmt.Errorf("candidate.offer_price_hkd must be greater than 0")
	}
	if candidate.BoardLotSize <= 0 {
		return store.HKIPOEvent{}, fmt.Errorf("candidate.board_lot_size must be greater than 0")
	}
	if candidate.Stage == "" {
		candidate.Stage = hkipo.StagePreSubscription
	}
	if candidate.Sponsors == "" {
		candidate.Sponsors = payload.Sponsors
	}
	applicationLotTiersJSON, err := encodeApplicationLotTiers(candidate.ApplicationLotTiers, candidate.ApplicationLotTiersSource)
	if err != nil {
		return store.HKIPOEvent{}, err
	}

	return store.HKIPOEvent{
		StockCode: stockCode,
		Name:      strings.TrimSpace(candidate.Name),
		Industry:  strings.TrimSpace(candidate.Industry),
		Stage:     candidate.Stage,

		DecisionMS: payload.DecisionMS,
		ListingMS:  payload.ListingMS,
		DataAsOfMS: payload.DataAsOfMS,
		Source:     strings.TrimSpace(payload.Source),
		Sponsors:   strings.TrimSpace(candidate.Sponsors),

		OfferPriceHKD:             candidate.OfferPriceHKD,
		BoardLotSize:              candidate.BoardLotSize,
		DaysLocked:                candidate.DaysLocked,
		ApplicationLotTiersJSON:   applicationLotTiersJSON,
		ApplicationLotTiersSource: strings.TrimSpace(candidate.ApplicationLotTiersSource),

		OfferSizeHKD:        candidate.OfferSizeHKD,
		MarketCapHKD:        candidate.MarketCapHKD,
		OfferToMarketCapPct: candidate.OfferToMarketCapPct,
		PublicOfferPct:      candidate.PublicOfferPct,
		CornerstonePct:      candidate.CornerstonePct,
		OldSharePct:         candidate.OldSharePct,

		PriceToSales:            candidate.PriceToSales,
		PriceToEarnings:         candidate.PriceToEarnings,
		RevenueGrowth:           candidate.RevenueGrowth,
		GrossMargin:             candidate.GrossMargin,
		NetMargin:               candidate.NetMargin,
		OperatingCashFlowMargin: candidate.OperatingCashFlowMargin,

		SponsorScore:     candidate.SponsorScore,
		UnderwriterScore: candidate.UnderwriterScore,

		HSI20DLogReturn:     candidate.HSI20DLogReturn,
		HSTECH20DLogReturn:  candidate.HSTECH20DLogReturn,
		Sector20DLogReturn:  candidate.Sector20DLogReturn,
		MarketVolatility21D: candidate.MarketVolatility21D,

		RecentIPOAvgReturn:        candidate.RecentIPOAvgReturn,
		RecentIPOWinRate:          candidate.RecentIPOWinRate,
		RecentIPOBreakRate:        candidate.RecentIPOBreakRate,
		RecentIPOMomentum:         candidate.RecentIPOMomentum,
		RecentIPOReturnVolatility: candidate.RecentIPOReturnVolatility,
		RecentIPOCount30D:         candidate.RecentIPOCount30D,

		MarginSubscriptionMultiple:        candidate.MarginSubscriptionMultiple,
		PublicSubscriptionMultiple:        candidate.PublicSubscriptionMultiple,
		InternationalSubscriptionMultiple: candidate.InternationalSubscriptionMultiple,
		OneLotSuccessRate:                 candidate.OneLotSuccessRate,
		GreyMarketReturn:                  candidate.GreyMarketReturn,

		FinancingAPR: candidate.FinancingAPR,
		FeePct:       candidate.FeePct,
		FXCostPct:    candidate.FXCostPct,

		ActualAllocationRate: payload.ActualAllocationRate,
		ActualExitReturnPct:  payload.ActualExitReturnPct,
		ActualWeek1ReturnPct: payload.ActualWeek1ReturnPct,
		ActualCostPct:        payload.ActualCostPct,
	}, nil
}

func rowToPayload(row store.HKIPOEvent) hkipoEventPayload {
	return hkipoEventPayload{
		DecisionMS:           row.DecisionMS,
		ListingMS:            row.ListingMS,
		DataAsOfMS:           row.DataAsOfMS,
		Source:               row.Source,
		Sponsors:             row.Sponsors,
		Candidate:            rowToCandidate(row),
		ActualAllocationRate: row.ActualAllocationRate,
		ActualExitReturnPct:  row.ActualExitReturnPct,
		ActualWeek1ReturnPct: row.ActualWeek1ReturnPct,
		ActualCostPct:        row.ActualCostPct,
	}
}

func rowToLiveCandidateView(row store.HKIPOEvent, candidate hkipo.CandidateSnapshot, params hkipo.Params) hkipoLiveCandidateView {
	forecast := hkipo.ForecastCandidateFeatures(candidate, params)
	return hkipoLiveCandidateView{
		DecisionMS:                         row.DecisionMS,
		ListingMS:                          row.ListingMS,
		StockCode:                          row.StockCode,
		Name:                               row.Name,
		Industry:                           row.Industry,
		Sponsors:                           row.Sponsors,
		OfferPriceHKD:                      row.OfferPriceHKD,
		BoardLotSize:                       row.BoardLotSize,
		DaysLocked:                         row.DaysLocked,
		OfferSizeHKD:                       row.OfferSizeHKD,
		MarketCapHKD:                       row.MarketCapHKD,
		OfferToMarketCapPct:                row.OfferToMarketCapPct,
		PublicOfferPct:                     row.PublicOfferPct,
		CornerstonePct:                     row.CornerstonePct,
		RevenueGrowth:                      row.RevenueGrowth,
		GrossMargin:                        row.GrossMargin,
		NetMargin:                          row.NetMargin,
		SponsorScore:                       row.SponsorScore,
		UnderwriterScore:                   row.UnderwriterScore,
		SponsorHistoryAvgDay1Return:        candidate.SponsorHistoryAvgDay1Return,
		SponsorHistoryAlpha:                candidate.SponsorHistoryAlpha,
		SponsorHistoryWinRate:              candidate.SponsorHistoryWinRate,
		SponsorHistoryBreakRate:            candidate.SponsorHistoryBreakRate,
		SponsorHistorySampleCount:          candidate.SponsorHistorySampleCount,
		SponsorHistoryDecayedCount:         candidate.SponsorHistoryDecayedCount,
		SponsorHistoryRecentCount:          candidate.SponsorHistoryRecentCount,
		SponsorHistoryConfidence:           candidate.SponsorHistoryConfidence,
		SponsorSyndicateTopScore:           candidate.SponsorSyndicateTopScore,
		SponsorSyndicateAvgScore:           candidate.SponsorSyndicateAvgScore,
		SponsorSyndicateCount:              candidate.SponsorSyndicateCount,
		MarginSubscriptionMultiple:         candidate.MarginSubscriptionMultiple,
		PublicSubscriptionMultiple:         candidate.PublicSubscriptionMultiple,
		InternationalSubscriptionMultiple:  candidate.InternationalSubscriptionMultiple,
		OneLotSuccessRate:                  candidate.OneLotSuccessRate,
		ForecastMarginSubscriptionMultiple: forecast.MarginSubscriptionMultiple,
		ForecastPublicSubscriptionMultiple: forecast.PublicSubscriptionMultiple,
		ForecastInternationalSubscriptionMultiple: forecast.InternationalSubscriptionMultiple,
		ForecastOneLotSuccessRate:                 forecast.OneLotSuccessRate,
		RecentIPOAvgReturn:                        row.RecentIPOAvgReturn,
		RecentIPOWinRate:                          row.RecentIPOWinRate,
		RecentIPOBreakRate:                        row.RecentIPOBreakRate,
		RecentIPOMomentum:                         row.RecentIPOMomentum,
		RecentIPOReturnVolatility:                 row.RecentIPOReturnVolatility,
		RecentIPOCount30D:                         row.RecentIPOCount30D,
		GreyMarketReturn:                          row.GreyMarketReturn,
		FinancingAPR:                              row.FinancingAPR,
		FeePct:                                    row.FeePct,
		ApplicationTierCount:                      len(candidate.ApplicationLotTiers),
		ApplicationLotTiers:                       candidate.ApplicationLotTiers,
		ApplicationLotTiersSource:                 candidate.ApplicationLotTiersSource,
		SameBatchIPOCount:                         candidate.SameBatchIPOCount,
		SameBatchTotalOfferSizeHKD:                candidate.SameBatchTotalOfferSizeHKD,
		SameBatchOfferSizeShare:                   candidate.SameBatchOfferSizeShare,
		SameBatchPublicSubscriptionRankPct:        candidate.SameBatchPublicSubscriptionRankPct,
		SameBatchPublicSubscriptionRelative:       candidate.SameBatchPublicSubscriptionRelative,
		SameBatchHotIPOCount:                      candidate.SameBatchHotIPOCount,
		SameBatchPublicDemandHKD:                  candidate.SameBatchPublicDemandHKD,
		SameBatchTotalPublicDemandHKD:             candidate.SameBatchTotalPublicDemandHKD,
		InitialPublicOfferHKD:                     candidate.InitialPublicOfferHKD,
		EstimatedFinalPublicOfferPct:              candidate.EstimatedFinalPublicOfferPct,
		EstimatedFinalPublicOfferHKD:              candidate.EstimatedFinalPublicOfferHKD,
		TopHeadApplicationLots:                    candidate.TopHeadApplicationLots,
		TopHeadApplicationAmountHKD:               candidate.TopHeadApplicationAmountHKD,
		TopHeadToOfferSizePct:                     candidate.TopHeadToOfferSizePct,
	}
}

func rowToCandidate(row store.HKIPOEvent) hkipo.CandidateSnapshot {
	var listingDate time.Time
	if row.ListingMS > 0 {
		listingDate = time.UnixMilli(row.ListingMS).UTC()
	}
	allocationMechanism := ""
	if !listingDate.IsZero() && !listingDate.Before(time.Date(2025, 8, 4, 0, 0, 0, 0, time.UTC)) {
		allocationMechanism = "A"
	}
	return hkipo.CandidateSnapshot{
		StockCode: row.StockCode,
		Name:      row.Name,
		Industry:  row.Industry,
		Stage:     row.Stage,
		Sponsors:  row.Sponsors,

		OfferPriceHKD:             row.OfferPriceHKD,
		BoardLotSize:              row.BoardLotSize,
		DaysLocked:                row.DaysLocked,
		ApplicationLotTiers:       decodeApplicationLotTiers(row.ApplicationLotTiersJSON, row.ApplicationLotTiersSource),
		ApplicationLotTiersSource: row.ApplicationLotTiersSource,

		OfferSizeHKD:        row.OfferSizeHKD,
		MarketCapHKD:        row.MarketCapHKD,
		OfferToMarketCapPct: row.OfferToMarketCapPct,
		PublicOfferPct:      row.PublicOfferPct,
		CornerstonePct:      row.CornerstonePct,
		OldSharePct:         row.OldSharePct,

		PriceToSales:            row.PriceToSales,
		PriceToEarnings:         row.PriceToEarnings,
		RevenueGrowth:           row.RevenueGrowth,
		GrossMargin:             row.GrossMargin,
		NetMargin:               row.NetMargin,
		OperatingCashFlowMargin: row.OperatingCashFlowMargin,

		SponsorScore:     row.SponsorScore,
		UnderwriterScore: row.UnderwriterScore,

		HSI20DLogReturn:     row.HSI20DLogReturn,
		HSTECH20DLogReturn:  row.HSTECH20DLogReturn,
		Sector20DLogReturn:  row.Sector20DLogReturn,
		MarketVolatility21D: row.MarketVolatility21D,

		RecentIPOAvgReturn:        row.RecentIPOAvgReturn,
		RecentIPOWinRate:          row.RecentIPOWinRate,
		RecentIPOBreakRate:        row.RecentIPOBreakRate,
		RecentIPOMomentum:         row.RecentIPOMomentum,
		RecentIPOReturnVolatility: row.RecentIPOReturnVolatility,
		RecentIPOCount30D:         row.RecentIPOCount30D,

		MarginSubscriptionMultiple:        row.MarginSubscriptionMultiple,
		PublicSubscriptionMultiple:        row.PublicSubscriptionMultiple,
		InternationalSubscriptionMultiple: row.InternationalSubscriptionMultiple,
		OneLotSuccessRate:                 row.OneLotSuccessRate,
		GreyMarketReturn:                  row.GreyMarketReturn,

		FinancingAPR: row.FinancingAPR,
		FeePct:       row.FeePct,
		FXCostPct:    row.FXCostPct,

		AllocationCalibrationListingDate: listingDate,
		AllocationMechanism:              allocationMechanism,
	}
}

func rowsToBatches(rows []store.HKIPOEvent) []backtest.HKIPOBatch {
	return rowsToBatchesWithActualAllocationRates(rows, nil)
}

func rowsToBatchesWithActualAllocationRates(rows []store.HKIPOEvent, actualAllocationRatesByStockLots map[string]map[int]float64) []backtest.HKIPOBatch {
	batches := make([]backtest.HKIPOBatch, 0)
	batchByDecision := make(map[int64]int)
	enrichedByKey := make(map[string]hkipo.CandidateSnapshot, len(rows))
	for _, sample := range hkipo.EnrichCalibrationSamplesByDecision(rowsToCalibrationSamples(rows)) {
		enrichedByKey[hkipoEventKey(sample.DecisionMS, sample.Candidate.StockCode)] = sample.Candidate
	}
	for _, row := range rows {
		idx, ok := batchByDecision[row.DecisionMS]
		if !ok {
			idx = len(batches)
			batchByDecision[row.DecisionMS] = idx
			batches = append(batches, backtest.HKIPOBatch{DecisionMS: row.DecisionMS})
		}
		candidate := decisionTimeCandidate(row)
		if enriched, ok := enrichedByKey[hkipoEventKey(row.DecisionMS, row.StockCode)]; ok {
			candidate = enriched
			candidate = sanitizeDecisionTimeAllocationFields(candidate)
		}
		actualAllocationRatesByLots := actualAllocationRatesByStockLots[normalizeStockCode(row.StockCode)]
		if len(actualAllocationRatesByLots) > 0 {
			candidate.ApplicationLotTiers = officialApplicationLotTiersFromRates(actualAllocationRatesByLots)
			candidate.ApplicationLotTiersSource = hkipo.ApplicationLotTiersSourceHKEXProspectus
		}
		batches[idx].Events = append(batches[idx].Events, backtest.HKIPOEvent{
			Candidate:                   candidate,
			ActualAllocationRate:        row.ActualAllocationRate,
			ActualAllocationRatesByLots: actualAllocationRatesByLots,
			ActualExitReturnPct:         row.ActualExitReturnPct,
			ActualCostPct:               row.ActualCostPct,
		})
	}
	return batches
}

func decisionTimeCandidate(row store.HKIPOEvent) hkipo.CandidateSnapshot {
	return sanitizeDecisionTimeAllocationFields(rowToCandidate(row))
}

func sanitizeDecisionTimeAllocationFields(candidate hkipo.CandidateSnapshot) hkipo.CandidateSnapshot {
	candidate.OneLotSuccessRate = 0
	candidate.AllocationCalibrationSamples = nil
	return candidate
}

func buildActualAllocationRatesByStockLots(results []hkipo.AllocationLadderResult) map[string]map[int]float64 {
	out := make(map[string]map[int]float64)
	for _, result := range results {
		if result.ApplicationLots <= 0 || result.ActualAllocationRate <= 0 {
			continue
		}
		code := normalizeStockCode(result.StockCode)
		if code == "" {
			continue
		}
		if _, ok := out[code]; !ok {
			out[code] = make(map[int]float64)
		}
		out[code][result.ApplicationLots] = result.ActualAllocationRate
	}
	return out
}

func officialApplicationLotTiersFromRates(ratesByLots map[int]float64) []int {
	tiers := make([]int, 0, len(ratesByLots))
	for lots := range ratesByLots {
		if lots > 0 {
			tiers = append(tiers, lots)
		}
	}
	return hkipo.NormalizeApplicationLotTiersWithSource(tiers, hkipo.ApplicationLotTiersSourceHKEXProspectus)
}

func hkipoEventKey(decisionMS int64, stockCode string) string {
	return fmt.Sprintf("%d:%s", decisionMS, stockCode)
}

func encodeApplicationLotTiers(tiers []int, source string) (string, error) {
	tiers = hkipo.NormalizeApplicationLotTiersWithSource(tiers, source)
	if len(tiers) == 0 {
		return "", nil
	}
	encoded, err := json.Marshal(tiers)
	if err != nil {
		return "", fmt.Errorf("encode application lot tiers: %w", err)
	}
	return string(encoded), nil
}

func decodeApplicationLotTiers(raw string, source string) []int {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return nil
	}
	var tiers []int
	if err := json.Unmarshal([]byte(raw), &tiers); err != nil {
		return nil
	}
	return hkipo.NormalizeApplicationLotTiersWithSource(tiers, source)
}

func metadataInt(metadata map[string]any, key string) int {
	value, ok := metadata[key]
	if !ok {
		return 0
	}
	switch typed := value.(type) {
	case int:
		return typed
	case int64:
		return int(typed)
	case float64:
		return int(typed)
	default:
		return 0
	}
}

func metadataBool(metadata map[string]any, key string) bool {
	value, ok := metadata[key]
	if !ok {
		return false
	}
	typed, ok := value.(bool)
	return ok && typed
}

func rowsToCalibrationSamples(rows []store.HKIPOEvent) []hkipo.CalibrationSample {
	samples := make([]hkipo.CalibrationSample, 0, len(rows))
	for _, row := range rows {
		samples = append(samples, hkipo.CalibrationSample{
			DecisionMS:      row.DecisionMS,
			Candidate:       decisionTimeCandidate(row),
			Day1ReturnPct:   row.ActualExitReturnPct,
			Week1ReturnPct:  row.ActualWeek1ReturnPct,
			AllocationRate:  row.ActualAllocationRate,
			ApplicationCost: row.ActualCostPct,
		})
	}
	return samples
}

func (h *HKIPOResearchHandler) resolveModelParams(c *gin.Context, modelID string) (hkipo.Params, error) {
	modelID = strings.TrimSpace(modelID)
	if modelID == "" || modelID == "champion" {
		_, _, decoded, ok := h.loadChampionCalibration(c)
		if ok {
			return decoded, nil
		}
		return hkipo.DefaultParams(), nil
	}
	if modelID == "baseline" {
		return hkipo.DefaultParams(), nil
	}
	if strings.HasPrefix(modelID, "gene:") {
		id, err := strconv.ParseUint(strings.TrimPrefix(modelID, "gene:"), 10, 64)
		if err != nil || id == 0 {
			return hkipo.Params{}, fmt.Errorf("model_id has invalid gene id")
		}
		var gene store.GeneRecord
		if err := h.db.WithContext(c.Request.Context()).
			Where("id = ? AND strategy_id = ?", uint(id), hkipo.StrategyID).
			First(&gene).Error; err != nil {
			if errors.Is(err, gorm.ErrRecordNotFound) {
				return hkipo.Params{}, fmt.Errorf("model_id not found")
			}
			return hkipo.Params{}, fmt.Errorf("load hk ipo model: %w", err)
		}
		params, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return hkipo.Params{}, fmt.Errorf("decode hk ipo model: %w", err)
		}
		return params, nil
	}
	return hkipo.Params{}, fmt.Errorf("unsupported model_id %q", modelID)
}

func (h *HKIPOResearchHandler) loadChampionCalibration(c *gin.Context) (store.GeneRecord, hkipo.CalibrationReport, hkipo.Params, bool) {
	var gene store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ? AND role = ?", hkipo.StrategyID, store.GeneRoleChampion).
		Order("activated_at DESC, id DESC").
		First(&gene).Error; err != nil {
		if !errors.Is(err, gorm.ErrRecordNotFound) {
			_ = c.Error(err)
		}
		return store.GeneRecord{}, hkipo.CalibrationReport{}, hkipo.DefaultParams(), false
	}
	params, err := hkipo.DecodeParams(gene.ParamPack)
	if err != nil {
		_ = c.Error(err)
		return store.GeneRecord{}, hkipo.CalibrationReport{}, hkipo.DefaultParams(), false
	}
	var report hkipo.CalibrationReport
	if len(gene.WindowScores) > 0 {
		_ = json.Unmarshal(gene.WindowScores, &report)
	}
	return gene, report, params, true
}

func decodeCalibrationReport(raw []byte) *hkipo.CalibrationReport {
	if len(raw) == 0 {
		return nil
	}
	var report hkipo.CalibrationReport
	if err := json.Unmarshal(raw, &report); err != nil {
		return nil
	}
	if report.SampleCount == 0 {
		return nil
	}
	return &report
}

func modelName(gene store.GeneRecord) string {
	switch gene.Role {
	case store.GeneRoleChampion:
		return fmt.Sprintf("Calibrated champion #%d", gene.ID)
	case store.GeneRoleChallenger:
		return fmt.Sprintf("Calibrated challenger #%d", gene.ID)
	case store.GeneRoleRetired:
		return fmt.Sprintf("Retired calibration #%d", gene.ID)
	default:
		return fmt.Sprintf("Calibration #%d", gene.ID)
	}
}

func optionalInt64Query(c *gin.Context, key string) (int64, error) {
	raw := strings.TrimSpace(c.Query(key))
	if raw == "" {
		return 0, nil
	}
	value, err := strconv.ParseInt(raw, 10, 64)
	if err != nil {
		return 0, fmt.Errorf("%s must be an integer", key)
	}
	return value, nil
}

func optionalFloat64Query(c *gin.Context, key string) (float64, error) {
	raw := strings.TrimSpace(c.Query(key))
	if raw == "" {
		return 0, nil
	}
	value, err := strconv.ParseFloat(raw, 64)
	if err != nil {
		return 0, fmt.Errorf("%s must be a number", key)
	}
	return value, nil
}

func parseStockFloatOverrides(raw, key string) (map[string]float64, error) {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return nil, nil
	}
	overrides := make(map[string]float64)
	for _, pair := range strings.Split(raw, ",") {
		pair = strings.TrimSpace(pair)
		if pair == "" {
			continue
		}
		separator := strings.IndexAny(pair, ":=")
		if separator <= 0 || separator >= len(pair)-1 {
			return nil, fmt.Errorf("%s must use code:value pairs", key)
		}
		code := normalizeStockCode(pair[:separator])
		if code == "" {
			return nil, fmt.Errorf("%s contains empty stock code", key)
		}
		value, err := strconv.ParseFloat(strings.TrimSpace(pair[separator+1:]), 64)
		if err != nil || value <= 0 {
			return nil, fmt.Errorf("%s for %s must be greater than 0", key, code)
		}
		overrides[code] = value
	}
	return overrides, nil
}

func normalizeStockCode(code string) string {
	return strings.ToUpper(strings.TrimSpace(code))
}

func intQuery(c *gin.Context, key string, fallback, minValue, maxValue int) int {
	raw := strings.TrimSpace(c.Query(key))
	if raw == "" {
		return fallback
	}
	value, err := strconv.Atoi(raw)
	if err != nil {
		return fallback
	}
	if value < minValue {
		return minValue
	}
	if value > maxValue {
		return maxValue
	}
	return value
}
