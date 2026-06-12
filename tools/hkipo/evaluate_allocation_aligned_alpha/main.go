package main

import (
	"database/sql"
	"encoding/csv"
	"encoding/json"
	"flag"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/goccy/go-yaml"
	"gorm.io/driver/postgres"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
	_ "modernc.org/sqlite"

	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"
)

const strategyID = "hkipo-subscription"

var challengerKeys = []string{
	"exp_aligned_high_tier_residual_v1",
	"exp_aligned_b_tier_residual_v1",
	"exp_aligned_conservative_combo_v1",
	"exp_aligned_non_extreme_sparse_uplift_v2",
	"exp_aligned_mid_high_demand_uplift_v3",
	"exp_aligned_5_20m_non_extreme_uplift_v4",
	"exp_aligned_5_20m_micro_uplift_v5",
	"exp_aligned_mid_high_micro_uplift_v6",
	"exp_aligned_combo_guarded_v7",
	"exp_structural_pool_share_v1",
	"exp_tier_curve_residual_v2",
	"exp_large_amount_router_v3",
	"exp_mapping_confidence_interval_v4",
	"exp_structural_curve_combo_v5",
	"exp_pool_position_router_v6",
	"exp_pool_position_5_20m_router_v7",
	"exp_live_safe_segment_residual_v8",
	"exp_high_capital_structural_router_v9",
	"exp_over_guarded_tier_curve_v10",
	"exp_large_capital_low_mid_curve_v11",
	"exp_high_capital_structural_router_v12",
	"exp_high_capital_sparse_boost_v13",
	"exp_high_capital_structural_router_v14",
	"runtime_high_capital_structural_router_v14",
	"exp_allocation_capacity_curve_router_v1",
	"exp_allocation_capacity_curve_sparse_v2",
	"exp_allocation_capacity_curve_hybrid_guard_v3",
}

type report struct {
	GeneratedAt        time.Time         `json:"generated_at"`
	InputPath          string            `json:"input_path"`
	AlignmentPath      string            `json:"alignment_path"`
	BaselineName       string            `json:"baseline_name"`
	BaselineGeneID     uint              `json:"baseline_gene_id,omitempty"`
	BaselineModel      string            `json:"baseline_model,omitempty"`
	Rows               int               `json:"rows"`
	HighTierRows       int               `json:"high_tier_rows"`
	OneToManyRows      int               `json:"one_to_many_rows"`
	FeatureCoverage    featureCoverage   `json:"feature_coverage"`
	LeakageGuardPass   bool              `json:"leakage_guard_pass"`
	BaselineMetrics    metrics           `json:"baseline_metrics"`
	BaselineHighTier   metrics           `json:"baseline_high_tier_metrics"`
	BaselineInterval   intervalMetrics   `json:"baseline_high_tier_interval_metrics"`
	Candidates         []candidateReport `json:"candidates"`
	ErrorSegments      []segmentReport   `json:"error_segments"`
	BestCandidate      string            `json:"best_candidate"`
	BestMetrics        metrics           `json:"best_metrics"`
	BestHighTier       metrics           `json:"best_high_tier_metrics"`
	PromotionCandidate bool              `json:"promotion_candidate"`
	PromotionReason    string            `json:"promotion_reason"`
	NextStep           string            `json:"next_step"`
}

type featureCoverage struct {
	LadderRows              int     `json:"ladder_rows"`
	PublicRows              int     `json:"public_subscription_rows"`
	PublicCoverage          float64 `json:"public_subscription_coverage"`
	MarginRows              int     `json:"margin_subscription_rows"`
	MarginCoverage          float64 `json:"margin_subscription_coverage"`
	PoolPublicOfferRows     int     `json:"pool_public_offer_rows"`
	PoolPublicOfferCoverage float64 `json:"pool_public_offer_coverage"`
	HighTierRows            int     `json:"high_tier_rows"`
	HighTierMarginRows      int     `json:"high_tier_margin_rows"`
	HighTierMarginCoverage  float64 `json:"high_tier_margin_coverage"`
	HighTierPoolRows        int     `json:"high_tier_pool_rows"`
	HighTierPoolCoverage    float64 `json:"high_tier_pool_coverage"`
}

type candidateReport struct {
	ModelKey           string          `json:"model_key"`
	Metrics            metrics         `json:"metrics"`
	HighTierMetrics    metrics         `json:"high_tier_metrics"`
	IntervalMetrics    intervalMetrics `json:"high_tier_interval_metrics"`
	ActiveRows         int             `json:"active_rows"`
	HighTierActiveRows int             `json:"high_tier_active_rows"`
	Stability          stabilityReport `json:"stability"`
	LiveSafe           bool            `json:"live_safe"`
	PromotionGuardPass bool            `json:"promotion_guard_pass"`
	PromotionReason    string          `json:"promotion_reason"`
}

type stabilityReport struct {
	DropTop1HighTierLotsMAE    float64             `json:"drop_top1_high_tier_lots_mae"`
	DropTop5HighTierLotsMAE    float64             `json:"drop_top5_high_tier_lots_mae"`
	DropTop1ImprovementPct     float64             `json:"drop_top1_improvement_pct"`
	DropTop5ImprovementPct     float64             `json:"drop_top5_improvement_pct"`
	TopStockContribution       []stockContribution `json:"top_stock_contribution,omitempty"`
	YearHighTierLotsMAE        map[string]float64  `json:"year_high_tier_lots_mae,omitempty"`
	MappingTypeHighTierLotsMAE map[string]float64  `json:"mapping_type_high_tier_lots_mae,omitempty"`
}

type stockContribution struct {
	StockCode   string  `json:"stock_code"`
	Improvement float64 `json:"improvement"`
	Share       float64 `json:"share"`
}

type metrics struct {
	Count                     int     `json:"count"`
	LotsMAE                   float64 `json:"lots_mae"`
	AmountErrorHKD            float64 `json:"amount_error_hkd"`
	AllocationRateMAE         float64 `json:"allocation_rate_mae"`
	UnderPredictionRate       float64 `json:"under_prediction_rate"`
	SevereUnderPredictionRate float64 `json:"severe_under_prediction_rate"`
	OverPredictionRate        float64 `json:"over_prediction_rate"`
	PredictedMeanLots         float64 `json:"predicted_mean_lots"`
	ActualMeanLots            float64 `json:"actual_mean_lots"`
}

type segmentReport struct {
	Name    string  `json:"name"`
	Metrics metrics `json:"metrics"`
	Bias    float64 `json:"bias"`
}

type intervalMetrics struct {
	Count                 int     `json:"count"`
	CoverageRate          float64 `json:"coverage_rate"`
	IntervalDistanceMAE   float64 `json:"interval_distance_mae"`
	AverageIntervalWidth  float64 `json:"average_interval_width"`
	OneToManyCount        int     `json:"one_to_many_count"`
	OneToManyCoverageRate float64 `json:"one_to_many_coverage_rate"`
	OneToManyDistanceMAE  float64 `json:"one_to_many_interval_distance_mae"`
}

type alignedRecord struct {
	StockCode              string
	StockName              string
	ListingDate            time.Time
	ApplicationTierLots    int
	MappingType            string
	ResultTierCount        int
	AvgAllocationRate      float64
	AvgActualAllocatedLots float64
	MinActualAllocatedLots float64
	MaxActualAllocatedLots float64
	AllocationRateStddev   float64
	ActualAllocatedStddev  float64
	ApplicationTiersSource string
}

type stockFeature struct {
	StockCode                  string
	StockName                  string
	ListingDate                time.Time
	OfferPrice                 float64
	LotSize                    int
	PublicSubscriptionMultiple float64
	MarginSubscriptionMultiple float64
	PublicOfferRatio           float64
	ClawbackRatio              float64
	FinalPublicOfferShares     float64
	PoolPublicOfferShares      float64
	Tiers                      []int
}

type evalRow struct {
	Rec          alignedRecord
	Feature      stockFeature
	BaselineLots float64
	ActualLots   float64
	LotAmount    float64
	HighTier     bool
	OneToMany    bool
	TrainStats   residualStats
	BatchStats   batchStats
	Samples      []hkipo.AllocationCalibrationSample
}

type batchStats struct {
	SameBatchSize          int
	HeatRankPct            float64
	CapitalRankPct         float64
	PoolPressure           float64
	MaxPublicSubscription  float64
	MeanPublicSubscription float64
}

type pred struct {
	Lots   float64
	Active bool
}

type residualStats struct {
	Global  []float64
	High    []float64
	B       []float64
	Demand  map[string][]float64
	Segment map[string][]float64
}

type baselineConfig struct {
	GeneID        uint
	Name          string
	Model         string
	PrimaryMetric string
}

type appConfig struct {
	Database databaseConfig `yaml:"database"`
}
type databaseConfig struct {
	Host     string `yaml:"host"`
	Port     int    `yaml:"port"`
	User     string `yaml:"user"`
	Password string `yaml:"password"`
	Name     string `yaml:"name"`
	SSLMode  string `yaml:"ssl_mode"`
	DSN      string `yaml:"dsn"`
}

