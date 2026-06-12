package main

import (
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"os"
	"sort"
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

type r40AppConfig struct {
	Database r40DatabaseConfig `yaml:"database"`
}

type r40DatabaseConfig struct {
	Host     string `yaml:"host"`
	Port     int    `yaml:"port"`
	User     string `yaml:"user"`
	Password string `yaml:"password"`
	Name     string `yaml:"name"`
	SSLMode  string `yaml:"ssl_mode"`
	DSN      string `yaml:"dsn"`
}

func (c r40DatabaseConfig) effectiveDSN() string {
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
	parts := []string{
		fmt.Sprintf("host=%s", host),
		fmt.Sprintf("port=%d", port),
		fmt.Sprintf("user=%s", user),
		fmt.Sprintf("dbname=%s", name),
		fmt.Sprintf("sslmode=%s", sslMode),
	}
	if strings.TrimSpace(password) != "" {
		parts = append(parts, fmt.Sprintf("password=%s", password))
	}
	return strings.Join(parts, " ")
}

type r40GeneSummary struct {
	ID                 uint                     `json:"id"`
	DisplayID          string                   `json:"display_id"`
	Role               string                   `json:"role,omitempty"`
	SourceModels       string                   `json:"source_models,omitempty"`
	ScoreTotal         float64                  `json:"score_total,omitempty"`
	CreatedAt          time.Time                `json:"created_at"`
	ActivatedAt        *time.Time               `json:"activated_at,omitempty"`
	ParamModelKind     string                   `json:"param_model_kind,omitempty"`
	ReturnModelVersion string                   `json:"return_model_version,omitempty"`
	WindowReport       *hkipo.CalibrationReport `json:"window_report,omitempty"`
}

type r40Report struct {
	GeneratedAt             time.Time                     `json:"generated_at"`
	Mode                    string                        `json:"mode"`
	ModelKey                string                        `json:"model_key"`
	LeakageGuardPass        bool                          `json:"leakage_guard_pass"`
	LiveFeatureAllowlist    []string                      `json:"live_feature_allowlist"`
	GeneSummaries           map[string]*r40GeneSummary    `json:"gene_summaries"`
	BaselineMetrics         map[string]returnModelMetrics `json:"baseline_metrics"`
	R40Metrics              returnModelMetrics            `json:"r40_metrics"`
	TopKBoundaryDiagnostics r40BoundaryDiagnostics        `json:"top_k_boundary_diagnostics"`
	R40AlphaActiveCount     int                           `json:"r40_alpha_active_count"`
	R40AlphaActiveBreakdown map[string]int                `json:"r40_alpha_active_breakdown"`
	BeatsR39                bool                          `json:"beats_r39"`
	BeatsR31                bool                          `json:"beats_r31"`
	BeatsR29                bool                          `json:"beats_r29"`
	BeatsMarketRegimePrior  bool                          `json:"beats_market_regime_prior_v2"`
	PromotionCandidate      bool                          `json:"promotion_candidate"`
	PromotionReason         string                        `json:"promotion_reason"`
	NextAlphaDirection      string                        `json:"next_alpha_direction"`
}

type r41Report struct {
	GeneratedAt             time.Time                     `json:"generated_at"`
	Mode                    string                        `json:"mode"`
	ModelKey                string                        `json:"model_key"`
	LeakageGuardPass        bool                          `json:"leakage_guard_pass"`
	LiveFeatureAllowlist    []string                      `json:"live_feature_allowlist"`
	BaselineMetrics         map[string]returnModelMetrics `json:"baseline_metrics"`
	R40Metrics              returnModelMetrics            `json:"r40_metrics"`
	R41Metrics              returnModelMetrics            `json:"r41_metrics"`
	TopKBoundaryDiagnostics r40BoundaryDiagnostics        `json:"top_k_boundary_diagnostics"`
	R41AlphaActiveCount     int                           `json:"r41_alpha_active_count"`
	R41AlphaActiveBreakdown map[string]int                `json:"r41_alpha_active_breakdown"`
	BeatsR39                bool                          `json:"beats_r39"`
	BeatsMarketRegimePrior  bool                          `json:"beats_market_regime_prior_v2"`
	PreservesR40EVRank      bool                          `json:"preserves_r40_ev_rank"`
	PreservesR40TopK        bool                          `json:"preserves_r40_top_k"`
	PreservesR40LossAvoid   bool                          `json:"preserves_r40_loss_avoidance"`
	RepairsDirection        bool                          `json:"repairs_direction_accuracy"`
	RepairsNetError         bool                          `json:"repairs_net_error_hkd"`
	PromotionCandidate      bool                          `json:"promotion_candidate"`
	PromotionReason         string                        `json:"promotion_reason"`
}

type r42Report struct {
	GeneratedAt             time.Time                     `json:"generated_at"`
	Mode                    string                        `json:"mode"`
	ModelKey                string                        `json:"model_key"`
	LeakageGuardPass        bool                          `json:"leakage_guard_pass"`
	LiveFeatureAllowlist    []string                      `json:"live_feature_allowlist"`
	BaselineMetrics         map[string]returnModelMetrics `json:"baseline_metrics"`
	R40Metrics              returnModelMetrics            `json:"r40_metrics"`
	R41Metrics              returnModelMetrics            `json:"r41_metrics"`
	R42Metrics              returnModelMetrics            `json:"r42_metrics"`
	R42AlphaActiveCount     int                           `json:"r42_alpha_active_count"`
	R42AlphaActiveBreakdown map[string]int                `json:"r42_alpha_active_breakdown"`
	SelectedDiagnostics     r42SelectedDiagnostics        `json:"selected_diagnostics"`
	RepairsLossAvoidance    bool                          `json:"repairs_loss_avoidance"`
	RepairsActiveRows       bool                          `json:"repairs_active_rows"`
	PreservesR41TopK        bool                          `json:"preserves_r41_top_k"`
	PreservesR41EVRank      bool                          `json:"preserves_r41_ev_rank"`
	PreservesR41NetErr      bool                          `json:"preserves_r41_net_error"`
	PreservesR41DirAcc      bool                          `json:"preserves_r41_direction_accuracy"`
	BeatsR39                bool                          `json:"beats_r39"`
	BeatsMarketRegimePrior  bool                          `json:"beats_market_regime_prior_v2"`
	PromotionCandidate      bool                          `json:"promotion_candidate"`
	PromotionReason         string                        `json:"promotion_reason"`
}

type r42SelectedDiagnostics struct {
	R41SelectedNegativeIPOCount  int     `json:"r41_selected_negative_ipo_count"`
	R42SelectedNegativeIPOCount  int     `json:"r42_selected_negative_ipo_count"`
	RemovedFalsePositivesCount   int     `json:"r42_removed_false_positives_count"`
	SacrificedWinnersCount       int     `json:"r42_sacrificed_winners_count"`
	SelectedRiskVetoTriggerCount int     `json:"selected_risk_veto_trigger_count"`
	ActiveRowsAfterBudget        int     `json:"active_rows_after_budget"`
	TopKOverlapWithR41           float64 `json:"top_k_overlap_with_r41"`
	TopKOverlapWithActual        float64 `json:"top_k_overlap_with_actual"`
}

type r40BoundaryDiagnostics struct {
	BatchCount           int                                   `json:"batch_count"`
	TopKFraction         float64                               `json:"top_k_fraction"`
	ModelSummaries       map[string]r40BoundaryModelSummary    `json:"model_summaries"`
	FeatureDistributions map[string]map[string]r40FeatureStats `json:"feature_distributions"`
	SampleRows           []r40BoundaryRow                      `json:"sample_rows,omitempty"`
	Conclusion           string                                `json:"conclusion"`
}

type r40BoundaryModelSummary struct {
	ModelKey           string   `json:"model_key"`
	SelectedTopK       int      `json:"selected_top_k"`
	ActualTopK         int      `json:"actual_top_k"`
	MissedWinners      int      `json:"missed_winners"`
	FalsePositives     int      `json:"false_positives"`
	BoundaryCandidates int      `json:"boundary_candidates"`
	HitRate            float64  `json:"hit_rate"`
	MissedCodes        []string `json:"missed_codes,omitempty"`
	FalsePositiveCodes []string `json:"false_positive_codes,omitempty"`
}

type r40BoundaryRow struct {
	ModelKey        string  `json:"model_key"`
	DecisionMS      int64   `json:"decision_ms"`
	StockCode       string  `json:"stock_code"`
	Role            string  `json:"role"`
	PredictedRank   int     `json:"predicted_rank"`
	ActualRank      int     `json:"actual_rank"`
	PredictedEVHKD  float64 `json:"predicted_ev_hkd"`
	ActualEVHKD     float64 `json:"actual_ev_hkd"`
	PublicMultiple  float64 `json:"public_subscription_multiple"`
	MarginMultiple  float64 `json:"margin_subscription_multiple"`
	OfferSizeHKD    float64 `json:"offer_size_hkd"`
	MarketCapHKD    float64 `json:"market_cap_hkd"`
	SponsorScore    float64 `json:"sponsor_score"`
	BatchRankPct    float64 `json:"same_batch_public_subscription_rank_pct"`
	OfferShare      float64 `json:"same_batch_offer_size_share"`
	RecentAvgReturn float64 `json:"recent_ipo_avg_return"`
	RecentBreakRate float64 `json:"recent_ipo_break_rate"`
}

type r40FeatureStats struct {
	Count int     `json:"count"`
	Mean  float64 `json:"mean"`
	P25   float64 `json:"p25"`
	P50   float64 `json:"p50"`
	P75   float64 `json:"p75"`
}

type r40FeatureVector struct {
	PublicMultiple  float64
	MarginMultiple  float64
	OfferSizeHKD    float64
	MarketCapHKD    float64
	SponsorScore    float64
	BatchRankPct    float64
	OfferShare      float64
	RecentAvgReturn float64
	RecentBreakRate float64
	RecentMomentum  float64
}

type r40FeatureAccumulator struct {
	values map[string]map[string][]float64
}

func runR40(inputPath, allocationPath, mode string) (r40Report, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return r40Report{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return r40Report{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return r40Report{}, err
	}
	defer sqlDB.Close()

	genes := map[string]*store.GeneRecord{}
	for key, id := range map[string]uint{modelR39: 39, modelR31: 31, modelR29: 29} {
		gene, err := loadOptionalReturnGene(db, id)
		if err != nil {
			return r40Report{}, fmt.Errorf("load %s: %w", key, err)
		}
		genes[key] = gene
	}
	if genes[modelR39] == nil {
		return r40Report{}, errors.New("R39 gene not found")
	}
	params := map[string]hkipo.Params{}
	for key, gene := range genes {
		if gene == nil {
			continue
		}
		decoded, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return r40Report{}, fmt.Errorf("decode %s param_pack: %w", key, err)
		}
		params[key] = decoded
	}

	metrics, boundary, activeCounts, alphaBreakdowns, _ := evaluateR40(events, allocationSamples, mode, params)
	r40Metrics := metrics[modelR40]
	report := r40Report{
		GeneratedAt:          time.Now().UTC(),
		Mode:                 mode,
		ModelKey:             modelR40,
		LeakageGuardPass:     mode == "walk_forward",
		LiveFeatureAllowlist: r40LiveFeatureAllowlist(),
		GeneSummaries: map[string]*r40GeneSummary{
			modelR39: r40GeneSummaryPtr(genes[modelR39]),
			modelR31: r40GeneSummaryPtr(genes[modelR31]),
			modelR29: r40GeneSummaryPtr(genes[modelR29]),
		},
		BaselineMetrics: map[string]returnModelMetrics{
			modelR39:           metrics[modelR39],
			modelR31:           metrics[modelR31],
			modelR29:           metrics[modelR29],
			modelMarketPriorV2: metrics[modelMarketPriorV2],
		},
		R40Metrics:              r40Metrics,
		TopKBoundaryDiagnostics: boundary,
		R40AlphaActiveCount:     activeCounts[modelR40],
		R40AlphaActiveBreakdown: alphaBreakdowns[modelR40],
		BeatsR39:                beatsBaseline(r40Metrics, metrics[modelR39]),
		BeatsR31:                beatsBaseline(r40Metrics, metrics[modelR31]),
		BeatsR29:                beatsBaseline(r40Metrics, metrics[modelR29]),
		BeatsMarketRegimePrior:  beatsBaseline(r40Metrics, metrics[modelMarketPriorV2]),
	}
	report.PromotionCandidate, report.PromotionReason = r40PromotionGuard(report)
	report.NextAlphaDirection = r40NextAlphaDirection(report)
	return report, nil
}

func runR41(inputPath, allocationPath, mode string) (r41Report, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return r41Report{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return r41Report{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return r41Report{}, err
	}
	defer sqlDB.Close()
	genes := map[string]*store.GeneRecord{}
	for key, id := range map[string]uint{modelR39: 39, modelR31: 31, modelR29: 29} {
		gene, err := loadOptionalReturnGene(db, id)
		if err != nil {
			return r41Report{}, fmt.Errorf("load %s: %w", key, err)
		}
		genes[key] = gene
	}
	if genes[modelR39] == nil {
		return r41Report{}, errors.New("R39 gene not found")
	}
	params := map[string]hkipo.Params{}
	for key, gene := range genes {
		if gene == nil {
			continue
		}
		decoded, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return r41Report{}, fmt.Errorf("decode %s param_pack: %w", key, err)
		}
		params[key] = decoded
	}
	metrics, boundary, activeCounts, alphaBreakdowns, _ := evaluateR40(events, allocationSamples, mode, params)
	report := r41Report{
		GeneratedAt:          time.Now().UTC(),
		Mode:                 mode,
		ModelKey:             modelR41,
		LeakageGuardPass:     mode == "walk_forward",
		LiveFeatureAllowlist: r40LiveFeatureAllowlist(),
		BaselineMetrics: map[string]returnModelMetrics{
			modelR39:           metrics[modelR39],
			modelR31:           metrics[modelR31],
			modelR29:           metrics[modelR29],
			modelMarketPriorV2: metrics[modelMarketPriorV2],
		},
		R40Metrics:              metrics[modelR40],
		R41Metrics:              metrics[modelR41],
		TopKBoundaryDiagnostics: boundary,
		R41AlphaActiveCount:     activeCounts[modelR41],
		R41AlphaActiveBreakdown: alphaBreakdowns[modelR41],
		BeatsR39:                beatsBaseline(metrics[modelR41], metrics[modelR39]),
		BeatsMarketRegimePrior:  beatsBaseline(metrics[modelR41], metrics[modelMarketPriorV2]),
		PreservesR40EVRank:      metrics[modelR41].EVRankCorrelation >= 0.45,
		PreservesR40TopK:        metrics[modelR41].TopKEVHitRate+1e-9 >= metrics[modelR40].TopKEVHitRate,
		PreservesR40LossAvoid:   metrics[modelR41].LossIPOAvoidanceRate >= 0.50,
		RepairsDirection:        metrics[modelR41].DirectionAccuracy+1e-9 >= metrics[modelR39].DirectionAccuracy-0.01,
		RepairsNetError:         metrics[modelR41].ExpectedNetProfitErrorHKD <= 400,
	}
	report.PromotionCandidate, report.PromotionReason = r41PromotionGuard(report)
	return report, nil
}

func runR42(inputPath, allocationPath, mode string) (r42Report, error) {
	events, err := loadEvents(inputPath)
	if err != nil {
		return r42Report{}, err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return r42Report{}, err
	}
	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return r42Report{}, err
	}
	defer sqlDB.Close()
	genes := map[string]*store.GeneRecord{}
	for key, id := range map[string]uint{modelR39: 39, modelR31: 31, modelR29: 29} {
		gene, err := loadOptionalReturnGene(db, id)
		if err != nil {
			return r42Report{}, fmt.Errorf("load %s: %w", key, err)
		}
		genes[key] = gene
	}
	if genes[modelR39] == nil {
		return r42Report{}, errors.New("R39 gene not found")
	}
	params := map[string]hkipo.Params{}
	for key, gene := range genes {
		if gene == nil {
			continue
		}
		decoded, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			return r42Report{}, fmt.Errorf("decode %s param_pack: %w", key, err)
		}
		params[key] = decoded
	}
	metrics, _, activeCounts, alphaBreakdowns, selectedDiagnostics := evaluateR40(events, allocationSamples, mode, params)
	report := r42Report{
		GeneratedAt:          time.Now().UTC(),
		Mode:                 mode,
		ModelKey:             modelR42,
		LeakageGuardPass:     mode == "walk_forward",
		LiveFeatureAllowlist: r40LiveFeatureAllowlist(),
		BaselineMetrics: map[string]returnModelMetrics{
			modelR39:           metrics[modelR39],
			modelR31:           metrics[modelR31],
			modelR29:           metrics[modelR29],
			modelMarketPriorV2: metrics[modelMarketPriorV2],
		},
		R40Metrics:              metrics[modelR40],
		R41Metrics:              metrics[modelR41],
		R42Metrics:              metrics[modelR42],
		R42AlphaActiveCount:     activeCounts[modelR42],
		R42AlphaActiveBreakdown: alphaBreakdowns[modelR42],
		SelectedDiagnostics:     selectedDiagnostics,
		RepairsLossAvoidance:    metrics[modelR42].LossIPOAvoidanceRate >= 0.50,
		RepairsActiveRows:       activeCounts[modelR42] <= 70,
		PreservesR41TopK:        metrics[modelR42].TopKEVHitRate+1e-9 >= metrics[modelR41].TopKEVHitRate,
		PreservesR41EVRank:      metrics[modelR42].EVRankCorrelation >= 0.45,
		PreservesR41NetErr:      metrics[modelR42].ExpectedNetProfitErrorHKD <= 380,
		PreservesR41DirAcc:      metrics[modelR42].DirectionAccuracy+1e-9 >= metrics[modelR39].DirectionAccuracy-0.01,
		BeatsR39:                beatsBaseline(metrics[modelR42], metrics[modelR39]),
		BeatsMarketRegimePrior:  beatsBaseline(metrics[modelR42], metrics[modelMarketPriorV2]),
	}
	report.PromotionCandidate, report.PromotionReason = r42PromotionGuard(report)
	return report, nil
}

