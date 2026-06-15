package ga

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"hash/fnv"
	"math"
	"math/rand"
	"runtime"
	"sort"
	"sync"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/sigbalance"

	"gorm.io/gorm"
)

const (
	defaultEvolutionSymbol   = "BTCUSDT"
	defaultEvolutionInterval = "1d"
	defaultWarmupDays        = 1200
	defaultLotStep           = 0.000001
	defaultLotMinQty         = 0.000001

	OptimizationModeFull  = "full"
	OptimizationModeQuick = "quick"
)

type EvolutionEngine struct {
	db *store.DB

	evolvable EvolvableStrategy

	PopSize                int
	MaxGenerations         int
	EliteCount             int
	MutationProbability    float64
	MutationScale          float64
	MutationProbabilityMax float64
	MutationScaleMax       float64
	MutationRampFactor     float64
	EarlyStopPatience      int
	EarlyStopMinDelta      float64
	TournamentSize         int
}

type ProgressUpdate struct {
	Generation          int              `json:"generation"`
	Stage               string           `json:"stage"`
	BestScore           float64          `json:"best_score"`
	MutationProbability float64          `json:"mutation_probability"`
	MutationScale       float64          `json:"mutation_scale"`
	Diagnostics         EpochDiagnostics `json:"diagnostics"`
}

type EpochConfig struct {
	PopSize                int
	MaxGenerations         int
	OptimizationMode       string
	ScreeningPopSize       int
	ScreeningGenerations   int
	ScreeningTopN          int
	WalkForwardEnabled     bool
	WalkForwardFolds       int
	WalkForwardTrainDays   int
	WalkForwardForwardDays int
	WalkForwardPopSize     int
	WalkForwardGenerations int
	LotStepSize            float64
	LotMinQty              float64
	OnProgress             func(ProgressUpdate)
	SpawnPointOverride     *quant.SpawnPoint
}

type EpochResult struct {
	ChallengerID uint             `json:"challenger_id"`
	BestFitness  FitnessResult    `json:"best_fitness"`
	Diagnostics  EpochDiagnostics `json:"diagnostics"`
}

type candidate struct {
	Gene    Gene
	Fitness FitnessResult
}

type fitnessCache struct {
	entries sync.Map
	stats   *EpochStats
}

type fitnessCacheEntry struct {
	result FitnessResult
	err    error
	ready  chan struct{}
}

func newFitnessCache(stats ...*EpochStats) *fitnessCache {
	cache := &fitnessCache{}
	if len(stats) > 0 {
		cache.stats = stats[0]
	}
	return cache
}

func (c *fitnessCache) getOrEvaluate(ctx context.Context, fingerprint string, evaluate func() (FitnessResult, error)) (FitnessResult, error) {
	if c == nil {
		return evaluate()
	}

	entry := &fitnessCacheEntry{ready: make(chan struct{})}
	actual, loaded := c.entries.LoadOrStore(fingerprint, entry)
	cached := actual.(*fitnessCacheEntry)
	if loaded {
		waited := false
		select {
		case <-cached.ready:
		default:
			waited = true
		}
		select {
		case <-cached.ready:
			if c.stats != nil {
				c.stats.recordFitnessHit(waited)
			}
			return cached.result, cached.err
		case <-ctx.Done():
			return FitnessResult{}, ctx.Err()
		}
	}

	if c.stats != nil {
		c.stats.recordFitnessMiss()
	}
	start := time.Now()
	fitness, err := evaluate()
	if c.stats != nil {
		c.stats.recordAggregateEvaluation(time.Since(start))
	}
	entry.result = fitness
	entry.err = err
	close(entry.ready)
	return fitness, err
}

func NewEvolutionEngine(db *store.DB, evolvable EvolvableStrategy) *EvolutionEngine {
	return &EvolutionEngine{
		db:                     db,
		evolvable:              evolvable,
		PopSize:                300,
		MaxGenerations:         25,
		EliteCount:             8,
		MutationProbability:    0.15,
		MutationScale:          1.0,
		MutationProbabilityMax: 0.55,
		MutationScaleMax:       3.0,
		MutationRampFactor:     1.25,
		EarlyStopPatience:      5,
		EarlyStopMinDelta:      0.001,
		TournamentSize:         3,
	}
}