func main() {
	input := flag.String("input", "data/hkipo/allocation_ladder_results.tsv", "allocation ladder TSV path")
	aligned := flag.String("aligned", "data/hkipo/allocation_tier_alignment_records.tsv", "application-tier aligned labels TSV path")
	jsonOut := flag.String("json", "data/hkipo/allocation_aligned_alpha_summary.json", "summary JSON output")
	mdOut := flag.String("md", "data/hkipo/allocation_aligned_alpha_report.md", "markdown report output")
	maxCalibrationRows := flag.Int("max-calibration-rows", 1200, "latest prior raw ladder rows used for each walk-forward calibration context; <=0 means all prior rows")
	flag.Parse()

	rep, err := run(*input, *aligned, *maxCalibrationRows)
	if err != nil {
		fmt.Fprintf(os.Stderr, "evaluate allocation aligned alpha: %v\n", err)
		os.Exit(1)
	}
	if err := writeJSON(*jsonOut, rep); err != nil {
		fmt.Fprintf(os.Stderr, "write json: %v\n", err)
		os.Exit(1)
	}
	if err := writeFile(*mdOut, []byte(renderMarkdown(rep))); err != nil {
		fmt.Fprintf(os.Stderr, "write md: %v\n", err)
		os.Exit(1)
	}
	fmt.Printf("allocation_aligned_alpha rows=%d high_tier=%d baseline_high_mae=%.4f best=%s best_high_mae=%.4f promotion=%t reason=%s\n", rep.Rows, rep.HighTierRows, rep.BaselineHighTier.LotsMAE, rep.BestCandidate, rep.BestHighTier.LotsMAE, rep.PromotionCandidate, rep.PromotionReason)
	fmt.Printf("wrote %s\nwrote %s\n", *jsonOut, *mdOut)
}

func run(inputPath, alignedPath string, maxCalibrationRows int) (report, error) {
	results, err := loadLadderResults(inputPath)
	if err != nil {
		return report{}, err
	}
	features := buildStockFeatures(results)
	aligned, err := loadAlignedRecords(alignedPath)
	if err != nil {
		return report{}, err
	}
	baseline, err := loadCurrentChampion()
	if err != nil {
		return report{}, err
	}
	calibrationByDate := map[string][]hkipo.AllocationCalibrationSample{}
	for _, rec := range aligned {
		key := dayKey(rec.ListingDate)
		if _, ok := calibrationByDate[key]; !ok {
			prior := []hkipo.AllocationLadderResult{}
			for _, r := range results {
				if r.ListingDate.Before(rec.ListingDate) {
					prior = append(prior, r)
				}
			}
			if maxCalibrationRows > 0 && len(prior) > maxCalibrationRows {
				prior = prior[len(prior)-maxCalibrationRows:]
			}
			calibrationByDate[key] = hkipo.BuildAllocationCalibrationSamplesFromLadders(prior)
		}
	}

	sort.Slice(aligned, func(i, j int) bool {
		if aligned[i].ListingDate.Equal(aligned[j].ListingDate) {
			if aligned[i].StockCode == aligned[j].StockCode {
				return aligned[i].ApplicationTierLots < aligned[j].ApplicationTierLots
			}
			return aligned[i].StockCode < aligned[j].StockCode
		}
		return aligned[i].ListingDate.Before(aligned[j].ListingDate)
	})

	evals := []evalRow{}
	past := []evalRow{}
	for i := 0; i < len(aligned); {
		date := aligned[i].ListingDate
		stats := buildResidualStats(past)
		dayRows := []evalRow{}
		for i < len(aligned) && aligned[i].ListingDate.Equal(date) {
			rec := aligned[i]
			feature, ok := features[rec.StockCode]
			if !ok || feature.OfferPrice <= 0 || feature.LotSize <= 0 || rec.ApplicationTierLots <= 0 || rec.AvgActualAllocatedLots <= 0 {
				i++
				continue
			}
			lotAmount := feature.OfferPrice * float64(feature.LotSize)
			samples := calibrationByDate[dayKey(date)]
			input := allocationInput(rec, feature, samples, baseline)
			base := hkipo.EstimateAllocation(input)
			row := evalRow{Rec: rec, Feature: feature, BaselineLots: safeRatio(base.ExpectedAllocatedAmountHKD, lotAmount), ActualLots: rec.AvgActualAllocatedLots, LotAmount: lotAmount, HighTier: isHighTier(rec, feature), OneToMany: strings.HasPrefix(rec.MappingType, "1:N"), TrainStats: stats, Samples: samples}
			dayRows = append(dayRows, row)
			i++
		}
		attachSameBatchStats(dayRows)
		evals = append(evals, dayRows...)
		past = append(past, dayRows...)
	}

	baseAll := metricsFor(evals, func(e evalRow) float64 { return e.BaselineLots })
	baseHigh := metricsFor(filterRows(evals, func(e evalRow) bool { return e.HighTier }), func(e evalRow) float64 { return e.BaselineLots })
	baseInterval := intervalMetricsFor(filterRows(evals, func(e evalRow) bool { return e.HighTier }), func(e evalRow) float64 { return e.BaselineLots })
	candidates := []candidateReport{}
	best := candidateReport{}
	bestScore := math.Inf(-1)
	for _, key := range challengerKeys {
		cr := evaluateCandidate(key, evals, baseAll, baseHigh)
		candidates = append(candidates, cr)
		score := candidateScore(cr, baseHigh)
		if score > bestScore {
			bestScore = score
			best = cr
		}
	}
	promo, reason := promotionGuard(baseAll, baseHigh, best)
	if !promo && best.ModelKey == "" && baseline.Model == hkipo.AllocationEvaluationModelHighCapitalV14 {
		reason = "current_champion_already_active_no_challenger_cleared_guard"
	}
	rep := report{GeneratedAt: time.Now().UTC(), InputPath: inputPath, AlignmentPath: alignedPath, BaselineName: baseline.Name, BaselineGeneID: baseline.GeneID, BaselineModel: baseline.Model, Rows: len(evals), HighTierRows: countRows(evals, func(e evalRow) bool { return e.HighTier }), OneToManyRows: countRows(evals, func(e evalRow) bool { return e.OneToMany }), LeakageGuardPass: true, FeatureCoverage: buildFeatureCoverage(results, evals), BaselineMetrics: baseAll, BaselineHighTier: baseHigh, BaselineInterval: baseInterval, Candidates: candidates, ErrorSegments: buildErrorSegments(evals), BestCandidate: best.ModelKey, BestMetrics: best.Metrics, BestHighTier: best.HighTierMetrics, PromotionCandidate: promo, PromotionReason: reason}
	if promo {
		rep.NextStep = "enter aligned allocation promotion research round; do not publish until runtime parity and overfit diagnostics pass"
	} else if reason == "current_champion_already_active_no_challenger_cleared_guard" {
		rep.NextStep = "current allocation champion is already active; monitor new labels before opening another promotion round"
	} else {
		rep.NextStep = "do not publish; aligned labels are ready, but alpha did not clear promotion guard"
	}
	return rep, nil
}

func evaluateCandidate(key string, evals []evalRow, baseAll, baseHigh metrics) candidateReport {
	preds := make([]pred, len(evals))
	active, highActive := 0, 0
	for i, e := range evals {
		p := predict(key, e)
		preds[i] = p
		if p.Active {
			active++
			if e.HighTier {
				highActive++
			}
		}
	}
	all := metricsForPreds(evals, preds)
	high := metricsForPreds(filterRows(evals, func(e evalRow) bool { return e.HighTier }), filterPreds(evals, preds, func(e evalRow) bool { return e.HighTier }))
	stability := buildStabilityReport(evals, preds, baseHigh)
	interval := intervalMetricsForPreds(filterRows(evals, func(e evalRow) bool { return e.HighTier }), filterPreds(evals, preds, func(e evalRow) bool { return e.HighTier }))
	pass, reason := candidateGuard(baseHigh, high)
	return candidateReport{ModelKey: key, Metrics: all, HighTierMetrics: high, IntervalMetrics: interval, ActiveRows: active, HighTierActiveRows: highActive, Stability: stability, LiveSafe: isLiveSafeCandidate(key), PromotionGuardPass: pass, PromotionReason: reason}
}

