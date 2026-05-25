package hkipo

import (
	"fmt"
	"math"
	"sort"
	"strings"
	"time"
)

const (
	ATailAdvantageModelVersion = "HKIPO_A_TAIL_ADVANTAGE_V0_1"

	aTailAdvantageMinBucketSamples = 10
	aTailAdvantageTargetSamples    = 40.0
	aTailAdvantageMinThresholdRows = 10
	aTailAdvantageMinPrecision     = 0.50
	aTailDecisionProbabilityPad    = 0.08
	aTailDecisionMaxProbabilityMin = 0.245
	aTailDecisionProbabilityFloor  = 0.20
	aTailDecisionProbabilityCap    = 0.245
	aTailDecisionLotsRatioGate     = 0.80
	aTailNearZoneLotsRatio         = 0.80
	aTailAdvantageLotsRatio        = 1.00
)

type ATailAdvantageEvaluationOptions struct {
	Mode string
}

type ATailAdvantageObservation struct {
	StockCode                  string    `json:"stock_code"`
	StockName                  string    `json:"stock_name,omitempty"`
	ListingDate                time.Time `json:"listing_date,omitempty"`
	PublicSubscriptionMultiple float64   `json:"public_subscription_multiple,omitempty"`
	MarginSubscriptionMultiple float64   `json:"margin_subscription_multiple,omitempty"`
	PublicFinalPct             float64   `json:"public_final_pct,omitempty"`
	ATailLots                  int       `json:"a_tail_lots"`
	ATailAmountHKD             float64   `json:"a_tail_amount_hkd"`
	ATailAllocationRate        float64   `json:"a_tail_allocation_rate"`
	ATailAllocatedLots         float64   `json:"a_tail_allocated_lots"`
	BHeadLots                  int       `json:"b_head_lots"`
	BHeadAmountHKD             float64   `json:"b_head_amount_hkd"`
	BHeadAllocationRate        float64   `json:"b_head_allocation_rate"`
	BHeadAllocatedLots         float64   `json:"b_head_allocated_lots"`
	BSecondLots                int       `json:"b_second_lots,omitempty"`
	BSecondAmountHKD           float64   `json:"b_second_amount_hkd,omitempty"`
	BSecondAllocationRate      float64   `json:"b_second_allocation_rate,omitempty"`
	BSecondAllocatedLots       float64   `json:"b_second_allocated_lots,omitempty"`
	ATailBeatsBHead            bool      `json:"a_tail_beats_b_head"`
	ATailBeatsBSecond          bool      `json:"a_tail_beats_b_second,omitempty"`
	HasBSecond                 bool      `json:"has_b_second"`
	ATailToBHeadRateRatio      float64   `json:"a_tail_to_b_head_rate_ratio,omitempty"`
	ATailToBSecondRateRatio    float64   `json:"a_tail_to_b_second_rate_ratio,omitempty"`
	ATailToBHeadLotsRatio      float64   `json:"a_tail_to_b_head_lots_ratio,omitempty"`
	ATailToBSecondLotsRatio    float64   `json:"a_tail_to_b_second_lots_ratio,omitempty"`
	ATailToBHeadAmountRatio    float64   `json:"a_tail_to_b_head_amount_ratio,omitempty"`
	DemandBucket               string    `json:"demand_bucket,omitempty"`
	AmountGapBucket            string    `json:"amount_gap_bucket,omitempty"`
	BHeadAmountBucket          string    `json:"b_head_amount_bucket,omitempty"`
	PublicFinalPctBucket       string    `json:"public_final_pct_bucket,omitempty"`
	BHeadBucketKey             string    `json:"b_head_bucket_key,omitempty"`
	BSecondBucketKey           string    `json:"b_second_bucket_key,omitempty"`
}

type ATailAdvantagePrediction struct {
	StockCode              string  `json:"stock_code,omitempty"`
	Target                 string  `json:"target"`
	Probability            float64 `json:"probability"`
	PredictedAdvantage     bool    `json:"predicted_advantage"`
	SampleCount            int     `json:"sample_count"`
	GlobalSampleCount      int     `json:"global_sample_count"`
	GlobalProbability      float64 `json:"global_probability"`
	EmpiricalProbability   float64 `json:"empirical_probability"`
	ShrinkageWeight        float64 `json:"shrinkage_weight"`
	DecisionThreshold      float64 `json:"decision_threshold,omitempty"`
	DecisionMaxProbability float64 `json:"decision_max_probability,omitempty"`
	DecisionLotsRatioGate  float64 `json:"decision_lots_ratio_gate,omitempty"`
	ThresholdSampleCount   int     `json:"threshold_sample_count,omitempty"`
	ThresholdF1            float64 `json:"threshold_f1,omitempty"`
	ThresholdPrecision     float64 `json:"threshold_precision,omitempty"`
	ThresholdRecall        float64 `json:"threshold_recall,omitempty"`
	ThresholdSource        string  `json:"threshold_source,omitempty"`
	PredictedLotsRatio     float64 `json:"predicted_lots_ratio,omitempty"`
	PredictedZone          string  `json:"predicted_zone,omitempty"`
	BucketKey              string  `json:"bucket_key,omitempty"`
	FallbackLevel          string  `json:"fallback_level,omitempty"`
	Reason                 string  `json:"reason,omitempty"`
	DemandBucketP25        float64 `json:"demand_bucket_p25,omitempty"`
	DemandBucketP60        float64 `json:"demand_bucket_p60,omitempty"`
	DemandBucketP85        float64 `json:"demand_bucket_p85,omitempty"`
	LeakageGuardSampleMode string  `json:"leakage_guard_sample_mode,omitempty"`
}

type ATailAdvantageMetrics struct {
	Count                       int     `json:"count"`
	PositiveCount               int     `json:"positive_count"`
	PredictedCount              int     `json:"predicted_count"`
	TruePositiveCount           int     `json:"true_positive_count"`
	TrueNegativeCount           int     `json:"true_negative_count"`
	FalsePositiveCount          int     `json:"false_positive_count"`
	FalseNegativeCount          int     `json:"false_negative_count"`
	Accuracy                    float64 `json:"accuracy"`
	Precision                   float64 `json:"precision"`
	Recall                      float64 `json:"recall"`
	F1                          float64 `json:"f1"`
	BrierScore                  float64 `json:"brier_score"`
	MeanProbability             float64 `json:"mean_probability"`
	MeanDecisionThreshold       float64 `json:"mean_decision_threshold,omitempty"`
	MeanDecisionMaxProbability  float64 `json:"mean_decision_max_probability,omitempty"`
	MeanDecisionLotsRatioGate   float64 `json:"mean_decision_lots_ratio_gate,omitempty"`
	PositiveRate                float64 `json:"positive_rate"`
	RatioMAE                    float64 `json:"ratio_mae,omitempty"`
	LogRatioMAE                 float64 `json:"log_ratio_mae,omitempty"`
	MeanActualLotsRatio         float64 `json:"mean_actual_lots_ratio,omitempty"`
	MeanPredictedLotsRatio      float64 `json:"mean_predicted_lots_ratio,omitempty"`
	NearZoneActualCount         int     `json:"near_zone_actual_count,omitempty"`
	NearZonePredictedCount      int     `json:"near_zone_predicted_count,omitempty"`
	NearZonePrecision           float64 `json:"near_zone_precision,omitempty"`
	NearZoneRecall              float64 `json:"near_zone_recall,omitempty"`
	NearZoneF1                  float64 `json:"near_zone_f1,omitempty"`
	NearZoneThresholdLotsRatio  float64 `json:"near_zone_threshold_lots_ratio,omitempty"`
	AdvantageThresholdLotsRatio float64 `json:"advantage_threshold_lots_ratio,omitempty"`
}

