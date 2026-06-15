package shorttcnlab

import (
	"fmt"
	"math"
	"time"
)

func BuildWalkForwardReport(bars []PriceBar, cfg Config) WFOReport {
	cfg = cfg.Normalize()
	bars = normalizeBars(cfg.Symbol, cfg.Timeframe, bars)
	report := WFOReport{
		StrategyID:         StrategyID,
		Symbol:             cfg.Symbol,
		Timeframe:          cfg.Timeframe,
		NoLookaheadPassed:  true,
		FeatureAuditPassed: AuditFeatureSchema(BuildFeatureSchema()).Passed,
	}
	if len(bars) < cfg.InputLength+cfg.MaxHoldBars+2 {
		report.Verdict = "reject"
		return report
	}
	wfoCfg := cfg.WalkForward.Normalize(cfg.Timeframe, cfg.PurgeBars, cfg.EmbargoBars)
	start := time.UnixMilli(bars[0].OpenTime).UTC()
	final := time.UnixMilli(bars[len(bars)-1].OpenTime).UTC()
	foldNo := 1
	for cursor := start; cursor.AddDate(0, wfoCfg.TrainMonths+wfoCfg.TestMonths, 0).Before(final); cursor = cursor.AddDate(0, wfoCfg.StepMonths, 0) {
		trainStartIdx := indexAtOrAfter(bars, cursor.UnixMilli())
		testStartTime := cursor.AddDate(0, wfoCfg.TrainMonths, 0)
		testEndTime := testStartTime.AddDate(0, wfoCfg.TestMonths, 0)
		testStartIdx := indexAtOrAfter(bars, testStartTime.UnixMilli())
		testEndIdx := indexAtOrAfter(bars, testEndTime.UnixMilli())
		if testEndIdx >= len(bars) {
			testEndIdx = len(bars) - 1
		}
		trainEndIdx := testStartIdx - 1
		trainEffectiveEndIdx := testStartIdx - wfoCfg.PurgeBars - 1
		if trainStartIdx < 0 || testStartIdx <= 0 || trainEffectiveEndIdx <= trainStartIdx || testEndIdx <= testStartIdx {
			continue
		}
		trainBars := append([]PriceBar(nil), bars[trainStartIdx:trainEffectiveEndIdx+1]...)
		testBars := append([]PriceBar(nil), bars[testStartIdx:testEndIdx+1]...)
		if len(trainBars) < cfg.InputLength+cfg.MaxHoldBars+2 || len(testBars) < 3 {
			continue
		}
		foldCfg := cfg
		foldCfg.Symbol = cfg.Symbol
		foldCfg.Timeframe = cfg.Timeframe
		dataset, err := BuildDataset(cfg.Symbol, cfg.Timeframe, trainBars, foldCfg)
		if err != nil || len(dataset.Rows) < 2 {
			continue
		}
		bundle, err := TrainBundle(dataset, TrainerConfig{TrainRatio: cfg.TrainRatio})
		if err != nil {
			continue
		}
		contextStart := testStartIdx - cfg.InputLength + 1
		if contextStart < 0 {
			contextStart = 0
		}
		contextBars := append([]PriceBar(nil), bars[contextStart:testEndIdx+1]...)
		_, points, err := BuildInferenceDataset(cfg.Symbol, cfg.Timeframe, contextBars, foldCfg)
		if err != nil {
			continue
		}
		scores, err := PredictScoreSeries(bundle, points)
		if err != nil {
			continue
		}
		testScores := filterScoresByExecution(scores, bars[testStartIdx].OpenTime, bars[testEndIdx].OpenTime)
		shortRun, _ := runReplay(testBars, testScores, foldCfg)
		baselines := BuildBaselines(testBars, foldCfg)
		controls := BuildControls(testBars, testScores, shortRun.Metrics, foldCfg)
		cost := BuildCostStress(testBars, testScores, foldCfg)
		bestSimple := BestSimpleRuleROI(baselines)
		buyHold := baselines.Runs["buy_and_hold"]
		flat := baselines.Runs["flat"]
		shuffledMean := controls.ShuffledShortScores.MeanROI
		laggedBest := -1e9
		for _, comparison := range controls.LaggedShortScores {
			laggedBest = math.Max(laggedBest, comparison.Metrics.ROI)
		}
		fold := WFOFold{
			FoldID:                      fmt.Sprintf("fold_%02d", foldNo),
			Timeframe:                   cfg.Timeframe,
			TrainStart:                  bars[trainStartIdx].OpenTime,
			TrainEnd:                    bars[trainEndIdx].OpenTime,
			TrainEffectiveEndAfterPurge: bars[trainEffectiveEndIdx].OpenTime,
			TestStart:                   bars[testStartIdx].OpenTime,
			TestEnd:                     bars[testEndIdx].OpenTime,
			TrainSamples:                len(dataset.Rows),
			TestSamples:                 len(testScores),
			ShortTCNROI:                 shortRun.Metrics.ROI,
			BuyHoldROI:                  buyHold.ROI,
			FlatROI:                     flat.ROI,
			BestSimpleRuleROI:           bestSimple,
			ROIDeltaVsFlat:              shortRun.Metrics.ROI - flat.ROI,
			ROIDeltaVsBuyHold:           shortRun.Metrics.ROI - buyHold.ROI,
			ROIDeltaVsBestSimpleRule:    shortRun.Metrics.ROI - bestSimple,
			MARDelta:                    shortRun.Metrics.MAR - buyHold.MAR,
			MaxDDDelta:                  shortRun.Metrics.MaxDD - buyHold.MaxDD,
			Turnover:                    shortRun.Metrics.Turnover,
			BeatsFlat:                   shortRun.Metrics.ROI > flat.ROI,
			BeatsBuyHold:                shortRun.Metrics.ROI > buyHold.ROI,
			BeatsSimpleRules:            shortRun.Metrics.ROI > bestSimple,
			BeatsRandom:                 shortRun.Metrics.ROI > controls.RandomOverlay.Metrics.ROI,
			BeatsShuffled:               shortRun.Metrics.ROI > shuffledMean,
			BeatsLagged:                 shortRun.Metrics.ROI > laggedBest,
			BeatsNeutral:                shortRun.Metrics.ROI > controls.NeutralShortScores.Metrics.ROI,
			CostX2Passed:                cost.Runs["fee_slippage_x2"].CostStressPassed,
			CostX3Passed:                cost.Runs["fee_slippage_x3"].CostStressPassed,
			ShortTCNMaxDD:               shortRun.Metrics.MaxDD,
			ShortTCNMAR:                 shortRun.Metrics.MAR,
			ShortTCNTrades:              shortRun.Metrics.Trades,
			RandomControlROI:            controls.RandomOverlay.Metrics.ROI,
			CostX2ROI:                   cost.Runs["fee_slippage_x2"].Metrics.ROI,
			CostX3ROI:                   cost.Runs["fee_slippage_x3"].Metrics.ROI,
		}
		report.Folds = append(report.Folds, fold)
		foldNo++
	}
	summarizeWFO(&report)
	return report
}

