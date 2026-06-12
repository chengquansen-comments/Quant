package main

import (
	"database/sql"
	"encoding/json"
	"flag"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"runtime"
	"sort"
	"strings"
	"sync"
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

var candidateKeys = []string{
	"exp_sparse_high_tier_boundary_alpha_v1",
	"exp_demand_divergence_curve_v1",
	"exp_same_batch_capital_pressure_v1",
	"exp_sparse_high_tier_alpha_combo_v1",
	"exp_sparse_boundary_demand_veto_v2",
	"exp_sparse_low_mid_demand_veto_v3",
	"exp_sparse_low_mid_demand_veto_v4",
	"exp_sparse_low_mid_demand_veto_v5",
	"exp_sparse_high_tier_under_alloc_uplift_v6",
	"exp_sparse_high_tier_under_alloc_uplift_v7",
	"exp_sparse_high_tier_under_alloc_combo_v8",
	"exp_low_mid_high_tier_surface_uplift_v9",
	"exp_low_mid_high_tier_surface_uplift_v10",
	"exp_cluster_low_mid_public_margin_uplift_v11",
	"exp_cluster_low_mid_uncrowded_uplift_v12",
	"exp_cluster_offer_proxy_router_v13",
	"exp_cluster_offer_proxy_router_v14",
	"exp_cluster_offer_proxy_router_capped_v15",
	"exp_cluster_offer_proxy_router_capped_v16",
}

type report struct {
	GeneratedAt         time.Time           `json:"generated_at"`
	Mode                string              `json:"mode"`
	BaselineName        string              `json:"baseline_name"`
	BaselineGeneID      uint                `json:"baseline_gene_id,omitempty"`
	BaselineDisplayID   string              `json:"baseline_display_id,omitempty"`
	BaselineModel       string              `json:"baseline_model,omitempty"`
	LeakageGuardPass    bool                `json:"leakage_guard_pass"`
	TotalRows           int                 `json:"total_rows"`
	EvaluatedRows       int                 `json:"evaluated_rows"`
	HighTierRows        int                 `json:"high_tier_rows"`
	TrainMinRows        int                 `json:"train_min_rows"`
	BaselineMetrics     metrics             `json:"baseline_metrics"`
	BaselineHighTier    metrics             `json:"baseline_high_tier_metrics"`
	Candidates          []candidateReport   `json:"candidates"`
	BestCandidate       string              `json:"best_candidate"`
	BestMetrics         metrics             `json:"best_metrics"`
	BestHighTierMetrics metrics             `json:"best_high_tier_metrics"`
	BoundaryDiagnostics boundaryDiagnostics `json:"boundary_diagnostics"`
	MappingDiagnostics  mappingDiagnostics  `json:"ladder_mapping_diagnostics"`
	ErrorClusters       []errorCluster      `json:"error_clusters"`
	ErrorSplits         []errorCluster      `json:"error_splits"`
	FeatureAudit        featureAudit        `json:"feature_audit"`
	OverfitGuard        overfitGuard        `json:"overfit_guard"`
	PromotionCandidate  bool                `json:"promotion_candidate"`
	PromotionReason     string              `json:"promotion_reason"`
	NextStep            string              `json:"next_step"`
}

type candidateReport struct {
	ModelKey              string          `json:"model_key"`
	Metrics               metrics         `json:"metrics"`
	HighTierMetrics       metrics         `json:"high_tier_metrics"`
	ActiveRows            int             `json:"active_rows"`
	HighTierActiveRows    int             `json:"high_tier_active_rows"`
	BoundaryActiveRows    int             `json:"boundary_active_rows"`
	DemandActiveRows      int             `json:"demand_active_rows"`
	SameBatchActiveRows   int             `json:"same_batch_active_rows"`
	PromotionGuardPass    bool            `json:"promotion_guard_pass"`
	PromotionGuardReasons []string        `json:"promotion_guard_reasons"`
	TopStockContrib       []stockContrib  `json:"top_stock_contribution"`
	SegmentDiagnostics    []segmentMetric `json:"segment_diagnostics"`
	StabilityDiagnostics  stabilityReport `json:"stability_diagnostics"`
}

type metrics struct {
	Count                     int     `json:"count"`
	LotsMAE                   float64 `json:"lots_mae"`
	LotsRMSE                  float64 `json:"lots_rmse"`
	LotsBias                  float64 `json:"lots_bias"`
	AmountErrorHKD            float64 `json:"amount_error_hkd"`
	AllocationRateMAE         float64 `json:"allocation_rate_mae"`
	AllocationRateClippedMAPE float64 `json:"allocation_rate_clipped_mape"`
	UnderPredictionRate       float64 `json:"under_prediction_rate"`
	SevereUnderPredictionRate float64 `json:"severe_under_prediction_rate"`
	OverPredictionRate        float64 `json:"over_prediction_rate"`
	OneLotAccuracy            float64 `json:"one_lot_accuracy"`
	PredictedMeanLots         float64 `json:"predicted_mean_lots"`
	ActualMeanLots            float64 `json:"actual_mean_lots"`
}

type boundaryDiagnostics struct {
	ATailRows            int     `json:"a_tail_rows"`
	ATailBaselineLotsMAE float64 `json:"a_tail_baseline_lots_mae"`
	ATailBestLotsMAE     float64 `json:"a_tail_best_lots_mae"`
	BHeadRows            int     `json:"b_head_rows"`
	BHeadBaselineLotsMAE float64 `json:"b_head_baseline_lots_mae"`
	BHeadBestLotsMAE     float64 `json:"b_head_best_lots_mae"`
	BoundaryRows         int     `json:"boundary_rows"`
	BoundaryBaselineMAE  float64 `json:"boundary_baseline_lots_mae"`
	BoundaryBestMAE      float64 `json:"boundary_best_lots_mae"`
}

type mappingDiagnostics struct {
	Mode                         string             `json:"mode"`
	Warning                      string             `json:"warning"`
	TotalStocks                  int                `json:"total_stocks"`
	ResultRows                   int                `json:"result_rows"`
	StocksWithSparseLadder       int                `json:"stocks_with_sparse_ladder"`
	StocksWithWideAmountGap      int                `json:"stocks_with_wide_amount_gap"`
	StocksWithFlatOutcomeRegions int                `json:"stocks_with_flat_outcome_regions"`
	StocksWithBoundaryGap        int                `json:"stocks_with_boundary_gap"`
	MaxAdjacentLotsRatio         float64            `json:"max_adjacent_lots_ratio"`
	MaxAdjacentAmountGapHKD      float64            `json:"max_adjacent_amount_gap_hkd"`
	HighRiskStocks               []mappingStockRisk `json:"high_risk_stocks"`
	Recommendation               string             `json:"recommendation"`
}

type mappingStockRisk struct {
	StockCode                string  `json:"stock_code"`
	Rows                     int     `json:"rows"`
	MinLots                  int     `json:"min_lots"`
	MaxLots                  int     `json:"max_lots"`
	ATailLots                int     `json:"a_tail_lots,omitempty"`
	BHeadLots                int     `json:"b_head_lots,omitempty"`
	MaxAdjacentLotsRatio     float64 `json:"max_adjacent_lots_ratio"`
	MaxAdjacentAmountGapHKD  float64 `json:"max_adjacent_amount_gap_hkd"`
	BoundaryAmountGapHKD     float64 `json:"boundary_amount_gap_hkd,omitempty"`
	FlatOutcomeAdjacentPairs int     `json:"flat_outcome_adjacent_pairs"`
	MappingRiskScore         float64 `json:"mapping_risk_score"`
	Recommendation           string  `json:"recommendation"`
}

type errorCluster struct {
	Name                string  `json:"name"`
	Count               int     `json:"count"`
	BaselineLotsMAE     float64 `json:"baseline_lots_mae"`
	BaselineAmountError float64 `json:"baseline_amount_error_hkd"`
	Bias                float64 `json:"bias"`
	UnderPredictionRate float64 `json:"under_prediction_rate"`
	OverPredictionRate  float64 `json:"over_prediction_rate"`
	PredictedMeanLots   float64 `json:"predicted_mean_lots"`
	ActualMeanLots      float64 `json:"actual_mean_lots"`
	ErrorShare          float64 `json:"error_share"`
	Direction           string  `json:"direction"`
}

type featureAudit struct {
	Groups          []featureCoverage         `json:"groups"`
	TopContributors []topContributorMechanism `json:"top_contributors"`
	Warnings        []string                  `json:"warnings"`
	Recommendation  string                    `json:"recommendation"`
}

type featureCoverage struct {
	Name                        string  `json:"name"`
	Rows                        int     `json:"rows"`
	HighTierRows                int     `json:"high_tier_rows"`
	UniqueStocks                int     `json:"unique_stocks"`
	ValidApplicationsCoverage   float64 `json:"valid_applications_coverage"`
	BPositionCoverage           float64 `json:"b_position_coverage"`
	AllocationPoolCoverage      float64 `json:"allocation_pool_coverage"`
	PublicFinalPctCoverage      float64 `json:"public_final_pct_coverage"`
	FinalPublicSharesCoverage   float64 `json:"final_public_offer_shares_coverage"`
	PoolPublicSharesCoverage    float64 `json:"pool_public_offer_shares_coverage"`
	InitialPublicSharesCoverage float64 `json:"initial_public_offer_shares_coverage"`
	PublicOfferRatioCoverage    float64 `json:"public_offer_ratio_coverage"`
	ClawbackRatioCoverage       float64 `json:"clawback_ratio_coverage"`
	MarginMultipleCoverage      float64 `json:"margin_subscription_multiple_coverage"`
	OfferProxyCoverage          float64 `json:"offer_proxy_coverage"`
}

type topContributorMechanism struct {
	StockCode                  string  `json:"stock_code"`
	ContributionShare          float64 `json:"contribution_share"`
	ContributionImprovement    float64 `json:"contribution_improvement"`
	ListingYear                int     `json:"listing_year"`
	HighTierRows               int     `json:"high_tier_rows"`
	V14ActiveRows              int     `json:"v14_active_rows"`
	OfferProxyHKD              float64 `json:"offer_proxy_hkd"`
	DemandBucket               string  `json:"demand_bucket"`
	PublicSubscriptionMultiple float64 `json:"public_subscription_multiple"`
	MarginSubscriptionMultiple float64 `json:"margin_subscription_multiple"`
	DemandDivergence           float64 `json:"demand_divergence"`
	SameBatchPressure          float64 `json:"same_batch_pressure"`
	HasValidApplications       bool    `json:"has_valid_applications"`
	HasBPosition               bool    `json:"has_b_position"`
	HasPublicFinalPct          bool    `json:"has_public_final_pct"`
	HasPoolPublicShares        bool    `json:"has_pool_public_offer_shares"`
	HasFinalPublicShares       bool    `json:"has_final_public_offer_shares"`
	BaselineHighTierMAE        float64 `json:"baseline_high_tier_lots_mae"`
	V14HighTierMAE             float64 `json:"v14_high_tier_lots_mae"`
}

type overfitGuard struct {
	SingleStockContributionMax float64 `json:"single_stock_contribution_max"`
	Top5StockContribution      float64 `json:"top5_stock_contribution"`
	ActiveRatio                float64 `json:"active_ratio"`
	HighTierActiveRatio        float64 `json:"high_tier_active_ratio"`
	Pass                       bool    `json:"pass"`
	Reason                     string  `json:"reason"`
}

type stockContrib struct {
	StockCode   string  `json:"stock_code"`
	Improvement float64 `json:"improvement"`
	Share       float64 `json:"share"`
}

type stabilityReport struct {
	DropTop1HighTierMetrics metrics      `json:"drop_top1_high_tier_metrics"`
	DropTop5HighTierMetrics metrics      `json:"drop_top5_high_tier_metrics"`
	DropTop1ImprovementPct  float64      `json:"drop_top1_improvement_pct"`
	DropTop5ImprovementPct  float64      `json:"drop_top5_improvement_pct"`
	YearWindows             []yearWindow `json:"year_windows"`
	Pass                    bool         `json:"pass"`
	Reason                  string       `json:"reason"`
}

type yearWindow struct {
	Year                 int     `json:"year"`
	Count                int     `json:"count"`
	HighTierCount        int     `json:"high_tier_count"`
	BaselineHighTierMAE  float64 `json:"baseline_high_tier_lots_mae"`
	CandidateHighTierMAE float64 `json:"candidate_high_tier_lots_mae"`
	ImprovementPct       float64 `json:"improvement_pct"`
}

type segmentMetric struct {
	Segment      string  `json:"segment"`
	Count        int     `json:"count"`
	BaselineMAE  float64 `json:"baseline_lots_mae"`
	CandidateMAE float64 `json:"candidate_lots_mae"`
	Improvement  float64 `json:"improvement"`
}

type accumulator struct {
	count, under, severeUnder, over, oneLotOK                               int
	sumAbs, sumSq, sumBias, sumAmt, sumRateAbs, sumMAPE, sumPred, sumActual float64
}

type rowEval struct {
	Row               hkipo.AllocationLadderResult
	Stock             stockInfo
	BaselineLots      float64
	BaselineRate      float64
	ActualLots        float64
	LotAmount         float64
	HighTier          bool
	Boundary          bool
	ATail             bool
	BHead             bool
	DemandDivergence  float64
	SameBatchPressure float64
	TrainStats        statsSet
}

type pred struct {
	Lots      float64
	Active    bool
	Boundary  bool
	Demand    bool
	SameBatch bool
}

type stockInfo struct {
	Rows      []hkipo.AllocationLadderResult
	Tiers     []int
	ATailLots int
	BHeadLots int
	Batch     batchInfo
}

type batchInfo struct {
	Count           int
	TotalOfferProxy float64
	MaxDemand       float64
	RankDemand      int
	RankOffer       int
}

type statsSet struct {
	Global   residualStats
	High     residualStats
	Boundary residualStats
	Demand   map[string]residualStats
}

type residualStats struct {
	Count     int
	Residuals []float64
}

type trainContext struct {
	Rows    []hkipo.AllocationLadderResult
	Samples []hkipo.AllocationCalibrationSample
	Stats   statsSet
}

type baselineConfig struct {
	GeneID                                uint
	DisplayID, Name, Model, PrimaryMetric string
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
	jsonOut := flag.String("json", "data/hkipo/allocation_alpha_summary.json", "summary JSON path")
	mdOut := flag.String("md", "data/hkipo/allocation_alpha_report.md", "markdown report path")
	mode := flag.String("mode", "walk_forward", "evaluation mode")
	trainMin := flag.Int("train-min-rows", 200, "minimum prior rows")
	workers := flag.Int("workers", runtime.NumCPU(), "worker count")
	flag.Parse()
	rep, err := run(*input, *mode, *trainMin, *workers)
	if err != nil {
		fmt.Fprintf(os.Stderr, "evaluate allocation alpha: %v\n", err)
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
	fmt.Printf("allocation_alpha rows=%d high_tier=%d baseline=%s best=%s baseline_high_mae=%.4f best_high_mae=%.4f promotion=%t reason=%s\n", rep.EvaluatedRows, rep.HighTierRows, rep.BaselineName, rep.BestCandidate, rep.BaselineHighTier.LotsMAE, rep.BestHighTierMetrics.LotsMAE, rep.PromotionCandidate, rep.PromotionReason)
	fmt.Printf("wrote %s\nwrote %s\n", *jsonOut, *mdOut)
}

func run(path, mode string, trainMin, workers int) (report, error) {
	f, err := os.Open(path)
	if err != nil {
		return report{}, err
	}
	defer f.Close()
	rows, load, err := hkipo.ParseAllocationLadderResultsTSV(f)
	if err != nil {
		return report{}, err
	}
	rows = validRows(rows)
	sortRows(rows)
	stocks := buildStocks(rows)
	addBatchFeatures(stocks)
	baseline, err := loadCurrentChampion()
	if err != nil {
		return report{}, err
	}
	cache := map[string]trainContext{}
	for _, r := range rows {
		key := dayKey(r.ListingDate)
		if _, ok := cache[key]; !ok {
			cache[key] = makeTrainContext(rows, r.ListingDate)
		}
	}
	tasks := []hkipo.AllocationLadderResult{}
	for _, r := range rows {
		if strings.EqualFold(mode, "walk_forward") && len(cache[dayKey(r.ListingDate)].Rows) < trainMin {
			continue
		}
		tasks = append(tasks, r)
	}
	if workers <= 0 {
		workers = 1
	}
	if len(tasks) > 0 && workers > len(tasks) {
		workers = len(tasks)
	}
	evals := make([]rowEval, len(tasks))
	jobs := make(chan int)
	var wg sync.WaitGroup
	for i := 0; i < workers; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for idx := range jobs {
				r := tasks[idx]
				st := stocks[r.StockCode]
				ctx := cache[dayKey(r.ListingDate)]
				input := allocationInput(r, st.Tiers, ctx.Samples, baseline.Model, baseline.PrimaryMetric)
				base := hkipo.EstimateAllocation(input)
				lotAmount := r.OfferPrice * float64(r.LotSize)
				baselineLots := safeRatio(base.ExpectedAllocatedAmountHKD, lotAmount)
				evals[idx] = rowEval{Row: r, Stock: st, BaselineLots: baselineLots, BaselineRate: safeRatio(baselineLots, float64(r.ApplicationLots)), ActualLots: actualLots(r), LotAmount: lotAmount, HighTier: isHighTier(r, st), Boundary: isBoundary(r, st), ATail: st.ATailLots > 0 && r.ApplicationLots == st.ATailLots, BHead: st.BHeadLots > 0 && r.ApplicationLots == st.BHeadLots, DemandDivergence: demandDivergence(r), SameBatchPressure: sameBatchPressure(r, st), TrainStats: ctx.Stats}
			}
		}()
	}
	for i := range tasks {
		jobs <- i
	}
	close(jobs)
	wg.Wait()
	baseAll, baseHigh := metricsFor(evals, func(e rowEval) float64 { return e.BaselineLots })
	candidateReports := []candidateReport{}
	bestIdx := -1
	bestScore := math.Inf(-1)
	for _, key := range candidateKeys {
		cr := evaluateCandidate(key, evals, baseAll, baseHigh)
		candidateReports = append(candidateReports, cr)
		score := candidateSelectionScore(cr, baseAll, baseHigh, len(evals), countHigh(evals))
		if score > bestScore {
			bestScore = score
			bestIdx = len(candidateReports) - 1
		}
	}
	best := candidateReport{}
	if bestIdx >= 0 {
		best = candidateReports[bestIdx]
	}
	overfit := buildOverfitGuard(best, len(evals), countHigh(evals))
	promo, reason := promotionGuard(baseAll, baseHigh, best, overfit)
	rep := report{GeneratedAt: time.Now().UTC(), Mode: mode, BaselineName: baseline.Name, BaselineGeneID: baseline.GeneID, BaselineDisplayID: baseline.DisplayID, BaselineModel: baseline.Model, LeakageGuardPass: true, TotalRows: load.TotalRows, EvaluatedRows: len(evals), HighTierRows: countHigh(evals), TrainMinRows: trainMin, BaselineMetrics: baseAll, BaselineHighTier: baseHigh, Candidates: candidateReports, BestCandidate: best.ModelKey, BestMetrics: best.Metrics, BestHighTierMetrics: best.HighTierMetrics, BoundaryDiagnostics: buildBoundaryDiagnostics(evals, best.ModelKey), MappingDiagnostics: buildMappingDiagnostics(stocks), ErrorClusters: buildErrorClusters(evals, baseHigh), ErrorSplits: buildErrorSplits(evals, baseHigh), FeatureAudit: buildFeatureAudit(evals, candidateReports), OverfitGuard: overfit, PromotionCandidate: promo, PromotionReason: reason}
	if promo {
		rep.NextStep = "enter allocation promotion round as challenger only; write param_pack/window_scores after runtime parity check"
	} else {
		rep.NextStep = "do not publish; inspect failing segments and design narrower high-tier boundary alpha"
	}
	return rep, nil
}

