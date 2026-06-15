package main

import (
	"database/sql"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"time"

	"gorm.io/driver/postgres"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
	_ "modernc.org/sqlite"

	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"
)

const (
	modelTypeAllocation = "allocation"
	modelTypeReturn     = "return"
	sourceAllocationV1  = "source:allocation_aligned_alpha,runtime_high_capital_structural_router_v14,guard:pass"
	sourceReturnR48     = "return:39,source:r48,target:R48,runtime_guard_pass:true,variant:public_high_085_mid_100"
)

type allocationAlignedSummary struct {
	Rows               int            `json:"rows"`
	BaselineGeneID     uint           `json:"baseline_gene_id,omitempty"`
	BaselineModel      string         `json:"baseline_model,omitempty"`
	BaselineMetrics    alignedMetrics `json:"baseline_metrics"`
	BaselineHighTier   alignedMetrics `json:"baseline_high_tier_metrics"`
	BestCandidate      string         `json:"best_candidate"`
	BestMetrics        alignedMetrics `json:"best_metrics"`
	BestHighTier       alignedMetrics `json:"best_high_tier_metrics"`
	PromotionCandidate bool           `json:"promotion_candidate"`
	PromotionReason    string         `json:"promotion_reason"`
}

type alignedMetrics struct {
	Count                     int     `json:"count"`
	LotsMAE                   float64 `json:"lots_mae"`
	AmountErrorHKD            float64 `json:"amount_error_hkd"`
	AllocationRateMAE         float64 `json:"allocation_rate_mae"`
	UnderPredictionRate       float64 `json:"under_prediction_rate"`
	SevereUnderPredictionRate float64 `json:"severe_under_prediction_rate"`
	OverPredictionRate        float64 `json:"over_prediction_rate"`
	PredictedMeanLots         float64 `json:"predicted_mean_lots"`
	ActualMeanLots            float64 `json:"actual_mean_lots"`
}

type r48ReturnCandidate struct {
	ModelKey                  string                          `json:"model_key"`
	VariantKey                string                          `json:"variant_key"`
	Status                    string                          `json:"status"`
	CanPromote                bool                            `json:"can_promote"`
	ManualReviewRequired      bool                            `json:"manual_review_required"`
	AutoPromoteLevel          string                          `json:"auto_promote_level"`
	SelectionMode             string                          `json:"selection_mode"`
	LeakageGuardPass          bool                            `json:"leakage_guard_pass"`
	TrainRows                 int                             `json:"train_rows"`
	FitRows                   int                             `json:"fit_rows"`
	ValidationRows            int                             `json:"validation_rows"`
	TestRows                  int                             `json:"test_rows"`
	LiveFeatureAllowlist      []string                        `json:"live_feature_allowlist"`
	TrainMetrics              returnMetrics                   `json:"train_metrics"`
	ValidationMetrics         returnMetrics                   `json:"validation_metrics"`
	TestMetrics               returnMetrics                   `json:"test_metrics"`
	TestBaselineMetrics       map[string]returnMetrics        `json:"test_baseline_metrics"`
	ValidationSegmentGuard    segmentGuard                    `json:"validation_segment_guard"`
	TestSegmentGuard          segmentGuard                    `json:"test_segment_guard"`
	TrainTestGuardPass        bool                            `json:"train_test_guard_pass"`
	TrainTestGuardReason      string                          `json:"train_test_guard_reason"`
	BreakthroughPass          bool                            `json:"breakthrough_pass"`
	BreakthroughReason        string                          `json:"breakthrough_reason"`
	DiagnosticBestTestVariant string                          `json:"diagnostic_best_test_variant"`
	DiagnosticBestTestStatus  string                          `json:"diagnostic_best_test_status"`
	OverfitReport             r48ReturnCandidateOverfitReport `json:"overfit_report"`
}

type returnMetrics struct {
	Count                           int     `json:"count"`
	ReturnMAE                       float64 `json:"return_mae"`
	ReturnRMSE                      float64 `json:"return_rmse"`
	DirectionAccuracy               float64 `json:"direction_accuracy"`
	PositivePrecision               float64 `json:"positive_precision"`
	NegativePrecision               float64 `json:"negative_precision"`
	TailLossCapture                 float64 `json:"tail_loss_capture"`
	EVRankCorrelation               float64 `json:"ev_rank_correlation"`
	ExpectedNetProfitErrorHKD       float64 `json:"expected_net_profit_error_hkd"`
	TopKEVHitRate                   float64 `json:"top_k_ev_hit_rate"`
	LossIPOAvoidanceRate            float64 `json:"loss_ipo_avoidance_rate"`
	SameBatchBestPickRate           float64 `json:"same_batch_best_pick_rate"`
	PairwiseAccuracy                float64 `json:"pairwise_accuracy"`
	PortfolioExpectedNetProfitError float64 `json:"portfolio_expected_net_profit_error"`
	BreakRecall                     float64 `json:"break_recall"`
	MeanPredictedReturn             float64 `json:"mean_predicted_return"`
	MeanActualReturn                float64 `json:"mean_actual_return"`
	ActiveCount                     int     `json:"active_count"`
}

