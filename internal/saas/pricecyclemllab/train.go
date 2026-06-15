package pricecyclemllab

import (
	"errors"
	"fmt"
	"math"
	"time"

	"quantsaas/internal/quant"
)

func TrainBundle(dataset Dataset, cfg TrainerConfig) (ModelBundle, error) {
	cfg = normalizeTrainerConfig(cfg)
	if len(dataset.Rows) < 20 {
		return ModelBundle{}, fmt.Errorf("need at least 20 labeled rows, got %d", len(dataset.Rows))
	}
	tcn, err := TrainModel(dataset, ModelKeyTCN, cfg)
	if err != nil {
		return ModelBundle{}, err
	}
	patch, err := TrainModel(dataset, ModelKeyPatchTST, cfg)
	if err != nil {
		return ModelBundle{}, err
	}
	trainEndIdx := tcn.TrainRows - 1
	if trainEndIdx < 0 {
		trainEndIdx = 0
	}
	if trainEndIdx >= len(dataset.Rows) {
		trainEndIdx = len(dataset.Rows) - 1
	}
	return ModelBundle{
		SchemaVersion: 1,
		StrategyID:    StrategyID,
		Symbol:        dataset.Symbol,
		Interval:      dataset.Interval,
		CreatedAt:     time.Now().UTC().Format(time.RFC3339),
		Metadata:      newModelMetadata(dataset.LabelMode, dataset.FeatureSchemaHash, dataset.ConfigHash),
		TrainStartMS:  dataset.Rows[0].OpenTimeMS,
		TrainEndMS:    dataset.Rows[trainEndIdx].OpenTimeMS,
		LabelHorizons: dataset.LabelHorizons,
		LabelMode:     dataset.LabelMode,
		Models: map[string]LinearScoreModel{
			ModelKeyTCN:      tcn,
			ModelKeyPatchTST: patch,
		},
	}, nil
}

func TrainModel(dataset Dataset, key string, cfg TrainerConfig) (LinearScoreModel, error) {
	cfg = normalizeTrainerConfig(cfg)
	featureNames, features, family, err := featureMatrix(dataset, key)
	if err != nil {
		return LinearScoreModel{}, err
	}
	if len(features) != len(dataset.Rows) {
		return LinearScoreModel{}, errors.New("feature matrix length does not match dataset rows")
	}
	trainCount := int(math.Round(float64(len(dataset.Rows)) * cfg.TrainRatio))
	if trainCount < 10 {
		trainCount = 10
	}
	if trainCount >= len(dataset.Rows) {
		trainCount = len(dataset.Rows) - 1
	}
	if len(dataset.Rows)-trainCount < 1 {
		return LinearScoreModel{}, errors.New("validation split is empty")
	}

	means, stddevs := fitStandardizer(features[:trainCount])
	weights := sampleWeights(dataset.Rows)
	heads := map[string]LinearHead{
		"buy_score":           trainHead(features, labelValues(dataset.Rows, "buy_score"), weights, trainCount, means, stddevs, cfg),
		"sell_score":          trainHead(features, labelValues(dataset.Rows, "sell_score"), weights, trainCount, means, stddevs, cfg),
		"trend_score":         trainHead(features, labelValues(dataset.Rows, "trend_score"), weights, trainCount, means, stddevs, cfg),
		"drawdown_risk_score": trainHead(features, labelValues(dataset.Rows, "drawdown_risk_score"), weights, trainCount, means, stddevs, cfg),
		"position_residual":   trainHead(features, labelValues(dataset.Rows, "position_residual"), weights, trainCount, means, stddevs, cfg),
	}
	metrics := ModelMetrics{
		BuyMAE:          heads["buy_score"].ValidationMAE,
		SellMAE:         heads["sell_score"].ValidationMAE,
		TrendMAE:        heads["trend_score"].ValidationMAE,
		DrawdownRiskMAE: heads["drawdown_risk_score"].ValidationMAE,
	}
	metrics.MeanValidationMAE = (metrics.BuyMAE + metrics.SellMAE + metrics.TrendMAE + metrics.DrawdownRiskMAE) / 4
	metrics.Confidence = quant.ClipFloat64(1-metrics.MeanValidationMAE/45, 0.20, 0.95)
	return LinearScoreModel{
		Name:           key,
		Family:         family,
		FeatureNames:   featureNames,
		FeatureMeans:   means,
		FeatureStdDevs: stddevs,
		Heads:          heads,
		Metrics:        metrics,
		Trainer:        cfg,
		TrainRows:      trainCount,
		ValidationRows: len(dataset.Rows) - trainCount,
	}, nil
}

