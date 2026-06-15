package api

import (
	"context"
	"crypto/md5"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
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

const (
	hkipoRetiredModelCutoffID         uint  = 16
	hkipoResearchDefaultListingFromMS int64 = 1743465600000 // 2025-04-01 UTC
	hkipoLiveComparisonBatchWindowMS  int64 = int64(24 * time.Hour / time.Millisecond)

	hkipoModelTypeAllocation   = "allocation"
	hkipoModelTypeSubscription = "subscription"
	hkipoModelTypeReturn       = "return"
	hkipoModelTypeDecision     = "decision"

	hkipoUnlistedStatusPendingListing = "pending_listing"
	hkipoUnlistedStatusListed         = "listed"
	hkipoUnlistedStatusResulted       = "resulted"

	hkipoPublicMultipleSourceActual   = "actual"
	hkipoPublicMultipleSourceForecast = "model_forecast"
	hkipoPublicMultipleSourceManual   = "manual"
)

var hkipoModelTypes = []string{hkipoModelTypeAllocation, hkipoModelTypeSubscription, hkipoModelTypeReturn, hkipoModelTypeDecision}

var hkipoModelComponentsEnsureMu sync.Mutex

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

type hkipoUnlistedSubscriptionView struct {
	ID                                  uint                    `json:"id"`
	StockCode                           string                  `json:"stock_code"`
	Name                                string                  `json:"name,omitempty"`
	NameZH                              string                  `json:"name_zh,omitempty"`
	Industry                            string                  `json:"industry,omitempty"`
	Stage                               string                  `json:"stage"`
	Status                              string                  `json:"status"`
	DecisionMS                          int64                   `json:"decision_ms"`
	ListingMS                           int64                   `json:"listing_ms,omitempty"`
	DataAsOfMS                          int64                   `json:"data_as_of_ms,omitempty"`
	Source                              string                  `json:"source,omitempty"`
	Sponsors                            string                  `json:"sponsors,omitempty"`
	OfferPriceHKD                       float64                 `json:"offer_price_hkd"`
	BoardLotSize                        int                     `json:"board_lot_size"`
	Candidate                           hkipo.CandidateSnapshot `json:"candidate"`
	Prediction                          hkipoPredictionView     `json:"prediction"`
	ModelBundle                         hkipoModelBundleView    `json:"model_bundle"`
	PredictedAction                     string                  `json:"predicted_action,omitempty"`
	PredictedApplicationHKD             float64                 `json:"predicted_application_hkd,omitempty"`
	PredictedApplicationLots            int                     `json:"predicted_application_lots,omitempty"`
	PredictedExpectedNetHKD             float64                 `json:"predicted_expected_net_hkd,omitempty"`
	PredictedDay1ReturnPct              float64                 `json:"predicted_day1_return_pct,omitempty"`
	PredictedScore                      float64                 `json:"predicted_score,omitempty"`
	ModelPublicSubscriptionMultiple     float64                 `json:"model_public_subscription_multiple,omitempty"`
	ManualPublicSubscriptionMultiple    float64                 `json:"manual_public_subscription_multiple,omitempty"`
	EffectivePublicSubscriptionMultiple float64                 `json:"effective_public_subscription_multiple,omitempty"`
	PublicSubscriptionMultipleSource    string                  `json:"public_subscription_multiple_source,omitempty"`
	ActualAllocationRate                float64                 `json:"actual_allocation_rate,omitempty"`
	ActualExitReturnPct                 float64                 `json:"actual_exit_return_pct,omitempty"`
	ActualWeek1ReturnPct                float64                 `json:"actual_week1_return_pct,omitempty"`
	ActualCostPct                       float64                 `json:"actual_cost_pct,omitempty"`
	CreatedAt                           time.Time               `json:"created_at"`
	UpdatedAt                           time.Time               `json:"updated_at"`
	FirstPredictedAt                    *time.Time              `json:"first_predicted_at,omitempty"`
	LastPredictedAt                     *time.Time              `json:"last_predicted_at,omitempty"`
	ListedAt                            *time.Time              `json:"listed_at,omitempty"`
	ResultUpdatedAt                     *time.Time              `json:"result_updated_at,omitempty"`
}

type updateHKIPOUnlistedPublicMultiplesRequest struct {
	Updates []hkipoUnlistedPublicMultipleUpdate `json:"updates"`
}

type hkipoUnlistedPublicMultipleUpdate struct {
	StockCode                        string  `json:"stock_code"`
	DecisionMS                       int64   `json:"decision_ms"`
	ManualPublicSubscriptionMultiple float64 `json:"manual_public_subscription_multiple"`
}

type hkipoBacktestRequest struct {
	StartingCashHKD     float64         `json:"starting_cash_hkd"`
	FromMS              int64           `json:"from_ms,omitempty"`
	ToMS                int64           `json:"to_ms,omitempty"`
	ModelID             string          `json:"model_id,omitempty"`
	AllocationModelID   string          `json:"allocation_model_id,omitempty"`
	SubscriptionModelID string          `json:"subscription_model_id,omitempty"`
	ReturnModelID       string          `json:"return_model_id,omitempty"`
	DecisionModelID     string          `json:"decision_model_id,omitempty"`
	FinancingLeverage   float64         `json:"financing_leverage,omitempty"`
	ParamPack           json.RawMessage `json:"param_pack,omitempty"`
}

type hkipoBacktestResponse struct {
	backtest.HKIPOMetrics
	Model    hkipoBacktestRunView   `json:"model"`
	Baseline hkipoBacktestRunView   `json:"baseline"`
	Delta    hkipoBacktestDeltaView `json:"delta"`
}

type hkipoBacktestRunView struct {
	ID        string                `json:"id"`
	DisplayID string                `json:"display_id,omitempty"`
	Name      string                `json:"name"`
	Metrics   backtest.HKIPOMetrics `json:"metrics"`
}

type hkipoBacktestDeltaView struct {
	NetProfitHKD         float64 `json:"net_profit_hkd"`
	ROI                  float64 `json:"roi"`
	SubscribeCount       int     `json:"subscribe_count"`
	WinCount             int     `json:"win_count"`
	LossCount            int     `json:"loss_count"`
	Day1UpCount          int     `json:"day1_up_count"`
	Day1UpRate           float64 `json:"day1_up_rate"`
	AverageDay1ReturnPct float64 `json:"average_day1_return_pct"`
	TotalApplicationHKD  float64 `json:"total_application_hkd"`
	TotalAllocatedHKD    float64 `json:"total_allocated_hkd"`
	TotalCostHKD         float64 `json:"total_cost_hkd"`
}

type hkipoCalibrateRequest struct {
	ModelType                        string  `json:"model_type,omitempty"`
	FromMS                           int64   `json:"from_ms,omitempty"`
	ToMS                             int64   `json:"to_ms,omitempty"`
	RidgeLambda                      float64 `json:"ridge_lambda,omitempty"`
	TestRatio                        float64 `json:"test_ratio,omitempty"`
	SubscriptionTargetKind           string  `json:"subscription_target_kind,omitempty"`
	SubscriptionRecentWeight         float64 `json:"subscription_recent_weight,omitempty"`
	SubscriptionRecentHalfLifeDays   float64 `json:"subscription_recent_half_life_days,omitempty"`
	SubscriptionPredictionShrinkage  float64 `json:"subscription_prediction_shrinkage,omitempty"`
	SubscriptionBaselineQuantile     float64 `json:"subscription_baseline_quantile,omitempty"`
	SubscriptionDemandTargetScaleHKD float64 `json:"subscription_demand_target_scale_hkd,omitempty"`
	SubscriptionTrainingWeighting    string  `json:"subscription_training_weighting,omitempty"`
	SubscriptionEquilibriumStrength  float64 `json:"subscription_equilibrium_strength,omitempty"`
	SubscriptionEquilibriumMinDamp   float64 `json:"subscription_equilibrium_min_damp,omitempty"`
	SubscriptionEquilibriumTargetEV  float64 `json:"subscription_equilibrium_target_ev,omitempty"`
}

type hkipoCalibrationResponse struct {
	ModelID    uint                       `json:"model_id,omitempty"`
	ModelRole  string                     `json:"model_role,omitempty"`
	ChampionID uint                       `json:"champion_id,omitempty"`
	ParamPack  hkipo.CalibrationParamPack `json:"param_pack"`
	Report     hkipo.CalibrationReport    `json:"report"`
}

type hkipoPredictionView struct {
	DecisionMS                                int64   `json:"decision_ms"`
	ListingMS                                 int64   `json:"listing_ms,omitempty"`
	StockCode                                 string  `json:"stock_code"`
	Name                                      string  `json:"name,omitempty"`
	NameZH                                    string  `json:"name_zh,omitempty"`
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
	AShareListed                              bool    `json:"a_share_listed,omitempty"`
	AShareCode                                string  `json:"a_share_code,omitempty"`
	ASharePriceCNY                            float64 `json:"a_share_price_cny,omitempty"`
	HAPremiumPct                              float64 `json:"h_a_premium_pct,omitempty"`
	RevenueGrowth                             float64 `json:"revenue_growth"`
	GrossMargin                               float64 `json:"gross_margin"`
	NetMargin                                 float64 `json:"net_margin"`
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
	ModelPublicSubscriptionMultiple           float64 `json:"model_public_subscription_multiple,omitempty"`
	ManualPublicSubscriptionMultiple          float64 `json:"manual_public_subscription_multiple,omitempty"`
	EffectivePublicSubscriptionMultiple       float64 `json:"effective_public_subscription_multiple,omitempty"`
	PublicSubscriptionMultipleSource          string  `json:"public_subscription_multiple_source,omitempty"`
	RecentIPOAvgReturn                        float64 `json:"recent_ipo_avg_return,omitempty"`
	RecentIPOWinRate                          float64 `json:"recent_ipo_win_rate,omitempty"`
	RecentIPOBreakRate                        float64 `json:"recent_ipo_break_rate,omitempty"`
	RecentIPOMomentum                         float64 `json:"recent_ipo_momentum,omitempty"`
	RecentIPOReturnVolatility                 float64 `json:"recent_ipo_return_volatility,omitempty"`
	RecentIPOCount30D                         float64 `json:"recent_ipo_count_30d,omitempty"`
	RecentPublicDemandPoolHKD                 float64 `json:"recent_public_demand_pool_hkd,omitempty"`
	GreyMarketReturn                          float64 `json:"grey_market_return,omitempty"`
	FinancingAPR                              float64 `json:"financing_apr,omitempty"`
	FeePct                                    float64 `json:"fee_pct,omitempty"`
	ApplicationAmountHKD                      float64 `json:"application_amount_hkd,omitempty"`
	CashRequiredHKD                           float64 `json:"cash_required_hkd,omitempty"`
	ExecutionMode                             string  `json:"execution_mode,omitempty"`
	ApplicationLots                           int     `json:"application_lots,omitempty"`
	HasLotTiers                               bool    `json:"has_lot_tiers"`
	ApplicationTierCount                      int     `json:"application_tier_count,omitempty"`
	ApplicationLotTiers                       []int   `json:"application_lot_tiers,omitempty"`
	ApplicationLotTiersSource                 string  `json:"application_lot_tiers_source,omitempty"`
	AllocationRate                            float64 `json:"allocation_rate"`
	ExpectedCashROI                           float64 `json:"expected_cash_roi"`
	ExpectedNetHKD                            float64 `json:"expected_net_hkd"`
	ExpectedDay1ReturnPct                     float64 `json:"expected_day1_return_pct"`
	ReturnRankingReturnPct                    float64 `json:"return_ranking_return_pct,omitempty"`
	ReturnModelVersion                        string  `json:"return_model_version,omitempty"`
	ReturnAlphaComponents                     string  `json:"return_alpha_components,omitempty"`
	ReturnBreakRiskScore                      float64 `json:"return_break_risk_score,omitempty"`
	ReturnTailUpsideScore                     float64 `json:"return_tail_upside_score,omitempty"`
	ReturnHAPremiumCap                        float64 `json:"return_ha_premium_cap,omitempty"`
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
	DisplayID   string                   `json:"display_id,omitempty"`
	Name        string                   `json:"name"`
	ModelType   string                   `json:"model_type"`
	Role        string                   `json:"role"`
	IsDefault   bool                     `json:"is_default"`
	IsChampion  bool                     `json:"is_champion"`
	CreatedAt   *time.Time               `json:"created_at,omitempty"`
	ActivatedAt *time.Time               `json:"activated_at,omitempty"`
	Report      *hkipo.CalibrationReport `json:"report,omitempty"`
}

type hkipoModelBundleView struct {
	AllocationModelID   string           `json:"allocation_model_id"`
	SubscriptionModelID string           `json:"subscription_model_id"`
	ReturnModelID       string           `json:"return_model_id"`
	DecisionModelID     string           `json:"decision_model_id"`
	Allocation          hkipoModelView   `json:"allocation"`
	Subscription        hkipoModelView   `json:"subscription"`
	Return              hkipoModelView   `json:"return"`
	Decision            hkipoModelView   `json:"decision"`
	ParamPack           hkipo.Params     `json:"param_pack"`
	Components          []hkipoModelView `json:"components"`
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
	NameZH                                    string  `json:"name_zh,omitempty"`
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
	AShareListed                              bool    `json:"a_share_listed,omitempty"`
	AShareCode                                string  `json:"a_share_code,omitempty"`
	ASharePriceCNY                            float64 `json:"a_share_price_cny,omitempty"`
	HAPremiumPct                              float64 `json:"h_a_premium_pct,omitempty"`
	RevenueGrowth                             float64 `json:"revenue_growth"`
	GrossMargin                               float64 `json:"gross_margin"`
	NetMargin                                 float64 `json:"net_margin"`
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
	ModelPublicSubscriptionMultiple           float64 `json:"model_public_subscription_multiple,omitempty"`
	ManualPublicSubscriptionMultiple          float64 `json:"manual_public_subscription_multiple,omitempty"`
	EffectivePublicSubscriptionMultiple       float64 `json:"effective_public_subscription_multiple,omitempty"`
	PublicSubscriptionMultipleSource          string  `json:"public_subscription_multiple_source,omitempty"`
	RecentIPOAvgReturn                        float64 `json:"recent_ipo_avg_return,omitempty"`
	RecentIPOWinRate                          float64 `json:"recent_ipo_win_rate,omitempty"`
	RecentIPOBreakRate                        float64 `json:"recent_ipo_break_rate,omitempty"`
	RecentIPOMomentum                         float64 `json:"recent_ipo_momentum,omitempty"`
	RecentIPOReturnVolatility                 float64 `json:"recent_ipo_return_volatility,omitempty"`
	RecentIPOCount30D                         float64 `json:"recent_ipo_count_30d,omitempty"`
	RecentPublicDemandPoolHKD                 float64 `json:"recent_public_demand_pool_hkd,omitempty"`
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
	ActualAllocationRate                      float64 `json:"actual_allocation_rate,omitempty"`
	ActualDay1ReturnPct                       float64 `json:"actual_day1_return_pct,omitempty"`
	ActualWeek1ReturnPct                      float64 `json:"actual_week1_return_pct,omitempty"`
	ActualCostPct                             float64 `json:"actual_cost_pct,omitempty"`
}

type hkipoLiveComparisonPlanView struct {
	ID                string                   `json:"id"`
	Name              string                   `json:"name"`
	Kind              string                   `json:"kind"`
	ModelID           string                   `json:"model_id,omitempty"`
	AllocationModel   string                   `json:"allocation_model_id,omitempty"`
	SubscriptionModel string                   `json:"subscription_model_id,omitempty"`
	ReturnModel       string                   `json:"return_model_id,omitempty"`
	DecisionModel     string                   `json:"decision_model_id,omitempty"`
	ModelBundle       *hkipoModelBundleView    `json:"model_bundle,omitempty"`
	Role              string                   `json:"role,omitempty"`
	IsChampion        bool                     `json:"is_champion,omitempty"`
	Summary           hkipoLivePlanSummaryView `json:"summary"`
	Legs              []hkipoLivePlanLegView   `json:"legs"`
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
	NameZH                            string                          `json:"name_zh,omitempty"`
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
	ATailBHeadSignal                  string                          `json:"a_tail_b_head_signal,omitempty"`
	ATailBHeadProbability             float64                         `json:"a_tail_b_head_probability,omitempty"`
	ATailBHeadPredictedLotsRatio      float64                         `json:"a_tail_b_head_predicted_lots_ratio,omitempty"`
	ATailBHeadDecisionMinProbability  float64                         `json:"a_tail_b_head_decision_min_probability,omitempty"`
	ATailBHeadDecisionMaxProbability  float64                         `json:"a_tail_b_head_decision_max_probability,omitempty"`
	ATailBHeadDecisionLotsRatioGate   float64                         `json:"a_tail_b_head_decision_lots_ratio_gate,omitempty"`
	ATailBHeadReason                  string                          `json:"a_tail_b_head_reason,omitempty"`
	Week1ContinuationSignal           string                          `json:"week1_continuation_signal,omitempty"`
	Week1ContinuationProbability      float64                         `json:"week1_continuation_probability,omitempty"`
	Week1ContinuationDeltaPct         float64                         `json:"week1_continuation_delta_pct,omitempty"`
	Week1ContinuationReturnPct        float64                         `json:"week1_continuation_return_pct,omitempty"`
	Week1ContinuationConfidence       string                          `json:"week1_continuation_confidence,omitempty"`
	Week1ContinuationModelVersion     string                          `json:"week1_continuation_model_version,omitempty"`
	Week1ContinuationReason           string                          `json:"week1_continuation_reason,omitempty"`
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
	ExpectedWeek1ReturnPct            *float64                        `json:"expected_week1_return_pct,omitempty"`
	ReturnRankingReturnPct            float64                         `json:"return_ranking_return_pct,omitempty"`
	ReturnModelVersion                string                          `json:"return_model_version,omitempty"`
	ReturnAlphaComponents             string                          `json:"return_alpha_components,omitempty"`
	ReturnBreakRiskScore              float64                         `json:"return_break_risk_score,omitempty"`
	ReturnTailUpsideScore             float64                         `json:"return_tail_upside_score,omitempty"`
	ReturnHAPremiumCap                float64                         `json:"return_ha_premium_cap,omitempty"`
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

	ledgerCount, ledgerErr := h.syncUnlistedSubscriptions(c, rows)
	if ledgerErr != nil {
		c.JSON(http.StatusCreated, gin.H{
			"upserted":              len(rows),
			"unlisted_synced":       ledgerCount,
			"unlisted_sync_warning": ledgerErr.Error(),
		})
		return
	}

	c.JSON(http.StatusCreated, gin.H{"upserted": len(rows), "unlisted_synced": ledgerCount})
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

func (h *HKIPOResearchHandler) ListUnlistedSubscriptions(c *gin.Context) {
	if err := h.refreshActiveUnlistedSubscriptions(c); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("refresh hk ipo unlisted subscriptions: %v", err)})
		return
	}

	limit := intQuery(c, "limit", 200, 1, 1000)
	query := h.db.WithContext(c.Request.Context()).Model(&store.HKIPOUnlistedSubscription{})
	if status := strings.TrimSpace(c.Query("status")); status != "" {
		query = query.Where("status = ?", status)
	}
	if stockCode := strings.TrimSpace(c.Query("stock_code")); stockCode != "" {
		query = query.Where("stock_code = ?", stockCode)
	}

	var rows []store.HKIPOUnlistedSubscription
	if err := query.Order("decision_ms DESC, listing_ms ASC, stock_code ASC").Limit(limit).Find(&rows).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load hk ipo unlisted subscriptions: %v", err)})
		return
	}
	items := make([]hkipoUnlistedSubscriptionView, 0, len(rows))
	for _, row := range rows {
		items = append(items, rowToUnlistedSubscriptionView(row))
	}
	c.JSON(http.StatusOK, gin.H{"records": items})
}

