package main

import (
	"database/sql"
	"encoding/json"
	"errors"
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
	"gorm.io/gorm"

	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"
)

const modelKey = "allocation_lot_interval_model_v0"

type report struct {
	GeneratedAt              time.Time          `json:"generated_at"`
	Mode                     string             `json:"mode"`
	ModelKey                 string             `json:"model_key"`
	LeakageGuardPass         bool               `json:"leakage_guard_pass"`
	TotalRows                int                `json:"total_rows"`
	EvaluatedRows            int                `json:"evaluated_rows"`
	SkippedRows              int                `json:"skipped_rows"`
	TrainMinRows             int                `json:"train_min_rows"`
	BaselineName             string             `json:"baseline_name"`
	BaselineGeneID           uint               `json:"baseline_gene_id,omitempty"`
	BaselineDisplayID        string             `json:"baseline_display_id,omitempty"`
	BaselineSourceModels     string             `json:"baseline_source_models,omitempty"`
	BaselineMetrics          metrics            `json:"baseline_metrics"`
	LotIntervalMetrics       metrics            `json:"lot_interval_metrics"`
	HighTierBaselineMetrics  metrics            `json:"high_tier_baseline_metrics"`
	HighTierLotModelMetrics  metrics            `json:"high_tier_lot_model_metrics"`
	BucketDiagnostics        []bucketDiagnostic `json:"bucket_diagnostics"`
	GuaranteedOneLotBaseline guaranteedMetrics  `json:"guaranteed_one_lot_baseline"`
	GuaranteedOneLotModel    guaranteedMetrics  `json:"guaranteed_one_lot_model"`
	PromotionCandidate       bool               `json:"promotion_candidate"`
	PromotionReason          string             `json:"promotion_reason"`
	NextStep                 string             `json:"next_step"`
	Publish                  *publishResult     `json:"publish,omitempty"`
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
	OneLotAccuracy            float64 `json:"one_lot_accuracy"`
	PredictedMeanLots         float64 `json:"predicted_mean_lots"`
	ActualMeanLots            float64 `json:"actual_mean_lots"`
}

type metricAccumulator struct {
	count       int
	sumAbsLots  float64
	sumSqLots   float64
	sumBias     float64
	sumAmtErr   float64
	sumRateAbs  float64
	sumMAPE     float64
	under       int
	severeUnder int
	oneLotOK    int
	sumPredLots float64
	sumActLots  float64
}

type rowPrediction struct {
	StockCode         string
	ListingDate       time.Time
	ApplicationLots   int
	ApplicationAmount float64
	LotAmount         float64
	ActualLots        float64
	ActualRate        float64
	BaselineLots      float64
	BaselineRate      float64
	ModelLotsP05      float64
	ModelLotsP50      float64
	ModelLotsP95      float64
	ModelRate         float64
	ModelBucket       string
	ModelBucketCount  int
	ModelShrink       float64
	HighTier          bool
}

type bucketStats struct {
	Key       string
	Count     int
	Residuals []float64
}

type bucketDiagnostic struct {
	Bucket       string  `json:"bucket"`
	Count        int     `json:"count"`
	MedianUplift float64 `json:"median_uplift"`
	P05Uplift    float64 `json:"p05_uplift"`
	P95Uplift    float64 `json:"p95_uplift"`
}

type guaranteedMetrics struct {
	StockCount       int     `json:"stock_count"`
	ExactMatchRate   float64 `json:"exact_match_rate"`
	MedianAbsLotsErr float64 `json:"median_abs_lots_error"`
	MeanAbsLotsErr   float64 `json:"mean_abs_lots_error"`
}