func evaluateR40(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, mode string, params map[string]hkipo.Params) (map[string]returnModelMetrics, r40BoundaryDiagnostics, map[string]int, map[string]map[string]int, r42SelectedDiagnostics) {
	modelKeys := []string{modelR39, modelR31, modelR29, modelMarketPriorV2, modelR40, modelR41, modelR42}
	aggregates := map[string]*modelAggregate{}
	for _, key := range modelKeys {
		aggregates[key] = &modelAggregate{FallbackReasons: map[string]int{}, LevelCounts: map[string]int{}}
	}
	featureByRow := map[string]r40FeatureVector{}
	alphaBreakdowns := map[string]map[string]int{modelR40: {}, modelR41: {}, modelR42: {}}
	activeCounts := map[string]int{}
	allocationProvider := hkipo.StaticAllocationCalibrationProvider{Samples: allocationSamples}

	for _, batch := range groupBatches(events) {
		trainEvents := trainingEventsForBatch(events, batch, mode)
		trainSamples := hkipo.EnrichCalibrationSamplesByDecision(toCalibrationSamples(trainEvents))
		rawBatchCandidates := make([]hkipo.CandidateSnapshot, len(batch.Events))
		for i, event := range batch.Events {
			candidate := event.Candidate
			candidate.AllocationCalibrationListingDate = msToTime(eventAsOfMS(event))
			candidate.AllocationCalibrationSamples = allocationProvider.SamplesBefore(candidate.AllocationCalibrationListingDate)
			rawBatchCandidates[i] = candidate
		}
		enriched := hkipo.EnrichCandidatesWithSponsorHistory(rawBatchCandidates, trainSamples)
		enriched = hkipo.EnrichBatchCandidateFeatures(enriched)
		for i := range enriched {
			enriched[i].AllocationCalibrationListingDate = rawBatchCandidates[i].AllocationCalibrationListingDate
			enriched[i].AllocationCalibrationSamples = allocationProvider.SamplesBefore(enriched[i].AllocationCalibrationListingDate)
		}

		batchRows := map[string]modelBatch{}
		for _, key := range modelKeys {
			batchRows[key] = makeModelBatch(batch.DecisionMS)
		}

		predictionsByCandidate := make([]map[string]modelPrediction, len(batch.Events))
		r39EVs := make([]float64, len(batch.Events))
		r41EVs := make([]float64, len(batch.Events))
		for i := range batch.Events {
			candidate := enriched[i]
			exposure := allocationExposureHKD(candidate)
			rulePrediction := hkipo.PredictReturnFromCandidateFeatures(candidate, hkipo.DefaultParams())
			marketPrediction := predictMarketBucketBaseline(candidate, trainSamples)
			priorPrediction := predictMarketRegimePriorV2(candidate, rulePrediction.ExpectedReturnPct, trainSamples, marketPrediction)
			predictions := map[string]modelPrediction{
				modelMarketPriorV2: priorPrediction,
			}
			for _, key := range []string{modelR39, modelR31, modelR29} {
				modelParams, ok := params[key]
				if !ok {
					continue
				}
				prediction := hkipo.PredictReturnFromCandidateFeatures(candidate, modelParams)
				predictions[key] = modelPrediction{
					Model:           key,
					Source:          prediction.Source,
					PredictedReturn: prediction.ExpectedReturnPct,
					LossProbability: prediction.LossProbability,
				}
			}
			if r39Prediction, ok := predictions[modelR39]; ok {
				r39EVs[i] = exposure * r39Prediction.PredictedReturn
			}
			predictionsByCandidate[i] = predictions
		}
		r39Ranks := rankIndexesDesc(r39EVs)
		k := int(math.Ceil(float64(len(batch.Events)) * 0.30))
		if k < 1 {
			k = 1
		}

		for i := range batch.Events {
			candidate := enriched[i]
			exposure := allocationExposureHKD(candidate)
			predictions := predictionsByCandidate[i]
			baseReturn := r40BaseReturn(predictions)
			r40Prediction := predictR40(candidate, baseReturn, exposure, trainSamples, enriched)
			predictions[modelR40] = r40Prediction
			r41Prediction := predictR41(candidate, baseReturn, exposure, r40Prediction, trainSamples, enriched, r39Ranks[i], k)
			predictions[modelR41] = r41Prediction
			r41EVs[i] = r41Prediction.PredictedEVHKD
			if math.Abs(r40Prediction.AlphaAdjustment) > 0.005 {
				activeCounts[modelR40]++
			}
			if math.Abs(r41Prediction.AlphaAdjustment) > 0.005 {
				activeCounts[modelR41]++
			}
			for _, component := range strings.Split(r40Prediction.BucketLevel, "+") {
				component = strings.TrimSpace(component)
				if component != "" && component != "base_only" {
					alphaBreakdowns[modelR40][component]++
				}
			}
			for _, component := range strings.Split(r41Prediction.BucketLevel, "+") {
				component = strings.TrimSpace(component)
				if component != "" && component != "base_only" {
					alphaBreakdowns[modelR41][component]++
				}
			}

			featureByRow[rowKey(batch.DecisionMS, candidate.StockCode)] = r40Features(candidate)
		}

		r41Ranks := rankIndexesDesc(r41EVs)
		for i, event := range batch.Events {
			candidate := enriched[i]
			actualReturn := event.ActualExitReturnPct
			exposure := allocationExposureHKD(candidate)
			fixedFee := hkipo.FixedApplicationFeeHKD(hkipo.DefaultParams())
			tradingFee := exposure * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))
			predictions := predictionsByCandidate[i]
			baseReturn := r40BaseReturn(predictions)
			r42Prediction := predictR42(candidate, baseReturn, exposure, predictions[modelR39], predictions[modelR41], enriched, r39Ranks[i], r41Ranks[i], k)
			predictions[modelR42] = r42Prediction
			if math.Abs(r42Prediction.AlphaAdjustment) > 0.005 {
				activeCounts[modelR42]++
			}
			for _, component := range strings.Split(r42Prediction.BucketLevel, "+") {
				component = strings.TrimSpace(component)
				if component != "" && component != "base_only" {
					alphaBreakdowns[modelR42][component]++
				}
			}
			for _, key := range modelKeys {
				prediction, ok := predictions[key]
				if !ok {
					continue
				}
				row := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, prediction.PredictedReturn, actualReturn, exposure, fixedFee, tradingFee)
				if prediction.PredictedEVHKD != 0 {
					row = makeModelRowWithPredictedEV(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, prediction.PredictedReturn, actualReturn, prediction.PredictedEVHKD, exposure*actualReturn, fixedFee, tradingFee)
				}
				updateAggregateMeta(aggregates[key], prediction)
				aggregates[key].Rows = append(aggregates[key].Rows, row)
				currentBatch := batchRows[key]
				currentBatch.StockCodes = append(currentBatch.StockCodes, candidate.StockCode)
				currentBatch.PredictedEVs = append(currentBatch.PredictedEVs, row.PredictedEVHKD)
				currentBatch.ActualEVs = append(currentBatch.ActualEVs, row.ActualEVHKD)
				batchRows[key] = currentBatch
			}
		}
		for _, key := range modelKeys {
			if len(batchRows[key].StockCodes) > 0 {
				aggregates[key].Batches = append(aggregates[key].Batches, batchRows[key])
			}
		}
	}

	metrics := map[string]returnModelMetrics{}
	for _, key := range modelKeys {
		metrics[key] = computeMetrics(aggregates[key])
	}
	boundary := buildR40BoundaryDiagnostics(aggregates, featureByRow, []string{modelR39, modelR31, modelR29})
	selectedDiagnostics := buildR42SelectedDiagnostics(aggregates[modelR41], aggregates[modelR42], activeCounts[modelR42], alphaBreakdowns[modelR42]["selected_risk_veto"])
	return metrics, boundary, activeCounts, alphaBreakdowns, selectedDiagnostics
}

