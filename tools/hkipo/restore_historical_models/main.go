package main

import (
	"context"
	"encoding/json"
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
	"gorm.io/gorm/clause"
)

const (
	modelTypeAllocation = "allocation"
	modelTypeReturn     = "return"
	modelTypeDecision   = "decision"
)

type restoreSpec struct {
	ID           uint
	ModelType    string
	Role         string
	SourceModels string
	ParamPack    []byte
	WindowScores []byte
	ScoreTotal   float64
	MaxDrawdown  float64
	ActivatedAt  *time.Time
}

func main() {
	var (
		dsn                 = flag.String("database-dsn", "sqlite://H:/Quant/data/local/quantsaas.db", "database DSN")
		dryRun              = flag.Bool("dry-run", false, "print restore plan without writing")
		activateHistorical  = flag.Bool("activate-historical", false, "make restored A46/R48/D19 the active champions")
		installR39Optimized = flag.Bool("install-r39-optimized", false, "make A46/R39/D49 the active champions using the local ROI grid scan")
	)
	flag.Parse()

	if err := run(context.Background(), *dsn, *dryRun, *activateHistorical, *installR39Optimized); err != nil {
		fmt.Fprintf(os.Stderr, "restore historical hkipo models: %v\n", err)
		os.Exit(1)
	}
}

func run(ctx context.Context, dsn string, dryRun bool, activateHistorical bool, installR39Optimized bool) error {
	specs, err := buildRestoreSpecs(activateHistorical, installR39Optimized)
	if err != nil {
		return err
	}
	for _, spec := range specs {
		fmt.Printf("plan id=%d type=%s role=%s source=%s\n", spec.ID, spec.ModelType, spec.Role, spec.SourceModels)
	}
	if dryRun {
		return nil
	}

	if err := backupSQLiteDB(dsn); err != nil {
		return err
	}

	db, err := store.NewDB(saasconfig.DatabaseConfig{DSN: dsn})
	if err != nil {
		return err
	}
	defer func() { _ = db.Close() }()

	return db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		for _, modelType := range []string{modelTypeAllocation, modelTypeReturn, modelTypeDecision} {
			if err := retireExistingChampions(tx, modelType, specs); err != nil {
				return err
			}
		}
		for _, spec := range specs {
			if err := upsertGene(tx, spec); err != nil {
				return err
			}
		}
		return nil
	})
}

