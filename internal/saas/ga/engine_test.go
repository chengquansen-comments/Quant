package ga

import (
	"context"
	"encoding/json"
	"fmt"
	"math"
	"math/rand"
	"reflect"
	"strings"
	"sync"
	"testing"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/cyclepivot"
	"quantsaas/internal/strategies/donchian"
	"quantsaas/internal/strategies/pricecycleml"
	"quantsaas/internal/strategies/researchspot"
	"quantsaas/internal/strategies/trendvol"

	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
)

type stubEvolvable struct {
	sampleGenes        []int
	sampleIndex        int
	constantScore      *float64
	scoreByWindowCount bool
	forwardScores      map[int]float64
	evaluateDelay      time.Duration
	mu                 sync.Mutex
	evaluateCount      int
}

func (s *stubEvolvable) StrategyID() string { return "stub-strategy" }

func (s *stubEvolvable) Sample(_ *rand.Rand) Gene {
	if len(s.sampleGenes) == 0 {
		return 0
	}
	gene := s.sampleGenes[s.sampleIndex%len(s.sampleGenes)]
	s.sampleIndex++
	return gene
}

func (s *stubEvolvable) Mutate(_ Gene, _ float64, _ float64, _ *rand.Rand) Gene {
	return -1
}

func (s *stubEvolvable) Crossover(_ Gene, _ Gene, _ *rand.Rand) Gene {
	return -1
}

func (s *stubEvolvable) Fingerprint(gene Gene) string {
	return fmt.Sprintf("%v", gene)
}

func (s *stubEvolvable) Evaluate(_ context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	s.mu.Lock()
	s.evaluateCount++
	s.mu.Unlock()
	if s.evaluateDelay > 0 {
		time.Sleep(s.evaluateDelay)
	}
	if s.constantScore != nil {
		return FitnessResult{ScoreTotal: *s.constantScore}, nil
	}
	if s.scoreByWindowCount {
		windows := make([]quant.CrucibleResult, 0, len(plan.Windows))
		scoreTotal := 0.0
		for _, window := range plan.Windows {
			score := float64(gene.(int))
			if s.forwardScores != nil && strings.HasPrefix(window.Label, "wf_") {
				if forwardScore, ok := s.forwardScores[gene.(int)]; ok {
					score = forwardScore
				}
			}
			scoreTotal += score
			windows = append(windows, quant.CrucibleResult{Window: window.Label, Score: score})
		}
		return FitnessResult{ScoreTotal: scoreTotal, Windows: windows}, nil
	}
	return FitnessResult{ScoreTotal: float64(gene.(int))}, nil
}

func (s *stubEvolvable) DecodeElite(_ []byte) Gene {
	return 100
}

func (s *stubEvolvable) EncodeResult(gene Gene, _ *quant.SpawnPoint) ([]byte, error) {
	return json.Marshal(gene)
}

func TestEvaluatePopulationDeduplicatesConcurrentFingerprints(t *testing.T) {
	evolvable := &stubEvolvable{evaluateDelay: 20 * time.Millisecond}
	engine := &EvolutionEngine{evolvable: evolvable}
	population := []Gene{7, 7, 7, 8, 8, 9}

	fitnesses, err := engine.evaluatePopulation(context.Background(), population, EvaluablePlan{})
	if err != nil {
		t.Fatalf("evaluate population: %v", err)
	}
	if len(fitnesses) != len(population) {
		t.Fatalf("expected %d fitness results, got %d", len(population), len(fitnesses))
	}
	for i, fitness := range fitnesses {
		if fitness.ScoreTotal != float64(population[i].(int)) {
			t.Fatalf("fitness[%d]=%f, want %d", i, fitness.ScoreTotal, population[i].(int))
		}
	}

	evolvable.mu.Lock()
	evaluateCount := evolvable.evaluateCount
	evolvable.mu.Unlock()
	if evaluateCount != 3 {
		t.Fatalf("expected one evaluation per unique fingerprint, got %d", evaluateCount)
	}
}