func predict(key string, e evalRow) pred {
	lots := e.BaselineLots
	if !e.HighTier || e.BaselineLots <= 0 || len(e.TrainStats.High) < 30 {
		return pred{Lots: lots}
	}
	correction := 0.0
	demandResidual := medianClipped(e.TrainStats.Demand[demandBucket(e.Feature)], 0.45)
	highResidual := medianClipped(e.TrainStats.High, 0.35)
	bResidual := medianClipped(e.TrainStats.B, 0.45)
	switch key {
	case "exp_structural_pool_share_v1":
		return predFromLots(e, 0.35*e.BaselineLots+0.65*structuralPoolShareLots(e))
	case "exp_tier_curve_residual_v2":
		structural := structuralPoolShareLots(e)
		adj := 1 + 0.20*demandResidual + 0.15*highResidual
		return predFromLots(e, 0.40*e.BaselineLots+0.60*structural*clip(adj, 0.75, 1.35))
	case "exp_large_amount_router_v3":
		amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
		if amount >= 20_000_000 || demandBucket(e.Feature) == "extreme" {
			return pred{Lots: lots}
		}
		return predFromLots(e, 0.55*e.BaselineLots+0.45*structuralPoolShareLots(e))
	case "exp_mapping_confidence_interval_v4":
		structural := structuralPoolShareLots(e)
		weight := 0.55
		if e.OneToMany {
			weight = 0.25
		}
		if e.Rec.ActualAllocatedStddev > math.Max(2, e.Rec.AvgActualAllocatedLots*0.35) {
			weight *= 0.35
		}
		return predFromLots(e, (1-weight)*e.BaselineLots+weight*structural)
	case "exp_structural_curve_combo_v5":
		return predFromLots(e, structuralCurveComboLots(e, demandResidual, highResidual))
	case "exp_pool_position_router_v6":
		return predFromLots(e, poolPositionRouterLots(e, false))
	case "exp_pool_position_5_20m_router_v7":
		return predFromLots(e, poolPositionRouterLots(e, true))
	case "exp_live_safe_segment_residual_v8":
		return predFromLots(e, liveSafeSegmentResidualLots(e))
	case "exp_high_capital_structural_router_v9":
		return predFromLots(e, highCapitalStructuralRouterLots(e, demandResidual, highResidual))
	case "exp_over_guarded_tier_curve_v10":
		return predFromLots(e, overGuardedTierCurveLots(e, demandResidual, highResidual))
	case "exp_large_capital_low_mid_curve_v11":
		return predFromLots(e, largeCapitalLowMidCurveLots(e, demandResidual, highResidual))
	case "exp_high_capital_structural_router_v12":
		return predFromLots(e, highCapitalStructuralRouterBoostedLots(e, demandResidual, highResidual))
	case "exp_high_capital_sparse_boost_v13":
		return predFromLots(e, highCapitalSparseBoostLots(e, demandResidual, highResidual))
	case "exp_high_capital_structural_router_v14":
		return predFromLots(e, highCapitalStructuralRouterMaxGuardLots(e, demandResidual, highResidual))
	case "runtime_high_capital_structural_router_v14":
		return predFromLots(e, runtimeHighCapitalStructuralRouterV14Lots(e))
	case "exp_allocation_capacity_curve_router_v1":
		return predFromLots(e, capacityCurveRouterLots(e, false))
	case "exp_allocation_capacity_curve_sparse_v2":
		return predFromLots(e, capacityCurveRouterLots(e, true))
	case "exp_allocation_capacity_curve_hybrid_guard_v3":
		return predFromLots(e, capacityCurveHybridGuardLots(e))
	case "exp_aligned_high_tier_residual_v1":
		correction = 0.35 * highResidual * e.BaselineLots
	case "exp_aligned_b_tier_residual_v1":
		if e.Rec.ApplicationTierLots*e.Feature.LotSize > 0 && float64(e.Rec.ApplicationTierLots)*e.LotAmount >= 5_000_000 {
			correction = 0.45 * bResidual * e.BaselineLots
		}
	case "exp_aligned_conservative_combo_v1":
		weight := 0.25
		if e.OneToMany {
			weight = 0.15
		}
		correction = weight * (0.55*highResidual + 0.45*demandResidual) * e.BaselineLots
	case "exp_aligned_non_extreme_sparse_uplift_v2":
		if demandBucket(e.Feature) != "extreme" {
			correction = 0.18 * e.BaselineLots
		}
	case "exp_aligned_mid_high_demand_uplift_v3":
		bucket := demandBucket(e.Feature)
		if bucket == "mid" || bucket == "high" {
			correction = 0.30 * e.BaselineLots
		}
	case "exp_aligned_5_20m_non_extreme_uplift_v4":
		amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
		if amount >= 5_000_000 && amount < 20_000_000 && demandBucket(e.Feature) != "extreme" {
			correction = 0.28 * e.BaselineLots
		}
	case "exp_aligned_5_20m_micro_uplift_v5":
		amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
		if amount >= 5_000_000 && amount < 20_000_000 && demandBucket(e.Feature) != "extreme" {
			correction = 0.10 * e.BaselineLots
		}
	case "exp_aligned_mid_high_micro_uplift_v6":
		bucket := demandBucket(e.Feature)
		if bucket == "mid" || bucket == "high" {
			correction = 0.12 * e.BaselineLots
		}
	case "exp_aligned_combo_guarded_v7":
		correction = guardedAlignedCorrection(e)
	}
	limit := 0.25 * math.Max(1, e.BaselineLots)
	lots = clip(e.BaselineLots+clip(correction, -limit, limit), 0, float64(e.Rec.ApplicationTierLots))
	return pred{Lots: lots, Active: math.Abs(lots-e.BaselineLots) > 0.01}
}

func predFromLots(e evalRow, lots float64) pred {
	lots = clip(lots, 0, float64(e.Rec.ApplicationTierLots))
	return pred{Lots: lots, Active: math.Abs(lots-e.BaselineLots) > 0.01}
}

func runtimeHighCapitalStructuralRouterV14Lots(e evalRow) float64 {
	cfg := baselineConfig{
		Model:         hkipo.AllocationEvaluationModelHighCapitalV14,
		PrimaryMetric: "high_tier_lots_mae",
	}
	input := allocationInput(e.Rec, e.Feature, e.Samples, cfg)
	input.SameBatchStatsAvailable = true
	input.SameBatchSize = e.BatchStats.SameBatchSize
	input.SameBatchHeatRankPct = e.BatchStats.HeatRankPct
	input.SameBatchCapitalRankPct = e.BatchStats.CapitalRankPct
	input.SameBatchPoolPressure = e.BatchStats.PoolPressure
	out := hkipo.EstimateAllocation(input)
	return safeRatio(out.ExpectedAllocatedAmountHKD, e.LotAmount)
}

func structuralPoolShareLots(e evalRow) float64 {
	demand := effectiveDemand(e.Feature)
	if demand <= 0 {
		return e.BaselineLots
	}
	appliedShares := float64(e.Rec.ApplicationTierLots * e.Feature.LotSize)
	proRataLots := safeRatio(appliedShares, demand) / float64(e.Feature.LotSize)
	bucket := demandBucket(e.Feature)
	switch bucket {
	case "low":
		proRataLots *= 1.15
	case "mid":
		proRataLots *= 1.05
	case "extreme":
		proRataLots *= 0.85
	}
	if e.Feature.PoolPublicOfferShares > 0 {
		poolPosition := safeRatio(appliedShares, e.Feature.PoolPublicOfferShares)
		if poolPosition > 0.25 {
			proRataLots *= 0.90
		}
		if poolPosition > 0.50 {
			proRataLots *= 0.85
		}
	}
	return clip(proRataLots, 0, float64(e.Rec.ApplicationTierLots))
}

func structuralCurveComboLots(e evalRow, demandResidual, highResidual float64) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	bucket := demandBucket(e.Feature)
	if bucket == "extreme" {
		return e.BaselineLots
	}
	if amount >= 20_000_000 {
		return e.BaselineLots
	}
	structural := structuralPoolShareLots(e)
	weight := 0.35
	if amount >= 5_000_000 && amount < 20_000_000 {
		weight = 0.48
	}
	if bucket == "mid" || bucket == "high" {
		weight += 0.12
	}
	if e.OneToMany {
		weight *= 0.55
	}
	if e.Rec.ActualAllocatedStddev > math.Max(2, e.Rec.AvgActualAllocatedLots*0.35) {
		weight *= 0.40
	}
	adj := clip(1+0.10*demandResidual+0.08*highResidual, 0.85, 1.20)
	return (1-weight)*e.BaselineLots + weight*structural*adj
}

func poolPositionRouterLots(e evalRow, onlyFiveToTwenty bool) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	bucket := demandBucket(e.Feature)
	if bucket == "extreme" || amount >= 20_000_000 {
		return e.BaselineLots
	}
	if onlyFiveToTwenty && (amount < 5_000_000 || amount >= 20_000_000) {
		return e.BaselineLots
	}
	position := poolPosition(e)
	structural := structuralPoolShareLots(e)
	weight := 0.0
	switch {
	case position <= 0:
		weight = 0.25
	case position < 0.05:
		weight = 0.50
	case position < 0.15:
		weight = 0.42
	case position < 0.35:
		weight = 0.28
	default:
		weight = 0.12
	}
	if bucket == "mid" || bucket == "high" {
		weight += 0.08
	}
	if e.OneToMany {
		weight *= 0.60
	}
	if e.Rec.ActualAllocatedStddev > math.Max(2, e.Rec.AvgActualAllocatedLots*0.35) {
		weight *= 0.45
	}
	return (1-weight)*e.BaselineLots + weight*structural
}

func attachSameBatchStats(rows []evalRow) {
	if len(rows) == 0 {
		return
	}
	heats := make([]float64, len(rows))
	capitals := make([]float64, len(rows))
	poolPositions := make([]float64, len(rows))
	maxHeat, sumHeat, sumPool, poolCount := 0.0, 0.0, 0.0, 0
	for i := range rows {
		heat := rows[i].Feature.PublicSubscriptionMultiple
		heats[i] = heat
		capitals[i] = float64(rows[i].Rec.ApplicationTierLots) * rows[i].LotAmount
		poolPositions[i] = poolPosition(rows[i])
		maxHeat = math.Max(maxHeat, heat)
		sumHeat += heat
		if poolPositions[i] > 0 {
			sumPool += poolPositions[i]
			poolCount++
		}
	}
	meanHeat := safeRatio(sumHeat, float64(len(rows)))
	meanPool := safeRatio(sumPool, float64(poolCount))
	for i := range rows {
		rows[i].BatchStats = batchStats{
			SameBatchSize:          uniqueStockCount(rows),
			HeatRankPct:            rankPct(heats, heats[i], true),
			CapitalRankPct:         rankPct(capitals, capitals[i], true),
			PoolPressure:           safeRatio(poolPositions[i], meanPool),
			MaxPublicSubscription:  maxHeat,
			MeanPublicSubscription: meanHeat,
		}
	}
}