func buildRestoreSpecs(activateHistorical bool, installR39Optimized bool) ([]restoreSpec, error) {
	activated := time.Date(2026, 5, 25, 14, 53, 54, 0, time.UTC)

	allocationParams := hkipo.DefaultParams()
	allocationParams.Config.AllocationModelVersion = "HKIPO_ALLOCATION_SELECTOR_V0_3"
	allocationParams.Config.AllocationProductionModel = "residual_surface_production"
	allocationParams.Config.AllocationPrimaryMetric = "amount_weighted_abs_error"
	allocationPack, err := json.Marshal(allocationParams)
	if err != nil {
		return nil, err
	}
	allocationReport, err := allocationReportFromSummary("data/hkipo/allocation_calibration_evaluation_summary.json")
	if err != nil {
		return nil, err
	}

	r39Pack, r39Report, err := r39FromSummary("data/hkipo/r39_return_analysis_summary.json")
	if err != nil {
		return nil, err
	}
	r48Pack, err := os.ReadFile("data/hkipo/return_model_champion_param_pack.json")
	if err != nil {
		return nil, err
	}
	r48Report, err := returnReportFromSummary("data/hkipo/return_model_evaluation_summary.json")
	if err != nil {
		return nil, err
	}

	d17Pack, d17Report, err := decisionFromGuardSummary("data/hkipo/roi_alpha_guard_17_summary.json")
	if err != nil {
		return nil, err
	}
	d18Pack, d18Report, err := decisionFromGuardSummary("data/hkipo/roi_alpha_guard_18_summary.json")
	if err != nil {
		return nil, err
	}
	d19Pack, d19Report, err := decisionFromGuardSummary("data/hkipo/roi_alpha_guard_19_summary.json")
	if err != nil {
		return nil, err
	}

	historicalRole := store.GeneRoleRetired
	var historicalActivatedAt *time.Time
	if activateHistorical {
		historicalRole = store.GeneRoleChampion
		historicalActivatedAt = &activated
	}

	specs := []restoreSpec{
		{
			ID:           17,
			ModelType:    modelTypeDecision,
			Role:         store.GeneRoleRetired,
			SourceModels: "allocation:46,return:39,restored:roi_alpha_guard_17",
			ParamPack:    d17Pack,
			WindowScores: d17Report,
		},
		{
			ID:           18,
			ModelType:    modelTypeDecision,
			Role:         store.GeneRoleRetired,
			SourceModels: "allocation:46,return:39,restored:roi_alpha_guard_18",
			ParamPack:    d18Pack,
			WindowScores: d18Report,
		},
		{
			ID:           19,
			ModelType:    modelTypeDecision,
			Role:         historicalRole,
			SourceModels: "allocation:46,return:48",
			ParamPack:    d19Pack,
			WindowScores: d19Report,
			ActivatedAt:  historicalActivatedAt,
		},
		{
			ID:           39,
			ModelType:    modelTypeReturn,
			Role:         store.GeneRoleRetired,
			SourceModels: "restored:r39_return_analysis_summary",
			ParamPack:    r39Pack,
			WindowScores: r39Report,
		},
		{
			ID:           46,
			ModelType:    modelTypeAllocation,
			Role:         historicalRole,
			SourceModels: "restored:allocation_calibration_evaluation_summary",
			ParamPack:    allocationPack,
			WindowScores: allocationReport,
			ActivatedAt:  historicalActivatedAt,
		},
		{
			ID:           48,
			ModelType:    modelTypeReturn,
			Role:         historicalRole,
			SourceModels: "restored:return_model_champion_param_pack;historical:R48",
			ParamPack:    r48Pack,
			WindowScores: r48Report,
			ActivatedAt:  historicalActivatedAt,
		},
	}
	if installR39Optimized {
		d49Pack, d49Report, err := optimizedR39DecisionPack()
		if err != nil {
			return nil, err
		}
		for i := range specs {
			switch specs[i].ID {
			case 46:
				specs[i].Role = store.GeneRoleChampion
				specs[i].ActivatedAt = &activated
			case 39:
				specs[i].Role = store.GeneRoleChampion
				specs[i].ActivatedAt = &activated
			case 48:
				specs[i].Role = store.GeneRoleRetired
				specs[i].ActivatedAt = nil
			case 19:
				specs[i].Role = store.GeneRoleRetired
				specs[i].ActivatedAt = nil
			}
		}
		specs = append(specs, restoreSpec{
			ID:           49,
			ModelType:    modelTypeDecision,
			Role:         store.GeneRoleChampion,
			SourceModels: "allocation:46,return:39,optimized:local_decision_grid_scan_r39",
			ParamPack:    d49Pack,
			WindowScores: d49Report,
			ScoreTotal:   0.9131376647716232,
			MaxDrawdown:  0.0607268173945932,
			ActivatedAt:  &activated,
		})
	}
	return specs, nil
}

func retireExistingChampions(tx *gorm.DB, modelType string, specs []restoreSpec) error {
	keep := make([]uint, 0)
	for _, spec := range specs {
		if spec.ModelType == modelType && spec.Role == store.GeneRoleChampion {
			keep = append(keep, spec.ID)
		}
	}
	if len(keep) == 0 {
		return nil
	}
	return tx.Model(&store.GeneRecord{}).
		Where("strategy_id = ? AND model_type = ? AND role = ?", hkipo.StrategyID, modelType, store.GeneRoleChampion).
		Where("id NOT IN ?", keep).
		Updates(map[string]any{
			"role":         store.GeneRoleRetired,
			"activated_at": nil,
		}).Error
}

func upsertGene(tx *gorm.DB, spec restoreSpec) error {
	now := time.Now().UTC()
	gene := store.GeneRecord{
		BaseModel: store.BaseModel{
			ID:        spec.ID,
			CreatedAt: now,
			UpdatedAt: now,
		},
		StrategyID:   hkipo.StrategyID,
		ModelType:    spec.ModelType,
		SourceModels: spec.SourceModels,
		Role:         spec.Role,
		ParamPack:    spec.ParamPack,
		ScoreTotal:   spec.ScoreTotal,
		MaxDrawdown:  spec.MaxDrawdown,
		WindowScores: spec.WindowScores,
		ActivatedAt:  spec.ActivatedAt,
	}
	return tx.Clauses(clause.OnConflict{
		Columns: []clause.Column{{Name: "id"}},
		DoUpdates: clause.Assignments(map[string]any{
			"updated_at":    now,
			"strategy_id":   gene.StrategyID,
			"model_type":    gene.ModelType,
			"source_models": gene.SourceModels,
			"role":          gene.Role,
			"param_pack":    gene.ParamPack,
			"score_total":   gene.ScoreTotal,
			"max_drawdown":  gene.MaxDrawdown,
			"window_scores": gene.WindowScores,
			"activated_at":  gene.ActivatedAt,
			"deleted_at":    nil,
		}),
	}).Create(&gene).Error
}

