package pricecyclemllab

import (
	"context"
	"errors"
	"math"
	"math/rand"
	"sort"
	"strings"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/pricecycleml"
)

const (
	defaultReplayLotStep                   = 0.000001
	defaultReplayLotMin                    = 0.000001
	scheduleMatchMethodModelRebalance      = "model_rebalance_event_schedule"
	scheduleMatchMethodExposureRescaled    = "exposure_rescaled_raw_controls"
	scheduleMatchMethodUnavailableFallback = "raw_controls_no_schedule"
)

func PredictScoreSeries(bundle ModelBundle, points []FeaturePoint) (ScoreSeries, error) {
	if len(points) == 0 {
		return ScoreSeries{}, errors.New("no feature points available for score series")
	}
	out := ScoreSeries{
		SchemaVersion: 1,
		StrategyID:    StrategyID,
		Symbol:        bundle.Symbol,
		Interval:      bundle.Interval,
		CreatedAt:     time.Now().UTC().Format(time.RFC3339),
		Metadata:      bundle.Metadata,
		ReplayMode:    ReplayModeSingleSplit,
		ExecutionMode: ExecutionModeNextBarOpen,
		DataPolicy:    DataPolicyBTCOHLCCycleOnly,
		Points:        make([]ScorePoint, 0, len(points)),
	}
	for i, point := range points {
		tcn, err := modelScores(bundle.Models[ModelKeyTCN], point.TCNFeatures)
		if err != nil {
			return ScoreSeries{}, err
		}
		patch, err := modelScores(bundle.Models[ModelKeyPatchTST], point.PatchTSTFeatures)
		if err != nil {
			return ScoreSeries{}, err
		}
		decisionForOpenTimeMS := int64(0)
		if i+1 < len(points) {
			decisionForOpenTimeMS = points[i+1].OpenTimeMS
		}
		asOf := AsOfInfo{
			FoldID:                "single_split",
			AsOfTrainStartTimeMS:  bundle.TrainStartMS,
			AsOfTrainEndTimeMS:    bundle.TrainEndMS,
			AsOfOpenTimeMS:        point.OpenTimeMS,
			AsOfCloseTimeMS:       point.CloseTimeMS,
			FeatureEndOpenTimeMS:  point.OpenTimeMS,
			DecisionForOpenTimeMS: decisionForOpenTimeMS,
			ExecutionLagBars:      1,
		}
		rawConfidence := (tcn.Confidence + patch.Confidence) / 2
		predResidual := quant.ClipFloat64(((tcn.BuyScore+patch.BuyScore)-(tcn.SellScore+patch.SellScore))/200*0.15, -0.15, 0.15)
		tcnResidual, tcnResidualOK := modelPositionResidual(bundle.Models[ModelKeyTCN], point.TCNFeatures)
		patchResidual, patchResidualOK := modelPositionResidual(bundle.Models[ModelKeyPatchTST], point.PatchTSTFeatures)
		if tcnResidualOK && patchResidualOK {
			predResidual = quant.ClipFloat64((tcnResidual+patchResidual)/2, -0.15, 0.15)
		} else if tcnResidualOK {
			predResidual = tcnResidual
		} else if patchResidualOK {
			predResidual = patchResidual
		}
		out.Points = append(out.Points, ScorePoint{
			OpenTimeMS:           point.OpenTimeMS,
			Close:                point.Close,
			Metadata:             bundle.Metadata,
			AsOf:                 asOf,
			ModelConfidence:      rawConfidence,
			RawModelConfidence:   rawConfidence,
			CalibratedConfidence: rawConfidence,
			PredPositionResidual: predResidual,
			TCNBuyScore:          tcn.BuyScore,
			TCNSellScore:         tcn.SellScore,
			TCNTrendScore:        tcn.TrendScore,
			TCNRiskScore:         tcn.DrawdownRiskScore,
			PatchBuyScore:        patch.BuyScore,
			PatchSellScore:       patch.SellScore,
			PatchTrendScore:      patch.TrendScore,
			PatchRiskScore:       patch.DrawdownRiskScore,
			TCNScores:            tcn,
			PatchTSTScores:       patch,
			RuntimeStatePatch: map[string]interface{}{
				"tcn_scores":      scoreLayerMap(tcn),
				"patchtst_scores": scoreLayerMap(patch),
			},
		})
	}
	calibrateScorePoints(out.Points)
	return out, nil
}