type ATailAdvantageExample struct {
	StockCode              string  `json:"stock_code"`
	StockName              string  `json:"stock_name,omitempty"`
	ListingDate            string  `json:"listing_date,omitempty"`
	Target                 string  `json:"target"`
	ActualAdvantage        bool    `json:"actual_advantage"`
	PredictedAdvantage     bool    `json:"predicted_advantage"`
	ActualZone             string  `json:"actual_zone,omitempty"`
	PredictedZone          string  `json:"predicted_zone,omitempty"`
	Probability            float64 `json:"probability"`
	DecisionThreshold      float64 `json:"decision_threshold,omitempty"`
	DecisionMaxProbability float64 `json:"decision_max_probability,omitempty"`
	DecisionLotsRatioGate  float64 `json:"decision_lots_ratio_gate,omitempty"`
	ATailAllocatedLots     float64 `json:"a_tail_allocated_lots"`
	CompareAllocatedLots   float64 `json:"compare_allocated_lots"`
	AllocatedLotsRatio     float64 `json:"allocated_lots_ratio,omitempty"`
	ATailRate              float64 `json:"a_tail_rate,omitempty"`
	CompareRate            float64 `json:"compare_rate,omitempty"`
	BucketKey              string  `json:"bucket_key,omitempty"`
	FallbackLevel          string  `json:"fallback_level,omitempty"`
}

type ATailAdvantageReport struct {
	ModelVersion          string                  `json:"model_version"`
	Mode                  string                  `json:"mode"`
	TotalRows             int                     `json:"total_rows"`
	ObservationCount      int                     `json:"observation_count"`
	SkippedStockCount     int                     `json:"skipped_stock_count"`
	WalkForwardEnabled    bool                    `json:"walk_forward_enabled"`
	LeakageGuardEnabled   bool                    `json:"leakage_guard_enabled"`
	GroupedByStockCode    bool                    `json:"grouped_by_stock_code"`
	StartDate             string                  `json:"start_date,omitempty"`
	EndDate               string                  `json:"end_date,omitempty"`
	BHeadMetrics          ATailAdvantageMetrics   `json:"b_head_metrics"`
	BSecondMetrics        ATailAdvantageMetrics   `json:"b_second_metrics,omitempty"`
	BHeadFallbackCounts   map[string]int          `json:"b_head_fallback_counts,omitempty"`
	BSecondFallbackCounts map[string]int          `json:"b_second_fallback_counts,omitempty"`
	BucketCounts          map[string]int          `json:"bucket_counts,omitempty"`
	RecentExamples        []ATailAdvantageExample `json:"recent_examples,omitempty"`
	Recommendations       []string                `json:"recommendations,omitempty"`
}

type aTailAdvantageScoredExample struct {
	example ATailAdvantageExample
	date    time.Time
}

func EvaluateATailAdvantage(results []AllocationLadderResult, options ATailAdvantageEvaluationOptions) ATailAdvantageReport {
	mode := strings.TrimSpace(options.Mode)
	if mode == "" {
		mode = "ordinary"
	}
	observations := BuildATailAdvantageObservations(results)
	sort.SliceStable(observations, func(i, j int) bool {
		if !observations[i].ListingDate.Equal(observations[j].ListingDate) {
			return observations[i].ListingDate.Before(observations[j].ListingDate)
		}
		return observations[i].StockCode < observations[j].StockCode
	})
	report := ATailAdvantageReport{
		ModelVersion:          ATailAdvantageModelVersion,
		Mode:                  mode,
		TotalRows:             len(results),
		ObservationCount:      len(observations),
		SkippedStockCount:     countATailAdvantageSkippedStocks(results, observations),
		WalkForwardEnabled:    mode == "walk_forward",
		LeakageGuardEnabled:   true,
		GroupedByStockCode:    true,
		BHeadFallbackCounts:   map[string]int{},
		BSecondFallbackCounts: map[string]int{},
		BucketCounts:          map[string]int{},
	}
	if len(observations) > 0 {
		report.StartDate = observations[0].ListingDate.Format("2006-01-02")
		report.EndDate = observations[len(observations)-1].ListingDate.Format("2006-01-02")
	}

	bHeadAcc := &aTailAdvantageMetricsAccumulator{}
	bSecondAcc := &aTailAdvantageMetricsAccumulator{}
	recent := []aTailAdvantageScoredExample{}
	for _, observation := range observations {
		history := observations
		if mode == "walk_forward" {
			history = aTailAdvantageHistoryBefore(observations, observation)
		} else {
			history = aTailAdvantageHistoryExcludingStock(observations, observation.StockCode)
		}
		thresholds := computeATailAdvantageDemandThresholds(history)
		observation = observation.withBuckets(thresholds)
		report.BucketCounts[observation.BHeadBucketKey]++

		prediction := PredictATailAdvantage(observation, history, "b_head")
		report.BHeadFallbackCounts[prediction.FallbackLevel]++
		bHeadAcc.add(prediction.Probability, prediction.DecisionThreshold, prediction.DecisionMaxProbability, prediction.DecisionLotsRatioGate, prediction.PredictedAdvantage, prediction.PredictedLotsRatio, observation.ATailToBHeadLotsRatio)
		recent = append(recent, aTailAdvantageScoredExample{
			date: observation.ListingDate,
			example: ATailAdvantageExample{
				StockCode:              observation.StockCode,
				StockName:              observation.StockName,
				ListingDate:            observation.ListingDate.Format("2006-01-02"),
				Target:                 "b_head",
				ActualAdvantage:        observation.ATailBeatsBHead,
				PredictedAdvantage:     prediction.PredictedAdvantage,
				ActualZone:             aTailLotsRatioZone(observation.ATailToBHeadLotsRatio),
				PredictedZone:          prediction.PredictedZone,
				Probability:            prediction.Probability,
				DecisionThreshold:      prediction.DecisionThreshold,
				DecisionMaxProbability: prediction.DecisionMaxProbability,
				DecisionLotsRatioGate:  prediction.DecisionLotsRatioGate,
				ATailAllocatedLots:     observation.ATailAllocatedLots,
				CompareAllocatedLots:   observation.BHeadAllocatedLots,
				AllocatedLotsRatio:     observation.ATailToBHeadLotsRatio,
				ATailRate:              observation.ATailAllocationRate,
				CompareRate:            observation.BHeadAllocationRate,
				BucketKey:              prediction.BucketKey,
				FallbackLevel:          prediction.FallbackLevel,
			},
		})
		if observation.HasBSecond {
			secondPrediction := PredictATailAdvantage(observation, history, "b_second")
			report.BSecondFallbackCounts[secondPrediction.FallbackLevel]++
			bSecondAcc.add(secondPrediction.Probability, secondPrediction.DecisionThreshold, secondPrediction.DecisionMaxProbability, secondPrediction.DecisionLotsRatioGate, secondPrediction.PredictedAdvantage, secondPrediction.PredictedLotsRatio, observation.ATailToBSecondLotsRatio)
		}
	}
	report.BHeadMetrics = bHeadAcc.metrics()
	report.BSecondMetrics = bSecondAcc.metrics()
	report.RecentExamples = recentATailAdvantageExamples(recent, 12)
	report.Recommendations = aTailAdvantageRecommendations(report)
	return report
}

