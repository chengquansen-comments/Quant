package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"

	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"

	"gorm.io/gorm"
)

const (
	modelTypeDecision = "decision"
	defaultDSN        = "sqlite://H:/Quant/data/local/quantsaas.db"
)

type publishResult struct {
	GeneID          uint      `json:"gene_id"`
	DisplayID       string    `json:"display_id"`
	Created         bool      `json:"created"`
	Updated         bool      `json:"updated"`
	Role            string    `json:"role"`
	ModelType       string    `json:"model_type"`
	BaseDecisionID  uint      `json:"base_decision_id"`
	AllocationID    uint      `json:"allocation_id,omitempty"`
	ReturnID        uint      `json:"return_id,omitempty"`
	GapDays         int       `json:"funding_window_max_gap_days"`
	MaxLossProb     float64   `json:"max_loss_probability,omitempty"`
	SourceModels    string    `json:"source_models"`
	ParamPackPath   string    `json:"param_pack_path,omitempty"`
	BackupPath      string    `json:"backup_path,omitempty"`
	PublishedAt     time.Time `json:"published_at"`
	CanAutoPromote  bool      `json:"can_auto_promote"`
	ManualReviewWhy string    `json:"manual_review_why"`
}

func main() {
	var (
		dsn       = flag.String("database-dsn", defaultDSN, "database DSN")
		baseID    = flag.Uint("base-id", 0, "base decision gene id; default uses current decision champion")
		allocID   = flag.Uint("allocation-id", 0, "allocation gene id to record in source_models; default keeps base source")
		returnID  = flag.Uint("return-id", 0, "return gene id to record in source_models; default keeps base source")
		gapDays   = flag.Int("gap-days", 1, "maximum gap in days between adjacent IPO decision days to optimize as one funding window")
		maxLoss   = flag.Float64("max-loss-probability", -1, "optional max_loss_probability override for the decision variant")
		sourceTag = flag.String("source-tag", "", "variant source tag; default derived from gap-days")
		outPath   = flag.String("out", "data/hkipo/decision_funding_window_variant_param_pack.json", "write the new ParamPack JSON to this path")
		dryRun    = flag.Bool("dry-run", false, "print the plan without writing")
	)
	flag.Parse()

	result, err := run(context.Background(), *dsn, uint(*baseID), uint(*allocID), uint(*returnID), *gapDays, *maxLoss, *sourceTag, *outPath, *dryRun)
	if err != nil {
		fmt.Fprintf(os.Stderr, "create decision funding-window variant: %v\n", err)
		os.Exit(1)
	}
	raw, err := json.MarshalIndent(result, "", "  ")
	if err != nil {
		fmt.Fprintf(os.Stderr, "encode result: %v\n", err)
		os.Exit(1)
	}
	fmt.Println(string(raw))
}