func calibrateScorePoints(points []ScorePoint) {
	if len(points) == 0 {
		return
	}
	margins := make([]float64, len(points))
	extremes := make([]float64, len(points))
	for i, point := range points {
		avgBuy := (point.TCNBuyScore + point.PatchBuyScore) / 2
		avgSell := (point.TCNSellScore + point.PatchSellScore) / 2
		avgRisk := (point.TCNRiskScore + point.PatchRiskScore) / 2
		margins[i] = math.Abs(avgBuy-avgSell) / 100
		extremes[i] = (math.Abs(avgBuy-50) + math.Abs(avgSell-50) + math.Abs(avgRisk-50)) / 150
	}
	for i := range points {
		marginPct := empiricalPercentile(margins, margins[i])
		extremePct := empiricalPercentile(extremes, extremes[i])
		agreement := 1 - (math.Abs(points[i].TCNBuyScore-points[i].PatchBuyScore)+
			math.Abs(points[i].TCNSellScore-points[i].PatchSellScore)+
			math.Abs(points[i].TCNTrendScore-points[i].PatchTrendScore)+
			math.Abs(points[i].TCNRiskScore-points[i].PatchRiskScore))/400
		agreement = quant.ClipFloat64(agreement, 0, 1)
		raw := points[i].RawModelConfidence
		if raw == 0 {
			raw = points[i].ModelConfidence
		}
		calibrated := quant.ClipFloat64(0.10+0.25*raw+0.30*marginPct+0.25*agreement+0.10*extremePct, 0.05, 0.95)
		points[i].CalibratedConfidence = calibrated
		points[i].PredPositionResidual = quant.ClipFloat64(points[i].PredPositionResidual*calibrated, -0.15, 0.15)
		if points[i].PredPositionResidual > 0 {
			points[i].PredIncreaseProb = quant.ClipFloat64(0.50+points[i].PredPositionResidual/0.15*0.45, 0, 0.95)
			points[i].PredReduceProb = quant.ClipFloat64(1-points[i].PredIncreaseProb, 0.025, 0.50)
		} else {
			points[i].PredReduceProb = quant.ClipFloat64(0.50+math.Abs(points[i].PredPositionResidual)/0.15*0.45, 0, 0.95)
			points[i].PredIncreaseProb = quant.ClipFloat64(1-points[i].PredReduceProb, 0.025, 0.50)
		}
		points[i].PredHoldProb = quant.ClipFloat64(1-math.Abs(points[i].PredPositionResidual)/0.15, 0.05, 0.95)
	}
}

func empiricalPercentile(values []float64, value float64) float64 {
	if len(values) == 0 {
		return 0
	}
	lessOrEqual := 0
	for _, candidate := range values {
		if candidate <= value {
			lessOrEqual++
		}
	}
	return float64(lessOrEqual) / float64(len(values))
}

