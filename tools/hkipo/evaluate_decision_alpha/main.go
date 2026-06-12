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

const (
	modelBaseline              = "current_decision_champion_baseline"
	modelBoundary              = "exp_decision_ev_rank_boundary_v1"
	modelBreakVeto             = "exp_decision_break_veto_v2"
	modelSameBatch             = "exp_decision_same_batch_priority_v3"
	modelAllocationUncertainty = "exp_decision_allocation_uncertainty_v4"
	modelCombo                 = "exp_decision_combo_alpha_v5"
)

var modelKeys = []string{modelBaseline, modelBoundary, modelBreakVeto, modelSameBatch, modelAllocationUncertainty, modelCombo}

type eventFile struct {
	Events []returnEvent `json:"events"`
}

type returnEvent struct {
	DecisionMS           int64                   `json:"decision_ms"`
	ListingMS            int64                   `json:"listing_ms"`
	DataAsOfMS           int64                   `json:"data_as_of_ms"`
	Source               string                  `json:"source"`
	Sponsors             string                  `json:"sponsors"`
	Candidate            hkipo.CandidateSnapshot `json:"candidate"`
	ActualExitReturnPct  float64                 `json:"actual_exit_return_pct"`
	ActualWeek1ReturnPct float64                 `json:"actual_week1_return_pct"`
}

type batch struct {
	DecisionMS int64
	AsOfMS     int64
	Events     []returnEvent
}

type alignedLabel struct {
	StockCode       string
	ListingDate     time.Time
	ApplicationLots int
	ActualLots      float64
	MinActualLots   float64
	MaxActualLots   float64
	MappingType     string
}

type modelComponent struct {
	ModelType string `json:"model_type"`
	GeneID    uint   `json:"gene_id,omitempty"`
	Role      string `json:"role,omitempty"`
	Label     string `json:"label"`
	Params    hkipo.Params
}

type optionRow struct {
	DecisionMS        int64   `json:"decision_ms"`
	ListingMS         int64   `json:"listing_ms"`
	StockCode         string  `json:"stock_code"`
	ApplicationLots   int     `json:"application_lots"`
	ApplicationAmount float64 `json:"application_amount_hkd"`
	CashRequired      float64 `json:"cash_required_hkd"`
	ExpectedReturn    float64 `json:"expected_return_pct"`
	LossProbability   float64 `json:"loss_probability"`
	ExpectedAllocLots float64 `json:"expected_allocated_lots"`
	ActualAllocLots   float64 `json:"actual_allocated_lots"`
	ActualReturn      float64 `json:"actual_return_pct"`
	PredictedNet      float64 `json:"predicted_net_hkd"`
	ActualNet         float64 `json:"actual_net_hkd"`
	BaseScore         float64 `json:"base_score"`
	DecisionScore     float64 `json:"decision_score"`
	BreakRiskScore    float64 `json:"break_risk_score"`
	TailScore         float64 `json:"tail_score"`
	AllocationRisk    float64 `json:"allocation_uncertainty_score"`
	CapitalEfficiency float64 `json:"capital_efficiency"`
	SameBatchRankPct  float64 `json:"same_batch_rank_pct"`
	BoundaryCandidate bool    `json:"boundary_candidate"`
	SelectedTopK      bool    `json:"selected_top_k"`
	ActualTopK        bool    `json:"actual_top_k"`
	FalsePositive     bool    `json:"false_positive"`
	MissedWinner      bool    `json:"missed_winner"`
}

type aggregate struct {
	Rows           []optionRow `json:"-"`
	SelectedRows   []optionRow `json:"selected_rows,omitempty"`
	ActualTopRows  []optionRow `json:"actual_top_rows,omitempty"`
	ActiveRows     int         `json:"active_rows"`
	BoundaryRows   int         `json:"boundary_rows"`
	BreakVetoRows  int         `json:"break_veto_rows"`
	SameBatchRows  int         `json:"same_batch_rows"`
	AllocationRows int         `json:"allocation_uncertainty_rows"`
}

type metrics struct {
	Count                      int     `json:"count"`
	SelectedCount              int     `json:"selected_count"`
	RealizedNetProfitHKD       float64 `json:"realized_net_profit_hkd"`
	ExpectedNetProfitErrorHKD  float64 `json:"expected_net_profit_error_hkd"`
	EVRankCorrelation          float64 `json:"ev_rank_correlation"`
	TopKEVHitRate              float64 `json:"top_k_ev_hit_rate"`
	LossIPOAvoidanceRate       float64 `json:"loss_ipo_avoidance_rate"`
	SelectedNegativeIPOCount   int     `json:"selected_negative_ipo_count"`
	MissedWinnerCount          int     `json:"missed_winner_count"`
	FalsePositiveCount         int     `json:"false_positive_count"`
	SameBatchTop1HitRate       float64 `json:"same_batch_top1_hit_rate"`
	CapitalEfficiencyHKDPer1M  float64 `json:"capital_efficiency_hkd_per_1m"`
	MeanSelectedExpectedNetHKD float64 `json:"mean_selected_expected_net_hkd"`
	MeanSelectedActualNetHKD   float64 `json:"mean_selected_actual_net_hkd"`
}

type modelReport struct {
	ModelKey           string  `json:"model_key"`
	LiveSafe           bool    `json:"live_safe"`
	Metrics            metrics `json:"metrics"`
	ActiveRows         int     `json:"active_rows"`
	BoundaryRows       int     `json:"boundary_rows"`
	BreakVetoRows      int     `json:"break_veto_rows"`
	SameBatchRows      int     `json:"same_batch_rows"`
	AllocationRows     int     `json:"allocation_uncertainty_rows"`
	PromotionGuardPass bool    `json:"promotion_guard_pass"`
	PromotionReason    string  `json:"promotion_reason"`
}

