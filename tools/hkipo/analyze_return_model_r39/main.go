package main

import (
	"database/sql"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"math"
	"os"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/goccy/go-yaml"
	"gorm.io/driver/postgres"
	"gorm.io/gorm"

	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"
)

const (
	targetStrategyID = "hkipo-subscription"
	modelTypeReturn  = "return"

	modelR39Baseline            = "r39_baseline"
	modelCurrentProduction      = "current_production"
	modelPriorV2                = "market_regime_prior_v2"
	modelHeuristicBaseline      = "heuristic_rule_baseline"
	modelRecentChallenger       = "recent_challenger"
	modelLegacy20               = "return_r20"
	modelRecentReference        = "recent_reference_return"
	modelR39MarketStateAlpha    = "r39_plus_market_state_alpha"
	modelR39StateResidualV2     = "r39_plus_state_residual_alpha_v2"
	modelR39HotExtremeRankV3    = "r39_plus_hot_extreme_rank_alpha_v3"
	modelR39DemandDivergence    = "r39_plus_demand_divergence_alpha"
	modelR39SameBatchRank       = "r39_plus_same_batch_rank_alpha"
	modelR39BreakTailGuard      = "r39_plus_break_tail_guard"
	modelR39AlphaCombo          = "r39_alpha_combo"
	minTrainSamples             = 20
	defaultFixedApplicationFee  = 100.0
	defaultTopKFraction         = 0.30
	minSegmentSamples           = 5
	topSegmentCount             = 8
	breakTailMinBucketSamples   = 10
	marketStateMinBucketSamples = 8
	divergenceMinBucketSamples  = 8
)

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

func (c databaseConfig) effectiveDSN() string {
	if strings.TrimSpace(c.DSN) != "" {
		return c.DSN
	}
	password := c.Password
	if password == "" {
		password = os.Getenv("DATABASE_PASSWORD")
	}
	parts := []string{
		fmt.Sprintf("host=%s", c.Host),
		fmt.Sprintf("port=%d", c.Port),
		fmt.Sprintf("user=%s", c.User),
		fmt.Sprintf("dbname=%s", c.Name),
		fmt.Sprintf("sslmode=%s", c.SSLMode),
	}
	if strings.TrimSpace(password) != "" {
		parts = append(parts, fmt.Sprintf("password=%s", password))
	}
	return strings.Join(parts, " ")
}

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

type geneSummary struct {
	ID                 uint                     `json:"id"`
	DisplayID          string                   `json:"display_id"`
	Role               string                   `json:"role"`
	ActivatedAt        *time.Time               `json:"activated_at,omitempty"`
	CreatedAt          time.Time                `json:"created_at"`
	ReturnModelVersion string                   `json:"return_model_version,omitempty"`
	SourceModels       string                   `json:"source_models,omitempty"`
	Report             *hkipo.CalibrationReport `json:"report,omitempty"`
}

type modelSpec struct {
	Key       string
	Label     string
	Gene      *store.GeneRecord
	Params    hkipo.Params
	Predictor func(candidate hkipo.CandidateSnapshot, trainSamples []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot, asOfMS int64) prediction
}

type prediction struct {
	PredictedReturn float64
	PredictedEVHKD  float64
	Source          string
}

type modelRow struct {
	DecisionMS      int64   `json:"decision_ms"`
	ListingMS       int64   `json:"listing_ms"`
	StockCode       string  `json:"stock_code"`
	PredictedReturn float64 `json:"predicted_return"`
	ActualReturn    float64 `json:"actual_return"`
	PredictedEVHKD  float64 `json:"predicted_ev_hkd"`
	ActualEVHKD     float64 `json:"actual_ev_hkd"`
	PredictedNetHKD float64 `json:"predicted_net_hkd"`
	ActualNetHKD    float64 `json:"actual_net_hkd"`
}

type modelBatch struct {
	DecisionMS   int64
	StockCodes   []string
	PredictedEVs []float64
	ActualEVs    []float64
}

type modelAggregate struct {
	Rows    []modelRow
	Batches []modelBatch
}

type returnModelMetrics struct {
	Count                     int     `json:"count"`
	ReturnMAE                 float64 `json:"return_mae"`
	ReturnRMSE                float64 `json:"return_rmse"`
	DirectionAccuracy         float64 `json:"direction_accuracy"`
	EVRankCorrelation         float64 `json:"ev_rank_correlation"`
	TopKEVHitRate             float64 `json:"top_k_ev_hit_rate"`
	LossIPOAvoidanceRate      float64 `json:"loss_ipo_avoidance_rate"`
	ExpectedNetProfitErrorHKD float64 `json:"expected_net_profit_error_hkd"`
	SameBatchBestPickRate     float64 `json:"same_batch_best_pick_rate"`
	SameBatchLossAvoidance    float64 `json:"same_batch_loss_avoidance"`
	PairwiseAccuracy          float64 `json:"pairwise_accuracy"`
	MeanPredictedReturn       float64 `json:"mean_predicted_return"`
	MeanActualReturn          float64 `json:"mean_actual_return"`
}

type promotionGuard struct {
	Pass    bool     `json:"pass"`
	Reasons []string `json:"reasons,omitempty"`
}

type challengerResult struct {
	ModelKey      string             `json:"model_key"`
	Label         string             `json:"label"`
	Metrics       returnModelMetrics `json:"metrics"`
	VsR39Guard    promotionGuard     `json:"vs_r39_guard"`
	VsPriorGuard  promotionGuard     `json:"vs_prior_guard"`
	TopKLiftPct   float64            `json:"top_k_lift_pct_vs_r39"`
	EVLiftPct     float64            `json:"ev_rank_lift_pct_vs_r39"`
	LossAvoidLift float64            `json:"loss_avoid_lift_vs_r39"`
}

type diagnosticRow struct {
	Candidate      hkipo.CandidateSnapshot `json:"-"`
	BatchSize      int                     `json:"-"`
	MarketState    string                  `json:"market_state"`
	MarketPhase    string                  `json:"market_phase"`
	PublicBucket   string                  `json:"public_bucket"`
	MarginBucket   string                  `json:"margin_bucket"`
	OfferSizeBucket string                 `json:"offer_size_bucket"`
	Mechanism      string                  `json:"mechanism"`
	Industry       string                  `json:"industry"`
	Sponsor        string                  `json:"sponsor"`
	Divergence     string                  `json:"demand_divergence"`
	Quarter        string                  `json:"quarter"`
	ModelRow       modelRow                `json:"row"`
}

type segmentBucketSummary struct {
	Bucket               string  `json:"bucket"`
	Count                int     `json:"count"`
	ReturnMAE            float64 `json:"return_mae"`
	Bias                 float64 `json:"bias"`
	OverestimateLossRate float64 `json:"overestimate_loss_rate"`
	MissTopTailRate      float64 `json:"miss_top_tail_rate"`
	LossAvoidanceRate    float64 `json:"loss_avoidance_rate"`
}

type r39IssueSummary struct {
	OverestimateToLossCount        int     `json:"overestimate_to_loss_count"`
	OverestimateToLossRate         float64 `json:"overestimate_to_loss_rate"`
	UnderestimateBigWinnerCount    int     `json:"underestimate_big_winner_count"`
	UnderestimateBigWinnerRate     float64 `json:"underestimate_big_winner_rate"`
	SameBatchTop1MissCount         int     `json:"same_batch_top1_miss_count"`
	SameBatchTop1MissRate          float64 `json:"same_batch_top1_miss_rate"`
	ColdBreakFailureCount          int     `json:"cold_break_failure_count"`
	ColdBreakFailureRate           float64 `json:"cold_break_failure_rate"`
	ExtremeDemandMisjudgeCount     int     `json:"extreme_demand_misjudge_count"`
	ExtremeDemandMisjudgeRate      float64 `json:"extreme_demand_misjudge_rate"`
	DivergenceBreakFailureCount    int     `json:"divergence_break_failure_count"`
	DivergenceBreakFailureRate     float64 `json:"divergence_break_failure_rate"`
}

type analysisReport struct {
	GeneratedAt              time.Time                              `json:"generated_at"`
	Mode                     string                                 `json:"mode"`
	LeakageGuardPass         bool                                   `json:"leakage_guard_pass"`
	CodePath                 []string                               `json:"code_path"`
	TargetGene               geneSummary                            `json:"target_gene"`
	ChampionReturnGene       *geneSummary                           `json:"champion_return_gene,omitempty"`
	RecentReturnGenes        []geneSummary                          `json:"recent_return_genes"`
	R39ParamPack             hkipo.Params                           `json:"r39_param_pack"`
	R39WindowScores          *hkipo.CalibrationReport               `json:"r39_window_scores,omitempty"`
	ComparatorMetrics        map[string]returnModelMetrics          `json:"comparator_metrics"`
	R39IssueSummary          r39IssueSummary                        `json:"r39_issue_summary"`
	R39SegmentDiagnostics    map[string][]segmentBucketSummary      `json:"r39_segment_diagnostics"`
	ChallengerResults        []challengerResult                     `json:"challenger_results"`
	BestChallenger           *challengerResult                      `json:"best_challenger,omitempty"`
	BestChallengerPromotion  promotionGuard                         `json:"best_challenger_promotion"`
	BestChallengerVsPrior    promotionGuard                         `json:"best_challenger_vs_prior"`
	PromotionRecommendation  string                                 `json:"promotion_recommendation"`
	RecommendationReason     string                                 `json:"recommendation_reason"`
	NextBestAlphaDirection   string                                 `json:"next_best_alpha_direction"`
}