func r40BaseReturn(predictions map[string]modelPrediction) float64 {
	for _, key := range []string{modelR39, modelR31, modelR29, modelMarketPriorV2} {
		if prediction, ok := predictions[key]; ok {
			return prediction.PredictedReturn
		}
	}
	return 0
}

func predictR40(candidate hkipo.CandidateSnapshot, baseReturn, exposure float64, samples []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot) modelPrediction {
	components := make([]string, 0, 6)
	demandAlpha := r40DemandConvictionAlpha(candidate, samples)
	batchAlpha := r40SameBatchCapitalAlpha(candidate, batchCandidates)
	boundaryAlpha := r40TopKBoundaryCorrection(candidate, batchCandidates)
	tailBonus := r40TailProbabilityBonus(candidate)
	breakPenalty := r40BreakProbabilityPenalty(candidate)
	positive := math.Max(0, demandAlpha) + math.Max(0, batchAlpha) + math.Max(0, boundaryAlpha) + tailBonus
	negative := math.Min(0, demandAlpha) + math.Min(0, batchAlpha) + math.Min(0, boundaryAlpha) - breakPenalty
	switch marketState(candidate) {
	case "hot":
		positive *= 1.12
		negative *= 0.85
	case "cold":
		positive *= 0.35
		negative *= 1.25
	}
	adjustment := positive + negative
	if adjustment > 0.35 {
		adjustment = 0.35
	}
	if adjustment < -0.30 {
		adjustment = -0.30
	}
	if math.Abs(demandAlpha) > 0.005 {
		components = append(components, "demand_conviction_alpha")
	}
	if math.Abs(batchAlpha) > 0.005 {
		components = append(components, "same_batch_capital_competition_alpha")
	}
	if math.Abs(boundaryAlpha) > 0.005 {
		components = append(components, "topk_boundary_correction")
	}
	if tailBonus > 0.005 {
		components = append(components, "tail_probability_bonus")
	}
	if breakPenalty > 0.005 {
		components = append(components, "break_probability_penalty")
	}
	if len(components) == 0 {
		components = append(components, "base_only")
	}
	predictedReturn := clipReturn(baseReturn + adjustment)
	scoreReturn := clipReturn(predictedReturn + boundaryAlpha*0.65 + batchAlpha*0.35)
	return modelPrediction{
		Model:           modelR40,
		Source:          modelR40,
		PredictedReturn: predictedReturn,
		PredictedEVHKD:  exposure * scoreReturn,
		AlphaAdjustment: adjustment,
		BreakRiskScore:  breakPenalty,
		TailUpsideScore: tailBonus,
		RankConfidence:  math.Abs(boundaryAlpha) + math.Abs(batchAlpha),
		BucketLevel:     strings.Join(components, "+"),
	}
}