func run(ctx context.Context, dsn string, baseID uint, allocationID uint, returnID uint, gapDays int, maxLossProbability float64, sourceTag string, outPath string, dryRun bool) (publishResult, error) {
	if gapDays <= 0 {
		return publishResult{}, fmt.Errorf("gap-days must be positive")
	}
	if gapDays > 7 {
		return publishResult{}, fmt.Errorf("gap-days must be <= 7")
	}
	if maxLossProbability > 1 {
		return publishResult{}, fmt.Errorf("max-loss-probability must be <= 1")
	}
	if strings.TrimSpace(sourceTag) == "" {
		sourceTag = defaultSourceTag(gapDays, maxLossProbability, returnID)
	}

	db, err := store.NewDB(saasconfig.DatabaseConfig{DSN: dsn})
	if err != nil {
		return publishResult{}, err
	}
	defer func() { _ = db.Close() }()

	base, err := loadBaseDecisionGene(db.WithContext(ctx), baseID)
	if err != nil {
		return publishResult{}, err
	}
	params, err := hkipo.DecodeParams(base.ParamPack)
	if err != nil {
		return publishResult{}, fmt.Errorf("decode base D%d param pack: %w", base.ID, err)
	}
	params.Config.FundingWindowMaxGapDays = gapDays
	if maxLossProbability >= 0 {
		params.Config.MaxLossProbability = maxLossProbability
	}

	paramPack, err := json.Marshal(params)
	if err != nil {
		return publishResult{}, fmt.Errorf("encode variant param pack: %w", err)
	}
	paramPackPretty, err := json.MarshalIndent(params, "", "  ")
	if err != nil {
		return publishResult{}, fmt.Errorf("encode pretty variant param pack: %w", err)
	}

	sourceModels := decisionVariantSourceModels(base, sourceTag, allocationID, returnID)
	if len(sourceModels) > 128 {
		return publishResult{}, fmt.Errorf("source_models too long for gene_records: %q", sourceModels)
	}
	overfitReport, err := decisionVariantOverfitReport(base.ID, gapDays)
	if err != nil {
		return publishResult{}, err
	}

	now := time.Now().UTC()
	resultMaxLoss := 0.0
	if maxLossProbability >= 0 {
		resultMaxLoss = maxLossProbability
	}
	result := publishResult{
		Role:            store.GeneRoleChallenger,
		ModelType:       modelTypeDecision,
		BaseDecisionID:  base.ID,
		AllocationID:    allocationID,
		ReturnID:        returnID,
		GapDays:         gapDays,
		MaxLossProb:     resultMaxLoss,
		SourceModels:    sourceModels,
		ParamPackPath:   filepath.Clean(outPath),
		PublishedAt:     now,
		CanAutoPromote:  false,
		ManualReviewWhy: "funding-window variant requires multi-day funding-window backtest and manual promotion review",
	}
	if dryRun {
		result.DisplayID = fmt.Sprintf("D?-A?R? from D%d", base.ID)
		return result, nil
	}

	if isSQLiteDSN(dsn) {
		if err := db.Exec("PRAGMA wal_checkpoint(FULL)").Error; err != nil {
			return publishResult{}, fmt.Errorf("checkpoint sqlite WAL before backup: %w", err)
		}
	}
	backupPath, err := backupSQLiteDB(dsn)
	if err != nil {
		return publishResult{}, err
	}
	result.BackupPath = backupPath

	err = db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		var existing store.GeneRecord
		findErr := tx.
			Where("strategy_id = ? AND model_type = ? AND source_models = ?", hkipo.StrategyID, modelTypeDecision, sourceModels).
			Order("id DESC").
			First(&existing).Error
		if findErr == nil {
			if err := tx.Model(&store.GeneRecord{}).
				Where("id = ? AND strategy_id = ?", existing.ID, hkipo.StrategyID).
				Updates(map[string]any{
					"updated_at":     now,
					"role":           store.GeneRoleChallenger,
					"param_pack":     paramPack,
					"score_total":    0,
					"max_drawdown":   0,
					"window_scores":  []byte(`{}`),
					"overfit_report": overfitReport,
					"activated_at":   nil,
					"deleted_at":     nil,
				}).Error; err != nil {
				return err
			}
			result.GeneID = existing.ID
			result.Updated = true
			return nil
		}
		if !errors.Is(findErr, gorm.ErrRecordNotFound) {
			return findErr
		}
		record := store.GeneRecord{
			StrategyID:    hkipo.StrategyID,
			ModelType:     modelTypeDecision,
			SourceModels:  sourceModels,
			Role:          store.GeneRoleChallenger,
			ParamPack:     paramPack,
			WindowScores:  []byte(`{}`),
			OverfitReport: overfitReport,
		}
		if err := tx.Create(&record).Error; err != nil {
			return err
		}
		result.GeneID = record.ID
		result.Created = true
		return nil
	})
	if err != nil {
		return publishResult{}, err
	}
	result.DisplayID = decisionDisplayID(result.GeneID, sourceModels)
	if err := os.MkdirAll(filepath.Dir(outPath), 0755); err != nil {
		return publishResult{}, fmt.Errorf("create output directory: %w", err)
	}
	if err := os.WriteFile(outPath, paramPackPretty, 0644); err != nil {
		return publishResult{}, fmt.Errorf("write param pack file: %w", err)
	}
	return result, nil
}

func loadBaseDecisionGene(db *gorm.DB, baseID uint) (store.GeneRecord, error) {
	var gene store.GeneRecord
	query := db.Where("strategy_id = ? AND model_type = ?", hkipo.StrategyID, modelTypeDecision)
	if baseID > 0 {
		if err := query.Where("id = ?", baseID).First(&gene).Error; err != nil {
			return store.GeneRecord{}, fmt.Errorf("load base decision D%d: %w", baseID, err)
		}
		return gene, nil
	}
	if err := query.Where("role = ?", store.GeneRoleChampion).
		Order("activated_at DESC, id DESC").
		First(&gene).Error; err != nil {
		return store.GeneRecord{}, fmt.Errorf("load current decision champion: %w", err)
	}
	return gene, nil
}