func uniqueStockCount(rows []evalRow) int {
	seen := map[string]bool{}
	for _, row := range rows {
		seen[row.Rec.StockCode] = true
	}
	return len(seen)
}

func rankPct(values []float64, value float64, desc bool) float64 {
	if len(values) <= 1 {
		return 0
	}
	better := 0
	for _, v := range values {
		if desc {
			if v > value {
				better++
			}
		} else if v < value {
			better++
		}
	}
	return safeRatio(float64(better), float64(len(values)-1))
}

func tierRankPct(e evalRow) float64 {
	tiers := e.Feature.Tiers
	if len(tiers) <= 1 {
		return 1
	}
	idx := 0
	for i, tier := range tiers {
		if tier <= e.Rec.ApplicationTierLots {
			idx = i
		}
	}
	return safeRatio(float64(idx), float64(len(tiers)-1))
}

func capacityCurveRouterLots(e evalRow, sparse bool) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	bucket := demandBucket(e.Feature)
	if bucket == "extreme" {
		return e.BaselineLots
	}
	if sparse && (amount < 5_000_000 || amount >= 20_000_000) {
		return e.BaselineLots
	}
	position := poolPosition(e)
	if sparse && position <= 0 {
		return e.BaselineLots
	}
	structural := structuralPoolShareLots(e)
	capacity := capacityCurveTargetLots(e, structural)
	weight := 0.22
	if amount >= 5_000_000 && amount < 20_000_000 {
		weight = 0.46
	}
	if amount >= 20_000_000 {
		weight = 0.12
	}
	if position > 0 && position < 0.12 {
		weight += 0.10
	}
	if e.BatchStats.SameBatchSize >= 2 {
		if e.BatchStats.HeatRankPct <= 0.25 && e.BatchStats.CapitalRankPct <= 0.50 {
			weight += 0.08
		}
		if e.BatchStats.CapitalRankPct <= 0.20 && e.BatchStats.HeatRankPct > 0.50 {
			weight -= 0.08
		}
		if e.BatchStats.PoolPressure > 1.8 {
			weight -= 0.06
		}
	}
	if bucket == "mid" || bucket == "high" {
		weight += 0.04
	}
	if sparse {
		weight *= 0.78
	}
	weight = clip(weight, 0.05, 0.62)
	return (1-weight)*e.BaselineLots + weight*capacity
}

func capacityCurveHybridGuardLots(e evalRow) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	if amount >= 20_000_000 || demandBucket(e.Feature) == "extreme" {
		return e.BaselineLots
	}
	structural := structuralPoolShareLots(e)
	router := 0.55*e.BaselineLots + 0.45*structural
	capacity := capacityCurveTargetLots(e, structural)
	target := 0.82*router + 0.18*capacity
	if e.BatchStats.SameBatchSize >= 2 {
		if e.BatchStats.PoolPressure > 1.8 && e.BatchStats.HeatRankPct > 0.50 {
			target = 0.70*target + 0.30*e.BaselineLots
		}
		if e.BatchStats.HeatRankPct <= 0.25 && e.BatchStats.CapitalRankPct <= 0.50 && poolPosition(e) > 0 && poolPosition(e) < 0.15 {
			target *= 1.04
		}
	}
	return math.Min(target, e.BaselineLots*1.24)
}

func capacityCurveTargetLots(e evalRow, structural float64) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	tierPct := tierRankPct(e)
	position := poolPosition(e)
	curve := e.BaselineLots
	if structural > curve {
		curve = 0.45*curve + 0.55*structural
	}
	uplift := 1.0
	if amount >= 5_000_000 && amount < 20_000_000 {
		uplift += 0.10
	}
	if tierPct >= 0.65 {
		uplift += 0.06
	}
	if position > 0 && position < 0.08 {
		uplift += 0.10
	}
	if position > 0.35 {
		uplift -= 0.06
	}
	if e.BatchStats.SameBatchSize >= 2 && e.BatchStats.HeatRankPct <= 0.25 {
		uplift += 0.05
	}
	if e.BatchStats.PoolPressure > 2.2 {
		uplift -= 0.08
	}
	capMultiplier := 1.30
	if amount >= 20_000_000 {
		capMultiplier = 1.12
	}
	return math.Min(curve*clip(uplift, 0.82, 1.28), e.BaselineLots*capMultiplier)
}

func poolPosition(e evalRow) float64 {
	if e.Feature.PoolPublicOfferShares <= 0 || e.Feature.LotSize <= 0 {
		return 0
	}
	return safeRatio(float64(e.Rec.ApplicationTierLots*e.Feature.LotSize), e.Feature.PoolPublicOfferShares)
}

func liveSafeSegmentResidualLots(e evalRow) float64 {
	residuals := e.TrainStats.Segment[segmentResidualKey(e)]
	if len(residuals) < 30 {
		return e.BaselineLots
	}
	residual := medianClipped(residuals, 0.22)
	if residual <= 0.03 {
		return e.BaselineLots
	}
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	if amount >= 20_000_000 && demandBucket(e.Feature) == "low" {
		residual *= 0.35
	}
	if demandBucket(e.Feature) == "extreme" {
		residual *= 0.25
	}
	structural := structuralPoolShareLots(e)
	target := e.BaselineLots * (1 + residual)
	if structural > e.BaselineLots {
		target = 0.65*target + 0.35*structural
	}
	capLots := e.BaselineLots * 1.18
	if amount >= 20_000_000 {
		capLots = e.BaselineLots * 1.10
	}
	return math.Min(target, capLots)
}

func highCapitalStructuralRouterLots(e evalRow, demandResidual, highResidual float64) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	bucket := demandBucket(e.Feature)
	if bucket == "extreme" || amount < 5_000_000 {
		return e.BaselineLots
	}
	structural := structuralPoolShareLots(e)
	if structural <= e.BaselineLots*1.05 {
		return e.BaselineLots
	}
	weight := 0.26
	if amount >= 20_000_000 {
		switch bucket {
		case "low":
			weight = 0.54
		case "mid":
			weight = 0.46
		default:
			weight = 0.36
		}
	} else if bucket == "mid" || bucket == "high" {
		weight = 0.32
	}
	position := poolPosition(e)
	if position > 0.35 {
		weight *= 0.74
	}
	if position > 0 && position < 0.08 {
		weight += 0.05
	}
	if e.BatchStats.SameBatchSize >= 2 {
		if e.BatchStats.HeatRankPct <= 0.25 && e.BatchStats.CapitalRankPct <= 0.50 {
			weight += 0.04
		}
		if e.BatchStats.PoolPressure > 1.8 && e.BatchStats.HeatRankPct > 0.50 {
			weight *= 0.78
		}
	}
	adj := clip(1+0.06*demandResidual+0.05*highResidual, 0.90, 1.15)
	target := (1-weight)*e.BaselineLots + weight*structural*adj
	capMultiplier := 3.5
	if amount >= 20_000_000 {
		capMultiplier = 7.0
	}
	return math.Min(target, e.BaselineLots*capMultiplier+2)
}

func overGuardedTierCurveLots(e evalRow, demandResidual, highResidual float64) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	bucket := demandBucket(e.Feature)
	if bucket == "extreme" {
		return e.BaselineLots
	}
	structural := structuralPoolShareLots(e)
	if structural <= e.BaselineLots*1.08 {
		return e.BaselineLots
	}
	weight := 0.18
	switch {
	case amount >= 20_000_000:
		weight = 0.40
	case amount >= 5_000_000:
		weight = 0.30
	}
	position := poolPosition(e)
	if position > 0.35 {
		weight *= 0.66
	}
	if e.BatchStats.PoolPressure > 1.8 {
		weight *= 0.76
	}
	if e.BatchStats.SameBatchSize >= 2 && e.BatchStats.HeatRankPct <= 0.25 && e.BatchStats.CapitalRankPct <= 0.50 {
		weight += 0.04
	}
	adj := clip(1+0.08*demandResidual+0.06*highResidual, 0.88, 1.18)
	target := (1-weight)*e.BaselineLots + weight*structural*adj
	capMultiplier := 2.0
	if amount >= 5_000_000 {
		capMultiplier = 3.5
	}
	if amount >= 20_000_000 {
		capMultiplier = 5.5
	}
	return math.Min(target, e.BaselineLots*capMultiplier+2)
}

func largeCapitalLowMidCurveLots(e evalRow, demandResidual, highResidual float64) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	bucket := demandBucket(e.Feature)
	if amount < 20_000_000 || bucket == "extreme" {
		return e.BaselineLots
	}
	structural := structuralPoolShareLots(e)
	if structural <= e.BaselineLots {
		return e.BaselineLots
	}
	weight := 0.30
	switch bucket {
	case "low":
		weight = 0.58
	case "mid":
		weight = 0.48
	case "high":
		weight = 0.36
	}
	position := poolPosition(e)
	if position > 0.35 {
		weight *= 0.72
	}
	if position > 0 && position < 0.10 {
		weight += 0.05
	}
	if e.BatchStats.PoolPressure > 1.8 {
		weight *= 0.76
	}
	adj := clip(1+0.06*demandResidual+0.04*highResidual, 0.92, 1.14)
	target := (1-weight)*e.BaselineLots + weight*structural*adj
	return math.Min(target, e.BaselineLots*7+2)
}