func (h *HKIPOResearchHandler) refreshActiveUnlistedSubscriptions(c *gin.Context) error {
	nowMS := time.Now().UTC().UnixMilli()
	var rows []store.HKIPOEvent
	if err := h.db.WithContext(c.Request.Context()).
		Model(&store.HKIPOEvent{}).
		Where("stage = ? OR listing_ms = 0 OR listing_ms > ?", hkipo.StagePreSubscription, nowMS).
		Order("decision_ms ASC, stock_code ASC").
		Limit(1000).
		Find(&rows).Error; err != nil {
		return fmt.Errorf("load active hk ipo events: %w", err)
	}
	if len(rows) == 0 {
		return nil
	}
	_, err := h.syncUnlistedSubscriptions(c, rows)
	return err
}

func (h *HKIPOResearchHandler) UpdateUnlistedPublicSubscriptionMultiples(c *gin.Context) {
	var req updateHKIPOUnlistedPublicMultiplesRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}
	if len(req.Updates) == 0 {
		c.JSON(http.StatusBadRequest, gin.H{"error": "updates is required"})
		return
	}

	updated := make([]hkipoUnlistedSubscriptionView, 0, len(req.Updates))
	err := h.db.WithContext(c.Request.Context()).Transaction(func(tx *gorm.DB) error {
		for _, item := range req.Updates {
			stockCode := strings.TrimSpace(item.StockCode)
			if stockCode == "" || item.DecisionMS <= 0 {
				return fmt.Errorf("stock_code and decision_ms are required")
			}
			if item.ManualPublicSubscriptionMultiple < 0 {
				return fmt.Errorf("manual_public_subscription_multiple must be greater than or equal to 0")
			}

			var record store.HKIPOUnlistedSubscription
			if err := tx.Where("stock_code = ? AND decision_ms = ?", stockCode, item.DecisionMS).First(&record).Error; err != nil {
				if errors.Is(err, gorm.ErrRecordNotFound) {
					return fmt.Errorf("unlisted subscription not found: %s", stockCode)
				}
				return fmt.Errorf("load unlisted subscription %s: %w", stockCode, err)
			}
			record.ManualPublicSubscriptionMultiple = item.ManualPublicSubscriptionMultiple
			applyUnlistedPublicMultipleSource(&record)
			if err := tx.Save(&record).Error; err != nil {
				return fmt.Errorf("save unlisted subscription %s: %w", stockCode, err)
			}
			updated = append(updated, rowToUnlistedSubscriptionView(record))
		}
		return nil
	})
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	c.JSON(http.StatusOK, gin.H{"records": updated})
}

func (h *HKIPOResearchHandler) syncUnlistedSubscriptions(c *gin.Context, rows []store.HKIPOEvent) (int, error) {
	if len(rows) == 0 {
		return 0, nil
	}
	bundle, err := h.resolveModelBundle(c, hkipoModelBundleOverrides{})
	if err != nil {
		return 0, fmt.Errorf("resolve model bundle for unlisted ledger: %w", err)
	}
	params := bundle.Params
	params.Config.FinancingLeverage = 10
	params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	params.Config.DisableLadderEvaluations = true
	params = applyHKIPOResearchCashCap(params, 1_000_000)

	ladderResults, _, err := loadAllocationLadderResultsFromFile(allocationLadderResultsPath())
	if err != nil {
		return 0, fmt.Errorf("load allocation ladder results for unlisted ledger: %w", err)
	}
	predictionRows, err := h.loadHKIPOPredictionContextRows(c.Request.Context(), rows)
	if err != nil {
		return 0, err
	}
	predictions := h.buildHKIPOPredictionViews(predictionRows, params, buildActualAllocationRatesByStockLots(ladderResults))
	predictionByKey := make(map[string]hkipoPredictionView, len(predictions))
	for _, prediction := range predictions {
		predictionByKey[hkipoEventKey(prediction.DecisionMS, prediction.StockCode)] = prediction
	}

	now := time.Now().UTC()
	nowMS := now.UnixMilli()
	bundleView := bundle.view()
	synced := 0
	for _, row := range rows {
		key := hkipoEventKey(row.DecisionMS, row.StockCode)
		var existing store.HKIPOUnlistedSubscription
		err := h.db.WithContext(c.Request.Context()).
			Where("stock_code = ? AND decision_ms = ?", row.StockCode, row.DecisionMS).
			First(&existing).Error
		if err != nil && !errors.Is(err, gorm.ErrRecordNotFound) {
			return synced, fmt.Errorf("load unlisted ledger %s: %w", key, err)
		}
		hasExisting := err == nil
		if !hasExisting && row.Stage != hkipo.StagePreSubscription && (row.ListingMS == 0 || row.ListingMS <= nowMS) {
			continue
		}

		candidateJSON, err := json.Marshal(rowToCandidate(row))
		if err != nil {
			return synced, fmt.Errorf("encode unlisted candidate %s: %w", key, err)
		}
		bundleJSON, err := json.Marshal(bundleView)
		if err != nil {
			return synced, fmt.Errorf("encode unlisted model bundle %s: %w", key, err)
		}

		status := hkipoUnlistedStatus(row, nowMS)
		prediction := predictionByKey[key]
		predictionJSON := existing.PredictionJSON
		bundleChanged := hasExisting && status == hkipoUnlistedStatusPendingListing && string(existing.ModelBundleJSON) != string(bundleJSON)
		refreshPrediction := len(predictionJSON) == 0 || string(predictionJSON) == "{}" || row.Stage == hkipo.StagePreSubscription || bundleChanged
		if refreshPrediction {
			predictionJSON, err = json.Marshal(prediction)
			if err != nil {
				return synced, fmt.Errorf("encode unlisted prediction %s: %w", key, err)
			}
		}

		record := existing
		if !hasExisting {
			record = store.HKIPOUnlistedSubscription{
				StockCode:        row.StockCode,
				DecisionMS:       row.DecisionMS,
				FirstPredictedAt: &now,
			}
		}
		record.Name = row.Name
		record.NameZH = row.NameZH
		record.Industry = row.Industry
		record.Stage = row.Stage
		record.Status = status
		record.ListingMS = row.ListingMS
		record.DataAsOfMS = row.DataAsOfMS
		record.Source = row.Source
		record.Sponsors = row.Sponsors
		record.OfferPriceHKD = row.OfferPriceHKD
		record.BoardLotSize = row.BoardLotSize
		record.CandidateJSON = candidateJSON
		record.PredictionJSON = predictionJSON
		record.ModelBundleJSON = bundleJSON
		if !hasExisting || refreshPrediction {
			record.PredictedAction = prediction.Action
			record.PredictedApplicationHKD = prediction.ApplicationAmountHKD
			record.PredictedApplicationLots = prediction.ApplicationLots
			record.PredictedExpectedNetHKD = prediction.ExpectedNetHKD
			record.PredictedDay1ReturnPct = prediction.ExpectedDay1ReturnPct
			record.PredictedScore = prediction.Score
			record.LastPredictedAt = &now
		}
		if row.Stage == hkipo.StagePreSubscription || record.ModelPublicSubscriptionMultiple <= 0 {
			record.ModelPublicSubscriptionMultiple = prediction.ForecastPublicSubscriptionMultiple
		}
		applyUnlistedPublicMultipleSource(&record)
		record.ActualAllocationRate = row.ActualAllocationRate
		record.ActualExitReturnPct = row.ActualExitReturnPct
		record.ActualWeek1ReturnPct = row.ActualWeek1ReturnPct
		record.ActualCostPct = row.ActualCostPct
		if row.ListingMS > 0 && row.ListingMS <= nowMS {
			listedAt := time.UnixMilli(row.ListingMS).UTC()
			record.ListedAt = &listedAt
		}
		if hkipoEventHasActualResult(row) {
			record.ResultUpdatedAt = &now
		}

		if err := h.db.WithContext(c.Request.Context()).Save(&record).Error; err != nil {
			return synced, fmt.Errorf("save unlisted ledger %s: %w", key, err)
		}
		synced++
	}
	return synced, nil
}

func (h *HKIPOResearchHandler) loadHKIPOPredictionContextRows(ctx context.Context, targetRows []store.HKIPOEvent) ([]store.HKIPOEvent, error) {
	if len(targetRows) == 0 {
		return nil, nil
	}
	maxDecisionMS := int64(0)
	for _, row := range targetRows {
		if row.DecisionMS > maxDecisionMS {
			maxDecisionMS = row.DecisionMS
		}
	}
	if maxDecisionMS <= 0 {
		out := make([]store.HKIPOEvent, len(targetRows))
		copy(out, targetRows)
		return out, nil
	}
	var rows []store.HKIPOEvent
	if err := h.db.WithContext(ctx).
		Model(&store.HKIPOEvent{}).
		Where("decision_ms > 0 AND decision_ms <= ?", maxDecisionMS).
		Order("decision_ms ASC, stock_code ASC").
		Limit(5000).
		Find(&rows).Error; err != nil {
		return nil, fmt.Errorf("load hk ipo prediction context rows: %w", err)
	}
	if len(rows) == 0 {
		out := make([]store.HKIPOEvent, len(targetRows))
		copy(out, targetRows)
		return out, nil
	}
	return rows, nil
}

func applyUnlistedPublicMultipleSource(record *store.HKIPOUnlistedSubscription) {
	switch {
	case record.ManualPublicSubscriptionMultiple > 0:
		record.EffectivePublicSubscriptionMultiple = record.ManualPublicSubscriptionMultiple
		record.PublicSubscriptionMultipleSource = hkipoPublicMultipleSourceManual
	case record.ModelPublicSubscriptionMultiple > 0:
		record.EffectivePublicSubscriptionMultiple = record.ModelPublicSubscriptionMultiple
		record.PublicSubscriptionMultipleSource = hkipoPublicMultipleSourceForecast
	default:
		record.EffectivePublicSubscriptionMultiple = 0
		record.PublicSubscriptionMultipleSource = ""
	}
}