func TestCyclePivotAdaptiveGASpaceDefaultDisabled(t *testing.T) {
	evolvable := CyclePivotEvolvable{}
	sampled := evolvable.Sample(rand.New(rand.NewSource(1))).(cyclepivot.Config)
	if sampled.Mode != cyclepivot.ModeLegacy {
		t.Fatalf("default cyclepivot GA sampled mode = %s, want legacy", sampled.Mode)
	}

	a := cyclepivot.DefaultConfig()
	b := cyclepivot.DefaultConfig()
	a.CandidateTopScoreThreshold = 20
	b.CandidateTopScoreThreshold = 90
	if gotA, gotB := evolvable.Fingerprint(a), evolvable.Fingerprint(b); gotA != gotB {
		t.Fatalf("disabled adaptive GA should not fingerprint adaptive-only fields: %s vs %s", gotA, gotB)
	}
}

func TestCyclePivotAdaptiveGASpaceEnabledSamplesAndMutatesAdaptiveFields(t *testing.T) {
	space := DefaultAdaptiveGASpace()
	space.Enabled = true
	space.CandidateTopScoreThresholdRange = quant.FloatBounds{Min: 33, Max: 33}
	space.ConfirmedTopScoreThresholdRange = quant.FloatBounds{Min: 77, Max: 77}
	space.MinRebalanceDeltaRange = quant.FloatBounds{Min: 0.06, Max: 0.06}
	space.StateChangeCooldownBarsRange = quant.IntBounds{Min: 6, Max: 6}
	evolvable := CyclePivotEvolvable{AdaptiveGASpace: space}

	sampled := evolvable.Sample(rand.New(rand.NewSource(2))).(cyclepivot.Config)
	if sampled.Mode != cyclepivot.ModeAdaptive {
		t.Fatalf("enabled adaptive GA sampled mode = %s, want adaptive", sampled.Mode)
	}
	if sampled.CandidateTopScoreThreshold != 33 || sampled.ConfirmedTopScoreThreshold != 77 {
		t.Fatalf("adaptive thresholds not sampled from enabled space: %+v", sampled)
	}
	if sampled.MinRebalanceDelta != 0.06 || sampled.StateChangeCooldownBars != 6 {
		t.Fatalf("low-turnover fields not sampled from enabled space: %+v", sampled)
	}

	base := cyclepivot.DefaultConfig()
	base.Mode = cyclepivot.ModeAdaptive
	mutated := evolvable.Mutate(base, 1, 1, rand.New(rand.NewSource(3))).(cyclepivot.Config)
	if mutated.MinRebalanceDelta != 0.06 || mutated.StateChangeCooldownBars != 6 {
		t.Fatalf("adaptive fields not clamped to enabled mutate space: %+v", mutated)
	}
	if gotA, gotB := evolvable.Fingerprint(sampled), evolvable.Fingerprint(base); gotA == gotB {
		t.Fatalf("enabled adaptive GA should fingerprint adaptive fields")
	}
}

func TestEvaluatePopulationReusesFitnessCacheAcrossCalls(t *testing.T) {
	evolvable := &stubEvolvable{}
	engine := &EvolutionEngine{evolvable: evolvable}
	cache := newFitnessCache()

	if _, err := engine.evaluatePopulationWithCache(context.Background(), []Gene{1, 2, 2}, EvaluablePlan{}, cache); err != nil {
		t.Fatalf("first evaluate population: %v", err)
	}
	if _, err := engine.evaluatePopulationWithCache(context.Background(), []Gene{1, 2, 3}, EvaluablePlan{}, cache); err != nil {
		t.Fatalf("second evaluate population: %v", err)
	}

	evolvable.mu.Lock()
	evaluateCount := evolvable.evaluateCount
	evolvable.mu.Unlock()
	if evaluateCount != 3 {
		t.Fatalf("expected cache reuse across calls, got %d evaluations", evaluateCount)
	}
}

