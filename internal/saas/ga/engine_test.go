package ga

import (
	"context"
	"encoding/json"
	"fmt"
	"math"
	"math/rand"
	"testing"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"

	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
)

type stubEvolvable struct {
	sampleGenes   []int
	sampleIndex   int
	constantScore *float64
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

func (s *stubEvolvable) Evaluate(_ context.Context, gene Gene, _ EvaluablePlan) (FitnessResult, error) {
	if s.constantScore != nil {
		return FitnessResult{ScoreTotal: *s.constantScore}, nil
	}
	return FitnessResult{ScoreTotal: float64(gene.(int))}, nil
}

func (s *stubEvolvable) DecodeElite(_ []byte) Gene {
	return 100
}

func (s *stubEvolvable) EncodeResult(gene Gene, _ *quant.SpawnPoint) ([]byte, error) {
	return json.Marshal(gene)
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
