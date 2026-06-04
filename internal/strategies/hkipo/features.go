package hkipo

import (
	"math"
	"sort"
	"strings"

	"quantsaas/internal/quant"
)

const (
	sponsorAlphaShrinkageK       = 6.0
	sponsorAlphaHalfLifeDays     = 365.0
	sponsorAlphaRecentWindowDays = 365.0
	millisecondsPerDay           = 24 * 60 * 60 * 1000
)

func EnrichBatchCandidateFeatures(candidates []CandidateSnapshot) []CandidateSnapshot {
	if len(candidates) == 0 {
		return nil
	}
	out := make([]CandidateSnapshot, len(candidates))
	copy(out, candidates)

	totalOfferSize := 0.0
	totalPublicDemand := 0.0
	maxPublicMultiple := 0.0
	eligibleCount := 0
	hotIPOCount := 0
	type rankedCandidate struct {
		index    int
		multiple float64
	}
	ranked := make([]rankedCandidate, 0, len(out))

	for i := range out {
		out[i] = enrichIssuanceStructureFeatures(out[i])
		if boardLotAmount(out[i]) <= 0 {
			continue
		}
		eligibleCount++
		if out[i].OfferSizeHKD > 0 {
			totalOfferSize += out[i].OfferSizeHKD
		}
		if out[i].SameBatchPublicDemandHKD > 0 {
			totalPublicDemand += out[i].SameBatchPublicDemandHKD
		}
		multiple := math.Max(out[i].PublicSubscriptionMultiple, 0)
		if multiple > maxPublicMultiple {
			maxPublicMultiple = multiple
		}
		if multiple >= 100 {
			hotIPOCount++
		}
		ranked = append(ranked, rankedCandidate{index: i, multiple: multiple})
	}

	sort.SliceStable(ranked, func(i, j int) bool {
		if ranked[i].multiple == ranked[j].multiple {
			return out[ranked[i].index].StockCode < out[ranked[j].index].StockCode
		}
		return ranked[i].multiple > ranked[j].multiple
	})
	rankPctByIndex := make(map[int]float64, len(ranked))
	for rank, item := range ranked {
		rankPct := 1.0
		if len(ranked) > 1 {
			rankPct = 1 - float64(rank)/float64(len(ranked)-1)
		}
		rankPctByIndex[item.index] = rankPct
	}

	for i := range out {
		if boardLotAmount(out[i]) <= 0 {
			continue
		}
		out[i].SameBatchIPOCount = float64(eligibleCount)
		out[i].SameBatchTotalOfferSizeHKD = totalOfferSize
		out[i].SameBatchTotalPublicDemandHKD = totalPublicDemand
		out[i].SameBatchMaxPublicSubscriptionMultiple = maxPublicMultiple
		out[i].SameBatchHotIPOCount = float64(hotIPOCount)
		if totalOfferSize > 0 && out[i].OfferSizeHKD > 0 {
			out[i].SameBatchOfferSizeShare = quant.ClipFloat64(out[i].OfferSizeHKD/totalOfferSize, 0, 1)
		}
		if maxPublicMultiple > 0 {
			out[i].SameBatchPublicSubscriptionRelative = quant.ClipFloat64(out[i].PublicSubscriptionMultiple/maxPublicMultiple, 0, 2)
		}
		out[i].SameBatchPublicSubscriptionRankPct = rankPctByIndex[i]
	}
	return out
}