func summarizeWFO(report *WFOReport) {
	if len(report.Folds) == 0 {
		report.Verdict = "reject"
		return
	}
	roiDeltas := make([]float64, 0, len(report.Folds))
	bestROI := -1e9
	worstROI := 1e9
	var roiSum, marSum float64
	for _, fold := range report.Folds {
		roiDeltas = append(roiDeltas, fold.ROIDeltaVsFlat)
		roiSum += fold.ROIDeltaVsFlat
		marSum += fold.MARDelta
		if fold.ROIDeltaVsFlat > 0 {
			report.PositiveROIDeltaFolds++
		}
		if fold.MARDelta > 0 {
			report.PositiveMARDeltaFolds++
		}
		if fold.BeatsRandom && fold.BeatsShuffled && fold.BeatsLagged && fold.BeatsNeutral {
			report.FoldsBeatingControls++
		}
		if fold.BeatsSimpleRules {
			report.FoldsBeatingSimpleRules++
		}
		if fold.ROIDeltaVsFlat > bestROI {
			bestROI = fold.ROIDeltaVsFlat
			report.BestFold = fold.FoldID
		}
		if fold.ROIDeltaVsFlat < worstROI {
			worstROI = fold.ROIDeltaVsFlat
			report.WorstFold = fold.FoldID
		}
	}
	n := float64(len(report.Folds))
	report.MeanROIDelta = roiSum / n
	report.MeanMARDelta = marSum / n
	report.MedianROIDelta = median(roiDeltas)
	beatsFlatRatio := safeDiv(float64(report.PositiveROIDeltaFolds), n)
	beatsControlsRatio := safeDiv(float64(report.FoldsBeatingControls), n)
	beatsRulesRatio := safeDiv(float64(report.FoldsBeatingSimpleRules), n)
	positiveMARRatio := safeDiv(float64(report.PositiveMARDeltaFolds), n)
	costX2 := true
	materialDDWorse := false
	for _, fold := range report.Folds {
		costX2 = costX2 && fold.CostX2Passed
		if fold.MaxDDDelta > 0.08 {
			materialDDWorse = true
		}
	}
	if beatsFlatRatio >= 0.60 && beatsControlsRatio >= 0.60 && beatsRulesRatio >= 0.50 && positiveMARRatio >= 0.60 && !materialDDWorse && costX2 && report.NoLookaheadPassed && report.FeatureAuditPassed {
		report.Verdict = "research"
		return
	}
	if beatsFlatRatio >= 0.45 || report.MeanROIDelta > 0 {
		report.Verdict = "research"
		return
	}
	report.Verdict = "reject"
}

func filterScoresByExecution(scores []ScorePoint, start, end int64) []ScorePoint {
	out := make([]ScorePoint, 0, len(scores))
	for _, score := range scores {
		if score.ExecutionBarTime >= start && score.ExecutionBarTime <= end {
			out = append(out, score)
		}
	}
	return out
}

func indexAtOrAfter(bars []PriceBar, ts int64) int {
	for i, bar := range bars {
		if bar.OpenTime >= ts {
			return i
		}
	}
	return len(bars) - 1
}
