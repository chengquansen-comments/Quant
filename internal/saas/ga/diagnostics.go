package ga

import (
	"context"
	"sort"
	"sync"
	"time"

	"quantsaas/internal/quant"
)

type EpochDiagnostics struct {
	TotalDurationMS          int64          `json:"total_duration_ms"`
	GenerationsCompleted     int            `json:"generations_completed"`
	PopulationSize           int            `json:"population_size"`
	EvaluatedIndividuals     int            `json:"evaluated_individuals"`
	FitnessCacheHits         int            `json:"fitness_cache_hits"`
	FitnessCacheMisses       int            `json:"fitness_cache_misses"`
	FitnessSingleflightWaits int            `json:"fitness_singleflight_waits"`
	WindowCacheHits          int            `json:"window_cache_hits"`
	WindowCacheMisses        int            `json:"window_cache_misses"`
	WindowSingleflightWaits  int            `json:"window_singleflight_waits"`
	FatalShortcutCount       int            `json:"fatal_shortcut_count"`
	PerWindowEvaluationCount map[string]int `json:"per_window_evaluation_count"`
	AverageEvaluationMS      float64        `json:"average_evaluation_ms"`
	P95EvaluationMS          float64        `json:"p95_evaluation_ms"`
	DuplicatesRemoved        int            `json:"duplicates_removed"`
	ScreeningMode            string         `json:"screening_mode,omitempty"`
	FullReviewCount          int            `json:"full_review_count,omitempty"`
}

type EpochStats struct {
	mu sync.Mutex

	startedAt time.Time

	generationsCompleted int
	populationSize       int
	evaluatedIndividuals int

	fitnessCacheHits   int
	fitnessCacheMisses int
	fitnessWaits       int

	windowCacheHits   int
	windowCacheMisses int
	windowWaits       int

	fatalShortcuts    int
	perWindowCount    map[string]int
	evalDurations     []int64
	duplicatesRemoved int
	screeningMode     string
	fullReviewCount   int
}

func NewEpochStats(populationSize int, screeningMode string) *EpochStats {
	return &EpochStats{
		startedAt:      time.Now(),
		populationSize: populationSize,
		perWindowCount: make(map[string]int),
		screeningMode:  screeningMode,
		evalDurations:  make([]int64, 0, populationSize),
	}
}

func (s *EpochStats) recordFitnessHit(waited bool) {
	if s == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.fitnessCacheHits++
	if waited {
		s.fitnessWaits++
	}
}

func (s *EpochStats) recordFitnessMiss() {
	if s == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.fitnessCacheMisses++
}

func (s *EpochStats) recordWindowHit(waited bool) {
	if s == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.windowCacheHits++
	if waited {
		s.windowWaits++
	}
}

func (s *EpochStats) recordWindowMiss() {
	if s == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.windowCacheMisses++
}

func (s *EpochStats) recordWindowEvaluation(label string, duration time.Duration) {
	if s == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.perWindowCount[label]++
	s.evalDurations = append(s.evalDurations, duration.Milliseconds())
}

func (s *EpochStats) recordAggregateEvaluation(duration time.Duration) {
	if s == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.evaluatedIndividuals++
	s.evalDurations = append(s.evalDurations, duration.Milliseconds())
}

func (s *EpochStats) recordFatalShortcut() {
	if s == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.fatalShortcuts++
}

func (s *EpochStats) addDuplicatesRemoved(count int) {
	if s == nil || count <= 0 {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.duplicatesRemoved += count
}

func (s *EpochStats) setGenerationsCompleted(count int) {
	if s == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if count > s.generationsCompleted {
		s.generationsCompleted = count
	}
}

func (s *EpochStats) setFullReviewCount(count int) {
	if s == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.fullReviewCount = count
}

func (s *EpochStats) Snapshot() EpochDiagnostics {
	if s == nil {
		return EpochDiagnostics{PerWindowEvaluationCount: map[string]int{}}
	}
	s.mu.Lock()
	defer s.mu.Unlock()

	perWindow := make(map[string]int, len(s.perWindowCount))
	for key, value := range s.perWindowCount {
		perWindow[key] = value
	}
	durations := append([]int64(nil), s.evalDurations...)
	sort.Slice(durations, func(i, j int) bool { return durations[i] < durations[j] })

	avg := 0.0
	p95 := 0.0
	if len(durations) > 0 {
		sum := int64(0)
		for _, duration := range durations {
			sum += duration
		}
		avg = float64(sum) / float64(len(durations))
		p95Idx := int(float64(len(durations)-1) * 0.95)
		p95 = float64(durations[p95Idx])
	}

	return EpochDiagnostics{
		TotalDurationMS:          time.Since(s.startedAt).Milliseconds(),
		GenerationsCompleted:     s.generationsCompleted,
		PopulationSize:           s.populationSize,
		EvaluatedIndividuals:     s.evaluatedIndividuals,
		FitnessCacheHits:         s.fitnessCacheHits,
		FitnessCacheMisses:       s.fitnessCacheMisses,
		FitnessSingleflightWaits: s.fitnessWaits,
		WindowCacheHits:          s.windowCacheHits,
		WindowCacheMisses:        s.windowCacheMisses,
		WindowSingleflightWaits:  s.windowWaits,
		FatalShortcutCount:       s.fatalShortcuts,
		PerWindowEvaluationCount: perWindow,
		AverageEvaluationMS:      avg,
		P95EvaluationMS:          p95,
		DuplicatesRemoved:        s.duplicatesRemoved,
		ScreeningMode:            s.screeningMode,
		FullReviewCount:          s.fullReviewCount,
	}
}

type windowFitness struct {
	result      quant.CrucibleResult
	maxDrawdown float64
	fatal       bool
}

type windowFitnessCache struct {
	entries sync.Map
	stats   *EpochStats
}

type windowFitnessCacheEntry struct {
	result windowFitness
	err    error
	ready  chan struct{}
}

func newWindowFitnessCache(stats *EpochStats) *windowFitnessCache {
	return &windowFitnessCache{stats: stats}
}

func (c *windowFitnessCache) getOrEvaluate(ctx context.Context, key string, evaluate func() (windowFitness, error)) (windowFitness, error) {
	if c == nil {
		return evaluate()
	}

	entry := &windowFitnessCacheEntry{ready: make(chan struct{})}
	actual, loaded := c.entries.LoadOrStore(key, entry)
	cached := actual.(*windowFitnessCacheEntry)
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
				c.stats.recordWindowHit(waited)
			}
			return cached.result, cached.err
		case <-ctx.Done():
			return windowFitness{}, ctx.Err()
		}
	}

	if c.stats != nil {
		c.stats.recordWindowMiss()
	}
	result, err := evaluate()
	entry.result = result
	entry.err = err
	close(entry.ready)
	return result, err
}
