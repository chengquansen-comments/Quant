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
	sourceAllocationV1  = "source:allocation_aligned_alpha,runtime_high_capital_structural_router_v14,guard:pass"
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
	PromotionReason            string    `json:"promotion_reason,omitempty"`
	PromotionGuardReason       string    `json:"promotion_guard_reason,omitempty"`
	LotsMAE                    float64   `json:"lots_mae,omitempty"`
	HighTierLotsMAE            float64   `json:"high_tier_lots_mae,omitempty"`
	AmountErrorHKD             float64   `json:"amount_error_hkd,omitempty"`
	HighTierAmountErrorHKD     float64   `json:"high_tier_amount_error_hkd,omitempty"`
	OverPredictionRate         float64   `json:"over_prediction_rate,omitempty"`
	HighTierOverPredictionRate float64   `json:"high_tier_over_prediction_rate,omitempty"`
	SevereUnderPredictionRate  float64   `json:"severe_under_prediction_rate,omitempty"`
}

func main() {
	var (
		dsn         = flag.String("database-dsn", "sqlite://H:/Quant/data/local/quantsaas.db", "database DSN")
		summaryPath = flag.String("allocation-summary", "data/hkipo/allocation_aligned_alpha_summary.json", "allocation aligned alpha summary JSON path")
		reportPath  = flag.String("report-json", "data/hkipo/passed_model_promotion_summary.json", "promotion report JSON path")
		mdPath      = flag.String("report-md", "data/hkipo/passed_model_promotion_report.md", "promotion report markdown path")
		dryRun      = flag.Bool("dry-run", false, "print and write report without mutating the database")
	)
	flag.Parse()

	report, err := promotePassedModels(*dsn, *summaryPath, *dryRun)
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
	fmt.Printf("promoted=%t gene=%s role=%s model=%s backup=%s\n", report.Promoted, report.DisplayID, report.Role, report.AllocationProductionModel, report.BackupPath)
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
	fmt.Fprintf(&b, "- allocation_production_model: `%s`\n", report.AllocationProductionModel)
	fmt.Fprintf(&b, "- allocation_model_version: `%s`\n", report.AllocationModelVersion)
	fmt.Fprintf(&b, "- allocation_primary_metric: `%s`\n", report.AllocationPrimaryMetric)
	fmt.Fprintf(&b, "- promotion_reason: `%s`\n", report.PromotionReason)
	fmt.Fprintf(&b, "- promotion_guard_reason: `%s`\n", report.PromotionGuardReason)
	fmt.Fprintf(&b, "- lots_mae: `%.6f`\n", report.LotsMAE)
	fmt.Fprintf(&b, "- high_tier_lots_mae: `%.6f`\n", report.HighTierLotsMAE)
	fmt.Fprintf(&b, "- amount_error_hkd: `%.2f`\n", report.AmountErrorHKD)
	fmt.Fprintf(&b, "- high_tier_amount_error_hkd: `%.2f`\n", report.HighTierAmountErrorHKD)
	fmt.Fprintf(&b, "- over_prediction_rate: `%.2f%%`\n", report.OverPredictionRate*100)
	fmt.Fprintf(&b, "- high_tier_over_prediction_rate: `%.2f%%`\n", report.HighTierOverPredictionRate*100)
	fmt.Fprintf(&b, "- high_tier_severe_under_prediction_rate: `%.2f%%`\n", report.SevereUnderPredictionRate*100)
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
