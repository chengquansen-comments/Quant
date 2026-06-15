package shorttcnlab

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"math"
	"time"
)

func DefaultTrainerConfig() TrainerConfig {
	return TrainerConfig{TrainRatio: 0.8, L2: 0.002}
}

func TrainBundle(dataset Dataset, trainerCfg TrainerConfig) (ModelBundle, error) {
	if len(dataset.Rows) < 2 {
		return ModelBundle{}, ErrInsufficientBars
	}
	trainerCfg = trainerCfg.Normalize()
	trainRows, validationRows := SplitTrainValidation(dataset.Rows, trainerCfg.TrainRatio)
	scaler := FitStandardScaler(trainRows, dataset.FeatureSchema.Hash)
	featureCount := len(dataset.FeatureColumns)
	weights := make([]float64, featureCount)
	var targetMean float64
	for _, row := range trainRows {
		targetMean += trainingTarget(row.Label)
	}
	targetMean /= float64(len(trainRows))
	for _, row := range trainRows {
		scaled := scaler.Transform(row.Features)
		target := trainingTarget(row.Label) - targetMean
		for j, v := range scaled {
			weights[j] += v * target
		}
	}
	denom := float64(len(trainRows)) + trainerCfg.L2
	for j := range weights {
		weights[j] = clamp(weights[j]/denom, -0.08, 0.08)
	}

	mae := validationMAE(validationRows, scaler, weights, targetMean)
	metadata := ModelMetadata{
		StrategyID:        StrategyID,
		ModelType:         ModelType,
		IsDeepModel:       false,
		TrainingObjective: "classification_edge_risk_position_surrogate",
		DataPolicy:        DataPolicy,
		FeatureSchemaHash: dataset.FeatureSchema.Hash,
		ConfigHash:        ConfigHash(dataset.Config),
		GeneratedAt:       time.Now().UTC().Format(time.RFC3339),
		Version:           Version,
		ResearchOnly:      true,
		ShadowOnly:        true,
		ProductionEnabled: false,
		PromoteAllowed:    false,
	}
	bundle := ModelBundle{
		StrategyID:    StrategyID,
		Symbol:        dataset.Symbol,
		Timeframe:     dataset.Timeframe,
		CreatedAt:     metadata.GeneratedAt,
		TrainStartMS:  trainRows[0].OpenTime,
		TrainEndMS:    trainRows[len(trainRows)-1].OpenTime,
		Config:        dataset.Config,
		Metadata:      metadata,
		FeatureSchema: dataset.FeatureSchema,
		Scaler:        scaler,
		Weights:       weights,
		Bias:          targetMean,
		Metrics: ModelMetrics{
			TrainRows:         len(trainRows),
			ValidationRows:    len(validationRows),
			MeanValidationMAE: mae,
			Confidence:        clamp(1/(1+mae*35), 0.05, 0.95),
		},
	}
	return bundle, nil
}

func PredictScoreSeries(bundle ModelBundle, points []FeaturePoint) ([]ScorePoint, error) {
	if len(points) < 2 {
		return nil, ErrInsufficientBars
	}
	nameIndex := make(map[string]int, len(bundle.FeatureSchema.FeatureNames))
	for i, name := range bundle.FeatureSchema.FeatureNames {
		nameIndex[name] = i
	}
	cfg := bundle.Config.Normalize()
	scores := make([]ScorePoint, 0, len(points)-1)
	for i := cfg.InputLength - 1; i < len(points)-1; i++ {
		point := points[i]
		if len(point.Values) != len(bundle.Weights) {
			return nil, fmt.Errorf("feature length mismatch at %d: got %d want %d", i, len(point.Values), len(bundle.Weights))
		}
		score := PredictPoint(bundle, point, points[i+1].OpenTime, nameIndex)
		scores = append(scores, score)
	}
	return scores, nil
}