func TestBuildNextPopulationPreservesElites(t *testing.T) {
	engine := &EvolutionEngine{
		evolvable:      &stubEvolvable{},
		EliteCount:     2,
		TournamentSize: 2,
	}

	population := []Gene{100, 90, 50, 10}
	fitnesses := []FitnessResult{
		{ScoreTotal: 100},
		{ScoreTotal: 90},
		{ScoreTotal: 50},
		{ScoreTotal: 10},
	}

	nextPopulation := engine.buildNextPopulation(population, fitnesses, 6, 0.2, 1.5, rand.New(rand.NewSource(7)))
	if len(nextPopulation) != 6 {
		t.Fatalf("expected 6 individuals, got %d", len(nextPopulation))
	}
	if nextPopulation[0] != population[0] || nextPopulation[1] != population[1] {
		t.Fatalf("expected elites to be copied unchanged, got %v", nextPopulation[:2])
	}
}

func TestRunEpochMutationRampAfterPatience(t *testing.T) {
	db := newGATestDB(t)
	seedEvolutionKLines(t, db, 420)

	score := 1.0
	engine := NewEvolutionEngine(db, &stubEvolvable{
		sampleGenes:   []int{90, 80, 70, 60, 50},
		constantScore: &score,
	})
	engine.PopSize = 6
	engine.MaxGenerations = 3
	engine.EliteCount = 2
	engine.MutationProbability = 0.10
	engine.MutationScale = 1.0
	engine.MutationProbabilityMax = 0.9
	engine.MutationScaleMax = 4.0
	engine.MutationRampFactor = 2.0
	engine.EarlyStopPatience = 1
	engine.EarlyStopMinDelta = 0.001
	engine.TournamentSize = 2

	var progress []ProgressUpdate
	_, err := engine.RunEpoch(context.Background(), EpochConfig{
		PopSize:        6,
		MaxGenerations: 3,
		OnProgress: func(update ProgressUpdate) {
			progress = append(progress, update)
		},
	})
	if err != nil {
		t.Fatalf("run epoch failed: %v", err)
	}
	if len(progress) < 2 {
		t.Fatalf("expected at least 2 progress updates, got %d", len(progress))
	}

	want := engine.MutationProbability * engine.MutationRampFactor
	if math.Abs(progress[1].MutationProbability-want) > 1e-9 {
		t.Fatalf("expected mutation probability to ramp to %.4f after patience, got %.4f", want, progress[1].MutationProbability)
	}
}

func TestRunEpochQuickModePersistsFullReviewFitness(t *testing.T) {
	db := newGATestDB(t)
	seedEvolutionKLines(t, db, 2200)

	engine := NewEvolutionEngine(db, &stubEvolvable{
		sampleGenes:        []int{90, 80, 70, 60, 50, 40},
		scoreByWindowCount: true,
	})
	engine.PopSize = 12
	engine.MaxGenerations = 5
	engine.EliteCount = 2
	engine.TournamentSize = 2

	result, err := engine.RunEpoch(context.Background(), EpochConfig{
		PopSize:              12,
		MaxGenerations:       5,
		OptimizationMode:     OptimizationModeQuick,
		ScreeningPopSize:     10,
		ScreeningGenerations: 2,
		ScreeningTopN:        4,
	})
	if err != nil {
		t.Fatalf("run quick epoch failed: %v", err)
	}
	if len(result.BestFitness.Windows) != 4 {
		t.Fatalf("expected full review to persist four windows, got %+v", result.BestFitness.Windows)
	}
	if result.Diagnostics.FullReviewCount != 4 {
		t.Fatalf("expected diagnostics to record four full review candidates, got %+v", result.Diagnostics)
	}

	var record store.GeneRecord
	if err := db.First(&record, result.ChallengerID).Error; err != nil {
		t.Fatalf("load challenger: %v", err)
	}
	var windows []quant.CrucibleResult
	if err := json.Unmarshal(record.WindowScores, &windows); err != nil {
		t.Fatalf("decode persisted windows: %v", err)
	}
	if len(windows) != 4 {
		t.Fatalf("expected persisted full review windows, got %+v", windows)
	}
	var overfitReport OverfitReport
	if err := json.Unmarshal(record.OverfitReport, &overfitReport); err != nil {
		t.Fatalf("decode overfit report: %v", err)
	}
	if overfitReport.WindowCount != 4 || overfitReport.Status == "" {
		t.Fatalf("expected persisted overfit report for four windows, got %+v", overfitReport)
	}
}