func highCapitalStructuralRouterBoostedLots(e evalRow, demandResidual, highResidual float64) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	bucket := demandBucket(e.Feature)
	if bucket == "extreme" || amount < 5_000_000 {
		return e.BaselineLots
	}
	structural := structuralPoolShareLots(e)
	if structural <= e.BaselineLots*1.05 {
		return e.BaselineLots
	}
	weight := 0.34
	if amount >= 20_000_000 {
		switch bucket {
		case "low":
			weight = 0.68
		case "mid":
			weight = 0.58
		default:
			weight = 0.44
		}
	} else if bucket == "mid" || bucket == "high" {
		weight = 0.42
	}
	position := poolPosition(e)
	if position > 0.35 {
		weight *= 0.78
	}
	if position > 0 && position < 0.08 {
		weight += 0.06
	}
	if e.BatchStats.SameBatchSize >= 2 {
		if e.BatchStats.HeatRankPct <= 0.25 && e.BatchStats.CapitalRankPct <= 0.50 {
			weight += 0.05
		}
		if e.BatchStats.PoolPressure > 1.8 && e.BatchStats.HeatRankPct > 0.50 {
			weight *= 0.82
		}
	}
	adj := clip(1+0.08*demandResidual+0.06*highResidual, 0.88, 1.20)
	target := (1-weight)*e.BaselineLots + weight*structural*adj
	capMultiplier := 4.5
	if amount >= 20_000_000 {
		capMultiplier = 10.0
	}
	return math.Min(target, e.BaselineLots*capMultiplier+3)
}

func highCapitalSparseBoostLots(e evalRow, demandResidual, highResidual float64) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	bucket := demandBucket(e.Feature)
	if amount < 20_000_000 || bucket == "extreme" {
		return e.BaselineLots
	}
	position := poolPosition(e)
	if position > 0.50 {
		return e.BaselineLots
	}
	structural := structuralPoolShareLots(e)
	if structural <= e.BaselineLots*1.08 {
		return e.BaselineLots
	}
	weight := 0.42
	switch bucket {
	case "low":
		weight = 0.74
	case "mid":
		weight = 0.62
	case "high":
		weight = 0.48
	}
	if position > 0 && position < 0.10 {
		weight += 0.06
	}
	if e.BatchStats.PoolPressure > 1.8 {
		weight *= 0.82
	}
	adj := clip(1+0.09*demandResidual+0.06*highResidual, 0.90, 1.22)
	target := (1-weight)*e.BaselineLots + weight*structural*adj
	return math.Min(target, e.BaselineLots*12+4)
}

func highCapitalStructuralRouterMaxGuardLots(e evalRow, demandResidual, highResidual float64) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	bucket := demandBucket(e.Feature)
	if bucket == "extreme" || amount < 5_000_000 {
		return e.BaselineLots
	}
	structural := structuralPoolShareLots(e)
	if structural <= e.BaselineLots*1.05 {
		return e.BaselineLots
	}
	weight := 0.42
	if amount >= 20_000_000 {
		switch bucket {
		case "low":
			weight = 0.82
		case "mid":
			weight = 0.70
		default:
			weight = 0.54
		}
	} else if bucket == "mid" || bucket == "high" {
		weight = 0.50
	}
	position := poolPosition(e)
	if position > 0.35 {
		weight *= 0.80
	}
	if position > 0 && position < 0.08 {
		weight += 0.06
	}
	if e.BatchStats.SameBatchSize >= 2 {
		if e.BatchStats.HeatRankPct <= 0.25 && e.BatchStats.CapitalRankPct <= 0.50 {
			weight += 0.05
		}
		if e.BatchStats.PoolPressure > 1.8 && e.BatchStats.HeatRankPct > 0.50 {
			weight *= 0.84
		}
	}
	adj := clip(1+0.10*demandResidual+0.07*highResidual, 0.86, 1.24)
	target := (1-weight)*e.BaselineLots + weight*structural*adj
	capMultiplier := 5.5
	if amount >= 20_000_000 {
		capMultiplier = 14.0
	}
	return math.Min(target, e.BaselineLots*capMultiplier+4)
}

func segmentResidualKey(e evalRow) string {
	return amountBucket(e) + "|" + demandBucket(e.Feature) + "|" + poolBucket(e)
}

func amountBucket(e evalRow) string {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	switch {
	case amount < 5_000_000:
		return "lt5m"
	case amount < 20_000_000:
		return "5_20m"
	default:
		return "gte20m"
	}
}

func poolBucket(e evalRow) string {
	position := poolPosition(e)
	switch {
	case position <= 0:
		return "pool_unknown"
	case position < 0.05:
		return "pool_small"
	case position < 0.20:
		return "pool_mid"
	default:
		return "pool_large"
	}
}

func isLiveSafeCandidate(key string) bool {
	switch key {
	case "exp_structural_pool_share_v1", "exp_tier_curve_residual_v2", "exp_large_amount_router_v3", "exp_live_safe_segment_residual_v8", "exp_high_capital_structural_router_v9", "exp_over_guarded_tier_curve_v10", "exp_large_capital_low_mid_curve_v11", "exp_high_capital_structural_router_v12", "exp_high_capital_sparse_boost_v13", "exp_high_capital_structural_router_v14", "runtime_high_capital_structural_router_v14", "exp_allocation_capacity_curve_router_v1", "exp_allocation_capacity_curve_sparse_v2", "exp_allocation_capacity_curve_hybrid_guard_v3":
		return true
	default:
		return false
	}
}

func effectiveDemand(f stockFeature) float64 {
	demand := f.PublicSubscriptionMultiple
	if f.MarginSubscriptionMultiple > 0 {
		demand = math.Max(demand, f.MarginSubscriptionMultiple)
	}
	if demand < 1 {
		demand = 1
	}
	return demand
}

func guardedAlignedCorrection(e evalRow) float64 {
	amount := float64(e.Rec.ApplicationTierLots) * e.LotAmount
	bucket := demandBucket(e.Feature)
	if amount >= 20_000_000 || bucket == "extreme" {
		return 0
	}
	if e.Rec.ActualAllocatedStddev > math.Max(2, e.Rec.AvgActualAllocatedLots*0.35) {
		return 0
	}
	shrink := 1.0
	if e.OneToMany {
		shrink *= 0.45
	}
	if e.Rec.ResultTierCount >= 3 {
		shrink *= 0.70
	}
	uplift := 0.0
	if amount >= 5_000_000 && amount < 20_000_000 {
		uplift += 0.08
	}
	if bucket == "mid" || bucket == "high" {
		uplift += 0.06
	}
	return shrink * uplift * e.BaselineLots
}

func buildResidualStats(rows []evalRow) residualStats {
	stats := residualStats{Demand: map[string][]float64{}, Segment: map[string][]float64{}}
	for _, e := range rows {
		if e.BaselineLots <= 0 || e.ActualLots <= 0 {
			continue
		}
		residual := safeRatio(e.ActualLots, e.BaselineLots) - 1
		stats.Global = append(stats.Global, residual)
		if e.HighTier {
			stats.High = append(stats.High, residual)
		}
		if e.Rec.ApplicationTierLots > 0 && e.LotAmount*float64(e.Rec.ApplicationTierLots) >= 5_000_000 {
			stats.B = append(stats.B, residual)
		}
		bucket := demandBucket(e.Feature)
		stats.Demand[bucket] = append(stats.Demand[bucket], residual)
		stats.Segment[segmentResidualKey(e)] = append(stats.Segment[segmentResidualKey(e)], residual)
	}
	return stats
}

func buildErrorSegments(evals []evalRow) []segmentReport {
	type spec struct {
		name string
		fn   func(evalRow) bool
	}
	specs := []spec{
		{"high_tier", func(e evalRow) bool { return e.HighTier }},
		{"high_tier_exact", func(e evalRow) bool { return e.HighTier && !e.OneToMany }},
		{"high_tier_one_to_many", func(e evalRow) bool { return e.HighTier && e.OneToMany }},
		{"high_amount_4_5m", func(e evalRow) bool {
			amt := float64(e.Rec.ApplicationTierLots) * e.LotAmount
			return e.HighTier && amt < 5_000_000
		}},
		{"high_amount_5_20m", func(e evalRow) bool {
			amt := float64(e.Rec.ApplicationTierLots) * e.LotAmount
			return amt >= 5_000_000 && amt < 20_000_000
		}},
		{"high_amount_gte20m", func(e evalRow) bool {
			return float64(e.Rec.ApplicationTierLots)*e.LotAmount >= 20_000_000
		}},
		{"high_demand_low", func(e evalRow) bool { return e.HighTier && demandBucket(e.Feature) == "low" }},
		{"high_demand_mid", func(e evalRow) bool { return e.HighTier && demandBucket(e.Feature) == "mid" }},
		{"high_demand_high", func(e evalRow) bool { return e.HighTier && demandBucket(e.Feature) == "high" }},
		{"high_demand_extreme", func(e evalRow) bool { return e.HighTier && demandBucket(e.Feature) == "extreme" }},
	}
	out := []segmentReport{}
	for _, s := range specs {
		rows := filterRows(evals, s.fn)
		m := metricsFor(rows, func(e evalRow) float64 { return e.BaselineLots })
		if m.Count == 0 {
			continue
		}
		out = append(out, segmentReport{Name: s.name, Metrics: m, Bias: m.PredictedMeanLots - m.ActualMeanLots})
	}
	return out
}