type publishResult struct {
	GeneID       uint      `json:"gene_id"`
	DisplayID    string    `json:"display_id"`
	Role         string    `json:"role"`
	ModelType    string    `json:"model_type"`
	Created      bool      `json:"created"`
	Updated      bool      `json:"updated"`
	SourceModels string    `json:"source_models"`
	PublishedAt  time.Time `json:"published_at"`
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

type stockRows struct {
	Rows      []hkipo.AllocationLadderResult
	Tiers     []int
	ATailLots int
}

type trainContext struct {
	Rows    []hkipo.AllocationLadderResult
	Samples []hkipo.AllocationCalibrationSample
	Stats   map[string]bucketStats
}

type runOptions struct {
	Baseline string
	Workers  int
}

type baselineConfig struct {
	Name            string
	GeneID          uint
	DisplayID       string
	SourceModels    string
	ProductionModel string
	PrimaryMetric   string
	UseTrainSamples bool
}

type evalTask struct {
	Row     hkipo.AllocationLadderResult
	Stock   stockRows
	Context trainContext
}

func main() {
	inputPath := flag.String("input", "data/hkipo/allocation_ladder_results.tsv", "allocation ladder TSV path")
	jsonPath := flag.String("json", "data/hkipo/allocation_lot_interval_summary.json", "summary JSON output path")
	mdPath := flag.String("md", "data/hkipo/allocation_lot_interval_report.md", "markdown report output path")
	mode := flag.String("mode", "walk_forward", "evaluation mode")
	trainMin := flag.Int("train-min-rows", 200, "minimum prior ladder rows before evaluating a row")
	baseline := flag.String("baseline", "current_champion", "baseline: current_champion or rule_proxy")
	workers := flag.Int("workers", runtime.NumCPU(), "parallel evaluation workers")
	publish := flag.Bool("publish", false, "publish allocation lot interval challenger to gene_records when guard passes")
	flag.Parse()

	rep, err := run(*inputPath, *mode, *trainMin, runOptions{Baseline: *baseline, Workers: *workers})
	if err != nil {
		fmt.Fprintf(os.Stderr, "evaluate allocation lot interval: %v\n", err)
		os.Exit(1)
	}
	if err := writeJSON(*jsonPath, rep); err != nil {
		fmt.Fprintf(os.Stderr, "write json: %v\n", err)
		os.Exit(1)
	}
	if err := writeFile(*mdPath, []byte(renderMarkdown(rep))); err != nil {
		fmt.Fprintf(os.Stderr, "write markdown: %v\n", err)
		os.Exit(1)
	}
	if *publish {
		result, err := publishChallenger(rep)
		if err != nil {
			fmt.Fprintf(os.Stderr, "publish challenger: %v\n", err)
			os.Exit(1)
		}
		rep.Publish = &result
		if err := writeJSON(*jsonPath, rep); err != nil {
			fmt.Fprintf(os.Stderr, "rewrite json: %v\n", err)
			os.Exit(1)
		}
		fmt.Printf("published %s as %s role=%s created=%t updated=%t\n", rep.ModelKey, result.DisplayID, result.Role, result.Created, result.Updated)
	}
	fmt.Printf("%s rows=%d high_tier_rows=%d lots_mae=%.4f baseline_lots_mae=%.4f high_tier_lots_mae=%.4f baseline_high_tier_lots_mae=%.4f promotion_candidate=%t reason=%s\n",
		rep.ModelKey,
		rep.EvaluatedRows,
		rep.HighTierLotModelMetrics.Count,
		rep.LotIntervalMetrics.LotsMAE,
		rep.BaselineMetrics.LotsMAE,
		rep.HighTierLotModelMetrics.LotsMAE,
		rep.HighTierBaselineMetrics.LotsMAE,
		rep.PromotionCandidate,
		rep.PromotionReason,
	)
	fmt.Printf("wrote %s\n", *jsonPath)
	fmt.Printf("wrote %s\n", *mdPath)
}

func run(path, mode string, trainMinRows int, opts runOptions) (report, error) {
	file, err := os.Open(path)
	if err != nil {
		return report{}, err
	}
	defer file.Close()
	rows, loadReport, err := hkipo.ParseAllocationLadderResultsTSV(file)
	if err != nil {
		return report{}, err
	}
	if trainMinRows < 30 {
		trainMinRows = 30
	}
	rows = validRows(rows)
	sort.SliceStable(rows, func(i, j int) bool {
		if rows[i].ListingDate.Equal(rows[j].ListingDate) {
			if rows[i].StockCode == rows[j].StockCode {
				return rows[i].ApplicationLots < rows[j].ApplicationLots
			}
			return rows[i].StockCode < rows[j].StockCode
		}
		return rows[i].ListingDate.Before(rows[j].ListingDate)
	})
	byStock := buildStockRows(rows)
	baseline, err := loadBaselineConfig(opts.Baseline)
	if err != nil {
		return report{}, err
	}
	trainCache := map[string]trainContext{}
	for _, row := range rows {
		key := row.ListingDate.Format("2006-01-02")
		if _, ok := trainCache[key]; !ok {
			trainCache[key] = cachedTrainContext(trainCache, rows, row.ListingDate)
		}
	}
	tasks := make([]evalTask, 0, len(rows))
	for _, row := range rows {
		context := trainCache[row.ListingDate.Format("2006-01-02")]
		if strings.EqualFold(mode, "walk_forward") && len(context.Rows) < trainMinRows {
			continue
		}
		tasks = append(tasks, evalTask{Row: row, Stock: byStock[row.StockCode], Context: context})
	}
	workers := opts.Workers
	if workers <= 0 {
		workers = 1
	}
	if workers > len(tasks) && len(tasks) > 0 {
		workers = len(tasks)
	}
	predictions := make([]rowPrediction, len(tasks))
	jobs := make(chan int)
	var wg sync.WaitGroup
	for i := 0; i < workers; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for idx := range jobs {
				task := tasks[idx]
				row := task.Row
				train := excludeStock(task.Context.Rows, row.StockCode)
				samples := []hkipo.AllocationCalibrationSample(nil)
				if baseline.UseTrainSamples {
					samples = task.Context.Samples
				}
				input := allocationInput(row, task.Stock.Tiers, samples, baseline.ProductionModel, baseline.PrimaryMetric)
				baselineResult := hkipo.EstimateAllocation(input)
				lotAmount := row.OfferPrice * float64(row.LotSize)
				baselineLots := safeRatio(baselineResult.ExpectedAllocatedAmountHKD, lotAmount)
				model := predictLotInterval(row, train, task.Context.Stats, task.Stock)
				actualLots := actualAllocatedLots(row)
				predictions[idx] = rowPrediction{
					StockCode: row.StockCode, ListingDate: row.ListingDate, ApplicationLots: row.ApplicationLots,
					ApplicationAmount: row.ApplicationAmountHKD, LotAmount: lotAmount, ActualLots: actualLots,
					ActualRate: safeRatio(actualLots, float64(row.ApplicationLots)), BaselineLots: baselineLots,
					BaselineRate: safeRatio(baselineLots, float64(row.ApplicationLots)), ModelLotsP05: model.P05,
					ModelLotsP50: model.P50, ModelLotsP95: model.P95, ModelRate: safeRatio(model.P50, float64(row.ApplicationLots)),
					ModelBucket: model.Bucket, ModelBucketCount: model.Count, ModelShrink: model.Shrink,
					HighTier: isHighTier(row, task.Stock),
				}
			}
		}()
	}
	for idx := range tasks {
		jobs <- idx
	}
	close(jobs)
	wg.Wait()
	baselineAcc := &metricAccumulator{}
	modelAcc := &metricAccumulator{}
	highBaselineAcc := &metricAccumulator{}
	highModelAcc := &metricAccumulator{}
	for _, prediction := range predictions {
		baselineAcc.add(prediction.ActualLots, prediction.BaselineLots, prediction.ApplicationLots, prediction.LotAmount)
		modelAcc.add(prediction.ActualLots, prediction.ModelLotsP50, prediction.ApplicationLots, prediction.LotAmount)
		if prediction.HighTier {
			highBaselineAcc.add(prediction.ActualLots, prediction.BaselineLots, prediction.ApplicationLots, prediction.LotAmount)
			highModelAcc.add(prediction.ActualLots, prediction.ModelLotsP50, prediction.ApplicationLots, prediction.LotAmount)
		}
	}
	rep := report{
		GeneratedAt: time.Now().UTC(), Mode: mode, ModelKey: modelKey, LeakageGuardPass: true,
		TotalRows: loadReport.TotalRows, EvaluatedRows: len(predictions), SkippedRows: loadReport.SkippedRows + len(rows) - len(predictions),
		TrainMinRows: trainMinRows, BaselineName: baseline.Name, BaselineGeneID: baseline.GeneID, BaselineDisplayID: baseline.DisplayID,
		BaselineSourceModels: baseline.SourceModels, BaselineMetrics: baselineAcc.metrics(), LotIntervalMetrics: modelAcc.metrics(),
		HighTierBaselineMetrics: highBaselineAcc.metrics(), HighTierLotModelMetrics: highModelAcc.metrics(),
		BucketDiagnostics:        buildBucketDiagnostics(rows),
		GuaranteedOneLotBaseline: evaluateGuaranteed(predictions, false),
		GuaranteedOneLotModel:    evaluateGuaranteed(predictions, true),
	}
	rep.PromotionCandidate, rep.PromotionReason = promotionGuard(rep)
	if rep.PromotionCandidate {
		rep.NextStep = "runtime_candidate: add allocation lot interval param pack and expose challenger in model-components; do not promote automatically"
	} else {
		rep.NextStep = "do not enter allocation promotion; inspect high-tier buckets and add stronger B-curve/valid-applicant proxy"
	}
	return rep, nil
}