func (e *EvolutionEngine) RunEpoch(ctx context.Context, cfg EpochConfig) (EpochResult, error) {
	if e == nil || e.db == nil {
		return EpochResult{}, errors.New("evolution engine requires a database")
	}
	if e.evolvable == nil {
		return EpochResult{}, errors.New("evolution engine requires an evolvable strategy")
	}

	cfg = e.normalizeConfig(cfg)
	stats := NewEpochStats(cfg.PopSize, cfg.OptimizationMode)
	plan, err := e.buildPlan(ctx, cfg)
	if err != nil {
		return EpochResult{}, err
	}
	plan.WindowCache = newWindowFitnessCache(stats)
	plan.Stats = stats

	rng := rand.New(rand.NewSource(time.Now().UnixNano()))
	fitnessCache := newFitnessCache(stats)
	var bestGene Gene
	var bestFitness FitnessResult
	var candidateGenes []Gene
	var candidateFitnesses []FitnessResult

	if cfg.OptimizationMode == OptimizationModeQuick {
		searchResult, searchErr := e.runScreenedSearch(ctx, cfg, plan, fitnessCache, stats, rng)
		if searchErr != nil {
			return EpochResult{}, searchErr
		}
		bestGene = searchResult.bestGene
		bestFitness = searchResult.bestFitness
		candidateGenes = searchResult.population
		candidateFitnesses = searchResult.fitnesses
	} else {
		population, initErr := e.initializePopulation(ctx, cfg.PopSize, rng)
		if initErr != nil {
			return EpochResult{}, initErr
		}
		population = e.dedupeAndFillPopulation(population, cfg.PopSize, rng, stats)
		searchResult, searchErr := e.runSearch(ctx, cfg, plan, population, fitnessCache, stats, rng, "full")
		if searchErr != nil {
			return EpochResult{}, searchErr
		}
		bestGene = searchResult.bestGene
		bestFitness = searchResult.bestFitness
		candidateLimit := walkForwardCandidateLimit(cfg, len(searchResult.population))
		candidateGenes = topPopulationGenes(searchResult.population, candidateLimit)
		candidateFitnesses = topPopulationFitnesses(searchResult.fitnesses, candidateLimit)
	}
	if err != nil {
		return EpochResult{}, err
	}

	bestFitness = finalizeFitness(bestFitness)
	if cfg.WalkForwardEnabled {
		selectedGene, selectedFitness, auditErr := e.selectWalkForwardCandidate(ctx, cfg, plan, candidateGenes, candidateFitnesses)
		if auditErr != nil {
			return EpochResult{}, auditErr
		}
		bestGene = selectedGene
		bestFitness = selectedFitness
	}
	record, err := e.persistChallenger(ctx, bestGene, bestFitness, plan.Spawn)
	if err != nil {
		return EpochResult{}, err
	}

	return EpochResult{
		ChallengerID: record.ID,
		BestFitness:  bestFitness,
		Diagnostics:  stats.Snapshot(),
	}, nil
}

type searchResult struct {
	population  []Gene
	fitnesses   []FitnessResult
	bestGene    Gene
	bestFitness FitnessResult
}