func BuildReplayReport(ctx context.Context, rows []store.KLine, dataset Dataset, bundle ModelBundle, series ScoreSeries, params pricecycleml.Params) (ReplayReport, error) {
	if len(dataset.Rows) == 0 {
		return ReplayReport{}, errors.New("dataset has no rows for replay")
	}
	bars := barsFromKLines(rows)
	evalStartMS := replayEvalStartMS(dataset, bundle)
	featureAuditPassed := AuditDatasetFeaturePolicy(dataset)
	noLookaheadPassed := validateScoreSeriesNoLookahead(series, evalStartMS)
	ruleOnly, err := backtest.RunPriceCycleMLBacktest(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin)
	if err != nil {
		return ReplayReport{}, err
	}
	modelReplay, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, runtimeScoresByDecisionOpenTime(series, evalStartMS))
	if err != nil {
		return ReplayReport{}, err
	}
	negativeControls, err := buildNegativeControls(ctx, bars, evalStartMS, params, series, ruleOnly, modelReplay)
	if err != nil {
		return ReplayReport{}, err
	}
	walkForward, err := BuildWalkForwardReplay(ctx, rows, params, datasetConfigFromDataset(dataset), trainerConfigFromBundle(bundle))
	if err != nil {
		return ReplayReport{}, err
	}
	negativeControlDiagnosis := buildNegativeControlDiagnosis(negativeControls, walkForward)
	exposureMatchedControls := buildExposureMatchedControls(negativeControls)
	multiSeedShuffledTest, err := buildMultiSeedShuffledTest(ctx, bars, evalStartMS, params, series, modelReplay, 50, 1000)
	if err != nil {
		return ReplayReport{}, err
	}
	exposureMatchThreshold := buildExposureMatchThresholdAudit(exposureMatchedControls)
	modelWeightAblation, err := buildModelWeightAblation(ctx, bars, evalStartMS, params, series, replayMetricView(ruleOnly))
	if err != nil {
		return ReplayReport{}, err
	}
	residualOverrideExperiment, err := buildResidualOverrideExperiment(ctx, bars, evalStartMS, params, series, ruleOnly, modelReplay, walkForward)
	if err != nil {
		return ReplayReport{}, err
	}
	confidenceBinAnalysis := buildConfidenceBinAnalysis(bars, evalStartMS, series, ruleOnly, modelReplay)
	ruleAlphaMatrix, err := buildRuleAlphaMatrix(ctx, rows, evalStartMS, params)
	if err != nil {
		return ReplayReport{}, err
	}
	actionPolicyMatrix, err := buildActionPolicyMatrix(ctx, bars, evalStartMS, params, series, ruleOnly, walkForward)
	if err != nil {
		return ReplayReport{}, err
	}
	var labelPurgeAudit *LabelPurgeAudit
	if walkForward != nil {
		labelPurgeAudit = walkForward.LabelPurgeAudit
	}
	report := ReplayReport{
		SchemaVersion:              1,
		StrategyID:                 StrategyID,
		Symbol:                     bundle.Symbol,
		Interval:                   bundle.Interval,
		CreatedAt:                  time.Now().UTC().Format(time.RFC3339),
		GeneratedAt:                time.Now().UTC().Format(time.RFC3339),
		ReplayMode:                 ReplayModeSingleSplit,
		ModelMetadata:              bundle.Metadata,
		ExecutionMode:              ExecutionModeNextBarOpen,
		FeeRate:                    params.SpawnPoint.Risk.TakerFeeRate,
		Slippage:                   0,
		DataPolicy:                 DataPolicyBTCOHLCCycleOnly,
		NormalizationPolicy:        "chronological_train_standardizer_only",
		EvalStartMS:                evalStartMS,
		ScorePointCount:            len(series.Points),
		RuleOnly:                   replayMetricView(ruleOnly),
		ModelReplay:                replayMetricView(modelReplay),
		ROIDelta:                   modelReplay.ROI - ruleOnly.ROI,
		AlphaROIDelta:              modelReplay.AlphaROI - ruleOnly.AlphaROI,
		DrawdownDelta:              modelReplay.MaxDrawdown - ruleOnly.MaxDrawdown,
		DecisionDelta:              modelReplay.DecisionCount - ruleOnly.DecisionCount,
		Attribution:                buildReplayAttribution(bars, evalStartMS, ruleOnly, modelReplay),
		NegativeControls:           negativeControls,
		NegativeControlDiagnosis:   negativeControlDiagnosis,
		MultiSeedShuffledTest:      multiSeedShuffledTest,
		ExposureMatchedControls:    exposureMatchedControls,
		ExposureMatchThreshold:     exposureMatchThreshold,
		WalkForward:                walkForward,
		LabelPurgeAudit:            labelPurgeAudit,
		ModelWeightAblation:        modelWeightAblation,
		ResidualOverrideExperiment: residualOverrideExperiment,
		ConfidenceBinAnalysis:      confidenceBinAnalysis,
		RuleAlphaMatrix:            ruleAlphaMatrix,
		ActionPolicyMatrix:         actionPolicyMatrix,
		NoLookaheadPassed:          noLookaheadPassed && walkForwardNoLookaheadPassed(walkForward),
		FeatureAuditPassed:         featureAuditPassed,
	}
	report.PromoteReview = EvaluateModelReplayPromoteReview(report, DefaultPromoteGateConfig())
	return report, nil
}

func replayEvalStartMS(dataset Dataset, bundle ModelBundle) int64 {
	trainRows := 0
	if model, ok := bundle.Models[ModelKeyTCN]; ok {
		trainRows = model.TrainRows
	}
	if trainRows <= 0 || trainRows >= len(dataset.Rows) {
		return dataset.Rows[0].OpenTimeMS
	}
	return dataset.Rows[trainRows].OpenTimeMS
}