func PredictLatest(bundle ModelBundle, points []FeaturePoint) (InferenceOutput, error) {
	if len(points) == 0 {
		return InferenceOutput{}, errors.New("no feature points available for inference")
	}
	point := points[len(points)-1]
	tcn, err := modelScores(bundle.Models[ModelKeyTCN], point.TCNFeatures)
	if err != nil {
		return InferenceOutput{}, fmt.Errorf("predict tcn: %w", err)
	}
	patch, err := modelScores(bundle.Models[ModelKeyPatchTST], point.PatchTSTFeatures)
	if err != nil {
		return InferenceOutput{}, fmt.Errorf("predict patchtst: %w", err)
	}
	return InferenceOutput{
		StrategyID: StrategyID,
		Symbol:     bundle.Symbol,
		Interval:   bundle.Interval,
		Metadata:   bundle.Metadata,
		AsOf: AsOfInfo{
			AsOfTrainStartTimeMS:  bundle.TrainStartMS,
			AsOfTrainEndTimeMS:    bundle.TrainEndMS,
			AsOfOpenTimeMS:        point.OpenTimeMS,
			AsOfCloseTimeMS:       point.CloseTimeMS,
			FeatureEndOpenTimeMS:  point.OpenTimeMS,
			DecisionForOpenTimeMS: point.OpenTimeMS,
			ExecutionLagBars:      0,
		},
		OpenTimeMS:     point.OpenTimeMS,
		Close:          point.Close,
		TCNScores:      tcn,
		PatchTSTScores: patch,
		RuntimeStatePatch: map[string]interface{}{
			"tcn_scores":      scoreLayerMap(tcn),
			"patchtst_scores": scoreLayerMap(patch),
		},
	}, nil
}

func modelScores(model LinearScoreModel, features []float64) (ScoreLayer, error) {
	if len(model.FeatureNames) == 0 || len(model.FeatureNames) != len(features) {
		return ScoreLayer{}, fmt.Errorf("feature length mismatch: model=%d input=%d", len(model.FeatureNames), len(features))
	}
	if len(model.FeatureMeans) != len(features) || len(model.FeatureStdDevs) != len(features) {
		return ScoreLayer{}, errors.New("model standardizer length mismatch")
	}
	headScore := func(name string) (float64, error) {
		head, ok := model.Heads[name]
		if !ok {
			return 0, fmt.Errorf("missing head %s", name)
		}
		pred := head.Bias
		for i, value := range features {
			std := model.FeatureStdDevs[i]
			if std == 0 {
				std = 1
			}
			pred += head.Weights[i] * ((value - model.FeatureMeans[i]) / std)
		}
		return quant.ClipFloat64(pred*100, 0, 100), nil
	}
	buy, err := headScore("buy_score")
	if err != nil {
		return ScoreLayer{}, err
	}
	sell, err := headScore("sell_score")
	if err != nil {
		return ScoreLayer{}, err
	}
	trend, err := headScore("trend_score")
	if err != nil {
		return ScoreLayer{}, err
	}
	risk, err := headScore("drawdown_risk_score")
	if err != nil {
		return ScoreLayer{}, err
	}
	return ScoreLayer{
		BuyScore:          buy,
		SellScore:         sell,
		TrendScore:        trend,
		DrawdownRiskScore: risk,
		Confidence:        model.Metrics.Confidence,
		Available:         true,
	}, nil
}

func modelPositionResidual(model LinearScoreModel, features []float64) (float64, bool) {
	if len(model.FeatureNames) == 0 || len(model.FeatureNames) != len(features) {
		return 0, false
	}
	if len(model.FeatureMeans) != len(features) || len(model.FeatureStdDevs) != len(features) {
		return 0, false
	}
	head, ok := model.Heads["position_residual"]
	if !ok {
		return 0, false
	}
	pred := head.Bias
	for i, value := range features {
		pred += head.Weights[i] * standardized(value, model.FeatureMeans[i], model.FeatureStdDevs[i])
	}
	scaled := quant.ClipFloat64(pred, 0, 1)
	return quant.ClipFloat64(scaled*0.30-0.15, -0.15, 0.15), true
}

func trainHead(features [][]float64, targets []float64, sampleWeights []float64, trainCount int, means, stddevs []float64, cfg TrainerConfig) LinearHead {
	featureCount := len(means)
	weights := make([]float64, featureCount)
	bias := weightedMean(targets[:trainCount], sampleWeights[:trainCount])
	for epoch := 0; epoch < cfg.Epochs; epoch++ {
		gradWeights := make([]float64, featureCount)
		gradBias := 0.0
		totalWeight := 0.0
		for i := 0; i < trainCount; i++ {
			pred := bias + dotStandardized(weights, features[i], means, stddevs)
			err := pred - targets[i]
			weight := sampleWeights[i]
			if weight <= 0 {
				weight = 1
			}
			totalWeight += weight
			gradBias += err * weight
			for j := 0; j < featureCount; j++ {
				gradWeights[j] += err * standardized(features[i][j], means[j], stddevs[j]) * weight
			}
		}
		if totalWeight <= 0 {
			totalWeight = float64(trainCount)
		}
		scale := 1 / totalWeight
		bias -= cfg.LearningRate * gradBias * scale
		for j := 0; j < featureCount; j++ {
			grad := gradWeights[j]*scale + cfg.L2*weights[j]
			weights[j] -= cfg.LearningRate * grad
		}
	}
	return LinearHead{
		Bias:          bias,
		Weights:       weights,
		TrainMAE:      mae(features[:trainCount], targets[:trainCount], weights, bias, means, stddevs),
		ValidationMAE: mae(features[trainCount:], targets[trainCount:], weights, bias, means, stddevs),
	}
}