func TestRunEpochWalkForwardPersistsAudit(t *testing.T) {
	db := newGATestDB(t)
	seedEvolutionKLines(t, db, 2200)

	engine := NewEvolutionEngine(db, &stubEvolvable{
		sampleGenes:        []int{90, 80, 70, 60, 50, 40},
		scoreByWindowCount: true,
	})
	engine.PopSize = 10
	engine.MaxGenerations = 2
	engine.EliteCount = 2
	engine.TournamentSize = 2

	result, err := engine.RunEpoch(context.Background(), EpochConfig{
		PopSize:                10,
		MaxGenerations:         2,
		OptimizationMode:       OptimizationModeFull,
		WalkForwardEnabled:     true,
		WalkForwardFolds:       1,
		WalkForwardTrainDays:   730,
		WalkForwardForwardDays: 183,
		WalkForwardPopSize:     10,
		WalkForwardGenerations: 1,
	})
	if err != nil {
		t.Fatalf("run epoch with walk-forward failed: %v", err)
	}
	if result.BestFitness.OverfitReport == nil || result.BestFitness.OverfitReport.WalkForwardReport == nil {
		t.Fatalf("expected in-memory walk-forward report, got %+v", result.BestFitness.OverfitReport)
	}
	if result.BestFitness.OverfitReport.WalkForwardReport.FoldCount != 1 {
		t.Fatalf("expected one walk-forward fold, got %+v", result.BestFitness.OverfitReport.WalkForwardReport)
	}

	var record store.GeneRecord
	if err := db.First(&record, result.ChallengerID).Error; err != nil {
		t.Fatalf("load challenger: %v", err)
	}
	var overfitReport OverfitReport
	if err := json.Unmarshal(record.OverfitReport, &overfitReport); err != nil {
		t.Fatalf("decode overfit report: %v", err)
	}
	if overfitReport.WalkForwardReport == nil || !overfitReport.WalkForwardReport.Enabled {
		t.Fatalf("expected persisted walk-forward report, got %+v", overfitReport)
	}
	if overfitReport.WalkForwardReport.FoldCount != 1 || len(overfitReport.WalkForwardReport.Folds) != 1 {
		t.Fatalf("expected persisted fold details, got %+v", overfitReport.WalkForwardReport)
	}
	if stageStatus(overfitReport.ValidationStages, "walk_forward_optimization") == OverfitStatusNotRun {
		t.Fatalf("expected walk-forward stage to be executed, stages=%+v", overfitReport.ValidationStages)
	}
}