type segmentGuard struct {
	Split            string  `json:"split"`
	GuardedSegments  int     `json:"guarded_segments"`
	FailureCount     int     `json:"failure_count"`
	Pass             bool    `json:"pass"`
	Reason           string  `json:"reason"`
	SelectionPenalty float64 `json:"selection_penalty"`
}

type r48ReturnCandidateOverfitReport struct {
	Status                         string               `json:"status"`
	CanPromote                     bool                 `json:"can_promote"`
	ManualReviewRequired           bool                 `json:"manual_review_required"`
	AutoPromoteLevel               string               `json:"auto_promote_level"`
	SelectionUsesTestData          bool                 `json:"selection_uses_test_data"`
	LiveFeaturesUsePostListingData bool                 `json:"live_features_use_post_listing_data"`
	ValidationStages               []r48ValidationStage `json:"validation_stages"`
}

type r48ValidationStage struct {
	Name   string `json:"name"`
	Status string `json:"status"`
	Reason string `json:"reason"`
}

type promotionReport struct {
	GeneratedAt                time.Time `json:"generated_at"`
	DryRun                     bool      `json:"dry_run"`
	Promoted                   bool      `json:"promoted"`
	Created                    bool      `json:"created"`
	Updated                    bool      `json:"updated"`
	GeneID                     uint      `json:"gene_id,omitempty"`
	DisplayID                  string    `json:"display_id,omitempty"`
	ModelType                  string    `json:"model_type,omitempty"`
	Role                       string    `json:"role,omitempty"`
	RetiredChampionIDs         []uint    `json:"retired_champion_ids,omitempty"`
	BackupPath                 string    `json:"backup_path,omitempty"`
	SourceModels               string    `json:"source_models,omitempty"`
	AllocationProductionModel  string    `json:"allocation_production_model,omitempty"`
	AllocationModelVersion     string    `json:"allocation_model_version,omitempty"`
	AllocationPrimaryMetric    string    `json:"allocation_primary_metric,omitempty"`
	ReturnProductionModel      string    `json:"return_production_model,omitempty"`
	ReturnModelVersion         string    `json:"return_model_version,omitempty"`
	ReturnVariant              string    `json:"return_variant,omitempty"`
	PromotionReason            string    `json:"promotion_reason,omitempty"`
	PromotionGuardReason       string    `json:"promotion_guard_reason,omitempty"`
	LotsMAE                    float64   `json:"lots_mae,omitempty"`
	HighTierLotsMAE            float64   `json:"high_tier_lots_mae,omitempty"`
	AmountErrorHKD             float64   `json:"amount_error_hkd,omitempty"`
	HighTierAmountErrorHKD     float64   `json:"high_tier_amount_error_hkd,omitempty"`
	OverPredictionRate         float64   `json:"over_prediction_rate,omitempty"`
	HighTierOverPredictionRate float64   `json:"high_tier_over_prediction_rate,omitempty"`
	SevereUnderPredictionRate  float64   `json:"severe_under_prediction_rate,omitempty"`
	ReturnEVRankCorrelation    float64   `json:"return_ev_rank_correlation,omitempty"`
	ReturnTopKHitRate          float64   `json:"return_top_k_hit_rate,omitempty"`
	ReturnNetErrorHKD          float64   `json:"return_net_error_hkd,omitempty"`
	ReturnPortfolioErrorHKD    float64   `json:"return_portfolio_error_hkd,omitempty"`
}

func main() {
	var (
		dsn         = flag.String("database-dsn", "sqlite://H:/Quant/data/local/quantsaas.db", "database DSN")
		summaryPath = flag.String("allocation-summary", "data/hkipo/allocation_aligned_alpha_summary.json", "allocation aligned alpha summary JSON path")
		reportPath  = flag.String("report-json", "data/hkipo/passed_model_promotion_summary.json", "promotion report JSON path")
		mdPath      = flag.String("report-md", "data/hkipo/passed_model_promotion_report.md", "promotion report markdown path")
		returnPath  = flag.String("return-candidate", "", "optional R48 return candidate JSON path; when set, promote the return model instead of allocation")
		dryRun      = flag.Bool("dry-run", false, "print and write report without mutating the database")
	)
	flag.Parse()

	var report promotionReport
	var err error
	if strings.TrimSpace(*returnPath) != "" {
		report, err = promoteReturnCandidate(*dsn, *returnPath, *dryRun)
	} else {
		report, err = promotePassedModels(*dsn, *summaryPath, *dryRun)
	}
	if err != nil {
		fmt.Fprintf(os.Stderr, "promote passed hkipo models: %v\n", err)
		os.Exit(1)
	}
	if err := writeJSON(*reportPath, report); err != nil {
		fmt.Fprintf(os.Stderr, "write promotion report: %v\n", err)
		os.Exit(1)
	}
	if err := writeFile(*mdPath, []byte(renderMarkdown(report))); err != nil {
		fmt.Fprintf(os.Stderr, "write promotion markdown: %v\n", err)
		os.Exit(1)
	}
	fmt.Printf("promoted=%t gene=%s role=%s model_type=%s allocation_model=%s return_model=%s backup=%s\n", report.Promoted, report.DisplayID, report.Role, report.ModelType, report.AllocationProductionModel, report.ReturnModelVersion, report.BackupPath)
	fmt.Printf("wrote %s\n", *reportPath)
	fmt.Printf("wrote %s\n", *mdPath)
}