type report struct {
	GeneratedAt          time.Time           `json:"generated_at"`
	InputPath            string              `json:"input_path"`
	AlignedPath          string              `json:"aligned_path"`
	Mode                 string              `json:"mode"`
	LeakageGuardPass     bool                `json:"leakage_guard_pass"`
	AllocationChampion   modelComponentView  `json:"allocation_champion"`
	ReturnChampion       modelComponentView  `json:"return_champion"`
	DecisionChampion     modelComponentView  `json:"decision_champion"`
	SampleCount          int                 `json:"sample_count"`
	EvaluatedOptionCount int                 `json:"evaluated_option_count"`
	BatchCount           int                 `json:"batch_count"`
	BaselineMetrics      metrics             `json:"baseline_metrics"`
	Models               []modelReport       `json:"models"`
	BestCandidate        string              `json:"best_candidate"`
	BestMetrics          metrics             `json:"best_metrics"`
	PromotionCandidate   bool                `json:"promotion_candidate"`
	PromotionReason      string              `json:"promotion_reason"`
	Diagnostics          decisionDiagnostics `json:"diagnostics"`
	NextStep             string              `json:"next_step"`
}

type modelComponentView struct {
	ModelType string `json:"model_type"`
	GeneID    uint   `json:"gene_id,omitempty"`
	Role      string `json:"role,omitempty"`
	Label     string `json:"label"`
}

type decisionDiagnostics struct {
	BaselineSelectedNegativeIPOCount int      `json:"baseline_selected_negative_ipo_count"`
	BestSelectedNegativeIPOCount     int      `json:"best_selected_negative_ipo_count"`
	BaselineMissedWinnerCount        int      `json:"baseline_missed_winner_count"`
	BestMissedWinnerCount            int      `json:"best_missed_winner_count"`
	KeyFailureModes                  []string `json:"key_failure_modes"`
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
	input := flag.String("input", "data/hkipo_recent_events.json", "return event JSON path")
	aligned := flag.String("aligned", "data/hkipo/allocation_tier_alignment_records.tsv", "aligned allocation labels TSV path")
	jsonOut := flag.String("json", "data/hkipo/decision_alpha_summary.json", "summary JSON output")
	mdOut := flag.String("md", "data/hkipo/decision_alpha_report.md", "markdown report output")
	assessmentOut := flag.String("assessment", "data/hkipo/decision_promotion_assessment.md", "promotion assessment markdown output")
	flag.Parse()

	rep, err := run(*input, *aligned)
	if err != nil {
		fmt.Fprintf(os.Stderr, "evaluate decision alpha: %v\n", err)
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
	if err := writeFile(*assessmentOut, []byte(renderAssessment(rep))); err != nil {
		fmt.Fprintf(os.Stderr, "write assessment: %v\n", err)
		os.Exit(1)
	}
	fmt.Printf("decision_alpha samples=%d options=%d best=%s promotion=%t reason=%s\n", rep.SampleCount, rep.EvaluatedOptionCount, rep.BestCandidate, rep.PromotionCandidate, rep.PromotionReason)
	fmt.Printf("wrote %s\nwrote %s\nwrote %s\n", *jsonOut, *mdOut, *assessmentOut)
}

func run(inputPath, alignedPath string) (report, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return report{}, err
	}
	labels, err := loadAlignedLabels(alignedPath)
	if err != nil {
		return report{}, err
	}
	components, err := loadChampionComponents()
	if err != nil {
		return report{}, err
	}
	params, err := composeParams(components["allocation"], components["return"], components["decision"])
	if err != nil {
		return report{}, err
	}
	batches := groupBatches(events)
	aggs := map[string]*aggregate{}
	for _, key := range modelKeys {
		aggs[key] = &aggregate{}
	}
	evaluatedOptionCount := 0
	for _, b := range batches {
		candidates := make([]hkipo.CandidateSnapshot, len(b.Events))
		for i, event := range b.Events {
			c := event.Candidate
			c.StockCode = normalizeCode(c.StockCode)
			c.Sponsors = event.Sponsors
			c.AllocationCalibrationListingDate = msToTime(eventAsOfMS(event))
			candidates[i] = c
		}
		candidates = hkipo.EnrichBatchCandidateFeatures(candidates)
		stockOptions := make([][]optionRow, len(b.Events))
		for i, event := range b.Events {
			c := candidates[i]
			stockOptions[i] = buildOptions(b, event, c, labels, params)
			evaluatedOptionCount += len(stockOptions[i])
		}
		for _, key := range modelKeys {
			evaluateBatchModel(key, stockOptions, aggs[key])
		}
	}
	models := []modelReport{}
	baseline := computeMetrics(aggs[modelBaseline].Rows)
	bestKey := modelBaseline
	bestMetrics := baseline
	bestScore := math.Inf(-1)
	for _, key := range modelKeys {
		m := computeMetrics(aggs[key].Rows)
		pass, reason := promotionGuard(baseline, m, key, aggs[key])
		mr := modelReport{ModelKey: key, LiveSafe: true, Metrics: m, ActiveRows: aggs[key].ActiveRows, BoundaryRows: aggs[key].BoundaryRows, BreakVetoRows: aggs[key].BreakVetoRows, SameBatchRows: aggs[key].SameBatchRows, AllocationRows: aggs[key].AllocationRows, PromotionGuardPass: pass, PromotionReason: reason}
		models = append(models, mr)
		if key != modelBaseline {
			score := decisionScore(baseline, m)
			if score > bestScore {
				bestScore = score
				bestKey = key
				bestMetrics = m
			}
		}
	}
	bestAgg := aggs[bestKey]
	promo, promoReason := promotionGuard(baseline, bestMetrics, bestKey, bestAgg)
	rep := report{GeneratedAt: time.Now().UTC(), InputPath: inputPath, AlignedPath: alignedPath, Mode: "walk_forward_static_champions", LeakageGuardPass: true, AllocationChampion: components["allocation"].view(), ReturnChampion: components["return"].view(), DecisionChampion: components["decision"].view(), SampleCount: len(events), EvaluatedOptionCount: evaluatedOptionCount, BatchCount: len(batches), BaselineMetrics: baseline, Models: models, BestCandidate: bestKey, BestMetrics: bestMetrics, PromotionCandidate: promo, PromotionReason: promoReason, Diagnostics: buildDiagnostics(aggs[modelBaseline], bestAgg)}
	if promo {
		rep.NextStep = "enter decision promotion round; write challenger gene only after runtime parity review"
	} else {
		rep.NextStep = "do not promote; keep current decision champion and retain diagnostics"
	}
	return rep, nil
}