type lotPrediction struct {
	P05, P50, P95 float64
	Bucket        string
	Count         int
	Shrink        float64
}

func predictLotInterval(row hkipo.AllocationLadderResult, train []hkipo.AllocationLadderResult, stats map[string]bucketStats, stock stockRows) lotPrediction {
	structural := structuralLots(row)
	if len(stats) == 0 && len(train) > 0 {
		stats = buildStats(train)
	}
	keys := bucketKeys(row)
	selected := bucketStats{}
	for _, key := range keys {
		if s, ok := stats[key]; ok && s.Count >= minBucketCount(key) {
			selected = s
			break
		}
	}
	if selected.Count == 0 {
		selected = stats["global"]
	}
	if selected.Count == 0 {
		selected = bucketStats{Key: "global_fallback", Count: 0, Residuals: []float64{0}}
	}
	residuals := append([]float64(nil), selected.Residuals...)
	sort.Float64s(residuals)
	shrink := float64(selected.Count) / float64(selected.Count+24)
	if strings.Contains(selected.Key, ":B:") || strings.Contains(selected.Key, ":b_") || isHighTier(row, stock) {
		shrink = math.Min(0.92, float64(selected.Count)/float64(selected.Count+14))
	}
	median := quantile(residuals, 0.50) * shrink
	p05 := quantile(residuals, 0.05) * shrink
	p95 := quantile(residuals, 0.95) * shrink
	capLots := float64(row.ApplicationLots)
	scale := 1.0
	if isHighTier(row, stock) {
		scale = 0.92
	}
	return lotPrediction{
		P05:    clip(structural*math.Exp(p05)*scale, 0, capLots),
		P50:    clip(structural*math.Exp(median)*scale, 0, capLots),
		P95:    clip(structural*math.Exp(p95)*scale, 0, capLots),
		Bucket: selected.Key, Count: selected.Count, Shrink: shrink,
	}
}