func promotePassedModels(dsn string, summaryPath string, dryRun bool) (promotionReport, error) {
	summary, err := loadAllocationSummary(summaryPath)
	if err != nil {
		return promotionReport{}, err
	}
	now := time.Now().UTC()
	if alreadyPromotedAllocationSummary(summary) {
		return promotionReport{
			GeneratedAt:                now,
			DryRun:                     dryRun,
			Promoted:                   true,
			GeneID:                     summary.BaselineGeneID,
			DisplayID:                  allocationDisplayID(summary.BaselineGeneID),
			ModelType:                  modelTypeAllocation,
			Role:                       store.GeneRoleChampion,
			SourceModels:               sourceAllocationV1,
			AllocationProductionModel:  hkipo.AllocationEvaluationModelHighCapitalV14,
			AllocationModelVersion:     hkipo.AllocationModelVersionHighCapitalV14,
			AllocationPrimaryMetric:    "high_tier_lots_mae",
			PromotionReason:            summary.PromotionReason,
			PromotionGuardReason:       "current_allocation_champion_already_active",
			LotsMAE:                    summary.BaselineMetrics.LotsMAE,
			HighTierLotsMAE:            summary.BaselineHighTier.LotsMAE,
			AmountErrorHKD:             summary.BaselineMetrics.AmountErrorHKD,
			HighTierAmountErrorHKD:     summary.BaselineHighTier.AmountErrorHKD,
			OverPredictionRate:         summary.BaselineMetrics.OverPredictionRate,
			HighTierOverPredictionRate: summary.BaselineHighTier.OverPredictionRate,
			SevereUnderPredictionRate:  summary.BaselineHighTier.SevereUnderPredictionRate,
		}, nil
	}
	if !summary.PromotionCandidate {
		return promotionReport{}, fmt.Errorf("allocation aligned alpha guard did not pass: candidate=%t reason=%s",
			summary.PromotionCandidate,
			summary.PromotionReason,
		)
	}
	if summary.BestCandidate != "runtime_high_capital_structural_router_v14" {
		return promotionReport{}, fmt.Errorf("best aligned alpha candidate is not runtime-supported v14: %s", summary.BestCandidate)
	}

	report := promotionReport{
		GeneratedAt:                now,
		DryRun:                     dryRun,
		SourceModels:               sourceAllocationV1,
		ModelType:                  modelTypeAllocation,
		AllocationProductionModel:  hkipo.AllocationEvaluationModelHighCapitalV14,
		AllocationModelVersion:     hkipo.AllocationModelVersionHighCapitalV14,
		AllocationPrimaryMetric:    "high_tier_lots_mae",
		PromotionReason:            summary.PromotionReason,
		PromotionGuardReason:       "runtime_aligned_alpha_guard_pass",
		LotsMAE:                    summary.BestMetrics.LotsMAE,
		HighTierLotsMAE:            summary.BestHighTier.LotsMAE,
		AmountErrorHKD:             summary.BestMetrics.AmountErrorHKD,
		HighTierAmountErrorHKD:     summary.BestHighTier.AmountErrorHKD,
		OverPredictionRate:         summary.BestMetrics.OverPredictionRate,
		HighTierOverPredictionRate: summary.BestHighTier.OverPredictionRate,
		SevereUnderPredictionRate:  summary.BestHighTier.SevereUnderPredictionRate,
	}

	db, sqlDB, label, err := openDB(dsn)
	if err != nil {
		return promotionReport{}, err
	}
	defer sqlDB.Close()

	if label == "sqlite" && !dryRun {
		backupPath, err := backupSQLite(sqlDB, dsn, now)
		if err != nil {
			return promotionReport{}, err
		}
		report.BackupPath = backupPath
	}

	err = db.Transaction(func(tx *gorm.DB) error {
		var current store.GeneRecord
		if err := tx.Where("strategy_id = ? AND model_type = ? AND role = ?", hkipo.StrategyID, modelTypeAllocation, store.GeneRoleChampion).
			Order("activated_at DESC, id DESC").
			First(&current).Error; err != nil {
			return fmt.Errorf("load current allocation champion: %w", err)
		}
		params, err := hkipo.DecodeParams(current.ParamPack)
		if err != nil {
			return fmt.Errorf("decode current allocation champion: %w", err)
		}
		params.Config.AllocationModelVersion = report.AllocationModelVersion
		params.Config.AllocationProductionModel = report.AllocationProductionModel
		params.Config.AllocationPrimaryMetric = report.AllocationPrimaryMetric
		paramPack, err := hkipo.EncodeParams(params)
		if err != nil {
			return fmt.Errorf("encode promoted allocation param pack: %w", err)
		}
		windowScores, err := allocationWindowScores(summary, report)
		if err != nil {
			return err
		}
		score := allocationScore(summary)

		var target store.GeneRecord
		findErr := tx.Where("strategy_id = ? AND model_type = ? AND source_models = ?", hkipo.StrategyID, modelTypeAllocation, sourceAllocationV1).
			Order("id DESC").
			First(&target).Error
		if findErr != nil && !errors.Is(findErr, gorm.ErrRecordNotFound) {
			return findErr
		}

		if dryRun {
			report.DisplayID = "dry-run"
			report.Role = store.GeneRoleChampion
			report.RetiredChampionIDs = []uint{current.ID}
			return nil
		}

		if findErr == nil {
			if err := tx.Model(&store.GeneRecord{}).
				Where("id = ? AND strategy_id = ?", target.ID, hkipo.StrategyID).
				Updates(map[string]any{
					"model_type":    modelTypeAllocation,
					"source_models": sourceAllocationV1,
					"role":          store.GeneRoleChallenger,
					"param_pack":    paramPack,
					"score_total":   score,
					"max_drawdown":  0,
					"window_scores": windowScores,
					"activated_at":  nil,
				}).Error; err != nil {
				return err
			}
			report.Updated = true
		} else {
			target = store.GeneRecord{
				StrategyID:   hkipo.StrategyID,
				ModelType:    modelTypeAllocation,
				SourceModels: sourceAllocationV1,
				Role:         store.GeneRoleChallenger,
				ParamPack:    paramPack,
				ScoreTotal:   score,
				MaxDrawdown:  0,
				WindowScores: windowScores,
			}
			if err := tx.Create(&target).Error; err != nil {
				return err
			}
			report.Created = true
		}

		var retiring []store.GeneRecord
		if err := tx.Where("strategy_id = ? AND model_type = ? AND role = ? AND id <> ?", hkipo.StrategyID, modelTypeAllocation, store.GeneRoleChampion, target.ID).
			Find(&retiring).Error; err != nil {
			return err
		}
		for _, gene := range retiring {
			report.RetiredChampionIDs = append(report.RetiredChampionIDs, gene.ID)
		}
		if err := tx.Model(&store.GeneRecord{}).
			Where("strategy_id = ? AND model_type = ? AND role = ? AND id <> ?", hkipo.StrategyID, modelTypeAllocation, store.GeneRoleChampion, target.ID).
			Updates(map[string]any{
				"role":         store.GeneRoleRetired,
				"activated_at": nil,
			}).Error; err != nil {
			return err
		}
		if err := tx.Model(&store.GeneRecord{}).
			Where("id = ? AND strategy_id = ?", target.ID, hkipo.StrategyID).
			Updates(map[string]any{
				"role":         store.GeneRoleChampion,
				"activated_at": &now,
			}).Error; err != nil {
			return err
		}
		report.Promoted = true
		report.GeneID = target.ID
		report.DisplayID = fmt.Sprintf("A%d", target.ID)
		report.Role = store.GeneRoleChampion
		return nil
	})
	if err != nil {
		return promotionReport{}, err
	}
	return report, nil
}