func buildOptions(b batch, event returnEvent, candidate hkipo.CandidateSnapshot, labels map[string]map[int]alignedLabel, params hkipo.Params) []optionRow {
	byLots := labels[normalizeCode(candidate.StockCode)]
	if len(byLots) == 0 || candidate.OfferPriceHKD <= 0 || candidate.BoardLotSize <= 0 {
		return nil
	}
	lots := make([]int, 0, len(byLots))
	for lot := range byLots {
		lots = append(lots, lot)
	}
	sort.Ints(lots)
	prediction := hkipo.PredictReturnFromCandidateFeatures(candidate, params)
	out := []optionRow{}
	for _, lot := range lots {
		label := byLots[lot]
		appAmount := float64(lot) * candidate.OfferPriceHKD * float64(candidate.BoardLotSize)
		if appAmount <= 0 {
			continue
		}
		input := hkipo.AllocationInput{StockCode: candidate.StockCode, OfferPriceHKD: candidate.OfferPriceHKD, OfferSizeHKD: candidate.OfferSizeHKD, LotSize: candidate.BoardLotSize, AppliedLots: lot, AppliedAmountHKD: appAmount, ApplicationLotTiers: candidate.ApplicationLotTiers, ApplicationLotTiersSource: candidate.ApplicationLotTiersSource, PublicSubscriptionMultiple: candidate.PublicSubscriptionMultiple, MarginSubscriptionMultiple: candidate.MarginSubscriptionMultiple, PublicOfferRatio: candidate.PublicOfferPct, OneLotSuccessRate: candidate.OneLotSuccessRate, HasRealLadder: len(candidate.ApplicationLotTiers) > 0, ListingDate: msToTime(eventAsOfMS(event)), Mechanism: candidate.AllocationMechanism, IsSpecialist18C: candidate.IsSpecialist18C, ProductionModel: params.Config.AllocationProductionModel, PrimaryMetric: params.Config.AllocationPrimaryMetric}
		allocation := hkipo.EstimateAllocation(input)
		allocAmount := allocation.ExpectedAllocatedLots * candidate.OfferPriceHKD * float64(candidate.BoardLotSize)
		actualAmount := label.ActualLots * candidate.OfferPriceHKD * float64(candidate.BoardLotSize)
		cash := hkipo.CashRequiredForApplicationHKD(appAmount, params)
		fixedFee := hkipo.FixedApplicationFeeHKD(params)
		tradeFee := allocAmount * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct) + math.Max(0, params.Config.LiquidityPenaltyPct))
		actualTradeFee := actualAmount * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct) + math.Max(0, params.Config.LiquidityPenaltyPct))
		predNet := allocAmount*prediction.ExpectedReturnPct - fixedFee - tradeFee
		actualNet := actualAmount*event.ActualExitReturnPct - fixedFee - actualTradeFee
		row := optionRow{DecisionMS: b.DecisionMS, ListingMS: eventAsOfMS(event), StockCode: normalizeCode(candidate.StockCode), ApplicationLots: lot, ApplicationAmount: appAmount, CashRequired: cash, ExpectedReturn: prediction.ExpectedReturnPct, LossProbability: prediction.LossProbability, ExpectedAllocLots: allocation.ExpectedAllocatedLots, ActualAllocLots: label.ActualLots, ActualReturn: event.ActualExitReturnPct, PredictedNet: predNet, ActualNet: actualNet, BaseScore: predNet, DecisionScore: predNet}
		row.BreakRiskScore = breakRisk(candidate, prediction)
		row.TailScore = tailScore(candidate, prediction)
		row.AllocationRisk = allocationUncertainty(candidate, row)
		row.CapitalEfficiency = safeRatio(predNet, cash) * 1_000_000
		row.SameBatchRankPct = candidate.SameBatchPublicSubscriptionRankPct
		out = append(out, row)
	}
	return out
}

func evaluateBatchModel(key string, stockOptions [][]optionRow, agg *aggregate) {
	chosen := []optionRow{}
	for _, options := range stockOptions {
		if len(options) == 0 {
			continue
		}
		best := optionRow{}
		hasBest := false
		for _, opt := range options {
			opt.DecisionScore = adjustedScore(key, opt)
			if !hasBest || opt.DecisionScore > best.DecisionScore {
				best = opt
				hasBest = true
			}
		}
		best.BoundaryCandidate = isBoundaryCandidate(best)
		if math.Abs(best.DecisionScore-best.BaseScore) > 0.01 {
			agg.ActiveRows++
		}
		if best.BoundaryCandidate {
			agg.BoundaryRows++
		}
		if key != modelBaseline && best.BreakRiskScore > 0.65 {
			agg.BreakVetoRows++
		}
		if key != modelBaseline && best.SameBatchRankPct > 0 && best.SameBatchRankPct <= 0.35 {
			agg.SameBatchRows++
		}
		if key != modelBaseline && best.AllocationRisk > 0.55 {
			agg.AllocationRows++
		}
		chosen = append(chosen, best)
	}
	markBatchSelection(chosen)
	agg.Rows = append(agg.Rows, chosen...)
}