func TestRunEpochWalkForwardReranksCandidatePool(t *testing.T) {
	db := newGATestDB(t)
	seedEvolutionKLines(t, db, 2200)

	engine := NewEvolutionEngine(db, &stubEvolvable{
		sampleGenes:        []int{90, 80, 70, 60, 50, 40},
		scoreByWindowCount: true,
		forwardScores:      map[int]float64{100: -10},
	})
	engine.PopSize = 10
	engine.MaxGenerations = 1
	engine.EliteCount = 2
	engine.TournamentSize = 2

	result, err := engine.RunEpoch(context.Background(), EpochConfig{
		PopSize:                10,
		MaxGenerations:         1,
		OptimizationMode:       OptimizationModeFull,
		WalkForwardEnabled:     true,
		WalkForwardFolds:       1,
		WalkForwardTrainDays:   730,
		WalkForwardForwardDays: 183,
		WalkForwardPopSize:     10,
		WalkForwardGenerations: 1,
	})
	if err != nil {
		t.Fatalf("run epoch with walk-forward rerank failed: %v", err)
	}

	var record store.GeneRecord
	if err := db.First(&record, result.ChallengerID).Error; err != nil {
		t.Fatalf("load challenger: %v", err)
	}
	var gene int
	if err := json.Unmarshal(record.ParamPack, &gene); err != nil {
		t.Fatalf("decode selected gene: %v", err)
	}
	if gene != 90 {
		t.Fatalf("expected WFO to select forward-stable gene 90 instead of inherited seed, got %d", gene)
	}
	if record.ScoreTotal >= 360 {
		t.Fatalf("expected persisted score to be WFO-adjusted instead of base full score, got %.4f", record.ScoreTotal)
	}

	var overfitReport OverfitReport
	if err := json.Unmarshal(record.OverfitReport, &overfitReport); err != nil {
		t.Fatalf("decode overfit report: %v", err)
	}
	report := overfitReport.WalkForwardReport
	if report == nil {
		t.Fatalf("expected WFO report")
	}
	if report.SelectedCandidateRank <= 1 || report.SelectedBaseScore <= report.SelectedAdjustedScore {
		t.Fatalf("expected WFO selection metadata to show rerank and adjusted score, got %+v", report)
	}
}

func TestTournamentSelectRarelyChoosesFatalIndividual(t *testing.T) {
	engine := &EvolutionEngine{
		evolvable:      &stubEvolvable{},
		TournamentSize: 3,
	}

	population := []Gene{"fatal", "best", "good", "ok", "fine"}
	fitnesses := []FitnessResult{
		{ScoreTotal: FatalScore},
		{ScoreTotal: 10},
		{ScoreTotal: 9},
		{ScoreTotal: 8},
		{ScoreTotal: 7},
	}

	rng := rand.New(rand.NewSource(42))
	selectedFatal := 0
	for i := 0; i < 1000; i++ {
		if engine.tournamentSelect(population, fitnesses, rng) == "fatal" {
			selectedFatal++
		}
	}

	if selectedFatal >= 50 {
		t.Fatalf("expected fatal individual to be selected in <5%% of tournaments, got %d/1000", selectedFatal)
	}
}

func TestBuildOverfitReportRejectsFatalWindows(t *testing.T) {
	report := BuildOverfitReport(FitnessResult{
		ScoreTotal:  FatalScore,
		MaxDrawdown: 0.91,
		Windows: []quant.CrucibleResult{
			{Window: "6m", Score: FatalScore, MaxDD: 0.91, Fatal: true},
		},
	})

	if report.Status != OverfitStatusReject {
		t.Fatalf("expected reject status, got %+v", report)
	}
	if report.CanPromote {
		t.Fatalf("expected fatal report to block promotion")
	}
	if report.FatalWindowCount != 1 {
		t.Fatalf("expected one fatal window, got %+v", report)
	}
}

func TestCyclePivotMALogUtilityScoringProfile(t *testing.T) {
	profile := cyclePivotMALogUtilityScoringProfile()
	window := quant.CrucibleWindow{Label: "full", Weight: 0.40}
	if got := windowWeight(window, profile); got != 0.15 {
		t.Fatalf("expected full window weight to be lowered to 0.15, got %.4f", got)
	}

	result := scoreWindowResult("full", backtest.Metrics{
		ROI:         4340.566646,
		MaxDrawdown: 0.598260,
	}, DCABaseline{
		ROI:         109.268072,
		MaxDrawdown: 0.838578,
	}, profile)

	if result.ScoringProfile != cyclePivotMALogUtilityProfile {
		t.Fatalf("expected scoring profile marker, got %q", result.ScoringProfile)
	}
	if result.LogAlpha <= 0 || result.LogAlpha >= result.Alpha {
		t.Fatalf("expected positive log alpha smaller than raw ROI alpha, result=%+v", result)
	}
	if result.AbsoluteDrawdownPenalty <= 0 {
		t.Fatalf("expected absolute drawdown penalty for high-DD full window, result=%+v", result)
	}
}