func promoteReturnCandidate(dsn string, candidatePath string, dryRun bool) (promotionReport, error) {
	candidate, err := loadR48ReturnCandidate(candidatePath)
	if err != nil {
		return promotionReport{}, err
	}
	if err := validateR48ReturnCandidate(candidate); err != nil {
		return promotionReport{}, err
	}

	now := time.Now().UTC()
	report := promotionReport{
		GeneratedAt:             now,
		DryRun:                  dryRun,
		SourceModels:            sourceReturnR48,
		ModelType:               modelTypeReturn,
		ReturnProductionModel:   candidate.ModelKey,
		ReturnModelVersion:      hkipo.ReturnModelVersionR48,
		ReturnVariant:           candidate.VariantKey,
		PromotionReason:         candidate.BreakthroughReason,
		PromotionGuardReason:    r48PromotionGuardReason(candidate),
		ReturnEVRankCorrelation: candidate.TestMetrics.EVRankCorrelation,
		ReturnTopKHitRate:       candidate.TestMetrics.TopKEVHitRate,
		ReturnNetErrorHKD:       candidate.TestMetrics.ExpectedNetProfitErrorHKD,
		ReturnPortfolioErrorHKD: candidate.TestMetrics.PortfolioExpectedNetProfitError,
	}

	db, sqlDB, label, err := openDB(dsn)
	if err != nil {
		return promotionReport{}, err
	}
	defer sqlDB.Close()

	if label == "sqlite" && !dryRun {
		backupPath, err := backupSQLite(sqlDB, dsn, now)
		if err != nil {
			return promotionReport{}, err
		}
		report.BackupPath = backupPath
	}

	err = db.Transaction(func(tx *gorm.DB) error {
		var current store.GeneRecord
		if err := tx.Where("strategy_id = ? AND model_type = ? AND role = ?", hkipo.StrategyID, modelTypeReturn, store.GeneRoleChampion).
			Order("activated_at DESC, id DESC").
			First(&current).Error; err != nil {
			return fmt.Errorf("load current return champion: %w", err)
		}
		currentParams, err := hkipo.DecodeParams(current.ParamPack)
		if err != nil {
			return fmt.Errorf("decode current return champion: %w", err)
		}
		if strings.TrimSpace(currentParams.Config.ReturnModelVersion) == hkipo.ReturnModelVersionR48 ||
			(strings.Contains(current.SourceModels, "target:R48") && strings.Contains(current.SourceModels, "runtime_guard_pass:true")) {
			report.Promoted = true
			report.GeneID = current.ID
			report.DisplayID = "R48"
			report.Role = store.GeneRoleChampion
			report.PromotionGuardReason = "current_return_champion_already_r48"
			return nil
		}

		paramPack, err := r48ReturnParamPack(current)
		if err != nil {
			return err
		}
		windowScores, err := r48ReturnWindowScores(candidate)
		if err != nil {
			return err
		}
		overfitReport, err := json.Marshal(candidate.OverfitReport)
		if err != nil {
			return fmt.Errorf("encode r48 overfit report: %w", err)
		}
		score := r48ReturnPromotionScore(candidate)

		var target store.GeneRecord
		findErr := tx.Where("strategy_id = ? AND model_type = ? AND source_models = ?", hkipo.StrategyID, modelTypeReturn, sourceReturnR48).
			Order("id DESC").
			First(&target).Error
		if findErr != nil && !errors.Is(findErr, gorm.ErrRecordNotFound) {
			return findErr
		}

		if dryRun {
			report.DisplayID = "dry-run"
			report.Role = store.GeneRoleChampion
			report.RetiredChampionIDs = []uint{current.ID}
			return nil
		}

		if findErr == nil {
			if err := tx.Model(&store.GeneRecord{}).
				Where("id = ? AND strategy_id = ?", target.ID, hkipo.StrategyID).
				Updates(map[string]any{
					"model_type":     modelTypeReturn,
					"source_models":  sourceReturnR48,
					"role":           store.GeneRoleChallenger,
					"param_pack":     paramPack,
					"score_total":    score,
					"max_drawdown":   0,
					"window_scores":  windowScores,
					"overfit_report": overfitReport,
					"activated_at":   nil,
				}).Error; err != nil {
				return err
			}
			report.Updated = true
		} else {
			target = store.GeneRecord{
				StrategyID:    hkipo.StrategyID,
				ModelType:     modelTypeReturn,
				SourceModels:  sourceReturnR48,
				Role:          store.GeneRoleChallenger,
				ParamPack:     paramPack,
				ScoreTotal:    score,
				MaxDrawdown:   0,
				WindowScores:  windowScores,
				OverfitReport: overfitReport,
			}
			if err := tx.Create(&target).Error; err != nil {
				return err
			}
			report.Created = true
		}

		var retiring []store.GeneRecord
		if err := tx.Where("strategy_id = ? AND model_type = ? AND role = ? AND id <> ?", hkipo.StrategyID, modelTypeReturn, store.GeneRoleChampion, target.ID).
			Find(&retiring).Error; err != nil {
			return err
		}
		for _, gene := range retiring {
			report.RetiredChampionIDs = append(report.RetiredChampionIDs, gene.ID)
		}
		if err := tx.Model(&store.GeneRecord{}).
			Where("strategy_id = ? AND model_type = ? AND role = ? AND id <> ?", hkipo.StrategyID, modelTypeReturn, store.GeneRoleChampion, target.ID).
			Updates(map[string]any{
				"role":         store.GeneRoleRetired,
				"activated_at": nil,
			}).Error; err != nil {
			return err
		}
		if err := tx.Model(&store.GeneRecord{}).
			Where("id = ? AND strategy_id = ?", target.ID, hkipo.StrategyID).
			Updates(map[string]any{
				"role":         store.GeneRoleChampion,
				"activated_at": &now,
			}).Error; err != nil {
			return err
		}
		report.Promoted = true
		report.GeneID = target.ID
		report.DisplayID = "R48"
		report.Role = store.GeneRoleChampion
		return nil
	})
	if err != nil {
		return promotionReport{}, err
	}
	return report, nil
}