func predictR41(candidate hkipo.CandidateSnapshot, baseReturn, exposure float64, r40Prediction modelPrediction, samples []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot, baseRank, topK int) modelPrediction {
	demandAlpha := r40DemandConvictionAlpha(candidate, samples)
	batchAlpha := r40SameBatchCapitalAlpha(candidate, batchCandidates)
	boundaryAlpha := r40TopKBoundaryCorrection(candidate, batchCandidates)
	tailBonus := r40TailProbabilityBonus(candidate)
	breakPenalty := r40BreakProbabilityPenalty(candidate)
	components := make([]string, 0, 4)
	boundaryWindow := baseRank >= maxInt(1, topK-1) && baseRank <= topK+3
	boundaryGate := boundaryWindow && math.Abs(boundaryAlpha) >= 0.030
	breakGate := breakPenalty >= 0.09 && baseReturn >= 0.10 && (baseRank <= topK+4 || candidate.SameBatchOfferSizeShare >= 0.45)
	tailGate := tailBonus >= 0.10 && baseRank >= topK+1 && baseRank <= topK+3
	mismatchGate := math.Abs(batchAlpha) >= 0.070 && boundaryWindow
	if !boundaryGate && !breakGate && !tailGate && !mismatchGate {
		return modelPrediction{
			Model:           modelR41,
			Source:          "r39_base_fallback",
			PredictedReturn: clipReturn(baseReturn),
			PredictedEVHKD:  exposure * baseReturn,
			Fallback:        "sparse_gate_no_trigger",
			BucketLevel:     "base_only",
		}
	}
	returnCorrection := r40Prediction.PredictedReturn - baseReturn
	scoreCorrection := returnCorrection
	shrink := 0.0
	if boundaryGate {
		shrink = math.Max(shrink, 0.42)
		components = append(components, "topk_boundary_correction")
	}
	if breakGate {
		shrink = math.Max(shrink, 0.58)
		components = append(components, "break_probability_penalty")
	}
	if tailGate {
		shrink = math.Max(shrink, 0.62)
		components = append(components, "tail_probability_bonus")
	}
	if mismatchGate {
		shrink = math.Max(shrink, 0.48)
		components = append(components, "same_batch_capital_competition_alpha")
	}
	if math.Abs(demandAlpha) >= 0.08 && (boundaryGate || tailGate || breakGate) {
		shrink = math.Max(shrink, 0.38)
		components = append(components, "demand_conviction_alpha")
	}
	returnCorrection = clipRange(returnCorrection*shrink*0.55, -0.08, 0.10)
	scoreCorrection = clipRange((scoreCorrection+boundaryAlpha*0.75+batchAlpha*0.45+tailBonus*0.45-breakPenalty*0.65)*shrink, -0.26, 0.24)
	if breakGate {
		scoreCorrection = math.Min(scoreCorrection, -0.12)
	}
	if tailGate {
		scoreCorrection = math.Max(scoreCorrection, 0.12)
	}
	if baseReturn >= 0 && baseReturn+returnCorrection < 0 && breakPenalty < 0.16 {
		returnCorrection = -math.Max(0, baseReturn-0.015)
	}
	if baseReturn < 0 && baseReturn+returnCorrection >= 0 && tailBonus < 0.12 {
		returnCorrection = math.Min(-baseReturn-0.015, returnCorrection)
	}
	predictedReturn := clipReturn(baseReturn + returnCorrection)
	predictedEVReturn := clipReturn(baseReturn + scoreCorrection)
	if len(components) == 0 || math.Abs(scoreCorrection) <= 0.005 {
		components = []string{"base_only"}
	}
	return modelPrediction{
		Model:           modelR41,
		Source:          modelR41,
		PredictedReturn: predictedReturn,
		PredictedEVHKD:  exposure * predictedEVReturn,
		AlphaAdjustment: scoreCorrection,
		BreakRiskScore:  breakPenalty,
		TailUpsideScore: tailBonus,
		RankConfidence:  math.Abs(boundaryAlpha) + math.Abs(batchAlpha),
		BucketLevel:     strings.Join(components, "+"),
	}
}

func predictR42(candidate hkipo.CandidateSnapshot, baseReturn, exposure float64, r39Prediction, r41Prediction modelPrediction, batchCandidates []hkipo.CandidateSnapshot, r39Rank, r41Rank, topK int) modelPrediction {
	batchAlpha := r40SameBatchCapitalAlpha(candidate, batchCandidates)
	boundaryAlpha := r40TopKBoundaryCorrection(candidate, batchCandidates)
	breakPenalty := r40BreakProbabilityPenalty(candidate)
	tailBonus := r40TailProbabilityBonus(candidate)
	components := make([]string, 0, 4)
	r41ScoreReturn := safeRatio(r41Prediction.PredictedEVHKD, exposure)
	if exposure <= 0 {
		r41ScoreReturn = r41Prediction.PredictedReturn
	}
	selectedOrBoundary := r41Rank <= topK+2
	topKBoundary := r41Rank >= maxInt(1, topK-1) && r41Rank <= topK+3 && math.Abs(boundaryAlpha) >= 0.030
	highConfidenceSameBatch := math.Abs(batchAlpha) >= 0.085 && selectedOrBoundary
	r39HighEstimate := r39Prediction.PredictedReturn >= 0.10 && (r41Rank <= topK+3 || r39Rank <= topK+3)
	riskScore := r42SelectedRiskScore(candidate, batchAlpha, breakPenalty, tailBonus)
	selectedRiskVeto := false
	switch {
	case r41Rank <= topK:
		selectedRiskVeto = riskScore >= 0.92 && breakPenalty >= 0.13 && tailBonus < 0.08
	case r41Rank <= topK+2:
		selectedRiskVeto = riskScore >= 0.50 && (r39HighEstimate || breakPenalty >= 0.09 || highConfidenceSameBatch)
	case r41Rank <= topK+5:
		selectedRiskVeto = riskScore >= 0.62 && r39HighEstimate && breakPenalty >= 0.09
	}
	if !topKBoundary && !selectedRiskVeto && !highConfidenceSameBatch {
		return modelPrediction{
			Model:           modelR42,
			Source:          "r41_inherited_no_budget_alpha",
			PredictedReturn: r41Prediction.PredictedReturn,
			PredictedEVHKD:  r41Prediction.PredictedEVHKD,
			Fallback:        "r42_budget_zeroed",
			BucketLevel:     "base_only",
		}
	}
	scoreReturn := r41ScoreReturn
	if topKBoundary {
		components = append(components, "topk_boundary_correction")
	}
	if highConfidenceSameBatch {
		components = append(components, "same_batch_capital_competition_alpha")
	}
	if selectedRiskVeto {
		components = append(components, "selected_risk_veto")
		components = append(components, "break_probability_penalty")
		if r41Rank <= topK {
			scoreReturn = math.Min(scoreReturn, -0.000001)
		} else if scoreReturn > 0 {
			scoreReturn = math.Min(scoreReturn, -0.000001)
		}
	}
	if !selectedRiskVeto {
		return modelPrediction{
			Model:           modelR42,
			Source:          modelR42,
			PredictedReturn: r41Prediction.PredictedReturn,
			PredictedEVHKD:  r41Prediction.PredictedEVHKD,
			Fallback:        "r42_inherited_r41_component",
			BucketLevel:     strings.Join(components, "+"),
		}
	}
	scoreReturn = clipReturn(scoreReturn)
	if len(components) == 0 || math.Abs(scoreReturn-baseReturn) <= 0.005 {
		components = []string{"base_only"}
	}
	return modelPrediction{
		Model:           modelR42,
		Source:          modelR42,
		PredictedReturn: r41Prediction.PredictedReturn,
		PredictedEVHKD:  exposure * scoreReturn,
		AlphaAdjustment: scoreReturn - baseReturn,
		BreakRiskScore:  breakPenalty,
		TailUpsideScore: tailBonus,
		RankConfidence:  math.Abs(boundaryAlpha) + math.Abs(batchAlpha) + riskScore,
		BucketLevel:     strings.Join(components, "+"),
	}
}

