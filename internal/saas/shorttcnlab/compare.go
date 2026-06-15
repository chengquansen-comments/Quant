package shorttcnlab

import (
	"errors"
	"os"
	"path/filepath"
	"time"
)

const CompareReportName = "short_interval_compare_report.json"

type intervalArtifacts struct {
	replay    ReplayReport
	baselines BaselineReport
	controls  ControlsReport
	cost      CostStressReport
	wfo       WFOReport
	verdict   ResearchVerdict
	manifest  ArtifactManifest
}

func CompareReportPath(rootDir string) string {
	return filepath.Join(rootDir, CompareReportName)
}

func WriteIntervalCompareReport(rootDir, symbol string, intervals []string) (IntervalCompareReport, error) {
	if err := os.MkdirAll(rootDir, 0755); err != nil {
		return IntervalCompareReport{}, err
	}
	report, err := BuildIntervalCompareReport(rootDir, symbol, intervals)
	if err != nil {
		return IntervalCompareReport{}, err
	}
	if err := writeJSON(CompareReportPath(rootDir), report); err != nil {
		return IntervalCompareReport{}, err
	}
	return report, nil
}

func BuildIntervalCompareReport(rootDir, symbol string, intervals []string) (IntervalCompareReport, error) {
	if len(intervals) == 0 {
		intervals = []string{"1h", "4h"}
	}
	report := IntervalCompareReport{
		Module:            "shorttcn_model_lab",
		Symbol:            symbol,
		Intervals:         append([]string(nil), intervals...),
		GeneratedAt:       time.Now().UTC().Format(time.RFC3339),
		Verdict:           "research",
		ProductionEnabled: false,
		PromoteAllowed:    false,
		ShadowOnly:        true,
		IsDeepModel:       false,
		Metrics:           make(map[string]IntervalMetrics, len(intervals)),
		ArtifactManifests: make(map[string]ArtifactManifest, len(intervals)),
		PromotionBlockers: BasePromotionBlockers(),
	}
	for _, interval := range intervals {
		artifacts, missing, err := readIntervalArtifacts(filepath.Join(rootDir, interval))
		if err != nil {
			return IntervalCompareReport{}, err
		}
		if len(missing) > 0 {
			report.MissingArtifacts = append(report.MissingArtifacts, missing...)
			report.PromotionBlockers = appendUnique(report.PromotionBlockers, "missing_"+interval+"_artifacts")
			report.Metrics[interval] = IntervalMetrics{Available: false}
			continue
		}
		report.Metrics[interval] = intervalMetrics(artifacts)
		if artifacts.manifest.Module != "" {
			report.ArtifactManifests[interval] = artifacts.manifest
		}
		for _, blocker := range artifacts.verdict.PromotionBlockers {
			report.PromotionBlockers = appendUnique(report.PromotionBlockers, blocker)
		}
	}
	if len(report.ArtifactManifests) == 0 {
		report.ArtifactManifests = nil
	}
	report.ComparisonSummary = buildComparisonSummary(report)
	return report, nil
}

func readIntervalArtifacts(outDir string) (intervalArtifacts, []string, error) {
	paths := ArtifactPaths(outDir)
	missing := make([]string, 0)
	var artifacts intervalArtifacts
	for _, spec := range []struct {
		key   string
		value any
	}{
		{key: "replay", value: &artifacts.replay},
		{key: "baselines", value: &artifacts.baselines},
		{key: "controls", value: &artifacts.controls},
		{key: "cost_stress", value: &artifacts.cost},
		{key: "wfo", value: &artifacts.wfo},
		{key: "verdict", value: &artifacts.verdict},
		{key: "manifest", value: &artifacts.manifest},
	} {
		err := ReadJSON(paths[spec.key], spec.value)
		if err == nil {
			continue
		}
		if errors.Is(err, os.ErrNotExist) {
			missing = append(missing, filepath.ToSlash(paths[spec.key]))
			continue
		}
		return intervalArtifacts{}, nil, err
	}
	return artifacts, missing, nil
}