func TestBuildOverfitReportWatchesRiskUtilityPenalties(t *testing.T) {
	report := BuildOverfitReport(FitnessResult{
		ScoreTotal:  10,
		MaxDrawdown: 0.62,
		Windows: []quant.CrucibleResult{
			{
				Window:                  "6m",
				Score:                   10,
				ROI:                     -0.02,
				MaxDD:                   0.62,
				Alpha:                   0.10,
				AbsoluteDrawdownPenalty: 0.30,
				RecentLossPenalty:       0.01,
				ScoringProfile:          cyclePivotMALogUtilityProfile,
			},
		},
	})

	if report.Status != OverfitStatusWatch {
		t.Fatalf("expected watch status for risk-utility penalties, got %+v", report)
	}
	if !report.CanPromote {
		t.Fatalf("expected watch report to remain manually promotable")
	}
	if report.ScoringProfile != cyclePivotMALogUtilityProfile {
		t.Fatalf("expected scoring profile on report, got %q", report.ScoringProfile)
	}
	if report.RecentNegativeWindowCount != 1 {
		t.Fatalf("expected recent negative window count, got %+v", report)
	}
	if !containsWarning(report.Warnings, "absolute_drawdown_penalty") || !containsWarning(report.Warnings, "recent_loss_penalty") {
		t.Fatalf("expected risk warnings, got %+v", report.Warnings)
	}
}

func TestTrendvolEvolvableEncodeDecodeRoundTrip(t *testing.T) {
	evolvable := NewTrendvolEvolvable()
	gene := evolvable.Sample(rand.New(rand.NewSource(9)))
	raw, err := evolvable.EncodeResult(gene, nil)
	if err != nil {
		t.Fatalf("encode trendvol result: %v", err)
	}

	params, err := trendvol.DecodeParams(raw)
	if err != nil {
		t.Fatalf("decode trendvol params: %v", err)
	}
	decodedGene := evolvable.DecodeElite(raw)

	if params.Config != decodedGene {
		t.Fatalf("expected decoded elite to match param config, config=%+v elite=%+v", params.Config, decodedGene)
	}
	if evolvable.Fingerprint(gene) != evolvable.Fingerprint(decodedGene) {
		t.Fatalf("expected fingerprint to survive encode/decode")
	}
}

func TestResearchSpotTrendvolEvolvableUsesTemplateStrategyID(t *testing.T) {
	strategyID := researchspot.CPPITIPPStrategyID
	evolvable := NewResearchSpotTrendvolEvolvable(strategyID)
	if evolvable.StrategyID() != strategyID {
		t.Fatalf("expected research spot strategy id %q, got %q", strategyID, evolvable.StrategyID())
	}

	defaultConfig := researchspot.DefaultTrendvolParams(strategyID).Config
	seed, ok := evolvable.DecodeElite(nil).(trendvol.Config)
	if !ok {
		t.Fatalf("expected trendvol config seed, got %T", seed)
	}
	if seed != defaultConfig {
		t.Fatalf("expected template default seed, got %+v want %+v", seed, defaultConfig)
	}

	raw, err := evolvable.EncodeResult(seed, nil)
	if err != nil {
		t.Fatalf("encode research spot trendvol result: %v", err)
	}
	params, err := researchspot.DecodeTrendvolParams(strategyID, raw)
	if err != nil {
		t.Fatalf("decode research spot trendvol params: %v", err)
	}
	if params.Config != seed {
		t.Fatalf("expected decoded config to match seed, got %+v want %+v", params.Config, seed)
	}
}