func runtimeScoresByDecisionOpenTime(series ScoreSeries, evalStartMS int64) map[int64]map[string]any {
	out := make(map[int64]map[string]any, len(series.Points))
	for _, point := range series.Points {
		if len(point.RuntimeStatePatch) == 0 {
			continue
		}
		decisionOpenTime := point.AsOf.DecisionForOpenTimeMS
		if decisionOpenTime == 0 {
			decisionOpenTime = point.OpenTimeMS
		}
		if decisionOpenTime < evalStartMS {
			continue
		}
		if point.AsOf.AsOfOpenTimeMS > 0 && decisionOpenTime <= point.AsOf.AsOfOpenTimeMS {
			continue
		}
		if point.AsOf.AsOfTrainEndTimeMS > 0 && point.AsOf.AsOfOpenTimeMS > 0 && point.AsOf.AsOfOpenTimeMS < point.AsOf.AsOfTrainEndTimeMS {
			continue
		}
		out[decisionOpenTime] = point.RuntimeStatePatch
	}
	return out
}

func replayMetricView(metrics backtest.Metrics) ReplayMetricView {
	return ReplayMetricView{
		FinalEquity:    metrics.FinalEquity,
		ROI:            metrics.ROI,
		AlphaROI:       metrics.AlphaROI,
		MaxDrawdown:    metrics.MaxDrawdown,
		DecisionCount:  metrics.DecisionCount,
		MAR:            mar(metrics.ROI, metrics.MaxDrawdown),
		Sharpe:         dailySharpe(metrics.EquityCurve),
		Turnover:       metrics.Turnover,
		TimeInMarket:   timeInMarket(metrics.PositionCurve),
		Trades:         metrics.TradeCount,
		AvgPosition:    mean(metrics.PositionCurve),
		RebalanceCount: len(metrics.RebalanceEvents),
	}
}

func datasetConfigFromDataset(dataset Dataset) DatasetConfig {
	return DatasetConfig{
		WarmupBars: dataset.WarmupBars,
		Horizons:   dataset.LabelHorizons,
		LabelMode:  dataset.LabelMode,
	}
}

func trainerConfigFromBundle(bundle ModelBundle) TrainerConfig {
	if model, ok := bundle.Models[ModelKeyTCN]; ok {
		return model.Trainer
	}
	return DefaultTrainerConfig()
}

func barsFromKLines(rows []store.KLine) []quant.Bar {
	bars := make([]quant.Bar, 0, len(rows))
	for _, row := range rows {
		bars = append(bars, quant.Bar{
			OpenTime: row.OpenTime,
			Open:     row.Open,
			High:     row.High,
			Low:      row.Low,
			Close:    row.Close,
		})
	}
	return bars
}

func validateScoreSeriesNoLookahead(series ScoreSeries, evalStartMS int64) bool {
	for _, point := range series.Points {
		if point.AsOf.DecisionForOpenTimeMS == 0 || point.AsOf.DecisionForOpenTimeMS < evalStartMS {
			continue
		}
		if point.AsOf.ExecutionLagBars < 1 {
			return false
		}
		if point.AsOf.AsOfOpenTimeMS <= 0 || point.AsOf.DecisionForOpenTimeMS <= point.AsOf.AsOfOpenTimeMS {
			return false
		}
		if point.AsOf.FeatureEndOpenTimeMS > point.AsOf.AsOfOpenTimeMS {
			return false
		}
		if point.AsOf.AsOfTrainEndTimeMS > 0 && point.AsOf.AsOfOpenTimeMS < point.AsOf.AsOfTrainEndTimeMS {
			return false
		}
	}
	return true
}

func AuditDatasetFeaturePolicy(dataset Dataset) bool {
	banned := []string{"volume", "funding", "open_interest", "interest", "macro", "etf", "news", "sentiment", "onchain", "chain", "hashrate", "flow"}
	for _, name := range append(append([]string{}, dataset.TCNFeatureNames...), dataset.PatchTSTFeatureNames...) {
		lower := strings.ToLower(name)
		for _, token := range banned {
			if strings.Contains(lower, token) {
				return false
			}
		}
	}
	return true
}

