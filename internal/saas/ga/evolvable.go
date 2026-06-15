package ga

import (
	"context"
	"math/rand"

	"quantsaas/internal/quant"
)

const FatalScore = -99999.0

type Gene = any

type DCABaseline struct {
	FinalEquity   float64 `json:"final_equity"`
	TotalInjected float64 `json:"total_injected"`
	MaxDrawdown   float64 `json:"max_drawdown"`
	ROI           float64 `json:"roi"`
}

type FitnessResult struct {
	ScoreTotal    float64                `json:"score_total"`
	MaxDrawdown   float64                `json:"max_drawdown"`
	Windows       []quant.CrucibleResult `json:"windows"`
	OverfitReport *OverfitReport         `json:"overfit_report,omitempty"`
}

type OverfitReport struct {
	Status                     string                   `json:"status"`
	CanPromote                 bool                     `json:"can_promote"`
	ManualReviewRequired       bool                     `json:"manual_review_required"`
	AutoPromoteLevel           string                   `json:"auto_promote_level"`
	Summary                    string                   `json:"summary"`
	ScoringProfile             string                   `json:"scoring_profile,omitempty"`
	WindowCount                int                      `json:"window_count"`
	WorstWindow                string                   `json:"worst_window,omitempty"`
	WorstSliceScore            float64                  `json:"worst_slice_score"`
	BestWindow                 string                   `json:"best_window,omitempty"`
	BestSliceScore             float64                  `json:"best_slice_score"`
	ScoreMean                  float64                  `json:"score_mean"`
	ScoreStdDev                float64                  `json:"score_std_dev"`
	ScoreRange                 float64                  `json:"score_range"`
	NegativeWindowCount        int                      `json:"negative_window_count"`
	FatalWindowCount           int                      `json:"fatal_window_count"`
	DCAUnderperformWindowCount int                      `json:"dca_underperform_window_count"`
	MaxExcessDrawdown          float64                  `json:"max_excess_drawdown"`
	AverageExcessDrawdown      float64                  `json:"average_excess_drawdown"`
	MaxAbsoluteDrawdown        float64                  `json:"max_absolute_drawdown"`
	RecentNegativeWindowCount  int                      `json:"recent_negative_window_count"`
	WalkForwardReport          *WalkForwardReport       `json:"walk_forward_report,omitempty"`
	Warnings                   []string                 `json:"warnings,omitempty"`
	ValidationStages           []OverfitValidationStage `json:"validation_stages"`
}

type OverfitValidationStage struct {
	Name   string `json:"name"`
	Status string `json:"status"`
	Reason string `json:"reason"`
}

type WalkForwardReport struct {
	Enabled                  bool                    `json:"enabled"`
	Status                   string                  `json:"status"`
	Summary                  string                  `json:"summary"`
	FoldCount                int                     `json:"fold_count"`
	PassedFoldCount          int                     `json:"passed_fold_count"`
	ForwardWinRate           float64                 `json:"forward_win_rate"`
	AverageTrainScore        float64                 `json:"average_train_score"`
	AverageForwardScore      float64                 `json:"average_forward_score"`
	AverageGeneralizationGap float64                 `json:"average_generalization_gap"`
	WorstForwardScore        float64                 `json:"worst_forward_score"`
	WorstForwardFold         int                     `json:"worst_forward_fold"`
	MaxForwardDrawdown       float64                 `json:"max_forward_drawdown"`
	FailureCount             int                     `json:"failure_count"`
	SelectionCandidateCount  int                     `json:"selection_candidate_count,omitempty"`
	SelectedCandidateRank    int                     `json:"selected_candidate_rank,omitempty"`
	SelectedBaseScore        float64                 `json:"selected_base_score,omitempty"`
	SelectedAdjustedScore    float64                 `json:"selected_adjusted_score,omitempty"`
	Folds                    []WalkForwardFoldResult `json:"folds"`
}

type WalkForwardFoldResult struct {
	Fold               int                    `json:"fold"`
	TrainStartMS       int64                  `json:"train_start_ms"`
	TrainEndMS         int64                  `json:"train_end_ms"`
	ForwardStartMS     int64                  `json:"forward_start_ms"`
	ForwardEndMS       int64                  `json:"forward_end_ms"`
	TrainScore         float64                `json:"train_score"`
	ForwardScore       float64                `json:"forward_score"`
	GeneralizationGap  float64                `json:"generalization_gap"`
	ForwardMaxDrawdown float64                `json:"forward_max_drawdown"`
	ForwardWindows     []quant.CrucibleResult `json:"forward_windows,omitempty"`
	Status             string                 `json:"status"`
}

type EvaluablePlan struct {
	Pair             string                 `json:"pair"`
	TemplateName     string                 `json:"template_name"`
	Spawn            quant.SpawnPoint       `json:"spawn"`
	LotStep          float64                `json:"lot_step"`
	LotMin           float64                `json:"lot_min"`
	Windows          []quant.CrucibleWindow `json:"windows"`
	DCABaselines     []DCABaseline          `json:"dca_baselines"`
	AggregateCache   map[string]any         `json:"aggregate_cache,omitempty"`
	SpawnFingerprint string                 `json:"spawn_fingerprint,omitempty"`
	Bars             []quant.Bar            `json:"-"`
	WindowCache      *windowFitnessCache    `json:"-"`
	Stats            *EpochStats            `json:"-"`
}

type EvolvableStrategy interface {
	StrategyID() string
	Sample(rng *rand.Rand) Gene
	Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene
	Crossover(parentA, parentB Gene, rng *rand.Rand) Gene
	Fingerprint(gene Gene) string
	Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error)
	DecodeElite(raw []byte) Gene
	EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error)
}