func (e *EvolutionEngine) runScreenedSearch(ctx context.Context, cfg EpochConfig, plan EvaluablePlan, cache *fitnessCache, stats *EpochStats, rng *rand.Rand) (searchResult, error) {
	screenPlan, err := planForWindowLabels(plan, "6m", "2y")
	if err != nil {
		return searchResult{}, err
	}

	population, err := e.initializePopulation(ctx, cfg.ScreeningPopSize, rng)
	if err != nil {
		return searchResult{}, err
	}
	population = e.dedupeAndFillPopulation(population, cfg.ScreeningPopSize, rng, stats)

	screenCfg := cfg
	screenCfg.PopSize = cfg.ScreeningPopSize
	screenCfg.MaxGenerations = cfg.ScreeningGenerations
	screenSearchResult, err := e.runSearch(ctx, screenCfg, screenPlan, population, cache, stats, rng, "screening")
	if err != nil {
		return searchResult{}, err
	}

	topGenes := topPopulationGenes(screenSearchResult.population, cfg.ScreeningTopN)
	stats.setFullReviewCount(len(topGenes))
	fullFitnesses, err := e.evaluatePopulationWithCache(ctx, topGenes, plan, cache)
	if err != nil {
		return searchResult{}, err
	}
	topGenes, fullFitnesses = sortPopulation(topGenes, fullFitnesses)
	if len(topGenes) == 0 {
		return searchResult{}, errors.New("screening produced no full review candidates")
	}
	if cfg.OnProgress != nil {
		cfg.OnProgress(ProgressUpdate{
			Generation:          screenCfg.MaxGenerations,
			Stage:               "full_review",
			BestScore:           fullFitnesses[0].ScoreTotal,
			MutationProbability: e.MutationProbability,
			MutationScale:       e.MutationScale,
			Diagnostics:         stats.Snapshot(),
		})
	}
	return searchResult{
		population:  topGenes,
		fitnesses:   fullFitnesses,
		bestGene:    topGenes[0],
		bestFitness: fullFitnesses[0],
	}, nil
}

func (e *EvolutionEngine) runSearch(ctx context.Context, cfg EpochConfig, plan EvaluablePlan, population []Gene, cache *fitnessCache, stats *EpochStats, rng *rand.Rand, stage string) (searchResult, error) {
	fitnesses, err := e.evaluatePopulationWithCache(ctx, population, plan, cache)
	if err != nil {
		return searchResult{}, err
	}
	population, fitnesses = sortPopulation(population, fitnesses)

	bestGene := population[0]
	bestFitness := fitnesses[0]
	mutProb := e.MutationProbability
	mutScale := e.MutationScale
	patienceCount := 0
	stats.setGenerationsCompleted(1)

	if cfg.OnProgress != nil {
		cfg.OnProgress(ProgressUpdate{
			Generation:          0,
			Stage:               stage,
			BestScore:           bestFitness.ScoreTotal,
			MutationProbability: mutProb,
			MutationScale:       mutScale,
			Diagnostics:         stats.Snapshot(),
		})
	}

	for generation := 1; generation < cfg.MaxGenerations; generation++ {
		nextPopulation := e.buildNextPopulation(population, fitnesses, cfg.PopSize, mutProb, mutScale, rng)
		nextPopulation = e.dedupeAndFillPopulation(nextPopulation, cfg.PopSize, rng, stats)

		fitnesses, err = e.evaluatePopulationWithCache(ctx, nextPopulation, plan, cache)
		if err != nil {
			return searchResult{}, err
		}
		population, fitnesses = sortPopulation(nextPopulation, fitnesses)

		currentBest := fitnesses[0]
		if currentBest.ScoreTotal-bestFitness.ScoreTotal < e.EarlyStopMinDelta {
			patienceCount++
		} else {
			bestGene = population[0]
			bestFitness = currentBest
			patienceCount = 0
		}

		if patienceCount >= e.EarlyStopPatience {
			nextMutProb := math.Min(e.MutationProbabilityMax, mutProb*e.MutationRampFactor)
			nextMutScale := math.Min(e.MutationScaleMax, mutScale*e.MutationRampFactor)
			if nextMutProb == mutProb && nextMutScale == mutScale {
				stats.setGenerationsCompleted(generation + 1)
				break
			}
			mutProb = nextMutProb
			mutScale = nextMutScale
		}

		stats.setGenerationsCompleted(generation + 1)
		if cfg.OnProgress != nil {
			cfg.OnProgress(ProgressUpdate{
				Generation:          generation,
				Stage:               stage,
				BestScore:           fitnesses[0].ScoreTotal,
				MutationProbability: mutProb,
				MutationScale:       mutScale,
				Diagnostics:         stats.Snapshot(),
			})
		}
	}

	if fitnesses[0].ScoreTotal > bestFitness.ScoreTotal {
		bestGene = population[0]
		bestFitness = fitnesses[0]
	}

	return searchResult{
		population:  population,
		fitnesses:   fitnesses,
		bestGene:    bestGene,
		bestFitness: bestFitness,
	}, nil
}