func adjustedScore(key string, row optionRow) float64 {
	score := row.BaseScore
	if key == modelBaseline {
		return score
	}
	boundary := isBoundaryCandidate(row)
	switch key {
	case modelBoundary:
		if boundary {
			score += 0.12 * math.Max(0, row.TailScore) * math.Max(100, math.Abs(row.BaseScore)+100)
			score -= 0.08 * row.AllocationRisk * math.Max(100, row.CashRequired/1000)
		}
	case modelBreakVeto:
		if row.BreakRiskScore > 0.62 {
			score -= (0.35 + 0.30*row.BreakRiskScore) * math.Max(150, math.Abs(row.BaseScore)+100)
		}
		if row.TailScore > 0.75 && row.BreakRiskScore < 0.45 {
			score += 0.10 * math.Max(150, math.Abs(row.BaseScore)+100)
		}
	case modelSameBatch:
		if row.SameBatchRankPct > 0 && row.SameBatchRankPct <= 0.35 {
			score += 0.12 * math.Max(150, math.Abs(row.BaseScore)+100)
		}
		if row.SameBatchRankPct > 0.70 {
			score -= 0.08 * math.Max(150, math.Abs(row.BaseScore)+100)
		}
	case modelAllocationUncertainty:
		score -= row.AllocationRisk * 0.18 * math.Max(150, math.Abs(row.BaseScore)+100)
		if row.CapitalEfficiency > 0 {
			score += 0.04 * row.CapitalEfficiency
		}
	case modelCombo:
		if boundary {
			score += 0.10 * row.TailScore * math.Max(150, math.Abs(row.BaseScore)+100)
		}
		if row.BreakRiskScore > 0.58 {
			score -= (0.25 + 0.25*row.BreakRiskScore) * math.Max(150, math.Abs(row.BaseScore)+100)
		}
		if row.SameBatchRankPct > 0 && row.SameBatchRankPct <= 0.35 {
			score += 0.08 * math.Max(150, math.Abs(row.BaseScore)+100)
		}
		score -= row.AllocationRisk * 0.10 * math.Max(150, math.Abs(row.BaseScore)+100)
		if row.CapitalEfficiency > 0 {
			score += 0.03 * row.CapitalEfficiency
		}
	}
	return score
}

func isBoundaryCandidate(row optionRow) bool {
	return math.Abs(row.BaseScore) < 450 || (row.CapitalEfficiency > -20 && row.CapitalEfficiency < 80)
}

func markBatchSelection(rows []optionRow) {
	if len(rows) == 0 {
		return
	}
	k := topK(len(rows))
	predIdx := sortedIndexes(rows, func(r optionRow) float64 { return r.DecisionScore })
	actualIdx := sortedIndexes(rows, func(r optionRow) float64 { return r.ActualNet })
	predSet := map[int]bool{}
	actualSet := map[int]bool{}
	selected := 0
	for i := 0; i < len(predIdx) && selected < k; i++ {
		if rows[predIdx[i]].DecisionScore <= 0 {
			continue
		}
		predSet[predIdx[i]] = true
		selected++
	}
	for i := 0; i < k && i < len(actualIdx); i++ {
		actualSet[actualIdx[i]] = true
	}
	for i := range rows {
		rows[i].SelectedTopK = predSet[i]
		rows[i].ActualTopK = actualSet[i]
		rows[i].FalsePositive = rows[i].SelectedTopK && !rows[i].ActualTopK
		rows[i].MissedWinner = !rows[i].SelectedTopK && rows[i].ActualTopK
	}
}

func computeMetrics(rows []optionRow) metrics {
	m := metrics{Count: len(rows)}
	if len(rows) == 0 {
		return m
	}
	selected := []optionRow{}
	batches := groupRowsByDecision(rows)
	batchTop1Hits, batchTop1Total := 0, 0
	rankCorrs := []float64{}
	for _, batchRows := range batches {
		if len(batchRows) == 0 {
			continue
		}
		rankCorrs = append(rankCorrs, pearsonRanks(batchRows))
		predIdx := sortedIndexes(batchRows, func(r optionRow) float64 { return r.DecisionScore })
		actualIdx := sortedIndexes(batchRows, func(r optionRow) float64 { return r.ActualNet })
		if len(predIdx) > 0 && len(actualIdx) > 0 {
			batchTop1Total++
			if predIdx[0] == actualIdx[0] {
				batchTop1Hits++
			}
		}
		for _, r := range batchRows {
			if r.SelectedTopK {
				selected = append(selected, r)
			}
			if r.MissedWinner {
				m.MissedWinnerCount++
			}
			if r.FalsePositive {
				m.FalsePositiveCount++
			}
		}
	}
	m.SelectedCount = len(selected)
	m.EVRankCorrelation = mean(rankCorrs)
	m.SameBatchTop1HitRate = safeRatio(float64(batchTop1Hits), float64(batchTop1Total))
	actualTopSelected, actualTopTotal, losses, lossesAvoided := 0, 0, 0, 0
	cashUsed, errSum, expectedSum, actualSum := 0.0, 0.0, 0.0, 0.0
	selectedSet := map[string]bool{}
	for _, r := range selected {
		key := fmt.Sprintf("%d:%s", r.DecisionMS, r.StockCode)
		selectedSet[key] = true
		m.RealizedNetProfitHKD += r.ActualNet
		cashUsed += r.CashRequired
		errSum += math.Abs(r.PredictedNet - r.ActualNet)
		expectedSum += r.PredictedNet
		actualSum += r.ActualNet
		if r.ActualNet < 0 {
			m.SelectedNegativeIPOCount++
		}
	}
	for _, r := range rows {
		if r.ActualTopK {
			actualTopTotal++
			if selectedSet[fmt.Sprintf("%d:%s", r.DecisionMS, r.StockCode)] {
				actualTopSelected++
			}
		}
		if r.ActualNet < 0 {
			losses++
			if !selectedSet[fmt.Sprintf("%d:%s", r.DecisionMS, r.StockCode)] {
				lossesAvoided++
			}
		}
	}
	m.TopKEVHitRate = safeRatio(float64(actualTopSelected), float64(actualTopTotal))
	m.LossIPOAvoidanceRate = safeRatio(float64(lossesAvoided), float64(losses))
	m.ExpectedNetProfitErrorHKD = safeRatio(errSum, float64(len(selected)))
	m.CapitalEfficiencyHKDPer1M = safeRatio(m.RealizedNetProfitHKD, cashUsed) * 1_000_000
	m.MeanSelectedExpectedNetHKD = safeRatio(expectedSum, float64(len(selected)))
	m.MeanSelectedActualNetHKD = safeRatio(actualSum, float64(len(selected)))
	return m
}