func RenderATailAdvantageMarkdown(report ATailAdvantageReport) string {
	var b strings.Builder
	b.WriteString("# HKIPO A-tail Advantage Model\n\n")
	b.WriteString("## Overview\n\n")
	b.WriteString(fmt.Sprintf("- model_version: %s\n", report.ModelVersion))
	b.WriteString(fmt.Sprintf("- mode: %s\n", report.Mode))
	b.WriteString(fmt.Sprintf("- total_rows: %d\n", report.TotalRows))
	b.WriteString(fmt.Sprintf("- observation_count: %d\n", report.ObservationCount))
	b.WriteString(fmt.Sprintf("- skipped_stock_count: %d\n", report.SkippedStockCount))
	b.WriteString(fmt.Sprintf("- walk_forward_enabled: %t\n", report.WalkForwardEnabled))
	b.WriteString(fmt.Sprintf("- leakage_guard_enabled: %t\n", report.LeakageGuardEnabled))
	b.WriteString(fmt.Sprintf("- grouped_by_stock_code: %t\n", report.GroupedByStockCode))
	b.WriteString(fmt.Sprintf("- start_date: %s\n", report.StartDate))
	b.WriteString(fmt.Sprintf("- end_date: %s\n", report.EndDate))
	b.WriteString("\n## Model Definition\n\n")
	b.WriteString("- target_b_head: 预测甲尾真实/期望获配手数是否高于乙头。\n")
	b.WriteString("- target_b_second: 预测甲尾真实/期望获配手数是否高于乙二；没有乙二披露时跳过。\n")
	b.WriteString("- allocated_lots: 优先使用官方 actual_allocated_lots；缺失时用 actual_allocation_rate * application_lots 补算。\n")
	b.WriteString("- primary_signal: predicted_lots_ratio = 甲尾预测获配手数 / 乙头或乙二预测获配手数。\n")
	b.WriteString("- ratio_zone: <0.50=乙头/乙二明显优；0.50~0.80=乙头/乙二略优；0.80~1.00=接近倒挂；>=1.00=甲尾优势。\n")
	b.WriteString("- near_zone: predicted_lots_ratio >= 0.80 表示接近倒挂区；advantage: predicted_lots_ratio >= 1.00。\n")
	b.WriteString("- binary decision: PredictedAdvantage 使用历史样本内 precision>=50% 约束下 F1 最优 probability window，并要求 predicted_lots_ratio 通过高精度 gate。\n")
	b.WriteString("- features: rolling public-subscription demand bucket, A-tail/B-head amount gap, B-head amount bucket, public_final_pct bucket.\n")
	b.WriteString("- method: bucket empirical probability with shrinkage to global prior; insufficient buckets fallback to coarser buckets/global.\n")
	b.WriteString("- leakage guard: walk-forward mode only uses earlier listing_date samples and excludes the same stock_code.\n")
	b.WriteString("\n## Metrics\n\n")
	b.WriteString("### A-tail vs B-head\n\n")
	writeATailMetricsTable(&b, report.BHeadMetrics)
	if report.BSecondMetrics.Count > 0 {
		b.WriteString("\n### A-tail vs B-second\n\n")
		writeATailMetricsTable(&b, report.BSecondMetrics)
	}
	if len(report.BHeadFallbackCounts) > 0 {
		b.WriteString("\n## Fallback Distribution\n\n")
		b.WriteString("| target | level | count |\n")
		b.WriteString("|---|---:|---:|\n")
		for _, key := range sortedATailMapKeys(report.BHeadFallbackCounts) {
			b.WriteString(fmt.Sprintf("| b_head | %s | %d |\n", key, report.BHeadFallbackCounts[key]))
		}
		for _, key := range sortedATailMapKeys(report.BSecondFallbackCounts) {
			b.WriteString(fmt.Sprintf("| b_second | %s | %d |\n", key, report.BSecondFallbackCounts[key]))
		}
	}
	if len(report.RecentExamples) > 0 {
		b.WriteString("\n## Recent Examples\n\n")
		b.WriteString("| stock | listing_date | target | actual | predicted | actual_zone | predicted_zone | probability | min_p | max_p | ratio_gate | a_tail_lots | compare_lots | lots_ratio | a_tail_rate | compare_rate | fallback |\n")
		b.WriteString("|---|---:|---|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|\n")
		for _, example := range report.RecentExamples {
			b.WriteString(fmt.Sprintf("| %s | %s | %s | %t | %t | %s | %s | %.2f%% | %.2f%% | %.2f%% | %.2f | %.4f | %.4f | %.2f | %.6f | %.6f | %s |\n",
				example.StockCode,
				example.ListingDate,
				example.Target,
				example.ActualAdvantage,
				example.PredictedAdvantage,
				example.ActualZone,
				example.PredictedZone,
				example.Probability*100,
				example.DecisionThreshold*100,
				example.DecisionMaxProbability*100,
				example.DecisionLotsRatioGate,
				example.ATailAllocatedLots,
				example.CompareAllocatedLots,
				example.AllocatedLotsRatio,
				example.ATailRate,
				example.CompareRate,
				example.FallbackLevel,
			))
		}
	}
	if len(report.Recommendations) > 0 {
		b.WriteString("\n## Recommendations\n\n")
		for _, recommendation := range report.Recommendations {
			b.WriteString(fmt.Sprintf("- %s\n", recommendation))
		}
	}
	return b.String()
}