func TestDonchianEvolvableEncodeDecodeRoundTrip(t *testing.T) {
	evolvable := NewDonchianEvolvable()
	gene := evolvable.Sample(rand.New(rand.NewSource(10)))
	raw, err := evolvable.EncodeResult(gene, nil)
	if err != nil {
		t.Fatalf("encode donchian result: %v", err)
	}

	params, err := donchian.DecodeParams(raw)
	if err != nil {
		t.Fatalf("decode donchian params: %v", err)
	}
	decodedGene := evolvable.DecodeElite(raw)

	if params.Config != decodedGene {
		t.Fatalf("expected decoded elite to match param config, config=%+v elite=%+v", params.Config, decodedGene)
	}
	if evolvable.Fingerprint(gene) != evolvable.Fingerprint(decodedGene) {
		t.Fatalf("expected fingerprint to survive encode/decode")
	}
}

func TestPriceCycleMLEvolvableEncodeDecodeRoundTrip(t *testing.T) {
	evolvable := NewPriceCycleMLEvolvable()
	gene := evolvable.Sample(rand.New(rand.NewSource(11)))
	raw, err := evolvable.EncodeResult(gene, nil)
	if err != nil {
		t.Fatalf("encode pricecycleml result: %v", err)
	}

	params, err := pricecycleml.DecodeParams(raw)
	if err != nil {
		t.Fatalf("decode pricecycleml params: %v", err)
	}
	decodedGene := evolvable.DecodeElite(raw)

	if !reflect.DeepEqual(params.Config, decodedGene) {
		t.Fatalf("expected decoded elite to match param config, config=%+v elite=%+v", params.Config, decodedGene)
	}
	if evolvable.Fingerprint(gene) != evolvable.Fingerprint(decodedGene) {
		t.Fatalf("expected fingerprint to survive encode/decode")
	}
}

func newGATestDB(t *testing.T) *store.DB {
	t.Helper()

	dsn := fmt.Sprintf("file:%s?mode=memory&cache=shared", t.Name())
	gormDB, err := gorm.Open(sqlite.Dialector{DriverName: "sqlite", DSN: dsn}, &gorm.Config{})
	if err != nil {
		t.Fatalf("open sqlite db: %v", err)
	}
	if err := gormDB.AutoMigrate(&store.GeneRecord{}, &store.KLine{}); err != nil {
		t.Fatalf("auto migrate sqlite db: %v", err)
	}
	return &store.DB{DB: gormDB}
}

func seedEvolutionKLines(t *testing.T, db *store.DB, count int) {
	t.Helper()

	start := time.Date(2020, 1, 1, 0, 0, 0, 0, time.UTC)
	rows := make([]store.KLine, 0, count)
	price := 100.0
	for i := 0; i < count; i++ {
		wiggle := float64((i % 11) - 5)
		price += 0.4 + wiggle*0.05
		rows = append(rows, store.KLine{
			Symbol:    defaultEvolutionSymbol,
			Interval:  defaultEvolutionInterval,
			OpenTime:  start.AddDate(0, 0, i).UnixMilli(),
			Open:      price - 0.7,
			High:      price + 1.4,
			Low:       price - 1.2,
			Close:     price,
			Volume:    1000 + float64(i%19)*10,
			CloseTime: start.AddDate(0, 0, i).Add(23*time.Hour + 59*time.Minute).UnixMilli(),
		})
	}

	if err := db.Create(&rows).Error; err != nil {
		t.Fatalf("seed klines: %v", err)
	}
}

func containsWarning(warnings []string, target string) bool {
	for _, warning := range warnings {
		if warning == target {
			return true
		}
	}
	return false
}

func stageStatus(stages []OverfitValidationStage, name string) string {
	for _, stage := range stages {
		if stage.Name == name {
			return stage.Status
		}
	}
	return ""
}