func main() {
	configPath := flag.String("config", "config.yaml", "config file path")
	eventsPath := flag.String("events", "data/hkipo_recent_events.json", "HK IPO event JSON path")
	allocationPath := flag.String("allocation", "data/hkipo/allocation_ladder_results.tsv", "allocation ladder TSV path")
	geneID := flag.String("gene", "39", "target return gene id, e.g. 39 or gene:39")
	mdPath := flag.String("md", "data/hkipo/r39_return_analysis_report.md", "markdown report path")
	jsonPath := flag.String("json", "data/hkipo/r39_return_analysis_summary.json", "json report path")
	mode := flag.String("mode", "walk_forward", "evaluation mode")
	flag.Parse()

	report, err := run(*configPath, *eventsPath, *allocationPath, *geneID, *mode)
	if err != nil {
		fmt.Fprintf(os.Stderr, "analyze R39 return model: %v\n", err)
		os.Exit(1)
	}

	if err := writeFile(*mdPath, []byte(renderMarkdown(report))); err != nil {
		fmt.Fprintf(os.Stderr, "analyze R39 return model: %v\n", err)
		os.Exit(1)
	}
	raw, err := json.MarshalIndent(report, "", "  ")
	if err != nil {
		fmt.Fprintf(os.Stderr, "analyze R39 return model: %v\n", err)
		os.Exit(1)
	}
	raw = append(raw, '\n')
	if err := writeFile(*jsonPath, raw); err != nil {
		fmt.Fprintf(os.Stderr, "analyze R39 return model: %v\n", err)
		os.Exit(1)
	}

	fmt.Printf("target=%s promotion=%s next_alpha=%s\n", report.TargetGene.DisplayID, report.PromotionRecommendation, report.NextBestAlphaDirection)
	fmt.Printf("wrote %s\n", *mdPath)
	fmt.Printf("wrote %s\n", *jsonPath)
}

func run(configPath, eventsPath, allocationPath, rawGeneID, mode string) (analysisReport, error) {
	cfg, err := loadAppConfig(configPath)
	if err != nil {
		return analysisReport{}, err
	}
	db, sqlDB, err := openReadOnlyDB(cfg.Database.effectiveDSN())
	if err != nil {
		return analysisReport{}, err
	}
	defer func() { _ = sqlDB.Close() }()

	targetID, err := parseGeneID(rawGeneID)
	if err != nil {
		return analysisReport{}, err
	}
	targetGene, err := loadReturnGeneByID(db, targetID)
	if err != nil {
		return analysisReport{}, err
	}
	targetParams, err := hkipo.DecodeParams(targetGene.ParamPack)
	if err != nil {
		return analysisReport{}, fmt.Errorf("decode target gene param_pack: %w", err)
	}
	targetReport := decodeCalibrationReport(targetGene.WindowScores)

	championGene, _ := loadChampionReturnGene(db)
	latestChallenger, _ := loadLatestReturnChallengerGene(db)
	legacy20, _ := loadOptionalReturnGene(db, 20)
	recentGenes, _ := loadRecentReturnGenes(db, 10)
	recentReference := pickReferenceReturnGene(recentGenes, targetGene.ID)

	events, err := loadEvents(eventsPath)
	if err != nil {
		return analysisReport{}, err
	}
	if len(events) < minTrainSamples {
		return analysisReport{}, fmt.Errorf("need at least %d events, got %d", minTrainSamples, len(events))
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return analysisReport{}, err
	}

	specs := buildModelSpecs(targetGene, targetParams, championGene, latestChallenger, legacy20, recentReference)
	metricsByKey, diagRowsByKey := evaluateSpecs(events, allocationSamples, specs, mode)

	r39Rows := diagRowsByKey[modelR39Baseline]
	segments := buildR39SegmentDiagnostics(r39Rows)
	issueSummary := buildR39IssueSummary(r39Rows)

	challengers := make([]challengerResult, 0)
	r39Metrics := metricsByKey[modelR39Baseline]
	priorMetrics := metricsByKey[modelPriorV2]
	for _, spec := range specs {
		if !isAlphaChallenger(spec.Key) {
			continue
		}
		metrics := metricsByKey[spec.Key]
		vsR39 := promotionGuardAgainst(r39Metrics, metrics)
		vsPrior := promotionGuardAgainst(priorMetrics, metrics)
		challengers = append(challengers, challengerResult{
			ModelKey:      spec.Key,
			Label:         spec.Label,
			Metrics:       metrics,
			VsR39Guard:    vsR39,
			VsPriorGuard:  vsPrior,
			TopKLiftPct:   improvementPctSafe(r39Metrics.TopKEVHitRate, metrics.TopKEVHitRate),
			EVLiftPct:     improvementPctSafe(r39Metrics.EVRankCorrelation, metrics.EVRankCorrelation),
			LossAvoidLift: metrics.LossIPOAvoidanceRate - r39Metrics.LossIPOAvoidanceRate,
		})
	}
	sort.SliceStable(challengers, func(i, j int) bool {
		return challengerRankScore(challengers[i]) > challengerRankScore(challengers[j])
	})

	var best *challengerResult
	if len(challengers) > 0 {
		best = &challengers[0]
	}

	recommendation := "do_not_promote"
	recommendationReason := "no challenger beat R39 and prior under the requested guard"
	nextAlpha := chooseNextAlphaDirection(challengers, segments, issueSummary)
	bestVsR39 := promotionGuard{}
	bestVsPrior := promotionGuard{}
	if best != nil {
		bestVsR39 = best.VsR39Guard
		bestVsPrior = best.VsPriorGuard
		if best.VsR39Guard.Pass && best.VsPriorGuard.Pass {
			recommendation = "promotion_candidate"
			recommendationReason = "best challenger cleared both R39 and prior guards"
		} else if best.VsR39Guard.Pass {
			recommendationReason = "best challenger beat R39 but failed the prior guard"
		} else {
			recommendationReason = strings.Join(best.VsR39Guard.Reasons, "; ")
		}
	}

	report := analysisReport{
		GeneratedAt:      time.Now().UTC(),
		Mode:             mode,
		LeakageGuardPass: mode == "walk_forward",
		CodePath: []string{
			"Step -> scoreCandidate -> expectedReturn",
			"gene_records.param_pack -> hkipo.DecodeParams",
			"gene_records.window_scores -> CalibrationReport JSON decode",
			"bundle assembly: decision -> return -> allocation",
		},
		TargetGene:              geneSummaryFromGene(targetGene),
		ChampionReturnGene:      geneSummaryPtr(championGene),
		RecentReturnGenes:       summarizeGenes(recentGenes),
		R39ParamPack:            targetParams,
		R39WindowScores:         targetReport,
		ComparatorMetrics:       metricsByKey,
		R39IssueSummary:         issueSummary,
		R39SegmentDiagnostics:   segments,
		ChallengerResults:       challengers,
		BestChallenger:          best,
		BestChallengerPromotion: bestVsR39,
		BestChallengerVsPrior:   bestVsPrior,
		PromotionRecommendation: recommendation,
		RecommendationReason:    recommendationReason,
		NextBestAlphaDirection:  nextAlpha,
	}
	return report, nil
}

func buildModelSpecs(targetGene store.GeneRecord, targetParams hkipo.Params, championGene, latestChallenger, legacy20, recentReference *store.GeneRecord) []modelSpec {
	specs := []modelSpec{
		{
			Key:    modelR39Baseline,
			Label:  "R39 baseline",
			Gene:   &targetGene,
			Params: targetParams,
			Predictor: func(candidate hkipo.CandidateSnapshot, _ []hkipo.CalibrationSample, _ []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictFromParams(candidate, targetParams)
			},
		},
		{
			Key:    modelCurrentProduction,
			Label:  "Current production",
			Gene:   championGene,
			Params: decodeGeneParamsOrDefault(championGene),
			Predictor: func(candidate hkipo.CandidateSnapshot, _ []hkipo.CalibrationSample, _ []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictFromParams(candidate, decodeGeneParamsOrDefault(championGene))
			},
		},
		{
			Key:    modelPriorV2,
			Label:  "Market regime prior v2",
			Params: priorOnlyParams(targetParams),
			Predictor: func(candidate hkipo.CandidateSnapshot, _ []hkipo.CalibrationSample, _ []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictFromParams(candidate, priorOnlyParams(targetParams))
			},
		},
		{
			Key:    modelHeuristicBaseline,
			Label:  "Heuristic rule baseline",
			Params: hkipo.DefaultParams(),
			Predictor: func(candidate hkipo.CandidateSnapshot, _ []hkipo.CalibrationSample, _ []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictFromParams(candidate, hkipo.DefaultParams())
			},
		},
	}

	if latestChallenger != nil && latestChallenger.ID != targetGene.ID {
		params := decodeGeneParamsOrDefault(latestChallenger)
		specs = append(specs, modelSpec{
			Key:    modelRecentChallenger,
			Label:  fmt.Sprintf("Recent challenger R%d", latestChallenger.ID),
			Gene:   latestChallenger,
			Params: params,
			Predictor: func(candidate hkipo.CandidateSnapshot, _ []hkipo.CalibrationSample, _ []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictFromParams(candidate, params)
			},
		})
	}
	if legacy20 != nil && legacy20.ID != targetGene.ID {
		params := decodeGeneParamsOrDefault(legacy20)
		specs = append(specs, modelSpec{
			Key:    modelLegacy20,
			Label:  "Legacy R20",
			Gene:   legacy20,
			Params: params,
			Predictor: func(candidate hkipo.CandidateSnapshot, _ []hkipo.CalibrationSample, _ []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictFromParams(candidate, params)
			},
		})
	}
	if recentReference != nil && recentReference.ID != targetGene.ID {
		params := decodeGeneParamsOrDefault(recentReference)
		specs = append(specs, modelSpec{
			Key:    modelRecentReference,
			Label:  fmt.Sprintf("Recent reference %s", fmt.Sprintf("R%d", recentReference.ID)),
			Gene:   recentReference,
			Params: params,
			Predictor: func(candidate hkipo.CandidateSnapshot, _ []hkipo.CalibrationSample, _ []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictFromParams(candidate, params)
			},
		})
	}

	specs = append(specs,
		modelSpec{
			Key:   modelR39MarketStateAlpha,
			Label: "R39 + market state alpha",
			Predictor: func(candidate hkipo.CandidateSnapshot, trainSamples []hkipo.CalibrationSample, _ []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictR39MarketStateAlpha(candidate, targetParams, trainSamples)
			},
		},
		modelSpec{
			Key:   modelR39StateResidualV2,
			Label: "R39 + state residual alpha v2",
			Predictor: func(candidate hkipo.CandidateSnapshot, trainSamples []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictR39StateResidualAlphaV2(candidate, targetParams, trainSamples, batchCandidates)
			},
		},
		modelSpec{
			Key:   modelR39HotExtremeRankV3,
			Label: "R39 + hot/extreme rank alpha v3",
			Predictor: func(candidate hkipo.CandidateSnapshot, trainSamples []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictR39HotExtremeRankAlphaV3(candidate, targetParams, trainSamples, batchCandidates)
			},
		},
		modelSpec{
			Key:   modelR39DemandDivergence,
			Label: "R39 + demand divergence alpha",
			Predictor: func(candidate hkipo.CandidateSnapshot, trainSamples []hkipo.CalibrationSample, _ []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictR39DemandDivergenceAlpha(candidate, targetParams, trainSamples)
			},
		},
		modelSpec{
			Key:   modelR39SameBatchRank,
			Label: "R39 + same-batch rank alpha",
			Predictor: func(candidate hkipo.CandidateSnapshot, _ []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictR39SameBatchRankAlpha(candidate, targetParams, batchCandidates)
			},
		},
		modelSpec{
			Key:   modelR39BreakTailGuard,
			Label: "R39 + break/tail guard",
			Predictor: func(candidate hkipo.CandidateSnapshot, trainSamples []hkipo.CalibrationSample, _ []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictR39BreakTailGuard(candidate, targetParams, trainSamples)
			},
		},
		modelSpec{
			Key:   modelR39AlphaCombo,
			Label: "R39 alpha combo",
			Predictor: func(candidate hkipo.CandidateSnapshot, trainSamples []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot, _ int64) prediction {
				return predictR39AlphaCombo(candidate, targetParams, trainSamples, batchCandidates)
			},
		},
	)
	return specs
}