func loadAllocationSummary(path string) (allocationAlignedSummary, error) {
	var summary allocationAlignedSummary
	file, err := os.Open(path)
	if err != nil {
		return summary, fmt.Errorf("open allocation summary %q: %w", path, err)
	}
	defer file.Close()
	if err := json.NewDecoder(file).Decode(&summary); err != nil {
		return summary, fmt.Errorf("decode allocation summary %q: %w", path, err)
	}
	return summary, nil
}

func loadR48ReturnCandidate(path string) (r48ReturnCandidate, error) {
	var candidate r48ReturnCandidate
	file, err := os.Open(path)
	if err != nil {
		return candidate, fmt.Errorf("open r48 return candidate %q: %w", path, err)
	}
	defer file.Close()
	if err := json.NewDecoder(file).Decode(&candidate); err != nil {
		return candidate, fmt.Errorf("decode r48 return candidate %q: %w", path, err)
	}
	return candidate, nil
}

func validateR48ReturnCandidate(candidate r48ReturnCandidate) error {
	if candidate.ModelKey != "r48_train_test_segment_scale_calibration" {
		return fmt.Errorf("unexpected r48 model key %q", candidate.ModelKey)
	}
	if candidate.VariantKey != "r48_segment_scale_public_high_085_mid_100" {
		return fmt.Errorf("unexpected r48 variant %q", candidate.VariantKey)
	}
	if candidate.Status != "pass" || !candidate.CanPromote {
		return fmt.Errorf("r48 candidate is not promotable: status=%s can_promote=%t", candidate.Status, candidate.CanPromote)
	}
	if !candidate.ManualReviewRequired || candidate.AutoPromoteLevel != "level_0_manual_only" {
		return fmt.Errorf("r48 candidate must remain manual-only: manual_review_required=%t auto_promote_level=%s", candidate.ManualReviewRequired, candidate.AutoPromoteLevel)
	}
	if !candidate.LeakageGuardPass {
		return fmt.Errorf("r48 leakage guard did not pass")
	}
	if !candidate.TrainTestGuardPass {
		return fmt.Errorf("r48 train/test guard did not pass: %s", candidate.TrainTestGuardReason)
	}
	if !candidate.ValidationSegmentGuard.Pass || candidate.ValidationSegmentGuard.FailureCount != 0 {
		return fmt.Errorf("r48 validation segment guard did not pass: %s", candidate.ValidationSegmentGuard.Reason)
	}
	if !candidate.TestSegmentGuard.Pass || candidate.TestSegmentGuard.FailureCount != 0 {
		return fmt.Errorf("r48 test segment guard did not pass: %s", candidate.TestSegmentGuard.Reason)
	}
	if !candidate.BreakthroughPass {
		return fmt.Errorf("r48 breakthrough guard did not pass: %s", candidate.BreakthroughReason)
	}
	if candidate.OverfitReport.Status != "pass" || !candidate.OverfitReport.CanPromote {
		return fmt.Errorf("r48 overfit report is not promotable: status=%s can_promote=%t", candidate.OverfitReport.Status, candidate.OverfitReport.CanPromote)
	}
	if !candidate.OverfitReport.ManualReviewRequired || candidate.OverfitReport.AutoPromoteLevel != "level_0_manual_only" {
		return fmt.Errorf("r48 overfit report must remain manual-only: manual_review_required=%t auto_promote_level=%s", candidate.OverfitReport.ManualReviewRequired, candidate.OverfitReport.AutoPromoteLevel)
	}
	if candidate.OverfitReport.SelectionUsesTestData {
		return fmt.Errorf("r48 candidate selection uses test data")
	}
	if candidate.OverfitReport.LiveFeaturesUsePostListingData {
		return fmt.Errorf("r48 candidate uses post-listing live features")
	}
	if candidate.TestMetrics.Count == 0 || candidate.TestRows == 0 {
		return fmt.Errorf("r48 candidate has empty test metrics")
	}
	if candidate.TestMetrics.EVRankCorrelation < 0.75 || candidate.TestMetrics.TopKEVHitRate < 0.75 {
		return fmt.Errorf("r48 test ranking lift below promotion floor: ev_rank=%.4f top_k=%.4f", candidate.TestMetrics.EVRankCorrelation, candidate.TestMetrics.TopKEVHitRate)
	}
	return nil
}