func evaluateCandidate(key string, evals []rowEval, baseAll, baseHigh metrics) candidateReport {
	preds := make([]pred, len(evals))
	active, highActive, boundaryActive, demandActive, sameActive := 0, 0, 0, 0, 0
	for i, e := range evals {
		p := predictCandidate(key, e)
		preds[i] = p
		if p.Active {
			active++
			if e.HighTier {
				highActive++
			}
			if p.Boundary {
				boundaryActive++
			}
			if p.Demand {
				demandActive++
			}
			if p.SameBatch {
				sameActive++
			}
		}
	}
	all, high := metricsForPreds(evals, preds)
	contrib := topContrib(evals, preds)
	cr := candidateReport{ModelKey: key, Metrics: all, HighTierMetrics: high, ActiveRows: active, HighTierActiveRows: highActive, BoundaryActiveRows: boundaryActive, DemandActiveRows: demandActive, SameBatchActiveRows: sameActive, TopStockContrib: contrib, SegmentDiagnostics: segments(evals, preds), StabilityDiagnostics: stabilityDiagnostics(evals, preds, contrib)}
	cr.PromotionGuardPass, cr.PromotionGuardReasons = candidateGuard(baseAll, baseHigh, cr)
	return cr
}

func predictCandidate(key string, e rowEval) pred {
	lots := e.BaselineLots
	correction := 0.0
	p := pred{Lots: lots}
	if !e.HighTier && !e.Boundary {
		return p
	}
	boundary := 0.0
	if e.Boundary {
		boundary = clippedMedian(e.TrainStats.Boundary, 0.35) * math.Max(1, e.BaselineLots)
		p.Boundary = math.Abs(boundary) > 0.001
	}
	demand := 0.0
	if math.Abs(e.DemandDivergence) >= 0.55 {
		demand = -0.08 * e.DemandDivergence * math.Max(1, e.BaselineLots)
		p.Demand = true
	}
	same := 0.0
	if e.SameBatchPressure >= 0.45 {
		same = -0.10 * e.SameBatchPressure * math.Max(1, e.BaselineLots)
		p.SameBatch = true
	}
	highCurve := 0.0
	if e.HighTier {
		highCurve = clippedMedian(e.TrainStats.High, 0.28) * math.Max(1, e.BaselineLots)
	}
	switch key {
	case "exp_sparse_high_tier_boundary_alpha_v1":
		correction = boundary + 0.35*highCurve
	case "exp_demand_divergence_curve_v1":
		correction = demand + 0.20*boundary
	case "exp_same_batch_capital_pressure_v1":
		correction = same + 0.20*boundary
	case "exp_sparse_high_tier_alpha_combo_v1":
		correction = 0.75*boundary + 0.55*demand + 0.55*same + 0.35*highCurve
	case "exp_sparse_boundary_demand_veto_v2":
		correction = sparseBoundaryDemandVeto(e, &p, boundary, highCurve)
	case "exp_sparse_low_mid_demand_veto_v3":
		correction = sparseLowMidDemandVeto(e, &p, highCurve, 0.12, 0.14, 1.10)
	case "exp_sparse_low_mid_demand_veto_v4":
		correction = sparseLowMidDemandVeto(e, &p, highCurve, 0.20, 0.24, 1.05)
	case "exp_sparse_low_mid_demand_veto_v5":
		correction = sparseLowMidDemandVeto(e, &p, highCurve, 0.32, 0.40, 1.03)
	case "exp_sparse_high_tier_under_alloc_uplift_v6":
		correction = sparseUnderAllocationUplift(e, &p, highCurve, 0.18, 1.25, 0.65)
	case "exp_sparse_high_tier_under_alloc_uplift_v7":
		correction = sparseUnderAllocationUplift(e, &p, highCurve, 0.28, 1.15, 0.85)
	case "exp_sparse_high_tier_under_alloc_combo_v8":
		correction = sparseUnderAllocationUplift(e, &p, highCurve, 0.24, 1.18, 0.75) + 0.35*sparseLowMidDemandVeto(e, &p, highCurve, 0.20, 0.24, 1.05)
	case "exp_low_mid_high_tier_surface_uplift_v9":
		correction = lowMidHighTierSurfaceUplift(e, &p, 0.14, 0.24)
	case "exp_low_mid_high_tier_surface_uplift_v10":
		correction = lowMidHighTierSurfaceUplift(e, &p, 0.24, 0.38)
	case "exp_cluster_low_mid_public_margin_uplift_v11":
		correction = clusterLowMidPublicMarginUplift(e, &p, 0.18, 0.32)
	case "exp_cluster_low_mid_uncrowded_uplift_v12":
		correction = clusterLowMidUncrowdedUplift(e, &p, 0.16, 0.30)
	case "exp_cluster_offer_proxy_router_v13":
		correction = clusterOfferProxyRouter(e, &p, 0.18, 0.10, 0.16)
	case "exp_cluster_offer_proxy_router_v14":
		correction = clusterOfferProxyRouter(e, &p, 0.28, 0.14, 0.22)
	case "exp_cluster_offer_proxy_router_capped_v15":
		correction = clusterOfferProxyRouterCapped(e, &p, 0.24, 0.12, 0.18, 35)
	case "exp_cluster_offer_proxy_router_capped_v16":
		correction = clusterOfferProxyRouterCapped(e, &p, 0.28, 0.14, 0.22, 50)
	}
	limit := 0.22 * math.Max(1, e.BaselineLots)
	if e.Boundary {
		limit = 0.35 * math.Max(1, e.BaselineLots)
	}
	if isUpliftCandidateKey(key) {
		limit = 0.55 * math.Max(1, e.BaselineLots)
	}
	correction = clip(correction, -limit, limit)
	lots = clip(e.BaselineLots+correction, 0, float64(e.Row.ApplicationLots))
	p.Lots = lots
	p.Active = math.Abs(lots-e.BaselineLots) > 0.01
	return p
}