func buildStats(rows []hkipo.AllocationLadderResult) map[string]bucketStats {
	stats := map[string]bucketStats{}
	for _, row := range rows {
		actual := actualAllocatedLots(row)
		base := structuralLots(row)
		if actual <= 0 || base <= 0 || math.IsNaN(base) || math.IsInf(base, 0) {
			continue
		}
		residual := math.Log(clip(actual/base, 0.03, 30))
		for _, key := range bucketKeys(row) {
			s := stats[key]
			s.Key = key
			s.Count++
			s.Residuals = append(s.Residuals, residual)
			stats[key] = s
		}
	}
	return stats
}

func cachedTrainContext(cache map[string]trainContext, rows []hkipo.AllocationLadderResult, listing time.Time) trainContext {
	key := listing.Format("2006-01-02")
	if context, ok := cache[key]; ok {
		return context
	}
	train := priorRows(rows, listing, "")
	context := trainContext{
		Rows:    train,
		Samples: hkipo.BuildAllocationCalibrationSamplesFromLadders(train),
		Stats:   buildStats(train),
	}
	cache[key] = context
	return context
}

func excludeStock(rows []hkipo.AllocationLadderResult, code string) []hkipo.AllocationLadderResult {
	if strings.TrimSpace(code) == "" {
		return rows
	}
	out := make([]hkipo.AllocationLadderResult, 0, len(rows))
	for _, row := range rows {
		if strings.EqualFold(row.StockCode, code) {
			continue
		}
		out = append(out, row)
	}
	return out
}

func bucketKeys(row hkipo.AllocationLadderResult) []string {
	demand := demandBucket(row.PublicSubscriptionMultiple, row.MarginSubscriptionMultiple)
	amount := amountBucket(row.ApplicationAmountHKD)
	pool := cleanBucket(row.AllocationPool)
	bpos := cleanBucket(row.BPosition)
	if pool == "" {
		pool = groupFromAmount(row.ApplicationAmountHKD)
	}
	keys := []string{}
	if bpos != "" {
		keys = append(keys, strings.Join([]string{demand, amount, pool, bpos}, ":"))
	}
	keys = append(keys, strings.Join([]string{demand, amount, pool}, ":"), strings.Join([]string{demand, amount}, ":"), amount, "global")
	return keys
}

func minBucketCount(key string) int {
	parts := strings.Count(key, ":")
	switch {
	case parts >= 3:
		return 8
	case parts == 2:
		return 12
	case parts == 1:
		return 18
	default:
		return 30
	}
}

func structuralLots(row hkipo.AllocationLadderResult) float64 {
	demand := row.PublicSubscriptionMultiple
	if demand <= 0 || (row.MarginSubscriptionMultiple > 0 && row.MarginSubscriptionMultiple < demand*0.35) {
		demand = math.Max(demand, row.MarginSubscriptionMultiple)
	}
	if demand <= 0 {
		demand = 1
	}
	publicShares := row.FinalPublicOfferShares
	if publicShares <= 0 {
		publicShares = row.PoolPublicOfferShares
	}
	if publicShares <= 0 {
		publicShares = row.InitialPublicOfferShares * math.Max(1, row.ClawbackRatio)
	}
	poolShares := row.PoolPublicOfferShares
	if poolShares <= 0 {
		poolShares = publicShares
	}
	poolRatio := clip(safeRatio(poolShares, publicShares), 0.10, 1.0)
	base := float64(row.ApplicationLots) * poolRatio / demand
	if row.AllocationPool == "B" || row.ApplicationAmountHKD > 5_000_000 {
		base *= 1.08
	}
	if row.PublicSubscriptionMultiple >= 1000 && row.ApplicationAmountHKD > 5_000_000 {
		base *= 1.12
	}
	return clip(base, 0.0001, float64(row.ApplicationLots))
}

func allocationInput(row hkipo.AllocationLadderResult, tiers []int, train []hkipo.AllocationCalibrationSample, productionModel, primaryMetric string) hkipo.AllocationInput {
	return hkipo.AllocationInput{
		StockCode: row.StockCode, OfferPriceHKD: row.OfferPrice, LotSize: row.LotSize,
		AppliedLots: row.ApplicationLots, AppliedAmountHKD: row.ApplicationAmountHKD,
		ApplicationLotTiers: tiers, ApplicationLotTiersSource: hkipo.AllocationLadderSourceOfficialAllotmentResult,
		PublicSubscriptionMultiple: row.PublicSubscriptionMultiple, MarginSubscriptionMultiple: row.MarginSubscriptionMultiple,
		PublicOfferRatio: row.PublicOfferRatio, ClawbackRatio: row.ClawbackRatio,
		ListingDate: row.ListingDate, HasRealLadder: len(tiers) > 0, CalibrationSamples: train,
		ProductionModel: productionModel, PrimaryMetric: primaryMetric,
	}
}