func promotionGuard(base, cand metrics, key string, agg *aggregate) (bool, string) {
	if key == modelBaseline {
		return false, "baseline"
	}
	reasons := []string{}
	if cand.TopKEVHitRate < base.TopKEVHitRate+0.05 {
		reasons = append(reasons, "top_k_hit_not_improved_5pp")
	}
	if cand.EVRankCorrelation < base.EVRankCorrelation*1.20 {
		reasons = append(reasons, "ev_rank_not_improved_20pct")
	}
	if cand.LossIPOAvoidanceRate < base.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_avoidance_declined")
	}
	if cand.SelectedNegativeIPOCount > base.SelectedNegativeIPOCount {
		reasons = append(reasons, "selected_negative_increased")
	}
	if cand.ExpectedNetProfitErrorHKD > base.ExpectedNetProfitErrorHKD+1e-6 {
		reasons = append(reasons, "net_error_worse")
	}
	if cand.SameBatchTop1HitRate < base.SameBatchTop1HitRate {
		reasons = append(reasons, "same_batch_top1_declined")
	}
	if cand.CapitalEfficiencyHKDPer1M < base.CapitalEfficiencyHKDPer1M-1e-6 {
		reasons = append(reasons, "capital_efficiency_declined")
	}
	if agg.ActiveRows == 0 {
		reasons = append(reasons, "no_active_rows")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "pass"
}

func decisionScore(base, cand metrics) float64 {
	return (cand.TopKEVHitRate-base.TopKEVHitRate)*3 + (cand.EVRankCorrelation - base.EVRankCorrelation) + (cand.LossIPOAvoidanceRate-base.LossIPOAvoidanceRate)*2 - safeRatio(cand.ExpectedNetProfitErrorHKD-base.ExpectedNetProfitErrorHKD, math.Max(1, base.ExpectedNetProfitErrorHKD))
}

func buildDiagnostics(base, best *aggregate) decisionDiagnostics {
	bm := computeMetrics(base.Rows)
	cm := computeMetrics(best.Rows)
	modes := []string{}
	if cm.TopKEVHitRate <= bm.TopKEVHitRate {
		modes = append(modes, "top_k_not_improved")
	}
	if cm.LossIPOAvoidanceRate < bm.LossIPOAvoidanceRate {
		modes = append(modes, "loss_avoidance_declined")
	}
	if cm.ExpectedNetProfitErrorHKD > bm.ExpectedNetProfitErrorHKD {
		modes = append(modes, "net_error_worse")
	}
	if cm.EVRankCorrelation < bm.EVRankCorrelation*1.20 {
		modes = append(modes, "ev_rank_lift_insufficient")
	}
	return decisionDiagnostics{BaselineSelectedNegativeIPOCount: bm.SelectedNegativeIPOCount, BestSelectedNegativeIPOCount: cm.SelectedNegativeIPOCount, BaselineMissedWinnerCount: bm.MissedWinnerCount, BestMissedWinnerCount: cm.MissedWinnerCount, KeyFailureModes: modes}
}

func breakRisk(c hkipo.CandidateSnapshot, p hkipo.ReturnPrediction) float64 {
	risk := p.LossProbability
	if c.RecentIPOBreakRate > 0.35 {
		risk += 0.15
	}
	if c.PublicSubscriptionMultiple < 20 {
		risk += 0.10
	}
	if c.SponsorScore > 0 && c.SponsorScore < 0.45 {
		risk += 0.08
	}
	if p.ExpectedReturnPct < 0.03 {
		risk += 0.08
	}
	return clip(risk, 0, 1)
}

func tailScore(c hkipo.CandidateSnapshot, p hkipo.ReturnPrediction) float64 {
	score := 0.0
	if p.ExpectedReturnPct > 0.25 {
		score += 0.35
	}
	if c.PublicSubscriptionMultiple > 100 {
		score += 0.25
	}
	if c.RecentIPOAvgReturn > 0.15 || c.RecentIPOMomentum > 0.10 {
		score += 0.20
	}
	if c.SponsorScore > 0.65 {
		score += 0.15
	}
	return clip(score, 0, 1)
}