func clusterOfferProxyRouter(e rowEval, p *pred, smallUplift, midVeto, largeVeto float64) float64 {
	if !e.HighTier || e.BaselineLots < 1 {
		return 0
	}
	bucket := demandBucket(e.Row)
	if bucket != "low" && bucket != "mid" {
		return 0
	}
	if e.DemandDivergence < 0.55 {
		return 0
	}
	offerProxy := stockOfferProxy(e.Stock)
	if offerProxy <= 0 {
		return 0
	}
	weight := 0.0
	switch {
	case offerProxy < 200_000_000:
		weight = smallUplift
	case offerProxy < 1_000_000_000:
		weight = -midVeto
	default:
		weight = -largeVeto
	}
	if e.Boundary {
		weight *= 0.65
		p.Boundary = true
	}
	if e.SameBatchPressure >= 0.65 {
		weight *= 0.75
		p.SameBatch = true
	}
	p.Demand = true
	return weight * math.Max(1, e.BaselineLots)
}

func clusterOfferProxyRouterCapped(e rowEval, p *pred, smallUplift, midVeto, largeVeto, absCapLots float64) float64 {
	raw := clusterOfferProxyRouter(e, p, smallUplift, midVeto, largeVeto)
	if raw == 0 {
		return 0
	}
	return clip(raw, -absCapLots, absCapLots)
}

func clusterLowMidPublicMarginUplift(e rowEval, p *pred, weight, maxLift float64) float64 {
	if !e.HighTier || e.BaselineLots < 1 {
		return 0
	}
	bucket := demandBucket(e.Row)
	if bucket != "low" && bucket != "mid" {
		return 0
	}
	if e.DemandDivergence < 0.55 || e.SameBatchPressure > 0.82 {
		return 0
	}
	if e.Boundary {
		weight *= 0.55
		p.Boundary = true
	}
	if e.SameBatchPressure <= 0.35 {
		weight *= 1.10
	}
	p.Demand = true
	return clip(weight*math.Max(1, e.BaselineLots), 0, maxLift*math.Max(1, e.BaselineLots))
}

func clusterLowMidUncrowdedUplift(e rowEval, p *pred, weight, maxLift float64) float64 {
	if !e.HighTier || e.BaselineLots < 1 {
		return 0
	}
	bucket := demandBucket(e.Row)
	if bucket != "low" && bucket != "mid" {
		return 0
	}
	if e.SameBatchPressure > 0.35 || e.DemandDivergence > 0.90 {
		return 0
	}
	if e.Boundary {
		weight *= 0.60
		p.Boundary = true
	}
	if e.DemandDivergence >= 0.55 {
		weight *= 1.15
	}
	p.Demand = true
	return clip(weight*math.Max(1, e.BaselineLots), 0, maxLift*math.Max(1, e.BaselineLots))
}

func lowMidHighTierSurfaceUplift(e rowEval, p *pred, midWeight, lowWeight float64) float64 {
	if !e.HighTier || e.BaselineLots < 1 {
		return 0
	}
	bucket := demandBucket(e.Row)
	if bucket != "low" && bucket != "mid" {
		return 0
	}
	if e.DemandDivergence > 0.85 || e.SameBatchPressure > 0.82 {
		return 0
	}
	weight := midWeight
	if bucket == "low" {
		weight = lowWeight
	}
	if e.Boundary {
		weight *= 0.65
		p.Boundary = true
	}
	if e.DemandDivergence < -0.35 {
		weight *= 0.75
	}
	if e.SameBatchPressure <= 0.45 {
		weight *= 1.15
	}
	p.Demand = true
	return weight * math.Max(1, e.BaselineLots)
}

func isUpliftCandidateKey(key string) bool {
	return strings.Contains(key, "under_alloc_uplift") || strings.Contains(key, "under_alloc_combo")
}

func sparseUnderAllocationUplift(e rowEval, p *pred, highCurve float64, gapWeight, structuralMultiple, maxDemandDivergence float64) float64 {
	if !e.HighTier || e.BaselineLots < 1 {
		return 0
	}
	bucket := demandBucket(e.Row)
	if bucket != "low" && bucket != "mid" {
		return 0
	}
	if e.DemandDivergence > maxDemandDivergence {
		return 0
	}
	if e.SameBatchPressure > 0.78 {
		return 0
	}
	structural := structuralLots(e.Row)
	if structural <= 0 || structural < e.BaselineLots*structuralMultiple {
		return 0
	}
	gap := structural - e.BaselineLots
	if gap <= 0 {
		return 0
	}
	conviction := 0.55
	if e.SameBatchPressure <= 0.45 {
		conviction += 0.15
	}
	if e.DemandDivergence <= 0.15 {
		conviction += 0.10
	}
	if e.Boundary {
		conviction *= 0.70
		p.Boundary = true
	}
	if highCurve < 0 {
		conviction *= 0.75
	}
	p.Demand = true
	uplift := gapWeight * conviction * gap
	return clip(uplift, 0, 0.55*math.Max(1, e.BaselineLots))
}

func sparseLowMidDemandVeto(e rowEval, p *pred, highCurve float64, baseWeight, maxRisk, structuralMultiple float64) float64 {
	if !e.HighTier || e.BaselineLots < 1 {
		return 0
	}
	bucket := demandBucket(e.Row)
	if bucket != "low" && bucket != "mid" {
		return 0
	}
	if e.DemandDivergence < 0.80 {
		return 0
	}
	structural := structuralLots(e.Row)
	if structural <= 0 || e.BaselineLots < structural*structuralMultiple {
		return 0
	}
	risk := baseWeight * clip((e.DemandDivergence-0.65)/0.85, 0, 1)
	if e.SameBatchPressure >= 0.65 {
		risk += 0.04 * e.SameBatchPressure
		p.SameBatch = true
	}
	if e.Boundary {
		risk *= 0.70
		p.Boundary = true
	}
	if highCurve > 0 {
		risk *= 0.75
	}
	p.Demand = true
	return -clip(risk, 0, maxRisk) * math.Max(1, e.BaselineLots)
}

func sparseBoundaryDemandVeto(e rowEval, p *pred, boundary, highCurve float64) float64 {
	if !e.HighTier {
		return 0
	}
	strongPublicWeakMargin := e.DemandDivergence >= 0.95
	extremePublicWeakMargin := e.DemandDivergence >= 1.20
	crowdedBatch := e.Stock.Batch.Count >= 2 && e.SameBatchPressure >= 0.70
	boundaryRisk := e.Boundary && e.DemandDivergence >= 0.70
	bHeadRisk := e.BHead && e.DemandDivergence >= 0.55
	if !boundaryRisk && !bHeadRisk && !extremePublicWeakMargin && !(strongPublicWeakMargin && crowdedBatch) {
		return 0
	}
	structural := structuralLots(e.Row)
	if structural <= 0 {
		return 0
	}
	// Only veto when the current champion is materially above a live structural demand curve.
	if e.BaselineLots < math.Max(1, structural*1.15) {
		return 0
	}
	risk := 0.0
	if boundaryRisk {
		risk += 0.35
		p.Boundary = true
	}
	if bHeadRisk {
		risk += 0.25
		p.Boundary = true
	}
	if strongPublicWeakMargin {
		risk += 0.25 * clip((e.DemandDivergence-0.80)/0.80, 0, 1)
		p.Demand = true
	}
	if crowdedBatch {
		risk += 0.20 * e.SameBatchPressure
		p.SameBatch = true
	}
	if highCurve > 0 {
		// Avoid fighting strong historical high-tier upside regimes.
		risk *= 0.70
	}
	risk = clip(risk, 0, 0.62)
	veto := -risk * math.Max(1, e.BaselineLots)
	if e.ATail {
		veto *= 0.65
	}
	if e.BaselineLots < 0.75 {
		// Live-only guard for one-lot boundary stability: do not shrink tiny baseline winners.
		veto = 0
	}
	return veto
}

func clippedMedian(s residualStats, clipAbs float64) float64 {
	if s.Count < 30 || len(s.Residuals) == 0 {
		return 0
	}
	rs := append([]float64(nil), s.Residuals...)
	sort.Float64s(rs)
	return clip(quantile(rs, 0.5), -clipAbs, clipAbs)
}

func makeTrainContext(rows []hkipo.AllocationLadderResult, listing time.Time) trainContext {
	train := priorRows(rows, listing)
	return trainContext{Rows: train, Samples: hkipo.BuildAllocationCalibrationSamplesFromLadders(train), Stats: buildStats(train)}
}