func alreadyPromotedAllocationSummary(summary allocationAlignedSummary) bool {
	return summary.BaselineModel == hkipo.AllocationEvaluationModelHighCapitalV14 &&
		strings.Contains(summary.PromotionReason, "current_champion_already_active")
}

func allocationDisplayID(id uint) string {
	if id == 0 {
		return ""
	}
	return fmt.Sprintf("A%d", id)
}

func allocationWindowScores(summary allocationAlignedSummary, report promotionReport) ([]byte, error) {
	calibration := hkipo.CalibrationReport{
		ModelKind:                   report.AllocationProductionModel,
		SampleCount:                 summary.Rows,
		TestCount:                   summary.BestMetrics.Count,
		TestRMSE:                    summary.BestMetrics.LotsMAE,
		AllocationRMSE:              summary.BestMetrics.LotsMAE,
		AllocationMAE:               summary.BestMetrics.LotsMAE,
		AllocationAmountWeightedAbs: summary.BestMetrics.AmountErrorHKD,
		AllocationExposureErrorHKD:  summary.BestHighTier.AmountErrorHKD,
		AllocationEvaluatedRows:     summary.Rows,
		AllocationCalibratedCount:   summary.BestMetrics.Count,
		AllocationProductionModel:   report.AllocationProductionModel,
		AllocationVsRuleImprovePct:  0,
	}
	return json.Marshal(calibration)
}

func allocationScore(summary allocationAlignedSummary) float64 {
	return -summary.BestHighTier.LotsMAE - summary.BestMetrics.LotsMAE - summary.BestHighTier.OverPredictionRate*100
}

