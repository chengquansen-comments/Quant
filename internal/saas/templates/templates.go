package templates

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"

	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/cyclebreak"
	"quantsaas/internal/strategies/cyclepivot"
	"quantsaas/internal/strategies/cyclesig"
	"quantsaas/internal/strategies/cyclesigdonchian"
	"quantsaas/internal/strategies/donchian"
	"quantsaas/internal/strategies/hkipo"
	"quantsaas/internal/strategies/researchspot"
	"quantsaas/internal/strategies/sigbalance"
	"quantsaas/internal/strategies/trendvol"
	"quantsaas/internal/strategy"

	"gorm.io/gorm"
)

func BuiltinManifests() []strategy.Manifest {
	manifests := []strategy.Manifest{
		sigbalance.Manifest,
		cyclesig.Manifest,
		cyclesigdonchian.Manifest,
		cyclebreak.Manifest,
		cyclepivot.Manifest,
		donchian.Manifest,
		trendvol.Manifest,
		hkipo.Manifest,
	}
	manifests = append(manifests, researchspot.Manifests...)
	return manifests
}

func EnsureBuiltin(ctx context.Context, db *store.DB) error {
	for _, manifest := range BuiltinManifests() {
		if err := ensureOne(ctx, db, manifest); err != nil {
			return err
		}
	}
	return nil
}

func ensureOne(ctx context.Context, db *store.DB, manifest strategy.Manifest) error {
	manifestBytes, err := json.Marshal(manifest)
	if err != nil {
		return fmt.Errorf("marshal strategy manifest: %w", err)
	}

	template := store.StrategyTemplate{
		StrategyID: manifest.StrategyID,
		Name:       manifest.Name,
		Version:    manifest.Version,
		IsSpot:     manifest.IsSpot,
		Manifest:   manifestBytes,
	}

	tx := db.WithContext(ctx)

	var tombstone store.StrategyTemplateTombstone
	tombstoneResult := tx.Where("strategy_id = ? AND version = ?", template.StrategyID, template.Version).First(&tombstone)
	if tombstoneResult.Error == nil {
		return nil
	}
	if !errors.Is(tombstoneResult.Error, gorm.ErrRecordNotFound) {
		return tombstoneResult.Error
	}

	var existing store.StrategyTemplate
	result := tx.Unscoped().Where("strategy_id = ? AND version = ?", template.StrategyID, template.Version).First(&existing)
	if result.Error == nil {
		return tx.Unscoped().Model(&existing).Updates(map[string]any{
			"name":     template.Name,
			"is_spot":  template.IsSpot,
			"manifest": template.Manifest,
		}).Error
	}
	if !errors.Is(result.Error, gorm.ErrRecordNotFound) {
		return result.Error
	}
	return tx.Create(&template).Error
}