func EnrichCalibrationSamplesByDecision(samples []CalibrationSample) []CalibrationSample {
	if len(samples) == 0 {
		return nil
	}
	out := make([]CalibrationSample, len(samples))
	copy(out, samples)
	groups := make(map[int64][]int)
	decisionOrder := make([]int64, 0)
	for i, sample := range out {
		if sample.DecisionMS <= 0 {
			continue
		}
		if _, ok := groups[sample.DecisionMS]; !ok {
			decisionOrder = append(decisionOrder, sample.DecisionMS)
		}
		groups[sample.DecisionMS] = append(groups[sample.DecisionMS], i)
	}
	sort.Slice(decisionOrder, func(i, j int) bool { return decisionOrder[i] < decisionOrder[j] })
	stats := sponsorPerformanceStats{}
	subscriptionStats := publicSubscriptionHistoryStats{}
	for _, decisionMS := range decisionOrder {
		indexes := groups[decisionMS]
		candidates := make([]CandidateSnapshot, len(indexes))
		for i, index := range indexes {
			candidates[i] = enrichPublicSubscriptionHistoryFeatures(out[index].Candidate, subscriptionStats, decisionMS)
		}
		candidates = enrichCandidatesWithSponsorStats(candidates, stats, decisionMS)
		enriched := EnrichBatchCandidateFeatures(candidates)
		for i, index := range indexes {
			out[index].Candidate = enriched[i]
		}
		batchBenchmark := sponsorBatchBenchmark(out, indexes)
		for _, index := range indexes {
			stats.add(out[index], sponsorSampleBenchmark(out[index], batchBenchmark))
			subscriptionStats.add(out[index])
		}
	}
	for i := range out {
		if out[i].DecisionMS <= 0 {
			out[i].Candidate = enrichPublicSubscriptionHistoryFeatures(out[i].Candidate, subscriptionStats, subscriptionStats.asOfMS())
			out[i].Candidate = enrichCandidatesWithSponsorStats([]CandidateSnapshot{out[i].Candidate}, stats, stats.asOfMS())[0]
			out[i].Candidate = enrichIssuanceStructureFeatures(out[i].Candidate)
		}
	}
	return out
}

func EnrichCandidatesWithSubscriptionHistory(candidates []CandidateSnapshot, history []CalibrationSample) []CandidateSnapshot {
	if len(candidates) == 0 {
		return nil
	}
	stats := publicSubscriptionHistoryStats{}
	for _, sample := range history {
		stats.add(sample)
	}
	asOfMS := stats.asOfMS()
	out := make([]CandidateSnapshot, len(candidates))
	for i, candidate := range candidates {
		out[i] = enrichPublicSubscriptionHistoryFeatures(candidate, stats, asOfMS)
	}
	return out
}

func EnrichCandidatesWithSponsorHistory(candidates []CandidateSnapshot, history []CalibrationSample) []CandidateSnapshot {
	if len(candidates) == 0 {
		return nil
	}
	stats := sponsorPerformanceStats{}
	for _, sample := range history {
		stats.add(sample, sponsorSampleBenchmark(sample, 0))
	}
	return enrichCandidatesWithSponsorStats(candidates, stats, stats.asOfMS())
}

func enrichCandidatesWithSponsorStats(candidates []CandidateSnapshot, stats sponsorPerformanceStats, asOfMS int64) []CandidateSnapshot {
	out := make([]CandidateSnapshot, len(candidates))
	copy(out, candidates)
	for i := range out {
		out[i] = enrichSponsorPerformanceFeatures(out[i], stats, asOfMS)
	}
	return out
}