func r48ReturnParamPack(current store.GeneRecord) ([]byte, error) {
	params, err := hkipo.DecodeParams(current.ParamPack)
	if err != nil {
		return nil, fmt.Errorf("decode return champion params: %w", err)
	}
	params.Config.ModelKind = hkipo.ModelKindMarketRegimeAlphaReturn
	params.Config.ApplicationPolicy = hkipo.ApplicationPolicyEVFilter
	params.Config.ReturnModelVersion = hkipo.ReturnModelVersionR48
	params.Config.ReturnEnabledModules = []string{"r48_segment_scale_runtime", "r40_runtime_rank_base", "market_regime_prior_v2_production"}
	params.Config.ReturnDisabledModules = []string{"alpha_overlay", "batch_rank", "break_tail", "global_break_penalty"}
	params.Config.ReturnFallbackChain = []string{"r48_segment_scale_runtime", "r40_topk_boundary_demand_batch_tail_alpha", "market_regime_alpha_production", "market_regime_prior_v2", "ridge_v1_affine_calibrated", "heuristic_rule_baseline"}
	return hkipo.EncodeParams(params)
}

func r48ReturnWindowScores(candidate r48ReturnCandidate) ([]byte, error) {
	baseline := candidate.TestBaselineMetrics["r40_topk_boundary_demand_batch_tail_alpha"]
	calibration := hkipo.CalibrationReport{
		ModelKind:          candidate.ModelKey,
		SampleCount:        candidate.TrainRows + candidate.ValidationRows + candidate.TestRows,
		TrainCount:         candidate.TrainRows,
		TestCount:          candidate.TestRows,
		FeatureCount:       len(candidate.LiveFeatureAllowlist),
		TrainRMSE:          candidate.TrainMetrics.ReturnRMSE,
		TestRMSE:           candidate.TestMetrics.ReturnRMSE,
		RawTrainRMSE:       candidate.TrainMetrics.ExpectedNetProfitErrorHKD,
		RawTestRMSE:        candidate.TestMetrics.ExpectedNetProfitErrorHKD,
		TrainDirectionRate: candidate.TrainMetrics.DirectionAccuracy,
		TestDirectionRate:  candidate.TestMetrics.DirectionAccuracy,
		BreakAUC:           candidate.TestMetrics.LossIPOAvoidanceRate,
		BaselineRMSE:       baseline.ReturnRMSE,
		BaselineDirection:  baseline.DirectionAccuracy,
		ReturnResidualP05:  candidate.TestMetrics.LossIPOAvoidanceRate,
		ReturnResidualP50:  candidate.TestMetrics.EVRankCorrelation,
		ReturnResidualP95:  candidate.TestMetrics.TopKEVHitRate,
	}
	return json.Marshal(calibration)
}

func r48ReturnPromotionScore(candidate r48ReturnCandidate) float64 {
	metrics := candidate.TestMetrics
	return metrics.DirectionAccuracy +
		metrics.EVRankCorrelation +
		metrics.TopKEVHitRate +
		metrics.LossIPOAvoidanceRate -
		metrics.ReturnMAE -
		metrics.ExpectedNetProfitErrorHKD/1000 -
		metrics.PortfolioExpectedNetProfitError/1500
}

func r48PromotionGuardReason(candidate r48ReturnCandidate) string {
	parts := []string{
		candidate.TrainTestGuardReason,
		candidate.ValidationSegmentGuard.Reason,
		candidate.TestSegmentGuard.Reason,
		candidate.BreakthroughReason,
	}
	return strings.Join(nonEmptyStrings(parts), "; ")
}

func openDB(dsn string) (*gorm.DB, *sql.DB, string, error) {
	dialector, label, err := dialectorForDSN(dsn)
	if err != nil {
		return nil, nil, "", err
	}
	db, err := gorm.Open(dialector, &gorm.Config{})
	if err != nil {
		return nil, nil, "", fmt.Errorf("open %s: %w", label, err)
	}
	sqlDB, err := db.DB()
	if err != nil {
		return nil, nil, "", fmt.Errorf("unwrap sql db: %w", err)
	}
	if label == "sqlite" {
		sqlDB.SetMaxOpenConns(1)
		sqlDB.SetMaxIdleConns(1)
		if _, err := sqlDB.Exec("PRAGMA busy_timeout = 30000"); err != nil {
			_ = sqlDB.Close()
			return nil, nil, "", fmt.Errorf("configure sqlite busy timeout: %w", err)
		}
	}
	if err := sqlDB.Ping(); err != nil {
		_ = sqlDB.Close()
		return nil, nil, "", fmt.Errorf("ping %s: %w", label, err)
	}
	return db, sqlDB, label, nil
}