func writeATailMetricsTable(b *strings.Builder, metrics ATailAdvantageMetrics) {
	b.WriteString("| metric | value |\n")
	b.WriteString("|---|---:|\n")
	b.WriteString(fmt.Sprintf("| count | %d |\n", metrics.Count))
	b.WriteString(fmt.Sprintf("| positive_count | %d |\n", metrics.PositiveCount))
	b.WriteString(fmt.Sprintf("| positive_rate | %.2f%% |\n", metrics.PositiveRate*100))
	b.WriteString(fmt.Sprintf("| predicted_count | %d |\n", metrics.PredictedCount))
	b.WriteString(fmt.Sprintf("| accuracy | %.2f%% |\n", metrics.Accuracy*100))
	b.WriteString(fmt.Sprintf("| precision | %.2f%% |\n", metrics.Precision*100))
	b.WriteString(fmt.Sprintf("| recall | %.2f%% |\n", metrics.Recall*100))
	b.WriteString(fmt.Sprintf("| f1 | %.4f |\n", metrics.F1))
	b.WriteString(fmt.Sprintf("| brier_score | %.6f |\n", metrics.BrierScore))
	b.WriteString(fmt.Sprintf("| mean_probability | %.2f%% |\n", metrics.MeanProbability*100))
	b.WriteString(fmt.Sprintf("| mean_decision_threshold | %.2f%% |\n", metrics.MeanDecisionThreshold*100))
	b.WriteString(fmt.Sprintf("| mean_decision_max_probability | %.2f%% |\n", metrics.MeanDecisionMaxProbability*100))
	b.WriteString(fmt.Sprintf("| mean_decision_lots_ratio_gate | %.2f |\n", metrics.MeanDecisionLotsRatioGate))
	b.WriteString(fmt.Sprintf("| ratio_mae | %.4f |\n", metrics.RatioMAE))
	b.WriteString(fmt.Sprintf("| log_ratio_mae | %.4f |\n", metrics.LogRatioMAE))
	b.WriteString(fmt.Sprintf("| mean_actual_lots_ratio | %.4f |\n", metrics.MeanActualLotsRatio))
	b.WriteString(fmt.Sprintf("| mean_predicted_lots_ratio | %.4f |\n", metrics.MeanPredictedLotsRatio))
	b.WriteString(fmt.Sprintf("| near_zone_threshold | %.2f |\n", metrics.NearZoneThresholdLotsRatio))
	b.WriteString(fmt.Sprintf("| near_zone_actual_count | %d |\n", metrics.NearZoneActualCount))
	b.WriteString(fmt.Sprintf("| near_zone_predicted_count | %d |\n", metrics.NearZonePredictedCount))
	b.WriteString(fmt.Sprintf("| near_zone_precision | %.2f%% |\n", metrics.NearZonePrecision*100))
	b.WriteString(fmt.Sprintf("| near_zone_recall | %.2f%% |\n", metrics.NearZoneRecall*100))
	b.WriteString(fmt.Sprintf("| near_zone_f1 | %.4f |\n", metrics.NearZoneF1))
}

func BuildATailAdvantageObservations(results []AllocationLadderResult) []ATailAdvantageObservation {
	byStock := map[string][]AllocationLadderResult{}
	for _, result := range results {
		code := normalizeATailStockCode(result.StockCode)
		if code == "" || result.ApplicationAmountHKD <= 0 || result.ApplicationLots <= 0 || result.ActualAllocationRate <= 0 {
			continue
		}
		byStock[code] = append(byStock[code], result)
	}
	observations := make([]ATailAdvantageObservation, 0, len(byStock))
	for code, rows := range byStock {
		sort.SliceStable(rows, func(i, j int) bool {
			if rows[i].ApplicationAmountHKD == rows[j].ApplicationAmountHKD {
				return rows[i].ApplicationLots < rows[j].ApplicationLots
			}
			return rows[i].ApplicationAmountHKD < rows[j].ApplicationAmountHKD
		})
		aRows := make([]AllocationLadderResult, 0)
		bRows := make([]AllocationLadderResult, 0)
		for _, row := range rows {
			if isATailAdvantageGroupA(row) {
				aRows = append(aRows, row)
				continue
			}
			if isATailAdvantageGroupB(row) {
				bRows = append(bRows, row)
			}
		}
		if len(aRows) == 0 || len(bRows) == 0 {
			continue
		}
		aTail := aRows[len(aRows)-1]
		bHead := bRows[0]
		aTailAllocatedLots := actualAllocatedLotsForATailAdvantage(aTail)
		bHeadAllocatedLots := actualAllocatedLotsForATailAdvantage(bHead)
		observation := ATailAdvantageObservation{
			StockCode:                  code,
			StockName:                  firstNonEmptyATailString(aTail.StockName, bHead.StockName),
			ListingDate:                firstNonZeroATailDate(aTail.ListingDate, bHead.ListingDate),
			PublicSubscriptionMultiple: firstPositiveATailFloat(aTail.PublicSubscriptionMultiple, bHead.PublicSubscriptionMultiple),
			MarginSubscriptionMultiple: firstPositiveATailFloat(aTail.MarginSubscriptionMultiple, bHead.MarginSubscriptionMultiple),
			PublicFinalPct:             firstPositiveATailFloat(aTail.PublicFinalPct, bHead.PublicFinalPct),
			ATailLots:                  aTail.ApplicationLots,
			ATailAmountHKD:             aTail.ApplicationAmountHKD,
			ATailAllocationRate:        aTail.ActualAllocationRate,
			ATailAllocatedLots:         aTailAllocatedLots,
			BHeadLots:                  bHead.ApplicationLots,
			BHeadAmountHKD:             bHead.ApplicationAmountHKD,
			BHeadAllocationRate:        bHead.ActualAllocationRate,
			BHeadAllocatedLots:         bHeadAllocatedLots,
			ATailBeatsBHead:            aTailAllocatedLots > bHeadAllocatedLots,
			ATailToBHeadRateRatio:      safeATailRatio(aTail.ActualAllocationRate, bHead.ActualAllocationRate),
			ATailToBHeadLotsRatio:      safeATailRatio(aTailAllocatedLots, bHeadAllocatedLots),
			ATailToBHeadAmountRatio:    safeATailRatio(aTail.ApplicationAmountHKD, bHead.ApplicationAmountHKD),
		}
		if len(bRows) > 1 {
			bSecond := bRows[1]
			bSecondAllocatedLots := actualAllocatedLotsForATailAdvantage(bSecond)
			observation.HasBSecond = true
			observation.BSecondLots = bSecond.ApplicationLots
			observation.BSecondAmountHKD = bSecond.ApplicationAmountHKD
			observation.BSecondAllocationRate = bSecond.ActualAllocationRate
			observation.BSecondAllocatedLots = bSecondAllocatedLots
			observation.ATailBeatsBSecond = aTailAllocatedLots > bSecondAllocatedLots
			observation.ATailToBSecondRateRatio = safeATailRatio(aTail.ActualAllocationRate, bSecond.ActualAllocationRate)
			observation.ATailToBSecondLotsRatio = safeATailRatio(aTailAllocatedLots, bSecondAllocatedLots)
		}
		observations = append(observations, observation)
	}
	return observations
}

func PredictATailAdvantage(observation ATailAdvantageObservation, history []ATailAdvantageObservation, target string) ATailAdvantagePrediction {
	history = aTailAdvantageHistoryExcludingStock(history, observation.StockCode)
	score := aTailAdvantageScore(observation, history, target)
	threshold := aTailAdvantageOptimizeThreshold(history, target)
	minProbability := math.Max(threshold.threshold, aTailDecisionProbabilityFloor)
	maxProbability := math.Min(threshold.maxProbability, aTailDecisionProbabilityCap)
	predicted := minProbability <= maxProbability && score.probability >= minProbability && score.probability <= maxProbability && score.predictedLotsRatio >= threshold.lotsRatioGate
	return ATailAdvantagePrediction{
		StockCode:              observation.StockCode,
		Target:                 normalizedATailAdvantageTarget(target),
		Probability:            score.probability,
		PredictedAdvantage:     predicted,
		SampleCount:            score.sampleCount,
		GlobalSampleCount:      score.globalSampleCount,
		GlobalProbability:      score.globalProbability,
		EmpiricalProbability:   score.empiricalProbability,
		ShrinkageWeight:        score.shrinkageWeight,
		DecisionThreshold:      minProbability,
		DecisionMaxProbability: maxProbability,
		DecisionLotsRatioGate:  threshold.lotsRatioGate,
		ThresholdSampleCount:   threshold.sampleCount,
		ThresholdF1:            threshold.f1,
		ThresholdPrecision:     threshold.precision,
		ThresholdRecall:        threshold.recall,
		ThresholdSource:        threshold.source,
		PredictedLotsRatio:     score.predictedLotsRatio,
		PredictedZone:          aTailLotsRatioZone(score.predictedLotsRatio),
		BucketKey:              score.bucketKey,
		FallbackLevel:          score.fallbackLevel,
		Reason:                 fmt.Sprintf("%s threshold=%.4f max_probability=%.4f stable_probability_band=%.4f-%.4f ratio_gate=%.4f min_precision=%.4f threshold_source=%s threshold_samples=%d threshold_f1=%.4f threshold_precision=%.4f threshold_recall=%.4f predicted=%t", score.reason, minProbability, maxProbability, aTailDecisionProbabilityFloor, aTailDecisionProbabilityCap, threshold.lotsRatioGate, aTailAdvantageMinPrecision, threshold.source, threshold.sampleCount, threshold.f1, threshold.precision, threshold.recall, predicted),
		DemandBucketP25:        score.demandBucketP25,
		DemandBucketP60:        score.demandBucketP60,
		DemandBucketP85:        score.demandBucketP85,
		LeakageGuardSampleMode: "exclude_current_stock_and_future_in_walk_forward",
	}
}