func (e *EvolutionEngine) persistChallenger(ctx context.Context, bestGene Gene, bestFitness FitnessResult, spawn quant.SpawnPoint) (store.GeneRecord, error) {
	payload, err := e.evolvable.EncodeResult(bestGene, &spawn)
	if err != nil {
		return store.GeneRecord{}, fmt.Errorf("encode epoch result: %w", err)
	}
	windowScores, err := json.Marshal(bestFitness.Windows)
	if err != nil {
		return store.GeneRecord{}, fmt.Errorf("marshal window scores: %w", err)
	}
	bestFitness = finalizeFitness(bestFitness)
	overfitReport, err := json.Marshal(bestFitness.OverfitReport)
	if err != nil {
		return store.GeneRecord{}, fmt.Errorf("marshal overfit report: %w", err)
	}

	record := store.GeneRecord{
		StrategyID:    e.evolvable.StrategyID(),
		Role:          store.GeneRoleChallenger,
		ParamPack:     payload,
		ScoreTotal:    bestFitness.ScoreTotal,
		MaxDrawdown:   bestFitness.MaxDrawdown,
		WindowScores:  windowScores,
		OverfitReport: overfitReport,
	}
	if err := e.db.WithContext(ctx).Create(&record).Error; err != nil {
		return store.GeneRecord{}, fmt.Errorf("persist challenger gene: %w", err)
	}
	return record, nil
}

func (e *EvolutionEngine) evaluatePopulation(ctx context.Context, population []Gene, plan EvaluablePlan) ([]FitnessResult, error) {
	return e.evaluatePopulationWithCache(ctx, population, plan, newFitnessCache())
}

func (e *EvolutionEngine) evaluatePopulationWithCache(ctx context.Context, population []Gene, plan EvaluablePlan, cache *fitnessCache) ([]FitnessResult, error) {
	if len(population) == 0 {
		return nil, nil
	}

	type job struct {
		index int
	}

	results := make([]FitnessResult, len(population))
	jobs := make(chan job, len(population))
	errCh := make(chan error, 1)
	workers := minInt(runtime.NumCPU(), len(population))
	var wg sync.WaitGroup

	workerFn := func() {
		defer wg.Done()
		for task := range jobs {
			select {
			case <-ctx.Done():
				select {
				case errCh <- ctx.Err():
				default:
				}
				return
			default:
			}

			gene := population[task.index]
			fingerprint := e.evolvable.Fingerprint(gene)
			fitnessKey := aggregateCacheKey(fingerprint, plan)
			fitness, err := cache.getOrEvaluate(ctx, fitnessKey, func() (FitnessResult, error) {
				return e.evolvable.Evaluate(ctx, gene, plan)
			})
			if err != nil {
				select {
				case errCh <- err:
				default:
				}
				return
			}
			results[task.index] = fitness
		}
	}

	wg.Add(workers)
	for i := 0; i < workers; i++ {
		go workerFn()
	}

	for i := range population {
		jobs <- job{index: i}
	}
	close(jobs)
	wg.Wait()

	select {
	case err := <-errCh:
		return nil, err
	default:
	}
	return results, nil
}