func buildNegativeControls(ctx context.Context, bars []quant.Bar, evalStartMS int64, params pricecycleml.Params, series ScoreSeries, ruleOnly, modelReplay backtest.Metrics) (*NegativeControlReport, error) {
	const seed int64 = 20260614
	const lagBars = 30
	shuffledScores := shuffledRuntimeScoresByDecisionOpenTime(series, evalStartMS, seed)
	laggedScores := laggedRuntimeScoresByDecisionOpenTime(series, evalStartMS, lagBars)
	neutralScores := neutralRuntimeScoresByDecisionOpenTime(series, evalStartMS)
	shuffled, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, shuffledScores)
	if err != nil {
		return nil, err
	}
	lagged, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, laggedScores)
	if err != nil {
		return nil, err
	}
	neutral, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, neutralScores)
	if err != nil {
		return nil, err
	}
	schedule := rebalanceScheduleFromMetrics(modelReplay)
	scheduleMatchedShuffled, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, scheduleMatchedRuntimeScoresByDecisionOpenTime(shuffledScores, schedule))
	if err != nil {
		return nil, err
	}
	scheduleMatchedLagged, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, scheduleMatchedRuntimeScoresByDecisionOpenTime(laggedScores, schedule))
	if err != nil {
		return nil, err
	}
	scheduleMatchedNeutral, err := backtest.RunPriceCycleMLBacktestWithRuntimeScores(ctx, bars, evalStartMS, params, defaultReplayLotStep, defaultReplayLotMin, scheduleMatchedRuntimeScoresByDecisionOpenTime(neutralScores, schedule))
	if err != nil {
		return nil, err
	}
	maxControlROI := math.Max(shuffled.ROI, math.Max(lagged.ROI, neutral.ROI))
	maxControlMAR := math.Max(mar(shuffled.ROI, shuffled.MaxDrawdown), math.Max(mar(lagged.ROI, lagged.MaxDrawdown), mar(neutral.ROI, neutral.MaxDrawdown)))
	maxScheduleControlROI := math.Max(scheduleMatchedShuffled.ROI, math.Max(scheduleMatchedLagged.ROI, scheduleMatchedNeutral.ROI))
	maxScheduleControlMAR := math.Max(
		mar(scheduleMatchedShuffled.ROI, scheduleMatchedShuffled.MaxDrawdown),
		math.Max(mar(scheduleMatchedLagged.ROI, scheduleMatchedLagged.MaxDrawdown), mar(scheduleMatchedNeutral.ROI, scheduleMatchedNeutral.MaxDrawdown)),
	)
	scheduleMatchedShuffledView := replayMetricView(scheduleMatchedShuffled)
	scheduleMatchedLaggedView := replayMetricView(scheduleMatchedLagged)
	scheduleMatchedNeutralView := replayMetricView(scheduleMatchedNeutral)
	return &NegativeControlReport{
		RuleOnly:                      replayMetricView(ruleOnly),
		ModelReplay:                   replayMetricView(modelReplay),
		ShuffledScoreReplay:           replayMetricView(shuffled),
		LaggedScoreReplay:             replayMetricView(lagged),
		NeutralScoreReplay:            replayMetricView(neutral),
		ScheduleMatchedShuffledReplay: &scheduleMatchedShuffledView,
		ScheduleMatchedLaggedReplay:   &scheduleMatchedLaggedView,
		ScheduleMatchedNeutralReplay:  &scheduleMatchedNeutralView,
		ScheduleMatchMethod:           scheduleMatchMethodModelRebalance,
		Seed:                          seed,
		LagBars:                       lagBars,
		Passed: modelReplay.ROI > maxControlROI &&
			mar(modelReplay.ROI, modelReplay.MaxDrawdown) > maxControlMAR &&
			modelReplay.ROI > maxScheduleControlROI &&
			mar(modelReplay.ROI, modelReplay.MaxDrawdown) > maxScheduleControlMAR,
	}, nil
}

func eligibleScorePoints(series ScoreSeries, evalStartMS int64) []ScorePoint {
	out := make([]ScorePoint, 0, len(series.Points))
	for _, point := range series.Points {
		if point.AsOf.DecisionForOpenTimeMS < evalStartMS || point.AsOf.DecisionForOpenTimeMS == 0 {
			continue
		}
		if point.AsOf.AsOfOpenTimeMS > 0 && point.AsOf.DecisionForOpenTimeMS <= point.AsOf.AsOfOpenTimeMS {
			continue
		}
		if point.AsOf.AsOfTrainEndTimeMS > 0 && point.AsOf.AsOfOpenTimeMS < point.AsOf.AsOfTrainEndTimeMS {
			continue
		}
		out = append(out, point)
	}
	return out
}