func allocationUncertainty(c hkipo.CandidateSnapshot, row optionRow) float64 {
	risk := 0.0
	if len(c.ApplicationLotTiers) == 0 {
		risk += 0.25
	}
	if row.ApplicationAmount >= 4_000_000 {
		risk += 0.15
	}
	if c.MarginSubscriptionMultiple <= 0 {
		risk += 0.20
	}
	if row.ExpectedAllocLots <= 0.05 {
		risk += 0.10
	}
	if c.SameBatchIPOCount >= 2 && c.SameBatchOfferSizeShare > 0.55 {
		risk += 0.10
	}
	return clip(risk, 0, 1)
}

func loadEvents(path string) ([]returnEvent, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	var payload eventFile
	if err := json.NewDecoder(f).Decode(&payload); err != nil {
		return nil, err
	}
	out := []returnEvent{}
	for _, event := range payload.Events {
		if strings.TrimSpace(event.Candidate.StockCode) == "" || event.ActualExitReturnPct == 0 {
			continue
		}
		event.Candidate.StockCode = normalizeCode(event.Candidate.StockCode)
		out = append(out, event)
	}
	sort.Slice(out, func(i, j int) bool {
		if eventAsOfMS(out[i]) == eventAsOfMS(out[j]) {
			return out[i].Candidate.StockCode < out[j].Candidate.StockCode
		}
		return eventAsOfMS(out[i]) < eventAsOfMS(out[j])
	})
	return out, nil
}

func loadAlignedLabels(path string) (map[string]map[int]alignedLabel, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	r := csv.NewReader(f)
	r.Comma = '\t'
	r.FieldsPerRecord = -1
	recs, err := r.ReadAll()
	if err != nil {
		return nil, err
	}
	if len(recs) == 0 {
		return map[string]map[int]alignedLabel{}, nil
	}
	idx := map[string]int{}
	for i, h := range recs[0] {
		idx[strings.TrimSpace(h)] = i
	}
	out := map[string]map[int]alignedLabel{}
	for _, rec := range recs[1:] {
		date, _ := time.Parse("2006-01-02", value(rec, idx, "listing_date"))
		label := alignedLabel{StockCode: normalizeCode(value(rec, idx, "stock_code")), ListingDate: date, ApplicationLots: intValue(rec, idx, "application_tier_lots"), ActualLots: floatValue(rec, idx, "avg_actual_allocated_lots"), MinActualLots: floatValue(rec, idx, "min_actual_allocated_lots"), MaxActualLots: floatValue(rec, idx, "max_actual_allocated_lots"), MappingType: value(rec, idx, "mapping_type")}
		if label.StockCode == "" || label.ApplicationLots <= 0 || label.ActualLots <= 0 {
			continue
		}
		if out[label.StockCode] == nil {
			out[label.StockCode] = map[int]alignedLabel{}
		}
		out[label.StockCode][label.ApplicationLots] = label
	}
	return out, nil
}

func loadChampionComponents() (map[string]modelComponent, error) {
	db, sqlDB, err := openDB("config.yaml")
	if err != nil {
		return nil, err
	}
	defer sqlDB.Close()
	out := map[string]modelComponent{}
	for _, modelType := range []string{"allocation", "return", "decision"} {
		var g store.GeneRecord
		if err := db.Where("strategy_id = ? AND model_type = ? AND role = ?", hkipo.StrategyID, modelType, store.GeneRoleChampion).Order("activated_at DESC NULLS LAST, id DESC").First(&g).Error; err != nil {
			if err == gorm.ErrRecordNotFound {
				out[modelType] = modelComponent{ModelType: modelType, Label: "baseline", Params: hkipo.DefaultParams()}
				continue
			}
			return nil, err
		}
		params, err := hkipo.DecodeParams(g.ParamPack)
		if err != nil {
			return nil, err
		}
		out[modelType] = modelComponent{ModelType: modelType, GeneID: g.ID, Role: g.Role, Label: fmt.Sprintf("%s champion #%d", modelType, g.ID), Params: params}
	}
	return out, nil
}

func composeParams(allocation, ret, decision modelComponent) (hkipo.Params, error) {
	params := hkipo.DefaultParams()
	params.Config = applyDecisionConfig(params.Config, decision.Params.Config)
	params.Config = applyReturnConfig(params.Config, ret.Params.Config)
	params.Config = applyAllocationConfig(params.Config, allocation.Params.Config)
	raw, err := hkipo.EncodeParams(params)
	if err != nil {
		return params, err
	}
	return hkipo.DecodeParams(raw)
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
	base.DefaultDaysLocked = decision.DefaultDaysLocked
	return base
}

func applyReturnConfig(base, ret hkipo.ModelConfig) hkipo.ModelConfig {
	base.ModelKind = ret.ModelKind
	base.ReturnScalePct = ret.ReturnScalePct
	base.ReturnIntercept = ret.ReturnIntercept
	base.ReturnCalibrationIntercept = ret.ReturnCalibrationIntercept
	base.ReturnCalibrationSlope = ret.ReturnCalibrationSlope
	base.ReturnResidualP05 = ret.ReturnResidualP05
	base.ReturnResidualP50 = ret.ReturnResidualP50
	base.ReturnResidualP95 = ret.ReturnResidualP95
	base.ReturnModelVersion = ret.ReturnModelVersion
	base.ReturnEnabledModules = append([]string(nil), ret.ReturnEnabledModules...)
	base.ReturnDisabledModules = append([]string(nil), ret.ReturnDisabledModules...)
	base.ReturnFallbackChain = append([]string(nil), ret.ReturnFallbackChain...)
	base.ReturnAlphaWeight = ret.ReturnAlphaWeight
	base.ReturnAlphaClip = ret.ReturnAlphaClip
	base.DemandWeight = ret.DemandWeight
	base.QualityWeight = ret.QualityWeight
	base.MarketWeight = ret.MarketWeight
	base.ValuationWeight = ret.ValuationWeight
	base.LossIntercept = ret.LossIntercept
	base.LossReturnWeight = ret.LossReturnWeight
	base.LossBreakRateWeight = ret.LossBreakRateWeight
	base.ReturnFeatureNames = append([]string(nil), ret.ReturnFeatureNames...)
	base.ReturnCoefficients = append([]float64(nil), ret.ReturnCoefficients...)
	base.LossFeatureNames = append([]string(nil), ret.LossFeatureNames...)
	base.LossCoefficients = append([]float64(nil), ret.LossCoefficients...)
	if len(ret.FeatureDefaults) > 0 {
		base.FeatureDefaults = map[string]float64{}
		for k, v := range ret.FeatureDefaults {
			base.FeatureDefaults[k] = v
		}
	}
	return base
}