func backupSQLiteDB(dsn string) error {
	path, ok := strings.CutPrefix(dsn, "sqlite://")
	if !ok {
		return nil
	}
	if _, err := os.Stat(path); err != nil {
		return nil
	}
	backup := fmt.Sprintf("%s.restore-backup-%s", path, time.Now().UTC().Format("20060102-150405"))
	raw, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	if err := os.WriteFile(backup, raw, 0600); err != nil {
		return err
	}
	fmt.Printf("backup=%s\n", backup)
	return nil
}

func r39FromSummary(path string) ([]byte, []byte, error) {
	var summary struct {
		ParamPack json.RawMessage `json:"r39_param_pack"`
		Recent    []struct {
			ID     uint            `json:"id"`
			Report json.RawMessage `json:"report"`
		} `json:"recent_return_genes"`
	}
	if err := readJSON(path, &summary); err != nil {
		return nil, nil, err
	}
	report := json.RawMessage(`{}`)
	for _, gene := range summary.Recent {
		if gene.ID == 39 && len(gene.Report) > 0 {
			report = gene.Report
			break
		}
	}
	return summary.ParamPack, report, nil
}

func returnReportFromSummary(path string) ([]byte, error) {
	var summary struct {
		SampleCount         int    `json:"sample_count"`
		ProductionModelKind string `json:"return_production_model_kind"`
		CurrentModelMetrics struct {
			Count             int     `json:"count"`
			ReturnRMSE        float64 `json:"return_rmse"`
			DirectionAccuracy float64 `json:"direction_accuracy"`
			BreakRecall       float64 `json:"break_recall"`
		} `json:"current_model_metrics"`
		RuleBaselineMetrics struct {
			ReturnRMSE        float64 `json:"return_rmse"`
			DirectionAccuracy float64 `json:"direction_accuracy"`
		} `json:"rule_baseline_metrics"`
	}
	if err := readJSON(path, &summary); err != nil {
		return nil, err
	}
	report := hkipo.CalibrationReport{
		ModelKind:         summary.ProductionModelKind,
		SampleCount:       summary.SampleCount,
		TestCount:         summary.CurrentModelMetrics.Count,
		TestRMSE:          summary.CurrentModelMetrics.ReturnRMSE,
		TestDirectionRate: summary.CurrentModelMetrics.DirectionAccuracy,
		BreakAUC:          summary.CurrentModelMetrics.BreakRecall,
		BaselineRMSE:      summary.RuleBaselineMetrics.ReturnRMSE,
		BaselineDirection: summary.RuleBaselineMetrics.DirectionAccuracy,
	}
	return json.Marshal(report)
}

func allocationReportFromSummary(path string) ([]byte, error) {
	var summary struct {
		EvaluatedRows          int    `json:"evaluated_rows"`
		ActualProductionModel  string `json:"actual_production_model"`
		ProductionModelMetrics struct {
			RMSE                 float64 `json:"rmse"`
			MAE                  float64 `json:"mae"`
			ClippedMAPE20        float64 `json:"clipped_mape_20"`
			AmountWeightedAbsErr float64 `json:"amount_weighted_abs_error"`
			ProfitExposureErrHKD float64 `json:"allocation_profit_exposure_error_hkd"`
			CalibratedCount      int     `json:"calibrated_count"`
			RuleFallbackCount    int     `json:"rule_fallback_count"`
		} `json:"production_model_metrics"`
		RuleOnlyMetrics struct {
			RMSE float64 `json:"rmse"`
		} `json:"rule_only_metrics"`
	}
	if err := readJSON(path, &summary); err != nil {
		return nil, err
	}
	report := hkipo.CalibrationReport{
		ModelKind:                   summary.ActualProductionModel,
		SampleCount:                 summary.EvaluatedRows,
		TestCount:                   summary.EvaluatedRows,
		TestRMSE:                    summary.ProductionModelMetrics.RMSE,
		AllocationRMSE:              summary.ProductionModelMetrics.RMSE,
		AllocationMAE:               summary.ProductionModelMetrics.MAE,
		AllocationClippedMAPE20:     summary.ProductionModelMetrics.ClippedMAPE20,
		AllocationAmountWeightedAbs: summary.ProductionModelMetrics.AmountWeightedAbsErr,
		AllocationExposureErrorHKD:  summary.ProductionModelMetrics.ProfitExposureErrHKD,
		AllocationEvaluatedRows:     summary.EvaluatedRows,
		AllocationCalibratedCount:   summary.ProductionModelMetrics.CalibratedCount,
		AllocationRuleFallbackCount: summary.ProductionModelMetrics.RuleFallbackCount,
		AllocationProductionModel:   summary.ActualProductionModel,
		AllocationBaselineRMSE:      summary.RuleOnlyMetrics.RMSE,
	}
	return json.Marshal(report)
}