func PredictATailAdvantageForCandidate(candidate CandidateSnapshot, history []ATailAdvantageObservation) (ATailAdvantagePrediction, bool) {
	observation, ok := aTailAdvantageObservationFromCandidate(candidate)
	if !ok {
		return ATailAdvantagePrediction{}, false
	}
	if observation.ListingDate.IsZero() {
		return ATailAdvantagePrediction{}, false
	}
	history = aTailAdvantageHistoryBefore(history, observation)
	return PredictATailAdvantage(observation, history, "b_head"), true
}

func aTailAdvantageObservationFromCandidate(candidate CandidateSnapshot) (ATailAdvantageObservation, bool) {
	boardLotAmount := boardLotAmount(candidate)
	if boardLotAmount <= 0 || len(candidate.ApplicationLotTiers) == 0 {
		return ATailAdvantageObservation{}, false
	}
	aTailLots := 0
	bHeadLots := 0
	for _, lots := range candidate.ApplicationLotTiers {
		if lots <= 0 {
			continue
		}
		amount := float64(lots) * boardLotAmount
		if amount <= 5_000_000 {
			if lots > aTailLots {
				aTailLots = lots
			}
			continue
		}
		if bHeadLots == 0 || lots < bHeadLots {
			bHeadLots = lots
		}
	}
	if aTailLots <= 0 || bHeadLots <= 0 {
		return ATailAdvantageObservation{}, false
	}
	aTailAmount := float64(aTailLots) * boardLotAmount
	bHeadAmount := float64(bHeadLots) * boardLotAmount
	return ATailAdvantageObservation{
		StockCode:                  normalizeATailStockCode(candidate.StockCode),
		StockName:                  candidate.Name,
		ListingDate:                candidate.AllocationCalibrationListingDate,
		PublicSubscriptionMultiple: candidate.PublicSubscriptionMultiple,
		MarginSubscriptionMultiple: candidate.MarginSubscriptionMultiple,
		PublicFinalPct:             candidate.PublicOfferPct,
		ATailLots:                  aTailLots,
		ATailAmountHKD:             aTailAmount,
		BHeadLots:                  bHeadLots,
		BHeadAmountHKD:             bHeadAmount,
		ATailToBHeadAmountRatio:    safeATailRatio(aTailAmount, bHeadAmount),
	}, true
}

type aTailAdvantageScoreResult struct {
	probability          float64
	sampleCount          int
	globalSampleCount    int
	globalProbability    float64
	empiricalProbability float64
	shrinkageWeight      float64
	predictedLotsRatio   float64
	bucketKey            string
	fallbackLevel        string
	reason               string
	demandBucketP25      float64
	demandBucketP60      float64
	demandBucketP85      float64
}

func aTailAdvantageScore(observation ATailAdvantageObservation, history []ATailAdvantageObservation, target string) aTailAdvantageScoreResult {
	thresholds := computeATailAdvantageDemandThresholds(history)
	observation = observation.withBuckets(thresholds)
	target = normalizedATailAdvantageTarget(target)
	global := aTailAdvantageCandidateSet(history, target, "")
	globalPositive := aTailAdvantagePositiveRate(global, target)
	if len(global) == 0 {
		globalPositive = 0.5
	}
	levels := []struct {
		name string
		key  string
	}{
		{name: "exact_bucket", key: observation.bucketKeyForTarget(target)},
		{name: "demand_amount_gap", key: strings.Join([]string{observation.DemandBucket, observation.AmountGapBucket}, ":")},
		{name: "demand_only", key: observation.DemandBucket},
		{name: "global", key: ""},
	}
	chosenLevel := levels[len(levels)-1]
	chosen := global
	for _, level := range levels[:len(levels)-1] {
		candidates := aTailAdvantageCandidateSet(history, target, level.key)
		if len(candidates) >= aTailAdvantageMinBucketSamples {
			chosenLevel = level
			chosen = candidates
			break
		}
	}
	empirical := aTailAdvantagePositiveRate(chosen, target)
	if len(chosen) == 0 {
		empirical = globalPositive
	}
	shrink := math.Min(1, float64(len(chosen))/aTailAdvantageTargetSamples)
	if chosenLevel.name == "global" {
		shrink = 1
	}
	probability := clampATailFloat(globalPositive*(1-shrink)+empirical*shrink, 0.01, 0.99)
	meanLogLotsRatio, hasLotsRatio := aTailAdvantageMeanLogLotsRatio(chosen, target)
	ratio := math.Exp(meanLogLotsRatio)
	if !hasLotsRatio || math.IsNaN(ratio) || math.IsInf(ratio, 0) || ratio <= 0 {
		ratio = probability
	}
	return aTailAdvantageScoreResult{
		probability:          probability,
		sampleCount:          len(chosen),
		globalSampleCount:    len(global),
		globalProbability:    globalPositive,
		empiricalProbability: empirical,
		shrinkageWeight:      shrink,
		predictedLotsRatio:   ratio,
		bucketKey:            chosenLevel.key,
		fallbackLevel:        chosenLevel.name,
		reason:               fmt.Sprintf("target=%s bucket=%s level=%s samples=%d global_samples=%d empirical=%.4f global=%.4f shrink=%.2f probability=%.4f predicted_lots_ratio=%.4f ratio_source=%s", target, chosenLevel.key, chosenLevel.name, len(chosen), len(global), empirical, globalPositive, shrink, probability, ratio, aTailRatioSource(hasLotsRatio)),
		demandBucketP25:      thresholds.p25,
		demandBucketP60:      thresholds.p60,
		demandBucketP85:      thresholds.p85,
	}
}

