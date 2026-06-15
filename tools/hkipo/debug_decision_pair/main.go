package main

import (
	"context"
	"database/sql"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"sort"
	"strings"
	"time"

	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"

	"gorm.io/driver/postgres"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
	_ "modernc.org/sqlite"
)

const (
	defaultDSN            = "sqlite://H:/Quant/data/local/quantsaas.db"
	modelTypeAllocation   = "allocation"
	modelTypeSubscription = "subscription"
	modelTypeReturn       = "return"
	modelTypeDecision     = "decision"
)

type modelComponent struct {
	ModelType string
	Gene      *store.GeneRecord
	Params    hkipo.Params
}

type report struct {
	DecisionMS          int64                 `json:"decision_ms"`
	CashHKD             float64               `json:"cash_hkd"`
	Bundle              bundleReport          `json:"bundle"`
	Persisted           []persistedReport     `json:"persisted"`
	CurrentRowsOnly     []intentReport        `json:"current_rows_only"`
	AllHistoryEnriched  []intentReport        `json:"all_history_enriched"`
	AllHistoryCandidate []candidateMiniReport `json:"all_history_candidate"`
}

type bundleReport struct {
	AllocationID         string `json:"allocation_id"`
	SubscriptionID       string `json:"subscription_id"`
	ReturnID             string `json:"return_id"`
	DecisionID           string `json:"decision_id"`
	DecisionSourceModels string `json:"decision_source_models,omitempty"`
	ReturnSourceModels   string `json:"return_source_models,omitempty"`
	ModelKind            string `json:"model_kind"`
	ReturnModelVersion   string `json:"return_model_version,omitempty"`
	FundingWindowGapDays int    `json:"funding_window_max_gap_days,omitempty"`
}

type persistedReport struct {
	StockCode              string  `json:"stock_code"`
	Name                   string  `json:"name,omitempty"`
	NameZH                 string  `json:"name_zh,omitempty"`
	Action                 string  `json:"action,omitempty"`
	ApplicationHKD         float64 `json:"application_hkd,omitempty"`
	ApplicationLots        int     `json:"application_lots,omitempty"`
	ExpectedNetHKD         float64 `json:"expected_net_hkd,omitempty"`
	ExpectedDay1ReturnPct  float64 `json:"expected_day1_return_pct,omitempty"`
	Score                  float64 `json:"score,omitempty"`
	BundleDecisionID       string  `json:"bundle_decision_id,omitempty"`
	BundleAllocationID     string  `json:"bundle_allocation_id,omitempty"`
	BundleReturnID         string  `json:"bundle_return_id,omitempty"`
	BundleSubscriptionID   string  `json:"bundle_subscription_id,omitempty"`
	PredictionReturnModel  string  `json:"prediction_return_model,omitempty"`
	SponsorHistoryAvg      float64 `json:"sponsor_history_avg_day1_return,omitempty"`
	SponsorHistorySamples  float64 `json:"sponsor_history_sample_count,omitempty"`
	SponsorHistoryConf     float64 `json:"sponsor_history_confidence,omitempty"`
	ForecastPublicMultiple float64 `json:"forecast_public_subscription_multiple,omitempty"`
}

type intentReport struct {
	StockCode             string         `json:"stock_code"`
	Name                  string         `json:"name,omitempty"`
	NameZH                string         `json:"name_zh,omitempty"`
	Action                string         `json:"action"`
	Reason                string         `json:"reason,omitempty"`
	ApplicationHKD        float64        `json:"application_hkd,omitempty"`
	ApplicationLots       int            `json:"application_lots,omitempty"`
	CashRequiredHKD       float64        `json:"cash_required_hkd,omitempty"`
	ExpectedNetHKD        float64        `json:"expected_net_hkd"`
	ExpectedCashROI       float64        `json:"expected_cash_roi"`
	ExpectedReturnPct     float64        `json:"expected_return_pct"`
	LossProbability       float64        `json:"loss_probability"`
	AllocationRate        float64        `json:"allocation_rate"`
	ExpectedAllocationHKD float64        `json:"expected_allocation_hkd"`
	ExpectedAllocatedLots float64        `json:"expected_allocated_lots"`
	ExpectedGrossHKD      float64        `json:"expected_gross_hkd"`
	FinancingCostHKD      float64        `json:"financing_cost_hkd"`
	FixedFeeHKD           float64        `json:"fixed_fee_hkd"`
	TailRiskCostHKD       float64        `json:"tail_risk_cost_hkd"`
	Score                 float64        `json:"score"`
	Metadata              metadataReport `json:"metadata"`
	LadderTop             []ladderReport `json:"ladder_top,omitempty"`
}