func intervalMetrics(artifacts intervalArtifacts) IntervalMetrics {
	buyHold := artifacts.baselines.Runs["buy_and_hold"]
	x2 := artifacts.cost.Runs["fee_slippage_x2"]
	x3 := artifacts.cost.Runs["fee_slippage_x3"]
	return IntervalMetrics{
		ReplayROI:                artifacts.replay.ReplaySummary.ROI,
		MaxDrawdown:              artifacts.replay.ReplaySummary.MaxDD,
		MAR:                      artifacts.replay.ReplaySummary.MAR,
		Trades:                   artifacts.replay.ReplaySummary.Trades,
		WFOFolds:                 len(artifacts.wfo.Folds),
		WFOMeanROIDeltaVsFlat:    artifacts.wfo.MeanROIDelta,
		WFOPositiveROIDeltaFolds: artifacts.wfo.PositiveROIDeltaFolds,
		BuyAndHoldROI:            buyHold.ROI,
		BestSimpleRuleROI:        BestSimpleRuleROI(artifacts.baselines),
		RandomROI:                artifacts.controls.RandomOverlay.Metrics.ROI,
		ShuffledMeanROI:          artifacts.controls.ShuffledShortScores.MeanROI,
		CostX2ROI:                x2.Metrics.ROI,
		CostX3ROI:                x3.Metrics.ROI,
		Verdict:                  safeResearchVerdict(artifacts.verdict.Verdict),
		ProductionEnabled:        false,
		PromoteAllowed:           false,
		ShadowOnly:               true,
		IsDeepModel:              false,
		PromotionBlockerCount:    len(artifacts.verdict.PromotionBlockers),
		Available:                true,
	}
}

func safeResearchVerdict(verdict string) string {
	if verdict == "reject" {
		return "reject"
	}
	return "research"
}

func buildComparisonSummary(report IntervalCompareReport) ComparisonSummary {
	oneH, oneOK := report.Metrics["1h"]
	fourH, fourOK := report.Metrics["4h"]
	if !oneOK || !fourOK || !oneH.Available || !fourH.Available {
		return ComparisonSummary{
			BetterReplayMAR:          "unknown",
			BetterCostResilience:     "unknown",
			BetterWFOStability:       "unknown",
			RecommendedResearchFocus: "generate the missing shadow artifacts before interpreting interval differences",
		}
	}
	betterReplay := betterInterval(oneH.MAR, fourH.MAR)
	betterCost := betterInterval(oneH.CostX3ROI, fourH.CostX3ROI)
	betterWFO := betterInterval(wfoStabilityScore(oneH), wfoStabilityScore(fourH))
	focus := "keep both intervals in shadow research and investigate metric divergence before interpreting operational relevance"
	if betterReplay == betterCost && betterCost == betterWFO && betterReplay != "tie" && betterReplay != "unknown" {
		focus = "prioritize " + betterReplay + " shadow diagnostics while keeping the other interval as a control"
	}
	return ComparisonSummary{
		BetterReplayMAR:          betterReplay,
		BetterCostResilience:     betterCost,
		BetterWFOStability:       betterWFO,
		RecommendedResearchFocus: focus,
	}
}

func betterInterval(oneH, fourH float64) string {
	const epsilon = 1e-9
	if oneH > fourH+epsilon {
		return "1h"
	}
	if fourH > oneH+epsilon {
		return "4h"
	}
	return "tie"
}

func wfoStabilityScore(metrics IntervalMetrics) float64 {
	if metrics.WFOFolds <= 0 {
		return metrics.WFOMeanROIDeltaVsFlat
	}
	positiveRatio := safeDiv(float64(metrics.WFOPositiveROIDeltaFolds), float64(metrics.WFOFolds))
	return metrics.WFOMeanROIDeltaVsFlat + 0.05*positiveRatio
}