func (observation ATailAdvantageObservation) withBuckets(thresholds aTailAdvantageDemandThresholds) ATailAdvantageObservation {
	observation.DemandBucket = aTailDemandBucket(observation.PublicSubscriptionMultiple, thresholds)
	observation.AmountGapBucket = aTailAmountGapBucket(observation.ATailToBHeadAmountRatio)
	observation.BHeadAmountBucket = aTailBHeadAmountBucket(observation.BHeadAmountHKD)
	observation.PublicFinalPctBucket = aTailPublicFinalPctBucket(observation.PublicFinalPct)
	observation.BHeadBucketKey = strings.Join([]string{observation.DemandBucket, observation.AmountGapBucket, observation.BHeadAmountBucket, observation.PublicFinalPctBucket}, ":")
	observation.BSecondBucketKey = strings.Join([]string{observation.DemandBucket, observation.AmountGapBucket, "b_second", observation.PublicFinalPctBucket}, ":")
	return observation
}

func (observation ATailAdvantageObservation) bucketKeyForTarget(target string) string {
	if target == "b_second" {
		return observation.BSecondBucketKey
	}
	return observation.BHeadBucketKey
}

func isATailAdvantageGroupA(row AllocationLadderResult) bool {
	pool := strings.ToUpper(strings.TrimSpace(row.AllocationPool))
	return pool == "A" || (pool == "" && row.ApplicationAmountHKD <= 5_000_000)
}

func isATailAdvantageGroupB(row AllocationLadderResult) bool {
	pool := strings.ToUpper(strings.TrimSpace(row.AllocationPool))
	return pool == "B" || row.ApplicationAmountHKD > 5_000_000
}

func actualAllocatedLotsForATailAdvantage(row AllocationLadderResult) float64 {
	if row.ActualAllocatedLots > 0 {
		return row.ActualAllocatedLots
	}
	if row.ActualAllocationRate > 0 && row.ApplicationLots > 0 {
		return row.ActualAllocationRate * float64(row.ApplicationLots)
	}
	return 0
}

func aTailAdvantageHistoryBefore(observations []ATailAdvantageObservation, target ATailAdvantageObservation) []ATailAdvantageObservation {
	out := make([]ATailAdvantageObservation, 0, len(observations))
	if target.ListingDate.IsZero() {
		return out
	}
	for _, observation := range observations {
		if observation.StockCode == target.StockCode {
			continue
		}
		if !observation.ListingDate.IsZero() && observation.ListingDate.Before(target.ListingDate) {
			out = append(out, observation)
		}
	}
	return out
}

func aTailAdvantageHistoryExcludingStock(observations []ATailAdvantageObservation, stockCode string) []ATailAdvantageObservation {
	out := make([]ATailAdvantageObservation, 0, len(observations))
	for _, observation := range observations {
		if observation.StockCode == stockCode {
			continue
		}
		out = append(out, observation)
	}
	return out
}

func aTailAdvantageCandidateSet(history []ATailAdvantageObservation, target string, bucketKey string) []ATailAdvantageObservation {
	out := make([]ATailAdvantageObservation, 0, len(history))
	thresholds := computeATailAdvantageDemandThresholds(history)
	for _, observation := range history {
		observation = observation.withBuckets(thresholds)
		if target == "b_second" && !observation.HasBSecond {
			continue
		}
		if bucketKey != "" {
			if bucketKey == observation.DemandBucket {
				out = append(out, observation)
				continue
			}
			if bucketKey == strings.Join([]string{observation.DemandBucket, observation.AmountGapBucket}, ":") {
				out = append(out, observation)
				continue
			}
			if bucketKey != observation.bucketKeyForTarget(target) {
				continue
			}
		}
		out = append(out, observation)
	}
	return out
}

func aTailAdvantagePositiveRate(observations []ATailAdvantageObservation, target string) float64 {
	if len(observations) == 0 {
		return 0
	}
	positive := 0
	for _, observation := range observations {
		if target == "b_second" {
			if observation.ATailBeatsBSecond {
				positive++
			}
			continue
		}
		if observation.ATailBeatsBHead {
			positive++
		}
	}
	return float64(positive) / float64(len(observations))
}

type aTailAdvantageThresholdResult struct {
	threshold      float64
	maxProbability float64
	lotsRatioGate  float64
	sampleCount    int
	precision      float64
	recall         float64
	f1             float64
	source         string
}

type aTailAdvantageThresholdSample struct {
	probability float64
	lotsRatio   float64
	actual      bool
}

func aTailAdvantageOptimizeThreshold(history []ATailAdvantageObservation, target string) aTailAdvantageThresholdResult {
	target = normalizedATailAdvantageTarget(target)
	candidates := aTailAdvantageCandidateSet(history, target, "")
	samples := make([]aTailAdvantageThresholdSample, 0, len(candidates))
	for _, observation := range candidates {
		train := aTailAdvantageHistoryExcludingStock(history, observation.StockCode)
		if len(train) == 0 {
			continue
		}
		score := aTailAdvantageScore(observation, train, target)
		samples = append(samples, aTailAdvantageThresholdSample{
			probability: score.probability,
			lotsRatio:   score.predictedLotsRatio,
			actual:      aTailAdvantageActual(observation, target),
		})
	}
	if len(samples) < aTailAdvantageMinThresholdRows {
		return aTailAdvantageThresholdResult{
			threshold:      0.5,
			maxProbability: 0.99,
			lotsRatioGate:  aTailDecisionLotsRatioGate,
			sampleCount:    len(samples),
			source:         "default_0_50_insufficient_history",
		}
	}
	result := aTailAdvantageBestF1Threshold(samples)
	result.source = "history_f1_optimized"
	return result
}

func aTailAdvantageBestF1Threshold(samples []aTailAdvantageThresholdSample) aTailAdvantageThresholdResult {
	if len(samples) == 0 {
		return aTailAdvantageThresholdResult{threshold: 0.5, maxProbability: 0.99, lotsRatioGate: aTailDecisionLotsRatioGate, source: "default_0_50_no_samples"}
	}
	thresholds := make([]float64, 0, len(samples))
	for _, sample := range samples {
		thresholds = append(thresholds, clampATailFloat(sample.probability, 0.01, 0.99))
	}
	sort.Float64s(thresholds)
	unique := thresholds[:0]
	for _, threshold := range thresholds {
		if len(unique) == 0 || math.Abs(threshold-unique[len(unique)-1]) > 1e-9 {
			unique = append(unique, threshold)
		}
	}
	best := aTailAdvantageThresholdResult{threshold: 0.5, maxProbability: 0.99, lotsRatioGate: aTailDecisionLotsRatioGate, sampleCount: len(samples), source: "precision_constrained_f1_optimized"}
	bestUnconstrained := best
	for _, threshold := range unique {
		for _, maxProbability := range unique {
			if maxProbability < threshold {
				continue
			}
			paddedMaxProbability := clampATailFloat(math.Max(maxProbability+aTailDecisionProbabilityPad, aTailDecisionMaxProbabilityMin), threshold, 0.99)
			precision, recall, f1 := aTailAdvantageF1AtThreshold(samples, threshold, paddedMaxProbability)
			candidate := aTailAdvantageThresholdResult{
				threshold:      threshold,
				maxProbability: paddedMaxProbability,
				lotsRatioGate:  aTailDecisionLotsRatioGate,
				sampleCount:    len(samples),
				precision:      precision,
				recall:         recall,
				f1:             f1,
				source:         "precision_constrained_f1_window",
			}
			if aTailThresholdBetter(candidate, bestUnconstrained, false) {
				bestUnconstrained = candidate
			}
			if precision >= aTailAdvantageMinPrecision && aTailThresholdBetter(candidate, best, true) {
				best = candidate
			}
		}
	}
	if best.f1 == 0 {
		bestUnconstrained.source = "max_f1_no_precision_feasible"
		return bestUnconstrained
	}
	return best
}