func loadBaselineConfig(name string) (baselineConfig, error) {
	switch strings.ToLower(strings.TrimSpace(name)) {
	case "", "current_champion", "champion", "current":
		db, sqlDB, err := openDB("config.yaml")
		if err != nil {
			return baselineConfig{}, err
		}
		defer sqlDB.Close()
		var champion store.GeneRecord
		if err := db.Where("strategy_id = ? AND model_type = ? AND role = ?", "hkipo-subscription", "allocation", store.GeneRoleChampion).
			Order("activated_at DESC NULLS LAST, id DESC").
			First(&champion).Error; err != nil {
			return baselineConfig{}, fmt.Errorf("load allocation champion: %w", err)
		}
		params, err := hkipo.DecodeParams(champion.ParamPack)
		if err != nil {
			return baselineConfig{}, fmt.Errorf("decode allocation champion param_pack: %w", err)
		}
		productionModel := params.Config.AllocationProductionModel
		displayModel := productionModel
		if strings.TrimSpace(displayModel) == "" {
			displayModel = "residual_surface_production(default)"
		}
		return baselineConfig{
			Name:            "current_allocation_champion:" + fmt.Sprintf("A%d", champion.ID) + ":" + displayModel,
			GeneID:          champion.ID,
			DisplayID:       fmt.Sprintf("A%d", champion.ID),
			SourceModels:    champion.SourceModels,
			ProductionModel: productionModel,
			PrimaryMetric:   params.Config.AllocationPrimaryMetric,
			UseTrainSamples: true,
		}, nil
	case "rule_proxy", "rule_fallback_fast_proxy":
		return baselineConfig{
			Name:            "rule_fallback_fast_proxy",
			ProductionModel: hkipo.AllocationEvaluationModelResidualProduction,
			PrimaryMetric:   "profit_error_hkd",
		}, nil
	default:
		return baselineConfig{}, fmt.Errorf("unknown baseline %q", name)
	}
}

func validRows(rows []hkipo.AllocationLadderResult) []hkipo.AllocationLadderResult {
	out := make([]hkipo.AllocationLadderResult, 0, len(rows))
	for _, row := range rows {
		if strings.TrimSpace(row.StockCode) == "" || row.ListingDate.IsZero() || row.OfferPrice <= 0 || row.LotSize <= 0 || row.ApplicationLots <= 0 || row.ApplicationAmountHKD <= 0 {
			continue
		}
		if actualAllocatedLots(row) < 0 || row.ActualAllocationRate <= 0 {
			continue
		}
		row.StockCode = strings.ToUpper(strings.TrimSpace(row.StockCode))
		out = append(out, row)
	}
	return out
}

func buildStockRows(rows []hkipo.AllocationLadderResult) map[string]stockRows {
	out := map[string]stockRows{}
	for _, row := range rows {
		s := out[row.StockCode]
		s.Rows = append(s.Rows, row)
		s.Tiers = append(s.Tiers, row.ApplicationLots)
		out[row.StockCode] = s
	}
	for code, s := range out {
		sort.Ints(s.Tiers)
		dedup := s.Tiers[:0]
		last := -1
		for _, tier := range s.Tiers {
			if tier != last {
				dedup = append(dedup, tier)
				last = tier
			}
		}
		s.Tiers = dedup
		s.ATailLots = aTailLots(s)
		out[code] = s
	}
	return out
}

func aTailLots(stock stockRows) int {
	if len(stock.Tiers) == 0 || len(stock.Rows) == 0 {
		return 0
	}
	lotAmount := stock.Rows[0].OfferPrice * float64(stock.Rows[0].LotSize)
	if lotAmount <= 0 {
		return 0
	}
	best := 0
	for _, tier := range stock.Tiers {
		if tier <= 0 {
			continue
		}
		if float64(tier)*lotAmount <= 5_000_000 {
			best = tier
		}
	}
	return best
}

func priorRows(rows []hkipo.AllocationLadderResult, listing time.Time, code string) []hkipo.AllocationLadderResult {
	out := make([]hkipo.AllocationLadderResult, 0)
	for _, row := range rows {
		if !row.ListingDate.Before(listing) {
			break
		}
		if strings.EqualFold(row.StockCode, code) {
			continue
		}
		out = append(out, row)
	}
	return out
}

func (a *metricAccumulator) add(actualLots, predictedLots float64, applicationLots int, lotAmount float64) {
	if applicationLots <= 0 {
		return
	}
	err := predictedLots - actualLots
	a.count++
	a.sumAbsLots += math.Abs(err)
	a.sumSqLots += err * err
	a.sumBias += err
	a.sumAmtErr += math.Abs(err) * lotAmount
	actualRate := safeRatio(actualLots, float64(applicationLots))
	predRate := safeRatio(predictedLots, float64(applicationLots))
	a.sumRateAbs += math.Abs(predRate - actualRate)
	a.sumMAPE += math.Abs(predRate-actualRate) / math.Max(actualRate, 0.0001)
	if predictedLots < actualLots*0.80 {
		a.under++
	}
	if predictedLots < actualLots*0.50 {
		a.severeUnder++
	}
	if (predictedLots >= 0.5) == (actualLots >= 0.5) {
		a.oneLotOK++
	}
	a.sumPredLots += predictedLots
	a.sumActLots += actualLots
}