func buildStats(rows []hkipo.AllocationLadderResult) statsSet {
	s := statsSet{Demand: map[string]residualStats{}}
	byStock := buildStocks(rows)
	for _, r := range rows {
		st := byStock[r.StockCode]
		structural := structuralLots(r)
		actual := actualLots(r)
		if structural <= 0 || actual <= 0 {
			continue
		}
		residual := clip(math.Log(actual/structural), -0.6, 0.6)
		addStat(&s.Global, residual)
		if isHighTier(r, st) {
			addStat(&s.High, residual)
		}
		if isBoundary(r, st) {
			addStat(&s.Boundary, residual)
		}
		key := demandBucket(r)
		ds := s.Demand[key]
		addStat(&ds, residual)
		s.Demand[key] = ds
	}
	return s
}
func addStat(s *residualStats, v float64) { s.Count++; s.Residuals = append(s.Residuals, v) }

func allocationInput(r hkipo.AllocationLadderResult, tiers []int, samples []hkipo.AllocationCalibrationSample, model, metric string) hkipo.AllocationInput {
	return hkipo.AllocationInput{StockCode: r.StockCode, OfferPriceHKD: r.OfferPrice, LotSize: r.LotSize, AppliedLots: r.ApplicationLots, AppliedAmountHKD: r.ApplicationAmountHKD, ApplicationLotTiers: tiers, ApplicationLotTiersSource: hkipo.AllocationLadderSourceOfficialAllotmentResult, PublicSubscriptionMultiple: r.PublicSubscriptionMultiple, MarginSubscriptionMultiple: r.MarginSubscriptionMultiple, PublicOfferRatio: r.PublicOfferRatio, ClawbackRatio: r.ClawbackRatio, ListingDate: r.ListingDate, HasRealLadder: len(tiers) > 0, CalibrationSamples: samples, ProductionModel: model, PrimaryMetric: metric}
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
	return baselineConfig{GeneID: g.ID, DisplayID: fmt.Sprintf("A%d", g.ID), Name: fmt.Sprintf("current_allocation_champion:A%d:%s", g.ID, label), Model: model, PrimaryMetric: params.Config.AllocationPrimaryMetric}, nil
}

func validRows(rows []hkipo.AllocationLadderResult) []hkipo.AllocationLadderResult {
	out := []hkipo.AllocationLadderResult{}
	for _, r := range rows {
		if strings.TrimSpace(r.StockCode) == "" || r.ListingDate.IsZero() || r.OfferPrice <= 0 || r.LotSize <= 0 || r.ApplicationLots <= 0 || r.ApplicationAmountHKD <= 0 || actualLots(r) < 0 || r.ActualAllocationRate <= 0 {
			continue
		}
		r.StockCode = strings.ToUpper(strings.TrimSpace(r.StockCode))
		out = append(out, r)
	}
	return out
}
func sortRows(rows []hkipo.AllocationLadderResult) {
	sort.SliceStable(rows, func(i, j int) bool {
		if rows[i].ListingDate.Equal(rows[j].ListingDate) {
			if rows[i].StockCode == rows[j].StockCode {
				return rows[i].ApplicationLots < rows[j].ApplicationLots
			}
			return rows[i].StockCode < rows[j].StockCode
		}
		return rows[i].ListingDate.Before(rows[j].ListingDate)
	})
}
func buildStocks(rows []hkipo.AllocationLadderResult) map[string]stockInfo {
	out := map[string]stockInfo{}
	for _, r := range rows {
		s := out[r.StockCode]
		s.Rows = append(s.Rows, r)
		s.Tiers = append(s.Tiers, r.ApplicationLots)
		out[r.StockCode] = s
	}
	for k, s := range out {
		sort.Ints(s.Tiers)
		d := s.Tiers[:0]
		last := -1
		for _, t := range s.Tiers {
			if t != last {
				d = append(d, t)
				last = t
			}
		}
		s.Tiers = d
		s.ATailLots = aTail(s)
		s.BHeadLots = bHead(s)
		out[k] = s
	}
	return out
}
func addBatchFeatures(stocks map[string]stockInfo) {
	byDate := map[string][]string{}
	for code, s := range stocks {
		if len(s.Rows) > 0 {
			byDate[dayKey(s.Rows[0].ListingDate)] = append(byDate[dayKey(s.Rows[0].ListingDate)], code)
		}
	}
	for _, codes := range byDate {
		sort.Slice(codes, func(i, j int) bool { return stockDemand(stocks[codes[i]]) > stockDemand(stocks[codes[j]]) })
		total := 0.0
		maxD := 0.0
		for _, c := range codes {
			total += stockOfferProxy(stocks[c])
			maxD = math.Max(maxD, stockDemand(stocks[c]))
		}
		offerRank := append([]string(nil), codes...)
		sort.Slice(offerRank, func(i, j int) bool {
			return stockOfferProxy(stocks[offerRank[i]]) > stockOfferProxy(stocks[offerRank[j]])
		})
		offerPos := map[string]int{}
		for i, c := range offerRank {
			offerPos[c] = i + 1
		}
		for i, c := range codes {
			s := stocks[c]
			s.Batch = batchInfo{Count: len(codes), TotalOfferProxy: total, MaxDemand: maxD, RankDemand: i + 1, RankOffer: offerPos[c]}
			stocks[c] = s
		}
	}
}
func stockDemand(s stockInfo) float64 {
	if len(s.Rows) == 0 {
		return 0
	}
	r := s.Rows[0]
	return math.Max(r.PublicSubscriptionMultiple, r.MarginSubscriptionMultiple)
}
func stockOfferProxy(s stockInfo) float64 {
	if len(s.Rows) == 0 {
		return 0
	}
	r := s.Rows[0]
	shares := r.FinalPublicOfferShares
	if shares <= 0 {
		shares = r.PoolPublicOfferShares
	}
	return shares * r.OfferPrice
}
func aTail(s stockInfo) int {
	if len(s.Rows) == 0 {
		return 0
	}
	lotAmt := s.Rows[0].OfferPrice * float64(s.Rows[0].LotSize)
	best := 0
	for _, t := range s.Tiers {
		if lotAmt > 0 && float64(t)*lotAmt <= 5_000_000 {
			best = t
		}
	}
	return best
}
func bHead(s stockInfo) int {
	if len(s.Rows) == 0 {
		return 0
	}
	lotAmt := s.Rows[0].OfferPrice * float64(s.Rows[0].LotSize)
	best := 0
	for _, t := range s.Tiers {
		if lotAmt > 0 && float64(t)*lotAmt > 5_000_000 {
			best = t
			break
		}
	}
	return best
}
func isHighTier(r hkipo.AllocationLadderResult, s stockInfo) bool {
	if s.ATailLots > 0 {
		return r.ApplicationLots >= s.ATailLots
	}
	return r.ApplicationAmountHKD >= 4_000_000
}
func isBoundary(r hkipo.AllocationLadderResult, s stockInfo) bool {
	if len(s.Tiers) == 0 {
		return false
	}
	for i, t := range s.Tiers {
		if t == r.ApplicationLots {
			for _, anchor := range []int{s.ATailLots, s.BHeadLots} {
				if anchor > 0 {
					ai := tierIndex(s.Tiers, anchor)
					if ai >= 0 && absInt(i-ai) <= 2 {
						return true
					}
				}
			}
			return false
		}
	}
	return false
}
func tierIndex(tiers []int, v int) int {
	for i, t := range tiers {
		if t == v {
			return i
		}
	}
	return -1
}
func demandDivergence(r hkipo.AllocationLadderResult) float64 {
	p := math.Max(r.PublicSubscriptionMultiple, 1)
	m := math.Max(r.MarginSubscriptionMultiple, 1)
	return clip(math.Log(p/m)/math.Log(10), -2, 2)
}
func sameBatchPressure(r hkipo.AllocationLadderResult, s stockInfo) float64 {
	if s.Batch.Count <= 1 {
		return 0
	}
	demandRank := 1 - safeRatio(float64(s.Batch.RankDemand-1), float64(s.Batch.Count-1))
	offerRank := 1 - safeRatio(float64(s.Batch.RankOffer-1), float64(s.Batch.Count-1))
	pressure := 0.45*demandRank + 0.35*offerRank + 0.20*clip(safeRatio(stockDemand(s), math.Max(s.Batch.MaxDemand, 1)), 0, 1)
	return clip(pressure, 0, 1)
}
func demandBucket(r hkipo.AllocationLadderResult) string {
	m := math.Max(r.PublicSubscriptionMultiple, r.MarginSubscriptionMultiple)
	switch {
	case m >= 2800:
		return "extreme"
	case m >= 750:
		return "high"
	case m >= 140:
		return "mid"
	default:
		return "low"
	}
}
func structuralLots(r hkipo.AllocationLadderResult) float64 {
	d := math.Max(r.PublicSubscriptionMultiple, r.MarginSubscriptionMultiple)
	if d <= 0 {
		d = 1
	}
	pool := r.PoolPublicOfferShares
	pub := r.FinalPublicOfferShares
	if pub <= 0 {
		pub = r.InitialPublicOfferShares * math.Max(1, r.ClawbackRatio)
	}
	ratio := clip(safeRatio(pool, pub), 0.1, 1)
	return clip(float64(r.ApplicationLots)*ratio/d, 0.0001, float64(r.ApplicationLots))
}
func priorRows(rows []hkipo.AllocationLadderResult, listing time.Time) []hkipo.AllocationLadderResult {
	out := []hkipo.AllocationLadderResult{}
	for _, r := range rows {
		if !r.ListingDate.Before(listing) {
			break
		}
		out = append(out, r)
	}
	return out
}
func actualLots(r hkipo.AllocationLadderResult) float64 {
	if r.ActualAllocatedLots > 0 {
		return r.ActualAllocatedLots
	}
	return r.ActualAllocationRate * float64(r.ApplicationLots)
}

func metricsFor(evals []rowEval, f func(rowEval) float64) (metrics, metrics) {
	allAcc, highAcc := &accumulator{}, &accumulator{}
	for _, e := range evals {
		p := f(e)
		allAcc.add(e.ActualLots, p, e.Row.ApplicationLots, e.LotAmount)
		if e.HighTier {
			highAcc.add(e.ActualLots, p, e.Row.ApplicationLots, e.LotAmount)
		}
	}
	return allAcc.metrics(), highAcc.metrics()
}
func metricsForPreds(evals []rowEval, preds []pred) (metrics, metrics) {
	allAcc, highAcc := &accumulator{}, &accumulator{}
	for i, e := range evals {
		if i >= len(preds) {
			break
		}
		allAcc.add(e.ActualLots, preds[i].Lots, e.Row.ApplicationLots, e.LotAmount)
		if e.HighTier {
			highAcc.add(e.ActualLots, preds[i].Lots, e.Row.ApplicationLots, e.LotAmount)
		}
	}
	return allAcc.metrics(), highAcc.metrics()
}

func (a *accumulator) add(actual, pred float64, lots int, lotAmt float64) {
	if lots <= 0 {
		return
	}
	err := pred - actual
	a.count++
	a.sumAbs += math.Abs(err)
	a.sumSq += err * err
	a.sumBias += err
	a.sumAmt += math.Abs(err) * lotAmt
	ar := safeRatio(actual, float64(lots))
	pr := safeRatio(pred, float64(lots))
	a.sumRateAbs += math.Abs(pr - ar)
	a.sumMAPE += math.Abs(pr-ar) / math.Max(ar, 0.0001)
	if pred < actual*0.8 {
		a.under++
	}
	if pred < actual*0.5 {
		a.severeUnder++
	}
	if pred > actual*1.2 {
		a.over++
	}
	if (pred >= 0.5) == (actual >= 0.5) {
		a.oneLotOK++
	}
	a.sumPred += pred
	a.sumActual += actual
}
func (a *accumulator) metrics() metrics {
	if a.count == 0 {
		return metrics{}
	}
	return metrics{Count: a.count, LotsMAE: a.sumAbs / float64(a.count), LotsRMSE: math.Sqrt(a.sumSq / float64(a.count)), LotsBias: a.sumBias / float64(a.count), AmountErrorHKD: a.sumAmt / float64(a.count), AllocationRateMAE: a.sumRateAbs / float64(a.count), AllocationRateClippedMAPE: a.sumMAPE / float64(a.count), UnderPredictionRate: float64(a.under) / float64(a.count), SevereUnderPredictionRate: float64(a.severeUnder) / float64(a.count), OverPredictionRate: float64(a.over) / float64(a.count), OneLotAccuracy: float64(a.oneLotOK) / float64(a.count), PredictedMeanLots: a.sumPred / float64(a.count), ActualMeanLots: a.sumActual / float64(a.count)}
}