func r42SelectedRiskScore(candidate hkipo.CandidateSnapshot, batchAlpha, breakPenalty, tailBonus float64) float64 {
	publicLog := safeLog1p(candidate.PublicSubscriptionMultiple)
	marginLog := safeLog1p(candidate.MarginSubscriptionMultiple)
	divergence := math.Abs(publicLog - marginLog)
	risk := breakPenalty * 2.2
	if divergence >= 2.0 {
		risk += 0.18
	}
	if candidate.PublicSubscriptionMultiple >= 800 && candidate.MarginSubscriptionMultiple < 80 {
		risk += 0.18
	}
	if offerSizeBucket(candidate.OfferSizeHKD) == "large" {
		risk += 0.16
	}
	if candidate.SameBatchOfferSizeShare >= 0.45 && candidate.SameBatchPublicSubscriptionRankPct < 0.65 {
		risk += 0.16
	}
	if batchAlpha < -0.05 {
		risk += 0.14
	}
	if candidate.SponsorScore > 0 && candidate.SponsorScore < 0.40 {
		risk += 0.10
	}
	if marketState(candidate) == "hot" && candidate.RecentIPOMomentum < 0 {
		risk += 0.08
	}
	if tailBonus >= 0.10 {
		risk -= 0.18
	}
	return clipRange(risk, 0, 1)
}

func r40DemandConvictionAlpha(candidate hkipo.CandidateSnapshot, samples []hkipo.CalibrationSample) float64 {
	thresholds := rollingDemandBucketThresholds(samples)
	publicBucket := rollingDemandBucket(candidate.PublicSubscriptionMultiple, thresholds)
	marginBucket := rollingDemandBucket(candidate.MarginSubscriptionMultiple, thresholds)
	publicLog := safeLog1p(candidate.PublicSubscriptionMultiple)
	marginLog := safeLog1p(candidate.MarginSubscriptionMultiple)
	divergence := publicLog - marginLog
	alpha := 0.0
	if (publicBucket == "high" || publicBucket == "extreme") && (marginBucket == "high" || marginBucket == "extreme") {
		alpha += 0.055
	}
	if publicBucket == "extreme" && marginBucket == "extreme" {
		alpha += 0.045
	}
	if publicBucket == "extreme" && (marginBucket == "low" || marginBucket == "mid") {
		alpha -= 0.070
	}
	if marginBucket == "extreme" && (publicBucket == "low" || publicBucket == "mid") {
		alpha -= 0.035
	}
	if divergence > 2.2 {
		alpha -= 0.030
	}
	if divergence < -2.0 {
		alpha -= 0.020
	}
	return alpha
}

func r40SameBatchCapitalAlpha(candidate hkipo.CandidateSnapshot, batchCandidates []hkipo.CandidateSnapshot) float64 {
	if len(batchCandidates) < 2 {
		return 0
	}
	rankPct := candidate.SameBatchPublicSubscriptionRankPct
	if rankPct == 0 {
		rankPct = percentileRank(candidate.PublicSubscriptionMultiple, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.PublicSubscriptionMultiple })
	}
	demandShare := safeRatio(candidate.SameBatchPublicDemandHKD, candidate.SameBatchTotalPublicDemandHKD)
	alpha := (rankPct - 0.50) * 0.09
	if demandShare > 0 && candidate.SameBatchOfferSizeShare > 0 {
		alpha += clipRange((demandShare-candidate.SameBatchOfferSizeShare)*0.18, -0.06, 0.08)
	}
	if candidate.SameBatchOfferSizeShare >= 0.55 && rankPct < 0.65 {
		alpha -= 0.055
	}
	if candidate.SameBatchIPOCount >= 4 && rankPct < 0.35 {
		alpha -= 0.035
	}
	return alpha
}

func r40TopKBoundaryCorrection(candidate hkipo.CandidateSnapshot, batchCandidates []hkipo.CandidateSnapshot) float64 {
	if len(batchCandidates) < 3 {
		return 0
	}
	publicRank := percentileRank(candidate.PublicSubscriptionMultiple, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.PublicSubscriptionMultiple })
	marginRank := percentileRank(candidate.MarginSubscriptionMultiple, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.MarginSubscriptionMultiple })
	sizeRank := percentileRank(-safeLog1p(candidate.OfferSizeHKD), batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return -safeLog1p(c.OfferSizeHKD) })
	sponsorRank := percentileRank(candidate.SponsorScore, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.SponsorScore })
	score := 0.48*publicRank + 0.22*marginRank + 0.20*sizeRank + 0.10*sponsorRank
	if score >= 0.72 {
		return 0.070
	}
	if score >= 0.62 {
		return 0.035
	}
	if score <= 0.30 {
		return -0.060
	}
	if score <= 0.40 {
		return -0.030
	}
	return 0
}

func r40TailProbabilityBonus(candidate hkipo.CandidateSnapshot) float64 {
	if marketState(candidate) != "hot" && candidate.RecentIPOAvgReturn < 0.20 {
		return 0
	}
	alpha := 0.0
	if candidate.PublicSubscriptionMultiple >= 800 && candidate.MarginSubscriptionMultiple >= 100 {
		alpha += 0.055
	}
	if candidate.PublicSubscriptionMultiple >= 2500 && candidate.SameBatchPublicSubscriptionRankPct >= 0.70 {
		alpha += 0.060
	}
	if offerSizeBucket(candidate.OfferSizeHKD) == "small" {
		alpha += 0.025
	}
	if candidate.SponsorScore >= 0.65 {
		alpha += 0.025
	}
	return math.Min(0.14, alpha)
}

func r40BreakProbabilityPenalty(candidate hkipo.CandidateSnapshot) float64 {
	penalty := 0.0
	if marketState(candidate) == "cold" {
		penalty += 0.060
	}
	if candidate.RecentIPOBreakRate >= 0.45 {
		penalty += 0.070
	}
	if offerSizeBucket(candidate.OfferSizeHKD) == "large" {
		penalty += 0.040
	}
	if candidate.IsSpecialist18C {
		penalty += 0.035
	}
	if candidate.SponsorScore > 0 && candidate.SponsorScore < 0.35 {
		penalty += 0.035
	}
	publicLog := safeLog1p(candidate.PublicSubscriptionMultiple)
	marginLog := safeLog1p(candidate.MarginSubscriptionMultiple)
	if publicLog-marginLog > 2.4 || marginLog-publicLog > 2.2 {
		penalty += 0.045
	}
	return math.Min(0.20, penalty)
}

func openR40DB(configPath string) (*gorm.DB, *sql.DB, error) {
	raw, err := os.ReadFile(configPath)
	if err != nil {
		return nil, nil, fmt.Errorf("read config: %w", err)
	}
	cfg := r40AppConfig{}
	if err := yaml.Unmarshal([]byte(os.ExpandEnv(string(raw))), &cfg); err != nil {
		return nil, nil, fmt.Errorf("unmarshal config: %w", err)
	}
	if strings.TrimSpace(cfg.Database.DSN) == "" {
		cfg.Database.DSN = os.Getenv("DATABASE_DSN")
	}
	return openGormDB(cfg.Database.effectiveDSN())
}

func openGormDB(dsn string) (*gorm.DB, *sql.DB, error) {
	dialector, label := dialectorForDSN(dsn)
	gormDB, err := gorm.Open(dialector, &gorm.Config{})
	if err != nil {
		return nil, nil, fmt.Errorf("open %s: %w", label, err)
	}
	sqlDB, err := gormDB.DB()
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
	return gormDB, sqlDB, nil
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

func loadOptionalReturnGene(db *gorm.DB, id uint) (*store.GeneRecord, error) {
	var gene store.GeneRecord
	err := db.Where("id = ? AND strategy_id = ? AND model_type = ?", id, targetStrategyID, modelTypeReturn).First(&gene).Error
	if err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return nil, nil
		}
		return nil, err
	}
	return &gene, nil
}