func dialectorForDSN(dsn string) (gorm.Dialector, string, error) {
	if path, ok := sqlitePathFromDSN(dsn); ok {
		if _, err := os.Stat(path); err != nil {
			return nil, "", fmt.Errorf("stat sqlite database %q: %w", path, err)
		}
		return sqlite.Dialector{DriverName: "sqlite", DSN: path}, "sqlite", nil
	}
	return postgres.Open(dsn), "postgres", nil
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

func backupSQLite(db *sql.DB, dsn string, now time.Time) (string, error) {
	path, ok := sqlitePathFromDSN(dsn)
	if !ok {
		return "", nil
	}
	backupPath := fmt.Sprintf("%s.pre-hkipo-promotion-%s", path, now.Format("20060102-150405"))
	if err := os.MkdirAll(filepath.Dir(backupPath), 0o755); err != nil {
		return "", err
	}
	escaped := strings.ReplaceAll(filepath.ToSlash(backupPath), "'", "''")
	if _, err := db.Exec(fmt.Sprintf("VACUUM INTO '%s'", escaped)); err != nil {
		return "", fmt.Errorf("backup sqlite db to %q: %w", backupPath, err)
	}
	return backupPath, nil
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

func renderMarkdown(report promotionReport) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Passed Model Promotion\n\n")
	fmt.Fprintf(&b, "- generated_at: `%s`\n", report.GeneratedAt.Format(time.RFC3339))
	fmt.Fprintf(&b, "- dry_run: `%t`\n", report.DryRun)
	fmt.Fprintf(&b, "- promoted: `%t`\n", report.Promoted)
	fmt.Fprintf(&b, "- model: `%s`\n", report.DisplayID)
	fmt.Fprintf(&b, "- model_type: `%s`\n", report.ModelType)
	fmt.Fprintf(&b, "- role: `%s`\n", report.Role)
	fmt.Fprintf(&b, "- source_models: `%s`\n", report.SourceModels)
	if report.ModelType == modelTypeReturn {
		fmt.Fprintf(&b, "- return_production_model: `%s`\n", report.ReturnProductionModel)
		fmt.Fprintf(&b, "- return_model_version: `%s`\n", report.ReturnModelVersion)
		fmt.Fprintf(&b, "- return_variant: `%s`\n", report.ReturnVariant)
	} else {
		fmt.Fprintf(&b, "- allocation_production_model: `%s`\n", report.AllocationProductionModel)
		fmt.Fprintf(&b, "- allocation_model_version: `%s`\n", report.AllocationModelVersion)
		fmt.Fprintf(&b, "- allocation_primary_metric: `%s`\n", report.AllocationPrimaryMetric)
	}
	fmt.Fprintf(&b, "- promotion_reason: `%s`\n", report.PromotionReason)
	fmt.Fprintf(&b, "- promotion_guard_reason: `%s`\n", report.PromotionGuardReason)
	if report.ModelType == modelTypeReturn {
		fmt.Fprintf(&b, "- return_ev_rank_correlation: `%.6f`\n", report.ReturnEVRankCorrelation)
		fmt.Fprintf(&b, "- return_top_k_hit_rate: `%.6f`\n", report.ReturnTopKHitRate)
		fmt.Fprintf(&b, "- return_net_error_hkd: `%.2f`\n", report.ReturnNetErrorHKD)
		fmt.Fprintf(&b, "- return_portfolio_error_hkd: `%.2f`\n", report.ReturnPortfolioErrorHKD)
	} else {
		fmt.Fprintf(&b, "- lots_mae: `%.6f`\n", report.LotsMAE)
		fmt.Fprintf(&b, "- high_tier_lots_mae: `%.6f`\n", report.HighTierLotsMAE)
		fmt.Fprintf(&b, "- amount_error_hkd: `%.2f`\n", report.AmountErrorHKD)
		fmt.Fprintf(&b, "- high_tier_amount_error_hkd: `%.2f`\n", report.HighTierAmountErrorHKD)
		fmt.Fprintf(&b, "- over_prediction_rate: `%.2f%%`\n", report.OverPredictionRate*100)
		fmt.Fprintf(&b, "- high_tier_over_prediction_rate: `%.2f%%`\n", report.HighTierOverPredictionRate*100)
		fmt.Fprintf(&b, "- high_tier_severe_under_prediction_rate: `%.2f%%`\n", report.SevereUnderPredictionRate*100)
	}
	if len(report.RetiredChampionIDs) > 0 {
		fmt.Fprintf(&b, "- retired_champion_ids: `%s`\n", uintList(report.RetiredChampionIDs))
	}
	if report.BackupPath != "" {
		fmt.Fprintf(&b, "- backup_path: `%s`\n", report.BackupPath)
	}
	return b.String()
}

func uintList(values []uint) string {
	parts := make([]string, 0, len(values))
	for _, value := range values {
		parts = append(parts, fmt.Sprintf("%d", value))
	}
	return strings.Join(parts, ",")
}

func nonEmptyStrings(values []string) []string {
	out := make([]string, 0, len(values))
	for _, value := range values {
		if trimmed := strings.TrimSpace(value); trimmed != "" {
			out = append(out, trimmed)
		}
	}
	return out
}

func copyFile(src, dst string) error {
	in, err := os.Open(src)
	if err != nil {
		return err
	}
	defer in.Close()
	if err := os.MkdirAll(filepath.Dir(dst), 0o755); err != nil {
		return err
	}
	out, err := os.Create(dst)
	if err != nil {
		return err
	}
	defer out.Close()
	if _, err := io.Copy(out, in); err != nil {
		return err
	}
	return out.Close()
}