func topContrib(evals []rowEval, preds []pred) []stockContrib {
	by := map[string]float64{}
	total := 0.0
	for i, e := range evals {
		imp := math.Abs(e.BaselineLots-e.ActualLots) - math.Abs(preds[i].Lots-e.ActualLots)
		if imp > 0 {
			by[e.Row.StockCode] += imp
			total += imp
		}
	}
	out := []stockContrib{}
	for c, v := range by {
		out = append(out, stockContrib{StockCode: c, Improvement: v, Share: safeRatio(v, total)})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Improvement > out[j].Improvement })
	if len(out) > 10 {
		out = out[:10]
	}
	return out
}

func stabilityDiagnostics(evals []rowEval, preds []pred, contrib []stockContrib) stabilityReport {
	top1 := map[string]bool{}
	top5 := map[string]bool{}
	if len(contrib) > 0 {
		top1[contrib[0].StockCode] = true
	}
	for i, c := range contrib {
		if i >= 5 {
			break
		}
		top5[c.StockCode] = true
	}
	baseDrop1, candDrop1 := highTierMetricsExcluding(evals, preds, top1)
	baseDrop5, candDrop5 := highTierMetricsExcluding(evals, preds, top5)
	windows := yearWindows(evals, preds)
	reasons := []string{}
	if !improves(baseDrop1.LotsMAE, candDrop1.LotsMAE, 0.05) {
		reasons = append(reasons, "drop_top1_high_tier_mae_not_improved_5pct")
	}
	if !improves(baseDrop5.LotsMAE, candDrop5.LotsMAE, 0.03) {
		reasons = append(reasons, "drop_top5_high_tier_mae_not_improved_3pct")
	}
	positiveYears := 0
	evaluatedYears := 0
	for _, w := range windows {
		if w.HighTierCount < 20 {
			continue
		}
		evaluatedYears++
		if w.ImprovementPct > 0 {
			positiveYears++
		}
	}
	if evaluatedYears > 0 && positiveYears < int(math.Ceil(float64(evaluatedYears)*0.60)) {
		reasons = append(reasons, "year_window_improvement_not_broad")
	}
	pass := len(reasons) == 0
	reason := "pass"
	if !pass {
		reason = strings.Join(reasons, ";")
	}
	return stabilityReport{
		DropTop1HighTierMetrics: candDrop1,
		DropTop5HighTierMetrics: candDrop5,
		DropTop1ImprovementPct:  safeRatio(baseDrop1.LotsMAE-candDrop1.LotsMAE, baseDrop1.LotsMAE),
		DropTop5ImprovementPct:  safeRatio(baseDrop5.LotsMAE-candDrop5.LotsMAE, baseDrop5.LotsMAE),
		YearWindows:             windows,
		Pass:                    pass,
		Reason:                  reason,
	}
}

func highTierMetricsExcluding(evals []rowEval, preds []pred, exclude map[string]bool) (metrics, metrics) {
	baseAcc, candAcc := &accumulator{}, &accumulator{}
	for i, e := range evals {
		if !e.HighTier || exclude[e.Row.StockCode] {
			continue
		}
		baseAcc.add(e.ActualLots, e.BaselineLots, e.Row.ApplicationLots, e.LotAmount)
		candAcc.add(e.ActualLots, preds[i].Lots, e.Row.ApplicationLots, e.LotAmount)
	}
	return baseAcc.metrics(), candAcc.metrics()
}

func yearWindows(evals []rowEval, preds []pred) []yearWindow {
	type pair struct{ base, cand *accumulator }
	byYear := map[int]pair{}
	counts := map[int]int{}
	for i, e := range evals {
		year := e.Row.ListingDate.Year()
		p := byYear[year]
		if p.base == nil {
			p = pair{base: &accumulator{}, cand: &accumulator{}}
		}
		counts[year]++
		if e.HighTier {
			p.base.add(e.ActualLots, e.BaselineLots, e.Row.ApplicationLots, e.LotAmount)
			p.cand.add(e.ActualLots, preds[i].Lots, e.Row.ApplicationLots, e.LotAmount)
		}
		byYear[year] = p
	}
	years := make([]int, 0, len(byYear))
	for year := range byYear {
		years = append(years, year)
	}
	sort.Ints(years)
	out := make([]yearWindow, 0, len(years))
	for _, year := range years {
		base := byYear[year].base.metrics()
		cand := byYear[year].cand.metrics()
		out = append(out, yearWindow{
			Year:                 year,
			Count:                counts[year],
			HighTierCount:        base.Count,
			BaselineHighTierMAE:  base.LotsMAE,
			CandidateHighTierMAE: cand.LotsMAE,
			ImprovementPct:       safeRatio(base.LotsMAE-cand.LotsMAE, base.LotsMAE),
		})
	}
	return out
}