func PredictPoint(bundle ModelBundle, point FeaturePoint, executionBarTime int64, nameIndex map[string]int) ScorePoint {
	scaled := bundle.Scaler.Transform(point.Values)
	edge := bundle.Bias
	for i, v := range scaled {
		if i < len(bundle.Weights) {
			edge += bundle.Weights[i] * v
		}
	}
	edge = clamp(edge, -0.25, 0.25)
	vol := math.Abs(featureByName(point.Values, nameIndex, "realized_vol_24"))
	drawdown := math.Abs(math.Min(0, featureByName(point.Values, nameIndex, "rolling_drawdown_48")))
	momentum := featureByName(point.Values, nameIndex, "roc_24") + featureByName(point.Values, nameIndex, "macd_hist_price_only")
	risk := clamp(40-edge*300+vol*1200+drawdown*250, 0, 100)
	buy := clamp(50+edge*900+momentum*250-risk*0.12, 0, 100)
	sell := clamp(50-edge*900-momentum*120+risk*0.2, 0, 100)
	hold := clamp(100-math.Abs(buy-sell), 0, 100)

	cfg := bundle.Config.Normalize()
	costBuffer := (cfg.Replay.FeeRate + cfg.Replay.Slippage) * cfg.Replay.CostBufferMultiple
	target := 0.0
	action := ActionFlat
	if risk > 75 {
		action = ActionRiskOff
	} else if edge <= costBuffer {
		action = ActionHold
	} else if buy >= 67 {
		target = math.Min(0.50, cfg.Replay.MaxPosition)
		action = ActionLongMedium
	} else if buy >= 55 {
		target = math.Min(0.25, cfg.Replay.MaxPosition)
		action = ActionLongSmall
	} else if sell >= 65 {
		action = ActionReduce
	} else {
		action = ActionHold
	}
	return ScorePoint{
		Symbol:              point.Symbol,
		Timeframe:           point.Timeframe,
		BarTime:             point.OpenTime,
		AsOfBarTime:         point.OpenTime,
		ExecutionBarTime:    executionBarTime,
		ExecutionLagBars:    1,
		ModelType:           ModelType,
		IsDeepModel:         false,
		DataPolicy:          DataPolicy,
		FeatureSchemaHash:   bundle.FeatureSchema.Hash,
		ConfigHash:          ConfigHash(bundle.Config),
		ShortBuyScore:       buy,
		ShortSellScore:      sell,
		ShortHoldScore:      hold,
		ShortRiskScore:      risk,
		ShortExpectedEdge:   edge,
		ShortTargetPosition: target,
		ShortAction:         action,
		ModelConfidence:     bundle.Metrics.Confidence,
	}
}

func LatestScore(scores []ScorePoint) *ScorePoint {
	if len(scores) == 0 {
		return nil
	}
	score := scores[len(scores)-1]
	return &score
}

func ConfigHash(cfg Config) string {
	cfg = cfg.Normalize()
	raw, _ := json.Marshal(cfg)
	sum := sha256.Sum256(raw)
	return hex.EncodeToString(sum[:])
}

func (c Config) Normalize() Config {
	if c.StrategyID == "" {
		c.StrategyID = StrategyID
	}
	if c.Symbol == "" {
		c.Symbol = "BTCUSDT"
	}
	if c.Timeframe == "" {
		c.Timeframe = "4h"
	}
	if c.PrimaryTimeframe == "" {
		c.PrimaryTimeframe = "4h"
	}
	if c.SecondaryTimeframe == "" {
		c.SecondaryTimeframe = "1h"
	}
	if c.InputLength <= 0 {
		if c.Timeframe == "1h" {
			c.InputLength = 512
		} else {
			c.InputLength = 256
		}
	}
	if len(c.Horizons) == 0 {
		c.Horizons = []int{6, 12, 24, 48}
	}
	if c.ATRWindow <= 0 {
		if c.Timeframe == "1h" {
			c.ATRWindow = 24
		} else {
			c.ATRWindow = 14
		}
	}
	if c.TakeProfitATR <= 0 {
		if c.Timeframe == "1h" {
			c.TakeProfitATR = 1.2
		} else {
			c.TakeProfitATR = 1.5
		}
	}
	if c.StopLossATR <= 0 {
		if c.Timeframe == "1h" {
			c.StopLossATR = 0.8
		} else {
			c.StopLossATR = 1.0
		}
	}
	if c.MaxHoldBars <= 0 {
		c.MaxHoldBars = 24
	}
	if c.PurgeBars <= 0 {
		if c.Timeframe == "1h" {
			c.PurgeBars = 72
		} else {
			c.PurgeBars = 48
		}
	}
	if c.EmbargoBars <= 0 {
		if c.Timeframe == "1h" {
			c.EmbargoBars = 24
		} else {
			c.EmbargoBars = 12
		}
	}
	if c.SameBarTPSLPolicy == "" {
		c.SameBarTPSLPolicy = "conservative_stop_first"
	}
	if c.TrainRatio <= 0 || c.TrainRatio >= 1 {
		c.TrainRatio = 0.8
	}
	c.Replay = c.Replay.Normalize(c.Timeframe)
	c.WalkForward = c.WalkForward.Normalize(c.Timeframe, c.PurgeBars, c.EmbargoBars)
	c.Enable1HExecution = false
	c.Enable1HShadow = true
	c.ResearchOnly = true
	c.ShadowOnly = true
	c.ProductionEnabled = false
	c.PromoteAllowed = false
	c.ModelType = ModelType
	c.IsDeepModel = false
	c.DataPolicy = DataPolicy
	return c
}