type metadataReport struct {
	AllocationMode          string  `json:"allocation_mode,omitempty"`
	OptimizerSelected       bool    `json:"optimizer_selected,omitempty"`
	OptimizerTotalNetHKD    float64 `json:"optimizer_total_expected_net_hkd,omitempty"`
	FundingWindowActive     bool    `json:"funding_window_active,omitempty"`
	FundingWindowSlotCount  int     `json:"funding_window_slot_count,omitempty"`
	ReturnActualModel       string  `json:"return_actual_model,omitempty"`
	ReturnModelVersion      string  `json:"return_model_version,omitempty"`
	ForecastPublicMultiple  float64 `json:"forecast_public_subscription_multiple,omitempty"`
	SponsorHistoryAvg       float64 `json:"sponsor_history_avg_day1_return,omitempty"`
	SponsorHistorySamples   float64 `json:"sponsor_history_sample_count,omitempty"`
	SponsorHistoryConf      float64 `json:"sponsor_history_confidence,omitempty"`
	SameBatchIPOCount       float64 `json:"same_batch_ipo_count,omitempty"`
	SameBatchOfferShare     float64 `json:"same_batch_offer_size_share,omitempty"`
	SameBatchPublicRankPct  float64 `json:"same_batch_public_subscription_rank_pct,omitempty"`
	EstimatedFinalPublicPct float64 `json:"estimated_final_public_offer_pct,omitempty"`
	TopHeadLots             int     `json:"top_head_application_lots,omitempty"`
}

type ladderReport struct {
	ApplicationLots       int     `json:"application_lots"`
	ApplicationHKD        float64 `json:"application_hkd"`
	ExpectedNetHKD        float64 `json:"expected_net_hkd"`
	ExpectedCashROI       float64 `json:"expected_cash_roi"`
	ExpectedReturnPct     float64 `json:"expected_return_pct"`
	AllocationRate        float64 `json:"allocation_rate"`
	ExpectedAllocatedLots float64 `json:"expected_allocated_lots"`
	Selected              bool    `json:"selected,omitempty"`
}

type candidateMiniReport struct {
	StockCode                      string  `json:"stock_code"`
	Name                           string  `json:"name,omitempty"`
	NameZH                         string  `json:"name_zh,omitempty"`
	DecisionMS                     int64   `json:"decision_ms"`
	ListingMS                      int64   `json:"listing_ms"`
	DaysLocked                     int     `json:"days_locked"`
	PublicSubscriptionMultiple     float64 `json:"public_subscription_multiple,omitempty"`
	MarginSubscriptionMultiple     float64 `json:"margin_subscription_multiple,omitempty"`
	SponsorHistoryAvgDay1Return    float64 `json:"sponsor_history_avg_day1_return,omitempty"`
	SponsorHistoryAlpha            float64 `json:"sponsor_history_alpha,omitempty"`
	SponsorHistorySampleCount      float64 `json:"sponsor_history_sample_count,omitempty"`
	SponsorHistoryConfidence       float64 `json:"sponsor_history_confidence,omitempty"`
	SameBatchIPOCount              float64 `json:"same_batch_ipo_count,omitempty"`
	SameBatchOfferSizeShare        float64 `json:"same_batch_offer_size_share,omitempty"`
	SameBatchPublicSubscriptionPct float64 `json:"same_batch_public_subscription_rank_pct,omitempty"`
	EstimatedFinalPublicOfferPct   float64 `json:"estimated_final_public_offer_pct,omitempty"`
	TopHeadApplicationLots         int     `json:"top_head_application_lots,omitempty"`
}