func enrichIssuanceStructureFeatures(candidate CandidateSnapshot) CandidateSnapshot {
	publicOfferPct := candidate.PublicOfferPct
	if publicOfferPct <= 0 {
		publicOfferPct = 0.10
	}
	if candidate.OfferSizeHKD > 0 {
		candidate.InitialPublicOfferHKD = candidate.OfferSizeHKD * publicOfferPct
	}
	regime := allocationRegime(candidate.AllocationCalibrationListingDate, candidate.AllocationMechanism, candidate.IsSpecialist18C)
	finalPublicPct := allocationPublicFinalPct(AllocationInput{
		PublicOfferRatio:           publicOfferPct,
		PublicSubscriptionMultiple: candidate.PublicSubscriptionMultiple,
		MarginSubscriptionMultiple: candidate.MarginSubscriptionMultiple,
		Mechanism:                  candidate.AllocationMechanism,
		IsSpecialist18C:            candidate.IsSpecialist18C,
		CalibrationSamples:         candidate.AllocationCalibrationSamples,
		ListingDate:                candidate.AllocationCalibrationListingDate,
	}, regime)
	candidate.EstimatedFinalPublicOfferPct = finalPublicPct
	if candidate.OfferSizeHKD > 0 {
		candidate.EstimatedFinalPublicOfferHKD = candidate.OfferSizeHKD * finalPublicPct
		candidate.SameBatchPublicDemandHKD = candidate.InitialPublicOfferHKD * math.Max(candidate.PublicSubscriptionMultiple, 0)
	}
	topHead := topHeadLimit(AllocationInput{
		OfferPriceHKD:    candidate.OfferPriceHKD,
		OfferSizeHKD:     candidate.OfferSizeHKD,
		LotSize:          candidate.BoardLotSize,
		PublicOfferRatio: publicOfferPct,
	})
	candidate.TopHeadApplicationLots = topHead.TopHeadLotsCap
	candidate.TopHeadApplicationAmountHKD = topHead.TopHeadAmountHKD
	if candidate.OfferSizeHKD > 0 && topHead.TopHeadAmountHKD > 0 {
		candidate.TopHeadToOfferSizePct = quant.ClipFloat64(topHead.TopHeadAmountHKD/candidate.OfferSizeHKD, 0, 1)
	}
	return candidate
}

type publicSubscriptionHistoryStats []publicSubscriptionObservation

type publicSubscriptionObservation struct {
	DecisionMS            int64
	Multiple              float64
	InitialPublicOfferHKD float64
	PublicDemandHKD       float64
}

func (stats *publicSubscriptionHistoryStats) add(sample CalibrationSample) {
	if sample.DecisionMS <= 0 || sample.Candidate.PublicSubscriptionMultiple <= 0 {
		return
	}
	initialPublicOfferHKD := sample.Candidate.InitialPublicOfferHKD
	if initialPublicOfferHKD <= 0 {
		initialPublicOfferHKD = initialPublicOfferAmountHKD(sample.Candidate)
	}
	*stats = append(*stats, publicSubscriptionObservation{
		DecisionMS:            sample.DecisionMS,
		Multiple:              sample.Candidate.PublicSubscriptionMultiple,
		InitialPublicOfferHKD: initialPublicOfferHKD,
		PublicDemandHKD:       initialPublicOfferHKD * sample.Candidate.PublicSubscriptionMultiple,
	})
}

func (stats publicSubscriptionHistoryStats) asOfMS() int64 {
	var out int64
	for _, observation := range stats {
		if observation.DecisionMS > out {
			out = observation.DecisionMS
		}
	}
	return out
}

func enrichPublicSubscriptionHistoryFeatures(candidate CandidateSnapshot, stats publicSubscriptionHistoryStats, asOfMS int64) CandidateSnapshot {
	if asOfMS <= 0 {
		return candidate
	}
	recent := make([]float64, 0)
	medium := make([]float64, 0)
	recentDemandByDecision := map[int64]float64{}
	mediumDemandByDecision := map[int64]float64{}
	for _, observation := range stats {
		if observation.Multiple <= 0 || observation.DecisionMS >= asOfMS {
			continue
		}
		ageDays := float64(asOfMS-observation.DecisionMS) / millisecondsPerDay
		if ageDays <= 90 {
			recent = append(recent, observation.Multiple)
			if observation.PublicDemandHKD > 0 {
				recentDemandByDecision[observation.DecisionMS] += observation.PublicDemandHKD
			}
		}
		if ageDays <= 365 {
			medium = append(medium, observation.Multiple)
			if observation.PublicDemandHKD > 0 {
				mediumDemandByDecision[observation.DecisionMS] += observation.PublicDemandHKD
			}
		}
	}
	if len(recent) == 0 {
		recent = append(recent, medium...)
		recentDemandByDecision = mediumDemandByDecision
	}
	if len(recent) == 0 {
		return candidate
	}
	sort.Float64s(recent)
	candidate.RecentPublicSubscriptionMedian = quantileSorted(recent, 0.50)
	candidate.RecentPublicSubscriptionP75 = quantileSorted(recent, 0.75)
	candidate.RecentPublicSubscriptionMax = recent[len(recent)-1]
	candidate.RecentPublicSubscriptionCount = float64(len(recent))
	var hot int
	for _, value := range recent {
		if value >= 1000 {
			hot++
		}
	}
	candidate.RecentPublicSubscriptionHotRate = float64(hot) / float64(len(recent))
	if len(medium) > 0 {
		sort.Float64s(medium)
		mediumMedian := quantileSorted(medium, 0.50)
		if mediumMedian > 0 {
			candidate.RecentPublicSubscriptionMomentum = math.Log1p(candidate.RecentPublicSubscriptionMedian) - math.Log1p(mediumMedian)
		}
	}
	recentDemand := demandMapValues(recentDemandByDecision)
	if len(recentDemand) > 0 {
		sort.Float64s(recentDemand)
		candidate.RecentPublicDemandMedianHKD = quantileSorted(recentDemand, 0.50)
		candidate.RecentPublicDemandP75HKD = quantileSorted(recentDemand, 0.75)
		candidate.RecentPublicDemandMaxHKD = recentDemand[len(recentDemand)-1]
		candidate.RecentPublicDemandPoolHKD = candidate.RecentPublicDemandP75HKD
		candidate.RecentPublicDemandCount = float64(len(recentDemand))
	}
	return candidate
}