func evaluateSpecs(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, specs []modelSpec, mode string) (map[string]returnModelMetrics, map[string][]diagnosticRow) {
	batches := groupBatches(events)
	aggregates := make(map[string]*modelAggregate, len(specs))
	diagnostics := make(map[string][]diagnosticRow, len(specs))
	for _, spec := range specs {
		aggregates[spec.Key] = &modelAggregate{}
	}

	allocationProvider := hkipo.StaticAllocationCalibrationProvider{Samples: allocationSamples}
	for _, b := range batches {
		trainEvents := trainingEventsForBatch(events, b, mode)
		trainSamples := hkipo.EnrichCalibrationSamplesByDecision(toCalibrationSamples(trainEvents))
		rawCandidates := make([]hkipo.CandidateSnapshot, len(b.Events))
		for i, event := range b.Events {
			candidate := event.Candidate
			candidate.AllocationCalibrationListingDate = msToTime(eventAsOfMS(event))
			candidate.AllocationCalibrationSamples = allocationProvider.SamplesBefore(candidate.AllocationCalibrationListingDate)
			rawCandidates[i] = candidate
		}
		enriched := hkipo.EnrichCandidatesWithSponsorHistory(rawCandidates, trainSamples)
		enriched = hkipo.EnrichBatchCandidateFeatures(enriched)
		for i := range enriched {
			enriched[i].AllocationCalibrationListingDate = rawCandidates[i].AllocationCalibrationListingDate
			enriched[i].AllocationCalibrationSamples = allocationProvider.SamplesBefore(enriched[i].AllocationCalibrationListingDate)
		}

		batchesByModel := make(map[string]*modelBatch, len(specs))
		for _, spec := range specs {
			batchesByModel[spec.Key] = &modelBatch{DecisionMS: b.DecisionMS}
		}
		for i, event := range b.Events {
			candidate := enriched[i]
			exposure := allocationExposureHKD(candidate)
			fixedFee := defaultFixedApplicationFee
			tradingFee := exposure * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))
			for _, spec := range specs {
				pred := spec.Predictor(candidate, trainSamples, enriched, b.AsOfMS)
				row := makeModelRow(b.DecisionMS, eventAsOfMS(event), candidate.StockCode, pred, event.ActualExitReturnPct, exposure, fixedFee, tradingFee)
				aggregates[spec.Key].Rows = append(aggregates[spec.Key].Rows, row)
				modelBatch := batchesByModel[spec.Key]
				modelBatch.StockCodes = append(modelBatch.StockCodes, candidate.StockCode)
				modelBatch.PredictedEVs = append(modelBatch.PredictedEVs, row.PredictedEVHKD)
				modelBatch.ActualEVs = append(modelBatch.ActualEVs, row.ActualEVHKD)

				if spec.Key == modelR39Baseline {
					diagnostics[spec.Key] = append(diagnostics[spec.Key], diagnosticRow{
						Candidate:       candidate,
						BatchSize:       len(enriched),
						MarketState:     marketState(candidate),
						MarketPhase:     ipoMarketPhase(candidate),
						PublicBucket:    demandBucket(candidate.PublicSubscriptionMultiple),
						MarginBucket:    demandBucket(candidate.MarginSubscriptionMultiple),
						OfferSizeBucket: offerSizeBucket(candidate.OfferSizeHKD),
						Mechanism:       mechanismBucket(candidate),
						Industry:        normalizeBucketLabel(candidate.Industry),
						Sponsor:         primarySponsor(candidate.Sponsors),
						Divergence:      demandDivergenceBucket(candidate),
						Quarter:         listingQuarterRegime(msToTime(eventAsOfMS(event))),
						ModelRow:        row,
					})
				}
			}
		}
		for _, spec := range specs {
			aggregates[spec.Key].Batches = append(aggregates[spec.Key].Batches, *batchesByModel[spec.Key])
		}
	}

	metrics := make(map[string]returnModelMetrics, len(specs))
	for _, spec := range specs {
		metrics[spec.Key] = computeMetrics(aggregates[spec.Key])
	}
	return metrics, diagnostics
}

func predictFromParams(candidate hkipo.CandidateSnapshot, params hkipo.Params) prediction {
	p := hkipo.PredictReturnFromCandidateFeatures(candidate, params)
	return prediction{
		PredictedReturn: p.ExpectedReturnPct,
		PredictedEVHKD:  math.NaN(),
		Source:          p.Source,
	}
}

func priorOnlyParams(base hkipo.Params) hkipo.Params {
	params := base
	params.Config.ModelKind = hkipo.ModelKindMarketRegimeAlphaReturn
	params.Config.ReturnEnabledModules = []string{"market_regime_prior_v2_production"}
	params.Config.ReturnDisabledModules = []string{"ridge_residual_alpha", "alpha_overlay", "batch_rank", "break_tail"}
	params.Config.ReturnAlphaWeight = 0
	params.Config.ReturnAlphaClip = 0
	return params
}

func predictR39MarketStateAlpha(candidate hkipo.CandidateSnapshot, base hkipo.Params, samples []hkipo.CalibrationSample) prediction {
	basePred := hkipo.PredictReturnFromCandidateFeatures(candidate, base)
	phaseResiduals := residualsForBucket(samples, candidate, base, func(c hkipo.CandidateSnapshot) string { return ipoMarketPhase(c) })
	if len(phaseResiduals) >= marketStateMinBucketSamples {
		adj := clipAdjustment(trimmedMean(phaseResiduals)*shrinkFactor(len(phaseResiduals), 24), 0.18)
		return prediction{PredictedReturn: clipReturn(basePred.ExpectedReturnPct + adj), PredictedEVHKD: math.NaN(), Source: "r39_plus_market_state_alpha"}
	}
	stateResiduals := residualsForBucket(samples, candidate, base, func(c hkipo.CandidateSnapshot) string { return marketState(c) })
	adj := clipAdjustment(trimmedMean(stateResiduals)*shrinkFactor(len(stateResiduals), 28), 0.14)
	return prediction{PredictedReturn: clipReturn(basePred.ExpectedReturnPct + adj), PredictedEVHKD: math.NaN(), Source: "r39_plus_market_state_alpha"}
}