func (e *EvolutionEngine) tournamentSelect(population []Gene, fitnesses []FitnessResult, rng *rand.Rand) Gene {
	if len(population) == 0 {
		return e.evolvable.DecodeElite(nil)
	}

	limit := minInt(e.TournamentSize, len(population))
	selected := make(map[int]struct{}, limit)
	bestIdx := -1
	bestScore := math.Inf(-1)

	for len(selected) < limit {
		idx := rng.Intn(len(population))
		if _, exists := selected[idx]; exists {
			continue
		}
		selected[idx] = struct{}{}
		if fitnesses[idx].ScoreTotal > bestScore {
			bestScore = fitnesses[idx].ScoreTotal
			bestIdx = idx
		}
	}

	if bestIdx == -1 {
		return population[0]
	}
	return population[bestIdx]
}

func (e *EvolutionEngine) buildNextPopulation(population []Gene, fitnesses []FitnessResult, popSize int, mutProb, mutScale float64, rng *rand.Rand) []Gene {
	nextPopulation := make([]Gene, 0, popSize)
	eliteCount := minInt(e.EliteCount, len(population))
	nextPopulation = append(nextPopulation, population[:eliteCount]...)

	for len(nextPopulation) < popSize {
		parentA := e.tournamentSelect(population, fitnesses, rng)
		parentB := e.tournamentSelect(population, fitnesses, rng)
		child := e.evolvable.Crossover(parentA, parentB, rng)
		child = e.evolvable.Mutate(child, mutProb, mutScale, rng)
		nextPopulation = append(nextPopulation, child)
	}

	return nextPopulation
}

func (e *EvolutionEngine) dedupeAndFillPopulation(population []Gene, popSize int, rng *rand.Rand, stats *EpochStats) []Gene {
	if popSize <= 0 || len(population) == 0 {
		return population
	}
	out := make([]Gene, 0, popSize)
	seen := make(map[string]struct{}, popSize)
	duplicates := 0
	for _, gene := range population {
		if len(out) >= popSize {
			break
		}
		fingerprint := e.evolvable.Fingerprint(gene)
		if _, exists := seen[fingerprint]; exists {
			duplicates++
			continue
		}
		seen[fingerprint] = struct{}{}
		out = append(out, gene)
	}

	attemptLimit := popSize * 20
	for attempts := 0; len(out) < popSize && attempts < attemptLimit; attempts++ {
		gene := e.evolvable.Sample(rng)
		fingerprint := e.evolvable.Fingerprint(gene)
		if _, exists := seen[fingerprint]; exists {
			duplicates++
			continue
		}
		seen[fingerprint] = struct{}{}
		out = append(out, gene)
	}
	for len(out) < popSize {
		out = append(out, e.evolvable.Sample(rng))
	}
	if stats != nil {
		stats.addDuplicatesRemoved(duplicates)
	}
	return out
}

func (e *EvolutionEngine) buildPlan(ctx context.Context, cfg EpochConfig) (EvaluablePlan, error) {
	var rows []store.KLine
	if err := e.db.WithContext(ctx).
		Where("symbol = ? AND interval = ?", defaultEvolutionSymbol, defaultEvolutionInterval).
		Order("open_time ASC").
		Find(&rows).Error; err != nil {
		return EvaluablePlan{}, fmt.Errorf("load klines: %w", err)
	}
	if len(rows) == 0 {
		return EvaluablePlan{}, errors.New("no historical klines available for evolution")
	}

	bars := make([]quant.Bar, 0, len(rows))
	for _, row := range rows {
		bars = append(bars, quant.Bar{
			OpenTime: row.OpenTime,
			Open:     row.Open,
			High:     row.High,
			Low:      row.Low,
			Close:    row.Close,
			Volume:   row.Volume,
		})
	}

	spawn := sigbalance.DefaultSpawnPoint
	if cfg.SpawnPointOverride != nil {
		spawn = *cfg.SpawnPointOverride
	}

	return e.buildPlanFromBars(bars, cfg, spawn, "")
}