func r40GeneSummaryPtr(gene *store.GeneRecord) *r40GeneSummary {
	if gene == nil {
		return nil
	}
	params, _ := hkipo.DecodeParams(gene.ParamPack)
	return &r40GeneSummary{
		ID:                 gene.ID,
		DisplayID:          fmt.Sprintf("R%d", gene.ID),
		Role:               gene.Role,
		SourceModels:       gene.SourceModels,
		ScoreTotal:         gene.ScoreTotal,
		CreatedAt:          gene.CreatedAt,
		ActivatedAt:        gene.ActivatedAt,
		ParamModelKind:     params.Config.ModelKind,
		ReturnModelVersion: params.Config.ReturnModelVersion,
		WindowReport:       decodeR40CalibrationReport(gene.WindowScores),
	}
}

func decodeR40CalibrationReport(raw []byte) *hkipo.CalibrationReport {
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

func buildR40BoundaryDiagnostics(aggregates map[string]*modelAggregate, features map[string]r40FeatureVector, modelKeys []string) r40BoundaryDiagnostics {
	acc := r40FeatureAccumulator{values: map[string]map[string][]float64{}}
	diagnostics := r40BoundaryDiagnostics{
		TopKFraction:         0.30,
		ModelSummaries:       map[string]r40BoundaryModelSummary{},
		FeatureDistributions: map[string]map[string]r40FeatureStats{},
		SampleRows:           make([]r40BoundaryRow, 0, 80),
	}
	for _, key := range modelKeys {
		agg := aggregates[key]
		if agg == nil || len(agg.Batches) == 0 {
			continue
		}
		summary := r40BoundaryModelSummary{ModelKey: key}
		for _, batch := range agg.Batches {
			n := len(batch.StockCodes)
			if n < 2 {
				continue
			}
			if key == modelKeys[0] {
				diagnostics.BatchCount++
			}
			k := int(math.Ceil(float64(n) * 0.30))
			if k < 1 {
				k = 1
			}
			predTop := topKIndexes(batch.PredictedEVs, k)
			actTop := topKIndexes(batch.ActualEVs, k)
			predRanks := rankIndexesDesc(batch.PredictedEVs)
			actRanks := rankIndexesDesc(batch.ActualEVs)
			summary.SelectedTopK += k
			summary.ActualTopK += k
			for i, code := range batch.StockCodes {
				feature := features[rowKey(batch.DecisionMS, code)]
				role := ""
				if actTop[i] && !predTop[i] {
					role = "missed_winner"
					summary.MissedWinners++
					if len(summary.MissedCodes) < 20 {
						summary.MissedCodes = append(summary.MissedCodes, code)
					}
				}
				if predTop[i] && !actTop[i] {
					role = "false_positive"
					summary.FalsePositives++
					if len(summary.FalsePositiveCodes) < 20 {
						summary.FalsePositiveCodes = append(summary.FalsePositiveCodes, code)
					}
				}
				if predTop[i] && actTop[i] {
					role = "topk_hit"
				}
				if role != "" {
					acc.add(role, feature)
					if len(diagnostics.SampleRows) < 80 {
						diagnostics.SampleRows = append(diagnostics.SampleRows, r40BoundaryRow{
							ModelKey:        key,
							DecisionMS:      batch.DecisionMS,
							StockCode:       code,
							Role:            role,
							PredictedRank:   predRanks[i],
							ActualRank:      actRanks[i],
							PredictedEVHKD:  batch.PredictedEVs[i],
							ActualEVHKD:     batch.ActualEVs[i],
							PublicMultiple:  feature.PublicMultiple,
							MarginMultiple:  feature.MarginMultiple,
							OfferSizeHKD:    feature.OfferSizeHKD,
							MarketCapHKD:    feature.MarketCapHKD,
							SponsorScore:    feature.SponsorScore,
							BatchRankPct:    feature.BatchRankPct,
							OfferShare:      feature.OfferShare,
							RecentAvgReturn: feature.RecentAvgReturn,
							RecentBreakRate: feature.RecentBreakRate,
						})
					}
				}
				if predRanks[i] >= k-1 && predRanks[i] <= k+3 {
					summary.BoundaryCandidates++
					acc.add("boundary_k_plus_minus_2", feature)
				}
			}
		}
		hits := summary.SelectedTopK - summary.FalsePositives
		summary.HitRate = safeRatio(float64(hits), float64(summary.SelectedTopK))
		diagnostics.ModelSummaries[key] = summary
	}
	diagnostics.FeatureDistributions = acc.stats()
	diagnostics.Conclusion = r40BoundaryConclusion(diagnostics)
	return diagnostics
}

func buildR42SelectedDiagnostics(r41Agg, r42Agg *modelAggregate, activeRows, vetoCount int) r42SelectedDiagnostics {
	if r41Agg == nil || r42Agg == nil {
		return r42SelectedDiagnostics{ActiveRowsAfterBudget: activeRows, SelectedRiskVetoTriggerCount: vetoCount}
	}
	out := r42SelectedDiagnostics{
		SelectedRiskVetoTriggerCount: vetoCount,
		ActiveRowsAfterBudget:        activeRows,
	}
	batchCount := minInt(len(r41Agg.Batches), len(r42Agg.Batches))
	var overlapR41Sum, overlapActualSum float64
	var overlapCount int
	for i := 0; i < batchCount; i++ {
		r41Batch := r41Agg.Batches[i]
		r42Batch := r42Agg.Batches[i]
		n := len(r41Batch.StockCodes)
		if n < 2 || len(r42Batch.StockCodes) != n {
			continue
		}
		k := int(math.Ceil(float64(n) * 0.30))
		if k < 1 {
			k = 1
		}
		r41Top := topKIndexes(r41Batch.PredictedEVs, k)
		r42Top := topKIndexes(r42Batch.PredictedEVs, k)
		actualTop := topKIndexes(r41Batch.ActualEVs, k)
		var overlapR41, overlapActual int
		for idx := range r41Top {
			if r41Batch.ActualEVs[idx] < 0 {
				out.R41SelectedNegativeIPOCount++
			}
			if !r42Top[idx] && !actualTop[idx] {
				out.RemovedFalsePositivesCount++
			}
			if !r42Top[idx] && actualTop[idx] {
				out.SacrificedWinnersCount++
			}
			if r42Top[idx] {
				overlapR41++
			}
		}
		for idx := range r42Top {
			if r42Batch.ActualEVs[idx] < 0 {
				out.R42SelectedNegativeIPOCount++
			}
			if actualTop[idx] {
				overlapActual++
			}
		}
		overlapR41Sum += safeRatio(float64(overlapR41), float64(k))
		overlapActualSum += safeRatio(float64(overlapActual), float64(k))
		overlapCount++
	}
	out.TopKOverlapWithR41 = safeRatio(overlapR41Sum, float64(overlapCount))
	out.TopKOverlapWithActual = safeRatio(overlapActualSum, float64(overlapCount))
	return out
}

func (a *r40FeatureAccumulator) add(group string, feature r40FeatureVector) {
	if a.values[group] == nil {
		a.values[group] = map[string][]float64{}
	}
	a.values[group]["public_subscription_multiple"] = append(a.values[group]["public_subscription_multiple"], feature.PublicMultiple)
	a.values[group]["margin_subscription_multiple"] = append(a.values[group]["margin_subscription_multiple"], feature.MarginMultiple)
	a.values[group]["offer_size_hkd"] = append(a.values[group]["offer_size_hkd"], feature.OfferSizeHKD)
	a.values[group]["market_cap_hkd"] = append(a.values[group]["market_cap_hkd"], feature.MarketCapHKD)
	a.values[group]["sponsor_score"] = append(a.values[group]["sponsor_score"], feature.SponsorScore)
	a.values[group]["same_batch_public_subscription_rank_pct"] = append(a.values[group]["same_batch_public_subscription_rank_pct"], feature.BatchRankPct)
	a.values[group]["same_batch_offer_size_share"] = append(a.values[group]["same_batch_offer_size_share"], feature.OfferShare)
	a.values[group]["recent_ipo_avg_return"] = append(a.values[group]["recent_ipo_avg_return"], feature.RecentAvgReturn)
	a.values[group]["recent_ipo_break_rate"] = append(a.values[group]["recent_ipo_break_rate"], feature.RecentBreakRate)
	a.values[group]["recent_ipo_momentum"] = append(a.values[group]["recent_ipo_momentum"], feature.RecentMomentum)
}

func (a r40FeatureAccumulator) stats() map[string]map[string]r40FeatureStats {
	out := map[string]map[string]r40FeatureStats{}
	for group, features := range a.values {
		out[group] = map[string]r40FeatureStats{}
		for name, values := range features {
			if len(values) == 0 {
				continue
			}
			sorted := append([]float64(nil), values...)
			sort.Float64s(sorted)
			sum := 0.0
			for _, value := range sorted {
				sum += value
			}
			out[group][name] = r40FeatureStats{
				Count: len(sorted),
				Mean:  sum / float64(len(sorted)),
				P25:   quantile(sorted, 0.25),
				P50:   quantile(sorted, 0.50),
				P75:   quantile(sorted, 0.75),
			}
		}
	}
	return out
}

func r40Features(candidate hkipo.CandidateSnapshot) r40FeatureVector {
	return r40FeatureVector{
		PublicMultiple:  candidate.PublicSubscriptionMultiple,
		MarginMultiple:  candidate.MarginSubscriptionMultiple,
		OfferSizeHKD:    candidate.OfferSizeHKD,
		MarketCapHKD:    candidate.MarketCapHKD,
		SponsorScore:    candidate.SponsorScore,
		BatchRankPct:    candidate.SameBatchPublicSubscriptionRankPct,
		OfferShare:      candidate.SameBatchOfferSizeShare,
		RecentAvgReturn: candidate.RecentIPOAvgReturn,
		RecentBreakRate: candidate.RecentIPOBreakRate,
		RecentMomentum:  candidate.RecentIPOMomentum,
	}
}

func rowKey(decisionMS int64, stockCode string) string {
	return fmt.Sprintf("%d:%s", decisionMS, normalizeCode(stockCode))
}

func rankIndexesDesc(values []float64) map[int]int {
	indexes := make([]int, len(values))
	for i := range values {
		indexes[i] = i
	}
	sort.SliceStable(indexes, func(i, j int) bool { return values[indexes[i]] > values[indexes[j]] })
	out := make(map[int]int, len(values))
	for rank, index := range indexes {
		out[index] = rank + 1
	}
	return out
}

func beatsBaseline(candidate, base returnModelMetrics) bool {
	if base.Count == 0 || candidate.Count == 0 {
		return false
	}
	return candidate.TopKEVHitRate > base.TopKEVHitRate &&
		candidate.EVRankCorrelation > base.EVRankCorrelation &&
		candidate.LossIPOAvoidanceRate+1e-9 >= base.LossIPOAvoidanceRate
}

func r40PromotionGuard(report r40Report) (bool, string) {
	base := report.BaselineMetrics[modelR39]
	r40 := report.R40Metrics
	reasons := make([]string, 0)
	if !report.LeakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if base.Count == 0 {
		reasons = append(reasons, "r39_baseline_missing")
	}
	if improvementPctSafe(base.TopKEVHitRate, r40.TopKEVHitRate) < 5 {
		reasons = append(reasons, "top_k_ev_hit_rate_lift_below_5pct_vs_r39")
	}
	if improvementPctSafe(base.EVRankCorrelation, r40.EVRankCorrelation) < 20 {
		reasons = append(reasons, "ev_rank_correlation_lift_below_20pct_vs_r39")
	}
	if r40.LossIPOAvoidanceRate+1e-9 < base.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_ipo_avoidance_below_r39")
	}
	if r40.ExpectedNetProfitErrorHKD > base.ExpectedNetProfitErrorHKD {
		reasons = append(reasons, "expected_net_profit_error_hkd_worse_than_r39")
	}
	if r40.DirectionAccuracy+0.02 < base.DirectionAccuracy {
		reasons = append(reasons, "direction_accuracy_more_than_2ppt_below_r39")
	}
	if r40.ReturnMAE > base.ReturnMAE*1.02 {
		reasons = append(reasons, "mae_worse_than_r39_by_more_than_2pct")
	}
	if report.R40AlphaActiveCount < 20 {
		reasons = append(reasons, "alpha_active_sample_count_too_low")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, fmt.Sprintf("top_k_lift=%.2f%% ev_rank_lift=%.2f%% loss_avoid_delta=%.4f", improvementPctSafe(base.TopKEVHitRate, r40.TopKEVHitRate), improvementPctSafe(base.EVRankCorrelation, r40.EVRankCorrelation), r40.LossIPOAvoidanceRate-base.LossIPOAvoidanceRate)
}

func r41PromotionGuard(report r41Report) (bool, string) {
	r39 := report.BaselineMetrics[modelR39]
	r41 := report.R41Metrics
	reasons := make([]string, 0)
	if !report.LeakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if r41.EVRankCorrelation < 0.45 {
		reasons = append(reasons, "ev_rank_below_0_45")
	}
	if r41.TopKEVHitRate < 0.6562 {
		reasons = append(reasons, "top_k_below_0_6562")
	}
	if r41.LossIPOAvoidanceRate < 0.50 {
		reasons = append(reasons, "loss_avoidance_below_0_50")
	}
	if r41.DirectionAccuracy < r39.DirectionAccuracy-0.01 {
		reasons = append(reasons, "direction_accuracy_below_r39_minus_1ppt")
	}
	if r41.ExpectedNetProfitErrorHKD > 400 {
		reasons = append(reasons, "net_error_hkd_above_400")
	}
	if r41.ReturnMAE > r39.ReturnMAE*1.02 {
		reasons = append(reasons, "mae_worse_than_r39_by_more_than_2pct")
	}
	if report.R41AlphaActiveCount > 70 {
		reasons = append(reasons, "active_rows_above_70")
	}
	if report.R41AlphaActiveBreakdown["break_probability_penalty"] > 80 {
		reasons = append(reasons, "break_probability_penalty_trigger_above_80")
	}
	if report.R41AlphaActiveBreakdown["demand_conviction_alpha"] > 80 {
		reasons = append(reasons, "demand_conviction_alpha_trigger_above_80")
	}
	if report.R41AlphaActiveBreakdown["topk_boundary_correction"] == 0 {
		reasons = append(reasons, "topk_boundary_correction_not_active")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r41_sparse_gate_pass"
}

func r42PromotionGuard(report r42Report) (bool, string) {
	r39 := report.BaselineMetrics[modelR39]
	r42 := report.R42Metrics
	reasons := make([]string, 0)
	if !report.LeakageGuardPass {
		reasons = append(reasons, "leakage_guard_fail")
	}
	if r42.EVRankCorrelation < 0.45 {
		reasons = append(reasons, "ev_rank_below_0_45")
	}
	if r42.TopKEVHitRate < 0.6875 {
		reasons = append(reasons, "top_k_below_r41_0_6875")
	}
	if r42.TopKEVHitRate < 0.6562 {
		reasons = append(reasons, "top_k_below_floor_0_6562")
	}
	if r42.LossIPOAvoidanceRate < 0.50 {
		reasons = append(reasons, "loss_avoidance_below_0_50")
	}
	if r42.DirectionAccuracy < r39.DirectionAccuracy-0.01 {
		reasons = append(reasons, "direction_accuracy_below_r39_minus_1ppt")
	}
	if r42.ExpectedNetProfitErrorHKD > 380 {
		reasons = append(reasons, "net_error_hkd_above_380")
	}
	if r42.ReturnMAE > r39.ReturnMAE*1.02 {
		reasons = append(reasons, "mae_worse_than_r39_by_more_than_2pct")
	}
	if report.R42AlphaActiveCount > 70 {
		reasons = append(reasons, "active_rows_above_70")
	}
	if report.R42AlphaActiveBreakdown["break_probability_penalty"] < 20 || report.R42AlphaActiveBreakdown["break_probability_penalty"] > 45 {
		reasons = append(reasons, "break_probability_penalty_outside_20_45")
	}
	if report.R42AlphaActiveBreakdown["same_batch_capital_competition_alpha"] > 45 {
		reasons = append(reasons, "same_batch_capital_competition_alpha_above_45")
	}
	if report.R42AlphaActiveBreakdown["topk_boundary_correction"] < 35 || report.R42AlphaActiveBreakdown["topk_boundary_correction"] > 45 {
		reasons = append(reasons, "topk_boundary_correction_outside_35_45")
	}
	if len(reasons) > 0 {
		return false, strings.Join(reasons, ";")
	}
	return true, "r42_selected_risk_veto_pass"
}

func r40BoundaryConclusion(diagnostics r40BoundaryDiagnostics) string {
	r39 := diagnostics.ModelSummaries[modelR39]
	if r39.SelectedTopK == 0 {
		return "R39 boundary unavailable"
	}
	return fmt.Sprintf("R39 Top-K 边界共 missed_winners=%d false_positives=%d boundary_k±2=%d；R40 重点应纠正同批热度排名与融资额竞争造成的边界错配。", r39.MissedWinners, r39.FalsePositives, r39.BoundaryCandidates)
}

func r40NextAlphaDirection(report r40Report) string {
	missed := report.TopKBoundaryDiagnostics.FeatureDistributions["missed_winner"]
	falsePositive := report.TopKBoundaryDiagnostics.FeatureDistributions["false_positive"]
	if missed == nil || falsePositive == nil {
		return "topk_boundary_diagnostics"
	}
	if missed["same_batch_public_subscription_rank_pct"].Mean > falsePositive["same_batch_public_subscription_rank_pct"].Mean {
		return "same_batch_rank_and_capital_competition_alpha"
	}
	if missed["recent_ipo_avg_return"].Mean > falsePositive["recent_ipo_avg_return"].Mean {
		return "market_state_tail_probability_alpha"
	}
	return "demand_divergence_break_guard_alpha"
}

func r40LiveFeatureAllowlist() []string {
	return []string{
		"public_subscription_multiple",
		"margin_subscription_multiple",
		"offer_size_hkd",
		"market_cap_hkd",
		"sponsor_score",
		"industry",
		"allocation_mechanism",
		"is_specialist_18c",
		"same_batch_public_subscription_rank_pct",
		"same_batch_offer_size_share",
		"same_batch_public_demand_hkd",
		"same_batch_total_public_demand_hkd",
		"recent_ipo_avg_return",
		"recent_ipo_break_rate",
		"recent_ipo_momentum",
	}
}

func clipRange(value, minValue, maxValue float64) float64 {
	if value < minValue {
		return minValue
	}
	if value > maxValue {
		return maxValue
	}
	return value
}

func renderR40Markdown(report r40Report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Model v1.7 R40 Breakthrough Alpha\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- promotion_candidate: `%t`\n", report.PromotionCandidate)
	fmt.Fprintf(&b, "- promotion_reason: `%s`\n\n", report.PromotionReason)

	fmt.Fprintf(&b, "## Baselines\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, key := range []string{modelR39, modelR31, modelR29, modelMarketPriorV2} {
		writeR40MetricRow(&b, key, report.BaselineMetrics[key])
	}
	writeR40MetricRow(&b, modelR40, report.R40Metrics)

	fmt.Fprintf(&b, "\n## Top-K Boundary\n\n")
	fmt.Fprintf(&b, "%s\n\n", report.TopKBoundaryDiagnostics.Conclusion)
	fmt.Fprintf(&b, "| model | selected_top_k | actual_top_k | missed_winners | false_positives | boundary_k±2 | hit_rate |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|\n")
	for _, key := range []string{modelR39, modelR31, modelR29} {
		summary := report.TopKBoundaryDiagnostics.ModelSummaries[key]
		fmt.Fprintf(&b, "| %s | %d | %d | %d | %d | %d | %.4f |\n", key, summary.SelectedTopK, summary.ActualTopK, summary.MissedWinners, summary.FalsePositives, summary.BoundaryCandidates, summary.HitRate)
	}

	fmt.Fprintf(&b, "\n## R40 Alpha\n\n")
	fmt.Fprintf(&b, "- active_samples: `%d`\n", report.R40AlphaActiveCount)
	fmt.Fprintf(&b, "- beats_r39: `%t`\n", report.BeatsR39)
	fmt.Fprintf(&b, "- beats_r31: `%t`\n", report.BeatsR31)
	fmt.Fprintf(&b, "- beats_r29: `%t`\n", report.BeatsR29)
	fmt.Fprintf(&b, "- beats_market_regime_prior_v2: `%t`\n", report.BeatsMarketRegimePrior)
	fmt.Fprintf(&b, "- next_alpha_direction: `%s`\n\n", report.NextAlphaDirection)
	fmt.Fprintf(&b, "### Component Activation\n\n")
	fmt.Fprintf(&b, "| component | count |\n|---|---:|\n")
	componentKeys := make([]string, 0, len(report.R40AlphaActiveBreakdown))
	for key := range report.R40AlphaActiveBreakdown {
		componentKeys = append(componentKeys, key)
	}
	sort.Strings(componentKeys)
	for _, key := range componentKeys {
		fmt.Fprintf(&b, "| %s | %d |\n", key, report.R40AlphaActiveBreakdown[key])
	}
	return b.String()
}

func renderR41Markdown(report r41Report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Model v1.8 R41 Sparse Gated R40\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- promotion_candidate: `%t`\n", report.PromotionCandidate)
	fmt.Fprintf(&b, "- promotion_reason: `%s`\n\n", report.PromotionReason)
	fmt.Fprintf(&b, "## Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|\n")
	writeR40MetricRow(&b, modelR39, report.BaselineMetrics[modelR39])
	writeR40MetricRow(&b, modelMarketPriorV2, report.BaselineMetrics[modelMarketPriorV2])
	writeR40MetricRow(&b, modelR40, report.R40Metrics)
	writeR40MetricRow(&b, modelR41, report.R41Metrics)
	fmt.Fprintf(&b, "\n## Sparse Gate\n\n")
	fmt.Fprintf(&b, "- active_rows: `%d`\n", report.R41AlphaActiveCount)
	fmt.Fprintf(&b, "- preserves_r40_ev_rank: `%t`\n", report.PreservesR40EVRank)
	fmt.Fprintf(&b, "- preserves_r40_top_k: `%t`\n", report.PreservesR40TopK)
	fmt.Fprintf(&b, "- preserves_r40_loss_avoidance: `%t`\n", report.PreservesR40LossAvoid)
	fmt.Fprintf(&b, "- repairs_direction_accuracy: `%t`\n", report.RepairsDirection)
	fmt.Fprintf(&b, "- repairs_net_error_hkd: `%t`\n", report.RepairsNetError)
	fmt.Fprintf(&b, "- beats_r39: `%t`\n", report.BeatsR39)
	fmt.Fprintf(&b, "- beats_market_regime_prior_v2: `%t`\n\n", report.BeatsMarketRegimePrior)
	fmt.Fprintf(&b, "### Component Activation\n\n")
	fmt.Fprintf(&b, "| component | count |\n|---|---:|\n")
	componentKeys := make([]string, 0, len(report.R41AlphaActiveBreakdown))
	for key := range report.R41AlphaActiveBreakdown {
		componentKeys = append(componentKeys, key)
	}
	sort.Strings(componentKeys)
	for _, key := range componentKeys {
		fmt.Fprintf(&b, "| %s | %d |\n", key, report.R41AlphaActiveBreakdown[key])
	}
	fmt.Fprintf(&b, "\n## Boundary Diagnosis\n\n%s\n", report.TopKBoundaryDiagnostics.Conclusion)
	return b.String()
}

func renderR42Markdown(report r42Report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Return Model v1.9 R42 Selected Risk Veto\n\n")
	fmt.Fprintf(&b, "- model_key: `%s`\n", report.ModelKey)
	fmt.Fprintf(&b, "- mode: `%s`\n", report.Mode)
	fmt.Fprintf(&b, "- leakage_guard_pass: `%t`\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "- promotion_candidate: `%t`\n", report.PromotionCandidate)
	fmt.Fprintf(&b, "- promotion_reason: `%s`\n\n", report.PromotionReason)
	fmt.Fprintf(&b, "## Metrics\n\n")
	fmt.Fprintf(&b, "| model | count | mae | dir_acc | ev_rank | top_k | loss_avoid | net_err_hkd |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---:|---:|\n")
	writeR40MetricRow(&b, modelR39, report.BaselineMetrics[modelR39])
	writeR40MetricRow(&b, modelMarketPriorV2, report.BaselineMetrics[modelMarketPriorV2])
	writeR40MetricRow(&b, modelR40, report.R40Metrics)
	writeR40MetricRow(&b, modelR41, report.R41Metrics)
	writeR40MetricRow(&b, modelR42, report.R42Metrics)
	fmt.Fprintf(&b, "\n## Selected Risk Veto\n\n")
	fmt.Fprintf(&b, "- active_rows: `%d`\n", report.R42AlphaActiveCount)
	fmt.Fprintf(&b, "- repairs_loss_avoidance: `%t`\n", report.RepairsLossAvoidance)
	fmt.Fprintf(&b, "- repairs_active_rows: `%t`\n", report.RepairsActiveRows)
	fmt.Fprintf(&b, "- preserves_r41_top_k: `%t`\n", report.PreservesR41TopK)
	fmt.Fprintf(&b, "- preserves_r41_ev_rank: `%t`\n", report.PreservesR41EVRank)
	fmt.Fprintf(&b, "- preserves_r41_net_error: `%t`\n", report.PreservesR41NetErr)
	fmt.Fprintf(&b, "- preserves_r41_direction_accuracy: `%t`\n\n", report.PreservesR41DirAcc)
	fmt.Fprintf(&b, "### Component Activation\n\n")
	fmt.Fprintf(&b, "| component | count |\n|---|---:|\n")
	componentKeys := make([]string, 0, len(report.R42AlphaActiveBreakdown))
	for key := range report.R42AlphaActiveBreakdown {
		componentKeys = append(componentKeys, key)
	}
	sort.Strings(componentKeys)
	for _, key := range componentKeys {
		fmt.Fprintf(&b, "| %s | %d |\n", key, report.R42AlphaActiveBreakdown[key])
	}
	d := report.SelectedDiagnostics
	fmt.Fprintf(&b, "\n## Selection Diagnostics\n\n")
	fmt.Fprintf(&b, "- r41_selected_negative_ipo_count: `%d`\n", d.R41SelectedNegativeIPOCount)
	fmt.Fprintf(&b, "- r42_selected_negative_ipo_count: `%d`\n", d.R42SelectedNegativeIPOCount)
	fmt.Fprintf(&b, "- removed_false_positives_count: `%d`\n", d.RemovedFalsePositivesCount)
	fmt.Fprintf(&b, "- sacrificed_winners_count: `%d`\n", d.SacrificedWinnersCount)
	fmt.Fprintf(&b, "- selected_risk_veto_trigger_count: `%d`\n", d.SelectedRiskVetoTriggerCount)
	fmt.Fprintf(&b, "- top_k_overlap_with_r41: `%.4f`\n", d.TopKOverlapWithR41)
	fmt.Fprintf(&b, "- top_k_overlap_with_actual: `%.4f`\n", d.TopKOverlapWithActual)
	return b.String()
}