func predictR39StateResidualAlphaV2(candidate hkipo.CandidateSnapshot, base hkipo.Params, samples []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot) prediction {
	basePred := hkipo.PredictReturnFromCandidateFeatures(candidate, base)
	predictedReturn := basePred.ExpectedReturnPct

	hotDemandKey := marketState(candidate) + ":" + demandBucket(candidate.PublicSubscriptionMultiple)
	hotDemandResiduals := residualsForBucket(samples, candidate, base, func(c hkipo.CandidateSnapshot) string {
		return marketState(c) + ":" + demandBucket(c.PublicSubscriptionMultiple)
	})
	if marketState(candidate) == "hot" && len(hotDemandResiduals) >= marketStateMinBucketSamples {
		predictedReturn += clipAdjustment(trimmedMean(hotDemandResiduals)*shrinkFactor(len(hotDemandResiduals), 26), 0.10)
	}

	phaseSizeResiduals := residualsForBucket(samples, candidate, base, func(c hkipo.CandidateSnapshot) string {
		return ipoMarketPhase(c) + ":" + offerSizeBucket(c.OfferSizeHKD)
	})
	if (demandBucket(candidate.PublicSubscriptionMultiple) == "high" || demandBucket(candidate.PublicSubscriptionMultiple) == "extreme") && len(phaseSizeResiduals) >= marketStateMinBucketSamples {
		predictedReturn += clipAdjustment(trimmedMean(phaseSizeResiduals)*shrinkFactor(len(phaseSizeResiduals), 24), 0.08)
	}

	if demandBucket(candidate.PublicSubscriptionMultiple) == "extreme" {
		if candidate.SameBatchPublicSubscriptionRankPct <= 0.35 && candidate.RecentIPOBreakRate >= 0.18 {
			predictedReturn -= 0.05
		}
		if candidate.SameBatchPublicSubscriptionRankPct >= 0.75 && candidate.SponsorHistoryConfidence >= 0.35 {
			predictedReturn += 0.04
		}
		if candidate.PublicSubscriptionMultiple >= 2800 && candidate.MarginSubscriptionMultiple > 0 && candidate.MarginSubscriptionMultiple < 750 {
			predictedReturn -= 0.03
		}
	}
	if hotDemandKey == "hot:high" && candidate.SameBatchPublicSubscriptionRelative >= 1.20 {
		predictedReturn += 0.03
	}

	predictedReturn = clipReturn(predictedReturn)

	exposure := allocationExposureHKD(candidate)
	predictedEV := exposure * predictedReturn
	if len(batchCandidates) >= 2 && (marketState(candidate) == "hot" || demandBucket(candidate.PublicSubscriptionMultiple) == "extreme") {
		rankScore := batchRankScore(candidate, batchCandidates)
		evTilt := clipAdjustment(rankScore*0.16, 0.06)
		if candidate.SameBatchPublicSubscriptionRankPct >= 0.75 {
			evTilt += 0.02
		}
		if candidate.SameBatchPublicSubscriptionRankPct <= 0.30 && candidate.RecentIPOBreakRate >= 0.18 {
			evTilt -= 0.03
		}
		predictedEV *= 1 + evTilt
	}

	return prediction{
		PredictedReturn: predictedReturn,
		PredictedEVHKD:  predictedEV,
		Source:          "r39_plus_state_residual_alpha_v2",
	}
}

func predictR39HotExtremeRankAlphaV3(candidate hkipo.CandidateSnapshot, base hkipo.Params, samples []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot) prediction {
	basePred := hkipo.PredictReturnFromCandidateFeatures(candidate, base)
	predictedReturn := basePred.ExpectedReturnPct
	exposure := allocationExposureHKD(candidate)
	predictedEV := exposure * predictedReturn
	state := marketState(candidate)
	publicBucket := demandBucket(candidate.PublicSubscriptionMultiple)
	hotDemand := state == "hot" && (publicBucket == "high" || publicBucket == "extreme")
	if !hotDemand || len(batchCandidates) < 2 {
		return prediction{PredictedReturn: predictedReturn, PredictedEVHKD: predictedEV, Source: "r39_plus_hot_extreme_rank_alpha_v3"}
	}

	rankScore := batchRankScore(candidate, batchCandidates)
	evTilt := clipAdjustment(rankScore*0.42, 0.16)
	if candidate.SameBatchPublicSubscriptionRankPct >= 0.75 {
		evTilt += 0.07
	}
	if candidate.SameBatchPublicSubscriptionRankPct <= 0.35 {
		evTilt -= 0.09
	}
	if publicBucket == "extreme" && candidate.MarginSubscriptionMultiple > 0 && candidate.MarginSubscriptionMultiple < 750 {
		evTilt -= 0.08
	}
	if candidate.RecentIPOBreakRate >= 0.25 && candidate.SameBatchPublicSubscriptionRankPct < 0.60 {
		evTilt -= 0.06
	}
	if candidate.SponsorHistoryConfidence >= 0.35 && candidate.SponsorHistoryAlpha > 0.08 {
		evTilt += 0.04
	}
	if candidate.SponsorHistoryConfidence >= 0.35 && candidate.SponsorHistoryBreakRate >= 0.35 {
		evTilt -= 0.04
	}
	if len(residualsForBucket(samples, candidate, base, func(c hkipo.CandidateSnapshot) string {
		return marketState(c) + ":" + demandBucket(c.PublicSubscriptionMultiple)
	})) < marketStateMinBucketSamples {
		evTilt *= 0.60
	}

	predictedEV *= 1 + clipAdjustment(evTilt, 0.20)
	return prediction{PredictedReturn: predictedReturn, PredictedEVHKD: predictedEV, Source: "r39_plus_hot_extreme_rank_alpha_v3"}
}

func predictR39DemandDivergenceAlpha(candidate hkipo.CandidateSnapshot, base hkipo.Params, samples []hkipo.CalibrationSample) prediction {
	basePred := hkipo.PredictReturnFromCandidateFeatures(candidate, base)
	residuals := residualsForBucket(samples, candidate, base, func(c hkipo.CandidateSnapshot) string { return demandDivergenceBucket(c) })
	adj := clipAdjustment(trimmedMean(residuals)*shrinkFactor(len(residuals), 24), 0.16)
	return prediction{PredictedReturn: clipReturn(basePred.ExpectedReturnPct + adj), PredictedEVHKD: math.NaN(), Source: "r39_plus_demand_divergence_alpha"}
}

func predictR39SameBatchRankAlpha(candidate hkipo.CandidateSnapshot, base hkipo.Params, batchCandidates []hkipo.CandidateSnapshot) prediction {
	basePred := hkipo.PredictReturnFromCandidateFeatures(candidate, base)
	exposure := allocationExposureHKD(candidate)
	rankScore := batchRankScore(candidate, batchCandidates)
	predEV := exposure * basePred.ExpectedReturnPct * (1 + rankScore*0.18)
	if basePred.ExpectedReturnPct < 0 {
		predEV = exposure * basePred.ExpectedReturnPct * (1 - rankScore*0.10)
	}
	return prediction{PredictedReturn: basePred.ExpectedReturnPct, PredictedEVHKD: predEV, Source: "r39_plus_same_batch_rank_alpha"}
}

func predictR39BreakTailGuard(candidate hkipo.CandidateSnapshot, base hkipo.Params, samples []hkipo.CalibrationSample) prediction {
	basePred := hkipo.PredictReturnFromCandidateFeatures(candidate, base)
	breakResiduals := residualsForBucket(samples, candidate, base, func(c hkipo.CandidateSnapshot) string {
		return marketState(c) + ":" + demandBucket(c.PublicSubscriptionMultiple)
	})
	adj := 0.0
	if len(breakResiduals) >= breakTailMinBucketSamples {
		adj += clipAdjustment(trimmedMean(breakResiduals)*shrinkFactor(len(breakResiduals), 20), 0.10)
	}
	if candidate.RecentIPOBreakRate >= 0.45 {
		adj -= 0.05
	}
	if marketState(candidate) == "cold" {
		adj -= 0.03
	}
	if candidate.PublicSubscriptionMultiple >= 2800 && candidate.MarginSubscriptionMultiple < 750 {
		adj -= 0.04
	}
	return prediction{PredictedReturn: clipReturn(basePred.ExpectedReturnPct + clipAdjustment(adj, 0.18)), PredictedEVHKD: math.NaN(), Source: "r39_plus_break_tail_guard"}
}

func predictR39AlphaCombo(candidate hkipo.CandidateSnapshot, base hkipo.Params, samples []hkipo.CalibrationSample, batchCandidates []hkipo.CandidateSnapshot) prediction {
	market := predictR39MarketStateAlpha(candidate, base, samples)
	divergence := predictR39DemandDivergenceAlpha(candidate, base, samples)
	breakTail := predictR39BreakTailGuard(candidate, base, samples)
	batch := predictR39SameBatchRankAlpha(candidate, base, batchCandidates)

	predictedReturn := market.PredictedReturn
	predictedReturn += divergence.PredictedReturn - hkipo.PredictReturnFromCandidateFeatures(candidate, base).ExpectedReturnPct
	predictedReturn += breakTail.PredictedReturn - hkipo.PredictReturnFromCandidateFeatures(candidate, base).ExpectedReturnPct
	predictedReturn = clipReturn(predictedReturn)
	return prediction{PredictedReturn: predictedReturn, PredictedEVHKD: batch.PredictedEVHKD, Source: "r39_alpha_combo"}
}

func residualsForBucket(samples []hkipo.CalibrationSample, candidate hkipo.CandidateSnapshot, params hkipo.Params, bucketFn func(hkipo.CandidateSnapshot) string) []float64 {
	target := bucketFn(candidate)
	if target == "" {
		return nil
	}
	out := make([]float64, 0, len(samples))
	for _, sample := range samples {
		if bucketFn(sample.Candidate) != target {
			continue
		}
		pred := hkipo.PredictReturnFromCandidateFeatures(sample.Candidate, params)
		out = append(out, sample.Day1ReturnPct-pred.ExpectedReturnPct)
	}
	return out
}

func buildR39SegmentDiagnostics(rows []diagnosticRow) map[string][]segmentBucketSummary {
	return map[string][]segmentBucketSummary{
		"market_regime":                    summarizeSegments(rows, func(r diagnosticRow) string { return r.MarketState }, minSegmentSamples),
		"public_subscription_multiple":     summarizeSegments(rows, func(r diagnosticRow) string { return r.PublicBucket }, minSegmentSamples),
		"margin_subscription_multiple":     summarizeSegments(rows, func(r diagnosticRow) string { return r.MarginBucket }, minSegmentSamples),
		"offer_size_bucket":                summarizeSegments(rows, func(r diagnosticRow) string { return r.OfferSizeBucket }, minSegmentSamples),
		"mechanism_18c":                    summarizeSegments(rows, func(r diagnosticRow) string { return r.Mechanism }, minSegmentSamples),
		"sponsor":                          summarizeSegments(rows, func(r diagnosticRow) string { return r.Sponsor }, minSegmentSamples),
		"industry":                         summarizeSegments(rows, func(r diagnosticRow) string { return r.Industry }, minSegmentSamples),
		"same_batch_size":                  summarizeSegments(rows, func(r diagnosticRow) string { return batchSizeBucket(r.BatchSize) }, minSegmentSamples),
		"recent_ipo_market_phase":          summarizeSegments(rows, func(r diagnosticRow) string { return r.MarketPhase }, minSegmentSamples),
		"demand_divergence":                summarizeSegments(rows, func(r diagnosticRow) string { return r.Divergence }, minSegmentSamples),
		"listing_quarter":                  summarizeSegments(rows, func(r diagnosticRow) string { return r.Quarter }, minSegmentSamples),
	}
}