func DefaultConfig(timeframe string) Config {
	return Config{Timeframe: timeframe}.Normalize()
}

func (r ReplayConfig) Normalize(timeframe string) ReplayConfig {
	if r.MinTradeDelta <= 0 {
		r.MinTradeDelta = 0.10
	}
	if r.CooldownBars4H <= 0 {
		r.CooldownBars4H = 3
	}
	if r.CooldownBars1H <= 0 {
		r.CooldownBars1H = 6
	}
	if r.MaxPosition <= 0 {
		r.MaxPosition = 0.50
	}
	if r.ResearchMaxPosition <= 0 {
		r.ResearchMaxPosition = 0.75
	}
	if r.FeeRate <= 0 {
		r.FeeRate = 0.001
	}
	if r.Slippage <= 0 {
		r.Slippage = 0.0005
	}
	if r.CostBufferMultiple <= 0 {
		r.CostBufferMultiple = 1.5
	}
	r.AllowShort = false
	return r
}

func (w WFOConfig) Normalize(timeframe string, purgeBars, embargoBars int) WFOConfig {
	if w.TrainMonths <= 0 {
		if timeframe == "1h" {
			w.TrainMonths = 9
		} else {
			w.TrainMonths = 18
		}
	}
	if w.TestMonths <= 0 {
		if timeframe == "1h" {
			w.TestMonths = 1
		} else {
			w.TestMonths = 3
		}
	}
	if w.StepMonths <= 0 {
		if timeframe == "1h" {
			w.StepMonths = 1
		} else {
			w.StepMonths = 3
		}
	}
	if w.PurgeBars <= 0 {
		w.PurgeBars = purgeBars
	}
	if w.EmbargoBars <= 0 {
		w.EmbargoBars = embargoBars
	}
	return w
}

func (t TrainerConfig) Normalize() TrainerConfig {
	if t.TrainRatio <= 0 || t.TrainRatio >= 1 {
		t.TrainRatio = 0.8
	}
	if t.L2 < 0 {
		t.L2 = 0.002
	}
	return t
}

func trainingTarget(label Label) float64 {
	return label.ExpectedEdgeAfterCost + 0.025*float64(label.LabelLongWin-label.LabelLongLoss) - 0.0005*label.LabelShortRisk
}

func validationMAE(rows []DatasetRow, scaler Scaler, weights []float64, bias float64) float64 {
	if len(rows) == 0 {
		return 0
	}
	var sum float64
	for _, row := range rows {
		pred := bias
		scaled := scaler.Transform(row.Features)
		for i, v := range scaled {
			if i < len(weights) {
				pred += weights[i] * v
			}
		}
		sum += math.Abs(pred - trainingTarget(row.Label))
	}
	return sum / float64(len(rows))
}

func featureByName(values []float64, nameIndex map[string]int, name string) float64 {
	idx, ok := nameIndex[name]
	if !ok || idx < 0 || idx >= len(values) {
		return 0
	}
	return values[idx]
}