func (e *EvolutionEngine) buildPlanFromBars(bars []quant.Bar, cfg EpochConfig, spawn quant.SpawnPoint, fingerprintSuffix string) (EvaluablePlan, error) {
	windows, err := quant.BuildCrucibleWindows(bars, defaultWarmupDays)
	if err != nil {
		return EvaluablePlan{}, fmt.Errorf("build crucible windows: %w", err)
	}

	baselines, err := buildDCABaselines(windows, spawn)
	if err != nil {
		return EvaluablePlan{}, err
	}

	spawnFingerprint := fingerprintSpawn(spawn, cfg.LotStepSize, cfg.LotMinQty)
	if fingerprintSuffix != "" {
		spawnFingerprint += "\x00" + fingerprintSuffix
	}

	return EvaluablePlan{
		Pair:             defaultEvolutionSymbol,
		TemplateName:     e.evolvable.StrategyID(),
		Spawn:            spawn,
		LotStep:          cfg.LotStepSize,
		LotMin:           cfg.LotMinQty,
		Windows:          windows,
		DCABaselines:     baselines,
		SpawnFingerprint: spawnFingerprint,
		Bars:             clonePlanBars(bars),
		AggregateCache: map[string]any{
			"total_bars": len(bars),
		},
	}, nil
}

func buildDCABaselines(windows []quant.CrucibleWindow, spawn quant.SpawnPoint) ([]DCABaseline, error) {
	baselines := make([]DCABaseline, 0, len(windows))
	for _, window := range windows {
		evalBars := sliceEvalBars(window)
		if len(evalBars) == 0 {
			return nil, fmt.Errorf("window %s has no evaluation bars", window.Label)
		}
		ghost := quant.SimulateGhostDCA(evalBars, quant.GhostDCAConfig{
			InitialCapitalUSDT: spawn.Policy.InitialCapitalUSDT,
			MonthlyInjectUSDT:  spawn.Policy.MonthlyInjectUSDT,
		})
		baselines = append(baselines, DCABaseline{
			FinalEquity:   ghost.FinalEquity,
			TotalInjected: ghost.TotalInjected,
			MaxDrawdown:   ghost.MaxDrawdown,
			ROI:           ghost.ROI,
		})
	}
	return baselines, nil
}

func (e *EvolutionEngine) initializePopulation(ctx context.Context, popSize int, rng *rand.Rand) ([]Gene, error) {
	population := make([]Gene, 0, popSize)
	seedGene, elites, err := e.loadEliteGenes(ctx)
	if err != nil {
		return nil, err
	}

	population = append(population, seedGene)
	if len(elites) == 0 {
		for len(population) < popSize {
			population = append(population, e.evolvable.Sample(rng))
		}
		return population, nil
	}

	remaining := popSize - 1
	eliteRawCount := remaining / 10
	eliteMutatedCount := remaining * 4 / 10

	for i := 0; i < eliteRawCount && len(population) < popSize; i++ {
		population = append(population, elites[i%len(elites)])
	}
	for i := 0; i < eliteMutatedCount && len(population) < popSize; i++ {
		base := elites[i%len(elites)]
		population = append(population, e.evolvable.Mutate(base, 0.15, 1.5, rng))
	}
	for len(population) < popSize {
		population = append(population, e.evolvable.Sample(rng))
	}

	return population, nil
}

func (e *EvolutionEngine) loadEliteGenes(ctx context.Context) (Gene, []Gene, error) {
	seed := e.evolvable.DecodeElite(nil)

	var champion store.GeneRecord
	championErr := e.db.WithContext(ctx).
		Where("strategy_id = ? AND role = ?", e.evolvable.StrategyID(), store.GeneRoleChampion).
		Order("activated_at DESC, id DESC").
		First(&champion).Error
	if championErr != nil && !errors.Is(championErr, gorm.ErrRecordNotFound) {
		return nil, nil, fmt.Errorf("load champion gene: %w", championErr)
	}
	if championErr == nil {
		seed = e.evolvable.DecodeElite(champion.ParamPack)
	}

	var eliteRows []store.GeneRecord
	if err := e.db.WithContext(ctx).
		Where("strategy_id = ? AND role IN ?", e.evolvable.StrategyID(), []string{store.GeneRoleChampion, store.GeneRoleChallenger}).
		Order("score_total DESC, id DESC").
		Limit(32).
		Find(&eliteRows).Error; err != nil {
		return nil, nil, fmt.Errorf("load elite genes: %w", err)
	}

	elites := make([]Gene, 0, len(eliteRows))
	for _, row := range eliteRows {
		elites = append(elites, e.evolvable.DecodeElite(row.ParamPack))
	}

	return seed, elites, nil
}