func summarizeSegments(rows []diagnosticRow, keyFn func(diagnosticRow) string, minCount int) []segmentBucketSummary {
	if len(rows) == 0 {
		return nil
	}
	actuals := make([]float64, len(rows))
	for i, row := range rows {
		actuals[i] = row.ModelRow.ActualReturn
	}
	topThreshold := quantile(actuals, 0.90)

	buckets := map[string][]diagnosticRow{}
	for _, row := range rows {
		key := normalizeBucketLabel(keyFn(row))
		if key == "" {
			key = "unknown"
		}
		buckets[key] = append(buckets[key], row)
	}
	out := make([]segmentBucketSummary, 0, len(buckets))
	for key, bucketRows := range buckets {
		if len(bucketRows) < minCount {
			continue
		}
		var absSum, biasSum float64
		var overLoss, topMiss, lossCount, lossAvoid int
		for _, row := range bucketRows {
			err := row.ModelRow.PredictedReturn - row.ModelRow.ActualReturn
			absSum += math.Abs(err)
			biasSum += err
			if row.ModelRow.ActualReturn < 0 {
				lossCount++
				if row.ModelRow.PredictedEVHKD <= 0 {
					lossAvoid++
				}
				if row.ModelRow.PredictedReturn >= 0 {
					overLoss++
				}
			}
			if row.ModelRow.ActualReturn >= topThreshold && row.ModelRow.PredictedReturn < row.ModelRow.ActualReturn {
				topMiss++
			}
		}
		out = append(out, segmentBucketSummary{
			Bucket:               key,
			Count:                len(bucketRows),
			ReturnMAE:            absSum / float64(len(bucketRows)),
			Bias:                 biasSum / float64(len(bucketRows)),
			OverestimateLossRate: safeRatio(float64(overLoss), float64(maxInt(1, lossCount))),
			MissTopTailRate:      safeRatio(float64(topMiss), float64(len(bucketRows))),
			LossAvoidanceRate:    safeRatio(float64(lossAvoid), float64(maxInt(1, lossCount))),
		})
	}
	sort.SliceStable(out, func(i, j int) bool {
		if out[i].ReturnMAE == out[j].ReturnMAE {
			return out[i].Count > out[j].Count
		}
		return out[i].ReturnMAE > out[j].ReturnMAE
	})
	if len(out) > topSegmentCount {
		out = out[:topSegmentCount]
	}
	return out
}

func buildR39IssueSummary(rows []diagnosticRow) r39IssueSummary {
	if len(rows) == 0 {
		return r39IssueSummary{}
	}
	actuals := make([]float64, len(rows))
	for i, row := range rows {
		actuals[i] = row.ModelRow.ActualReturn
	}
	topThreshold := quantile(actuals, 0.90)

	var overLoss, underTop, coldBreak, extremeMisjudge, divergenceBreak int
	batchGroups := map[int64][]diagnosticRow{}
	for _, row := range rows {
		batchGroups[row.ModelRow.DecisionMS] = append(batchGroups[row.ModelRow.DecisionMS], row)
		if row.ModelRow.ActualReturn < 0 && row.ModelRow.PredictedReturn >= 0 {
			overLoss++
		}
		if row.ModelRow.ActualReturn >= topThreshold && row.ModelRow.PredictedReturn < row.ModelRow.ActualReturn {
			underTop++
		}
		if row.MarketState == "cold" && row.ModelRow.ActualReturn < 0 && row.ModelRow.PredictedReturn >= 0 {
			coldBreak++
		}
		if row.PublicBucket == "extreme" && ((row.ModelRow.ActualReturn < 0 && row.ModelRow.PredictedReturn >= 0) || (row.ModelRow.ActualReturn > 0.50 && row.ModelRow.PredictedReturn < 0.15)) {
			extremeMisjudge++
		}
		if (row.Divergence == "public_hot_margin_weak" || row.Divergence == "margin_hot_public_weak") && row.ModelRow.ActualReturn < 0 && row.ModelRow.PredictedReturn >= 0 {
			divergenceBreak++
		}
	}
	top1Miss := 0
	for _, bucket := range batchGroups {
		if len(bucket) < 2 {
			continue
		}
		predTop := topRowIndex(bucket, func(r diagnosticRow) float64 { return r.ModelRow.PredictedEVHKD })
		actTop := topRowIndex(bucket, func(r diagnosticRow) float64 { return r.ModelRow.ActualEVHKD })
		if predTop != actTop {
			top1Miss++
		}
	}
	return r39IssueSummary{
		OverestimateToLossCount:     overLoss,
		OverestimateToLossRate:      safeRatio(float64(overLoss), float64(len(rows))),
		UnderestimateBigWinnerCount: underTop,
		UnderestimateBigWinnerRate:  safeRatio(float64(underTop), float64(len(rows))),
		SameBatchTop1MissCount:      top1Miss,
		SameBatchTop1MissRate:       safeRatio(float64(top1Miss), float64(len(batchGroups))),
		ColdBreakFailureCount:       coldBreak,
		ColdBreakFailureRate:        safeRatio(float64(coldBreak), float64(len(rows))),
		ExtremeDemandMisjudgeCount:  extremeMisjudge,
		ExtremeDemandMisjudgeRate:   safeRatio(float64(extremeMisjudge), float64(len(rows))),
		DivergenceBreakFailureCount: divergenceBreak,
		DivergenceBreakFailureRate:  safeRatio(float64(divergenceBreak), float64(len(rows))),
	}
}

func promotionGuardAgainst(base, candidate returnModelMetrics) promotionGuard {
	reasons := make([]string, 0)
	if improvementPctSafe(base.TopKEVHitRate, candidate.TopKEVHitRate) < 5 {
		reasons = append(reasons, "top_k_ev_hit_rate_lift_below_5pct")
	}
	if improvementPctSafe(base.EVRankCorrelation, candidate.EVRankCorrelation) < 20 {
		reasons = append(reasons, "ev_rank_correlation_lift_below_20pct")
	}
	if candidate.LossIPOAvoidanceRate+1e-9 < base.LossIPOAvoidanceRate {
		reasons = append(reasons, "loss_ipo_avoidance_rate_below_base")
	}
	if candidate.ExpectedNetProfitErrorHKD > base.ExpectedNetProfitErrorHKD {
		reasons = append(reasons, "expected_net_profit_error_hkd_worse_than_base")
	}
	if candidate.DirectionAccuracy+0.02 < base.DirectionAccuracy {
		reasons = append(reasons, "direction_accuracy_more_than_2ppt_below_base")
	}
	if candidate.ReturnMAE > base.ReturnMAE*1.02 {
		reasons = append(reasons, "mae_worse_than_base_by_more_than_2pct")
	}
	return promotionGuard{Pass: len(reasons) == 0, Reasons: reasons}
}

func isAlphaChallenger(key string) bool {
	switch key {
	case modelR39MarketStateAlpha, modelR39StateResidualV2, modelR39HotExtremeRankV3, modelR39DemandDivergence, modelR39SameBatchRank, modelR39BreakTailGuard, modelR39AlphaCombo:
		return true
	default:
		return false
	}
}

func challengerRankScore(result challengerResult) float64 {
	score := result.TopKLiftPct*3 + result.EVLiftPct*2 + result.LossAvoidLift*100
	if result.VsR39Guard.Pass {
		score += 1000
	}
	if result.VsPriorGuard.Pass {
		score += 500
	}
	score -= result.Metrics.ReturnMAE * 100
	return score
}

func chooseNextAlphaDirection(challengers []challengerResult, segments map[string][]segmentBucketSummary, issues r39IssueSummary) string {
	if len(challengers) > 0 {
		best := challengers[0]
		switch best.ModelKey {
		case modelR39MarketStateAlpha:
			return "market_state_alpha"
		case modelR39StateResidualV2:
			return "state_residual_alpha_v2"
		case modelR39HotExtremeRankV3:
			return "hot_extreme_rank_alpha_v3"
		case modelR39DemandDivergence:
			return "demand_divergence_alpha"
		case modelR39SameBatchRank:
			return "same_batch_rank_alpha"
		case modelR39BreakTailGuard:
			return "break_tail_guard"
		case modelR39AlphaCombo:
			return "alpha_combo"
		}
	}
	if issues.ColdBreakFailureRate >= 0.10 {
		return "market_state_alpha"
	}
	if issues.DivergenceBreakFailureRate >= 0.05 {
		return "demand_divergence_alpha"
	}
	if issues.SameBatchTop1MissRate >= 0.30 {
		return "same_batch_rank_alpha"
	}
	if worstSegment(segments["market_regime"]).Bucket == "cold" {
		return "market_state_alpha"
	}
	return "demand_divergence_alpha"
}

func worstSegment(segments []segmentBucketSummary) segmentBucketSummary {
	if len(segments) == 0 {
		return segmentBucketSummary{}
	}
	return segments[0]
}