func hkipoUnlistedStatus(row store.HKIPOEvent, nowMS int64) string {
	if hkipoEventHasActualResult(row) {
		return hkipoUnlistedStatusResulted
	}
	if row.Stage != hkipo.StagePreSubscription || (row.ListingMS > 0 && row.ListingMS <= nowMS) {
		return hkipoUnlistedStatusListed
	}
	return hkipoUnlistedStatusPendingListing
}

func hkipoEventHasActualResult(row store.HKIPOEvent) bool {
	return row.ActualAllocationRate != 0 || row.ActualExitReturnPct != 0 || row.ActualWeek1ReturnPct != 0 || row.ActualCostPct != 0
}

func (h *HKIPOResearchHandler) ListModels(c *gin.Context) {
	models := []hkipoModelView{{
		ID:        "baseline",
		Name:      "Baseline",
		ModelType: hkipoModelTypeDecision,
		Role:      "builtin",
		IsDefault: true,
	}}
	if err := h.ensureHKIPOModelComponents(c.Request.Context()); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("ensure hk ipo model components: %v", err)})
		return
	}

	var genes []store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ?", hkipo.StrategyID).
		Where("(id > ? OR role IN ?)", hkipoRetiredModelCutoffID, []string{store.GeneRoleChampion, store.GeneRoleChallenger}).
		Order("CASE WHEN role = 'champion' THEN 0 WHEN role = 'challenger' THEN 1 ELSE 2 END, activated_at DESC, id DESC").
		Limit(50).
		Find(&genes).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load hk ipo models: %v", err)})
		return
	}
	models = append(models, h.buildHKIPOModelViews(c.Request.Context(), genes)...)

	c.JSON(http.StatusOK, gin.H{"models": models})
}

func (h *HKIPOResearchHandler) ListModelComponents(c *gin.Context) {
	if err := h.ensureHKIPOModelComponents(c.Request.Context()); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("ensure hk ipo model components: %v", err)})
		return
	}
	components, err := h.loadHKIPOModelComponents(c)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	bundle, err := h.resolveModelBundle(c, hkipoModelBundleOverrides{})
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{
		"components": components,
		"bundle":     h.buildHKIPOModelBundleView(c.Request.Context(), bundle),
	})
}

func (h *HKIPOResearchHandler) ModelBundle(c *gin.Context) {
	bundle, err := h.resolveModelBundle(c, hkipoModelBundleOverrides{
		AllocationModelID:   c.Query("allocation_model_id"),
		SubscriptionModelID: c.Query("subscription_model_id"),
		ReturnModelID:       c.Query("return_model_id"),
		DecisionModelID:     c.Query("decision_model_id"),
		LegacyModelID:       c.Query("model_id"),
	})
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, h.buildHKIPOModelBundleView(c.Request.Context(), bundle))
}

func (h *HKIPOResearchHandler) PromoteModelComponent(c *gin.Context) {
	modelID := strings.TrimSpace(c.Param("id"))
	if modelID == "" {
		c.JSON(http.StatusBadRequest, gin.H{"error": "model component id is required"})
		return
	}
	id, err := parseHKIPOGeneModelID(modelID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	if err := h.promoteHKIPOModelComponent(c.Request.Context(), id); err != nil {
		status := http.StatusInternalServerError
		if errors.Is(err, gorm.ErrRecordNotFound) {
			status = http.StatusNotFound
		}
		c.JSON(status, gin.H{"error": err.Error()})
		return
	}
	bundle, err := h.resolveModelBundle(c, hkipoModelBundleOverrides{})
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	var promoted store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).Where("id = ? AND strategy_id = ?", id, hkipo.StrategyID).First(&promoted).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load promoted component: %v", err)})
		return
	}
	componentView := h.buildHKIPOModelViews(c.Request.Context(), []store.GeneRecord{promoted})[0]
	c.JSON(http.StatusOK, gin.H{
		"component": componentView,
		"bundle":    h.buildHKIPOModelBundleView(c.Request.Context(), bundle),
	})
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
	var bundle *hkipoModelBundle
	if len(req.ParamPack) > 0 && string(req.ParamPack) != "null" {
		decoded, err := hkipo.DecodeParams(req.ParamPack)
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("decode param_pack: %v", err)})
			return
		}
		params = decoded
	} else {
		resolvedBundle, err := h.resolveModelBundle(c, hkipoModelBundleOverrides{
			AllocationModelID:   req.AllocationModelID,
			SubscriptionModelID: req.SubscriptionModelID,
			ReturnModelID:       req.ReturnModelID,
			DecisionModelID:     req.DecisionModelID,
			LegacyModelID:       req.ModelID,
		})
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
			return
		}
		bundle = resolvedBundle
		params = bundle.Params
	}
	if req.FinancingLeverage > 0 {
		params.Config.FinancingLeverage = req.FinancingLeverage
		params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	}
	params.Config.DisableLadderEvaluations = true
	params = applyHKIPOResearchCashCap(params, req.StartingCashHKD)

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
	batches := rowsToBatchesWithActualAllocationRates(rows, buildActualAllocationRatesByStockLots(ladderResults))
	metrics, err := backtest.RunHKIPOBacktest(c.Request.Context(), batches, req.StartingCashHKD, params)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("run hk ipo backtest: %v", err)})
		return
	}
	if bundle == nil {
		c.JSON(http.StatusOK, metrics)
		return
	}

	baselineBundle, err := h.resolveModelBundle(c, hkipoModelBundleOverrides{
		AllocationModelID:   req.AllocationModelID,
		SubscriptionModelID: req.SubscriptionModelID,
		ReturnModelID:       req.ReturnModelID,
		DecisionModelID:     "baseline",
	})
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	baselineParams := baselineBundle.Params
	if req.FinancingLeverage > 0 {
		baselineParams.Config.FinancingLeverage = req.FinancingLeverage
		baselineParams.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	}
	baselineParams.Config.DisableLadderEvaluations = true
	baselineParams = applyHKIPOResearchCashCap(baselineParams, req.StartingCashHKD)
	baselineMetrics, err := backtest.RunHKIPOBacktest(c.Request.Context(), batches, req.StartingCashHKD, baselineParams)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("run hk ipo baseline backtest: %v", err)})
		return
	}

	modelView := bundle.view().Decision
	baselineView := baselineBundle.view().Decision
	c.JSON(http.StatusOK, hkipoBacktestResponse{
		HKIPOMetrics: metrics,
		Model: hkipoBacktestRunView{
			ID:        modelView.ID,
			DisplayID: modelView.DisplayID,
			Name:      modelView.Name,
			Metrics:   metrics,
		},
		Baseline: hkipoBacktestRunView{
			ID:        baselineView.ID,
			DisplayID: baselineView.DisplayID,
			Name:      baselineView.Name,
			Metrics:   baselineMetrics,
		},
		Delta: hkipoBacktestDeltaView{
			NetProfitHKD:         metrics.NetProfitHKD - baselineMetrics.NetProfitHKD,
			ROI:                  metrics.ROI - baselineMetrics.ROI,
			SubscribeCount:       metrics.SubscribeCount - baselineMetrics.SubscribeCount,
			WinCount:             metrics.WinCount - baselineMetrics.WinCount,
			LossCount:            metrics.LossCount - baselineMetrics.LossCount,
			Day1UpCount:          metrics.Day1UpCount - baselineMetrics.Day1UpCount,
			Day1UpRate:           metrics.Day1UpRate - baselineMetrics.Day1UpRate,
			AverageDay1ReturnPct: metrics.AverageDay1ReturnPct - baselineMetrics.AverageDay1ReturnPct,
			TotalApplicationHKD:  metrics.TotalApplicationHKD - baselineMetrics.TotalApplicationHKD,
			TotalAllocatedHKD:    metrics.TotalAllocatedHKD - baselineMetrics.TotalAllocatedHKD,
			TotalCostHKD:         metrics.TotalCostHKD - baselineMetrics.TotalCostHKD,
		},
	})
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
	rows, err := h.loadLiveComparisonRows(c, intQuery(c, "limit", 20, 1, 100))
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	persistedPublicMultiples, err := h.loadUnlistedPublicMultipleInputs(c.Request.Context(), rows)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load unlisted public multiples: %v", err)})
		return
	}
	if publicMultipleOverrides == nil {
		publicMultipleOverrides = make(map[string]float64)
	}
	for key, value := range persistedPublicMultiples {
		if _, ok := publicMultipleOverrides[key]; !ok && value.ManualPublicSubscriptionMultiple > 0 {
			publicMultipleOverrides[key] = value.ManualPublicSubscriptionMultiple
		}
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
	subscriptionSamples, err := h.loadSubscriptionHistorySamples(c, asOfDateMS)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load subscription history samples: %v", err)})
		return
	}
	ladderResults, _, err := loadAllocationLadderResultsFromFile(allocationLadderResultsPath())
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load allocation ladder results: %v", err)})
		return
	}
	aTailHistory := hkipo.BuildATailAdvantageObservations(ladderResults)
	if err := h.ensureHKIPOModelComponents(c.Request.Context()); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("ensure hk ipo model components: %v", err)})
		return
	}

	var genes []store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ?", hkipo.StrategyID).
		Where("role IN ?", []string{store.GeneRoleChampion, store.GeneRoleChallenger}).
		Order("CASE WHEN role = 'champion' THEN 0 ELSE 1 END, activated_at DESC, id DESC").
		Limit(10).
		Find(&genes).Error; err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load hk ipo models: %v", err)})
		return
	}

	bundle, err := h.resolveModelBundle(c, hkipoModelBundleOverrides{
		AllocationModelID:   c.Query("allocation_model_id"),
		SubscriptionModelID: c.Query("subscription_model_id"),
		ReturnModelID:       c.Query("return_model_id"),
		DecisionModelID:     c.Query("decision_model_id"),
		LegacyModelID:       c.Query("model_id"),
	})
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	planScope := strings.TrimSpace(c.Query("plan_scope"))
	includeModelPlans := planScope != "essential"
	batches := h.buildLiveComparisonBatches(rows, genes, *bundle, startingCashHKD, financingLeverage, calibrationSamples, sponsorSamples, subscriptionSamples, publicMultipleOverrides, persistedPublicMultiples, aTailHistory, includeModelPlans)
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

	modelType := strings.TrimSpace(req.ModelType)
	if modelType == "" {
		modelType = hkipoModelTypeReturn
	}
	var result hkipo.CalibrationResult
	var calibrateErr error
	switch modelType {
	case hkipoModelTypeReturn:
		result, calibrateErr = hkipo.Calibrate(rowsToCalibrationSamples(rows), hkipo.CalibrationOptions{
			RidgeLambda: req.RidgeLambda,
			TestRatio:   req.TestRatio,
		})
	case hkipoModelTypeSubscription:
		result, calibrateErr = hkipo.CalibrateSubscriptionMultiple(rowsToCalibrationSamples(rows), hkipo.CalibrationOptions{
			RidgeLambda:                      req.RidgeLambda,
			TestRatio:                        req.TestRatio,
			SubscriptionTargetKind:           req.SubscriptionTargetKind,
			SubscriptionRecentWeight:         req.SubscriptionRecentWeight,
			SubscriptionRecentHalfLifeDays:   req.SubscriptionRecentHalfLifeDays,
			SubscriptionPredictionShrinkage:  req.SubscriptionPredictionShrinkage,
			SubscriptionBaselineQuantile:     req.SubscriptionBaselineQuantile,
			SubscriptionDemandTargetScaleHKD: req.SubscriptionDemandTargetScaleHKD,
			SubscriptionTrainingWeighting:    req.SubscriptionTrainingWeighting,
			SubscriptionEquilibriumStrength:  req.SubscriptionEquilibriumStrength,
			SubscriptionEquilibriumMinDamp:   req.SubscriptionEquilibriumMinDamp,
			SubscriptionEquilibriumTargetEV:  req.SubscriptionEquilibriumTargetEV,
		})
	default:
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("unsupported hk ipo calibration model_type %q", modelType)})
		return
	}
	if calibrateErr != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("calibrate hk ipo %s model: %v", modelType, calibrateErr)})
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
		scoreTotal := result.Report.TestDirectionRate - result.Report.TestRMSE
		if modelType == hkipoModelTypeSubscription {
			switch {
			case result.Report.SubscriptionMAPE > 0:
				scoreTotal = -result.Report.SubscriptionMAPE
			case result.Report.SubscriptionLogMAE > 0:
				scoreTotal = -result.Report.SubscriptionLogMAE
			}
		}
		record = store.GeneRecord{
			StrategyID:   hkipo.StrategyID,
			ModelType:    modelType,
			Role:         store.GeneRoleChallenger,
			ParamPack:    paramPack,
			ScoreTotal:   scoreTotal,
			MaxDrawdown:  0,
			WindowScores: reportBytes,
		}
		if err := tx.Create(&record).Error; err != nil {
			return err
		}
		if err := tx.Model(&store.GeneRecord{}).
			Where("strategy_id = ? AND id <= ? AND id <> ?", hkipo.StrategyID, hkipoRetiredModelCutoffID, record.ID).
			Where("role <> ?", store.GeneRoleChampion).
			Updates(map[string]any{
				"role":         store.GeneRoleRetired,
				"activated_at": nil,
			}).Error; err != nil {
			return err
		}
		return ensureHKIPOModelComponentsTx(tx)
	})
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("persist calibrated challenger: %v", err)})
		return
	}

	c.JSON(http.StatusOK, hkipoCalibrationResponse{
		ModelID:   record.ID,
		ModelRole: record.Role,
		ParamPack: result.Params,
		Report:    result.Report,
	})
}

func (h *HKIPOResearchHandler) Calibration(c *gin.Context) {
	record, report, params, ok := h.loadChampionCalibration(c)
	if !ok {
		c.JSON(http.StatusNotFound, gin.H{"error": "calibrated hk ipo champion not found"})
		return
	}
	c.JSON(http.StatusOK, hkipoCalibrationResponse{
		ModelID:    record.ID,
		ModelRole:  record.Role,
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

	bundle, err := h.resolveModelBundle(c, hkipoModelBundleOverrides{
		AllocationModelID:   c.Query("allocation_model_id"),
		SubscriptionModelID: c.Query("subscription_model_id"),
		ReturnModelID:       c.Query("return_model_id"),
		DecisionModelID:     c.Query("decision_model_id"),
		LegacyModelID:       c.Query("model_id"),
	})
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	params := bundle.Params
	if leverage, err := optionalFloat64Query(c, "financing_leverage"); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	} else if leverage > 0 {
		params.Config.FinancingLeverage = leverage
		params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	}
	params.Config.DisableLadderEvaluations = true
	params = applyHKIPOResearchCashCap(params, 1_000_000)

	ladderResults, _, err := loadAllocationLadderResultsFromFile(allocationLadderResultsPath())
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("load allocation ladder results: %v", err)})
		return
	}
	items := h.buildHKIPOPredictionViews(rows, params, buildActualAllocationRatesByStockLots(ladderResults))
	c.JSON(http.StatusOK, gin.H{
		"predictions": items,
		"note":        "expected_week1_return_pct uses a baseline decay from the day-1 expected return until a calibrated week-1 model is introduced",
	})
}