func aTailAdvantageF1AtThreshold(samples []aTailAdvantageThresholdSample, threshold, maxProbability float64) (float64, float64, float64) {
	truePositive := 0
	falsePositive := 0
	falseNegative := 0
	for _, sample := range samples {
		predicted := sample.probability >= threshold && sample.probability <= maxProbability && sample.lotsRatio >= aTailDecisionLotsRatioGate
		switch {
		case predicted && sample.actual:
			truePositive++
		case predicted && !sample.actual:
			falsePositive++
		case !predicted && sample.actual:
			falseNegative++
		}
	}
	precision := safeATailRatio(float64(truePositive), float64(truePositive+falsePositive))
	recall := safeATailRatio(float64(truePositive), float64(truePositive+falseNegative))
	f1 := safeATailRatio(2*precision*recall, precision+recall)
	return precision, recall, f1
}

func aTailThresholdBetter(candidate, incumbent aTailAdvantageThresholdResult, preferRecall bool) bool {
	if candidate.f1 > incumbent.f1 {
		return true
	}
	if math.Abs(candidate.f1-incumbent.f1) > 1e-12 {
		return false
	}
	if preferRecall && candidate.recall > incumbent.recall {
		return true
	}
	if !preferRecall && candidate.precision > incumbent.precision {
		return true
	}
	if math.Abs(candidate.precision-incumbent.precision) > 1e-12 {
		return false
	}
	if math.Abs(candidate.threshold-incumbent.threshold) > 1e-12 {
		return candidate.threshold < incumbent.threshold
	}
	return candidate.maxProbability > incumbent.maxProbability
}

func aTailAdvantageActual(observation ATailAdvantageObservation, target string) bool {
	if normalizedATailAdvantageTarget(target) == "b_second" {
		return observation.ATailBeatsBSecond
	}
	return observation.ATailBeatsBHead
}

func aTailAdvantageMeanLogLotsRatio(observations []ATailAdvantageObservation, target string) (float64, bool) {
	sum := 0.0
	count := 0
	for _, observation := range observations {
		ratio := observation.ATailToBHeadLotsRatio
		if target == "b_second" {
			ratio = observation.ATailToBSecondLotsRatio
		}
		if ratio <= 0 || math.IsNaN(ratio) || math.IsInf(ratio, 0) {
			continue
		}
		sum += math.Log(ratio)
		count++
	}
	if count == 0 {
		return 0, false
	}
	return sum / float64(count), true
}

func aTailRatioSource(ok bool) string {
	if ok {
		return "historical_lots_ratio"
	}
	return "probability_fallback"
}

func aTailLotsRatioZone(ratio float64) string {
	switch {
	case ratio >= 1:
		return "a_tail_advantage"
	case ratio >= aTailNearZoneLotsRatio:
		return "near_inversion"
	case ratio >= 0.5:
		return "b_side_slightly_better"
	default:
		return "b_side_clearly_better"
	}
}

type aTailAdvantageDemandThresholds struct {
	p25 float64
	p60 float64
	p85 float64
}

func computeATailAdvantageDemandThresholds(observations []ATailAdvantageObservation) aTailAdvantageDemandThresholds {
	values := make([]float64, 0, len(observations))
	for _, observation := range observations {
		if observation.PublicSubscriptionMultiple > 0 {
			values = append(values, observation.PublicSubscriptionMultiple)
		}
	}
	if len(values) < 20 {
		return aTailAdvantageDemandThresholds{p25: 140, p60: 750, p85: 2800}
	}
	sort.Float64s(values)
	return aTailAdvantageDemandThresholds{
		p25: quantileATail(values, 0.25),
		p60: quantileATail(values, 0.60),
		p85: quantileATail(values, 0.85),
	}
}

func aTailDemandBucket(value float64, thresholds aTailAdvantageDemandThresholds) string {
	if value <= thresholds.p25 {
		return "low_demand"
	}
	if value <= thresholds.p60 {
		return "mid_demand"
	}
	if value <= thresholds.p85 {
		return "high_demand"
	}
	return "extreme_demand"
}

func aTailAmountGapBucket(ratio float64) string {
	if ratio <= 0 {
		return "unknown_gap"
	}
	if ratio >= 0.65 {
		return "near_b_head_amount"
	}
	if ratio >= 0.35 {
		return "mid_gap_amount"
	}
	return "deep_gap_amount"
}

func aTailBHeadAmountBucket(amount float64) string {
	if amount < 7_000_000 {
		return "b_head_small"
	}
	if amount < 12_000_000 {
		return "b_head_medium"
	}
	return "b_head_large"
}

func aTailPublicFinalPctBucket(value float64) string {
	if value <= 0 {
		return "public_final_unknown"
	}
	if value < 0.15 {
		return "public_final_low"
	}
	if value < 0.30 {
		return "public_final_mid"
	}
	return "public_final_high"
}

type aTailAdvantageMetricsAccumulator struct {
	count                     int
	positiveCount             int
	predictedCount            int
	truePositiveCount         int
	trueNegativeCount         int
	falsePositiveCount        int
	falseNegativeCount        int
	nearZoneActualCount       int
	nearZonePredictedCount    int
	nearZoneTruePositive      int
	nearZoneFalsePositive     int
	nearZoneFalseNegative     int
	sumBrier                  float64
	sumProbability            float64
	sumDecisionThreshold      float64
	sumDecisionMaxProbability float64
	sumDecisionLotsRatioGate  float64
	sumRatioAbsError          float64
	sumLogRatioAbsError       float64
	sumActualRatio            float64
	sumPredictedRatio         float64
}

func (acc *aTailAdvantageMetricsAccumulator) add(probability, decisionThreshold, decisionMaxProbability, decisionLotsRatioGate float64, predicted bool, predictedRatio, actualRatio float64) {
	acc.count++
	actual := actualRatio >= aTailAdvantageLotsRatio
	if actual {
		acc.positiveCount++
	}
	if predicted {
		acc.predictedCount++
	}
	switch {
	case predicted && actual:
		acc.truePositiveCount++
	case predicted && !actual:
		acc.falsePositiveCount++
	case !predicted && actual:
		acc.falseNegativeCount++
	default:
		acc.trueNegativeCount++
	}
	actualFloat := 0.0
	if actual {
		actualFloat = 1
	}
	acc.sumBrier += math.Pow(probability-actualFloat, 2)
	acc.sumProbability += probability
	acc.sumDecisionThreshold += decisionThreshold
	acc.sumDecisionMaxProbability += decisionMaxProbability
	acc.sumDecisionLotsRatioGate += decisionLotsRatioGate
	acc.sumActualRatio += actualRatio
	acc.sumPredictedRatio += predictedRatio
	acc.sumRatioAbsError += math.Abs(predictedRatio - actualRatio)
	if actualRatio > 0 && predictedRatio > 0 {
		acc.sumLogRatioAbsError += math.Abs(math.Log(predictedRatio) - math.Log(actualRatio))
	}
	nearPredicted := predictedRatio >= aTailNearZoneLotsRatio
	nearActual := actualRatio >= aTailNearZoneLotsRatio
	if nearPredicted {
		acc.nearZonePredictedCount++
	}
	if nearActual {
		acc.nearZoneActualCount++
	}
	switch {
	case nearPredicted && nearActual:
		acc.nearZoneTruePositive++
	case nearPredicted && !nearActual:
		acc.nearZoneFalsePositive++
	case !nearPredicted && nearActual:
		acc.nearZoneFalseNegative++
	}
}