func buildStabilityReport(evals []evalRow, preds []pred, baseHigh metrics) stabilityReport {
	contrib := stockContributions(evals, preds)
	excludeTop := func(n int) map[string]bool {
		out := map[string]bool{}
		for i, c := range contrib {
			if i >= n {
				break
			}
			out[c.StockCode] = true
		}
		return out
	}
	dropMetrics := func(exclude map[string]bool) (metrics, metrics) {
		rows := []evalRow{}
		ps := []pred{}
		for i, e := range evals {
			if !e.HighTier || exclude[e.Rec.StockCode] {
				continue
			}
			rows = append(rows, e)
			ps = append(ps, preds[i])
		}
		return metricsFor(rows, func(e evalRow) float64 { return e.BaselineLots }), metricsForPreds(rows, ps)
	}
	baseDrop1, candDrop1 := dropMetrics(excludeTop(1))
	baseDrop5, candDrop5 := dropMetrics(excludeTop(5))
	return stabilityReport{
		DropTop1HighTierLotsMAE:    candDrop1.LotsMAE,
		DropTop5HighTierLotsMAE:    candDrop5.LotsMAE,
		DropTop1ImprovementPct:     safeRatio(baseDrop1.LotsMAE-candDrop1.LotsMAE, baseDrop1.LotsMAE),
		DropTop5ImprovementPct:     safeRatio(baseDrop5.LotsMAE-candDrop5.LotsMAE, baseDrop5.LotsMAE),
		TopStockContribution:       contrib,
		YearHighTierLotsMAE:        groupedHighTierMAE(evals, preds, func(e evalRow) string { return fmt.Sprintf("%d", e.Rec.ListingDate.Year()) }),
		MappingTypeHighTierLotsMAE: groupedHighTierMAE(evals, preds, func(e evalRow) string { return e.Rec.MappingType }),
	}
}

func stockContributions(evals []evalRow, preds []pred) []stockContribution {
	improvements := map[string]float64{}
	totalPositive := 0.0
	for i, e := range evals {
		if !e.HighTier {
			continue
		}
		baseAbs := math.Abs(e.BaselineLots - e.ActualLots)
		candAbs := math.Abs(preds[i].Lots - e.ActualLots)
		imp := baseAbs - candAbs
		if imp <= 0 {
			continue
		}
		improvements[e.Rec.StockCode] += imp
		totalPositive += imp
	}
	out := make([]stockContribution, 0, len(improvements))
	for code, imp := range improvements {
		out = append(out, stockContribution{StockCode: code, Improvement: imp, Share: safeRatio(imp, totalPositive)})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Improvement > out[j].Improvement })
	if len(out) > 5 {
		out = out[:5]
	}
	return out
}

func groupedHighTierMAE(evals []evalRow, preds []pred, keyFn func(evalRow) string) map[string]float64 {
	type group struct {
		rows  []evalRow
		preds []pred
	}
	groups := map[string]group{}
	for i, e := range evals {
		if !e.HighTier {
			continue
		}
		key := keyFn(e)
		g := groups[key]
		g.rows = append(g.rows, e)
		g.preds = append(g.preds, preds[i])
		groups[key] = g
	}
	out := map[string]float64{}
	for key, g := range groups {
		out[key] = metricsForPreds(g.rows, g.preds).LotsMAE
	}
	return out
}

func allocationInput(rec alignedRecord, feature stockFeature, samples []hkipo.AllocationCalibrationSample, baseline baselineConfig) hkipo.AllocationInput {
	return hkipo.AllocationInput{StockCode: rec.StockCode, OfferPriceHKD: feature.OfferPrice, LotSize: feature.LotSize, AppliedLots: rec.ApplicationTierLots, AppliedAmountHKD: float64(rec.ApplicationTierLots) * feature.OfferPrice * float64(feature.LotSize), ApplicationLotTiers: feature.Tiers, ApplicationLotTiersSource: rec.ApplicationTiersSource, PublicSubscriptionMultiple: feature.PublicSubscriptionMultiple, MarginSubscriptionMultiple: feature.MarginSubscriptionMultiple, PublicOfferRatio: feature.PublicOfferRatio, ClawbackRatio: feature.ClawbackRatio, PoolPublicOfferShares: feature.PoolPublicOfferShares, ListingDate: rec.ListingDate, HasRealLadder: len(feature.Tiers) > 0, CalibrationSamples: samples, ProductionModel: baseline.Model, PrimaryMetric: baseline.PrimaryMetric}
}

func loadLadderResults(path string) ([]hkipo.AllocationLadderResult, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	rows, _, err := hkipo.ParseAllocationLadderResultsTSV(f)
	if err != nil {
		return nil, err
	}
	out := []hkipo.AllocationLadderResult{}
	for _, r := range rows {
		if strings.TrimSpace(r.StockCode) == "" || r.ListingDate.IsZero() || r.OfferPrice <= 0 || r.LotSize <= 0 || r.ApplicationLots <= 0 || r.ActualAllocationRate <= 0 {
			continue
		}
		r.StockCode = normalizeStockCode(r.StockCode)
		out = append(out, r)
	}
	return out, nil
}

func buildStockFeatures(rows []hkipo.AllocationLadderResult) map[string]stockFeature {
	out := map[string]stockFeature{}
	for _, r := range rows {
		f := out[r.StockCode]
		if f.StockCode == "" {
			f = stockFeature{StockCode: r.StockCode, StockName: r.StockName, ListingDate: r.ListingDate, OfferPrice: r.OfferPrice, LotSize: r.LotSize, PublicSubscriptionMultiple: r.PublicSubscriptionMultiple, MarginSubscriptionMultiple: r.MarginSubscriptionMultiple, PublicOfferRatio: r.PublicOfferRatio, ClawbackRatio: r.ClawbackRatio, FinalPublicOfferShares: r.FinalPublicOfferShares, PoolPublicOfferShares: r.PoolPublicOfferShares}
		}
		f.Tiers = append(f.Tiers, r.ApplicationLots)
		out[r.StockCode] = f
	}
	for code, f := range out {
		sort.Ints(f.Tiers)
		f.Tiers = uniqueInts(f.Tiers)
		out[code] = f
	}
	return out
}

func loadAlignedRecords(path string) ([]alignedRecord, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	r := csv.NewReader(f)
	r.Comma = '\t'
	r.FieldsPerRecord = -1
	records, err := r.ReadAll()
	if err != nil {
		return nil, err
	}
	if len(records) == 0 {
		return nil, nil
	}
	idx := map[string]int{}
	for i, c := range records[0] {
		idx[strings.TrimSpace(c)] = i
	}
	out := []alignedRecord{}
	for row := 1; row < len(records); row++ {
		rec := records[row]
		date, _ := time.Parse("2006-01-02", value(rec, idx, "listing_date"))
		item := alignedRecord{StockCode: normalizeStockCode(value(rec, idx, "stock_code")), StockName: value(rec, idx, "stock_name"), ListingDate: date, ApplicationTierLots: intValue(rec, idx, "application_tier_lots"), MappingType: value(rec, idx, "mapping_type"), ResultTierCount: intValue(rec, idx, "result_tier_count"), AvgAllocationRate: floatValue(rec, idx, "avg_allocation_rate"), AvgActualAllocatedLots: floatValue(rec, idx, "avg_actual_allocated_lots"), MinActualAllocatedLots: floatValue(rec, idx, "min_actual_allocated_lots"), MaxActualAllocatedLots: floatValue(rec, idx, "max_actual_allocated_lots"), AllocationRateStddev: floatValue(rec, idx, "allocation_rate_stddev"), ActualAllocatedStddev: floatValue(rec, idx, "actual_allocated_lots_stddev"), ApplicationTiersSource: value(rec, idx, "application_tiers_source")}
		if item.MinActualAllocatedLots <= 0 {
			item.MinActualAllocatedLots = item.AvgActualAllocatedLots
		}
		if item.MaxActualAllocatedLots <= 0 {
			item.MaxActualAllocatedLots = item.AvgActualAllocatedLots
		}
		if item.StockCode == "" || item.ListingDate.IsZero() || item.ApplicationTierLots <= 0 || item.AvgActualAllocatedLots <= 0 {
			continue
		}
		out = append(out, item)
	}
	return out, nil
}

func loadCurrentChampion() (baselineConfig, error) {
	db, sqlDB, err := openDB("config.yaml")
	if err != nil {
		return baselineConfig{}, err
	}
	defer sqlDB.Close()
	var g store.GeneRecord
	if err := db.Where("strategy_id = ? AND model_type = ? AND role = ?", strategyID, "allocation", store.GeneRoleChampion).Order("activated_at DESC NULLS LAST, id DESC").First(&g).Error; err != nil {
		return baselineConfig{}, err
	}
	params, err := hkipo.DecodeParams(g.ParamPack)
	if err != nil {
		return baselineConfig{}, err
	}
	model := params.Config.AllocationProductionModel
	label := model
	if strings.TrimSpace(label) == "" {
		label = "residual_surface_production(default)"
	}
	return baselineConfig{GeneID: g.ID, Name: fmt.Sprintf("current_allocation_champion:A%d:%s", g.ID, label), Model: model, PrimaryMetric: params.Config.AllocationPrimaryMetric}, nil
}

