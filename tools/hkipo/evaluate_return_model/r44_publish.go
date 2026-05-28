package main

import (
	"encoding/json"
	"fmt"
	"math"
	"time"

	"gorm.io/gorm"

	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"
)

const r44FrontendSourceModels = "return:39,source:exp_rank_score_sidecar_v1,target:R44,runtime_guard_pass:true"

type r44FrontendPublishResult struct {
	GeneID           uint      `json:"gene_id"`
	DisplayID        string    `json:"display_id"`
	Role             string    `json:"role"`
	ModelType        string    `json:"model_type"`
	Created          bool      `json:"created"`
	Updated          bool      `json:"updated"`
	PromotionChanged bool      `json:"promotion_changed"`
	RetiredStale     int64     `json:"retired_stale"`
	SourceModels     string    `json:"source_models"`
	PublishedAt      time.Time `json:"published_at"`
}

func publishR44FrontendChallenger(inputPath, allocationPath, mode string) (r44FrontendPublishResult, error) {
	report, err := runR44Promotion(inputPath, allocationPath, mode)
	if err != nil {
		return r44FrontendPublishResult{}, err
	}
	if !report.PromotionCandidate {
		return r44FrontendPublishResult{}, fmt.Errorf("r44 promotion guard failed: %s", report.PromotionReason)
	}

	db, sqlDB, err := openR40DB("config.yaml")
	if err != nil {
		return r44FrontendPublishResult{}, err
	}
	defer sqlDB.Close()

	var result r44FrontendPublishResult
	err = db.Transaction(func(tx *gorm.DB) error {
		baseGene, err := loadOptionalReturnGene(tx, 39)
		if err != nil {
			return fmt.Errorf("load R39 base gene: %w", err)
		}
		if baseGene == nil {
			return fmt.Errorf("R39 return gene not found")
		}
		paramPack, err := r44FrontendParamPack(*baseGene)
		if err != nil {
			return err
		}
		windowScores, err := r44FrontendWindowScores(report)
		if err != nil {
			return err
		}
		scoreTotal := r44FrontendScoreTotal(report.R44Metrics)
		publishedID := uint(0)

		var existing store.GeneRecord
		findErr := tx.Where("strategy_id = ? AND model_type = ? AND role = ? AND source_models = ?", targetStrategyID, modelTypeReturn, store.GeneRoleChallenger, r44FrontendSourceModels).
			Order("id DESC").
			First(&existing).Error
		now := time.Now().UTC()
		if findErr == nil {
			if err := tx.Model(&store.GeneRecord{}).
				Where("id = ? AND strategy_id = ?", existing.ID, targetStrategyID).
				Updates(map[string]any{
					"param_pack":    paramPack,
					"score_total":   scoreTotal,
					"max_drawdown":  0,
					"window_scores": windowScores,
					"source_models": r44FrontendSourceModels,
				}).Error; err != nil {
				return err
			}
			result = r44FrontendPublishResult{GeneID: existing.ID, DisplayID: fmt.Sprintf("R%d", existing.ID), Role: existing.Role, ModelType: existing.ModelType, Updated: true, SourceModels: r44FrontendSourceModels, PublishedAt: now}
			publishedID = existing.ID
		} else if findErr != nil && findErr != gorm.ErrRecordNotFound {
			return findErr
		} else {
			record := store.GeneRecord{
				StrategyID:   targetStrategyID,
				ModelType:    modelTypeReturn,
				SourceModels: r44FrontendSourceModels,
				Role:         store.GeneRoleChallenger,
				ParamPack:    paramPack,
				ScoreTotal:   scoreTotal,
				MaxDrawdown:  0,
				WindowScores: windowScores,
			}
			if err := tx.Create(&record).Error; err != nil {
				return err
			}
			result = r44FrontendPublishResult{GeneID: record.ID, DisplayID: fmt.Sprintf("R%d", record.ID), Role: record.Role, ModelType: record.ModelType, Created: true, SourceModels: record.SourceModels, PublishedAt: now}
			publishedID = record.ID
		}

		retire := tx.Model(&store.GeneRecord{}).
			Where("strategy_id = ? AND model_type = ? AND role = ? AND id <> ? AND source_models LIKE ? AND source_models NOT LIKE ?",
				targetStrategyID, modelTypeReturn, store.GeneRoleChallenger, publishedID, "%target:R44%", "%runtime_guard_pass:true%").
			Update("role", store.GeneRoleRetired)
		if retire.Error != nil {
			return retire.Error
		}
		result.RetiredStale = retire.RowsAffected
		return nil
	})
	if err != nil {
		return r44FrontendPublishResult{}, err
	}
	return result, nil
}

func r44FrontendParamPack(baseGene store.GeneRecord) ([]byte, error) {
	params, err := hkipo.DecodeParams(baseGene.ParamPack)
	if err != nil {
		return nil, fmt.Errorf("decode R39 params: %w", err)
	}
	params.Config.ReturnModelVersion = hkipo.ReturnModelVersionR44
	params.Config.ReturnEnabledModules = uniqueStrings(append(params.Config.ReturnEnabledModules,
		"market_regime_prior_v2_production",
		"r41_sparse_gate",
		"r44_rank_score_sidecar",
	))
	params.Config.ReturnDisabledModules = uniqueStrings(append(params.Config.ReturnDisabledModules,
		"alpha_overlay",
		"batch_rank",
		"break_tail",
		"global_break_penalty",
	))
	params.Config.ReturnFallbackChain = []string{
		"r44_rank_score_sidecar",
		"r41_sparse_gated_r40_alpha",
		"market_regime_alpha_production",
		"market_regime_prior_v2",
		"ridge_v1_affine_calibrated",
		"heuristic_rule_baseline",
	}
	return hkipo.EncodeParams(params)
}

func r44FrontendWindowScores(report r44PromotionReport) ([]byte, error) {
	r44 := report.R44Metrics
	r39 := report.BaselineMetrics[modelR39]
	calibration := hkipo.CalibrationReport{
		ModelKind:          modelR44,
		SampleCount:        int(math.Round(float64(r44.Count))),
		TestCount:          int(math.Round(float64(r44.Count))),
		FeatureCount:       len(report.LiveFeatureAllowlist),
		TestRMSE:           r44.ReturnRMSE,
		TestDirectionRate:  r44.DirectionAccuracy,
		BreakAUC:           r44.LossIPOAvoidanceRate,
		BaselineRMSE:       r39.ReturnRMSE,
		BaselineDirection:  r39.DirectionAccuracy,
		ReturnResidualP05:  report.Diagnostics.TopKOverlapWithActual,
		ReturnResidualP50:  r44.EVRankCorrelation,
		ReturnResidualP95:  r44.TopKEVHitRate,
		RawTestRMSE:        r44.ExpectedNetProfitErrorHKD,
		RawTrainRMSE:       r44.PairwiseAccuracy,
		TrainDirectionRate: r44.SameBatchBestPickRate,
	}
	return json.Marshal(calibration)
}

func r44FrontendScoreTotal(metrics returnModelMetrics) float64 {
	return metrics.DirectionAccuracy + metrics.EVRankCorrelation + metrics.TopKEVHitRate + metrics.LossIPOAvoidanceRate - metrics.ReturnMAE - metrics.ExpectedNetProfitErrorHKD/1000
}

func uniqueStrings(values []string) []string {
	seen := make(map[string]bool, len(values))
	out := make([]string, 0, len(values))
	for _, value := range values {
		if value == "" || seen[value] {
			continue
		}
		seen[value] = true
		out = append(out, value)
	}
	return out
}