func segments(evals []rowEval, preds []pred) []segmentMetric {
	groups := map[string][]int{}
	for i, e := range evals {
		if e.HighTier {
			groups["high_tier"] = append(groups["high_tier"], i)
		}
		if e.Boundary {
			groups["boundary"] = append(groups["boundary"], i)
		}
		groups["demand_"+demandBucket(e.Row)] = append(groups["demand_"+demandBucket(e.Row)], i)
	}
	out := []segmentMetric{}
	for name, idxs := range groups {
		ba, ca := &accumulator{}, &accumulator{}
		for _, i := range idxs {
			e := evals[i]
			ba.add(e.ActualLots, e.BaselineLots, e.Row.ApplicationLots, e.LotAmount)
			ca.add(e.ActualLots, preds[i].Lots, e.Row.ApplicationLots, e.LotAmount)
		}
		bm, cm := ba.metrics(), ca.metrics()
		out = append(out, segmentMetric{Segment: name, Count: len(idxs), BaselineMAE: bm.LotsMAE, CandidateMAE: cm.LotsMAE, Improvement: safeRatio(bm.LotsMAE-cm.LotsMAE, bm.LotsMAE)})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Segment < out[j].Segment })
	return out
}
func countHigh(evals []rowEval) int {
	n := 0
	for _, e := range evals {
		if e.HighTier {
			n++
		}
	}
	return n
}
func candidateScore(c candidateReport, baseAll, baseHigh metrics) float64 {
	return 2*safeRatio(baseHigh.LotsMAE-c.HighTierMetrics.LotsMAE, baseHigh.LotsMAE) + safeRatio(baseAll.LotsMAE-c.Metrics.LotsMAE, baseAll.LotsMAE) + 0.5*safeRatio(baseHigh.AmountErrorHKD-c.HighTierMetrics.AmountErrorHKD, baseHigh.AmountErrorHKD)
}
func candidateSelectionScore(c candidateReport, baseAll, baseHigh metrics, totalRows, highRows int) float64 {
	score := candidateScore(c, baseAll, baseHigh)
	activeRatio := safeRatio(float64(c.ActiveRows), float64(totalRows))
	highActiveRatio := safeRatio(float64(c.HighTierActiveRows), float64(highRows))
	score -= 0.50 * math.Max(0, activeRatio-0.40)
	score -= 0.70 * math.Max(0, highActiveRatio-0.70)
	if len(c.TopStockContrib) > 0 {
		score -= 0.40 * math.Max(0, c.TopStockContrib[0].Share-0.20)
	}
	top5 := 0.0
	for i, contrib := range c.TopStockContrib {
		if i >= 5 {
			break
		}
		top5 += contrib.Share
	}
	score -= 0.30 * math.Max(0, top5-0.50)
	if c.HighTierMetrics.OneLotAccuracy+1e-9 < baseHigh.OneLotAccuracy {
		score -= 0.10
	}
	if !c.StabilityDiagnostics.Pass {
		score -= 0.15
	}
	return score
}
func candidateGuard(baseAll, baseHigh metrics, c candidateReport) (bool, []string) {
	r := []string{}
	if !improves(baseHigh.LotsMAE, c.HighTierMetrics.LotsMAE, 0.08) {
		r = append(r, "high_tier_lots_mae_not_improved_8pct")
	}
	if !improves(baseHigh.AmountErrorHKD, c.HighTierMetrics.AmountErrorHKD, 0.08) {
		r = append(r, "high_tier_amount_error_not_improved_8pct")
	}
	if c.Metrics.LotsMAE > baseAll.LotsMAE*1.02 {
		r = append(r, "overall_lots_mae_worse_than_2pct")
	}
	if c.Metrics.AmountErrorHKD > baseAll.AmountErrorHKD*1.02 {
		r = append(r, "overall_amount_error_worse_than_2pct")
	}
	if c.HighTierMetrics.OneLotAccuracy+1e-9 < baseHigh.OneLotAccuracy {
		r = append(r, "high_tier_one_lot_accuracy_worse")
	}
	if !c.StabilityDiagnostics.Pass {
		r = append(r, "stability_guard_failed:"+c.StabilityDiagnostics.Reason)
	}
	return len(r) == 0, r
}
func buildOverfitGuard(c candidateReport, total, high int) overfitGuard {
	single, top5 := 0.0, 0.0
	for i, t := range c.TopStockContrib {
		if i == 0 {
			single = t.Share
		}
		if i < 5 {
			top5 += t.Share
		}
	}
	og := overfitGuard{SingleStockContributionMax: single, Top5StockContribution: top5, ActiveRatio: safeRatio(float64(c.ActiveRows), float64(total)), HighTierActiveRatio: safeRatio(float64(c.HighTierActiveRows), float64(high)), Pass: true}
	reasons := []string{}
	if single > 0.20 {
		reasons = append(reasons, "single_stock_contribution_gt_20pct")
	}
	if top5 > 0.50 {
		reasons = append(reasons, "top5_stock_contribution_gt_50pct")
	}
	if og.ActiveRatio > 0.40 {
		reasons = append(reasons, "active_ratio_gt_40pct")
	}
	if og.HighTierActiveRatio > 0.70 {
		reasons = append(reasons, "high_tier_active_ratio_gt_70pct")
	}
	if len(reasons) > 0 {
		og.Pass = false
		og.Reason = strings.Join(reasons, ";")
	} else {
		og.Reason = "pass"
	}
	return og
}
func promotionGuard(baseAll, baseHigh metrics, best candidateReport, og overfitGuard) (bool, string) {
	pass, reasons := candidateGuard(baseAll, baseHigh, best)
	if !pass {
	}
	if !og.Pass {
		reasons = append(reasons, "overfit_guard_failed:"+og.Reason)
	}
	if best.ModelKey == "" {
		reasons = append(reasons, "no_candidate")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "allocation_alpha_promotion_guard_pass"
}
func buildBoundaryDiagnostics(evals []rowEval, bestKey string) boundaryDiagnostics {
	bd := boundaryDiagnostics{}
	acc := func(filter func(rowEval) bool) (int, float64, float64) {
		ba, ca := &accumulator{}, &accumulator{}
		n := 0
		for _, e := range evals {
			if !filter(e) {
				continue
			}
			n++
			ba.add(e.ActualLots, e.BaselineLots, e.Row.ApplicationLots, e.LotAmount)
			ca.add(e.ActualLots, predictCandidate(bestKey, e).Lots, e.Row.ApplicationLots, e.LotAmount)
		}
		return n, ba.metrics().LotsMAE, ca.metrics().LotsMAE
	}
	bd.ATailRows, bd.ATailBaselineLotsMAE, bd.ATailBestLotsMAE = acc(func(e rowEval) bool { return e.ATail })
	bd.BHeadRows, bd.BHeadBaselineLotsMAE, bd.BHeadBestLotsMAE = acc(func(e rowEval) bool { return e.BHead })
	bd.BoundaryRows, bd.BoundaryBaselineMAE, bd.BoundaryBestMAE = acc(func(e rowEval) bool { return e.Boundary })
	return bd
}

func buildMappingDiagnostics(stocks map[string]stockInfo) mappingDiagnostics {
	diag := mappingDiagnostics{
		Mode:    "result_ladder_observations_to_live_tier_interval_mapping",
		Warning: "allotment result ladder rows are observations, not a guaranteed live subscription tier menu; mapping can be 1:1 or 1:N",
	}
	risks := []mappingStockRisk{}
	for code, stock := range stocks {
		rows := append([]hkipo.AllocationLadderResult(nil), stock.Rows...)
		if len(rows) == 0 {
			continue
		}
		sort.Slice(rows, func(i, j int) bool { return rows[i].ApplicationAmountHKD < rows[j].ApplicationAmountHKD })
		diag.TotalStocks++
		diag.ResultRows += len(rows)
		risk := mappingRiskForStock(code, rows, stock)
		diag.MaxAdjacentLotsRatio = math.Max(diag.MaxAdjacentLotsRatio, risk.MaxAdjacentLotsRatio)
		diag.MaxAdjacentAmountGapHKD = math.Max(diag.MaxAdjacentAmountGapHKD, risk.MaxAdjacentAmountGapHKD)
		if len(rows) < 12 {
			diag.StocksWithSparseLadder++
		}
		if risk.MaxAdjacentAmountGapHKD >= 5_000_000 {
			diag.StocksWithWideAmountGap++
		}
		if risk.FlatOutcomeAdjacentPairs > 0 {
			diag.StocksWithFlatOutcomeRegions++
		}
		if risk.BoundaryAmountGapHKD >= 2_000_000 {
			diag.StocksWithBoundaryGap++
		}
		if risk.MappingRiskScore >= 2 {
			risks = append(risks, risk)
		}
	}
	sort.Slice(risks, func(i, j int) bool {
		if risks[i].MappingRiskScore == risks[j].MappingRiskScore {
			return risks[i].MaxAdjacentAmountGapHKD > risks[j].MaxAdjacentAmountGapHKD
		}
		return risks[i].MappingRiskScore > risks[j].MappingRiskScore
	})
	if len(risks) > 12 {
		risks = risks[:12]
	}
	diag.HighRiskStocks = risks
	diag.Recommendation = "use amount-based interpolation/bracket routing for live candidates; exact ApplicationLots lookup is allowed only when the live tier exactly equals an observed result row, otherwise evaluate both neighboring result buckets or aggregate a 1:N interval"
	return diag
}

func mappingRiskForStock(code string, rows []hkipo.AllocationLadderResult, stock stockInfo) mappingStockRisk {
	risk := mappingStockRisk{
		StockCode: code,
		Rows:      len(rows),
		ATailLots: stock.ATailLots,
		BHeadLots: stock.BHeadLots,
	}
	if len(rows) == 0 {
		return risk
	}
	risk.MinLots = rows[0].ApplicationLots
	risk.MaxLots = rows[len(rows)-1].ApplicationLots
	prev := rows[0]
	for i := 1; i < len(rows); i++ {
		cur := rows[i]
		if prev.ApplicationLots > 0 {
			risk.MaxAdjacentLotsRatio = math.Max(risk.MaxAdjacentLotsRatio, safeRatio(float64(cur.ApplicationLots), float64(prev.ApplicationLots)))
		}
		gap := math.Abs(cur.ApplicationAmountHKD - prev.ApplicationAmountHKD)
		risk.MaxAdjacentAmountGapHKD = math.Max(risk.MaxAdjacentAmountGapHKD, gap)
		if sameAllocatedOutcome(prev, cur) {
			risk.FlatOutcomeAdjacentPairs++
		}
		if crossesAmount(prev.ApplicationAmountHKD, cur.ApplicationAmountHKD, 5_000_000) {
			risk.BoundaryAmountGapHKD = math.Max(risk.BoundaryAmountGapHKD, gap)
		}
		prev = cur
	}
	score := 0.0
	if risk.Rows < 12 {
		score += 1
	}
	if risk.MaxAdjacentLotsRatio >= 2 {
		score += 1
	}
	if risk.MaxAdjacentAmountGapHKD >= 5_000_000 {
		score += 1
	}
	if risk.BoundaryAmountGapHKD >= 2_000_000 {
		score += 1
	}
	if risk.FlatOutcomeAdjacentPairs > 0 {
		score += math.Min(2, float64(risk.FlatOutcomeAdjacentPairs)/4)
	}
	risk.MappingRiskScore = score
	if risk.FlatOutcomeAdjacentPairs > 0 {
		risk.Recommendation = "1:N interval mapping likely; multiple observed result tiers have nearly identical allocated lots"
	} else if risk.MaxAdjacentAmountGapHKD >= 5_000_000 || risk.BoundaryAmountGapHKD >= 2_000_000 {
		risk.Recommendation = "wide gap; use neighboring-bucket interpolation instead of exact tier lookup"
	} else {
		risk.Recommendation = "low mapping risk; exact match is acceptable only for observed rows"
	}
	return risk
}

func sameAllocatedOutcome(a, b hkipo.AllocationLadderResult) bool {
	aa := actualLots(a)
	bb := actualLots(b)
	if aa <= 0 || bb <= 0 {
		return false
	}
	return math.Abs(aa-bb) <= 0.25
}

func crossesAmount(a, b, threshold float64) bool {
	lo := math.Min(a, b)
	hi := math.Max(a, b)
	return lo <= threshold && threshold <= hi
}

func buildErrorClusters(evals []rowEval, baseHigh metrics) []errorCluster {
	type clusterSpec struct {
		name   string
		filter func(rowEval) bool
	}
	specs := []clusterSpec{
		{"high_tier_low_demand", func(e rowEval) bool { return e.HighTier && demandBucket(e.Row) == "low" }},
		{"high_tier_mid_demand", func(e rowEval) bool { return e.HighTier && demandBucket(e.Row) == "mid" }},
		{"high_tier_high_demand", func(e rowEval) bool { return e.HighTier && demandBucket(e.Row) == "high" }},
		{"high_tier_extreme_demand", func(e rowEval) bool { return e.HighTier && demandBucket(e.Row) == "extreme" }},
		{"high_tier_public_gt_margin", func(e rowEval) bool { return e.HighTier && e.DemandDivergence >= 0.55 }},
		{"high_tier_margin_gt_public", func(e rowEval) bool { return e.HighTier && e.DemandDivergence <= -0.35 }},
		{"high_tier_same_batch_crowded", func(e rowEval) bool { return e.HighTier && e.SameBatchPressure >= 0.65 }},
		{"high_tier_same_batch_uncrowded", func(e rowEval) bool { return e.HighTier && e.SameBatchPressure <= 0.35 }},
		{"high_tier_boundary", func(e rowEval) bool { return e.HighTier && e.Boundary }},
		{"high_tier_non_boundary", func(e rowEval) bool { return e.HighTier && !e.Boundary }},
		{"low_mid_public_gt_margin", func(e rowEval) bool {
			return e.HighTier && (demandBucket(e.Row) == "low" || demandBucket(e.Row) == "mid") && e.DemandDivergence >= 0.55
		}},
		{"low_mid_margin_gt_public", func(e rowEval) bool {
			return e.HighTier && (demandBucket(e.Row) == "low" || demandBucket(e.Row) == "mid") && e.DemandDivergence <= -0.35
		}},
		{"low_mid_uncrowded", func(e rowEval) bool {
			return e.HighTier && (demandBucket(e.Row) == "low" || demandBucket(e.Row) == "mid") && e.SameBatchPressure <= 0.35
		}},
		{"low_mid_crowded", func(e rowEval) bool {
			return e.HighTier && (demandBucket(e.Row) == "low" || demandBucket(e.Row) == "mid") && e.SameBatchPressure >= 0.65
		}},
		{"a_tail", func(e rowEval) bool { return e.ATail }},
		{"b_head", func(e rowEval) bool { return e.BHead }},
	}
	totalHighAbs := baseHigh.LotsMAE * float64(baseHigh.Count)
	out := make([]errorCluster, 0, len(specs))
	for _, spec := range specs {
		cluster := summarizeErrorCluster(spec.name, evals, spec.filter, totalHighAbs)
		if cluster.Count < 20 {
			continue
		}
		out = append(out, cluster)
	}
	sort.Slice(out, func(i, j int) bool {
		if math.Abs(out[i].Bias) == math.Abs(out[j].Bias) {
			return out[i].Count > out[j].Count
		}
		return math.Abs(out[i].Bias) > math.Abs(out[j].Bias)
	})
	return out
}

func buildErrorSplits(evals []rowEval, baseHigh metrics) []errorCluster {
	type splitSpec struct {
		name   string
		filter func(rowEval) bool
	}
	base := func(e rowEval) bool {
		return e.HighTier && (demandBucket(e.Row) == "low" || demandBucket(e.Row) == "mid") && e.DemandDivergence >= 0.55
	}
	specs := []splitSpec{
		{"lm_pub_gt_margin_baseline_lt5", func(e rowEval) bool { return base(e) && e.BaselineLots < 5 }},
		{"lm_pub_gt_margin_baseline_5_20", func(e rowEval) bool { return base(e) && e.BaselineLots >= 5 && e.BaselineLots < 20 }},
		{"lm_pub_gt_margin_baseline_20_100", func(e rowEval) bool { return base(e) && e.BaselineLots >= 20 && e.BaselineLots < 100 }},
		{"lm_pub_gt_margin_baseline_gte100", func(e rowEval) bool { return base(e) && e.BaselineLots >= 100 }},
		{"lm_pub_gt_margin_a_tail", func(e rowEval) bool { return base(e) && e.ATail }},
		{"lm_pub_gt_margin_b_head", func(e rowEval) bool { return base(e) && e.BHead }},
		{"lm_pub_gt_margin_boundary", func(e rowEval) bool { return base(e) && e.Boundary }},
		{"lm_pub_gt_margin_non_boundary", func(e rowEval) bool { return base(e) && !e.Boundary }},
		{"lm_pub_gt_margin_tier_1_2x_atail", func(e rowEval) bool { return base(e) && aTailRatio(e) >= 1 && aTailRatio(e) < 2 }},
		{"lm_pub_gt_margin_tier_2_5x_atail", func(e rowEval) bool { return base(e) && aTailRatio(e) >= 2 && aTailRatio(e) < 5 }},
		{"lm_pub_gt_margin_tier_gte5x_atail", func(e rowEval) bool { return base(e) && aTailRatio(e) >= 5 }},
		{"lm_pub_gt_margin_amount_lt5m", func(e rowEval) bool { return base(e) && e.Row.ApplicationAmountHKD < 5_000_000 }},
		{"lm_pub_gt_margin_amount_5_20m", func(e rowEval) bool {
			return base(e) && e.Row.ApplicationAmountHKD >= 5_000_000 && e.Row.ApplicationAmountHKD < 20_000_000
		}},
		{"lm_pub_gt_margin_amount_gte20m", func(e rowEval) bool { return base(e) && e.Row.ApplicationAmountHKD >= 20_000_000 }},
		{"lm_pub_gt_margin_batch_uncrowded", func(e rowEval) bool { return base(e) && e.SameBatchPressure <= 0.35 }},
		{"lm_pub_gt_margin_batch_mid", func(e rowEval) bool { return base(e) && e.SameBatchPressure > 0.35 && e.SameBatchPressure < 0.65 }},
		{"lm_pub_gt_margin_batch_crowded", func(e rowEval) bool { return base(e) && e.SameBatchPressure >= 0.65 }},
		{"lm_pub_gt_margin_offer_proxy_small", func(e rowEval) bool { return base(e) && stockOfferProxy(e.Stock) < 200_000_000 }},
		{"lm_pub_gt_margin_offer_proxy_mid", func(e rowEval) bool {
			return base(e) && stockOfferProxy(e.Stock) >= 200_000_000 && stockOfferProxy(e.Stock) < 1_000_000_000
		}},
		{"lm_pub_gt_margin_offer_proxy_large", func(e rowEval) bool { return base(e) && stockOfferProxy(e.Stock) >= 1_000_000_000 }},
	}
	totalHighAbs := baseHigh.LotsMAE * float64(baseHigh.Count)
	out := make([]errorCluster, 0, len(specs))
	for _, spec := range specs {
		split := summarizeErrorCluster(spec.name, evals, spec.filter, totalHighAbs)
		if split.Count < 20 {
			continue
		}
		out = append(out, split)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].ErrorShare == out[j].ErrorShare {
			return math.Abs(out[i].Bias) > math.Abs(out[j].Bias)
		}
		return out[i].ErrorShare > out[j].ErrorShare
	})
	return out
}