func (e *EvolutionEngine) normalizeConfig(cfg EpochConfig) EpochConfig {
	if cfg.OptimizationMode == "" {
		cfg.OptimizationMode = OptimizationModeQuick
	}
	if cfg.OptimizationMode != OptimizationModeQuick && cfg.OptimizationMode != OptimizationModeFull {
		cfg.OptimizationMode = OptimizationModeQuick
	}
	if cfg.PopSize <= 0 {
		cfg.PopSize = e.PopSize
	}
	if cfg.MaxGenerations <= 0 {
		cfg.MaxGenerations = e.MaxGenerations
	}
	if cfg.ScreeningPopSize <= 0 {
		cfg.ScreeningPopSize = minInt(cfg.PopSize, 100)
	}
	if cfg.ScreeningPopSize < 10 {
		cfg.ScreeningPopSize = 10
	}
	if cfg.ScreeningPopSize > cfg.PopSize {
		cfg.ScreeningPopSize = cfg.PopSize
	}
	if cfg.ScreeningGenerations <= 0 {
		cfg.ScreeningGenerations = minInt(cfg.MaxGenerations, 8)
	}
	if cfg.ScreeningGenerations < 1 {
		cfg.ScreeningGenerations = 1
	}
	if cfg.ScreeningGenerations > cfg.MaxGenerations {
		cfg.ScreeningGenerations = cfg.MaxGenerations
	}
	if cfg.ScreeningTopN <= 0 {
		cfg.ScreeningTopN = minInt(cfg.ScreeningPopSize, 20)
	}
	if cfg.ScreeningTopN > cfg.ScreeningPopSize {
		cfg.ScreeningTopN = cfg.ScreeningPopSize
	}
	if cfg.WalkForwardEnabled {
		if cfg.WalkForwardFolds <= 0 {
			cfg.WalkForwardFolds = 3
		}
		if cfg.WalkForwardFolds > 8 {
			cfg.WalkForwardFolds = 8
		}
		if cfg.WalkForwardTrainDays <= 0 {
			cfg.WalkForwardTrainDays = 1825
		}
		if cfg.WalkForwardTrainDays < 183 {
			cfg.WalkForwardTrainDays = 183
		}
		if cfg.WalkForwardForwardDays <= 0 {
			cfg.WalkForwardForwardDays = 183
		}
		if cfg.WalkForwardForwardDays < 30 {
			cfg.WalkForwardForwardDays = 30
		}
		if cfg.WalkForwardPopSize <= 0 {
			cfg.WalkForwardPopSize = minInt(cfg.PopSize, 80)
		}
		if cfg.WalkForwardPopSize < 10 {
			cfg.WalkForwardPopSize = 10
		}
		if cfg.PopSize >= 10 && cfg.WalkForwardPopSize > cfg.PopSize {
			cfg.WalkForwardPopSize = cfg.PopSize
		}
		if cfg.WalkForwardGenerations <= 0 {
			cfg.WalkForwardGenerations = minInt(cfg.MaxGenerations, 5)
		}
		if cfg.WalkForwardGenerations < 1 {
			cfg.WalkForwardGenerations = 1
		}
		if cfg.WalkForwardGenerations > cfg.MaxGenerations {
			cfg.WalkForwardGenerations = cfg.MaxGenerations
		}
	}
	if cfg.LotStepSize <= 0 {
		cfg.LotStepSize = defaultLotStep
	}
	if cfg.LotMinQty <= 0 {
		cfg.LotMinQty = defaultLotMinQty
	}
	return cfg
}