func decisionFromGuardSummary(path string) ([]byte, []byte, error) {
	var summary struct {
		Model          string `json:"model"`
		SelectedConfig struct {
			ModelKind          string  `json:"model_kind"`
			MinExpectedNetPct  float64 `json:"min_expected_net_pct"`
			MaxLossProbability float64 `json:"max_loss_probability"`
			DefaultDaysLocked  int     `json:"default_days_locked"`
		} `json:"selected_config"`
		Overall struct {
			ROI            float64 `json:"roi"`
			MaxDrawdown    float64 `json:"max_drawdown"`
			SubscribeCount int     `json:"subscribe_count"`
			WinCount       int     `json:"win_count"`
			LossCount      int     `json:"loss_count"`
		} `json:"overall"`
		SubscribeCount int     `json:"subscribe_count"`
		MaxDrawdown    float64 `json:"max_drawdown"`
		BaselineROI    float64 `json:"baseline_roi"`
	}
	if err := readJSON(path, &summary); err != nil {
		return nil, nil, err
	}
	params := hkipo.DefaultParams()
	params.Config.ModelKind = summary.SelectedConfig.ModelKind
	params.Config.MinExpectedNetPct = summary.SelectedConfig.MinExpectedNetPct
	params.Config.MaxLossProbability = summary.SelectedConfig.MaxLossProbability
	params.Config.DefaultDaysLocked = summary.SelectedConfig.DefaultDaysLocked
	params.Config.ApplicationPolicy = hkipo.ApplicationPolicyEVFilter
	pack, err := json.Marshal(params)
	if err != nil {
		return nil, nil, err
	}
	sampleCount := summary.Overall.SubscribeCount
	if sampleCount == 0 {
		sampleCount = summary.SubscribeCount
	}
	score := summary.Overall.ROI
	if score == 0 {
		score = summary.BaselineROI
	}
	report, err := json.Marshal(hkipo.CalibrationReport{
		ModelKind:   summary.SelectedConfig.ModelKind,
		SampleCount: sampleCount,
		TestCount:   sampleCount,
		TestRMSE:    -score,
	})
	if err != nil {
		return nil, nil, err
	}
	return pack, report, nil
}

func optimizedR39DecisionPack() ([]byte, []byte, error) {
	params := hkipo.DefaultParams()
	params.Config.ModelKind = "ridge_v1"
	params.Config.ApplicationPolicy = hkipo.ApplicationPolicyEVFilter
	params.Config.ExecutionMode = hkipo.ExecutionModeFinancing
	params.Config.FinancingLeverage = 10
	params.Config.MinExpectedNetPct = -0.01
	params.Config.MaxLossProbability = 0.26
	params.Config.MaxCashPctPerIPO = 1
	params.Config.MaxApplicationHKD = 0
	params.Config.DefaultDaysLocked = 1
	pack, err := json.Marshal(params)
	if err != nil {
		return nil, nil, err
	}
	report, err := json.Marshal(hkipo.CalibrationReport{
		ModelKind:         "ridge_v1",
		SampleCount:       89,
		TestCount:         89,
		TestRMSE:          -0.9131376647716232,
		TestDirectionRate: 0.8876404494382022,
	})
	if err != nil {
		return nil, nil, err
	}
	return pack, report, nil
}

func readJSON(path string, target any) error {
	raw, err := os.ReadFile(filepath.Clean(path))
	if err != nil {
		return err
	}
	return json.Unmarshal(raw, target)
}