func main() {
	var (
		dsn        = flag.String("database-dsn", defaultDSN, "database DSN")
		decisionMS = flag.Int64("decision-ms", 0, "decision timestamp in milliseconds; default infers from the requested stock codes")
		cashHKD    = flag.Float64("cash", 1_000_000, "available cash in HKD")
		codes      = flag.String("codes", "06067,06132", "comma-separated stock codes")
		maxLoss    = flag.Float64("max-loss-probability", -1, "optional decision max loss probability override")
	)
	flag.Parse()

	result, err := run(context.Background(), *dsn, *decisionMS, *cashHKD, splitCodes(*codes), *maxLoss)
	if err != nil {
		fmt.Fprintf(os.Stderr, "debug decision pair: %v\n", err)
		os.Exit(1)
	}
	raw, err := json.MarshalIndent(result, "", "  ")
	if err != nil {
		fmt.Fprintf(os.Stderr, "encode report: %v\n", err)
		os.Exit(1)
	}
	fmt.Println(string(raw))
}

func run(ctx context.Context, dsn string, decisionMS int64, cashHKD float64, codes []string, maxLossOverride float64) (report, error) {
	if len(codes) == 0 {
		return report{}, fmt.Errorf("at least one stock code is required")
	}
	if cashHKD <= 0 {
		return report{}, fmt.Errorf("cash must be positive")
	}

	db, sqlDB, err := openGormDB(dsn)
	if err != nil {
		return report{}, err
	}
	defer func() { _ = sqlDB.Close() }()

	if decisionMS == 0 {
		var row store.HKIPOEvent
		if err := db.WithContext(ctx).
			Where("stock_code IN ?", codes).
			Order("decision_ms DESC").
			First(&row).Error; err != nil {
			return report{}, fmt.Errorf("infer decision_ms: %w", err)
		}
		decisionMS = row.DecisionMS
	}

	allocation, err := loadChampionComponent(ctx, db, modelTypeAllocation)
	if err != nil {
		return report{}, err
	}
	subscription, err := loadChampionComponent(ctx, db, modelTypeSubscription)
	if err != nil {
		return report{}, err
	}
	returnModel, err := loadChampionComponent(ctx, db, modelTypeReturn)
	if err != nil {
		return report{}, err
	}
	decision, err := loadChampionComponent(ctx, db, modelTypeDecision)
	if err != nil {
		return report{}, err
	}
	params, err := composeParams(allocation, subscription, returnModel, decision)
	if err != nil {
		return report{}, err
	}
	params.Config.FinancingLeverage = 10
	params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	params.Config.DisableLadderEvaluations = false
	if maxLossOverride >= 0 {
		params.Config.MaxLossProbability = maxLossOverride
	}
	params = applyResearchCashCap(params, cashHKD)

	var currentRows []store.HKIPOEvent
	if err := db.WithContext(ctx).
		Where("decision_ms = ?", decisionMS).
		Order("stock_code ASC").
		Find(&currentRows).Error; err != nil {
		return report{}, fmt.Errorf("load current decision rows: %w", err)
	}
	if len(currentRows) == 0 {
		return report{}, fmt.Errorf("no rows found for decision_ms=%d", decisionMS)
	}

	var allRows []store.HKIPOEvent
	if err := db.WithContext(ctx).
		Where("decision_ms <= ?", decisionMS).
		Order("decision_ms ASC, stock_code ASC").
		Find(&allRows).Error; err != nil {
		return report{}, fmt.Errorf("load history rows: %w", err)
	}

	persisted, err := loadPersisted(ctx, db, decisionMS, codes)
	if err != nil {
		return report{}, err
	}

	currentCandidates := candidatesFromRows(currentRows, false)
	enrichedCandidates := enrichedCandidatesForDecision(allRows, decisionMS)
	enrichedCandidates = filterCandidates(enrichedCandidates, codes)
	currentCandidates = filterCandidates(currentCandidates, codes)

	currentOutput := hkipo.Step(hkipo.Input{
		NowMS:            decisionMS,
		AvailableCashHKD: cashHKD,
		Candidates:       currentCandidates,
	}, params)
	enrichedOutput := hkipo.Step(hkipo.Input{
		NowMS:            decisionMS,
		AvailableCashHKD: cashHKD,
		Candidates:       enrichedCandidates,
	}, params)

	return report{
		DecisionMS: decisionMS,
		CashHKD:    cashHKD,
		Bundle: bundleReport{
			AllocationID:         componentID(allocation),
			SubscriptionID:       componentID(subscription),
			ReturnID:             componentID(returnModel),
			DecisionID:           componentID(decision),
			DecisionSourceModels: sourceModels(decision),
			ReturnSourceModels:   sourceModels(returnModel),
			ModelKind:            params.Config.ModelKind,
			ReturnModelVersion:   params.Config.ReturnModelVersion,
			FundingWindowGapDays: params.Config.FundingWindowMaxGapDays,
		},
		Persisted:           persisted,
		CurrentRowsOnly:     intentReports(currentOutput.Subscriptions, currentCandidates),
		AllHistoryEnriched:  intentReports(enrichedOutput.Subscriptions, enrichedCandidates),
		AllHistoryCandidate: candidateMiniReports(enrichedCandidates),
	}, nil
}