func featureMatrix(dataset Dataset, key string) ([]string, [][]float64, string, error) {
	switch key {
	case ModelKeyTCN:
		matrix := make([][]float64, 0, len(dataset.Rows))
		for _, row := range dataset.Rows {
			matrix = append(matrix, row.TCNFeatures)
		}
		return dataset.TCNFeatureNames, matrix, "tcn_linear_surrogate", nil
	case ModelKeyPatchTST:
		matrix := make([][]float64, 0, len(dataset.Rows))
		for _, row := range dataset.Rows {
			matrix = append(matrix, row.PatchTSTFeatures)
		}
		return dataset.PatchTSTFeatureNames, matrix, "patchtst_linear_surrogate", nil
	default:
		return nil, nil, "", fmt.Errorf("unknown model key %q", key)
	}
}

func fitStandardizer(features [][]float64) ([]float64, []float64) {
	if len(features) == 0 {
		return nil, nil
	}
	featureCount := len(features[0])
	means := make([]float64, featureCount)
	stddevs := make([]float64, featureCount)
	for _, row := range features {
		for j, value := range row {
			means[j] += value
		}
	}
	for j := range means {
		means[j] /= float64(len(features))
	}
	for _, row := range features {
		for j, value := range row {
			diff := value - means[j]
			stddevs[j] += diff * diff
		}
	}
	for j := range stddevs {
		stddevs[j] = math.Sqrt(stddevs[j] / float64(len(features)))
		if stddevs[j] == 0 || math.IsNaN(stddevs[j]) || math.IsInf(stddevs[j], 0) {
			stddevs[j] = 1
		}
	}
	return means, stddevs
}

func labelValues(rows []DatasetRow, name string) []float64 {
	out := make([]float64, 0, len(rows))
	for _, row := range rows {
		switch name {
		case "buy_score":
			out = append(out, row.Labels.BuyScore/100)
		case "sell_score":
			out = append(out, row.Labels.SellScore/100)
		case "trend_score":
			out = append(out, row.Labels.TrendScore/100)
		case "drawdown_risk_score":
			out = append(out, row.Labels.DrawdownRiskScore/100)
		case "position_residual":
			out = append(out, quant.ClipFloat64((row.ResidualLabels.LabelPositionResidual+0.15)/0.30, 0, 1))
		}
	}
	return out
}

func sampleWeights(rows []DatasetRow) []float64 {
	out := make([]float64, 0, len(rows))
	for _, row := range rows {
		weight := row.SampleWeight
		if weight <= 0 {
			weight = 1
		}
		out = append(out, weight)
	}
	return out
}

func mae(features [][]float64, targets []float64, weights []float64, bias float64, means, stddevs []float64) float64 {
	if len(features) == 0 {
		return 0
	}
	total := 0.0
	for i, row := range features {
		pred := quant.ClipFloat64(bias+dotStandardized(weights, row, means, stddevs), 0, 1)
		total += math.Abs(pred - targets[i])
	}
	return 100 * total / float64(len(features))
}

func dotStandardized(weights []float64, row []float64, means, stddevs []float64) float64 {
	out := 0.0
	for i, weight := range weights {
		out += weight * standardized(row[i], means[i], stddevs[i])
	}
	return out
}

func standardized(value, mean, stddev float64) float64 {
	if stddev == 0 {
		return 0
	}
	return (value - mean) / stddev
}

func mean(values []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sum := 0.0
	for _, value := range values {
		sum += value
	}
	return sum / float64(len(values))
}

func weightedMean(values, weights []float64) float64 {
	if len(values) == 0 {
		return 0
	}
	sum := 0.0
	totalWeight := 0.0
	for i, value := range values {
		weight := 1.0
		if i < len(weights) && weights[i] > 0 {
			weight = weights[i]
		}
		sum += value * weight
		totalWeight += weight
	}
	if totalWeight <= 0 {
		return mean(values)
	}
	return sum / totalWeight
}

func normalizeTrainerConfig(cfg TrainerConfig) TrainerConfig {
	defaults := DefaultTrainerConfig()
	if cfg.TrainRatio <= 0 || cfg.TrainRatio >= 1 {
		cfg.TrainRatio = defaults.TrainRatio
	}
	if cfg.Epochs <= 0 {
		cfg.Epochs = defaults.Epochs
	}
	if cfg.LearningRate <= 0 {
		cfg.LearningRate = defaults.LearningRate
	}
	if cfg.L2 < 0 {
		cfg.L2 = defaults.L2
	}
	return cfg
}

func scoreLayerMap(layer ScoreLayer) map[string]interface{} {
	return map[string]interface{}{
		"buy_score":           layer.BuyScore,
		"sell_score":          layer.SellScore,
		"trend_score":         layer.TrendScore,
		"drawdown_risk_score": layer.DrawdownRiskScore,
		"confidence":          layer.Confidence,
		"available":           layer.Available,
	}
}