func shuffledRuntimeScoresByDecisionOpenTime(series ScoreSeries, evalStartMS int64, seed int64) map[int64]map[string]any {
	points := eligibleScorePoints(series, evalStartMS)
	if len(points) == 0 {
		return nil
	}
	order := rand.New(rand.NewSource(seed)).Perm(len(points))
	out := make(map[int64]map[string]any, len(points))
	for i, target := range points {
		source := points[order[i]]
		if source.AsOf.AsOfOpenTimeMS > target.AsOf.AsOfOpenTimeMS {
			out[target.AsOf.DecisionForOpenTimeMS] = neutralRuntimePatch()
			continue
		}
		out[target.AsOf.DecisionForOpenTimeMS] = source.RuntimeStatePatch
	}
	return out
}

func laggedRuntimeScoresByDecisionOpenTime(series ScoreSeries, evalStartMS int64, lagBars int) map[int64]map[string]any {
	points := eligibleScorePoints(series, evalStartMS)
	out := make(map[int64]map[string]any, len(points))
	for i, target := range points {
		if i-lagBars < 0 {
			out[target.AsOf.DecisionForOpenTimeMS] = neutralRuntimePatch()
			continue
		}
		out[target.AsOf.DecisionForOpenTimeMS] = points[i-lagBars].RuntimeStatePatch
	}
	return out
}

func neutralRuntimeScoresByDecisionOpenTime(series ScoreSeries, evalStartMS int64) map[int64]map[string]any {
	points := eligibleScorePoints(series, evalStartMS)
	out := make(map[int64]map[string]any, len(points))
	for _, point := range points {
		out[point.AsOf.DecisionForOpenTimeMS] = neutralRuntimePatch()
	}
	return out
}

func scheduleMatchedRuntimeScoresByDecisionOpenTime(source map[int64]map[string]any, schedule map[int64]bool) map[int64]map[string]any {
	if len(schedule) == 0 {
		return map[int64]map[string]any{}
	}
	out := make(map[int64]map[string]any, len(schedule))
	for openTime := range schedule {
		if patch, ok := source[openTime]; ok && len(patch) > 0 {
			out[openTime] = patch
			continue
		}
		out[openTime] = neutralRuntimePatch()
	}
	return out
}

func rebalanceScheduleFromMetrics(metrics backtest.Metrics) map[int64]bool {
	out := make(map[int64]bool, len(metrics.RebalanceEvents))
	for _, event := range metrics.RebalanceEvents {
		if event.TimestampMS > 0 {
			out[event.TimestampMS] = true
		}
	}
	return out
}

func neutralRuntimePatch() map[string]any {
	layer := ScoreLayer{BuyScore: 50, SellScore: 50, TrendScore: 50, DrawdownRiskScore: 50, Confidence: 0, Available: true}
	return map[string]any{
		"tcn_scores":      scoreLayerMap(layer),
		"patchtst_scores": scoreLayerMap(layer),
	}
}