func initialPublicOfferAmountHKD(candidate CandidateSnapshot) float64 {
	if candidate.InitialPublicOfferHKD > 0 {
		return candidate.InitialPublicOfferHKD
	}
	publicOfferPct := candidate.PublicOfferPct
	if publicOfferPct <= 0 {
		publicOfferPct = 0.10
	}
	if candidate.OfferSizeHKD <= 0 {
		return 0
	}
	return candidate.OfferSizeHKD * publicOfferPct
}

func demandMapValues(valuesByDecision map[int64]float64) []float64 {
	out := make([]float64, 0, len(valuesByDecision))
	for _, value := range valuesByDecision {
		if value > 0 && !math.IsNaN(value) && !math.IsInf(value, 0) {
			out = append(out, value)
		}
	}
	return out
}

type sponsorPerformanceStats map[string]sponsorPerformanceStat

type sponsorPerformanceStat struct {
	Count        int
	Sum          float64
	Wins         int
	Breaks       int
	AlphaSum     float64
	Observations []sponsorPerformanceObservation
}

type sponsorPerformanceObservation struct {
	DecisionMS int64
	ReturnPct  float64
	AlphaPct   float64
}

func (stats sponsorPerformanceStats) add(sample CalibrationSample, benchmarkReturn float64) {
	names := ParseSponsorNames(sample.Candidate.Sponsors)
	if len(names) == 0 {
		return
	}
	alpha := sample.Day1ReturnPct - benchmarkReturn
	for _, name := range names {
		stat := stats[name]
		stat.Count++
		stat.Sum += sample.Day1ReturnPct
		stat.AlphaSum += alpha
		if sample.Day1ReturnPct > 0 {
			stat.Wins++
		}
		if sample.Day1ReturnPct < 0 {
			stat.Breaks++
		}
		stat.Observations = append(stat.Observations, sponsorPerformanceObservation{
			DecisionMS: sample.DecisionMS,
			ReturnPct:  sample.Day1ReturnPct,
			AlphaPct:   alpha,
		})
		stats[name] = stat
	}
}

func (stats sponsorPerformanceStats) asOfMS() int64 {
	var maxDecisionMS int64
	for _, stat := range stats {
		for _, observation := range stat.Observations {
			if observation.DecisionMS > maxDecisionMS {
				maxDecisionMS = observation.DecisionMS
			}
		}
	}
	return maxDecisionMS
}