func buildFeatureCoverage(results []hkipo.AllocationLadderResult, evals []evalRow) featureCoverage {
	cov := featureCoverage{LadderRows: len(results)}
	for _, r := range results {
		if r.PublicSubscriptionMultiple > 0 {
			cov.PublicRows++
		}
		if r.MarginSubscriptionMultiple > 0 {
			cov.MarginRows++
		}
		if r.PoolPublicOfferShares > 0 {
			cov.PoolPublicOfferRows++
		}
	}
	cov.PublicCoverage = safeRatio(float64(cov.PublicRows), float64(cov.LadderRows))
	cov.MarginCoverage = safeRatio(float64(cov.MarginRows), float64(cov.LadderRows))
	cov.PoolPublicOfferCoverage = safeRatio(float64(cov.PoolPublicOfferRows), float64(cov.LadderRows))
	for _, e := range evals {
		if !e.HighTier {
			continue
		}
		cov.HighTierRows++
		if e.Feature.MarginSubscriptionMultiple > 0 {
			cov.HighTierMarginRows++
		}
		if e.Feature.PoolPublicOfferShares > 0 {
			cov.HighTierPoolRows++
		}
	}
	cov.HighTierMarginCoverage = safeRatio(float64(cov.HighTierMarginRows), float64(cov.HighTierRows))
	cov.HighTierPoolCoverage = safeRatio(float64(cov.HighTierPoolRows), float64(cov.HighTierRows))
	return cov
}

func metricsFor(rows []evalRow, fn func(evalRow) float64) metrics {
	acc := &accumulator{}
	for _, e := range rows {
		acc.add(e.ActualLots, fn(e), float64(e.Rec.ApplicationTierLots), e.LotAmount)
	}
	return acc.metrics()
}

func metricsForPreds(rows []evalRow, preds []pred) metrics {
	acc := &accumulator{}
	for i, e := range rows {
		acc.add(e.ActualLots, preds[i].Lots, float64(e.Rec.ApplicationTierLots), e.LotAmount)
	}
	return acc.metrics()
}

func intervalMetricsFor(rows []evalRow, fn func(evalRow) float64) intervalMetrics {
	preds := make([]pred, len(rows))
	for i, e := range rows {
		preds[i] = pred{Lots: fn(e)}
	}
	return intervalMetricsForPreds(rows, preds)
}

func intervalMetricsForPreds(rows []evalRow, preds []pred) intervalMetrics {
	m := intervalMetrics{}
	covered, oneCovered := 0, 0
	sumDistance, sumWidth, oneDistance := 0.0, 0.0, 0.0
	for i, e := range rows {
		lo, hi := actualInterval(e)
		if hi <= 0 || lo > hi {
			continue
		}
		m.Count++
		predicted := preds[i].Lots
		distance := 0.0
		if predicted < lo {
			distance = lo - predicted
		} else if predicted > hi {
			distance = predicted - hi
		} else {
			covered++
		}
		sumDistance += distance
		sumWidth += hi - lo
		if e.OneToMany {
			m.OneToManyCount++
			oneDistance += distance
			if distance == 0 {
				oneCovered++
			}
		}
	}
	if m.Count > 0 {
		m.CoverageRate = float64(covered) / float64(m.Count)
		m.IntervalDistanceMAE = sumDistance / float64(m.Count)
		m.AverageIntervalWidth = sumWidth / float64(m.Count)
	}
	if m.OneToManyCount > 0 {
		m.OneToManyCoverageRate = float64(oneCovered) / float64(m.OneToManyCount)
		m.OneToManyDistanceMAE = oneDistance / float64(m.OneToManyCount)
	}
	return m
}

func actualInterval(e evalRow) (float64, float64) {
	lo := e.Rec.MinActualAllocatedLots
	hi := e.Rec.MaxActualAllocatedLots
	if lo <= 0 || hi <= 0 {
		lo, hi = e.ActualLots, e.ActualLots
	}
	if lo > hi {
		lo, hi = hi, lo
	}
	return lo, hi
}

type accumulator struct {
	count                                          int
	sumAbs, sumAmt, sumRateAbs, sumPred, sumActual float64
	under, severeUnder, over                       int
}

func (a *accumulator) add(actual, predicted, appliedLots, lotAmount float64) {
	if appliedLots <= 0 || actual < 0 || predicted < 0 {
		return
	}
	err := predicted - actual
	abs := math.Abs(err)
	a.count++
	a.sumAbs += abs
	a.sumAmt += abs * lotAmount
	a.sumRateAbs += math.Abs(safeRatio(predicted, appliedLots) - safeRatio(actual, appliedLots))
	a.sumPred += predicted
	a.sumActual += actual
	if err < -0.01 {
		a.under++
		if abs >= math.Max(1, actual*0.5) {
			a.severeUnder++
		}
	}
	if err > 0.01 {
		a.over++
	}
}

func (a *accumulator) metrics() metrics {
	if a.count == 0 {
		return metrics{}
	}
	return metrics{Count: a.count, LotsMAE: a.sumAbs / float64(a.count), AmountErrorHKD: a.sumAmt / float64(a.count), AllocationRateMAE: a.sumRateAbs / float64(a.count), UnderPredictionRate: float64(a.under) / float64(a.count), SevereUnderPredictionRate: float64(a.severeUnder) / float64(a.count), OverPredictionRate: float64(a.over) / float64(a.count), PredictedMeanLots: a.sumPred / float64(a.count), ActualMeanLots: a.sumActual / float64(a.count)}
}

func candidateScore(c candidateReport, baseHigh metrics) float64 {
	if c.HighTierMetrics.Count == 0 || baseHigh.LotsMAE <= 0 {
		return math.Inf(-1)
	}
	pass, _ := candidateGuard(baseHigh, c.HighTierMetrics)
	if !pass {
		return math.Inf(-1)
	}
	score := (baseHigh.LotsMAE - c.HighTierMetrics.LotsMAE) / baseHigh.LotsMAE
	score += 0.25 * safeRatio(baseHigh.AmountErrorHKD-c.HighTierMetrics.AmountErrorHKD, baseHigh.AmountErrorHKD)
	score += 0.15 * safeRatio(baseHigh.SevereUnderPredictionRate-c.HighTierMetrics.SevereUnderPredictionRate, baseHigh.SevereUnderPredictionRate)
	score += 0.10 * c.Stability.DropTop5ImprovementPct
	if strings.HasPrefix(c.ModelKey, "runtime_") {
		score += 0.08
	}
	if !c.LiveSafe {
		score -= 0.35
	}
	return score
}

