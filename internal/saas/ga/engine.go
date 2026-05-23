package ga

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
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
	Generation          int     `json:"generation"`
	BestScore           float64 `json:"best_score"`
	MutationProbability float64 `json:"mutation_probability"`
	MutationScale       float64 `json:"mutation_scale"`
}

type EpochConfig struct {
	PopSize            int
	MaxGenerations     int
	LotStepSize        float64
	LotMinQty          float64
	OnProgress         func(ProgressUpdate)
	SpawnPointOverride *quant.SpawnPoint
}

type EpochResult struct {
	ChallengerID uint          `json:"challenger_id"`
	BestFitness  FitnessResult `json:"best_fitness"`
}

type candidate struct {
	Gene    Gene
	Fitness FitnessResult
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
	plan, err := e.buildPlan(ctx, cfg)
	if err != nil {
		return EpochResult{}, err
	}

	rng := rand.New(rand.NewSource(time.Now().UnixNano()))
	population, err := e.initializePopulation(ctx, cfg.PopSize, rng)
	if err != nil {
		return EpochResult{}, err
	}

	fitnesses, err := e.evaluatePopulation(ctx, population, plan)
	if err != nil {
		return EpochResult{}, err
	}
	population, fitnesses = sortPopulation(population, fitnesses)

	bestGene := population[0]
	bestFitness := fitnesses[0]
	mutProb := e.MutationProbability
	mutScale := e.MutationScale
	patienceCount := 0

	if cfg.OnProgress != nil {
		cfg.OnProgress(ProgressUpdate{
			Generation:          0,
			BestScore:           bestFitness.ScoreTotal,
			MutationProbability: mutProb,
			MutationScale:       mutScale,
		})
	}

	for generation := 1; generation < cfg.MaxGenerations; generation++ {
		nextPopulation := e.buildNextPopulation(population, fitnesses, cfg.PopSize, mutProb, mutScale, rng)

		fitnesses, err = e.evaluatePopulation(ctx, nextPopulation, plan)
		if err != nil {
			return EpochResult{}, err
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
				break
			}
			mutProb = nextMutProb
			mutScale = nextMutScale
		}

		if cfg.OnProgress != nil {
			cfg.OnProgress(ProgressUpdate{
				Generation:          generation,
				BestScore:           fitnesses[0].ScoreTotal,
				MutationProbability: mutProb,
				MutationScale:       mutScale,
			})
		}
	}

	if fitnesses[0].ScoreTotal > bestFitness.ScoreTotal {
		bestGene = population[0]
		bestFitness = fitnesses[0]
	}

	payload, err := e.evolvable.EncodeResult(bestGene, &plan.Spawn)
	if err != nil {
		return EpochResult{}, fmt.Errorf("encode epoch result: %w", err)
	}
	windowScores, err := json.Marshal(bestFitness.Windows)
	if err != nil {
		return EpochResult{}, fmt.Errorf("marshal window scores: %w", err)
	}

	record := store.GeneRecord{
		StrategyID:   e.evolvable.StrategyID(),
		Role:         store.GeneRoleChallenger,
		ParamPack:    payload,
		ScoreTotal:   bestFitness.ScoreTotal,
		MaxDrawdown:  bestFitness.MaxDrawdown,
		WindowScores: windowScores,
	}
	if err := e.db.WithContext(ctx).Create(&record).Error; err != nil {
		return EpochResult{}, fmt.Errorf("persist challenger gene: %w", err)
	}

	return EpochResult{
		ChallengerID: record.ID,
		BestFitness:  bestFitness,
	}, nil
}

func (e *EvolutionEngine) evaluatePopulation(ctx context.Context, population []Gene, plan EvaluablePlan) ([]FitnessResult, error) {
	if len(population) == 0 {
		return nil, nil
	}

	type job struct {
		index int
	}

	results := make([]FitnessResult, len(population))
	jobs := make(chan job, len(population))
	errCh := make(chan error, 1)
	cache := sync.Map{}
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

			fingerprint := e.evolvable.Fingerprint(population[task.index])
			if cached, ok := cache.Load(fingerprint); ok {
				results[task.index] = cached.(FitnessResult)
				continue
			}

			fitness, err := e.evolvable.Evaluate(ctx, population[task.index], plan)
			if err != nil {
				select {
				case errCh <- err:
				default:
				}
				return
			}
			cache.Store(fingerprint, fitness)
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

	windows, err := quant.BuildCrucibleWindows(bars, defaultWarmupDays)
	if err != nil {
		return EvaluablePlan{}, fmt.Errorf("build crucible windows: %w", err)
	}

	spawn := sigbalance.DefaultSpawnPoint
	if cfg.SpawnPointOverride != nil {
		spawn = *cfg.SpawnPointOverride
	}

	baselines := make([]DCABaseline, 0, len(windows))
	for _, window := range windows {
		evalBars := sliceEvalBars(window)
		if len(evalBars) == 0 {
			return EvaluablePlan{}, fmt.Errorf("window %s has no evaluation bars", window.Label)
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

	return EvaluablePlan{
		Pair:         defaultEvolutionSymbol,
		TemplateName: e.evolvable.StrategyID(),
		Spawn:        spawn,
		LotStep:      cfg.LotStepSize,
		LotMin:       cfg.LotMinQty,
		Windows:      windows,
		DCABaselines: baselines,
		AggregateCache: map[string]any{
			"total_bars": len(bars),
		},
	}, nil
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
	if cfg.PopSize <= 0 {
		cfg.PopSize = e.PopSize
	}
	if cfg.MaxGenerations <= 0 {
		cfg.MaxGenerations = e.MaxGenerations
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

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}