func loadAppConfig(path string) (*appConfig, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("read config: %w", err)
	}
	var cfg appConfig
	if err := yaml.Unmarshal([]byte(os.ExpandEnv(string(raw))), &cfg); err != nil {
		return nil, fmt.Errorf("unmarshal config: %w", err)
	}
	if strings.TrimSpace(cfg.Database.DSN) == "" {
		cfg.Database.DSN = os.Getenv("DATABASE_DSN")
	}
	if strings.TrimSpace(cfg.Database.SSLMode) == "" {
		cfg.Database.SSLMode = "disable"
	}
	return &cfg, nil
}

func openReadOnlyDB(dsn string) (*gorm.DB, *sql.DB, error) {
	gormDB, err := gorm.Open(postgres.Open(dsn), &gorm.Config{})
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

func parseGeneID(raw string) (uint, error) {
	raw = strings.TrimSpace(strings.TrimPrefix(raw, "gene:"))
	id, err := strconv.ParseUint(raw, 10, 64)
	if err != nil || id == 0 {
		return 0, fmt.Errorf("invalid gene id %q", raw)
	}
	return uint(id), nil
}

func loadReturnGeneByID(db *gorm.DB, id uint) (store.GeneRecord, error) {
	var gene store.GeneRecord
	if err := db.Where("id = ? AND strategy_id = ? AND model_type = ?", id, targetStrategyID, modelTypeReturn).First(&gene).Error; err != nil {
		return store.GeneRecord{}, err
	}
	return gene, nil
}

func loadChampionReturnGene(db *gorm.DB) (*store.GeneRecord, error) {
	var gene store.GeneRecord
	err := db.Where("strategy_id = ? AND model_type = ? AND role = ?", targetStrategyID, modelTypeReturn, store.GeneRoleChampion).
		Order("activated_at DESC, id DESC").
		First(&gene).Error
	if err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return nil, nil
		}
		return nil, err
	}
	return &gene, nil
}

func loadLatestReturnChallengerGene(db *gorm.DB) (*store.GeneRecord, error) {
	var gene store.GeneRecord
	err := db.Where("strategy_id = ? AND model_type = ? AND role = ?", targetStrategyID, modelTypeReturn, store.GeneRoleChallenger).
		Order("activated_at DESC, id DESC").
		First(&gene).Error
	if err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return nil, nil
		}
		return nil, err
	}
	return &gene, nil
}

func loadOptionalReturnGene(db *gorm.DB, id uint) (*store.GeneRecord, error) {
	gene, err := loadReturnGeneByID(db, id)
	if err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return nil, nil
		}
		return nil, err
	}
	return &gene, nil
}

func loadRecentReturnGenes(db *gorm.DB, limit int) ([]store.GeneRecord, error) {
	var genes []store.GeneRecord
	err := db.Where("strategy_id = ? AND model_type = ?", targetStrategyID, modelTypeReturn).
		Order("CASE WHEN role = 'champion' THEN 0 WHEN role = 'challenger' THEN 1 ELSE 2 END, activated_at DESC, id DESC").
		Limit(limit).
		Find(&genes).Error
	return genes, err
}

func pickReferenceReturnGene(genes []store.GeneRecord, targetID uint) *store.GeneRecord {
	for _, gene := range genes {
		if gene.ID == targetID {
			continue
		}
		params, err := hkipo.DecodeParams(gene.ParamPack)
		if err != nil {
			continue
		}
		if strings.Contains(params.Config.ReturnModelVersion, "MODEL_20") || params.Config.ModelKind == hkipo.ModelKindMarketRegimeAlphaReturn {
			clone := gene
			return &clone
		}
	}
	return nil
}