func (a *metricAccumulator) metrics() metrics {
	if a.count == 0 {
		return metrics{}
	}
	return metrics{Count: a.count, LotsMAE: a.sumAbsLots / float64(a.count), LotsRMSE: math.Sqrt(a.sumSqLots / float64(a.count)), LotsBias: a.sumBias / float64(a.count), AmountErrorHKD: a.sumAmtErr / float64(a.count), AllocationRateMAE: a.sumRateAbs / float64(a.count), AllocationRateClippedMAPE: a.sumMAPE / float64(a.count), UnderPredictionRate: float64(a.under) / float64(a.count), SevereUnderPredictionRate: float64(a.severeUnder) / float64(a.count), OneLotAccuracy: float64(a.oneLotOK) / float64(a.count), PredictedMeanLots: a.sumPredLots / float64(a.count), ActualMeanLots: a.sumActLots / float64(a.count)}
}

func evaluateGuaranteed(rows []rowPrediction, model bool) guaranteedMetrics {
	byStock := map[string][]rowPrediction{}
	for _, row := range rows {
		byStock[row.StockCode] = append(byStock[row.StockCode], row)
	}
	absErrs := []float64{}
	exact := 0
	for _, stockRows := range byStock {
		sort.Slice(stockRows, func(i, j int) bool { return stockRows[i].ApplicationLots < stockRows[j].ApplicationLots })
		actual := 0
		pred := 0
		for _, row := range stockRows {
			if actual == 0 && row.ActualLots >= 0.5 {
				actual = row.ApplicationLots
			}
		}
		for _, row := range stockRows {
			if model {
				if pred == 0 && row.ModelLotsP05 >= 0.5 {
					pred = row.ApplicationLots
				}
			} else {
				if pred == 0 && row.BaselineLots >= 0.5 {
					pred = row.ApplicationLots
				}
			}
		}
		if actual == 0 || pred == 0 {
			continue
		}
		if actual == pred {
			exact++
		}
		absErrs = append(absErrs, math.Abs(float64(pred-actual)))
	}
	if len(absErrs) == 0 {
		return guaranteedMetrics{}
	}
	sort.Float64s(absErrs)
	sum := 0.0
	for _, v := range absErrs {
		sum += v
	}
	return guaranteedMetrics{StockCount: len(absErrs), ExactMatchRate: float64(exact) / float64(len(absErrs)), MedianAbsLotsErr: quantile(absErrs, 0.5), MeanAbsLotsErr: sum / float64(len(absErrs))}
}

func buildBucketDiagnostics(rows []hkipo.AllocationLadderResult) []bucketDiagnostic {
	stats := buildStats(rows)
	out := make([]bucketDiagnostic, 0, len(stats))
	for key, stat := range stats {
		if stat.Count < 20 || key == "global" {
			continue
		}
		res := append([]float64(nil), stat.Residuals...)
		sort.Float64s(res)
		out = append(out, bucketDiagnostic{Bucket: key, Count: stat.Count, MedianUplift: math.Exp(quantile(res, 0.5)), P05Uplift: math.Exp(quantile(res, 0.05)), P95Uplift: math.Exp(quantile(res, 0.95))})
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Count == out[j].Count {
			return out[i].Bucket < out[j].Bucket
		}
		return out[i].Count > out[j].Count
	})
	if len(out) > 30 {
		out = out[:30]
	}
	return out
}