func aTailRatio(e rowEval) float64 {
	if e.Stock.ATailLots <= 0 {
		return 0
	}
	return safeRatio(float64(e.Row.ApplicationLots), float64(e.Stock.ATailLots))
}

func buildFeatureAudit(evals []rowEval, candidates []candidateReport) featureAudit {
	v14Top := map[string]stockContrib{}
	for _, c := range candidates {
		if c.ModelKey != "exp_cluster_offer_proxy_router_v14" {
			continue
		}
		for i, contrib := range c.TopStockContrib {
			if i >= 5 {
				break
			}
			v14Top[contrib.StockCode] = contrib
		}
		break
	}
	v14Active := func(e rowEval) bool {
		return predictCandidate("exp_cluster_offer_proxy_router_v14", e).Active
	}
	topStock := func(e rowEval) bool {
		_, ok := v14Top[e.Row.StockCode]
		return ok
	}
	groups := []featureCoverage{
		featureCoverageFor("all_evaluated", evals, func(rowEval) bool { return true }),
		featureCoverageFor("high_tier", evals, func(e rowEval) bool { return e.HighTier }),
		featureCoverageFor("low_mid_public_gt_margin", evals, func(e rowEval) bool {
			return e.HighTier && (demandBucket(e.Row) == "low" || demandBucket(e.Row) == "mid") && e.DemandDivergence >= 0.55
		}),
		featureCoverageFor("v14_active", evals, v14Active),
		featureCoverageFor("v14_top5_stock_rows", evals, topStock),
		featureCoverageFor("v14_active_offer_proxy_small", evals, func(e rowEval) bool { return v14Active(e) && stockOfferProxy(e.Stock) < 200_000_000 }),
		featureCoverageFor("v14_active_offer_proxy_mid_large", evals, func(e rowEval) bool { return v14Active(e) && stockOfferProxy(e.Stock) >= 200_000_000 }),
	}
	audit := featureAudit{
		Groups:          groups,
		TopContributors: topContributorMechanisms(evals, v14Top),
	}
	audit.Warnings = featureAuditWarnings(groups)
	if len(audit.Warnings) > 0 {
		audit.Recommendation = "feature completeness is insufficient for allocation promotion; prioritize real B-position, margin subscription coverage, and final/pool public shares before another alpha round"
	} else {
		audit.Recommendation = "feature coverage is adequate; next alpha round can focus on mechanism-specific gates"
	}
	return audit
}

func featureCoverageFor(name string, evals []rowEval, filter func(rowEval) bool) featureCoverage {
	stocks := map[string]bool{}
	c := featureCoverage{Name: name}
	var validApps, bpos, pool, pubFinalPct, finalShares, poolShares, initialShares, publicOfferRatio, clawback, margin, offerProxy int
	for _, e := range evals {
		if !filter(e) {
			continue
		}
		c.Rows++
		if e.HighTier {
			c.HighTierRows++
		}
		stocks[e.Row.StockCode] = true
		if e.Row.ValidApplications > 0 {
			validApps++
		}
		if strings.TrimSpace(e.Row.BPosition) != "" {
			bpos++
		}
		if strings.TrimSpace(e.Row.AllocationPool) != "" {
			pool++
		}
		if e.Row.PublicFinalPct > 0 {
			pubFinalPct++
		}
		if e.Row.FinalPublicOfferShares > 0 {
			finalShares++
		}
		if e.Row.PoolPublicOfferShares > 0 {
			poolShares++
		}
		if e.Row.InitialPublicOfferShares > 0 {
			initialShares++
		}
		if e.Row.PublicOfferRatio > 0 {
			publicOfferRatio++
		}
		if e.Row.ClawbackRatio > 0 {
			clawback++
		}
		if e.Row.MarginSubscriptionMultiple > 0 {
			margin++
		}
		if stockOfferProxy(e.Stock) > 0 {
			offerProxy++
		}
	}
	c.UniqueStocks = len(stocks)
	den := float64(c.Rows)
	c.ValidApplicationsCoverage = safeRatio(float64(validApps), den)
	c.BPositionCoverage = safeRatio(float64(bpos), den)
	c.AllocationPoolCoverage = safeRatio(float64(pool), den)
	c.PublicFinalPctCoverage = safeRatio(float64(pubFinalPct), den)
	c.FinalPublicSharesCoverage = safeRatio(float64(finalShares), den)
	c.PoolPublicSharesCoverage = safeRatio(float64(poolShares), den)
	c.InitialPublicSharesCoverage = safeRatio(float64(initialShares), den)
	c.PublicOfferRatioCoverage = safeRatio(float64(publicOfferRatio), den)
	c.ClawbackRatioCoverage = safeRatio(float64(clawback), den)
	c.MarginMultipleCoverage = safeRatio(float64(margin), den)
	c.OfferProxyCoverage = safeRatio(float64(offerProxy), den)
	return c
}

func topContributorMechanisms(evals []rowEval, contrib map[string]stockContrib) []topContributorMechanism {
	out := []topContributorMechanism{}
	for code, c := range contrib {
		rows := []rowEval{}
		for _, e := range evals {
			if e.Row.StockCode == code {
				rows = append(rows, e)
			}
		}
		if len(rows) == 0 {
			continue
		}
		sort.Slice(rows, func(i, j int) bool { return rows[i].Row.ApplicationLots < rows[j].Row.ApplicationLots })
		first := rows[0]
		baseAcc, candAcc := &accumulator{}, &accumulator{}
		highRows, activeRows := 0, 0
		hasValidApps, hasBPos, hasPublicFinalPct, hasPoolShares, hasFinalShares := false, false, false, false, false
		for _, e := range rows {
			if e.Row.ValidApplications > 0 {
				hasValidApps = true
			}
			if strings.TrimSpace(e.Row.BPosition) != "" {
				hasBPos = true
			}
			if e.Row.PublicFinalPct > 0 {
				hasPublicFinalPct = true
			}
			if e.Row.PoolPublicOfferShares > 0 {
				hasPoolShares = true
			}
			if e.Row.FinalPublicOfferShares > 0 {
				hasFinalShares = true
			}
			if !e.HighTier {
				continue
			}
			highRows++
			p := predictCandidate("exp_cluster_offer_proxy_router_v14", e)
			if p.Active {
				activeRows++
			}
			baseAcc.add(e.ActualLots, e.BaselineLots, e.Row.ApplicationLots, e.LotAmount)
			candAcc.add(e.ActualLots, p.Lots, e.Row.ApplicationLots, e.LotAmount)
		}
		out = append(out, topContributorMechanism{
			StockCode:                  code,
			ContributionShare:          c.Share,
			ContributionImprovement:    c.Improvement,
			ListingYear:                first.Row.ListingDate.Year(),
			HighTierRows:               highRows,
			V14ActiveRows:              activeRows,
			OfferProxyHKD:              stockOfferProxy(first.Stock),
			DemandBucket:               demandBucket(first.Row),
			PublicSubscriptionMultiple: first.Row.PublicSubscriptionMultiple,
			MarginSubscriptionMultiple: first.Row.MarginSubscriptionMultiple,
			DemandDivergence:           first.DemandDivergence,
			SameBatchPressure:          first.SameBatchPressure,
			HasValidApplications:       hasValidApps,
			HasBPosition:               hasBPos,
			HasPublicFinalPct:          hasPublicFinalPct,
			HasPoolPublicShares:        hasPoolShares,
			HasFinalPublicShares:       hasFinalShares,
			BaselineHighTierMAE:        baseAcc.metrics().LotsMAE,
			V14HighTierMAE:             candAcc.metrics().LotsMAE,
		})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ContributionShare > out[j].ContributionShare })
	return out
}

func featureAuditWarnings(groups []featureCoverage) []string {
	warnings := []string{}
	for _, g := range groups {
		if g.Rows == 0 {
			continue
		}
		if strings.Contains(g.Name, "high_tier") || strings.Contains(g.Name, "v14") || strings.Contains(g.Name, "low_mid") {
			if g.ValidApplicationsCoverage < 0.80 {
				warnings = append(warnings, fmt.Sprintf("%s valid_applications coverage %.1f%%", g.Name, g.ValidApplicationsCoverage*100))
			}
			if g.BPositionCoverage < 0.50 {
				warnings = append(warnings, fmt.Sprintf("%s b_position coverage %.1f%%", g.Name, g.BPositionCoverage*100))
			}
			if g.PublicFinalPctCoverage < 0.80 {
				warnings = append(warnings, fmt.Sprintf("%s public_final_pct coverage %.1f%%", g.Name, g.PublicFinalPctCoverage*100))
			}
			if g.FinalPublicSharesCoverage < 0.80 {
				warnings = append(warnings, fmt.Sprintf("%s final_public_offer_shares coverage %.1f%%", g.Name, g.FinalPublicSharesCoverage*100))
			}
			if g.MarginMultipleCoverage < 0.50 {
				warnings = append(warnings, fmt.Sprintf("%s margin_subscription_multiple coverage %.1f%%", g.Name, g.MarginMultipleCoverage*100))
			}
		}
	}
	return warnings
}