func loadChampionComponent(ctx context.Context, db *gorm.DB, modelType string) (modelComponent, error) {
	var gene store.GeneRecord
	if err := db.WithContext(ctx).
		Where("strategy_id = ? AND model_type = ? AND role = ?", hkipo.StrategyID, modelType, store.GeneRoleChampion).
		Order("activated_at DESC, id DESC").
		First(&gene).Error; err != nil {
		return modelComponent{}, fmt.Errorf("load %s champion: %w", modelType, err)
	}
	params, err := hkipo.DecodeParams(gene.ParamPack)
	if err != nil {
		return modelComponent{}, fmt.Errorf("decode %s champion G%d: %w", modelType, gene.ID, err)
	}
	return modelComponent{ModelType: modelType, Gene: &gene, Params: params}, nil
}

func composeParams(allocation, subscription, returnModel, decision modelComponent) (hkipo.Params, error) {
	params := hkipo.DefaultParams()
	params.Config = applyDecisionConfig(params.Config, decision.Params.Config)
	params.Config = applySubscriptionConfig(params.Config, subscription.Params.Config)
	params.Config = applyReturnConfig(params.Config, returnModel.Params.Config)
	params.Config = applyAllocationConfig(params.Config, allocation.Params.Config)
	raw, err := hkipo.EncodeParams(params)
	if err != nil {
		return params, err
	}
	return hkipo.DecodeParams(raw)
}