func decodeGeneParamsOrDefault(gene *store.GeneRecord) hkipo.Params {
	if gene == nil {
		return hkipo.DefaultParams()
	}
	params, err := hkipo.DecodeParams(gene.ParamPack)
	if err != nil {
		return hkipo.DefaultParams()
	}
	return params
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

func geneSummaryFromGene(gene store.GeneRecord) geneSummary {
	params, _ := hkipo.DecodeParams(gene.ParamPack)
	return geneSummary{
		ID:                 gene.ID,
		DisplayID:          fmt.Sprintf("R%d", gene.ID),
		Role:               gene.Role,
		ActivatedAt:        gene.ActivatedAt,
		CreatedAt:          gene.CreatedAt,
		ReturnModelVersion: params.Config.ReturnModelVersion,
		SourceModels:       gene.SourceModels,
		Report:             decodeCalibrationReport(gene.WindowScores),
	}
}

func geneSummaryPtr(gene *store.GeneRecord) *geneSummary {
	if gene == nil {
		return nil
	}
	summary := geneSummaryFromGene(*gene)
	return &summary
}

func summarizeGenes(genes []store.GeneRecord) []geneSummary {
	out := make([]geneSummary, 0, len(genes))
	for _, gene := range genes {
		out = append(out, geneSummaryFromGene(gene))
	}
	return out
}

func loadEvents(path string) ([]returnEvent, error) {
	file, err := os.Open(path)
	if err != nil {
		return nil, fmt.Errorf("open events file %q: %w", path, err)
	}
	defer file.Close()
	var payload eventFile
	if err := json.NewDecoder(file).Decode(&payload); err != nil {
		return nil, fmt.Errorf("decode events file: %w", err)
	}
	out := make([]returnEvent, 0, len(payload.Events))
	for _, event := range payload.Events {
		if strings.TrimSpace(event.Candidate.StockCode) == "" {
			continue
		}
		event.Candidate.StockCode = normalizeCode(event.Candidate.StockCode)
		event.Candidate.Sponsors = event.Sponsors
		out = append(out, event)
	}
	sort.SliceStable(out, func(i, j int) bool {
		if eventAsOfMS(out[i]) == eventAsOfMS(out[j]) {
			if out[i].DecisionMS == out[j].DecisionMS {
				return out[i].Candidate.StockCode < out[j].Candidate.StockCode
			}
			return out[i].DecisionMS < out[j].DecisionMS
		}
		return eventAsOfMS(out[i]) < eventAsOfMS(out[j])
	})
	return out, nil
}

func loadAllocationSamples(path string) ([]hkipo.AllocationCalibrationSample, error) {
	file, err := os.Open(path)
	if err != nil {
		if os.IsNotExist(err) {
			return nil, nil
		}
		return nil, fmt.Errorf("open allocation TSV %q: %w", path, err)
	}
	defer file.Close()
	results, _, err := hkipo.ParseAllocationLadderResultsTSV(file)
	if err != nil {
		return nil, fmt.Errorf("parse allocation TSV: %w", err)
	}
	return hkipo.BuildAllocationCalibrationSamplesFromLadders(results), nil
}

func toCalibrationSamples(events []returnEvent) []hkipo.CalibrationSample {
	out := make([]hkipo.CalibrationSample, 0, len(events))
	for _, event := range events {
		candidate := event.Candidate
		candidate.Sponsors = event.Sponsors
		out = append(out, hkipo.CalibrationSample{
			DecisionMS:     event.DecisionMS,
			Candidate:      candidate,
			Day1ReturnPct:  event.ActualExitReturnPct,
			Week1ReturnPct: event.ActualWeek1ReturnPct,
		})
	}
	return out
}

func groupBatches(events []returnEvent) []batch {
	byDecision := map[int64][]returnEvent{}
	order := make([]int64, 0)
	for _, event := range events {
		if _, ok := byDecision[event.DecisionMS]; !ok {
			order = append(order, event.DecisionMS)
		}
		byDecision[event.DecisionMS] = append(byDecision[event.DecisionMS], event)
	}
	sort.Slice(order, func(i, j int) bool { return order[i] < order[j] })
	out := make([]batch, 0, len(order))
	for _, decisionMS := range order {
		group := byDecision[decisionMS]
		asOf := eventAsOfMS(group[0])
		for _, event := range group[1:] {
			if current := eventAsOfMS(event); current < asOf {
				asOf = current
			}
		}
		sort.SliceStable(group, func(i, j int) bool { return group[i].Candidate.StockCode < group[j].Candidate.StockCode })
		out = append(out, batch{DecisionMS: decisionMS, AsOfMS: asOf, Events: group})
	}
	return out
}

func trainingEventsForBatch(events []returnEvent, target batch, mode string) []returnEvent {
	batchCodes := map[string]struct{}{}
	for _, event := range target.Events {
		batchCodes[normalizeCode(event.Candidate.StockCode)] = struct{}{}
	}
	out := make([]returnEvent, 0, len(events))
	for _, event := range events {
		if _, ok := batchCodes[normalizeCode(event.Candidate.StockCode)]; ok {
			continue
		}
		if mode == "walk_forward" && eventAsOfMS(event) >= target.AsOfMS {
			continue
		}
		out = append(out, event)
	}
	return out
}

func allocationExposureHKD(candidate hkipo.CandidateSnapshot) float64 {
	applicationAmount := candidate.OfferPriceHKD * float64(candidate.BoardLotSize)
	if applicationAmount <= 0 {
		return 0
	}
	allocation := hkipo.EstimateAllocationForCandidate(candidate, applicationAmount)
	return allocation.ExpectedAllocatedAmountHKD
}

func makeModelRow(decisionMS, listingMS int64, stockCode string, pred prediction, actualReturn, exposure, fixedFee, tradingFee float64) modelRow {
	predEV := pred.PredictedEVHKD
	if math.IsNaN(predEV) {
		predEV = exposure * pred.PredictedReturn
	}
	actualEV := exposure * actualReturn
	return modelRow{
		DecisionMS:      decisionMS,
		ListingMS:       listingMS,
		StockCode:       stockCode,
		PredictedReturn: pred.PredictedReturn,
		ActualReturn:    actualReturn,
		PredictedEVHKD:  predEV,
		ActualEVHKD:     actualEV,
		PredictedNetHKD: predEV - fixedFee - tradingFee,
		ActualNetHKD:    actualEV - fixedFee - tradingFee,
	}
}

func computeMetrics(agg *modelAggregate) returnModelMetrics {
	rows := agg.Rows
	if len(rows) == 0 {
		return returnModelMetrics{}
	}
	actuals := make([]float64, len(rows))
	for i, row := range rows {
		actuals[i] = row.ActualReturn
	}

	var absSum, sqSum, predSum, actSum, netErrSum float64
	var directionOK, lossCount, lossAvoid int
	for _, row := range rows {
		err := row.PredictedReturn - row.ActualReturn
		absSum += math.Abs(err)
		sqSum += err * err
		predSum += row.PredictedReturn
		actSum += row.ActualReturn
		netErrSum += math.Abs(row.PredictedNetHKD - row.ActualNetHKD)
		if (row.PredictedReturn >= 0) == (row.ActualReturn >= 0) {
			directionOK++
		}
		if row.ActualEVHKD < 0 {
			lossCount++
			if row.PredictedEVHKD <= 0 {
				lossAvoid++
			}
		}
	}

	return returnModelMetrics{
		Count:                     len(rows),
		ReturnMAE:                 absSum / float64(len(rows)),
		ReturnRMSE:                math.Sqrt(sqSum / float64(len(rows))),
		DirectionAccuracy:         float64(directionOK) / float64(len(rows)),
		EVRankCorrelation:         averageSpearman(agg.Batches),
		TopKEVHitRate:             averageTopKHitRate(agg.Batches),
		LossIPOAvoidanceRate:      safeRatio(float64(lossAvoid), float64(maxInt(1, lossCount))),
		ExpectedNetProfitErrorHKD: netErrSum / float64(len(rows)),
		SameBatchBestPickRate:     averageSameBatchBestPickRate(agg.Batches),
		SameBatchLossAvoidance:    averageSameBatchLossAvoidance(agg.Batches),
		PairwiseAccuracy:          averagePairwiseAccuracy(agg.Batches),
		MeanPredictedReturn:       predSum / float64(len(rows)),
		MeanActualReturn:          actSum / float64(len(rows)),
	}
}

func averageTopKHitRate(batches []modelBatch) float64 {
	var sum float64
	var count int
	for _, batch := range batches {
		n := len(batch.StockCodes)
		if n < 2 {
			continue
		}
		k := int(math.Ceil(float64(n) * defaultTopKFraction))
		if k < 1 {
			k = 1
		}
		predTop := topKIndexes(batch.PredictedEVs, k)
		actTop := topKIndexes(batch.ActualEVs, k)
		hit := 0
		for index := range predTop {
			if actTop[index] {
				hit++
			}
		}
		sum += float64(hit) / float64(k)
		count++
	}
	return safeRatio(sum, float64(count))
}

func averageSameBatchBestPickRate(batches []modelBatch) float64 {
	var hits, count int
	for _, batch := range batches {
		if len(batch.StockCodes) < 2 {
			continue
		}
		predTop := topKIndexes(batch.PredictedEVs, 1)
		actTop := topKIndexes(batch.ActualEVs, 1)
		for index := range predTop {
			if actTop[index] {
				hits++
			}
			break
		}
		count++
	}
	return safeRatio(float64(hits), float64(count))
}

func averageSameBatchLossAvoidance(batches []modelBatch) float64 {
	var sum float64
	var count int
	for _, batch := range batches {
		n := len(batch.StockCodes)
		if n < 2 {
			continue
		}
		k := int(math.Ceil(float64(n) * defaultTopKFraction))
		if k < 1 {
			k = 1
		}
		predTop := topKIndexes(batch.PredictedEVs, k)
		nonLoss := 0
		for index := range predTop {
			if batch.ActualEVs[index] >= 0 {
				nonLoss++
			}
		}
		sum += float64(nonLoss) / float64(k)
		count++
	}
	return safeRatio(sum, float64(count))
}

func averagePairwiseAccuracy(batches []modelBatch) float64 {
	var correct, total int
	for _, batch := range batches {
		n := len(batch.StockCodes)
		for i := 0; i < n; i++ {
			for j := i + 1; j < n; j++ {
				actualDelta := batch.ActualEVs[i] - batch.ActualEVs[j]
				predDelta := batch.PredictedEVs[i] - batch.PredictedEVs[j]
				if actualDelta == 0 || predDelta == 0 {
					continue
				}
				total++
				if (actualDelta > 0) == (predDelta > 0) {
					correct++
				}
			}
		}
	}
	return safeRatio(float64(correct), float64(total))
}

func averageSpearman(batches []modelBatch) float64 {
	var sum float64
	var count int
	for _, batch := range batches {
		if len(batch.StockCodes) < 2 {
			continue
		}
		sum += spearman(batch.PredictedEVs, batch.ActualEVs)
		count++
	}
	return safeRatio(sum, float64(count))
}

func topKIndexes(values []float64, k int) map[int]bool {
	indexes := make([]int, len(values))
	for i := range values {
		indexes[i] = i
	}
	sort.SliceStable(indexes, func(i, j int) bool { return values[indexes[i]] > values[indexes[j]] })
	out := make(map[int]bool, k)
	for i := 0; i < len(indexes) && i < k; i++ {
		out[indexes[i]] = true
	}
	return out
}

func topRowIndex(rows []diagnosticRow, valueFn func(diagnosticRow) float64) int {
	best := 0
	bestValue := valueFn(rows[0])
	for i := 1; i < len(rows); i++ {
		if value := valueFn(rows[i]); value > bestValue {
			best = i
			bestValue = value
		}
	}
	return best
}

func spearman(a, b []float64) float64 {
	if len(a) != len(b) || len(a) < 2 {
		return 0
	}
	ra := ranks(a)
	rb := ranks(b)
	var meanA, meanB float64
	for i := range ra {
		meanA += ra[i]
		meanB += rb[i]
	}
	meanA /= float64(len(ra))
	meanB /= float64(len(rb))
	var cov, varA, varB float64
	for i := range ra {
		da := ra[i] - meanA
		db := rb[i] - meanB
		cov += da * db
		varA += da * da
		varB += db * db
	}
	if varA == 0 || varB == 0 {
		return 0
	}
	return cov / math.Sqrt(varA*varB)
}

func ranks(values []float64) []float64 {
	type pair struct {
		index int
		value float64
	}
	pairs := make([]pair, len(values))
	for i, value := range values {
		pairs[i] = pair{index: i, value: value}
	}
	sort.SliceStable(pairs, func(i, j int) bool { return pairs[i].value < pairs[j].value })
	out := make([]float64, len(values))
	for rank, pair := range pairs {
		out[pair.index] = float64(rank + 1)
	}
	return out
}

func batchRankScore(candidate hkipo.CandidateSnapshot, batchCandidates []hkipo.CandidateSnapshot) float64 {
	if len(batchCandidates) < 2 {
		return 0
	}
	publicRank := percentileRank(candidate.PublicSubscriptionMultiple, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.PublicSubscriptionMultiple })
	marginRank := percentileRank(candidate.MarginSubscriptionMultiple, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.MarginSubscriptionMultiple })
	sizeRank := percentileRank(-safeLog1p(candidate.OfferSizeHKD), batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return -safeLog1p(c.OfferSizeHKD) })
	sponsorRank := percentileRank(candidate.SponsorScore, batchCandidates, func(c hkipo.CandidateSnapshot) float64 { return c.SponsorScore })
	return 0.45*publicRank + 0.25*marginRank + 0.20*sizeRank + 0.10*sponsorRank - 0.50
}

func percentileRank(value float64, candidates []hkipo.CandidateSnapshot, valueFn func(hkipo.CandidateSnapshot) float64) float64 {
	if len(candidates) <= 1 {
		return 0.5
	}
	less := 0
	total := 0
	for _, candidate := range candidates {
		other := valueFn(candidate)
		if math.IsNaN(other) || math.IsInf(other, 0) {
			continue
		}
		total++
		if other < value {
			less++
		}
	}
	if total <= 1 {
		return 0.5
	}
	return float64(less) / float64(total-1)
}

func marketState(candidate hkipo.CandidateSnapshot) string {
	if candidate.RecentIPOAvgReturn >= 0.20 || candidate.RecentIPOMomentum >= 0.10 {
		return "hot"
	}
	if candidate.RecentIPOAvgReturn <= -0.05 || candidate.RecentIPOBreakRate >= 0.45 || candidate.RecentIPOMomentum <= -0.05 {
		return "cold"
	}
	return "neutral"
}

func ipoMarketPhase(candidate hkipo.CandidateSnapshot) string {
	state := marketState(candidate)
	switch {
	case state == "hot" && candidate.RecentIPOAvgReturn >= 0.35:
		return "hot_top_tail"
	case state == "cold" && candidate.RecentIPOBreakRate >= 0.45:
		return "cold_break_cluster"
	default:
		return state
	}
}

func demandBucket(multiple float64) string {
	switch {
	case multiple >= 2800:
		return "extreme"
	case multiple >= 750:
		return "high"
	case multiple >= 140:
		return "mid"
	case multiple > 0:
		return "low"
	default:
		return "unknown"
	}
}

func offerSizeBucket(offerSizeHKD float64) string {
	switch {
	case offerSizeHKD >= 5_000_000_000:
		return "large"
	case offerSizeHKD >= 500_000_000:
		return "medium"
	default:
		return "small"
	}
}

func mechanismBucket(candidate hkipo.CandidateSnapshot) string {
	if candidate.IsSpecialist18C {
		return "specialist_18c"
	}
	switch strings.ToLower(strings.TrimSpace(candidate.AllocationMechanism)) {
	case "mechanism_b":
		return "mechanism_b"
	case "mechanism_a":
		return "mechanism_a"
	default:
		return "unknown"
	}
}