func defaultSourceTag(gapDays int, maxLossProbability float64, returnID uint) string {
	parts := []string{fmt.Sprintf("fw%d", gapDays)}
	if returnID > 0 {
		parts = append(parts, fmt.Sprintf("r%d", returnID))
	}
	if maxLossProbability >= 0 {
		parts = append(parts, fmt.Sprintf("loss%.0f", maxLossProbability*100))
	}
	return "variant:" + strings.Join(parts, "_")
}

func decisionVariantSourceModels(base store.GeneRecord, sourceTag string, allocationID uint, returnID uint) string {
	parts := make([]string, 0, 4)
	for _, part := range strings.Split(base.SourceModels, ",") {
		part = strings.TrimSpace(part)
		if part == "" {
			continue
		}
		key, _, hasKey := strings.Cut(part, ":")
		if strings.HasPrefix(part, "variant:") || strings.HasPrefix(part, "base_decision:") {
			continue
		}
		if hasKey && strings.TrimSpace(key) == "allocation" && allocationID > 0 {
			continue
		}
		if hasKey && strings.TrimSpace(key) == "return" && returnID > 0 {
			continue
		}
		parts = append(parts, part)
	}
	if allocationID > 0 {
		parts = append(parts, fmt.Sprintf("allocation:%d", allocationID))
	}
	if returnID > 0 {
		parts = append(parts, fmt.Sprintf("return:%d", returnID))
	}
	parts = append(parts, fmt.Sprintf("base_decision:%d", base.ID), sourceTag)
	return strings.Join(parts, ",")
}

func decisionVariantOverfitReport(baseID uint, gapDays int) ([]byte, error) {
	report := map[string]any{
		"status":                 "watch",
		"can_promote":            false,
		"manual_review_required": true,
		"auto_promote_level":     "level_0_manual_only",
		"summary":                fmt.Sprintf("D%d funding-window gap-%d challenger; not auto-promotable until multi-day funding-window replay passes", baseID, gapDays),
		"validation_stages": map[string]string{
			"multi_day_funding_window_backtest": "not_run",
			"walk_forward_optimization":         "not_run",
			"nested_replay":                     "blocked",
			"monte_carlo_async":                 "blocked",
			"auto_promote":                      "blocked",
		},
	}
	return json.Marshal(report)
}

func decisionDisplayID(id uint, sourceModels string) string {
	allocationID, returnID := parseDecisionSourceModels(sourceModels)
	if allocationID > 0 && returnID > 0 {
		return fmt.Sprintf("D%d-A%dR%d", id, allocationID, returnID)
	}
	return fmt.Sprintf("D%d", id)
}

func parseDecisionSourceModels(raw string) (uint, uint) {
	var allocationID uint
	var returnID uint
	for _, part := range strings.Split(strings.TrimSpace(raw), ",") {
		key, value, ok := strings.Cut(strings.TrimSpace(part), ":")
		if !ok {
			continue
		}
		var parsed uint
		if _, err := fmt.Sscanf(strings.TrimSpace(value), "%d", &parsed); err != nil || parsed == 0 {
			continue
		}
		switch strings.TrimSpace(key) {
		case "allocation":
			allocationID = parsed
		case "return":
			returnID = parsed
		}
	}
	return allocationID, returnID
}

func backupSQLiteDB(dsn string) (string, error) {
	path, ok := sqlitePathFromDSN(dsn)
	if !ok {
		return "", nil
	}
	if _, err := os.Stat(path); err != nil {
		return "", nil
	}
	backup := fmt.Sprintf("%s.funding-window-variant-backup-%s", path, time.Now().UTC().Format("20060102-150405"))
	raw, err := os.ReadFile(path)
	if err != nil {
		return "", err
	}
	if err := os.WriteFile(backup, raw, 0600); err != nil {
		return "", err
	}
	return backup, nil
}

func isSQLiteDSN(dsn string) bool {
	_, ok := sqlitePathFromDSN(dsn)
	return ok
}

func sqlitePathFromDSN(dsn string) (string, bool) {
	path, ok := strings.CutPrefix(strings.TrimSpace(dsn), "sqlite://")
	if ok {
		return path, true
	}
	path, ok = strings.CutPrefix(strings.TrimSpace(dsn), "sqlite:")
	return path, ok
}