func applySubscriptionConfig(base, subscription hkipo.ModelConfig) hkipo.ModelConfig {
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

func applyDecisionConfig(base, decision hkipo.ModelConfig) hkipo.ModelConfig {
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

func applyReturnConfig(base, returnConfig hkipo.ModelConfig) hkipo.ModelConfig {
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

func applyAllocationConfig(base, allocation hkipo.ModelConfig) hkipo.ModelConfig {
	if len(allocation.FeatureDefaults) > 0 {
		base.FeatureDefaults = copyFloat64Map(allocation.FeatureDefaults)
	}
	base.AllocationModelVersion = allocation.AllocationModelVersion
	base.AllocationProductionModel = allocation.AllocationProductionModel
	base.AllocationPrimaryMetric = allocation.AllocationPrimaryMetric
	return base
}

func applyResearchCashCap(params hkipo.Params, cashHKD float64) hkipo.Params {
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

func candidatesFromRows(rows []store.HKIPOEvent, enriched bool) []hkipo.CandidateSnapshot {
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
	if enriched {
		samples = hkipo.EnrichCalibrationSamplesByDecision(samples)
	}
	out := make([]hkipo.CandidateSnapshot, 0, len(samples))
	for _, sample := range samples {
		out = append(out, sample.Candidate)
	}
	return out
}

func enrichedCandidatesForDecision(rows []store.HKIPOEvent, decisionMS int64) []hkipo.CandidateSnapshot {
	samples := hkipo.EnrichCalibrationSamplesByDecision(rowsToCalibrationSamples(rows))
	out := make([]hkipo.CandidateSnapshot, 0)
	for _, sample := range samples {
		if sample.DecisionMS == decisionMS {
			candidate := sample.Candidate
			candidate.OneLotSuccessRate = 0
			candidate.AllocationCalibrationSamples = nil
			out = append(out, candidate)
		}
	}
	return out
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

func decisionTimeCandidate(row store.HKIPOEvent) hkipo.CandidateSnapshot {
	candidate := rowToCandidate(row)
	candidate.OneLotSuccessRate = 0
	candidate.AllocationCalibrationSamples = nil
	return candidate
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
		StockCode:                         row.StockCode,
		Name:                              row.Name,
		NameZH:                            row.NameZH,
		Industry:                          row.Industry,
		Stage:                             row.Stage,
		Sponsors:                          row.Sponsors,
		OfferPriceHKD:                     row.OfferPriceHKD,
		BoardLotSize:                      row.BoardLotSize,
		DaysLocked:                        row.DaysLocked,
		DecisionMS:                        row.DecisionMS,
		ListingMS:                         row.ListingMS,
		ApplicationLotTiers:               decodeApplicationLotTiers(row.ApplicationLotTiersJSON),
		ApplicationLotTiersSource:         strings.TrimSpace(row.ApplicationLotTiersSource),
		OfferSizeHKD:                      row.OfferSizeHKD,
		MarketCapHKD:                      row.MarketCapHKD,
		OfferToMarketCapPct:               row.OfferToMarketCapPct,
		PublicOfferPct:                    row.PublicOfferPct,
		CornerstonePct:                    row.CornerstonePct,
		OldSharePct:                       row.OldSharePct,
		AShareListed:                      row.AShareListed,
		AShareCode:                        row.AShareCode,
		ASharePriceCNY:                    row.ASharePriceCNY,
		HAPremiumPct:                      row.HAPremiumPct,
		PriceToSales:                      row.PriceToSales,
		PriceToEarnings:                   row.PriceToEarnings,
		RevenueGrowth:                     row.RevenueGrowth,
		GrossMargin:                       row.GrossMargin,
		NetMargin:                         row.NetMargin,
		OperatingCashFlowMargin:           row.OperatingCashFlowMargin,
		SponsorScore:                      row.SponsorScore,
		UnderwriterScore:                  row.UnderwriterScore,
		HSI20DLogReturn:                   row.HSI20DLogReturn,
		HSTECH20DLogReturn:                row.HSTECH20DLogReturn,
		Sector20DLogReturn:                row.Sector20DLogReturn,
		MarketVolatility21D:               row.MarketVolatility21D,
		RecentIPOAvgReturn:                row.RecentIPOAvgReturn,
		RecentIPOWinRate:                  row.RecentIPOWinRate,
		RecentIPOBreakRate:                row.RecentIPOBreakRate,
		RecentIPOMomentum:                 row.RecentIPOMomentum,
		RecentIPOReturnVolatility:         row.RecentIPOReturnVolatility,
		RecentIPOCount30D:                 row.RecentIPOCount30D,
		MarginSubscriptionMultiple:        row.MarginSubscriptionMultiple,
		PublicSubscriptionMultiple:        row.PublicSubscriptionMultiple,
		InternationalSubscriptionMultiple: row.InternationalSubscriptionMultiple,
		OneLotSuccessRate:                 row.OneLotSuccessRate,
		GreyMarketReturn:                  row.GreyMarketReturn,
		FinancingAPR:                      row.FinancingAPR,
		FeePct:                            row.FeePct,
		FXCostPct:                         row.FXCostPct,
		AllocationCalibrationListingDate:  listingDate,
		AllocationMechanism:               allocationMechanism,
	}
}

func loadPersisted(ctx context.Context, db *gorm.DB, decisionMS int64, codes []string) ([]persistedReport, error) {
	var records []store.HKIPOUnlistedSubscription
	if err := db.WithContext(ctx).
		Where("decision_ms = ? AND stock_code IN ?", decisionMS, codes).
		Order("stock_code ASC").
		Find(&records).Error; err != nil {
		return nil, fmt.Errorf("load persisted unlisted rows: %w", err)
	}
	out := make([]persistedReport, 0, len(records))
	for _, record := range records {
		var bundle struct {
			Allocation struct {
				ID string `json:"id"`
			} `json:"allocation"`
			Subscription struct {
				ID string `json:"id"`
			} `json:"subscription"`
			Return struct {
				ID string `json:"id"`
			} `json:"return"`
			Decision struct {
				ID string `json:"id"`
			} `json:"decision"`
		}
		_ = json.Unmarshal(record.ModelBundleJSON, &bundle)
		var prediction struct {
			ReturnModelVersion                 string  `json:"return_model_version"`
			SponsorHistoryAvgDay1Return        float64 `json:"sponsor_history_avg_day1_return"`
			SponsorHistorySampleCount          float64 `json:"sponsor_history_sample_count"`
			SponsorHistoryConfidence           float64 `json:"sponsor_history_confidence"`
			ForecastPublicSubscriptionMultiple float64 `json:"forecast_public_subscription_multiple"`
		}
		_ = json.Unmarshal(record.PredictionJSON, &prediction)
		out = append(out, persistedReport{
			StockCode:              record.StockCode,
			Name:                   record.Name,
			NameZH:                 record.NameZH,
			Action:                 record.PredictedAction,
			ApplicationHKD:         record.PredictedApplicationHKD,
			ApplicationLots:        record.PredictedApplicationLots,
			ExpectedNetHKD:         record.PredictedExpectedNetHKD,
			ExpectedDay1ReturnPct:  record.PredictedDay1ReturnPct,
			Score:                  record.PredictedScore,
			BundleDecisionID:       bundle.Decision.ID,
			BundleAllocationID:     bundle.Allocation.ID,
			BundleReturnID:         bundle.Return.ID,
			BundleSubscriptionID:   bundle.Subscription.ID,
			PredictionReturnModel:  prediction.ReturnModelVersion,
			SponsorHistoryAvg:      prediction.SponsorHistoryAvgDay1Return,
			SponsorHistorySamples:  prediction.SponsorHistorySampleCount,
			SponsorHistoryConf:     prediction.SponsorHistoryConfidence,
			ForecastPublicMultiple: prediction.ForecastPublicSubscriptionMultiple,
		})
	}
	return out, nil
}

func intentReports(intents []hkipo.SubscriptionIntent, candidates []hkipo.CandidateSnapshot) []intentReport {
	candidateByCode := make(map[string]hkipo.CandidateSnapshot, len(candidates))
	for _, candidate := range candidates {
		candidateByCode[normalizeCode(candidate.StockCode)] = candidate
	}
	out := make([]intentReport, 0, len(intents))
	for _, intent := range intents {
		candidate := candidateByCode[normalizeCode(intent.StockCode)]
		out = append(out, intentReport{
			StockCode:             intent.StockCode,
			Name:                  candidate.Name,
			NameZH:                candidate.NameZH,
			Action:                intent.Action,
			Reason:                intent.Reason,
			ApplicationHKD:        intent.ApplicationAmountHKD,
			ApplicationLots:       metadataInt(intent.Metadata, "application_lots"),
			CashRequiredHKD:       intent.CashRequiredHKD,
			ExpectedNetHKD:        intent.ExpectedNetHKD,
			ExpectedCashROI:       intent.ExpectedCashROI,
			ExpectedReturnPct:     intent.ExpectedReturnPct,
			LossProbability:       intent.LossProbability,
			AllocationRate:        intent.AllocationRate,
			ExpectedAllocationHKD: intent.ExpectedAllocationHKD,
			ExpectedAllocatedLots: intent.ExpectedAllocatedLots,
			ExpectedGrossHKD:      intent.ExpectedGrossHKD,
			FinancingCostHKD:      intent.FinancingCostHKD,
			FixedFeeHKD:           intent.FixedFeeHKD,
			TailRiskCostHKD:       intent.TailRiskCostHKD,
			Score:                 intent.Score,
			Metadata:              metadataFromIntent(intent),
			LadderTop:             ladderTop(intent.LadderEvaluations),
		})
	}
	sort.SliceStable(out, func(i, j int) bool {
		if out[i].Action != out[j].Action {
			return out[i].Action == hkipo.ActionSubscribe
		}
		return out[i].ExpectedNetHKD > out[j].ExpectedNetHKD
	})
	return out
}

func metadataFromIntent(intent hkipo.SubscriptionIntent) metadataReport {
	return metadataReport{
		AllocationMode:          metadataString(intent.Metadata, "allocation_mode"),
		OptimizerSelected:       metadataBool(intent.Metadata, "optimizer_selected"),
		OptimizerTotalNetHKD:    metadataFloat(intent.Metadata, "optimizer_total_expected_net_hkd"),
		FundingWindowActive:     metadataBool(intent.Metadata, "funding_window_active"),
		FundingWindowSlotCount:  metadataInt(intent.Metadata, "funding_window_slot_count"),
		ReturnActualModel:       metadataString(intent.Metadata, "return_actual_model"),
		ReturnModelVersion:      metadataString(intent.Metadata, "return_model_version"),
		ForecastPublicMultiple:  metadataFloat(intent.Metadata, "forecast_public_subscription_multiple"),
		SponsorHistoryAvg:       metadataFloat(intent.Metadata, "sponsor_history_avg_day1_return"),
		SponsorHistorySamples:   metadataFloat(intent.Metadata, "sponsor_history_sample_count"),
		SponsorHistoryConf:      metadataFloat(intent.Metadata, "sponsor_history_confidence"),
		SameBatchIPOCount:       metadataFloat(intent.Metadata, "same_batch_ipo_count"),
		SameBatchOfferShare:     metadataFloat(intent.Metadata, "same_batch_offer_size_share"),
		SameBatchPublicRankPct:  metadataFloat(intent.Metadata, "same_batch_public_subscription_rank_pct"),
		EstimatedFinalPublicPct: metadataFloat(intent.Metadata, "estimated_final_public_offer_pct"),
		TopHeadLots:             metadataInt(intent.Metadata, "top_head_application_lots"),
	}
}

func ladderTop(evaluations []hkipo.LadderEvaluation) []ladderReport {
	if len(evaluations) == 0 {
		return nil
	}
	rows := make([]hkipo.LadderEvaluation, len(evaluations))
	copy(rows, evaluations)
	sort.SliceStable(rows, func(i, j int) bool {
		if rows[i].SelectedByOptimizer != rows[j].SelectedByOptimizer {
			return rows[i].SelectedByOptimizer
		}
		return rows[i].ExpectedNetProfitHKD > rows[j].ExpectedNetProfitHKD
	})
	limit := 5
	if len(rows) < limit {
		limit = len(rows)
	}
	out := make([]ladderReport, 0, limit)
	for _, row := range rows[:limit] {
		expectedCashROI := 0.0
		if row.CashRequiredHKD > 0 {
			expectedCashROI = row.ExpectedNetProfitHKD / row.CashRequiredHKD
		}
		out = append(out, ladderReport{
			ApplicationLots:       row.Lots,
			ApplicationHKD:        row.ApplicationAmountHKD,
			ExpectedNetHKD:        row.ExpectedNetProfitHKD,
			ExpectedCashROI:       expectedCashROI,
			ExpectedReturnPct:     row.PredictedFirstDayReturn,
			AllocationRate:        row.ExpectedAllocationRate,
			ExpectedAllocatedLots: row.ExpectedAllocatedLots,
			Selected:              row.SelectedByOptimizer,
		})
	}
	return out
}

func candidateMiniReports(candidates []hkipo.CandidateSnapshot) []candidateMiniReport {
	out := make([]candidateMiniReport, 0, len(candidates))
	for _, candidate := range candidates {
		out = append(out, candidateMiniReport{
			StockCode:                      candidate.StockCode,
			Name:                           candidate.Name,
			NameZH:                         candidate.NameZH,
			DecisionMS:                     candidate.DecisionMS,
			ListingMS:                      candidate.ListingMS,
			DaysLocked:                     candidate.DaysLocked,
			PublicSubscriptionMultiple:     candidate.PublicSubscriptionMultiple,
			MarginSubscriptionMultiple:     candidate.MarginSubscriptionMultiple,
			SponsorHistoryAvgDay1Return:    candidate.SponsorHistoryAvgDay1Return,
			SponsorHistoryAlpha:            candidate.SponsorHistoryAlpha,
			SponsorHistorySampleCount:      candidate.SponsorHistorySampleCount,
			SponsorHistoryConfidence:       candidate.SponsorHistoryConfidence,
			SameBatchIPOCount:              candidate.SameBatchIPOCount,
			SameBatchOfferSizeShare:        candidate.SameBatchOfferSizeShare,
			SameBatchPublicSubscriptionPct: candidate.SameBatchPublicSubscriptionRankPct,
			EstimatedFinalPublicOfferPct:   candidate.EstimatedFinalPublicOfferPct,
			TopHeadApplicationLots:         candidate.TopHeadApplicationLots,
		})
	}
	return out
}

func filterCandidates(candidates []hkipo.CandidateSnapshot, codes []string) []hkipo.CandidateSnapshot {
	wanted := make(map[string]bool, len(codes))
	for _, code := range codes {
		wanted[normalizeCode(code)] = true
	}
	out := make([]hkipo.CandidateSnapshot, 0, len(candidates))
	for _, candidate := range candidates {
		if wanted[normalizeCode(candidate.StockCode)] {
			out = append(out, candidate)
		}
	}
	sort.SliceStable(out, func(i, j int) bool { return out[i].StockCode < out[j].StockCode })
	return out
}

func decodeApplicationLotTiers(raw string) []int {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return nil
	}
	var tiers []int
	if err := json.Unmarshal([]byte(raw), &tiers); err == nil {
		return tiers
	}
	return nil
}

func splitCodes(raw string) []string {
	parts := strings.Split(raw, ",")
	out := make([]string, 0, len(parts))
	for _, part := range parts {
		code := normalizeCode(part)
		if code != "" {
			out = append(out, code)
		}
	}
	return out
}

func normalizeCode(code string) string {
	code = strings.TrimSpace(code)
	if code == "" {
		return ""
	}
	if len(code) >= 5 {
		return code
	}
	return fmt.Sprintf("%05s", code)
}

func componentID(component modelComponent) string {
	if component.Gene == nil {
		return "baseline"
	}
	return fmt.Sprintf("gene:%d", component.Gene.ID)
}

func sourceModels(component modelComponent) string {
	if component.Gene == nil {
		return ""
	}
	return component.Gene.SourceModels
}

func openGormDB(dsn string) (*gorm.DB, *sql.DB, error) {
	dialector, label := dialectorForDSN(dsn)
	db, err := gorm.Open(dialector, &gorm.Config{})
	if err != nil {
		return nil, nil, fmt.Errorf("open %s: %w", label, err)
	}
	sqlDB, err := db.DB()
	if err != nil {
		return nil, nil, fmt.Errorf("unwrap sql db: %w", err)
	}
	if label == "sqlite" {
		sqlDB.SetMaxOpenConns(1)
		sqlDB.SetMaxIdleConns(1)
		if _, err := sqlDB.Exec("PRAGMA busy_timeout = 30000"); err != nil {
			_ = sqlDB.Close()
			return nil, nil, fmt.Errorf("configure sqlite busy timeout: %w", err)
		}
	}
	if err := sqlDB.Ping(); err != nil {
		_ = sqlDB.Close()
		return nil, nil, fmt.Errorf("ping %s: %w", label, err)
	}
	return db, sqlDB, nil
}

func dialectorForDSN(dsn string) (gorm.Dialector, string) {
	if path, ok := sqlitePathFromDSN(dsn); ok {
		return sqlite.Dialector{DriverName: "sqlite", DSN: path}, "sqlite"
	}
	return postgres.Open(dsn), "postgres"
}

func sqlitePathFromDSN(dsn string) (string, bool) {
	trimmed := strings.TrimSpace(dsn)
	if strings.HasPrefix(trimmed, "sqlite://") {
		return strings.TrimPrefix(trimmed, "sqlite://"), true
	}
	if strings.HasPrefix(trimmed, "sqlite:") {
		return strings.TrimPrefix(trimmed, "sqlite:"), true
	}
	return "", false
}

func copyStrings(in []string) []string {
	if len(in) == 0 {
		return nil
	}
	out := make([]string, len(in))
	copy(out, in)
	return out
}

func copyFloat64s(in []float64) []float64 {
	if len(in) == 0 {
		return nil
	}
	out := make([]float64, len(in))
	copy(out, in)
	return out
}

func copyFloat64Map(in map[string]float64) map[string]float64 {
	if len(in) == 0 {
		return nil
	}
	out := make(map[string]float64, len(in))
	for key, value := range in {
		out[key] = value
	}
	return out
}

func metadataString(metadata map[string]any, key string) string {
	if metadata == nil {
		return ""
	}
	value, _ := metadata[key].(string)
	return value
}

func metadataBool(metadata map[string]any, key string) bool {
	if metadata == nil {
		return false
	}
	value, _ := metadata[key].(bool)
	return value
}

func metadataFloat(metadata map[string]any, key string) float64 {
	if metadata == nil {
		return 0
	}
	switch value := metadata[key].(type) {
	case float64:
		return value
	case float32:
		return float64(value)
	case int:
		return float64(value)
	case int64:
		return float64(value)
	case json.Number:
		parsed, _ := value.Float64()
		return parsed
	default:
		return 0
	}
}

func metadataInt(metadata map[string]any, key string) int {
	return int(metadataFloat(metadata, key))
}