func enrichSponsorPerformanceFeatures(candidate CandidateSnapshot, stats sponsorPerformanceStats, asOfMS int64) CandidateSnapshot {
	names := ParseSponsorNames(candidate.Sponsors)
	if len(names) == 0 {
		candidate.SponsorSyndicateTopScore = candidate.SponsorScore
		candidate.SponsorSyndicateAvgScore = candidate.SponsorScore
		return candidate
	}
	candidate.SponsorSyndicateCount = float64(len(names))
	var scoreSum float64
	for _, name := range names {
		score := SponsorBaseScore(name, candidate.SponsorScore)
		scoreSum += score
		if score > candidate.SponsorSyndicateTopScore {
			candidate.SponsorSyndicateTopScore = score
		}
	}
	candidate.SponsorSyndicateAvgScore = scoreSum / float64(len(names))

	var sampleCount, wins, breaks int
	var returnSum, alphaSum float64
	var decayedWeight, decayedReturnSum, decayedAlphaSum, recentCount float64
	for _, name := range names {
		stat := stats[name]
		sampleCount += stat.Count
		wins += stat.Wins
		breaks += stat.Breaks
		returnSum += stat.Sum
		alphaSum += stat.AlphaSum
		for _, observation := range stat.Observations {
			weight := sponsorObservationWeight(observation.DecisionMS, asOfMS)
			decayedWeight += weight
			decayedReturnSum += observation.ReturnPct * weight
			decayedAlphaSum += observation.AlphaPct * weight
			if sponsorObservationIsRecent(observation.DecisionMS, asOfMS) {
				recentCount++
			}
		}
	}
	if sampleCount <= 0 {
		return candidate
	}
	decayedSampleCount := decayedWeight
	if decayedSampleCount <= 0 {
		decayedSampleCount = float64(sampleCount)
	}
	confidence := sponsorHistoryConfidenceFromFloat(decayedSampleCount)
	avgReturn := returnSum / float64(sampleCount)
	avgAlpha := alphaSum / float64(sampleCount)
	if decayedWeight > 0 {
		avgReturn = decayedReturnSum / decayedWeight
		avgAlpha = decayedAlphaSum / decayedWeight
	}
	winRate := float64(wins) / float64(sampleCount)
	breakRate := float64(breaks) / float64(sampleCount)
	candidate.SponsorHistorySampleCount = float64(sampleCount)
	candidate.SponsorHistoryDecayedCount = decayedSampleCount
	candidate.SponsorHistoryRecentCount = recentCount
	candidate.SponsorHistoryConfidence = confidence
	candidate.SponsorHistoryAvgDay1Return = confidence * avgReturn
	candidate.SponsorHistoryAlpha = confidence * avgAlpha
	candidate.SponsorHistoryWinRate = confidence*winRate + (1-confidence)*0.50
	candidate.SponsorHistoryBreakRate = confidence*breakRate + (1-confidence)*0.35
	return candidate
}

func sponsorHistoryConfidence(sampleCount int) float64 {
	switch {
	case sampleCount <= 0:
		return 0
	case sampleCount <= 2:
		return 0.25
	case sampleCount <= 5:
		return 0.45
	case sampleCount <= 10:
		return 0.65
	default:
		return 0.80
	}
}

func sponsorHistoryConfidenceFromFloat(sampleCount float64) float64 {
	if sampleCount <= 0 {
		return 0
	}
	return quant.ClipFloat64(sampleCount/(sampleCount+sponsorAlphaShrinkageK), 0, 0.85)
}

func sponsorObservationWeight(decisionMS, asOfMS int64) float64 {
	if decisionMS <= 0 || asOfMS <= 0 || asOfMS <= decisionMS {
		return 1
	}
	ageDays := float64(asOfMS-decisionMS) / millisecondsPerDay
	if ageDays <= 0 {
		return 1
	}
	return math.Pow(0.5, ageDays/sponsorAlphaHalfLifeDays)
}

func sponsorObservationIsRecent(decisionMS, asOfMS int64) bool {
	if decisionMS <= 0 || asOfMS <= 0 {
		return true
	}
	ageDays := float64(asOfMS-decisionMS) / millisecondsPerDay
	return ageDays <= sponsorAlphaRecentWindowDays
}