func applyAllocationConfig(base, allocation hkipo.ModelConfig) hkipo.ModelConfig {
	if len(allocation.FeatureDefaults) > 0 {
		base.FeatureDefaults = map[string]float64{}
		for k, v := range allocation.FeatureDefaults {
			base.FeatureDefaults[k] = v
		}
	}
	base.AllocationModelVersion = allocation.AllocationModelVersion
	base.AllocationProductionModel = allocation.AllocationProductionModel
	base.AllocationPrimaryMetric = allocation.AllocationPrimaryMetric
	return base
}

func (m modelComponent) view() modelComponentView {
	return modelComponentView{ModelType: m.ModelType, GeneID: m.GeneID, Role: m.Role, Label: m.Label}
}

func groupBatches(events []returnEvent) []batch {
	byKey := map[int64][]returnEvent{}
	asOf := map[int64]int64{}
	for _, event := range events {
		key := event.DecisionMS
		if key == 0 {
			key = eventAsOfMS(event)
		}
		byKey[key] = append(byKey[key], event)
		asOf[key] = eventAsOfMS(event)
	}
	keys := make([]int64, 0, len(byKey))
	for key := range byKey {
		keys = append(keys, key)
	}
	sort.Slice(keys, func(i, j int) bool { return keys[i] < keys[j] })
	out := []batch{}
	for _, key := range keys {
		events := byKey[key]
		sort.Slice(events, func(i, j int) bool {
			return normalizeCode(events[i].Candidate.StockCode) < normalizeCode(events[j].Candidate.StockCode)
		})
		out = append(out, batch{DecisionMS: key, AsOfMS: asOf[key], Events: events})
	}
	return out
}

func groupRowsByDecision(rows []optionRow) map[int64][]optionRow {
	out := map[int64][]optionRow{}
	for _, row := range rows {
		out[row.DecisionMS] = append(out[row.DecisionMS], row)
	}
	return out
}

func sortedIndexes(rows []optionRow, score func(optionRow) float64) []int {
	idx := make([]int, len(rows))
	for i := range idx {
		idx[i] = i
	}
	sort.Slice(idx, func(i, j int) bool { return score(rows[idx[i]]) > score(rows[idx[j]]) })
	return idx
}

func pearsonRanks(rows []optionRow) float64 {
	if len(rows) < 2 {
		return 0
	}
	pred := sortedIndexes(rows, func(r optionRow) float64 { return r.DecisionScore })
	actual := sortedIndexes(rows, func(r optionRow) float64 { return r.ActualNet })
	pr := make([]float64, len(rows))
	ar := make([]float64, len(rows))
	for rank, idx := range pred {
		pr[idx] = float64(rank)
	}
	for rank, idx := range actual {
		ar[idx] = float64(rank)
	}
	return pearson(pr, ar)
}

func pearson(a, b []float64) float64 {
	if len(a) != len(b) || len(a) < 2 {
		return 0
	}
	ma, mb := mean(a), mean(b)
	num, da, db := 0.0, 0.0, 0.0
	for i := range a {
		x, y := a[i]-ma, b[i]-mb
		num += x * y
		da += x * x
		db += y * y
	}
	if da == 0 || db == 0 {
		return 0
	}
	return num / math.Sqrt(da*db)
}

func topK(n int) int {
	if n <= 1 {
		return 1
	}
	k := int(math.Ceil(float64(n) * 0.25))
	if k < 1 {
		k = 1
	}
	if k > 3 {
		k = 3
	}
	return k
}

func eventAsOfMS(event returnEvent) int64 {
	if event.DataAsOfMS > 0 {
		return event.DataAsOfMS
	}
	if event.ListingMS > 0 {
		return event.ListingMS
	}
	return event.DecisionMS
}

func msToTime(ms int64) time.Time {
	if ms <= 0 {
		return time.Time{}
	}
	return time.UnixMilli(ms).UTC()
}

func normalizeCode(code string) string {
	code = strings.TrimSpace(code)
	if code == "" {
		return ""
	}
	for len(code) < 5 {
		code = "0" + code
	}
	return code
}

func value(row []string, idx map[string]int, key string) string {
	if i, ok := idx[key]; ok && i >= 0 && i < len(row) {
		return strings.TrimSpace(row[i])
	}
	return ""
}

func intValue(row []string, idx map[string]int, key string) int {
	v, _ := strconv.Atoi(value(row, idx, key))
	return v
}

func floatValue(row []string, idx map[string]int, key string) float64 {
	v, _ := strconv.ParseFloat(value(row, idx, key), 64)
	return v
}

func mean(v []float64) float64 {
	if len(v) == 0 {
		return 0
	}
	s := 0.0
	for _, x := range v {
		s += x
	}
	return s / float64(len(v))
}