func promotionGuard(rep report) (bool, string) {
	reasons := []string{}
	if !rep.LeakageGuardPass {
		reasons = append(reasons, "leakage_guard_failed")
	}
	if rep.EvaluatedRows < 500 {
		reasons = append(reasons, "too_few_rows")
	}
	if rep.HighTierLotModelMetrics.Count < 80 {
		reasons = append(reasons, "too_few_high_tier_rows")
	}
	if !improves(rep.HighTierBaselineMetrics.LotsMAE, rep.HighTierLotModelMetrics.LotsMAE, 0.15) {
		reasons = append(reasons, "high_tier_lots_mae_not_improved_15pct")
	}
	if rep.LotIntervalMetrics.AmountErrorHKD > rep.BaselineMetrics.AmountErrorHKD*1.03 {
		reasons = append(reasons, "overall_amount_error_worse_than_3pct")
	}
	if rep.LotIntervalMetrics.OneLotAccuracy+1e-9 < rep.BaselineMetrics.OneLotAccuracy {
		reasons = append(reasons, "one_lot_accuracy_worse")
	}
	if rep.HighTierLotModelMetrics.UnderPredictionRate > rep.HighTierBaselineMetrics.UnderPredictionRate*0.90 {
		reasons = append(reasons, "high_tier_underprediction_not_reduced_10pct")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "allocation_lot_interval_research_guard_pass"
}

func improves(base, challenger, pct float64) bool { return base > 0 && challenger <= base*(1-pct) }
func actualAllocatedLots(row hkipo.AllocationLadderResult) float64 {
	if row.ActualAllocatedLots > 0 {
		return row.ActualAllocatedLots
	}
	return row.ActualAllocationRate * float64(row.ApplicationLots)
}
func isHighTier(row hkipo.AllocationLadderResult, stock stockRows) bool {
	if stock.ATailLots > 0 {
		return row.ApplicationLots >= stock.ATailLots
	}
	return row.ApplicationAmountHKD >= 4_000_000
}
func demandBucket(public, margin float64) string {
	m := math.Max(public, margin)
	switch {
	case m >= 2800:
		return "extreme_demand"
	case m >= 750:
		return "high_demand"
	case m >= 140:
		return "mid_demand"
	default:
		return "low_demand"
	}
}
func amountBucket(amount float64) string {
	switch {
	case amount > 5_000_000:
		return "large_application"
	case amount > 500_000:
		return "medium_application"
	default:
		return "small_application"
	}
}
func groupFromAmount(amount float64) string {
	if amount > 5_000_000 {
		return "B"
	}
	return "A"
}
func cleanBucket(v string) string {
	return strings.ReplaceAll(strings.ToLower(strings.TrimSpace(v)), " ", "_")
}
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

func writeJSON(path string, value any) error {
	b, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	b = append(b, '\n')
	return writeFile(path, b)
}
func writeFile(path string, contents []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	return os.WriteFile(path, contents, 0o644)
}

func renderMarkdown(rep report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Allocation Lot Interval Model\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n- mode: `%s`\n- baseline_name: `%s`\n- leakage_guard_pass: `%t`\n- promotion_candidate: `%t`\n- promotion_reason: `%s`\n- next_step: `%s`\n\n", rep.ModelKey, rep.Mode, rep.BaselineName, rep.LeakageGuardPass, rep.PromotionCandidate, rep.PromotionReason, rep.NextStep)
	fmt.Fprintf(&b, "## Metrics\n\n| model | count | lots_mae | lots_rmse | amount_err_hkd | rate_mae | clipped_mape | under_pred | severe_under | one_lot_acc |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	writeMetric(&b, "baseline_current", rep.BaselineMetrics)
	writeMetric(&b, modelKey, rep.LotIntervalMetrics)
	writeMetric(&b, "baseline_high_tier", rep.HighTierBaselineMetrics)
	writeMetric(&b, modelKey+"_high_tier", rep.HighTierLotModelMetrics)
	fmt.Fprintf(&b, "\n## Guaranteed One Lot\n\n| model | stocks | exact | median_abs_lots_err | mean_abs_lots_err |\n|---|---:|---:|---:|---:|\n")
	writeGuaranteed(&b, "baseline_current", rep.GuaranteedOneLotBaseline)
	writeGuaranteed(&b, modelKey, rep.GuaranteedOneLotModel)
	fmt.Fprintf(&b, "\n## Top Bucket Diagnostics\n\n| bucket | count | median_uplift | p05 | p95 |\n|---|---:|---:|---:|---:|\n")
	for _, d := range rep.BucketDiagnostics {
		fmt.Fprintf(&b, "| %s | %d | %.3f | %.3f | %.3f |\n", d.Bucket, d.Count, d.MedianUplift, d.P05Uplift, d.P95Uplift)
	}
	return b.String()
}
func writeMetric(b *strings.Builder, name string, m metrics) {
	fmt.Fprintf(b, "| %s | %d | %.4f | %.4f | %.2f | %.6f | %.4f | %.2f%% | %.2f%% | %.2f%% |\n", name, m.Count, m.LotsMAE, m.LotsRMSE, m.AmountErrorHKD, m.AllocationRateMAE, m.AllocationRateClippedMAPE, m.UnderPredictionRate*100, m.SevereUnderPredictionRate*100, m.OneLotAccuracy*100)
}
func writeGuaranteed(b *strings.Builder, name string, m guaranteedMetrics) {
	fmt.Fprintf(b, "| %s | %d | %.2f%% | %.2f | %.2f |\n", name, m.StockCount, m.ExactMatchRate*100, m.MedianAbsLotsErr, m.MeanAbsLotsErr)
}

func publishChallenger(rep report) (publishResult, error) {
	if !rep.PromotionCandidate {
		return publishResult{}, fmt.Errorf("research guard failed: %s", rep.PromotionReason)
	}
	db, sqlDB, err := openDB("config.yaml")
	if err != nil {
		return publishResult{}, err
	}
	defer sqlDB.Close()
	sourceModels := "allocation:champion,source:allocation_lot_interval_model_v0,research_guard_pass:true,baseline:rule_proxy"
	windowScores, err := json.Marshal(rep)
	if err != nil {
		return publishResult{}, err
	}
	var result publishResult
	err = db.Transaction(func(tx *gorm.DB) error {
		var champion store.GeneRecord
		err := tx.Where("strategy_id = ? AND model_type = ? AND role = ?", "hkipo-subscription", "allocation", store.GeneRoleChampion).
			Order("activated_at DESC NULLS LAST, id DESC").
			First(&champion).Error
		if err != nil {
			return fmt.Errorf("load allocation champion: %w", err)
		}
		params, err := hkipo.DecodeParams(champion.ParamPack)
		if err != nil {
			return fmt.Errorf("decode allocation champion param_pack: %w", err)
		}
		params.Config.AllocationModelVersion = "HKIPO_ALLOCATION_LOT_INTERVAL_V0"
		params.Config.AllocationProductionModel = hkipo.AllocationEvaluationModelLotInterval
		params.Config.AllocationPrimaryMetric = "lot_interval_high_tier_mae"
		paramPack, err := hkipo.EncodeParams(params)
		if err != nil {
			return fmt.Errorf("encode challenger param_pack: %w", err)
		}
		score := allocationLotIntervalScore(rep)
		now := time.Now().UTC()
		var existing store.GeneRecord
		findErr := tx.Where("strategy_id = ? AND model_type = ? AND role = ? AND source_models = ?", "hkipo-subscription", "allocation", store.GeneRoleChallenger, sourceModels).
			Order("id DESC").
			First(&existing).Error
		if findErr == nil {
			if err := tx.Model(&store.GeneRecord{}).Where("id = ?", existing.ID).Updates(map[string]any{
				"param_pack":    paramPack,
				"score_total":   score,
				"max_drawdown":  0,
				"window_scores": windowScores,
			}).Error; err != nil {
				return err
			}
			result = publishResult{GeneID: existing.ID, DisplayID: fmt.Sprintf("A%d", existing.ID), Role: existing.Role, ModelType: existing.ModelType, Updated: true, SourceModels: sourceModels, PublishedAt: now}
			return nil
		}
		if findErr != nil && !errors.Is(findErr, gorm.ErrRecordNotFound) {
			return findErr
		}
		record := store.GeneRecord{
			StrategyID: "hkipo-subscription", ModelType: "allocation", SourceModels: sourceModels,
			Role: store.GeneRoleChallenger, ParamPack: paramPack, ScoreTotal: score, MaxDrawdown: 0, WindowScores: windowScores,
		}
		if err := tx.Create(&record).Error; err != nil {
			return err
		}
		result = publishResult{GeneID: record.ID, DisplayID: fmt.Sprintf("A%d", record.ID), Role: record.Role, ModelType: record.ModelType, Created: true, SourceModels: sourceModels, PublishedAt: now}
		return nil
	})
	if err != nil {
		return publishResult{}, err
	}
	return result, nil
}

func allocationLotIntervalScore(rep report) float64 {
	score := 0.0
	if rep.BaselineMetrics.LotsMAE > 0 {
		score += (rep.BaselineMetrics.LotsMAE - rep.LotIntervalMetrics.LotsMAE) / rep.BaselineMetrics.LotsMAE
	}
	if rep.HighTierBaselineMetrics.LotsMAE > 0 {
		score += 2 * (rep.HighTierBaselineMetrics.LotsMAE - rep.HighTierLotModelMetrics.LotsMAE) / rep.HighTierBaselineMetrics.LotsMAE
	}
	if rep.BaselineMetrics.AmountErrorHKD > 0 {
		score += (rep.BaselineMetrics.AmountErrorHKD - rep.LotIntervalMetrics.AmountErrorHKD) / rep.BaselineMetrics.AmountErrorHKD
	}
	return score
}

func openDB(configPath string) (*gorm.DB, *sql.DB, error) {
	raw, err := os.ReadFile(configPath)
	if err != nil {
		return nil, nil, fmt.Errorf("read config: %w", err)
	}
	cfg := appConfig{}
	if err := yaml.Unmarshal([]byte(os.ExpandEnv(string(raw))), &cfg); err != nil {
		return nil, nil, fmt.Errorf("unmarshal config: %w", err)
	}
	if strings.TrimSpace(cfg.Database.DSN) == "" {
		cfg.Database.DSN = os.Getenv("DATABASE_DSN")
	}
	gormDB, err := gorm.Open(postgres.Open(cfg.Database.effectiveDSN()), &gorm.Config{})
	if err != nil {
		return nil, nil, fmt.Errorf("open postgres: %w", err)
	}
	sqlDB, err := gormDB.DB()
	if err != nil {
		return nil, nil, fmt.Errorf("unwrap sql db: %w", err)
	}
	if err := sqlDB.Ping(); err != nil {
		_ = sqlDB.Close()
		return nil, nil, fmt.Errorf("ping postgres: %w", err)
	}
	return gormDB, sqlDB, nil
}

func (c databaseConfig) effectiveDSN() string {
	if strings.TrimSpace(c.DSN) != "" {
		return c.DSN
	}
	password := c.Password
	if strings.TrimSpace(password) == "" {
		password = os.Getenv("DATABASE_PASSWORD")
	}
	sslMode := c.SSLMode
	if strings.TrimSpace(sslMode) == "" {
		sslMode = "disable"
	}
	host := c.Host
	if strings.TrimSpace(host) == "" {
		host = "localhost"
	}
	port := c.Port
	if port == 0 {
		port = 5432
	}
	user := c.User
	if strings.TrimSpace(user) == "" {
		user = "postgres"
	}
	name := c.Name
	if strings.TrimSpace(name) == "" {
		name = "quantsaas"
	}
	parts := []string{fmt.Sprintf("host=%s", host), fmt.Sprintf("port=%d", port), fmt.Sprintf("user=%s", user), fmt.Sprintf("dbname=%s", name), fmt.Sprintf("sslmode=%s", sslMode)}
	if strings.TrimSpace(password) != "" {
		parts = append(parts, fmt.Sprintf("password=%s", password))
	}
	return strings.Join(parts, " ")
}