func sponsorBatchBenchmark(samples []CalibrationSample, indexes []int) float64 {
	var sum float64
	var count int
	for _, index := range indexes {
		sum += samples[index].Day1ReturnPct
		count++
	}
	if count == 0 {
		return 0
	}
	return sum / float64(count)
}

func sponsorSampleBenchmark(sample CalibrationSample, fallback float64) float64 {
	if sample.Candidate.RecentIPOAvgReturn != 0 {
		return sample.Candidate.RecentIPOAvgReturn
	}
	return fallback
}

func ParseSponsorNames(raw string) []string {
	normalized := strings.NewReplacer(
		"\n", "/",
		"／", "/",
		";", "/",
		"；", "/",
		" and ", "/",
		" AND ", "/",
	).Replace(raw)
	parts := strings.Split(normalized, "/")
	out := make([]string, 0, len(parts))
	seen := map[string]bool{}
	for _, part := range parts {
		name := canonicalSponsorName(part)
		if name == "" || seen[name] {
			continue
		}
		seen[name] = true
		out = append(out, name)
	}
	return out
}

func canonicalSponsorName(raw string) string {
	s := strings.ToLower(strings.TrimSpace(raw))
	if s == "" {
		return ""
	}
	switch {
	case strings.Contains(s, "china international capital") || strings.Contains(s, "cicc"):
		return "cicc"
	case strings.Contains(s, "citic"):
		return "citic"
	case strings.Contains(s, "morgan stanley"):
		return "morgan_stanley"
	case strings.Contains(s, "goldman"):
		return "goldman_sachs"
	case strings.Contains(s, "j.p. morgan") || strings.Contains(s, "jp morgan") || strings.Contains(s, "j p morgan"):
		return "jpmorgan"
	case strings.Contains(s, "merrill") || strings.Contains(s, "bank of america"):
		return "bofa_merrill"
	case strings.Contains(s, "ubs"):
		return "ubs"
	case strings.Contains(s, "citigroup") || strings.Contains(s, "citi"):
		return "citi"
	case strings.Contains(s, "hsbc"):
		return "hsbc"
	case strings.Contains(s, "deutsche"):
		return "deutsche"
	case strings.Contains(s, "bnp"):
		return "bnp"
	case strings.Contains(s, "dbs"):
		return "dbs"
	case strings.Contains(s, "sinolink"):
		return "sinolink"
	case strings.Contains(s, "huatai"):
		return "huatai"
	case strings.Contains(s, "haitong"):
		return "haitong"
	case strings.Contains(s, "guotai"):
		return "guotai_junan"
	case strings.Contains(s, "ccb"):
		return "ccb"
	case strings.Contains(s, "cmb") || strings.Contains(s, "china merchants"):
		return "cmb"
	case strings.Contains(s, "china securities"):
		return "china_securities"
	case strings.Contains(s, "shenwan"):
		return "shenwan"
	case strings.Contains(s, "ping an"):
		return "ping_an"
	case strings.Contains(s, "gf capital") || strings.Contains(s, "gf securities"):
		return "gf"
	case strings.Contains(s, "abci"):
		return "abci"
	case strings.Contains(s, "bocom"):
		return "bocom"
	}
	replacer := strings.NewReplacer(".", " ", ",", " ", "(", " ", ")", " ", "-", " ")
	fields := strings.Fields(replacer.Replace(s))
	return strings.Join(fields, "_")
}

func SponsorBaseScore(canonicalName string, fallback float64) float64 {
	switch canonicalName {
	case "cicc", "citic", "morgan_stanley", "goldman_sachs", "jpmorgan", "bofa_merrill", "ubs", "citi", "hsbc", "deutsche", "bnp":
		return 0.85
	case "huatai", "haitong", "guotai_junan", "ccb", "gf", "ping_an", "bocom":
		return 0.70
	case "dbs", "cmb", "china_securities", "shenwan", "abci":
		return 0.60
	case "sinolink":
		return 0.50
	default:
		if fallback > 0 {
			return fallback
		}
		return 0.50
	}
}