func primarySponsor(raw string) string {
	if strings.TrimSpace(raw) == "" {
		return "unknown"
	}
	parts := strings.FieldsFunc(raw, func(r rune) bool {
		return r == ',' || r == ';' || r == '/' || r == '|'
	})
	if len(parts) == 0 {
		return normalizeBucketLabel(raw)
	}
	return normalizeBucketLabel(parts[0])
}

func demandDivergenceBucket(candidate hkipo.CandidateSnapshot) string {
	public := demandBucket(candidate.PublicSubscriptionMultiple)
	margin := demandBucket(candidate.MarginSubscriptionMultiple)
	switch {
	case public == "extreme" && (margin == "low" || margin == "mid"):
		return "public_hot_margin_weak"
	case (public == "low" || public == "mid") && (margin == "high" || margin == "extreme"):
		return "margin_hot_public_weak"
	case public == "extreme" && margin == "extreme":
		return "both_extreme"
	case public == "low" && margin == "low":
		return "both_cold"
	default:
		return public + "_" + margin
	}
}

func batchSizeBucket(size int) string {
	switch {
	case size <= 1:
		return "solo"
	case size == 2:
		return "pair"
	case size <= 4:
		return "3_to_4"
	default:
		return "5_plus"
	}
}

func listingQuarterRegime(t time.Time) string {
	if t.IsZero() {
		return "unknown"
	}
	month := int(t.Month())
	quarter := (month-1)/3 + 1
	return fmt.Sprintf("%04dQ%d", t.Year(), quarter)
}

func trimmedMean(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sorted := append([]float64(nil), values...)
	sort.Float64s(sorted)
	if len(sorted) < 5 {
		return mean(sorted)
	}
	trim := int(math.Floor(float64(len(sorted)) * 0.10))
	if trim*2 >= len(sorted) {
		return mean(sorted)
	}
	return mean(sorted[trim : len(sorted)-trim])
}

func mean(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sum := 0.0
	for _, value := range values {
		sum += value
	}
	return sum / float64(len(values))
}

func quantile(values []float64, q float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sorted := append([]float64(nil), values...)
	sort.Float64s(sorted)
	if len(sorted) == 1 {
		return sorted[0]
	}
	q = math.Max(0, math.Min(1, q))
	pos := q * float64(len(sorted)-1)
	lo := int(math.Floor(pos))
	hi := int(math.Ceil(pos))
	if lo == hi {
		return sorted[lo]
	}
	weight := pos - float64(lo)
	return sorted[lo]*(1-weight) + sorted[hi]*weight
}

func clipReturn(v float64) float64 {
	if v < -1.5 {
		return -1.5
	}
	if v > 2.5 {
		return 2.5
	}
	return v
}

func clipAdjustment(v, maxAbs float64) float64 {
	if v > maxAbs {
		return maxAbs
	}
	if v < -maxAbs {
		return -maxAbs
	}
	return v
}

func shrinkFactor(count, target int) float64 {
	if count <= 0 || target <= 0 {
		return 0
	}
	return math.Min(1, float64(count)/float64(target))
}

func eventAsOfMS(event returnEvent) int64 {
	if event.ListingMS > 0 {
		return event.ListingMS
	}
	if event.DecisionMS > 0 {
		return event.DecisionMS
	}
	return event.DataAsOfMS
}

func msToTime(ms int64) time.Time {
	if ms <= 0 {
		return time.Time{}
	}
	return time.UnixMilli(ms).UTC()
}

func safeLog1p(v float64) float64 {
	if v <= 0 {
		return 0
	}
	return math.Log1p(v)
}

func normalizeCode(code string) string {
	return strings.ToUpper(strings.TrimSpace(code))
}

func normalizeBucketLabel(value string) string {
	value = strings.TrimSpace(strings.ToLower(value))
	if value == "" {
		return "unknown"
	}
	value = strings.ReplaceAll(value, " ", "_")
	return value
}

func improvementPctSafe(base, candidate float64) float64 {
	if base == 0 {
		if candidate > 0 {
			return 100
		}
		if candidate < 0 {
			return -100
		}
		return 0
	}
	return (candidate - base) / math.Abs(base) * 100
}

func safeRatio(num, den float64) float64 {
	if den == 0 {
		return 0
	}
	return num / den
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}

func writeFile(path string, raw []byte) error {
	if err := os.MkdirAll(dir(path), 0o755); err != nil {
		return err
	}
	return os.WriteFile(path, raw, 0o644)
}

func dir(path string) string {
	index := strings.LastIndex(path, "/")
	if index == -1 {
		return "."
	}
	return path[:index]
}

func renderMarkdown(report analysisReport) string {
	var b strings.Builder
	b.WriteString("# R39 Return Model Analysis\n\n")
	b.WriteString("## Code Path\n\n")
	for _, line := range report.CodePath {
		b.WriteString("- " + line + "\n")
	}
	b.WriteString("\n## Target\n\n")
	b.WriteString(fmt.Sprintf("- target: %s\n", report.TargetGene.DisplayID))
	b.WriteString(fmt.Sprintf("- role: %s\n", report.TargetGene.Role))
	b.WriteString(fmt.Sprintf("- return_model_version: %s\n", report.TargetGene.ReturnModelVersion))
	b.WriteString(fmt.Sprintf("- leakage_guard_pass: %t\n", report.LeakageGuardPass))
	if report.R39WindowScores != nil {
		b.WriteString(fmt.Sprintf("- stored_window_sample_count: %d\n", report.R39WindowScores.SampleCount))
		b.WriteString(fmt.Sprintf("- stored_test_rmse: %.4f\n", report.R39WindowScores.TestRMSE))
	}

	b.WriteString("\n## Core Metrics\n\n")
	keys := []string{modelR39Baseline, modelCurrentProduction, modelPriorV2, modelHeuristicBaseline, modelRecentReference, modelRecentChallenger, modelLegacy20}
	b.WriteString("| model | mae | direction | ev_rank | top_k | loss_avoid | net_err_hkd |\n")
	b.WriteString("| --- | ---: | ---: | ---: | ---: | ---: | ---: |\n")
	for _, key := range keys {
		metrics, ok := report.ComparatorMetrics[key]
		if !ok || metrics.Count == 0 {
			continue
		}
		b.WriteString(fmt.Sprintf("| %s | %.4f | %.4f | %.4f | %.4f | %.4f | %.2f |\n",
			key,
			metrics.ReturnMAE,
			metrics.DirectionAccuracy,
			metrics.EVRankCorrelation,
			metrics.TopKEVHitRate,
			metrics.LossIPOAvoidanceRate,
			metrics.ExpectedNetProfitErrorHKD,
		))
	}

	b.WriteString("\n## Error Diagnosis\n\n")
	b.WriteString(fmt.Sprintf("- overestimate_to_loss_rate: %.2f%%\n", report.R39IssueSummary.OverestimateToLossRate*100))
	b.WriteString(fmt.Sprintf("- underestimate_big_winner_rate: %.2f%%\n", report.R39IssueSummary.UnderestimateBigWinnerRate*100))
	b.WriteString(fmt.Sprintf("- same_batch_top1_miss_rate: %.2f%%\n", report.R39IssueSummary.SameBatchTop1MissRate*100))
	b.WriteString(fmt.Sprintf("- cold_break_failure_rate: %.2f%%\n", report.R39IssueSummary.ColdBreakFailureRate*100))
	b.WriteString(fmt.Sprintf("- extreme_demand_misjudge_rate: %.2f%%\n", report.R39IssueSummary.ExtremeDemandMisjudgeRate*100))
	b.WriteString(fmt.Sprintf("- divergence_break_failure_rate: %.2f%%\n", report.R39IssueSummary.DivergenceBreakFailureRate*100))

	b.WriteString("\n## Segment Highlights\n\n")
	for _, name := range []string{"market_regime", "demand_divergence", "public_subscription_multiple", "same_batch_size"} {
		segments := report.R39SegmentDiagnostics[name]
		if len(segments) == 0 {
			continue
		}
		b.WriteString(fmt.Sprintf("### %s\n\n", name))
		b.WriteString("| bucket | count | mae | bias | over_loss | miss_top | loss_avoid |\n")
		b.WriteString("| --- | ---: | ---: | ---: | ---: | ---: | ---: |\n")
		for _, segment := range segments {
			b.WriteString(fmt.Sprintf("| %s | %d | %.4f | %.4f | %.2f%% | %.2f%% | %.2f%% |\n",
				segment.Bucket,
				segment.Count,
				segment.ReturnMAE,
				segment.Bias,
				segment.OverestimateLossRate*100,
				segment.MissTopTailRate*100,
				segment.LossAvoidanceRate*100,
			))
		}
		b.WriteString("\n")
	}

	b.WriteString("## Challenger Search\n\n")
	b.WriteString("| challenger | mae | ev_rank | top_k | loss_avoid | vs_r39 | vs_prior |\n")
	b.WriteString("| --- | ---: | ---: | ---: | ---: | --- | --- |\n")
	for _, result := range report.ChallengerResults {
		b.WriteString(fmt.Sprintf("| %s | %.4f | %.4f | %.4f | %.4f | %t | %t |\n",
			result.ModelKey,
			result.Metrics.ReturnMAE,
			result.Metrics.EVRankCorrelation,
			result.Metrics.TopKEVHitRate,
			result.Metrics.LossIPOAvoidanceRate,
			result.VsR39Guard.Pass,
			result.VsPriorGuard.Pass,
		))
	}

	b.WriteString("\n## Recommendation\n\n")
	b.WriteString(fmt.Sprintf("- promotion_recommendation: %s\n", report.PromotionRecommendation))
	b.WriteString(fmt.Sprintf("- recommendation_reason: %s\n", report.RecommendationReason))
	b.WriteString(fmt.Sprintf("- next_best_alpha_direction: %s\n", report.NextBestAlphaDirection))
	return b.String()
}