func (h *HKIPOResearchHandler) buildHKIPOPredictionViews(rows []store.HKIPOEvent, params hkipo.Params, actualAllocationRatesByStockLots map[string]map[int]float64) []hkipoPredictionView {
	items := make([]hkipoPredictionView, 0, len(rows))
	rowsByKey := make(map[string]store.HKIPOEvent, len(rows))
	for _, row := range rows {
		rowsByKey[hkipoEventKey(row.DecisionMS, row.StockCode)] = row
	}
	for _, batch := range rowsToBatchesWithActualAllocationRates(rows, actualAllocationRatesByStockLots) {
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
				NameZH:                            row.NameZH,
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
				AShareListed:                      row.AShareListed,
				AShareCode:                        row.AShareCode,
				ASharePriceCNY:                    row.ASharePriceCNY,
				HAPremiumPct:                      row.HAPremiumPct,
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
				ApplicationLotTiers:               hkipo.NormalizeApplicationLotTiersWithSource(candidate.ApplicationLotTiers, candidate.ApplicationLotTiersSource),
				ApplicationLotTiersSource:         candidate.ApplicationLotTiersSource,
				AllocationRate:                    intent.AllocationRate,
				ExpectedCashROI:                   intent.ExpectedCashROI,
				ExpectedNetHKD:                    intent.ExpectedNetHKD,
				ExpectedDay1ReturnPct:             intent.ExpectedReturnPct,
				ReturnRankingReturnPct:            metadataFloat(intent.Metadata, "return_r44_r41_score_return"),
				ReturnModelVersion:                metadataString(intent.Metadata, "return_model_version"),
				ReturnAlphaComponents:             metadataStringList(intent.Metadata, "return_r44_components"),
				ReturnBreakRiskScore:              metadataFloat(intent.Metadata, "return_r44_break_risk_score"),
				ReturnTailUpsideScore:             metadataFloat(intent.Metadata, "return_r44_tail_upside_score"),
				ReturnHAPremiumCap:                metadataFloat(intent.Metadata, "return_ha_premium_cap"),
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
	return items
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
	} else {
		query = query.Where("(listing_ms = 0 OR listing_ms >= ?)", hkipoResearchDefaultListingFromMS)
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
	rows, err := h.loadResultRowsWithRangeContext(c.Request.Context(), fromMS, toMS, limit)
	if err != nil {
		return nil, err
	}
	if stockCode := strings.TrimSpace(c.Query("stock_code")); stockCode != "" {
		filtered := make([]store.HKIPOEvent, 0, len(rows))
		for _, row := range rows {
			if row.StockCode == stockCode {
				filtered = append(filtered, row)
			}
		}
		return filtered, nil
	}
	return rows, nil
}

func (h *HKIPOResearchHandler) loadResultRowsWithRangeContext(ctx context.Context, fromMS, toMS int64, limit int) ([]store.HKIPOEvent, error) {
	query := h.db.WithContext(ctx).
		Model(&store.HKIPOEvent{}).
		Where("listing_ms > 0").
		Where("(actual_exit_return_pct <> 0 OR actual_week1_return_pct <> 0 OR actual_allocation_rate <> 0 OR actual_cost_pct <> 0)")
	if fromMS > 0 {
		query = query.Where("decision_ms >= ?", fromMS)
	} else {
		query = query.Where("listing_ms >= ?", hkipoResearchDefaultListingFromMS)
	}
	if toMS > 0 {
		query = query.Where("decision_ms <= ?", toMS)
	}

	var rows []store.HKIPOEvent
	if err := query.Order("decision_ms ASC, stock_code ASC").Limit(limit).Find(&rows).Error; err != nil {
		return nil, fmt.Errorf("load hk ipo result events: %w", err)
	}
	return rows, nil
}

func (h *HKIPOResearchHandler) loadLiveComparisonRows(c *gin.Context, limit int) ([]store.HKIPOEvent, error) {
	var decisionMS []int64
	decisionLimit := limit * 8
	if decisionLimit < limit {
		decisionLimit = limit
	}
	if decisionLimit > 100 {
		decisionLimit = 100
	}
	if err := h.db.WithContext(c.Request.Context()).
		Model(&store.HKIPOEvent{}).
		Where("decision_ms > 0").
		Group("decision_ms").
		Order("decision_ms DESC").
		Limit(decisionLimit).
		Pluck("decision_ms", &decisionMS).Error; err != nil {
		return nil, fmt.Errorf("load hk ipo live comparison batches: %w", err)
	}
	if len(decisionMS) == 0 {
		return []store.HKIPOEvent{}, nil
	}

	var rows []store.HKIPOEvent
	if err := h.db.WithContext(c.Request.Context()).
		Model(&store.HKIPOEvent{}).
		Where("decision_ms IN ?", decisionMS).
		Order("decision_ms DESC, listing_ms ASC, stock_code ASC").
		Find(&rows).Error; err != nil {
		return nil, fmt.Errorf("load hk ipo live comparison rows: %w", err)
	}
	rowBatches := groupLiveComparisonRows(rows)
	if len(rowBatches) <= limit {
		return rows, nil
	}
	limited := make([]store.HKIPOEvent, 0)
	for _, batch := range rowBatches[:limit] {
		limited = append(limited, batch...)
	}
	return limited, nil
}

func (h *HKIPOResearchHandler) loadUnlistedPublicMultipleInputs(ctx context.Context, rows []store.HKIPOEvent) (map[string]store.HKIPOUnlistedSubscription, error) {
	if len(rows) == 0 {
		return map[string]store.HKIPOUnlistedSubscription{}, nil
	}
	decisionMS := make([]int64, 0, len(rows))
	seenDecision := make(map[int64]bool)
	for _, row := range rows {
		if !seenDecision[row.DecisionMS] {
			decisionMS = append(decisionMS, row.DecisionMS)
			seenDecision[row.DecisionMS] = true
		}
	}
	var records []store.HKIPOUnlistedSubscription
	if err := h.db.WithContext(ctx).
		Model(&store.HKIPOUnlistedSubscription{}).
		Where("decision_ms IN ?", decisionMS).
		Find(&records).Error; err != nil {
		return nil, fmt.Errorf("load unlisted public multiple inputs: %w", err)
	}
	out := make(map[string]store.HKIPOUnlistedSubscription, len(records))
	for _, record := range records {
		out[normalizeStockCode(record.StockCode)] = record
	}
	return out, nil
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

func (h *HKIPOResearchHandler) loadSubscriptionHistorySamples(c *gin.Context, asOfDateMS int64) ([]hkipo.CalibrationSample, error) {
	var rows []store.HKIPOEvent
	if err := h.db.WithContext(c.Request.Context()).
		Model(&store.HKIPOEvent{}).
		Where("listing_ms > 0 AND listing_ms < ?", asOfDateMS).
		Where("public_subscription_multiple > 0").
		Order("decision_ms ASC, stock_code ASC").
		Limit(5000).
		Find(&rows).Error; err != nil {
		return nil, fmt.Errorf("load hk ipo subscription history rows: %w", err)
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

func (h *HKIPOResearchHandler) buildLiveComparisonBatches(rows []store.HKIPOEvent, genes []store.GeneRecord, bundle hkipoModelBundle, startingCashHKD, financingLeverage float64, calibrationSamples []hkipo.AllocationCalibrationSample, sponsorSamples []hkipo.CalibrationSample, subscriptionSamples []hkipo.CalibrationSample, publicMultipleOverrides map[string]float64, persistedPublicMultiples map[string]store.HKIPOUnlistedSubscription, aTailHistory []hkipo.ATailAdvantageObservation, includeModelPlans bool) []hkipoLiveComparisonBatchView {
	displayParams := bundle.Params
	rowBatches := groupLiveComparisonRows(rows)
	batches := make([]hkipoLiveComparisonBatchView, 0, len(rowBatches))
	for _, batchRows := range rowBatches {
		candidates := make([]hkipo.CandidateSnapshot, 0, len(batchRows))
		candidateViews := make([]hkipoLiveCandidateView, 0, len(batchRows))
		var decisionMS int64
		var listingFromMS int64
		var listingToMS int64
		for _, row := range batchRows {
			if row.DecisionMS > decisionMS {
				decisionMS = row.DecisionMS
			}
			candidate := decisionTimeCandidate(row)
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
		candidates = hkipo.EnrichCandidatesWithSubscriptionHistory(candidates, subscriptionSamples)
		candidates = hkipo.ApplySubscriptionMultipleForecasts(candidates, displayParams)
		modelForecasts := make([]hkipo.CandidateSnapshot, len(candidates))
		copy(modelForecasts, candidates)
		for i := range candidates {
			code := normalizeStockCode(candidates[i].StockCode)
			if value, ok := publicMultipleOverrides[code]; ok && value > 0 {
				candidates[i].PublicSubscriptionMultiple = value
				continue
			}
			if candidates[i].PublicSubscriptionMultiple <= 0 && modelForecasts[i].PublicSubscriptionMultiple > 0 {
				candidates[i].PublicSubscriptionMultiple = modelForecasts[i].PublicSubscriptionMultiple
			}
		}
		candidates = hkipo.EnrichBatchCandidateFeatures(candidates)
		for i, row := range batchRows {
			candidateViews = append(candidateViews, rowToLiveCandidateView(row, candidates[i], modelForecasts[i], persistedPublicMultiples[normalizeStockCode(row.StockCode)]))
		}
		batches = append(batches, hkipoLiveComparisonBatchView{
			ID:            liveComparisonBatchID(decisionMS, listingFromMS, listingToMS),
			DecisionMS:    decisionMS,
			ListingFromMS: listingFromMS,
			ListingToMS:   listingToMS,
			Candidates:    candidateViews,
			Plans:         h.buildLiveComparisonPlans(candidates, genes, bundle, startingCashHKD, financingLeverage, aTailHistory, includeModelPlans),
		})
	}
	return batches
}

func groupLiveComparisonRows(rows []store.HKIPOEvent) [][]store.HKIPOEvent {
	if len(rows) == 0 {
		return nil
	}
	sortedRows := append([]store.HKIPOEvent(nil), rows...)
	sort.SliceStable(sortedRows, func(i, j int) bool {
		leftKey := liveComparisonBatchSortMS(sortedRows[i])
		rightKey := liveComparisonBatchSortMS(sortedRows[j])
		if leftKey != rightKey {
			return leftKey < rightKey
		}
		if sortedRows[i].ListingMS != sortedRows[j].ListingMS {
			return sortedRows[i].ListingMS < sortedRows[j].ListingMS
		}
		if sortedRows[i].DecisionMS != sortedRows[j].DecisionMS {
			return sortedRows[i].DecisionMS < sortedRows[j].DecisionMS
		}
		return normalizeStockCode(sortedRows[i].StockCode) < normalizeStockCode(sortedRows[j].StockCode)
	})

	ascendingBatches := make([][]store.HKIPOEvent, 0)
	var current []store.HKIPOEvent
	var previousKey int64
	for _, row := range sortedRows {
		key := liveComparisonBatchSortMS(row)
		if len(current) > 0 && key-previousKey > hkipoLiveComparisonBatchWindowMS {
			ascendingBatches = append(ascendingBatches, current)
			current = nil
		}
		current = append(current, row)
		previousKey = key
	}
	if len(current) > 0 {
		ascendingBatches = append(ascendingBatches, current)
	}

	out := make([][]store.HKIPOEvent, 0, len(ascendingBatches))
	for i := len(ascendingBatches) - 1; i >= 0; i-- {
		out = append(out, ascendingBatches[i])
	}
	return out
}

func liveComparisonBatchSortMS(row store.HKIPOEvent) int64 {
	if row.ListingMS > 0 {
		return row.ListingMS
	}
	return row.DecisionMS
}

func liveComparisonBatchID(decisionMS, listingFromMS, listingToMS int64) string {
	if listingFromMS > 0 && listingToMS > 0 {
		return fmt.Sprintf("%d-%d-%d", listingFromMS, listingToMS, decisionMS)
	}
	return fmt.Sprintf("%d", decisionMS)
}

func (h *HKIPOResearchHandler) buildLiveComparisonPlans(candidates []hkipo.CandidateSnapshot, genes []store.GeneRecord, bundle hkipoModelBundle, startingCashHKD, financingLeverage float64, aTailHistory []hkipo.ATailAdvantageObservation, includeModelPlans bool) []hkipoLiveComparisonPlanView {
	if len(candidates) == 0 {
		return nil
	}
	baselineParams := bundle.Params
	baselineParams.Config.FinancingLeverage = financingLeverage
	baselineParams.Config.ApplicationPolicy = hkipo.ApplicationPolicyAll
	baselineParams.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	baselineParams.Config.MaxCashPctPerIPO = 1
	baselineParams.Config.MaxLossProbability = 1
	baselineParams.Config.MinExpectedNetPct = -1
	baselineParams = applyHKIPOResearchCashCap(baselineParams, startingCashHKD)
	plans := []hkipoLiveComparisonPlanView{
		h.buildLiveComparisonPlan("baseline_equal", "Baseline 平分全申购", "baseline", "", candidates, startingCashHKD, baselineParams, aTailHistory),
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
			aTailHistory,
		))
	}
	modelParams := bundle.Params
	modelParams.Config.FinancingLeverage = financingLeverage
	modelParams.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	modelParams = applyHKIPOResearchCashCap(modelParams, startingCashHKD)
	bundleView := bundle.view()
	bundleIsChampion := hkipoModelBundleIsChampion(bundle)
	bundlePlanName := "当前模型组合"
	if bundleIsChampion {
		bundlePlanName = "当前 Champion 组合"
	}
	plan := h.buildLiveComparisonPlan("champion_bundle", bundlePlanName, "model_bundle", "", candidates, startingCashHKD, modelParams, aTailHistory)
	plan.AllocationModel = bundleView.AllocationModelID
	plan.SubscriptionModel = bundleView.SubscriptionModelID
	plan.ReturnModel = bundleView.ReturnModelID
	plan.DecisionModel = bundleView.DecisionModelID
	plan.ModelBundle = &bundleView
	plan.IsChampion = bundleIsChampion
	plans = append(plans, plan)
	if !includeModelPlans {
		return plans
	}
	for _, gene := range genes {
		modelType := hkipoGeneModelType(gene)
		if modelType == "" {
			continue
		}
		componentBundle, err := h.bundleWithComponentOverride(bundle, gene)
		if err != nil {
			continue
		}
		params := componentBundle.Params
		params.Config.FinancingLeverage = financingLeverage
		params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
		params = applyHKIPOResearchCashCap(params, startingCashHKD)
		modelID := fmt.Sprintf("gene:%d", gene.ID)
		componentBundleView := componentBundle.view()
		plan := h.buildLiveComparisonPlan(modelID, modelNameForRole(gene, gene.Role, modelType), "model", modelID, candidates, startingCashHKD, params, aTailHistory)
		plan.Role = gene.Role
		plan.IsChampion = gene.Role == store.GeneRoleChampion
		plan.AllocationModel = componentBundleView.AllocationModelID
		plan.SubscriptionModel = componentBundleView.SubscriptionModelID
		plan.ReturnModel = componentBundleView.ReturnModelID
		plan.DecisionModel = componentBundleView.DecisionModelID
		plan.ModelBundle = &componentBundleView
		plans = append(plans, plan)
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
		if gene.Role != store.GeneRoleChallenger {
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

func (h *HKIPOResearchHandler) buildLiveComparisonPlan(id, name, kind, modelID string, candidates []hkipo.CandidateSnapshot, startingCashHKD float64, params hkipo.Params, aTailHistory []hkipo.ATailAdvantageObservation) hkipoLiveComparisonPlanView {
	output := hkipo.Step(hkipo.Input{
		NowMS:            time.Now().UTC().UnixMilli(),
		AvailableCashHKD: startingCashHKD,
		Candidates:       candidates,
	}, params)

	nameByCode := make(map[string]string, len(candidates))
	nameZHByCode := make(map[string]string, len(candidates))
	aTailByCode := make(map[string]hkipo.ATailAdvantagePrediction, len(candidates))
	candidateByCode := make(map[string]hkipo.CandidateSnapshot, len(candidates))
	for _, candidate := range candidates {
		nameByCode[candidate.StockCode] = candidate.Name
		nameZHByCode[candidate.StockCode] = candidate.NameZH
		candidateByCode[normalizeStockCode(candidate.StockCode)] = candidate
		if prediction, ok := hkipo.PredictATailAdvantageForCandidate(candidate, aTailHistory); ok && prediction.PredictedAdvantage {
			aTailByCode[normalizeStockCode(candidate.StockCode)] = prediction
		}
	}

	legs := make([]hkipoLivePlanLegView, 0, len(output.Subscriptions))
	for _, intent := range output.Subscriptions {
		leg := hkipoLivePlanLegView{
			StockCode:                         intent.StockCode,
			Name:                              nameByCode[intent.StockCode],
			NameZH:                            nameZHByCode[intent.StockCode],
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
			ReturnRankingReturnPct:            metadataFloat(intent.Metadata, "return_r44_r41_score_return"),
			ReturnModelVersion:                metadataString(intent.Metadata, "return_model_version"),
			ReturnAlphaComponents:             metadataStringList(intent.Metadata, "return_r44_components"),
			ReturnBreakRiskScore:              metadataFloat(intent.Metadata, "return_r44_break_risk_score"),
			ReturnTailUpsideScore:             metadataFloat(intent.Metadata, "return_r44_tail_upside_score"),
			ReturnHAPremiumCap:                metadataFloat(intent.Metadata, "return_ha_premium_cap"),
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
		}
		if prediction, ok := aTailByCode[normalizeStockCode(intent.StockCode)]; ok {
			leg.ATailBHeadSignal = "甲尾可能优于乙头"
			leg.ATailBHeadProbability = prediction.Probability
			leg.ATailBHeadPredictedLotsRatio = prediction.PredictedLotsRatio
			leg.ATailBHeadDecisionMinProbability = prediction.DecisionThreshold
			leg.ATailBHeadDecisionMaxProbability = prediction.DecisionMaxProbability
			leg.ATailBHeadDecisionLotsRatioGate = prediction.DecisionLotsRatioGate
			leg.ATailBHeadReason = prediction.Reason
		}
		if candidate, ok := candidateByCode[normalizeStockCode(intent.StockCode)]; ok {
			if prediction, ok := hkipo.PredictWeek1ContinuationForCandidate(candidate, intent.ExpectedReturnPct); ok {
				leg.Week1ContinuationSignal = prediction.Signal
				leg.Week1ContinuationProbability = prediction.Probability
				leg.Week1ContinuationDeltaPct = prediction.PredictedWeek1DeltaPct
				leg.Week1ContinuationReturnPct = prediction.PredictedWeek1ReturnPct
				expectedWeek1ReturnPct := prediction.PredictedWeek1ReturnPct
				leg.ExpectedWeek1ReturnPct = &expectedWeek1ReturnPct
				leg.Week1ContinuationConfidence = prediction.Confidence
				leg.Week1ContinuationModelVersion = prediction.ModelVersion
				leg.Week1ContinuationReason = prediction.Reason
			}
		}
		legs = append(legs, leg)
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
		if leg.Action != hkipo.ActionSubscribe {
			summary.SkipCount++
			continue
		}
		summary.SubscribeCount++
		summary.TotalApplicationHKD += leg.ApplicationAmountHKD
		summary.TotalCashRequiredHKD += leg.CashRequiredHKD
		summary.ExpectedNetHKD += leg.ExpectedNetHKD
		if leg.ApplicationAmountHKD > 0 {
			applicationWeight += leg.ApplicationAmountHKD
			weightedDay1Return += leg.ExpectedDay1ReturnPct * leg.ApplicationAmountHKD
			weightedLossProbability += leg.LossProbability * leg.ApplicationAmountHKD
		}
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
		NameZH:    strings.TrimSpace(candidate.NameZH),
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
		AShareListed:        candidate.AShareListed,
		AShareCode:          strings.TrimSpace(candidate.AShareCode),
		ASharePriceCNY:      candidate.ASharePriceCNY,
		HAPremiumPct:        candidate.HAPremiumPct,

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

func rowToUnlistedSubscriptionView(row store.HKIPOUnlistedSubscription) hkipoUnlistedSubscriptionView {
	var candidate hkipo.CandidateSnapshot
	if len(row.CandidateJSON) > 0 {
		_ = json.Unmarshal(row.CandidateJSON, &candidate)
	}
	var prediction hkipoPredictionView
	if len(row.PredictionJSON) > 0 {
		_ = json.Unmarshal(row.PredictionJSON, &prediction)
	}
	if candidate.NameZH == "" {
		candidate.NameZH = row.NameZH
	}
	if candidate.Name == "" {
		candidate.Name = row.Name
	}
	if prediction.NameZH == "" {
		prediction.NameZH = row.NameZH
	}
	if prediction.Name == "" {
		prediction.Name = row.Name
	}
	var bundle hkipoModelBundleView
	if len(row.ModelBundleJSON) > 0 {
		_ = json.Unmarshal(row.ModelBundleJSON, &bundle)
	}
	return hkipoUnlistedSubscriptionView{
		ID:                                  row.ID,
		StockCode:                           row.StockCode,
		Name:                                row.Name,
		NameZH:                              firstNonEmptyString(row.NameZH, candidate.NameZH, prediction.NameZH),
		Industry:                            row.Industry,
		Stage:                               row.Stage,
		Status:                              row.Status,
		DecisionMS:                          row.DecisionMS,
		ListingMS:                           row.ListingMS,
		DataAsOfMS:                          row.DataAsOfMS,
		Source:                              row.Source,
		Sponsors:                            row.Sponsors,
		OfferPriceHKD:                       row.OfferPriceHKD,
		BoardLotSize:                        row.BoardLotSize,
		Candidate:                           candidate,
		Prediction:                          prediction,
		ModelBundle:                         bundle,
		PredictedAction:                     row.PredictedAction,
		PredictedApplicationHKD:             row.PredictedApplicationHKD,
		PredictedApplicationLots:            row.PredictedApplicationLots,
		PredictedExpectedNetHKD:             row.PredictedExpectedNetHKD,
		PredictedDay1ReturnPct:              row.PredictedDay1ReturnPct,
		PredictedScore:                      row.PredictedScore,
		ModelPublicSubscriptionMultiple:     row.ModelPublicSubscriptionMultiple,
		ManualPublicSubscriptionMultiple:    row.ManualPublicSubscriptionMultiple,
		EffectivePublicSubscriptionMultiple: row.EffectivePublicSubscriptionMultiple,
		PublicSubscriptionMultipleSource:    row.PublicSubscriptionMultipleSource,
		ActualAllocationRate:                row.ActualAllocationRate,
		ActualExitReturnPct:                 row.ActualExitReturnPct,
		ActualWeek1ReturnPct:                row.ActualWeek1ReturnPct,
		ActualCostPct:                       row.ActualCostPct,
		CreatedAt:                           row.CreatedAt,
		UpdatedAt:                           row.UpdatedAt,
		FirstPredictedAt:                    row.FirstPredictedAt,
		LastPredictedAt:                     row.LastPredictedAt,
		ListedAt:                            row.ListedAt,
		ResultUpdatedAt:                     row.ResultUpdatedAt,
	}
}

func rowToLiveCandidateView(row store.HKIPOEvent, candidate hkipo.CandidateSnapshot, modelForecast hkipo.CandidateSnapshot, unlisted store.HKIPOUnlistedSubscription) hkipoLiveCandidateView {
	modelPublicMultiple := modelForecast.PublicSubscriptionMultiple
	if modelPublicMultiple <= 0 {
		modelPublicMultiple = unlisted.ModelPublicSubscriptionMultiple
	}
	manualPublicMultiple := unlisted.ManualPublicSubscriptionMultiple
	effectivePublicMultiple := candidate.PublicSubscriptionMultiple
	publicMultipleSource := unlisted.PublicSubscriptionMultipleSource
	if manualPublicMultiple > 0 {
		publicMultipleSource = hkipoPublicMultipleSourceManual
	} else if row.PublicSubscriptionMultiple > 0 {
		publicMultipleSource = hkipoPublicMultipleSourceActual
	} else if modelPublicMultiple > 0 {
		publicMultipleSource = hkipoPublicMultipleSourceForecast
	}
	return hkipoLiveCandidateView{
		DecisionMS:                         row.DecisionMS,
		ListingMS:                          row.ListingMS,
		StockCode:                          row.StockCode,
		Name:                               row.Name,
		NameZH:                             firstNonEmptyString(row.NameZH, candidate.NameZH, unlisted.NameZH),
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
		AShareListed:                       row.AShareListed,
		AShareCode:                         row.AShareCode,
		ASharePriceCNY:                     row.ASharePriceCNY,
		HAPremiumPct:                       row.HAPremiumPct,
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
		MarginSubscriptionMultiple:         row.MarginSubscriptionMultiple,
		PublicSubscriptionMultiple:         candidate.PublicSubscriptionMultiple,
		InternationalSubscriptionMultiple:  row.InternationalSubscriptionMultiple,
		OneLotSuccessRate:                  row.OneLotSuccessRate,
		ForecastMarginSubscriptionMultiple: modelForecast.MarginSubscriptionMultiple,
		ForecastPublicSubscriptionMultiple: modelForecast.PublicSubscriptionMultiple,
		ForecastInternationalSubscriptionMultiple: modelForecast.InternationalSubscriptionMultiple,
		ForecastOneLotSuccessRate:                 modelForecast.OneLotSuccessRate,
		ModelPublicSubscriptionMultiple:           modelPublicMultiple,
		ManualPublicSubscriptionMultiple:          manualPublicMultiple,
		EffectivePublicSubscriptionMultiple:       effectivePublicMultiple,
		PublicSubscriptionMultipleSource:          publicMultipleSource,
		RecentIPOAvgReturn:                        row.RecentIPOAvgReturn,
		RecentIPOWinRate:                          row.RecentIPOWinRate,
		RecentIPOBreakRate:                        row.RecentIPOBreakRate,
		RecentIPOMomentum:                         row.RecentIPOMomentum,
		RecentIPOReturnVolatility:                 row.RecentIPOReturnVolatility,
		RecentIPOCount30D:                         row.RecentIPOCount30D,
		RecentPublicDemandPoolHKD:                 candidate.RecentPublicDemandPoolHKD,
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
		ActualAllocationRate:                      row.ActualAllocationRate,
		ActualDay1ReturnPct:                       row.ActualExitReturnPct,
		ActualWeek1ReturnPct:                      row.ActualWeek1ReturnPct,
		ActualCostPct:                             row.ActualCostPct,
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
		NameZH:    row.NameZH,
		Industry:  row.Industry,
		Stage:     row.Stage,
		Sponsors:  row.Sponsors,

		OfferPriceHKD:             row.OfferPriceHKD,
		BoardLotSize:              row.BoardLotSize,
		DaysLocked:                row.DaysLocked,
		DecisionMS:                row.DecisionMS,
		ListingMS:                 row.ListingMS,
		ApplicationLotTiers:       decodeApplicationLotTiers(row.ApplicationLotTiersJSON, row.ApplicationLotTiersSource),
		ApplicationLotTiersSource: row.ApplicationLotTiersSource,

		OfferSizeHKD:        row.OfferSizeHKD,
		MarketCapHKD:        row.MarketCapHKD,
		OfferToMarketCapPct: row.OfferToMarketCapPct,
		PublicOfferPct:      row.PublicOfferPct,
		CornerstonePct:      row.CornerstonePct,
		OldSharePct:         row.OldSharePct,
		AShareListed:        row.AShareListed,
		AShareCode:          row.AShareCode,
		ASharePriceCNY:      row.ASharePriceCNY,
		HAPremiumPct:        row.HAPremiumPct,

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
		candidate = withOfficialApplicationLotTiers(
			candidate,
			actualAllocationRatesByStockLots[normalizeStockCode(row.StockCode)],
		)
		actualAllocationRatesByLots := alignActualAllocationRatesToApplicationTiers(
			actualAllocationRatesByStockLots[normalizeStockCode(row.StockCode)],
			candidate.ApplicationLotTiers,
			candidate.ApplicationLotTiersSource,
		)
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

func withOfficialApplicationLotTiers(candidate hkipo.CandidateSnapshot, ratesByResultLots map[int]float64) hkipo.CandidateSnapshot {
	if !shouldUseOfficialApplicationLotTiers(candidate) || len(ratesByResultLots) == 0 {
		return candidate
	}
	tiers := make([]int, 0, len(ratesByResultLots))
	for lots, rate := range ratesByResultLots {
		if lots > 0 && rate > 0 {
			tiers = append(tiers, lots)
		}
	}
	tiers = hkipo.NormalizeApplicationLotTiersWithSource(tiers, hkipo.ApplicationLotTiersSourceOfficialAllotment)
	if len(tiers) == 0 {
		return candidate
	}
	candidate.ApplicationLotTiers = tiers
	candidate.ApplicationLotTiersSource = hkipo.ApplicationLotTiersSourceOfficialAllotment
	return candidate
}

func shouldUseOfficialApplicationLotTiers(candidate hkipo.CandidateSnapshot) bool {
	if len(candidate.ApplicationLotTiers) == 0 {
		return true
	}
	switch strings.TrimSpace(candidate.ApplicationLotTiersSource) {
	case "", hkipo.ApplicationLotTiersSourceDerivedPublicOfferCap:
		return true
	default:
		return false
	}
}

func applyHKIPOResearchCashCap(params hkipo.Params, cashHKD float64) hkipo.Params {
	if cashHKD <= 0 {
		return params
	}
	if params.Config.MaxCashPctPerIPO > 1 {
		params.Config.MaxCashPctPerIPO = 1
	}
	leverage := params.Config.FinancingLeverage
	if leverage <= 0 {
		leverage = hkipo.DefaultParams().Config.FinancingLeverage
	}
	capHKD := cashHKD * leverage
	if capHKD <= 0 {
		return params
	}
	if params.Config.MaxApplicationHKD <= 0 || params.Config.MaxApplicationHKD > capHKD {
		params.Config.MaxApplicationHKD = capHKD
	}
	return params
}

func alignActualAllocationRatesToApplicationTiers(ratesByResultLots map[int]float64, applicationLotTiers []int, applicationLotTiersSource string) map[int]float64 {
	if len(ratesByResultLots) == 0 {
		return nil
	}
	applicationTiers := hkipo.NormalizeApplicationLotTiersWithSource(applicationLotTiers, applicationLotTiersSource)
	if len(applicationTiers) == 0 {
		out := make(map[int]float64, len(ratesByResultLots))
		for lots, rate := range ratesByResultLots {
			if lots > 0 && rate > 0 {
				out[lots] = rate
			}
		}
		return out
	}
	sumByTier := make(map[int]float64, len(applicationTiers))
	countByTier := make(map[int]int, len(applicationTiers))
	for resultLots, rate := range ratesByResultLots {
		if resultLots <= 0 || rate <= 0 {
			continue
		}
		targetLots := nearestApplicationTier(resultLots, applicationTiers)
		if targetLots <= 0 {
			continue
		}
		sumByTier[targetLots] += rate
		countByTier[targetLots]++
	}
	out := make(map[int]float64, len(sumByTier))
	for lots, sum := range sumByTier {
		if count := countByTier[lots]; count > 0 {
			out[lots] = sum / float64(count)
		}
	}
	return out
}

func nearestApplicationTier(resultLots int, applicationTiers []int) int {
	best := 0
	bestDistance := 0
	for _, tier := range applicationTiers {
		if tier <= 0 {
			continue
		}
		distance := tier - resultLots
		if distance < 0 {
			distance = -distance
		}
		if best == 0 || distance < bestDistance || (distance == bestDistance && tier < best) {
			best = tier
			bestDistance = distance
		}
	}
	return best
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

func metadataFloat(metadata map[string]any, key string) float64 {
	value, ok := metadata[key]
	if !ok {
		return 0
	}
	switch typed := value.(type) {
	case float64:
		return typed
	case float32:
		return float64(typed)
	case int:
		return float64(typed)
	case int64:
		return float64(typed)
	default:
		return 0
	}
}

func metadataString(metadata map[string]any, key string) string {
	value, ok := metadata[key]
	if !ok {
		return ""
	}
	typed, ok := value.(string)
	if !ok {
		return ""
	}
	return typed
}

func metadataStringList(metadata map[string]any, key string) string {
	value, ok := metadata[key]
	if !ok {
		return ""
	}
	switch typed := value.(type) {
	case []string:
		return strings.Join(typed, ",")
	case []any:
		parts := make([]string, 0, len(typed))
		for _, item := range typed {
			if part, ok := item.(string); ok && strings.TrimSpace(part) != "" {
				parts = append(parts, part)
			}
		}
		return strings.Join(parts, ",")
	default:
		return ""
	}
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

func rowsToAllocationReturnSamples(rows []store.HKIPOEvent) []hkipo.AllocationEvaluationReturnSample {
	samples := make([]hkipo.AllocationEvaluationReturnSample, 0, len(rows))
	for _, row := range rows {
		if row.StockCode == "" || row.ListingMS <= 0 {
			continue
		}
		samples = append(samples, hkipo.AllocationEvaluationReturnSample{
			StockCode:     row.StockCode,
			Day1ReturnPct: row.ActualExitReturnPct,
			ListingDate:   time.UnixMilli(row.ListingMS).UTC(),
			Source:        row.Source,
		})
	}
	return samples
}

func (h *HKIPOResearchHandler) loadChampionCalibration(c *gin.Context) (store.GeneRecord, hkipo.CalibrationReport, hkipo.Params, bool) {
	if err := h.ensureHKIPOModelComponents(c.Request.Context()); err != nil {
		_ = c.Error(err)
		return store.GeneRecord{}, hkipo.CalibrationReport{}, hkipo.DefaultParams(), false
	}
	var gene store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ? AND model_type = ? AND role = ?", hkipo.StrategyID, hkipoModelTypeReturn, store.GeneRoleChampion).
		Order("activated_at DESC, id DESC").
		First(&gene).Error; err != nil {
		if !errors.Is(err, gorm.ErrRecordNotFound) {
			_ = c.Error(err)
		}
		return store.GeneRecord{}, hkipo.CalibrationReport{}, hkipo.DefaultParams(), false
	}
	return decodeChampionGene(c, gene)
}

func decodeChampionGene(c *gin.Context, gene store.GeneRecord) (store.GeneRecord, hkipo.CalibrationReport, hkipo.Params, bool) {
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

type hkipoModelBundleOverrides struct {
	AllocationModelID   string
	SubscriptionModelID string
	ReturnModelID       string
	DecisionModelID     string
	LegacyModelID       string
}

type hkipoModelComponent struct {
	ModelType string
	Gene      *store.GeneRecord
	Params    hkipo.Params
}

type hkipoModelBundle struct {
	Allocation   hkipoModelComponent
	Subscription hkipoModelComponent
	Return       hkipoModelComponent
	Decision     hkipoModelComponent
	Params       hkipo.Params
}

func (bundle hkipoModelBundle) components() []hkipoModelView {
	return []hkipoModelView{
		bundle.Allocation.view(),
		bundle.Subscription.view(),
		bundle.Return.view(),
		bundle.Decision.view(),
	}
}

func (bundle hkipoModelBundle) view() hkipoModelBundleView {
	components := bundle.components()
	return hkipoModelBundleView{
		AllocationModelID:   components[0].ID,
		SubscriptionModelID: components[1].ID,
		ReturnModelID:       components[2].ID,
		DecisionModelID:     components[3].ID,
		Allocation:          components[0],
		Subscription:        components[1],
		Return:              components[2],
		Decision:            components[3],
		ParamPack:           bundle.Params,
		Components:          components,
	}
}

func hkipoModelBundleIsChampion(bundle hkipoModelBundle) bool {
	return hkipoModelComponentIsChampion(bundle.Allocation) &&
		hkipoModelComponentIsChampion(bundle.Subscription) &&
		hkipoModelComponentIsChampion(bundle.Return) &&
		hkipoModelComponentIsChampion(bundle.Decision)
}

func hkipoModelComponentIsChampion(component hkipoModelComponent) bool {
	return component.Gene != nil && component.Gene.Role == store.GeneRoleChampion
}

func (component hkipoModelComponent) view() hkipoModelView {
	if component.Gene == nil {
		return baselineHKIPOModelView(component.ModelType)
	}
	return geneToHKIPOModelView(*component.Gene)
}

func (h *HKIPOResearchHandler) resolveModelBundle(c *gin.Context, overrides hkipoModelBundleOverrides) (*hkipoModelBundle, error) {
	if err := h.ensureHKIPOModelComponents(c.Request.Context()); err != nil {
		return nil, fmt.Errorf("ensure hk ipo model components: %w", err)
	}
	if strings.TrimSpace(overrides.LegacyModelID) != "" && strings.TrimSpace(overrides.DecisionModelID) == "" {
		overrides.DecisionModelID = "legacy:" + strings.TrimSpace(overrides.LegacyModelID)
	}
	allocation, err := h.resolveModelComponent(c, hkipoModelTypeAllocation, overrides.AllocationModelID)
	if err != nil {
		return nil, err
	}
	subscription, err := h.resolveModelComponent(c, hkipoModelTypeSubscription, overrides.SubscriptionModelID)
	if err != nil {
		return nil, err
	}
	returnModel, err := h.resolveModelComponent(c, hkipoModelTypeReturn, overrides.ReturnModelID)
	if err != nil {
		return nil, err
	}
	decision, err := h.resolveModelComponent(c, hkipoModelTypeDecision, overrides.DecisionModelID)
	if err != nil {
		return nil, err
	}
	params, err := composeHKIPOModelBundleParams(allocation, subscription, returnModel, decision)
	if err != nil {
		return nil, err
	}
	return &hkipoModelBundle{
		Allocation:   allocation,
		Subscription: subscription,
		Return:       returnModel,
		Decision:     decision,
		Params:       params,
	}, nil
}

func (h *HKIPOResearchHandler) resolveModelComponent(c *gin.Context, modelType, modelID string) (hkipoModelComponent, error) {
	modelID = strings.TrimSpace(modelID)
	legacyDecisionOverride := modelType == hkipoModelTypeDecision && strings.HasPrefix(modelID, "legacy:")
	if legacyDecisionOverride {
		modelID = strings.TrimPrefix(modelID, "legacy:")
	}
	if modelID == "" || modelID == "champion" {
		var gene store.GeneRecord
		if err := h.db.WithContext(c.Request.Context()).
			Where("strategy_id = ? AND model_type = ? AND role = ?", hkipo.StrategyID, modelType, store.GeneRoleChampion).
			Order("activated_at DESC, id DESC").
			First(&gene).Error; err != nil {
			if errors.Is(err, gorm.ErrRecordNotFound) {
				return hkipoModelComponent{ModelType: modelType, Params: baselineHKIPOComponentParams(modelType)}, nil
			}
			return hkipoModelComponent{}, fmt.Errorf("load hk ipo %s champion: %w", modelType, err)
		}
		return h.componentFromGene(gene, modelType)
	}
	if modelID == "baseline" {
		return hkipoModelComponent{ModelType: modelType, Params: baselineHKIPOComponentParams(modelType)}, nil
	}
	id, err := parseHKIPOGeneModelID(modelID)
	if err != nil {
		return hkipoModelComponent{}, err
	}
	var gene store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("id = ? AND strategy_id = ?", id, hkipo.StrategyID).
		First(&gene).Error; err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return hkipoModelComponent{}, fmt.Errorf("model_id not found")
		}
		return hkipoModelComponent{}, fmt.Errorf("load hk ipo model: %w", err)
	}
	if gene.ID <= hkipoRetiredModelCutoffID && gene.Role == store.GeneRoleRetired {
		return hkipoModelComponent{}, fmt.Errorf("model_id not found")
	}
	geneType := hkipoGeneModelType(gene)
	if geneType != modelType && !legacyDecisionOverride {
		return hkipoModelComponent{}, fmt.Errorf("model_id %s is %s, expected %s", modelID, geneType, modelType)
	}
	if legacyDecisionOverride {
		gene.ModelType = hkipoModelTypeDecision
	}
	return h.componentFromGene(gene, modelType)
}

func (h *HKIPOResearchHandler) componentFromGene(gene store.GeneRecord, modelType string) (hkipoModelComponent, error) {
	params, err := hkipo.DecodeParams(gene.ParamPack)
	if err != nil {
		return hkipoModelComponent{}, fmt.Errorf("decode hk ipo %s model: %w", modelType, err)
	}
	return hkipoModelComponent{ModelType: modelType, Gene: &gene, Params: params}, nil
}

func baselineHKIPOComponentParams(modelType string) hkipo.Params {
	params := hkipo.DefaultParams()
	if modelType == hkipoModelTypeDecision {
		params.Config.ApplicationPolicy = hkipo.ApplicationPolicyAll
		params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
		params.Config.FinancingLeverage = 10
		params.Config.MaxCashPctPerIPO = 1
		params.Config.MaxLossProbability = 1
		params.Config.MinExpectedNetPct = -1
	}
	return params
}

func (h *HKIPOResearchHandler) bundleWithComponentOverride(base hkipoModelBundle, gene store.GeneRecord) (hkipoModelBundle, error) {
	modelType := hkipoGeneModelType(gene)
	component, err := h.componentFromGene(gene, modelType)
	if err != nil {
		return hkipoModelBundle{}, err
	}
	next := base
	switch modelType {
	case hkipoModelTypeAllocation:
		next.Allocation = component
	case hkipoModelTypeSubscription:
		next.Subscription = component
	case hkipoModelTypeReturn:
		next.Return = component
	case hkipoModelTypeDecision:
		next.Decision = component
	default:
		return hkipoModelBundle{}, fmt.Errorf("unsupported hk ipo model_type %q", modelType)
	}
	params, err := composeHKIPOModelBundleParams(next.Allocation, next.Subscription, next.Return, next.Decision)
	if err != nil {
		return hkipoModelBundle{}, err
	}
	next.Params = params
	return next, nil
}

func composeHKIPOModelBundleParams(allocation, subscription, returnModel, decision hkipoModelComponent) (hkipo.Params, error) {
	params := hkipo.DefaultParams()
	params.Config = applyHKIPODecisionConfig(params.Config, decision.Params.Config)
	params.Config = applyHKIPOSubscriptionConfig(params.Config, subscription.Params.Config)
	params.Config = applyHKIPOReturnConfig(params.Config, returnModel.Params.Config)
	params.Config = applyHKIPOAllocationConfig(params.Config, allocation.Params.Config)
	return clampHKIPOParams(params)
}

func applyHKIPOSubscriptionConfig(base, subscription hkipo.ModelConfig) hkipo.ModelConfig {
	base.SubscriptionModelVersion = subscription.SubscriptionModelVersion
	base.SubscriptionTargetKind = subscription.SubscriptionTargetKind
	base.SubscriptionFeatureNames = copyStrings(subscription.SubscriptionFeatureNames)
	base.SubscriptionCoefficients = copyFloat64s(subscription.SubscriptionCoefficients)
	base.SubscriptionDefaultMultiple = subscription.SubscriptionDefaultMultiple
	base.SubscriptionBaselineQuantile = subscription.SubscriptionBaselineQuantile
	base.SubscriptionDemandTargetScaleHKD = subscription.SubscriptionDemandTargetScaleHKD
	base.SubscriptionTrainingWeighting = subscription.SubscriptionTrainingWeighting
	base.SubscriptionPredictionFloor = subscription.SubscriptionPredictionFloor
	base.SubscriptionPredictionCeiling = subscription.SubscriptionPredictionCeiling
	base.SubscriptionPredictionShrinkage = subscription.SubscriptionPredictionShrinkage
	base.SubscriptionEquilibriumStrength = subscription.SubscriptionEquilibriumStrength
	base.SubscriptionEquilibriumMinDamp = subscription.SubscriptionEquilibriumMinDamp
	base.SubscriptionEquilibriumTargetEV = subscription.SubscriptionEquilibriumTargetEV
	return base
}

func applyHKIPODecisionConfig(base, decision hkipo.ModelConfig) hkipo.ModelConfig {
	base.ApplicationPolicy = decision.ApplicationPolicy
	base.ExecutionMode = decision.ExecutionMode
	base.MinExpectedNetPct = decision.MinExpectedNetPct
	base.MaxLossProbability = decision.MaxLossProbability
	base.MaxCashPctPerIPO = decision.MaxCashPctPerIPO
	base.MaxApplicationHKD = decision.MaxApplicationHKD
	base.MinApplicationLots = decision.MinApplicationLots
	base.MaxApplicationLots = decision.MaxApplicationLots
	base.FinancingLeverage = decision.FinancingLeverage
	base.FixedApplicationFee = decision.FixedApplicationFee
	base.TailRiskPenalty = decision.TailRiskPenalty
	base.LiquidityPenaltyPct = decision.LiquidityPenaltyPct
	base.DisableLadderEvaluations = decision.DisableLadderEvaluations
	base.DefaultDaysLocked = decision.DefaultDaysLocked
	base.FundingWindowMaxGapDays = decision.FundingWindowMaxGapDays
	return base
}

func applyHKIPOReturnConfig(base, returnConfig hkipo.ModelConfig) hkipo.ModelConfig {
	base.ModelKind = returnConfig.ModelKind
	base.ReturnScalePct = returnConfig.ReturnScalePct
	base.ReturnIntercept = returnConfig.ReturnIntercept
	base.ReturnCalibrationIntercept = returnConfig.ReturnCalibrationIntercept
	base.ReturnCalibrationSlope = returnConfig.ReturnCalibrationSlope
	base.ReturnResidualP05 = returnConfig.ReturnResidualP05
	base.ReturnResidualP50 = returnConfig.ReturnResidualP50
	base.ReturnResidualP95 = returnConfig.ReturnResidualP95
	base.ReturnModelVersion = returnConfig.ReturnModelVersion
	base.ReturnEnabledModules = copyStrings(returnConfig.ReturnEnabledModules)
	base.ReturnDisabledModules = copyStrings(returnConfig.ReturnDisabledModules)
	base.ReturnFallbackChain = copyStrings(returnConfig.ReturnFallbackChain)
	base.ReturnAlphaWeight = returnConfig.ReturnAlphaWeight
	base.ReturnAlphaClip = returnConfig.ReturnAlphaClip
	base.DemandWeight = returnConfig.DemandWeight
	base.QualityWeight = returnConfig.QualityWeight
	base.MarketWeight = returnConfig.MarketWeight
	base.ValuationWeight = returnConfig.ValuationWeight
	base.LossIntercept = returnConfig.LossIntercept
	base.LossReturnWeight = returnConfig.LossReturnWeight
	base.LossBreakRateWeight = returnConfig.LossBreakRateWeight
	base.ReturnFeatureNames = copyStrings(returnConfig.ReturnFeatureNames)
	base.ReturnCoefficients = copyFloat64s(returnConfig.ReturnCoefficients)
	base.LossFeatureNames = copyStrings(returnConfig.LossFeatureNames)
	base.LossCoefficients = copyFloat64s(returnConfig.LossCoefficients)
	base.FeatureDefaults = copyFloat64Map(returnConfig.FeatureDefaults)
	return base
}

func applyHKIPOAllocationConfig(base, allocation hkipo.ModelConfig) hkipo.ModelConfig {
	if len(allocation.FeatureDefaults) > 0 {
		base.FeatureDefaults = copyFloat64Map(allocation.FeatureDefaults)
	}
	base.AllocationModelVersion = allocation.AllocationModelVersion
	base.AllocationProductionModel = allocation.AllocationProductionModel
	base.AllocationPrimaryMetric = allocation.AllocationPrimaryMetric
	return base
}

func clampHKIPOParams(params hkipo.Params) (hkipo.Params, error) {
	raw, err := hkipo.EncodeParams(params)
	if err != nil {
		return params, err
	}
	return hkipo.DecodeParams(raw)
}

func (h *HKIPOResearchHandler) loadHKIPOModelComponents(c *gin.Context) ([]hkipoModelView, error) {
	var genes []store.GeneRecord
	if err := h.db.WithContext(c.Request.Context()).
		Where("strategy_id = ?", hkipo.StrategyID).
		Where("(id > ? OR role IN ?)", hkipoRetiredModelCutoffID, []string{store.GeneRoleChampion, store.GeneRoleChallenger}).
		Order("model_type ASC, CASE WHEN role = 'champion' THEN 0 WHEN role = 'challenger' THEN 1 ELSE 2 END, activated_at DESC, id DESC").
		Limit(100).
		Find(&genes).Error; err != nil {
		return nil, fmt.Errorf("load hk ipo model components: %w", err)
	}
	components := make([]hkipoModelView, 0, len(genes)+len(hkipoModelTypes))
	for _, modelType := range hkipoModelTypes {
		components = append(components, baselineHKIPOModelView(modelType))
	}
	components = append(components, h.buildHKIPOModelViews(c.Request.Context(), genes)...)
	return components, nil
}

func (h *HKIPOResearchHandler) promoteHKIPOModelComponent(ctx context.Context, id uint) error {
	return h.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		if err := ensureHKIPOModelComponentsTx(tx); err != nil {
			return err
		}
		var target store.GeneRecord
		if err := tx.Where("id = ? AND strategy_id = ?", id, hkipo.StrategyID).First(&target).Error; err != nil {
			return err
		}
		modelType := hkipoGeneModelType(target)
		if !validHKIPOModelType(modelType) {
			return fmt.Errorf("unsupported hk ipo model_type %q", modelType)
		}
		if strings.Contains(target.SourceModels, "target:R44") && !strings.Contains(target.SourceModels, "runtime_guard_pass:true") {
			return fmt.Errorf("R44 runtime guard has not passed; refresh the R44 challenger before promotion")
		}
		if strings.Contains(target.SourceModels, "target:R48") && !strings.Contains(target.SourceModels, "runtime_guard_pass:true") {
			return fmt.Errorf("R48 runtime guard has not passed; refresh the R48 challenger before promotion")
		}
		now := time.Now().UTC()
		if err := tx.Model(&store.GeneRecord{}).
			Where("strategy_id = ? AND model_type = ? AND role = ? AND id <> ?", hkipo.StrategyID, modelType, store.GeneRoleChampion, target.ID).
			Updates(map[string]any{
				"role":         store.GeneRoleRetired,
				"activated_at": nil,
			}).Error; err != nil {
			return err
		}
		return tx.Model(&store.GeneRecord{}).
			Where("id = ? AND strategy_id = ?", target.ID, hkipo.StrategyID).
			Updates(map[string]any{
				"model_type":   modelType,
				"role":         store.GeneRoleChampion,
				"activated_at": &now,
			}).Error
	})
}

func (h *HKIPOResearchHandler) ensureHKIPOModelComponents(ctx context.Context) error {
	hkipoModelComponentsEnsureMu.Lock()
	defer hkipoModelComponentsEnsureMu.Unlock()
	return h.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		return ensureHKIPOModelComponentsTx(tx)
	})
}

func (h *HKIPOResearchHandler) buildHKIPOModelBundleView(ctx context.Context, bundle *hkipoModelBundle) hkipoModelBundleView {
	if bundle == nil {
		return hkipoModelBundleView{}
	}
	genes := make([]store.GeneRecord, 0, 3)
	if bundle.Allocation.Gene != nil {
		genes = append(genes, *bundle.Allocation.Gene)
	}
	if bundle.Subscription.Gene != nil {
		genes = append(genes, *bundle.Subscription.Gene)
	}
	if bundle.Return.Gene != nil {
		genes = append(genes, *bundle.Return.Gene)
	}
	if bundle.Decision.Gene != nil {
		genes = append(genes, *bundle.Decision.Gene)
	}
	viewsByID := make(map[uint]hkipoModelView, len(genes))
	for _, view := range h.buildHKIPOModelViews(ctx, genes) {
		id, err := parseHKIPOGeneModelID(view.ID)
		if err != nil {
			continue
		}
		viewsByID[id] = view
	}

	allocationView := baselineHKIPOModelView(bundle.Allocation.ModelType)
	if bundle.Allocation.Gene != nil {
		allocationView = viewsByID[bundle.Allocation.Gene.ID]
	}
	subscriptionView := baselineHKIPOModelView(bundle.Subscription.ModelType)
	if bundle.Subscription.Gene != nil {
		subscriptionView = viewsByID[bundle.Subscription.Gene.ID]
	}
	returnView := baselineHKIPOModelView(bundle.Return.ModelType)
	if bundle.Return.Gene != nil {
		returnView = viewsByID[bundle.Return.Gene.ID]
	}
	decisionView := baselineHKIPOModelView(bundle.Decision.ModelType)
	if bundle.Decision.Gene != nil {
		decisionView = viewsByID[bundle.Decision.Gene.ID]
	}
	components := []hkipoModelView{allocationView, subscriptionView, returnView, decisionView}
	var allGenes []store.GeneRecord
	if err := h.db.WithContext(ctx).
		Where("strategy_id = ?", hkipo.StrategyID).
		Where("(id > ? OR role IN ?)", hkipoRetiredModelCutoffID, []string{store.GeneRoleChampion, store.GeneRoleChallenger}).
		Order("CASE WHEN role = 'champion' THEN 0 WHEN role = 'challenger' THEN 1 ELSE 2 END, model_type ASC, activated_at DESC, id DESC").
		Find(&allGenes).Error; err == nil {
		components = make([]hkipoModelView, 0, len(allGenes)+len(hkipoModelTypes))
		for _, modelType := range hkipoModelTypes {
			components = append(components, baselineHKIPOModelView(modelType))
		}
		components = append(components, h.buildHKIPOModelViews(ctx, allGenes)...)
	}
	return hkipoModelBundleView{
		AllocationModelID:   allocationView.ID,
		SubscriptionModelID: subscriptionView.ID,
		ReturnModelID:       returnView.ID,
		DecisionModelID:     decisionView.ID,
		Allocation:          allocationView,
		Subscription:        subscriptionView,
		Return:              returnView,
		Decision:            decisionView,
		ParamPack:           bundle.Params,
		Components:          components,
	}
}

func (h *HKIPOResearchHandler) buildHKIPOModelViews(ctx context.Context, genes []store.GeneRecord) []hkipoModelView {
	views := make([]hkipoModelView, 0, len(genes))
	reportOverrides := h.hkipoModelReportOverrides(ctx, genes)
	for _, gene := range genes {
		views = append(views, geneToHKIPOModelViewWithReport(gene, reportOverrides[gene.ID]))
	}
	return views
}

func (h *HKIPOResearchHandler) hkipoModelReportOverrides(ctx context.Context, genes []store.GeneRecord) map[uint]*hkipo.CalibrationReport {
	missingReturnGenes := make([]store.GeneRecord, 0)
	missingAllocationGenes := make([]store.GeneRecord, 0)
	for _, gene := range genes {
		switch hkipoGeneModelType(gene) {
		case hkipoModelTypeReturn:
			if decodeCalibrationReport(gene.WindowScores) == nil {
				missingReturnGenes = append(missingReturnGenes, gene)
			}
		case hkipoModelTypeAllocation:
			if decodeCalibrationReport(gene.WindowScores) == nil {
				missingAllocationGenes = append(missingAllocationGenes, gene)
			}
		}
	}
	if len(missingReturnGenes) == 0 && len(missingAllocationGenes) == 0 {
		return map[uint]*hkipo.CalibrationReport{}
	}
	selectedReturnGene, hasReturnGene := pickHKIPOModelFallbackTarget(missingReturnGenes)
	selectedAllocationGene, hasAllocationGene := pickHKIPOModelFallbackTarget(missingAllocationGenes)

	overrides := make(map[uint]*hkipo.CalibrationReport, len(missingReturnGenes)+len(missingAllocationGenes))
	if hasReturnGene {
		if report := loadStaticHKIPOReturnReport(); report != nil {
			overrides[selectedReturnGene.ID] = report
		}
	}

	if hasAllocationGene {
		if report := loadStaticHKIPOAllocationReport(); report != nil {
			overrides[selectedAllocationGene.ID] = report
		}
	}

	return overrides
}

func pickHKIPOModelFallbackTarget(genes []store.GeneRecord) (store.GeneRecord, bool) {
	if len(genes) == 0 {
		return store.GeneRecord{}, false
	}
	for _, gene := range genes {
		if gene.Role == store.GeneRoleChampion {
			return gene, true
		}
	}
	return genes[0], true
}

func loadStaticHKIPOReturnReport() *hkipo.CalibrationReport {
	raw, err := readHKIPODataFile("return_model_evaluation_summary.json")
	if err != nil {
		return nil
	}
	var summary struct {
		SampleCount            int    `json:"sample_count"`
		ReturnPredictionSource string `json:"return_prediction_source"`
		CurrentModelMetrics    struct {
			Count             int     `json:"count"`
			ReturnRMSE        float64 `json:"return_rmse"`
			DirectionAccuracy float64 `json:"direction_accuracy"`
			BreakRecall       float64 `json:"break_recall"`
		} `json:"current_model_metrics"`
		RuleBaselineMetrics struct {
			ReturnRMSE        float64 `json:"return_rmse"`
			DirectionAccuracy float64 `json:"direction_accuracy"`
		} `json:"rule_baseline_metrics"`
	}
	if err := json.Unmarshal(raw, &summary); err != nil || summary.SampleCount == 0 {
		return nil
	}
	count := summary.CurrentModelMetrics.Count
	if count == 0 {
		count = summary.SampleCount
	}
	return &hkipo.CalibrationReport{
		ModelKind:         summary.ReturnPredictionSource,
		SampleCount:       summary.SampleCount,
		TestCount:         count,
		TestRMSE:          summary.CurrentModelMetrics.ReturnRMSE,
		TestDirectionRate: summary.CurrentModelMetrics.DirectionAccuracy,
		BreakAUC:          summary.CurrentModelMetrics.BreakRecall,
		BaselineRMSE:      summary.RuleBaselineMetrics.ReturnRMSE,
		BaselineDirection: summary.RuleBaselineMetrics.DirectionAccuracy,
	}
}

func loadStaticHKIPOAllocationReport() *hkipo.CalibrationReport {
	raw, err := readHKIPODataFile("allocation_calibration_evaluation_summary.json")
	if err != nil {
		return nil
	}
	var summary struct {
		EvaluatedRows               int     `json:"evaluated_rows"`
		TrainRowCount               int     `json:"train_row_count"`
		TestRowCount                int     `json:"test_row_count"`
		ActualProductionModel       string  `json:"actual_production_model"`
		ProductionVsRuleImprovement float64 `json:"production_vs_rule_improvement_pct"`
		ProductionModelMetrics      struct {
			RMSE                             float64 `json:"rmse"`
			MAE                              float64 `json:"mae"`
			ClippedMAPE20                    float64 `json:"clipped_mape_20"`
			AmountWeightedAbsError           float64 `json:"amount_weighted_abs_error"`
			AllocationProfitExposureErrorHKD float64 `json:"allocation_profit_exposure_error_hkd"`
			WorstDecileError                 float64 `json:"worst_decile_error"`
			CalibratedCount                  int     `json:"calibrated_count"`
			RuleFallbackCount                int     `json:"rule_fallback_count"`
		} `json:"production_model_metrics"`
		RuleOnlyMetrics struct {
			RMSE float64 `json:"rmse"`
		} `json:"rule_only_metrics"`
	}
	if err := json.Unmarshal(raw, &summary); err != nil || summary.EvaluatedRows == 0 {
		return nil
	}
	return &hkipo.CalibrationReport{
		ModelKind:                   summary.ActualProductionModel,
		SampleCount:                 summary.EvaluatedRows,
		TrainCount:                  summary.TrainRowCount,
		TestCount:                   summary.TestRowCount,
		AllocationRMSE:              summary.ProductionModelMetrics.RMSE,
		AllocationMAE:               summary.ProductionModelMetrics.MAE,
		AllocationClippedMAPE20:     summary.ProductionModelMetrics.ClippedMAPE20,
		AllocationAmountWeightedAbs: summary.ProductionModelMetrics.AmountWeightedAbsError,
		AllocationExposureErrorHKD:  summary.ProductionModelMetrics.AllocationProfitExposureErrorHKD,
		AllocationWorstDecileError:  summary.ProductionModelMetrics.WorstDecileError,
		AllocationBaselineRMSE:      summary.RuleOnlyMetrics.RMSE,
		AllocationVsRuleImprovePct:  summary.ProductionVsRuleImprovement,
		AllocationCalibratedCount:   summary.ProductionModelMetrics.CalibratedCount,
		AllocationRuleFallbackCount: summary.ProductionModelMetrics.RuleFallbackCount,
		AllocationProductionModel:   summary.ActualProductionModel,
		AllocationEvaluatedRows:     summary.EvaluatedRows,
	}
}

func readHKIPODataFile(name string) ([]byte, error) {
	candidates := []string{
		filepath.Join("data", "hkipo", name),
		filepath.Join("..", "..", "..", "data", "hkipo", name),
		filepath.Join("/app", "data", "hkipo", name),
	}
	var lastErr error
	for _, candidate := range candidates {
		raw, err := os.ReadFile(candidate)
		if err == nil {
			return raw, nil
		}
		lastErr = err
	}
	if lastErr == nil {
		lastErr = os.ErrNotExist
	}
	return nil, lastErr
}

func firstNonEmptyString(values ...string) string {
	for _, value := range values {
		if trimmed := strings.TrimSpace(value); trimmed != "" {
			return trimmed
		}
	}
	return ""
}

func ensureHKIPOModelComponentsTx(tx *gorm.DB) error {
	if err := splitLegacyHKIPOModelsTx(tx); err != nil {
		return err
	}
	if err := tx.Model(&store.GeneRecord{}).
		Where("strategy_id = ? AND model_type = ''", hkipo.StrategyID).
		Update("model_type", hkipoModelTypeDecision).Error; err != nil {
		return err
	}
	if err := bootstrapMissingHKIPOComponentTypesTx(tx); err != nil {
		return err
	}
	if err := backfillHKIPODecisionSourceRefsTx(tx); err != nil {
		return err
	}
	for _, modelType := range hkipoModelTypes {
		if err := ensureSingleHKIPOChampionForTypeTx(tx, modelType); err != nil {
			return err
		}
	}
	return nil
}

func splitLegacyHKIPOModelsTx(tx *gorm.DB) error {
	var legacyGenes []store.GeneRecord
	if err := tx.
		Where("strategy_id = ? AND model_type = ''", hkipo.StrategyID).
		Order("id ASC").
		Find(&legacyGenes).Error; err != nil {
		return err
	}
	for _, gene := range legacyGenes {
		allocationClone, err := createHKIPOComponentCloneTx(tx, gene, hkipoModelTypeAllocation)
		if err != nil {
			return err
		}
		returnClone, err := createHKIPOComponentCloneTx(tx, gene, hkipoModelTypeReturn)
		if err != nil {
			return err
		}
		if _, err := createHKIPOComponentCloneTx(tx, gene, hkipoModelTypeSubscription); err != nil {
			return err
		}
		if err := tx.Model(&store.GeneRecord{}).
			Where("id = ?", gene.ID).
			Update("source_models", formatDecisionSourceModels(allocationClone.ID, returnClone.ID)).Error; err != nil {
			return err
		}
	}
	return nil
}

func bootstrapMissingHKIPOComponentTypesTx(tx *gorm.DB) error {
	for _, modelType := range []string{hkipoModelTypeAllocation, hkipoModelTypeSubscription, hkipoModelTypeReturn} {
		var count int64
		if err := tx.Model(&store.GeneRecord{}).
			Where("strategy_id = ? AND model_type = ?", hkipo.StrategyID, modelType).
			Count(&count).Error; err != nil {
			return err
		}
		if count > 0 {
			continue
		}
		var decisionGenes []store.GeneRecord
		if err := tx.
			Where("strategy_id = ? AND model_type = ?", hkipo.StrategyID, hkipoModelTypeDecision).
			Where("(id > ? OR role IN ?)", hkipoRetiredModelCutoffID, []string{store.GeneRoleChampion, store.GeneRoleChallenger}).
			Order("id ASC").
			Find(&decisionGenes).Error; err != nil {
			return err
		}
		for _, gene := range decisionGenes {
			clone, err := createHKIPOComponentCloneTx(tx, gene, modelType)
			if err != nil {
				return err
			}
			if err := tx.Model(&store.GeneRecord{}).
				Where("id = ?", gene.ID).
				Update("source_models", mergeDecisionSourceModels(gene.SourceModels, modelType, clone.ID)).Error; err != nil {
				return err
			}
		}
	}
	return nil
}

func createHKIPOComponentCloneTx(tx *gorm.DB, source store.GeneRecord, modelType string) (store.GeneRecord, error) {
	clone := source
	clone.BaseModel = store.BaseModel{}
	clone.ModelType = modelType
	clone.SourceModels = ""
	if err := tx.Create(&clone).Error; err != nil {
		return store.GeneRecord{}, err
	}
	return clone, nil
}

func backfillHKIPODecisionSourceRefsTx(tx *gorm.DB) error {
	var genes []store.GeneRecord
	if err := tx.
		Where("strategy_id = ?", hkipo.StrategyID).
		Find(&genes).Error; err != nil {
		return err
	}
	allocationBySignature := map[string]store.GeneRecord{}
	returnBySignature := map[string]store.GeneRecord{}
	for _, gene := range genes {
		signature := hkipoGeneSignature(gene)
		switch hkipoGeneModelType(gene) {
		case hkipoModelTypeAllocation:
			allocationBySignature[signature] = preferLaterGene(allocationBySignature[signature], gene)
		case hkipoModelTypeReturn:
			returnBySignature[signature] = preferLaterGene(returnBySignature[signature], gene)
		}
	}
	for _, gene := range genes {
		if hkipoGeneModelType(gene) != hkipoModelTypeDecision {
			continue
		}
		allocationID, returnID := parseDecisionSourceModels(gene.SourceModels)
		if allocationID != 0 && returnID != 0 {
			continue
		}
		signature := hkipoGeneSignature(gene)
		allocationGene, hasAllocation := allocationBySignature[signature]
		returnGene, hasReturn := returnBySignature[signature]
		if !hasAllocation || !hasReturn {
			continue
		}
		if err := tx.Model(&store.GeneRecord{}).
			Where("id = ?", gene.ID).
			Update("source_models", formatDecisionSourceModels(allocationGene.ID, returnGene.ID)).Error; err != nil {
			return err
		}
	}
	return nil
}

func hkipoGeneSignature(gene store.GeneRecord) string {
	paramHash := md5.Sum(gene.ParamPack)
	reportHash := md5.Sum(gene.WindowScores)
	return fmt.Sprintf("%x:%x", paramHash, reportHash)
}

func preferLaterGene(current, next store.GeneRecord) store.GeneRecord {
	if current.ID == 0 || next.ID > current.ID {
		return next
	}
	return current
}

func formatDecisionSourceModels(allocationID, returnID uint) string {
	if allocationID == 0 || returnID == 0 {
		return ""
	}
	return fmt.Sprintf("allocation:%d,return:%d", allocationID, returnID)
}

func parseDecisionSourceModels(raw string) (uint, uint) {
	var allocationID uint
	var returnID uint
	for _, part := range strings.Split(strings.TrimSpace(raw), ",") {
		key, value, ok := strings.Cut(strings.TrimSpace(part), ":")
		if !ok {
			continue
		}
		parsed, err := strconv.ParseUint(strings.TrimSpace(value), 10, 64)
		if err != nil || parsed == 0 {
			continue
		}
		switch strings.TrimSpace(key) {
		case hkipoModelTypeAllocation:
			allocationID = uint(parsed)
		case hkipoModelTypeReturn:
			returnID = uint(parsed)
		}
	}
	return allocationID, returnID
}

func mergeDecisionSourceModels(raw string, modelType string, geneID uint) string {
	allocationID, returnID := parseDecisionSourceModels(raw)
	switch modelType {
	case hkipoModelTypeAllocation:
		allocationID = geneID
	case hkipoModelTypeReturn:
		returnID = geneID
	}
	return formatDecisionSourceModels(allocationID, returnID)
}

func ensureSingleHKIPOChampionForTypeTx(tx *gorm.DB, modelType string) error {
	var champions []store.GeneRecord
	if err := tx.
		Where("strategy_id = ? AND model_type = ? AND role = ?", hkipo.StrategyID, modelType, store.GeneRoleChampion).
		Order("activated_at DESC, id DESC").
		Find(&champions).Error; err != nil {
		return err
	}
	if len(champions) <= 1 {
		return nil
	}
	keepID := champions[0].ID
	return tx.Model(&store.GeneRecord{}).
		Where("strategy_id = ? AND model_type = ? AND role = ? AND id <> ?", hkipo.StrategyID, modelType, store.GeneRoleChampion, keepID).
		Updates(map[string]any{
			"role":         store.GeneRoleRetired,
			"activated_at": nil,
		}).Error
}

func parseHKIPOGeneModelID(modelID string) (uint, error) {
	modelID = strings.TrimSpace(strings.TrimPrefix(modelID, "gene:"))
	id, err := strconv.ParseUint(modelID, 10, 64)
	if err != nil || id == 0 {
		return 0, fmt.Errorf("model_id has invalid gene id")
	}
	return uint(id), nil
}

func geneToHKIPOModelView(gene store.GeneRecord) hkipoModelView {
	return geneToHKIPOModelViewWithReport(gene, nil)
}

func geneToHKIPOModelViewWithReport(gene store.GeneRecord, reportOverride *hkipo.CalibrationReport) hkipoModelView {
	modelType := hkipoGeneModelType(gene)
	createdAt := gene.CreatedAt
	report := decodeCalibrationReport(gene.WindowScores)
	if reportOverride != nil {
		report = reportOverride
	}
	return hkipoModelView{
		ID:          fmt.Sprintf("gene:%d", gene.ID),
		DisplayID:   hkipoModelDisplayID(gene, modelType),
		Name:        modelNameForRole(gene, gene.Role, modelType),
		ModelType:   modelType,
		Role:        gene.Role,
		IsChampion:  gene.Role == store.GeneRoleChampion,
		CreatedAt:   &createdAt,
		ActivatedAt: gene.ActivatedAt,
		Report:      report,
	}
}

func baselineHKIPOModelView(modelType string) hkipoModelView {
	return hkipoModelView{
		ID:        "baseline",
		DisplayID: "baseline",
		Name:      fmt.Sprintf("Baseline %s", modelType),
		ModelType: modelType,
		Role:      "builtin",
		IsDefault: true,
	}
}

func hkipoGeneModelType(gene store.GeneRecord) string {
	if validHKIPOModelType(gene.ModelType) {
		return gene.ModelType
	}
	return hkipoModelTypeDecision
}

func validHKIPOModelType(modelType string) bool {
	switch modelType {
	case hkipoModelTypeAllocation, hkipoModelTypeSubscription, hkipoModelTypeReturn, hkipoModelTypeDecision:
		return true
	default:
		return false
	}
}

func modelNameForRole(gene store.GeneRecord, role string, modelType string) string {
	label := hkipoModelTypeLabel(modelType)
	displayID := hkipoModelDisplayID(gene, modelType)
	switch role {
	case store.GeneRoleChampion:
		return fmt.Sprintf("%s champion %s", label, displayID)
	case store.GeneRoleChallenger:
		return fmt.Sprintf("%s challenger %s", label, displayID)
	case store.GeneRoleRetired:
		return fmt.Sprintf("Retired %s %s", label, displayID)
	default:
		return fmt.Sprintf("%s model %s", label, displayID)
	}
}

func hkipoModelDisplayID(gene store.GeneRecord, modelType string) string {
	switch modelType {
	case hkipoModelTypeAllocation:
		return fmt.Sprintf("A%d", gene.ID)
	case hkipoModelTypeSubscription:
		return fmt.Sprintf("S%d", gene.ID)
	case hkipoModelTypeReturn:
		if strings.Contains(gene.SourceModels, "target:R48") {
			return "R48"
		}
		if strings.Contains(gene.SourceModels, "target:R44") {
			return "R44"
		}
		return fmt.Sprintf("R%d", gene.ID)
	case hkipoModelTypeDecision:
		allocationID, returnID := parseDecisionSourceModels(gene.SourceModels)
		if allocationID > 0 && returnID > 0 {
			return fmt.Sprintf("D%d-A%dR%d", gene.ID, allocationID, returnID)
		}
		return fmt.Sprintf("D%d", gene.ID)
	default:
		return fmt.Sprintf("%d", gene.ID)
	}
}

func hkipoModelTypeLabel(modelType string) string {
	switch modelType {
	case hkipoModelTypeAllocation:
		return "Allocation"
	case hkipoModelTypeSubscription:
		return "Subscription"
	case hkipoModelTypeReturn:
		return "Return"
	case hkipoModelTypeDecision:
		return "Decision"
	default:
		return "HKIPO"
	}
}

func copyStrings(values []string) []string {
	if len(values) == 0 {
		return nil
	}
	return append([]string(nil), values...)
}

func copyFloat64s(values []float64) []float64 {
	if len(values) == 0 {
		return nil
	}
	return append([]float64(nil), values...)
}

func copyFloat64Map(values map[string]float64) map[string]float64 {
	if len(values) == 0 {
		return nil
	}
	out := make(map[string]float64, len(values))
	for key, value := range values {
		out[key] = value
	}
	return out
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
