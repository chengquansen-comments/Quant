package shorttcnlab

import (
	"fmt"
	"math/rand"
	"sort"
)

func BuildControls(bars []PriceBar, scores []ScorePoint, modelMetrics MetricView, cfg Config) ControlsReport {
	cfg = cfg.Normalize()
	randomRun := replayTargets(bars, cfg, func(i int, current float64) float64 {
		r := rand.New(rand.NewSource(int64(42 + i)))
		switch r.Intn(3) {
		case 0:
			return 0
		case 1:
			return 0.25
		default:
			return cfg.Replay.MaxPosition
		}
	})
	lagged := make(map[string]ControlComparison)
	for _, lag := range []int{6, 12, 24} {
		laggedScores := lagScores(scores, lag)
		run, _ := runReplay(bars, laggedScores, cfg)
		lagged[fmt.Sprintf("lag_%d", lag)] = ControlComparison{Name: fmt.Sprintf("lag_%d", lag), Metrics: run.Metrics}
	}
	neutralScores := neutralizeScores(scores)
	neutralRun, _ := runReplay(bars, neutralScores, cfg)
	return ControlsReport{
		StrategyID:          StrategyID,
		Symbol:              cfg.Symbol,
		Timeframe:           cfg.Timeframe,
		RandomOverlay:       ControlComparison{Name: "random_overlay", Metrics: randomRun.Metrics},
		ShuffledShortScores: shuffledDistribution(bars, scores, modelMetrics.ROI, cfg, 50),
		LaggedShortScores:   lagged,
		NeutralShortScores:  ControlComparison{Name: "neutral_short_scores", Metrics: neutralRun.Metrics},
	}
}

func shuffledDistribution(bars []PriceBar, scores []ScorePoint, modelROI float64, cfg Config, seeds int) ShuffledDistribution {
	rois := make([]float64, 0, seeds)
	for seed := 0; seed < seeds; seed++ {
		shuffled := shuffleScores(scores, seed+1000)
		run, _ := runReplay(bars, shuffled, cfg)
		rois = append(rois, run.Metrics.ROI)
	}
	sorted := append([]float64(nil), rois...)
	sort.Float64s(sorted)
	var sum float64
	var below int
	for _, roi := range rois {
		sum += roi
		if roi <= modelROI {
			below++
		}
	}
	p95 := 0.0
	if len(sorted) > 0 {
		idx := int(0.95 * float64(len(sorted)-1))
		p95 = sorted[idx]
	}
	return ShuffledDistribution{
		Seeds:           seeds,
		ROIs:            rois,
		MeanROI:         safeDiv(sum, float64(len(rois))),
		MedianROI:       median(rois),
		P95ROI:          p95,
		ModelPercentile: safeDiv(float64(below), float64(len(rois))),
	}
}

func shuffleScores(scores []ScorePoint, seed int) []ScorePoint {
	out := append([]ScorePoint(nil), scores...)
	values := append([]ScorePoint(nil), scores...)
	r := rand.New(rand.NewSource(int64(seed)))
	r.Shuffle(len(values), func(i, j int) {
		values[i], values[j] = values[j], values[i]
	})
	for i := range out {
		value := values[i]
		out[i].ShortBuyScore = value.ShortBuyScore
		out[i].ShortSellScore = value.ShortSellScore
		out[i].ShortHoldScore = value.ShortHoldScore
		out[i].ShortRiskScore = value.ShortRiskScore
		out[i].ShortExpectedEdge = value.ShortExpectedEdge
		out[i].ShortTargetPosition = value.ShortTargetPosition
		out[i].ShortAction = value.ShortAction
		out[i].ModelConfidence = value.ModelConfidence
	}
	return out
}

func lagScores(scores []ScorePoint, lag int) []ScorePoint {
	out := append([]ScorePoint(nil), scores...)
	for i := range out {
		if i < lag {
			out[i].ShortBuyScore = 50
			out[i].ShortSellScore = 50
			out[i].ShortHoldScore = 100
			out[i].ShortRiskScore = 50
			out[i].ShortExpectedEdge = 0
			out[i].ShortTargetPosition = 0
			out[i].ShortAction = ActionHold
			continue
		}
		source := scores[i-lag]
		out[i].ShortBuyScore = source.ShortBuyScore
		out[i].ShortSellScore = source.ShortSellScore
		out[i].ShortHoldScore = source.ShortHoldScore
		out[i].ShortRiskScore = source.ShortRiskScore
		out[i].ShortExpectedEdge = source.ShortExpectedEdge
		out[i].ShortTargetPosition = source.ShortTargetPosition
		out[i].ShortAction = source.ShortAction
		out[i].ModelConfidence = source.ModelConfidence
	}
	return out
}

func neutralizeScores(scores []ScorePoint) []ScorePoint {
	out := append([]ScorePoint(nil), scores...)
	for i := range out {
		out[i].ShortBuyScore = 50
		out[i].ShortSellScore = 50
		out[i].ShortHoldScore = 100
		out[i].ShortRiskScore = 50
		out[i].ShortExpectedEdge = 0
		out[i].ShortTargetPosition = 0
		out[i].ShortAction = ActionHold
		out[i].ModelConfidence = 1
	}
	return out
}
