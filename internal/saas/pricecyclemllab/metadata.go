package pricecyclemllab

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"time"
)

const modelMetadataVersion = "pricecycleml-surrogate-v1"

func newModelMetadata(trainingObjective, featureSchemaHash, configHash string) ModelMetadata {
	if trainingObjective == "" {
		trainingObjective = LabelModeTeacherBlend
	}
	return ModelMetadata{
		ModelType:         ModelTypeGoLinearSurrogate,
		ModelFamily:       ModelFamilyPriceCycleMLSurrogate,
		IsDeepModel:       false,
		TrainingObjective: trainingObjective,
		DataPolicy:        DataPolicyBTCOHLCCycleOnly,
		FeatureSchemaHash: featureSchemaHash,
		ConfigHash:        configHash,
		GeneratedAt:       time.Now().UTC().Format(time.RFC3339),
		Version:           modelMetadataVersion,
	}
}

func hashJSON(value any) string {
	raw, err := json.Marshal(value)
	if err != nil {
		return ""
	}
	sum := sha256.Sum256(raw)
	return hex.EncodeToString(sum[:])
}

func featureSchemaHash(tcnNames, patchNames []string) string {
	return hashJSON(struct {
		TCN      []string `json:"tcn"`
		PatchTST []string `json:"patchtst"`
	}{
		TCN:      tcnNames,
		PatchTST: patchNames,
	})
}