func summarizeErrorCluster(name string, evals []rowEval, filter func(rowEval) bool, totalHighAbs float64) errorCluster {
	acc := &accumulator{}
	sumErr := 0.0
	sumAbs := 0.0
	for _, e := range evals {
		if !filter(e) {
			continue
		}
		acc.add(e.ActualLots, e.BaselineLots, e.Row.ApplicationLots, e.LotAmount)
		err := e.BaselineLots - e.ActualLots
		sumErr += err
		sumAbs += math.Abs(err)
	}
	m := acc.metrics()
	direction := "mixed"
	if m.Count > 0 {
		meanErr := sumErr / float64(m.Count)
		switch {
		case meanErr <= -m.LotsMAE*0.25:
			direction = "under_allocated_by_baseline"
		case meanErr >= m.LotsMAE*0.25:
			direction = "over_allocated_by_baseline"
		}
	}
	return errorCluster{
		Name:                name,
		Count:               m.Count,
		BaselineLotsMAE:     m.LotsMAE,
		BaselineAmountError: m.AmountErrorHKD,
		Bias:                m.LotsBias,
		UnderPredictionRate: m.UnderPredictionRate,
		OverPredictionRate:  m.OverPredictionRate,
		PredictedMeanLots:   m.PredictedMeanLots,
		ActualMeanLots:      m.ActualMeanLots,
		ErrorShare:          safeRatio(sumAbs, totalHighAbs),
		Direction:           direction,
	}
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
func renderMarkdown(r report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Allocation Alpha Research\n\n- baseline: `%s`\n- rows: `%d`\n- high_tier_rows: `%d`\n- best_candidate: `%s`\n- promotion_candidate: `%t`\n- promotion_reason: `%s`\n- leakage_guard_pass: `%t`\n\n", r.BaselineName, r.EvaluatedRows, r.HighTierRows, r.BestCandidate, r.PromotionCandidate, r.PromotionReason, r.LeakageGuardPass)
	fmt.Fprintf(&b, "## Metrics\n\n| model | count | lots_mae | amount_err_hkd | under_pred | one_lot_acc | high_lots_mae | high_amount_err | active | guard |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---|\n")
	fmt.Fprintf(&b, "| baseline | %d | %.4f | %.2f | %.2f%% | %.2f%% | %.4f | %.2f | 0 | - |\n", r.BaselineMetrics.Count, r.BaselineMetrics.LotsMAE, r.BaselineMetrics.AmountErrorHKD, r.BaselineMetrics.UnderPredictionRate*100, r.BaselineMetrics.OneLotAccuracy*100, r.BaselineHighTier.LotsMAE, r.BaselineHighTier.AmountErrorHKD)
	for _, c := range r.Candidates {
		fmt.Fprintf(&b, "| %s | %d | %.4f | %.2f | %.2f%% | %.2f%% | %.4f | %.2f | %d | %t |\n", c.ModelKey, c.Metrics.Count, c.Metrics.LotsMAE, c.Metrics.AmountErrorHKD, c.Metrics.UnderPredictionRate*100, c.Metrics.OneLotAccuracy*100, c.HighTierMetrics.LotsMAE, c.HighTierMetrics.AmountErrorHKD, c.ActiveRows, c.PromotionGuardPass)
	}
	fmt.Fprintf(&b, "\n## Boundary Diagnostics\n\n- a_tail_rows: `%d`, baseline_mae: `%.4f`, best_mae: `%.4f`\n- b_head_rows: `%d`, baseline_mae: `%.4f`, best_mae: `%.4f`\n- boundary_rows: `%d`, baseline_mae: `%.4f`, best_mae: `%.4f`\n\n", r.BoundaryDiagnostics.ATailRows, r.BoundaryDiagnostics.ATailBaselineLotsMAE, r.BoundaryDiagnostics.ATailBestLotsMAE, r.BoundaryDiagnostics.BHeadRows, r.BoundaryDiagnostics.BHeadBaselineLotsMAE, r.BoundaryDiagnostics.BHeadBestLotsMAE, r.BoundaryDiagnostics.BoundaryRows, r.BoundaryDiagnostics.BoundaryBaselineMAE, r.BoundaryDiagnostics.BoundaryBestMAE)
	fmt.Fprintf(&b, "## Ladder Mapping Diagnostics\n\n- mode: `%s`\n- warning: `%s`\n- stocks: `%d`\n- result_rows: `%d`\n- sparse_ladder_stocks: `%d`\n- wide_amount_gap_stocks: `%d`\n- flat_outcome_region_stocks: `%d`\n- boundary_gap_stocks: `%d`\n- max_adjacent_lots_ratio: `%.4f`\n- max_adjacent_amount_gap_hkd: `%.2f`\n\n", r.MappingDiagnostics.Mode, r.MappingDiagnostics.Warning, r.MappingDiagnostics.TotalStocks, r.MappingDiagnostics.ResultRows, r.MappingDiagnostics.StocksWithSparseLadder, r.MappingDiagnostics.StocksWithWideAmountGap, r.MappingDiagnostics.StocksWithFlatOutcomeRegions, r.MappingDiagnostics.StocksWithBoundaryGap, r.MappingDiagnostics.MaxAdjacentLotsRatio, r.MappingDiagnostics.MaxAdjacentAmountGapHKD)
	fmt.Fprintf(&b, "| stock | rows | min_lots | max_lots | a_tail | b_head | max_lots_ratio | max_amount_gap | boundary_gap | flat_pairs | score | recommendation |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|\n")
	for _, s := range r.MappingDiagnostics.HighRiskStocks {
		fmt.Fprintf(&b, "| %s | %d | %d | %d | %d | %d | %.2f | %.0f | %.0f | %d | %.2f | %s |\n", s.StockCode, s.Rows, s.MinLots, s.MaxLots, s.ATailLots, s.BHeadLots, s.MaxAdjacentLotsRatio, s.MaxAdjacentAmountGapHKD, s.BoundaryAmountGapHKD, s.FlatOutcomeAdjacentPairs, s.MappingRiskScore, s.Recommendation)
	}
	fmt.Fprintf(&b, "\nMapping recommendation: %s\n\n", r.MappingDiagnostics.Recommendation)
	fmt.Fprintf(&b, "## Error Clusters\n\n| cluster | count | mae | bias | under | over | pred_mean | actual_mean | error_share | direction |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---|\n")
	for _, c := range r.ErrorClusters {
		fmt.Fprintf(&b, "| %s | %d | %.4f | %.4f | %.2f%% | %.2f%% | %.2f | %.2f | %.2f%% | %s |\n", c.Name, c.Count, c.BaselineLotsMAE, c.Bias, c.UnderPredictionRate*100, c.OverPredictionRate*100, c.PredictedMeanLots, c.ActualMeanLots, c.ErrorShare*100, c.Direction)
	}
	fmt.Fprintf(&b, "\n")
	fmt.Fprintf(&b, "## Error Splits\n\n| split | count | mae | bias | under | over | pred_mean | actual_mean | error_share | direction |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---|\n")
	for _, c := range r.ErrorSplits {
		fmt.Fprintf(&b, "| %s | %d | %.4f | %.4f | %.2f%% | %.2f%% | %.2f | %.2f | %.2f%% | %s |\n", c.Name, c.Count, c.BaselineLotsMAE, c.Bias, c.UnderPredictionRate*100, c.OverPredictionRate*100, c.PredictedMeanLots, c.ActualMeanLots, c.ErrorShare*100, c.Direction)
	}
	fmt.Fprintf(&b, "\n")
	fmt.Fprintf(&b, "## Feature Audit\n\n| group | rows | stocks | valid_apps | b_pos | public_final_pct | final_public_shares | pool_public_shares | offer_proxy |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, g := range r.FeatureAudit.Groups {
		fmt.Fprintf(&b, "| %s | %d | %d | %.1f%% | %.1f%% | %.1f%% | %.1f%% | %.1f%% | %.1f%% |\n", g.Name, g.Rows, g.UniqueStocks, g.ValidApplicationsCoverage*100, g.BPositionCoverage*100, g.PublicFinalPctCoverage*100, g.FinalPublicSharesCoverage*100, g.PoolPublicSharesCoverage*100, g.OfferProxyCoverage*100)
	}
	fmt.Fprintf(&b, "\n### V14 Top Contributors\n\n| stock | share | year | high_rows | active | offer_proxy | demand | public | margin | b_pos | valid_apps | base_mae | v14_mae |\n|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|\n")
	for _, t := range r.FeatureAudit.TopContributors {
		fmt.Fprintf(&b, "| %s | %.2f%% | %d | %d | %d | %.0f | %s | %.2f | %.2f | %t | %t | %.4f | %.4f |\n", t.StockCode, t.ContributionShare*100, t.ListingYear, t.HighTierRows, t.V14ActiveRows, t.OfferProxyHKD, t.DemandBucket, t.PublicSubscriptionMultiple, t.MarginSubscriptionMultiple, t.HasBPosition, t.HasValidApplications, t.BaselineHighTierMAE, t.V14HighTierMAE)
	}
	if len(r.FeatureAudit.Warnings) > 0 {
		fmt.Fprintf(&b, "\nFeature warnings:\n")
		for _, warning := range r.FeatureAudit.Warnings {
			fmt.Fprintf(&b, "- %s\n", warning)
		}
	}
	fmt.Fprintf(&b, "\nRecommendation: %s\n\n", r.FeatureAudit.Recommendation)
	fmt.Fprintf(&b, "## Overfit Guard\n\n- pass: `%t`\n- reason: `%s`\n- active_ratio: `%.4f`\n- high_tier_active_ratio: `%.4f`\n- single_stock_contribution_max: `%.4f`\n- top5_stock_contribution: `%.4f`\n", r.OverfitGuard.Pass, r.OverfitGuard.Reason, r.OverfitGuard.ActiveRatio, r.OverfitGuard.HighTierActiveRatio, r.OverfitGuard.SingleStockContributionMax, r.OverfitGuard.Top5StockContribution)
	return b.String()
}

func openDB(configPath string) (*gorm.DB, *sql.DB, error) {
	raw, err := os.ReadFile(configPath)
	if err != nil {
		return nil, nil, fmt.Errorf("read config: %w", err)
	}
	cfg := appConfig{}
	if err := yaml.Unmarshal([]byte(os.ExpandEnv(string(raw))), &cfg); err != nil {
		return nil, nil, err
	}
	if strings.TrimSpace(cfg.Database.DSN) == "" {
		cfg.Database.DSN = os.Getenv("DATABASE_DSN")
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

func (c databaseConfig) effectiveDSN() string {
	if strings.TrimSpace(c.DSN) != "" {
		return c.DSN
	}
	pass := c.Password
	if strings.TrimSpace(pass) == "" {
		pass = os.Getenv("DATABASE_PASSWORD")
	}
	ssl := c.SSLMode
	if ssl == "" {
		ssl = "disable"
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
	parts := []string{fmt.Sprintf("host=%s", host), fmt.Sprintf("port=%d", port), fmt.Sprintf("user=%s", user), fmt.Sprintf("dbname=%s", name), fmt.Sprintf("sslmode=%s", ssl)}
	if pass != "" {
		parts = append(parts, fmt.Sprintf("password=%s", pass))
	}
	return strings.Join(parts, " ")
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
func improves(base, challenger, pct float64) bool { return base > 0 && challenger <= base*(1-pct) }
func dayKey(t time.Time) string                   { return t.Format("2006-01-02") }
func safeRatio(n, d float64) float64 {
	if d == 0 || math.IsNaN(d) || math.IsInf(d, 0) {
		return 0
	}
	return n / d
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
func quantile(sorted []float64, q float64) float64 {
	if len(sorted) == 0 {
		return 0
	}
	if q <= 0 {
		return sorted[0]
	}
	if q >= 1 {
		return sorted[len(sorted)-1]
	}
	pos := q * float64(len(sorted)-1)
	lo := int(math.Floor(pos))
	hi := int(math.Ceil(pos))
	if lo == hi {
		return sorted[lo]
	}
	w := pos - float64(lo)
	return sorted[lo]*(1-w) + sorted[hi]*w
}
func absInt(v int) int {
	if v < 0 {
		return -v
	}
	return v
}