func sortPopulation(population []Gene, fitnesses []FitnessResult) ([]Gene, []FitnessResult) {
	items := make([]candidate, 0, len(population))
	for i := range population {
		items = append(items, candidate{Gene: population[i], Fitness: fitnesses[i]})
	}
	sort.Slice(items, func(i, j int) bool {
		return items[i].Fitness.ScoreTotal > items[j].Fitness.ScoreTotal
	})

	sortedPopulation := make([]Gene, len(items))
	sortedFitnesses := make([]FitnessResult, len(items))
	for i, item := range items {
		sortedPopulation[i] = item.Gene
		sortedFitnesses[i] = item.Fitness
	}
	return sortedPopulation, sortedFitnesses
}

func topPopulationGenes(population []Gene, limit int) []Gene {
	if limit <= 0 || limit > len(population) {
		limit = len(population)
	}
	out := make([]Gene, limit)
	copy(out, population[:limit])
	return out
}

func topPopulationFitnesses(fitnesses []FitnessResult, limit int) []FitnessResult {
	if limit <= 0 || limit > len(fitnesses) {
		limit = len(fitnesses)
	}
	out := make([]FitnessResult, limit)
	copy(out, fitnesses[:limit])
	return out
}

func walkForwardCandidateLimit(cfg EpochConfig, populationSize int) int {
	if populationSize <= 0 {
		return 0
	}
	limit := cfg.ScreeningTopN
	if limit <= 0 {
		limit = 20
	}
	if cfg.WalkForwardPopSize > 0 {
		limit = minInt(limit, cfg.WalkForwardPopSize)
	}
	return minInt(limit, populationSize)
}

func planForWindowLabels(plan EvaluablePlan, labels ...string) (EvaluablePlan, error) {
	labelSet := make(map[string]struct{}, len(labels))
	for _, label := range labels {
		labelSet[label] = struct{}{}
	}
	out := plan
	out.Windows = make([]quant.CrucibleWindow, 0, len(labels))
	out.DCABaselines = make([]DCABaseline, 0, len(labels))
	for i, window := range plan.Windows {
		if _, ok := labelSet[window.Label]; !ok {
			continue
		}
		if i >= len(plan.DCABaselines) {
			return EvaluablePlan{}, fmt.Errorf("missing DCA baseline for window %s", window.Label)
		}
		out.Windows = append(out.Windows, window)
		out.DCABaselines = append(out.DCABaselines, plan.DCABaselines[i])
	}
	if len(out.Windows) != len(labels) {
		return EvaluablePlan{}, fmt.Errorf("cannot build screening plan: wanted %v, got %d windows", labels, len(out.Windows))
	}
	return out, nil
}

func fingerprintSpawn(spawn quant.SpawnPoint, lotStep, lotMin float64) string {
	payload, err := json.Marshal(struct {
		Spawn   quant.SpawnPoint `json:"spawn"`
		LotStep float64          `json:"lot_step"`
		LotMin  float64          `json:"lot_min"`
	}{
		Spawn:   spawn,
		LotStep: lotStep,
		LotMin:  lotMin,
	})
	if err != nil {
		return ""
	}
	hasher := fnv.New64a()
	_, _ = hasher.Write(payload)
	return hashString(hasher.Sum64())
}

func aggregateCacheKey(fingerprint string, plan EvaluablePlan) string {
	key := fingerprint + "\x00" + plan.SpawnFingerprint
	for _, window := range plan.Windows {
		key += "\x00" + window.Label
	}
	return key
}

func sliceEvalBars(window quant.CrucibleWindow) []quant.Bar {
	startIdx := -1
	for i, bar := range window.Bars {
		if bar.OpenTime >= window.EvalStartMS {
			startIdx = i
			break
		}
	}
	if startIdx == -1 {
		return nil
	}

	out := make([]quant.Bar, len(window.Bars[startIdx:]))
	copy(out, window.Bars[startIdx:])
	return out
}

func clonePlanBars(bars []quant.Bar) []quant.Bar {
	out := make([]quant.Bar, len(bars))
	copy(out, bars)
	return out
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}