func buildReplayAttribution(bars []quant.Bar, evalStartMS int64, ruleOnly, modelReplay backtest.Metrics) *ReplayAttribution {
	limit := minInt(len(ruleOnly.PositionCurve), len(modelReplay.PositionCurve), len(ruleOnly.EquityCurve), len(modelReplay.EquityCurve))
	if limit == 0 {
		return &ReplayAttribution{}
	}
	startIdx := firstQuantBarIndexAtOrAfter(bars, evalStartMS)
	if startIdx < 0 {
		startIdx = 0
	}
	positionPoints := make([]PositionDeltaPoint, 0, limit)
	pnlPoints := make([]PnLDeltaPoint, 0, limit)
	attr := &ReplayAttribution{
		RuleAvgPosition:   mean(ruleOnly.PositionCurve[:limit]),
		ModelAvgPosition:  mean(modelReplay.PositionCurve[:limit]),
		TurnoverRule:      ruleOnly.Turnover,
		TurnoverModel:     modelReplay.Turnover,
		TradesRule:        ruleOnly.TradeCount,
		TradesModel:       modelReplay.TradeCount,
		TimeInMarketRule:  timeInMarket(ruleOnly.PositionCurve[:limit]),
		TimeInMarketModel: timeInMarket(modelReplay.PositionCurve[:limit]),
	}
	attr.AvgPositionDelta = attr.ModelAvgPosition - attr.RuleAvgPosition
	attr.TurnoverDelta = attr.TurnoverModel - attr.TurnoverRule
	attr.TradesDelta = attr.TradesModel - attr.TradesRule
	attr.TimeInMarketDelta = attr.TimeInMarketModel - attr.TimeInMarketRule
	for i := 0; i < limit; i++ {
		positionDelta := modelReplay.PositionCurve[i] - ruleOnly.PositionCurve[i]
		pnlDelta := modelReplay.EquityCurve[i] - ruleOnly.EquityCurve[i]
		if math.Abs(positionDelta) > math.Abs(attr.MaxPositionDelta) {
			attr.MaxPositionDelta = positionDelta
		}
		if positionDelta > 1e-6 {
			attr.DaysModelIncreasedExposure++
			attr.PnLDeltaFromIncreasedExposureDays += pnlDelta
		}
		if positionDelta < -1e-6 {
			attr.DaysModelReducedExposure++
			attr.PnLDeltaFromReducedExposureDays += pnlDelta
		}
		barIdx := startIdx + i
		closePrice := 0.0
		date := ""
		if barIdx >= 0 && barIdx < len(bars) {
			closePrice = bars[barIdx].Close
			date = time.UnixMilli(bars[barIdx].OpenTime).UTC().Format("2006-01-02")
		}
		positionPoints = append(positionPoints, PositionDeltaPoint{
			Date:          date,
			RulePosition:  ruleOnly.PositionCurve[i],
			ModelPosition: modelReplay.PositionCurve[i],
			PositionDelta: positionDelta,
			Close:         closePrice,
		})
		pnlPoints = append(pnlPoints, PnLDeltaPoint{
			Date:        date,
			RuleEquity:  ruleOnly.EquityCurve[i],
			ModelEquity: modelReplay.EquityCurve[i],
			PnLDelta:    pnlDelta,
			Close:       closePrice,
		})
	}
	sort.Slice(positionPoints, func(i, j int) bool {
		return math.Abs(positionPoints[i].PositionDelta) > math.Abs(positionPoints[j].PositionDelta)
	})
	sort.Slice(pnlPoints, func(i, j int) bool {
		return math.Abs(pnlPoints[i].PnLDelta) > math.Abs(pnlPoints[j].PnLDelta)
	})
	attr.Top10PositionDeltaDates = positionPoints[:minInt(len(positionPoints), 10)]
	attr.Top10PnLDeltaDates = pnlPoints[:minInt(len(pnlPoints), 10)]
	return attr
}

func mar(roi, maxDrawdown float64) float64 {
	if maxDrawdown <= 1e-9 {
		return roi
	}
	return roi / maxDrawdown
}

func dailySharpe(equity []float64) float64 {
	if len(equity) < 3 {
		return 0
	}
	returns := make([]float64, 0, len(equity)-1)
	for i := 1; i < len(equity); i++ {
		if equity[i-1] <= 0 {
			continue
		}
		returns = append(returns, equity[i]/equity[i-1]-1)
	}
	if len(returns) < 2 {
		return 0
	}
	avg := mean(returns)
	variance := 0.0
	for _, value := range returns {
		diff := value - avg
		variance += diff * diff
	}
	stddev := math.Sqrt(variance / float64(len(returns)-1))
	if stddev <= 0 {
		return 0
	}
	return avg / stddev * math.Sqrt(365)
}

func timeInMarket(position []float64) float64 {
	if len(position) == 0 {
		return 0
	}
	days := 0
	for _, value := range position {
		if value > 1e-6 {
			days++
		}
	}
	return float64(days) / float64(len(position))
}

func firstQuantBarIndexAtOrAfter(bars []quant.Bar, targetMS int64) int {
	for i, bar := range bars {
		if bar.OpenTime >= targetMS {
			return i
		}
	}
	return -1
}

func minInt(values ...int) int {
	if len(values) == 0 {
		return 0
	}
	out := values[0]
	for _, value := range values[1:] {
		if value < out {
			out = value
		}
	}
	return out
}