func (acc *aTailAdvantageMetricsAccumulator) metrics() ATailAdvantageMetrics {
	if acc.count == 0 {
		return ATailAdvantageMetrics{}
	}
	precision := safeATailRatio(float64(acc.truePositiveCount), float64(acc.truePositiveCount+acc.falsePositiveCount))
	recall := safeATailRatio(float64(acc.truePositiveCount), float64(acc.truePositiveCount+acc.falseNegativeCount))
	nearPrecision := safeATailRatio(float64(acc.nearZoneTruePositive), float64(acc.nearZoneTruePositive+acc.nearZoneFalsePositive))
	nearRecall := safeATailRatio(float64(acc.nearZoneTruePositive), float64(acc.nearZoneTruePositive+acc.nearZoneFalseNegative))
	return ATailAdvantageMetrics{
		Count:                       acc.count,
		PositiveCount:               acc.positiveCount,
		PredictedCount:              acc.predictedCount,
		TruePositiveCount:           acc.truePositiveCount,
		TrueNegativeCount:           acc.trueNegativeCount,
		FalsePositiveCount:          acc.falsePositiveCount,
		FalseNegativeCount:          acc.falseNegativeCount,
		Accuracy:                    safeATailRatio(float64(acc.truePositiveCount+acc.trueNegativeCount), float64(acc.count)),
		Precision:                   precision,
		Recall:                      recall,
		F1:                          safeATailRatio(2*precision*recall, precision+recall),
		BrierScore:                  acc.sumBrier / float64(acc.count),
		MeanProbability:             acc.sumProbability / float64(acc.count),
		MeanDecisionThreshold:       acc.sumDecisionThreshold / float64(acc.count),
		MeanDecisionMaxProbability:  acc.sumDecisionMaxProbability / float64(acc.count),
		MeanDecisionLotsRatioGate:   acc.sumDecisionLotsRatioGate / float64(acc.count),
		PositiveRate:                float64(acc.positiveCount) / float64(acc.count),
		RatioMAE:                    acc.sumRatioAbsError / float64(acc.count),
		LogRatioMAE:                 acc.sumLogRatioAbsError / float64(acc.count),
		MeanActualLotsRatio:         acc.sumActualRatio / float64(acc.count),
		MeanPredictedLotsRatio:      acc.sumPredictedRatio / float64(acc.count),
		NearZoneActualCount:         acc.nearZoneActualCount,
		NearZonePredictedCount:      acc.nearZonePredictedCount,
		NearZonePrecision:           nearPrecision,
		NearZoneRecall:              nearRecall,
		NearZoneF1:                  safeATailRatio(2*nearPrecision*nearRecall, nearPrecision+nearRecall),
		NearZoneThresholdLotsRatio:  aTailNearZoneLotsRatio,
		AdvantageThresholdLotsRatio: aTailAdvantageLotsRatio,
	}
}

func recentATailAdvantageExamples(examples []aTailAdvantageScoredExample, limit int) []ATailAdvantageExample {
	sort.SliceStable(examples, func(i, j int) bool {
		if !examples[i].date.Equal(examples[j].date) {
			return examples[i].date.After(examples[j].date)
		}
		return examples[i].example.StockCode < examples[j].example.StockCode
	})
	if len(examples) > limit {
		examples = examples[:limit]
	}
	out := make([]ATailAdvantageExample, 0, len(examples))
	for _, example := range examples {
		out = append(out, example.example)
	}
	return out
}

func sortedATailMapKeys(values map[string]int) []string {
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}

func aTailAdvantageRecommendations(report ATailAdvantageReport) []string {
	recommendations := []string{
		"甲尾优势模型只作为分档选择解释和中签模型诊断，不直接改 optimizer 目标。",
		"walk-forward 下只使用更早上市股票，且按 stock_code 整体排除当前股票，避免同票档位泄漏。",
	}
	if report.BHeadMetrics.Count > 0 && report.BHeadMetrics.Precision < 0.55 {
		recommendations = append(recommendations, "甲尾优于乙头的 precision 仍偏低，生产使用前应先作为 warning/解释字段，而不是硬切换档位。")
	}
	if report.BSecondMetrics.Count > 0 && report.BSecondMetrics.PredictedCount == 0 {
		recommendations = append(recommendations, "甲尾优于乙二当前没有稳定高精度触发样本，先禁用为硬信号，仅保留为诊断。")
	}
	if report.BSecondMetrics.Count > 0 && report.BSecondMetrics.Precision >= 0.60 {
		recommendations = append(recommendations, "甲尾优于乙二的信号更稳定，可优先用于提示乙二以后边际效率下降。")
	}
	return recommendations
}

func countATailAdvantageSkippedStocks(results []AllocationLadderResult, observations []ATailAdvantageObservation) int {
	all := map[string]struct{}{}
	observed := map[string]struct{}{}
	for _, result := range results {
		code := normalizeATailStockCode(result.StockCode)
		if code != "" {
			all[code] = struct{}{}
		}
	}
	for _, observation := range observations {
		observed[observation.StockCode] = struct{}{}
	}
	return len(all) - len(observed)
}

func normalizedATailAdvantageTarget(target string) string {
	if strings.TrimSpace(target) == "b_second" {
		return "b_second"
	}
	return "b_head"
}

func normalizeATailStockCode(value string) string {
	return normalizeAllocationEvaluationStockCode(value)
}

func quantileATail(sorted []float64, q float64) float64 {
	if len(sorted) == 0 {
		return 0
	}
	if q <= 0 {
		return sorted[0]
	}
	if q >= 1 {
		return sorted[len(sorted)-1]
	}
	pos := q * float64(len(sorted)-1)
	lo := int(math.Floor(pos))
	hi := int(math.Ceil(pos))
	if lo == hi {
		return sorted[lo]
	}
	weight := pos - float64(lo)
	return sorted[lo]*(1-weight) + sorted[hi]*weight
}

func safeATailRatio(numerator, denominator float64) float64 {
	if denominator == 0 {
		return 0
	}
	return numerator / denominator
}

func clampATailFloat(value, minValue, maxValue float64) float64 {
	if value < minValue {
		return minValue
	}
	if value > maxValue {
		return maxValue
	}
	return value
}

func firstPositiveATailFloat(values ...float64) float64 {
	for _, value := range values {
		if value > 0 {
			return value
		}
	}
	return 0
}

func firstNonEmptyATailString(values ...string) string {
	for _, value := range values {
		if strings.TrimSpace(value) != "" {
			return strings.TrimSpace(value)
		}
	}
	return ""
}

func firstNonZeroATailDate(values ...time.Time) time.Time {
	for _, value := range values {
		if !value.IsZero() {
			return value
		}
	}
	return time.Time{}
}