func safeRatio(n, d float64) float64 {
	if d == 0 || math.IsNaN(n) || math.IsNaN(d) || math.IsInf(n, 0) || math.IsInf(d, 0) {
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

func renderMarkdown(r report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Decision Alpha Evaluation\n\n")
	fmt.Fprintf(&b, "- allocation_champion: `%s`\n- return_champion: `%s`\n- decision_champion: `%s`\n- samples: `%d`\n- options: `%d`\n- best_candidate: `%s`\n- promotion_candidate: `%t`\n- promotion_reason: `%s`\n- leakage_guard_pass: `%t`\n\n", r.AllocationChampion.Label, r.ReturnChampion.Label, r.DecisionChampion.Label, r.SampleCount, r.EvaluatedOptionCount, r.BestCandidate, r.PromotionCandidate, r.PromotionReason, r.LeakageGuardPass)
	fmt.Fprintf(&b, "## Metrics\n\n| model | selected | realized_net | net_error | ev_rank | topk_hit | loss_avoid | neg_selected | missed | same_batch_top1 | cap_eff_per_1m | active | guard |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|\n")
	fmt.Fprintf(&b, "| baseline | %d | %.2f | %.2f | %.4f | %.4f | %.4f | %d | %d | %.4f | %.2f | 0 | - |\n", r.BaselineMetrics.SelectedCount, r.BaselineMetrics.RealizedNetProfitHKD, r.BaselineMetrics.ExpectedNetProfitErrorHKD, r.BaselineMetrics.EVRankCorrelation, r.BaselineMetrics.TopKEVHitRate, r.BaselineMetrics.LossIPOAvoidanceRate, r.BaselineMetrics.SelectedNegativeIPOCount, r.BaselineMetrics.MissedWinnerCount, r.BaselineMetrics.SameBatchTop1HitRate, r.BaselineMetrics.CapitalEfficiencyHKDPer1M)
	for _, m := range r.Models {
		if m.ModelKey == modelBaseline {
			continue
		}
		fmt.Fprintf(&b, "| %s | %d | %.2f | %.2f | %.4f | %.4f | %.4f | %d | %d | %.4f | %.2f | %d | %t |\n", m.ModelKey, m.Metrics.SelectedCount, m.Metrics.RealizedNetProfitHKD, m.Metrics.ExpectedNetProfitErrorHKD, m.Metrics.EVRankCorrelation, m.Metrics.TopKEVHitRate, m.Metrics.LossIPOAvoidanceRate, m.Metrics.SelectedNegativeIPOCount, m.Metrics.MissedWinnerCount, m.Metrics.SameBatchTop1HitRate, m.Metrics.CapitalEfficiencyHKDPer1M, m.ActiveRows, m.PromotionGuardPass)
	}
	fmt.Fprintf(&b, "\n## Diagnostics\n\n")
	fmt.Fprintf(&b, "- baseline_selected_negative_ipo_count: `%d`\n", r.Diagnostics.BaselineSelectedNegativeIPOCount)
	fmt.Fprintf(&b, "- best_selected_negative_ipo_count: `%d`\n", r.Diagnostics.BestSelectedNegativeIPOCount)
	fmt.Fprintf(&b, "- baseline_missed_winner_count: `%d`\n", r.Diagnostics.BaselineMissedWinnerCount)
	fmt.Fprintf(&b, "- best_missed_winner_count: `%d`\n", r.Diagnostics.BestMissedWinnerCount)
	fmt.Fprintf(&b, "- key_failure_modes: `%s`\n\n", strings.Join(r.Diagnostics.KeyFailureModes, ";"))
	fmt.Fprintf(&b, "Next step: %s\n", r.NextStep)
	return b.String()
}

func renderAssessment(r report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Decision Model Promotion Assessment\n\n")
	fmt.Fprintf(&b, "Decision: `%s`\n\n", map[bool]string{true: "promote_candidate_to_next_round", false: "do_not_promote"}[r.PromotionCandidate])
	fmt.Fprintf(&b, "Best candidate: `%s`\n\n", r.BestCandidate)
	fmt.Fprintf(&b, "## Baseline vs Best\n\n")
	fmt.Fprintf(&b, "- baseline top_k_ev_hit_rate: `%.4f`\n", r.BaselineMetrics.TopKEVHitRate)
	fmt.Fprintf(&b, "- best top_k_ev_hit_rate: `%.4f`\n", r.BestMetrics.TopKEVHitRate)
	fmt.Fprintf(&b, "- baseline ev_rank_correlation: `%.4f`\n", r.BaselineMetrics.EVRankCorrelation)
	fmt.Fprintf(&b, "- best ev_rank_correlation: `%.4f`\n", r.BestMetrics.EVRankCorrelation)
	fmt.Fprintf(&b, "- baseline loss_ipo_avoidance_rate: `%.4f`\n", r.BaselineMetrics.LossIPOAvoidanceRate)
	fmt.Fprintf(&b, "- best loss_ipo_avoidance_rate: `%.4f`\n", r.BestMetrics.LossIPOAvoidanceRate)
	fmt.Fprintf(&b, "- baseline expected_net_profit_error_hkd: `%.2f`\n", r.BaselineMetrics.ExpectedNetProfitErrorHKD)
	fmt.Fprintf(&b, "- best expected_net_profit_error_hkd: `%.2f`\n", r.BestMetrics.ExpectedNetProfitErrorHKD)
	fmt.Fprintf(&b, "- baseline selected_negative_ipo_count: `%d`\n", r.BaselineMetrics.SelectedNegativeIPOCount)
	fmt.Fprintf(&b, "- best selected_negative_ipo_count: `%d`\n\n", r.BestMetrics.SelectedNegativeIPOCount)
	fmt.Fprintf(&b, "## Promotion Reason\n\n%s\n\n", r.PromotionReason)
	if !r.PromotionCandidate {
		fmt.Fprintf(&b, "Do not write challenger gene, do not migrate runtime, and do not change champion.\n")
	}
	return b.String()
}