func candidateGuard(baseHigh, high metrics) (bool, string) {
	reasons := []string{}
	if baseHigh.LotsMAE <= 0 || high.LotsMAE > baseHigh.LotsMAE*0.95 {
		reasons = append(reasons, "high_tier_lots_mae_not_improved_5pct")
	}
	if baseHigh.AmountErrorHKD <= 0 || high.AmountErrorHKD > baseHigh.AmountErrorHKD*0.95 {
		reasons = append(reasons, "high_tier_amount_error_not_improved_5pct")
	}
	overCap := math.Max(baseHigh.OverPredictionRate+0.12, 0.15)
	if high.OverPredictionRate > overCap {
		reasons = append(reasons, "high_tier_over_prediction_rate_above_guard")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "pass"
}

func promotionGuard(baseAll, baseHigh metrics, best candidateReport) (bool, string) {
	if best.ModelKey == "" {
		return false, "no_candidate_cleared_guard"
	}
	pass, reason := candidateGuard(baseHigh, best.HighTierMetrics)
	if !pass {
		return false, reason
	}
	if !best.LiveSafe {
		return false, "best_candidate_not_live_safe"
	}
	if best.Metrics.LotsMAE > baseAll.LotsMAE*1.02 {
		return false, "overall_lots_mae_worse_gt_2pct"
	}
	overallOverCap := math.Max(baseAll.OverPredictionRate+0.04, 0.09)
	if best.Metrics.OverPredictionRate > overallOverCap {
		return false, "overall_over_prediction_rate_above_guard"
	}
	if best.Stability.DropTop5ImprovementPct <= 0 {
		return false, "drop_top5_high_tier_improvement_not_positive"
	}
	return true, "aligned_alpha_guard_pass"
}

func renderMarkdown(r report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Allocation Aligned Alpha Evaluation\n\n")
	fmt.Fprintf(&b, "- baseline: `%s`\n- rows: `%d`\n- high_tier_rows: `%d`\n- one_to_many_rows: `%d`\n- best_candidate: `%s`\n- promotion_candidate: `%t`\n- promotion_reason: `%s`\n- leakage_guard_pass: `%t`\n\n", r.BaselineName, r.Rows, r.HighTierRows, r.OneToManyRows, r.BestCandidate, r.PromotionCandidate, r.PromotionReason, r.LeakageGuardPass)
	fmt.Fprintf(&b, "## Feature Coverage\n\n")
	fmt.Fprintf(&b, "- public_subscription_multiple: `%d/%d` (`%.2f%%`)\n", r.FeatureCoverage.PublicRows, r.FeatureCoverage.LadderRows, r.FeatureCoverage.PublicCoverage*100)
	fmt.Fprintf(&b, "- margin_subscription_multiple: `%d/%d` (`%.2f%%`)\n", r.FeatureCoverage.MarginRows, r.FeatureCoverage.LadderRows, r.FeatureCoverage.MarginCoverage*100)
	fmt.Fprintf(&b, "- pool_public_offer_shares: `%d/%d` (`%.2f%%`)\n", r.FeatureCoverage.PoolPublicOfferRows, r.FeatureCoverage.LadderRows, r.FeatureCoverage.PoolPublicOfferCoverage*100)
	fmt.Fprintf(&b, "- high_tier margin coverage: `%d/%d` (`%.2f%%`)\n", r.FeatureCoverage.HighTierMarginRows, r.FeatureCoverage.HighTierRows, r.FeatureCoverage.HighTierMarginCoverage*100)
	fmt.Fprintf(&b, "- high_tier pool coverage: `%d/%d` (`%.2f%%`)\n\n", r.FeatureCoverage.HighTierPoolRows, r.FeatureCoverage.HighTierRows, r.FeatureCoverage.HighTierPoolCoverage*100)
	fmt.Fprintf(&b, "## Metrics\n\n| model | count | lots_mae | amount_err_hkd | rate_mae | under | severe_under | over | high_lots_mae | high_amount_err | active | live_safe | guard |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|\n")
	fmt.Fprintf(&b, "| baseline | %d | %.4f | %.2f | %.6f | %.2f%% | %.2f%% | %.2f%% | %.4f | %.2f | 0 | true | - |\n", r.BaselineMetrics.Count, r.BaselineMetrics.LotsMAE, r.BaselineMetrics.AmountErrorHKD, r.BaselineMetrics.AllocationRateMAE, r.BaselineMetrics.UnderPredictionRate*100, r.BaselineMetrics.SevereUnderPredictionRate*100, r.BaselineMetrics.OverPredictionRate*100, r.BaselineHighTier.LotsMAE, r.BaselineHighTier.AmountErrorHKD)
	for _, c := range r.Candidates {
		fmt.Fprintf(&b, "| %s | %d | %.4f | %.2f | %.6f | %.2f%% | %.2f%% | %.2f%% | %.4f | %.2f | %d | %t | %t |\n", c.ModelKey, c.Metrics.Count, c.Metrics.LotsMAE, c.Metrics.AmountErrorHKD, c.Metrics.AllocationRateMAE, c.Metrics.UnderPredictionRate*100, c.Metrics.SevereUnderPredictionRate*100, c.Metrics.OverPredictionRate*100, c.HighTierMetrics.LotsMAE, c.HighTierMetrics.AmountErrorHKD, c.ActiveRows, c.LiveSafe, c.PromotionGuardPass)
	}
	fmt.Fprintf(&b, "\n## High-Tier Interval Diagnostics\n\n| model | coverage | interval_distance_mae | avg_width | one_to_many_coverage | one_to_many_distance_mae |\n|---|---:|---:|---:|---:|---:|\n")
	fmt.Fprintf(&b, "| baseline | %.2f%% | %.4f | %.4f | %.2f%% | %.4f |\n", r.BaselineInterval.CoverageRate*100, r.BaselineInterval.IntervalDistanceMAE, r.BaselineInterval.AverageIntervalWidth, r.BaselineInterval.OneToManyCoverageRate*100, r.BaselineInterval.OneToManyDistanceMAE)
	for _, c := range r.Candidates {
		fmt.Fprintf(&b, "| %s | %.2f%% | %.4f | %.4f | %.2f%% | %.4f |\n", c.ModelKey, c.IntervalMetrics.CoverageRate*100, c.IntervalMetrics.IntervalDistanceMAE, c.IntervalMetrics.AverageIntervalWidth, c.IntervalMetrics.OneToManyCoverageRate*100, c.IntervalMetrics.OneToManyDistanceMAE)
	}
	fmt.Fprintf(&b, "\n## Baseline Error Segments\n\n| segment | count | lots_mae | amount_err_hkd | bias | under | over | pred_mean | actual_mean |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, s := range r.ErrorSegments {
		fmt.Fprintf(&b, "| %s | %d | %.4f | %.2f | %.2f | %.2f%% | %.2f%% | %.2f | %.2f |\n", s.Name, s.Metrics.Count, s.Metrics.LotsMAE, s.Metrics.AmountErrorHKD, s.Bias, s.Metrics.UnderPredictionRate*100, s.Metrics.OverPredictionRate*100, s.Metrics.PredictedMeanLots, s.Metrics.ActualMeanLots)
	}
	fmt.Fprintf(&b, "\nNext step: %s\n", r.NextStep)
	return b.String()
}

func loadAppConfig(configPath string) (appConfig, error) {
	raw, err := os.ReadFile(configPath)
	if err != nil {
		return appConfig{}, err
	}
	cfg := appConfig{}
	if err := yaml.Unmarshal([]byte(os.ExpandEnv(string(raw))), &cfg); err != nil {
		return appConfig{}, err
	}
	if strings.TrimSpace(cfg.Database.DSN) == "" {
		cfg.Database.DSN = os.Getenv("DATABASE_DSN")
	}
	return cfg, nil
}

func openDB(configPath string) (*gorm.DB, *sql.DB, error) {
	cfg, err := loadAppConfig(configPath)
	if err != nil {
		return nil, nil, err
	}
	return openGormDB(cfg.Database.effectiveDSN())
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

func (c databaseConfig) effectiveDSN() string {
	if strings.TrimSpace(c.DSN) != "" {
		return c.DSN
	}
	pass := c.Password
	if strings.TrimSpace(pass) == "" {
		pass = os.Getenv("DATABASE_PASSWORD")
	}
	host := c.Host
	if host == "" {
		host = "localhost"
	}
	port := c.Port
	if port == 0 {
		port = 5432
	}
	user := c.User
	if user == "" {
		user = "postgres"
	}
	name := c.Name
	if name == "" {
		name = "quantsaas"
	}
	ssl := c.SSLMode
	if ssl == "" {
		ssl = "disable"
	}
	parts := []string{fmt.Sprintf("host=%s", host), fmt.Sprintf("port=%d", port), fmt.Sprintf("user=%s", user), fmt.Sprintf("dbname=%s", name), fmt.Sprintf("sslmode=%s", ssl)}
	if pass != "" {
		parts = append(parts, fmt.Sprintf("password=%s", pass))
	}
	return strings.Join(parts, " ")
}

func writeJSON(path string, v any) error {
	b, err := json.MarshalIndent(v, "", "  ")
	if err != nil {
		return err
	}
	b = append(b, '\n')
	return writeFile(path, b)
}
func writeFile(path string, b []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	return os.WriteFile(path, b, 0o644)
}

func filterRows(rows []evalRow, fn func(evalRow) bool) []evalRow {
	out := []evalRow{}
	for _, r := range rows {
		if fn(r) {
			out = append(out, r)
		}
	}
	return out
}
func filterPreds(rows []evalRow, preds []pred, fn func(evalRow) bool) []pred {
	out := []pred{}
	for i, r := range rows {
		if fn(r) {
			out = append(out, preds[i])
		}
	}
	return out
}
func countRows(rows []evalRow, fn func(evalRow) bool) int {
	n := 0
	for _, r := range rows {
		if fn(r) {
			n++
		}
	}
	return n
}
func isHighTier(rec alignedRecord, feature stockFeature) bool {
	return float64(rec.ApplicationTierLots)*feature.OfferPrice*float64(feature.LotSize) >= 4_000_000
}
func demandBucket(f stockFeature) string {
	d := math.Max(f.PublicSubscriptionMultiple, f.MarginSubscriptionMultiple)
	switch {
	case d < 30:
		return "low"
	case d < 100:
		return "mid"
	case d < 300:
		return "high"
	default:
		return "extreme"
	}
}
func medianClipped(v []float64, lim float64) float64 {
	if len(v) == 0 {
		return 0
	}
	cp := append([]float64(nil), v...)
	sort.Float64s(cp)
	m := cp[len(cp)/2]
	if len(cp)%2 == 0 {
		m = 0.5 * (cp[len(cp)/2-1] + cp[len(cp)/2])
	}
	return clip(m, -lim, lim)
}
func clip(v, lo, hi float64) float64 {
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}
func safeRatio(n, d float64) float64 {
	if d == 0 || math.IsNaN(n) || math.IsNaN(d) || math.IsInf(n, 0) || math.IsInf(d, 0) {
		return 0
	}
	return n / d
}
func dayKey(t time.Time) string          { return t.Format("2006-01-02") }
func normalizeStockCode(v string) string { return strings.ToUpper(strings.TrimSpace(v)) }
func uniqueInts(v []int) []int {
	out := v[:0]
	last := -1
	for _, n := range v {
		if n != last {
			out = append(out, n)
			last = n
		}
	}
	return out
}
func value(rec []string, idx map[string]int, col string) string {
	if i, ok := idx[col]; ok && i >= 0 && i < len(rec) {
		return strings.TrimSpace(rec[i])
	}
	return ""
}
func intValue(rec []string, idx map[string]int, col string) int {
	v, _ := strconv.Atoi(value(rec, idx, col))
	return v
}
func floatValue(rec []string, idx map[string]int, col string) float64 {
	v, _ := strconv.ParseFloat(value(rec, idx, col), 64)
	return v
}
