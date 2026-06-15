package hkipo

import (
	"math"
	"sort"
	"strconv"
	"strings"

	"quantsaas/internal/quant"
)

type scoreBreakdown struct {
	ApplicationAmountHKD              float64
	CashRequiredHKD                   float64
	ExecutionMode                     string
	ExpectedAllocationHKD             float64
	ExpectedAllocatedLots             float64
	ExpectedGrossHKD                  float64
	FinancingCostHKD                  float64
	AllocationCostHKD                 float64
	FixedFeeHKD                       float64
	TailRiskCostHKD                   float64
	ExpectedReturnPct                 float64
	PredictedReturnP05                float64
	PredictedReturnP50                float64
	PredictedReturnP95                float64
	AllocationRate                    float64
	OneLotSuccessRate                 float64
	GuaranteedOneLotLots              int
	GuaranteedOneLotAmountHKD         float64
	GuaranteedOneLotSource            string
	GuaranteedOneLotReason            string
	LotsToGuaranteedOneLot            int
	BaseAllocationRate                float64
	OneLotAnchoredRate                float64
	FinalAllocationRate               float64
	AllocationSource                  string
	AllocationConfidence              string
	AllocationReason                  string
	CalibratedAllocationRate          float64
	CalibrationBucket                 string
	CalibrationSampleCount            int
	CalibrationShrinkageWeight        float64
	EmpiricalAllocationRate           float64
	RuleAllocationRate                float64
	AllocationGroup                   string
	AllocationRegime                  string
	PublicFinalPct                    float64
	EffectiveBHeadLots                int
	EffectiveBHeadAmountHKD           float64
	BPositionRatio                    float64
	BLogPosition                      float64
	BRankPct                          float64
	BAmountLog                        float64
	PublicFinalPctSource              string
	DemandBucket                      string
	DemandBucketSource                string
	DemandBucketP25                   float64
	DemandBucketP60                   float64
	DemandBucketP85                   float64
	BucketSelectedModel               string
	BucketSelectorReason              string
	BucketSelectorSampleCount         int
	BucketSelectorTrainProfitErrorHKD float64
	BucketSelectorTrainClippedMAPE    float64
	BucketSelectorTrainMAE            float64
	TopHeadLotsCap                    int
	TopHeadAmountHKD                  float64
	AllocationLadderStructure         AllocationLadderStructure
	LossProbability                   float64
	ExpectedNetHKD                    float64
	ExpectedNetProfitP05              float64
	ExpectedNetProfitP50              float64
	ExpectedNetProfitP95              float64
	ExpectedNetPct                    float64
	ExpectedCashROI                   float64
	Score                             float64
	CostPct                           float64
	VariableCostPct                   float64
	ReturnScore                       float64
	DemandScore                       float64
	QualityScore                      float64
	MarketScore                       float64
	Leverage                          float64
}

type optimizerOption struct {
	Intent     SubscriptionIntent
	CostUnits  int
	OptionRank int
}

const optimizerCashUnitHKD = 1000.0

type optimizerState struct {
	ExpectedNetHKD      float64
	CashUsedHKD         float64
	Choices             []int
	FundingWindowActive bool
	FundingSlotDays     []int64
	FundingUsedUnits    []int
}

type ReturnPrediction struct {
	ModelKind         string   `json:"model_kind,omitempty"`
	Source            string   `json:"source,omitempty"`
	ReturnScore       float64  `json:"return_score"`
	ExpectedReturnPct float64  `json:"expected_return_pct"`
	LossProbability   float64  `json:"loss_probability"`
	FeatureNames      []string `json:"feature_names,omitempty"`
	Candidate         string   `json:"candidate,omitempty"`
	GeneratedAt       int64    `json:"generated_at,omitempty"`
}

type ReturnPredictionEntrypoint struct {
	EntryPoint   string   `json:"entry_point"`
	Source       string   `json:"source"`
	FeatureNames []string `json:"feature_names,omitempty"`
	LeakageRisk  string   `json:"leakage_risk"`
	LiveSafe     bool     `json:"live_safe"`
}

func rankCandidates(input Input, config ModelConfig) []SubscriptionIntent {
	if input.AvailableCashHKD <= 0 || len(input.Candidates) == 0 {
		return nil
	}

	cashBudget := input.AvailableCashHKD
	if input.MaxOpenNotionalHKD > 0 && input.MaxOpenNotionalHKD < cashBudget {
		cashBudget = input.MaxOpenNotionalHKD
	}

	eligibleCount := 0
	for _, candidate := range input.Candidates {
		if boardLotAmount(candidate) > 0 {
			eligibleCount++
		}
	}
	if eligibleCount == 0 {
		return nil
	}
	if config.ApplicationPolicy != ApplicationPolicyAll {
		return rankCandidatesByExpectedReturn(input.Candidates, cashBudget, config)
	}

	baseCashReserve := cashBudget / float64(eligibleCount)
	intents := make([]SubscriptionIntent, 0, len(input.Candidates))
	for _, candidate := range input.Candidates {
		breakdown := scoreCandidateWithCashReserve(candidate, baseCashReserve, config)
		intent := intentFromBreakdown(candidate, breakdown, config)
		attachLadderEvaluations(&intent, candidate, baseCashReserve, config, false)
		if intent.Metadata != nil {
			intent.Metadata["base_cash_reserve_hkd"] = roundHKD(baseCashReserve)
			intent.Metadata["conflict_count"] = eligibleCount
		}
		intents = append(intents, intent)
	}
	return intents
}

func PredictReturnFromCandidateFeatures(candidate CandidateSnapshot, params Params) ReturnPrediction {
	config := clampConfig(params.Config)
	candidate = applyModelFeatureDefaults(candidate, config)
	demand := demandScore(candidate)
	quality := qualityScore(candidate)
	market := marketScore(candidate)
	valuation := valuationScore(candidate)
	returnScore, expectedReturnPct := expectedReturn(candidate, config, demand, quality, market, valuation)
	return ReturnPrediction{
		ModelKind:         config.ModelKind,
		Source:            returnPredictionSource(config),
		ReturnScore:       returnScore,
		ExpectedReturnPct: expectedReturnPct,
		LossProbability:   lossProbability(candidate, config, returnScore, expectedReturnPct),
		FeatureNames:      returnPredictionFeatureNames(config),
	}
}

func InspectReturnPredictionModel(params Params) ReturnPredictionEntrypoint {
	config := clampConfig(params.Config)
	return ReturnPredictionEntrypoint{
		EntryPoint:   "Step -> scoreCandidate -> expectedReturn",
		Source:       returnPredictionSource(config),
		FeatureNames: returnPredictionFeatureNames(config),
		LeakageRisk:  returnPredictionLeakageRisk(config),
		LiveSafe:     returnPredictionLiveSafe(config),
	}
}

func EstimateAllocationForCandidate(candidate CandidateSnapshot, applicationAmountHKD float64) AllocationResult {
	return EstimateAllocation(allocationInputFromCandidate(candidate, applicationAmountHKD))
}

func rankCandidatesByExpectedReturn(candidates []CandidateSnapshot, cashBudget float64, config ModelConfig) []SubscriptionIntent {
	if isR48ReturnModel(config) {
		return rankCandidatesByR48ExpectedReturn(candidates, cashBudget, config)
	}
	if isR44ReturnModel(config) {
		return rankCandidatesByR44ExpectedReturn(candidates, cashBudget, config)
	}
	optionsByCandidate := make([][]optimizerOption, len(candidates))
	intents := make([]SubscriptionIntent, len(candidates))
	for i, candidate := range candidates {
		options, fallback := optimizerOptionsForCandidate(i, candidate, cashBudget, config)
		optionsByCandidate[i] = options
		intents[i] = fallback
	}

	state := optimizeCandidateOptionsForCandidates(candidates, optionsByCandidate, cashBudget, config)
	for i, options := range optionsByCandidate {
		choice := -1
		if i < len(state.Choices) {
			choice = state.Choices[i]
		}
		if choice < 0 || choice >= len(options) {
			markOptimizerSkip(&intents[i], state, cashBudget, len(options))
			attachLadderEvaluations(&intents[i], candidates[i], cashBudget, config, false)
			continue
		}
		intent := options[choice].Intent
		if intent.Metadata != nil {
			writeOptimizerMetadata(intent.Metadata, state, cashBudget, len(options), true)
			intent.Metadata["optimizer_option_rank"] = options[choice].OptionRank
		}
		attachLadderEvaluations(&intent, candidates[i], cashBudget, config, true)
		intents[i] = intent
	}
	return intents
}

func rankCandidatesByR44ExpectedReturn(candidates []CandidateSnapshot, cashBudget float64, config ModelConfig) []SubscriptionIntent {
	optionsByCandidate := make([][]optimizerOption, len(candidates))
	intents := make([]SubscriptionIntent, len(candidates))
	baseReturns := make([]float64, len(candidates))
	baseRankEVs := make([]float64, len(candidates))
	for i, candidate := range candidates {
		options, fallback := optimizerOptionsForCandidate(i, candidate, cashBudget, config)
		optionsByCandidate[i] = options
		intents[i] = fallback
		baseReturns[i] = fallback.ExpectedReturnPct
		baseRankEVs[i] = fallback.ExpectedGrossHKD
		bestNet := fallback.ExpectedNetHKD
		for _, option := range options {
			if option.Intent.ExpectedNetHKD > bestNet {
				bestNet = option.Intent.ExpectedNetHKD
				baseReturns[i] = option.Intent.ExpectedReturnPct
				baseRankEVs[i] = option.Intent.ExpectedGrossHKD
			}
		}
	}

	baseRanks := rankFloatIndexesDesc(baseRankEVs)
	k := int(math.Ceil(float64(len(candidates)) * 0.30))
	if k < 1 {
		k = 1
	}

	r41ScoreReturns := make([]float64, len(candidates))
	r41EVs := make([]float64, len(candidates))
	for i, candidate := range candidates {
		r41 := r44RuntimeR41Score(candidate, candidates, baseReturns[i], baseRanks[i], k)
		r41 = applyHAPremiumRuntimeScoreConstraint(candidate, r41)
		r41ScoreReturns[i] = r41.ScoreReturn
		r41EVs[i] = r41.ScoreReturn * r44BestExpectedAllocationHKD(optionsByCandidate[i], intents[i])
		r44ApplyRuntimeScoreToIntent(&intents[i], candidate, r41, false)
		for optionIndex := range optionsByCandidate[i] {
			r44ApplyRuntimeScoreToOption(&optionsByCandidate[i][optionIndex], candidate, r41)
		}
	}
	ranks := rankFloatIndexesDesc(r41EVs)
	for i, candidate := range candidates {
		if !r44RuntimeVeto(candidate, r41EVs[i], ranks[i], k) {
			continue
		}
		optionsByCandidate[i] = nil
		intents[i] = r44VetoIntent(intents[i], candidate, r41EVs[i], ranks[i])
	}

	state := optimizeCandidateOptionsForCandidates(candidates, optionsByCandidate, cashBudget, config)
	for i, options := range optionsByCandidate {
		choice := -1
		if i < len(state.Choices) {
			choice = state.Choices[i]
		}
		if choice < 0 || choice >= len(options) {
			markOptimizerSkip(&intents[i], state, cashBudget, len(options))
			attachLadderEvaluations(&intents[i], candidates[i], cashBudget, config, false)
			continue
		}
		intent := options[choice].Intent
		if intent.Metadata != nil {
			writeOptimizerMetadata(intent.Metadata, state, cashBudget, len(options), true)
			intent.Metadata["optimizer_option_rank"] = options[choice].OptionRank
			intent.Metadata["return_r44_sidecar_rank"] = ranks[i]
			intent.Metadata["return_r44_sidecar_active"] = false
			intent.Metadata["return_r44_r41_score_return"] = r41ScoreReturns[i]
		}
		attachLadderEvaluations(&intent, candidates[i], cashBudget, config, true)
		intents[i] = intent
	}
	return intents
}

func rankCandidatesByR48ExpectedReturn(candidates []CandidateSnapshot, cashBudget float64, config ModelConfig) []SubscriptionIntent {
	optionsByCandidate := make([][]optimizerOption, len(candidates))
	intents := make([]SubscriptionIntent, len(candidates))
	baseReturns := make([]float64, len(candidates))
	baseRankEVs := make([]float64, len(candidates))
	for i, candidate := range candidates {
		options, fallback := optimizerOptionsForCandidate(i, candidate, cashBudget, config)
		optionsByCandidate[i] = options
		intents[i] = fallback
		baseReturns[i] = fallback.ExpectedReturnPct
		baseRankEVs[i] = fallback.ExpectedGrossHKD
		bestNet := fallback.ExpectedNetHKD
		for _, option := range options {
			if option.Intent.ExpectedNetHKD > bestNet {
				bestNet = option.Intent.ExpectedNetHKD
				baseReturns[i] = option.Intent.ExpectedReturnPct
				baseRankEVs[i] = option.Intent.ExpectedGrossHKD
			}
		}
	}

	baseRanks := rankFloatIndexesDesc(baseRankEVs)
	r48ScoreReturns := make([]float64, len(candidates))
	for i, candidate := range candidates {
		score := r48RuntimeScoreForCandidate(candidate, candidates, baseReturns[i])
		score.Score = applyHAPremiumRuntimeScoreConstraint(candidate, score.Score)
		r48ScoreReturns[i] = score.Score.ScoreReturn
		r48ApplyRuntimeScoreToIntent(&intents[i], candidate, score, false)
		for optionIndex := range optionsByCandidate[i] {
			r48ApplyRuntimeScoreToOption(&optionsByCandidate[i][optionIndex], candidate, score)
		}
	}
	r48EVs := make([]float64, len(candidates))
	for i := range candidates {
		r48EVs[i] = r48ScoreReturns[i] * r44BestExpectedAllocationHKD(optionsByCandidate[i], intents[i])
	}
	ranks := rankFloatIndexesDesc(r48EVs)

	state := optimizeCandidateOptionsForCandidates(candidates, optionsByCandidate, cashBudget, config)
	for i, options := range optionsByCandidate {
		choice := -1
		if i < len(state.Choices) {
			choice = state.Choices[i]
		}
		if choice < 0 || choice >= len(options) {
			markOptimizerSkip(&intents[i], state, cashBudget, len(options))
			attachLadderEvaluations(&intents[i], candidates[i], cashBudget, config, false)
			continue
		}
		intent := options[choice].Intent
		if intent.Metadata != nil {
			writeOptimizerMetadata(intent.Metadata, state, cashBudget, len(options), true)
			intent.Metadata["optimizer_option_rank"] = options[choice].OptionRank
			intent.Metadata["return_r48_runtime_rank"] = ranks[i]
			intent.Metadata["return_r48_base_rank"] = baseRanks[i]
			intent.Metadata["return_r48_score_return"] = r48ScoreReturns[i]
		}
		attachLadderEvaluations(&intent, candidates[i], cashBudget, config, true)
		intents[i] = intent
	}
	return intents
}

func optimizerOptionsForCandidate(index int, candidate CandidateSnapshot, cashBudget float64, config ModelConfig) ([]optimizerOption, SubscriptionIntent) {
	lots := optimizerLotOptions(candidate, cashBudget, config)
	options := make([]optimizerOption, 0, len(lots))
	var fallback SubscriptionIntent
	fallbackSet := false
	for optionRank, lotCount := range lots {
		applicationAmount := boardLotAmount(candidate) * float64(lotCount)
		breakdown := scoreCandidateAtApplicationAmount(candidate, applicationAmount, config)
		intent := intentFromBreakdown(candidate, breakdown, config)
		if intent.Metadata != nil {
			intent.Metadata["allocation_mode"] = "knapsack_optimizer"
			intent.Metadata["optimizer_candidate_index"] = index
			intent.Metadata["optimizer_option_rank"] = optionRank + 1
			intent.Metadata["optimizer_cash_budget_hkd"] = roundHKD(cashBudget)
		}
		if !fallbackSet || betterOptimizerFallback(intent, fallback) {
			fallback = intent
			fallbackSet = true
		}
		if intent.Action != ActionSubscribe || intent.ExpectedNetHKD <= 0 {
			continue
		}
		if intent.CashRequiredHKD > cashBudget+0.01 {
			continue
		}
		options = append(options, optimizerOption{
			Intent:     intent,
			CostUnits:  optimizerCostUnits(intent.CashRequiredHKD),
			OptionRank: optionRank + 1,
		})
	}
	if !fallbackSet {
		breakdown := scoreCandidateWithCashReserve(candidate, cashBudget, config)
		fallback = intentFromBreakdown(candidate, breakdown, config)
		if fallback.Metadata != nil {
			fallback.Metadata["allocation_mode"] = "knapsack_optimizer"
			fallback.Metadata["optimizer_candidate_index"] = index
			fallback.Metadata["optimizer_cash_budget_hkd"] = roundHKD(cashBudget)
		}
	}
	fallback.Action = ActionSkip
	if fallback.ExpectedNetHKD <= 0 {
		fallback.Reason = "negative_ev"
	} else if fallback.Reason == "" || fallback.Reason == "positive_expected_value" {
		fallback.Reason = "optimizer_not_selected"
	}
	return options, fallback
}

func optimizeCandidateOptions(optionsByCandidate [][]optimizerOption, cashBudget float64) optimizerState {
	budgetUnits := optimizerBudgetUnits(cashBudget)
	if budgetUnits <= 0 {
		return optimizerState{Choices: makeSkipChoices(len(optionsByCandidate))}
	}
	states := map[int]optimizerState{
		0: {Choices: makeSkipChoices(len(optionsByCandidate))},
	}
	for candidateIndex, options := range optionsByCandidate {
		next := make(map[int]optimizerState, len(states)*(len(options)+1))
		for units, state := range states {
			skip := cloneOptimizerState(state)
			skip.Choices[candidateIndex] = -1
			keepBestOptimizerState(next, units, skip)
			for optionIndex, option := range options {
				newUnits := units + option.CostUnits
				if newUnits > budgetUnits {
					continue
				}
				candidate := cloneOptimizerState(state)
				candidate.Choices[candidateIndex] = optionIndex
				candidate.ExpectedNetHKD += option.Intent.ExpectedNetHKD
				candidate.CashUsedHKD += option.Intent.CashRequiredHKD
				keepBestOptimizerState(next, newUnits, candidate)
			}
		}
		states = pruneOptimizerStates(next)
	}
	best := optimizerState{Choices: makeSkipChoices(len(optionsByCandidate))}
	bestSet := false
	for _, state := range states {
		if !bestSet || betterOptimizerState(state, best) {
			best = state
			bestSet = true
		}
	}
	return best
}

func optimizeCandidateOptionsForCandidates(candidates []CandidateSnapshot, optionsByCandidate [][]optimizerOption, cashBudget float64, config ModelConfig) optimizerState {
	if state, ok := optimizeCandidateOptionsByFundingWindow(candidates, optionsByCandidate, cashBudget, config); ok {
		return state
	}
	return optimizeCandidateOptions(optionsByCandidate, cashBudget)
}

func optimizeCandidateOptionsByFundingWindow(candidates []CandidateSnapshot, optionsByCandidate [][]optimizerOption, cashBudget float64, config ModelConfig) (optimizerState, bool) {
	slots, ok := fundingWindowSlotDays(candidates, optionsByCandidate, config)
	if !ok {
		return optimizerState{}, false
	}
	budgetUnits := optimizerBudgetUnits(cashBudget)
	if budgetUnits <= 0 {
		return optimizerState{Choices: makeSkipChoices(len(optionsByCandidate)), FundingWindowActive: true, FundingSlotDays: slots}, true
	}
	zeroUnits := make([]int, len(slots))
	states := map[string]optimizerState{
		fundingUnitsKey(zeroUnits): {
			Choices:             makeSkipChoices(len(optionsByCandidate)),
			FundingWindowActive: true,
			FundingSlotDays:     slots,
			FundingUsedUnits:    zeroUnits,
		},
	}
	for candidateIndex, options := range optionsByCandidate {
		next := make(map[string]optimizerState, len(states)*(len(options)+1))
		for _, state := range states {
			skip := cloneOptimizerState(state)
			skip.Choices[candidateIndex] = -1
			keepBestFundingWindowState(next, skip)
			for optionIndex, option := range options {
				optionUnits, ok := fundingWindowOptionUnits(candidates[candidateIndex], option, slots, config)
				if !ok {
					return optimizerState{}, false
				}
				usedUnits, fits := addFundingUnits(state.FundingUsedUnits, optionUnits, budgetUnits)
				if !fits {
					continue
				}
				candidate := cloneOptimizerState(state)
				candidate.Choices[candidateIndex] = optionIndex
				candidate.ExpectedNetHKD += option.Intent.ExpectedNetHKD
				candidate.FundingUsedUnits = usedUnits
				candidate.CashUsedHKD = float64(maxFundingUnits(usedUnits)) * optimizerCashUnitHKD
				keepBestFundingWindowState(next, candidate)
			}
		}
		states = pruneFundingWindowStates(next)
	}
	best := optimizerState{
		Choices:             makeSkipChoices(len(optionsByCandidate)),
		FundingWindowActive: true,
		FundingSlotDays:     slots,
		FundingUsedUnits:    zeroUnits,
	}
	bestSet := false
	for _, state := range states {
		if !bestSet || betterOptimizerState(state, best) {
			best = state
			bestSet = true
		}
	}
	return best, true
}

func pruneOptimizerStates(states map[int]optimizerState) map[int]optimizerState {
	keys := make([]int, 0, len(states))
	for units := range states {
		keys = append(keys, units)
	}
	sort.Ints(keys)
	pruned := make(map[int]optimizerState, len(states))
	bestNet := math.Inf(-1)
	for _, units := range keys {
		state := states[units]
		if state.ExpectedNetHKD <= bestNet+1e-9 {
			continue
		}
		pruned[units] = state
		bestNet = state.ExpectedNetHKD
	}
	return pruned
}

func fundingWindowSlotDays(candidates []CandidateSnapshot, optionsByCandidate [][]optimizerOption, config ModelConfig) ([]int64, bool) {
	if config.FundingWindowMaxGapDays <= 0 || len(candidates) == 0 {
		return nil, false
	}
	closeDays := make([]int64, 0, len(candidates))
	closeSeen := map[int64]bool{}
	var minDay int64
	var maxDay int64
	activeCandidates := 0
	for i, candidate := range candidates {
		if i >= len(optionsByCandidate) || len(optionsByCandidate[i]) == 0 {
			continue
		}
		closeDay, releaseDay, ok := candidateFundingWindowDays(candidate, config)
		if !ok {
			return nil, false
		}
		activeCandidates++
		if !closeSeen[closeDay] {
			closeDays = append(closeDays, closeDay)
			closeSeen[closeDay] = true
		}
		if minDay == 0 || closeDay < minDay {
			minDay = closeDay
		}
		if releaseDay > maxDay {
			maxDay = releaseDay
		}
	}
	if activeCandidates == 0 || len(closeDays) < 2 {
		return nil, false
	}
	sort.Slice(closeDays, func(i, j int) bool { return closeDays[i] < closeDays[j] })
	maxGap := int64(config.FundingWindowMaxGapDays)
	for i := 1; i < len(closeDays); i++ {
		if closeDays[i]-closeDays[i-1] > maxGap {
			return nil, false
		}
	}
	if minDay == 0 || maxDay < minDay || maxDay-minDay > 31 {
		return nil, false
	}
	slots := make([]int64, 0, maxDay-minDay+1)
	for day := minDay; day <= maxDay; day++ {
		slots = append(slots, day)
	}
	return slots, true
}

func candidateFundingWindowDays(candidate CandidateSnapshot, config ModelConfig) (int64, int64, bool) {
	if candidate.DecisionMS <= 0 {
		return 0, 0, false
	}
	closeDay := fundingDay(candidate.DecisionMS)
	releaseMS := candidate.CashReleaseMS
	if releaseMS <= 0 {
		if candidate.DaysLocked > 0 {
			releaseMS = candidate.DecisionMS + int64(candidate.DaysLocked)*millisecondsPerDay
		} else if candidate.ListingMS > 0 {
			releaseMS = candidate.ListingMS
		} else {
			releaseMS = candidate.DecisionMS + int64(config.DefaultDaysLocked)*millisecondsPerDay
		}
	}
	releaseDay := fundingDay(releaseMS)
	if releaseDay < closeDay {
		releaseDay = closeDay
	}
	return closeDay, releaseDay, true
}

func fundingDay(ms int64) int64 {
	if ms <= 0 {
		return 0
	}
	return ms / millisecondsPerDay
}

func fundingWindowOptionUnits(candidate CandidateSnapshot, option optimizerOption, slots []int64, config ModelConfig) ([]int, bool) {
	closeDay, releaseDay, ok := candidateFundingWindowDays(candidate, config)
	if !ok {
		return nil, false
	}
	costUnits := option.CostUnits
	if costUnits <= 0 {
		costUnits = optimizerCostUnits(option.Intent.CashRequiredHKD)
	}
	units := make([]int, len(slots))
	for i, day := range slots {
		if day >= closeDay && day <= releaseDay {
			units[i] = costUnits
		}
	}
	return units, true
}

func addFundingUnits(left, right []int, budgetUnits int) ([]int, bool) {
	if len(left) != len(right) {
		return nil, false
	}
	out := make([]int, len(left))
	for i := range left {
		out[i] = left[i] + right[i]
		if out[i] > budgetUnits {
			return nil, false
		}
	}
	return out, true
}

func keepBestFundingWindowState(states map[string]optimizerState, candidate optimizerState) {
	key := fundingUnitsKey(candidate.FundingUsedUnits)
	incumbent, ok := states[key]
	if !ok || betterOptimizerState(candidate, incumbent) {
		states[key] = candidate
	}
}

func pruneFundingWindowStates(states map[string]optimizerState) map[string]optimizerState {
	values := make([]optimizerState, 0, len(states))
	for _, state := range states {
		values = append(values, state)
	}
	pruned := make(map[string]optimizerState, len(values))
	for i, candidate := range values {
		dominated := false
		for j, challenger := range values {
			if i == j {
				continue
			}
			if fundingWindowStateDominates(challenger, candidate) {
				dominated = true
				break
			}
		}
		if !dominated {
			keepBestFundingWindowState(pruned, candidate)
		}
	}
	return pruned
}

func fundingWindowStateDominates(candidate, incumbent optimizerState) bool {
	if candidate.ExpectedNetHKD+1e-9 < incumbent.ExpectedNetHKD {
		return false
	}
	if len(candidate.FundingUsedUnits) != len(incumbent.FundingUsedUnits) {
		return false
	}
	for i := range candidate.FundingUsedUnits {
		if candidate.FundingUsedUnits[i] > incumbent.FundingUsedUnits[i] {
			return false
		}
	}
	return candidate.ExpectedNetHKD > incumbent.ExpectedNetHKD+1e-9 || candidate.CashUsedHKD <= incumbent.CashUsedHKD+1e-9
}

func fundingUnitsKey(units []int) string {
	var b strings.Builder
	for i, unit := range units {
		if i > 0 {
			b.WriteByte(',')
		}
		b.WriteString(strconv.Itoa(unit))
	}
	return b.String()
}

func maxFundingUnits(units []int) int {
	maxUnits := 0
	for _, unit := range units {
		if unit > maxUnits {
			maxUnits = unit
		}
	}
	return maxUnits
}

func optimizerLotOptions(candidate CandidateSnapshot, cashBudget float64, config ModelConfig) []int {
	maxLots := maxApplicationLotsForCash(candidate, cashBudget, config)
	if maxLots < config.MinApplicationLots {
		return nil
	}
	if len(candidate.ApplicationLotTiers) > 0 {
		return eligiblePublishedLotTiers(candidate.ApplicationLotTiers, candidate.ApplicationLotTiersSource, maxLots, config)
	}
	return generatedLotTiers(maxLots, config.MinApplicationLots)
}

func maxApplicationLotsForCash(candidate CandidateSnapshot, cashBudget float64, config ModelConfig) int {
	lotAmount := boardLotAmount(candidate)
	if lotAmount <= 0 || cashBudget <= fixedApplicationFeeHKD(config) {
		return 0
	}
	capAmount := (cashBudget - fixedApplicationFeeHKD(config)) * financingLeverage(config)
	if config.MaxApplicationHKD > 0 {
		capAmount = math.Min(capAmount, config.MaxApplicationHKD)
	}
	maxLots := int(capAmount / lotAmount)
	if config.MaxApplicationLots > 0 && config.MaxApplicationLots < maxLots {
		maxLots = config.MaxApplicationLots
	}
	if topHeadLots := topHeadLotsCapForCandidate(candidate); topHeadLots > 0 && topHeadLots < maxLots {
		maxLots = topHeadLots
	}
	return maxLots
}

func eligiblePublishedLotTiers(tiers []int, source string, maxLots int, config ModelConfig) []int {
	normalized := NormalizeApplicationLotTiersWithSource(tiers, source)
	out := make([]int, 0, len(normalized))
	for _, lots := range normalized {
		if lots < config.MinApplicationLots || lots > maxLots {
			continue
		}
		if config.MaxApplicationLots > 0 && lots > config.MaxApplicationLots {
			continue
		}
		out = append(out, lots)
	}
	return out
}

func NormalizeApplicationLotTiers(tiers []int) []int {
	return NormalizeApplicationLotTiersWithSource(tiers, "")
}

func NormalizeApplicationLotTiersWithSource(tiers []int, source string) []int {
	if len(tiers) == 0 {
		return nil
	}
	seen := map[int]bool{}
	for _, lots := range tiers {
		if lots <= 0 {
			continue
		}
		seen[lots] = true
	}
	out := make([]int, 0, len(seen))
	preservePublishedHalfThousands := preservesPublishedHalfThousandTiers(source)
	for lots := range seen {
		if !preservePublishedHalfThousands && syntheticHalfThousandBGroupTier(lots, seen) {
			continue
		}
		out = append(out, lots)
	}
	sort.Ints(out)
	return out
}

func preservesPublishedHalfThousandTiers(source string) bool {
	switch strings.ToLower(strings.TrimSpace(source)) {
	case ApplicationLotTiersSourceHKEXProspectus,
		ApplicationLotTiersSourceDuetopia,
		ApplicationLotTiersSourceOfficialProspectus,
		ApplicationLotTiersSourceOfficialAllotment,
		ApplicationLotTiersSourceManualImport:
		return true
	default:
		return false
	}
}

func syntheticHalfThousandBGroupTier(lots int, seen map[int]bool) bool {
	if lots < 1500 || lots%1000 != 500 {
		return false
	}
	return seen[lots-500] && seen[lots+500]
}

func generatedLotTiers(maxLots, minLots int) []int {
	if maxLots < minLots {
		return nil
	}
	seen := map[int]bool{}
	add := func(lots int) {
		if lots < minLots {
			lots = minLots
		}
		if lots > maxLots {
			lots = maxLots
		}
		seen[lots] = true
	}
	add(minLots)
	add(maxLots)
	for _, ratio := range []float64{0.05, 0.10, 0.20, 0.33, 0.50, 0.67, 0.80} {
		add(int(math.Floor(float64(maxLots) * ratio)))
	}
	for base := 1; base <= maxLots; base *= 10 {
		add(base)
		add(2 * base)
		add(5 * base)
		if base > maxLots/10 {
			break
		}
	}
	out := make([]int, 0, len(seen))
	for lots := range seen {
		out = append(out, lots)
	}
	sort.Ints(out)
	return out
}

func optimizerCostUnits(cashRequiredHKD float64) int {
	if cashRequiredHKD <= 0 {
		return 0
	}
	return int(math.Ceil((cashRequiredHKD - 1e-9) / optimizerCashUnitHKD))
}

func optimizerBudgetUnits(cashBudgetHKD float64) int {
	if cashBudgetHKD <= 0 {
		return 0
	}
	return int(math.Floor(cashBudgetHKD / optimizerCashUnitHKD))
}

func rankFloatIndexesDesc(values []float64) map[int]int {
	indexes := make([]int, len(values))
	for i := range values {
		indexes[i] = i
	}
	sort.SliceStable(indexes, func(i, j int) bool {
		return values[indexes[i]] > values[indexes[j]]
	})
	ranks := make(map[int]int, len(values))
	for rank, index := range indexes {
		ranks[index] = rank + 1
	}
	return ranks
}

func makeSkipChoices(count int) []int {
	choices := make([]int, count)
	for i := range choices {
		choices[i] = -1
	}
	return choices
}

func cloneOptimizerState(state optimizerState) optimizerState {
	choices := make([]int, len(state.Choices))
	copy(choices, state.Choices)
	state.Choices = choices
	if len(state.FundingSlotDays) > 0 {
		fundingSlotDays := make([]int64, len(state.FundingSlotDays))
		copy(fundingSlotDays, state.FundingSlotDays)
		state.FundingSlotDays = fundingSlotDays
	}
	if len(state.FundingUsedUnits) > 0 {
		fundingUsedUnits := make([]int, len(state.FundingUsedUnits))
		copy(fundingUsedUnits, state.FundingUsedUnits)
		state.FundingUsedUnits = fundingUsedUnits
	}
	return state
}

func keepBestOptimizerState(states map[int]optimizerState, units int, candidate optimizerState) {
	incumbent, ok := states[units]
	if !ok || betterOptimizerState(candidate, incumbent) {
		states[units] = candidate
	}
}

func betterOptimizerState(candidate, incumbent optimizerState) bool {
	if candidate.ExpectedNetHKD != incumbent.ExpectedNetHKD {
		return candidate.ExpectedNetHKD > incumbent.ExpectedNetHKD
	}
	return candidate.CashUsedHKD < incumbent.CashUsedHKD
}

func betterOptimizerFallback(candidate, incumbent SubscriptionIntent) bool {
	if candidate.ExpectedNetHKD != incumbent.ExpectedNetHKD {
		return candidate.ExpectedNetHKD > incumbent.ExpectedNetHKD
	}
	if candidate.ExpectedCashROI != incumbent.ExpectedCashROI {
		return candidate.ExpectedCashROI > incumbent.ExpectedCashROI
	}
	if candidate.ExpectedReturnPct != incumbent.ExpectedReturnPct {
		return candidate.ExpectedReturnPct > incumbent.ExpectedReturnPct
	}
	return candidate.ApplicationAmountHKD > incumbent.ApplicationAmountHKD
}

func writeOptimizerMetadata(metadata map[string]any, state optimizerState, cashBudget float64, optionCount int, selected bool) {
	metadata["allocation_mode"] = optimizerAllocationMode(state)
	metadata["optimizer_objective"] = optimizerObjective(state)
	metadata["optimizer_selected"] = selected
	metadata["optimizer_cash_budget_hkd"] = roundHKD(cashBudget)
	metadata["optimizer_cash_used_hkd"] = roundHKD(state.CashUsedHKD)
	metadata["optimizer_total_expected_net_hkd"] = roundHKD(state.ExpectedNetHKD)
	metadata["optimizer_option_count"] = optionCount
	if state.FundingWindowActive {
		metadata["funding_window_active"] = true
		metadata["funding_window_slot_count"] = len(state.FundingSlotDays)
		metadata["funding_window_max_used_units"] = maxFundingUnits(state.FundingUsedUnits)
		metadata["optimizer_peak_cash_used_hkd"] = roundHKD(state.CashUsedHKD)
	}
}

func optimizerAllocationMode(state optimizerState) string {
	if state.FundingWindowActive {
		return "funding_window_optimizer"
	}
	return "knapsack_optimizer"
}

func optimizerObjective(state optimizerState) string {
	if state.FundingWindowActive {
		return "max_expected_net_hkd_with_funding_window"
	}
	return "max_expected_net_hkd"
}

func markOptimizerSkip(intent *SubscriptionIntent, state optimizerState, cashBudget float64, optionCount int) {
	intent.Action = ActionSkip
	if intent.Reason == "r44_rank_score_sidecar_veto" {
		if intent.Metadata == nil {
			intent.Metadata = map[string]any{}
		}
		writeOptimizerMetadata(intent.Metadata, state, cashBudget, optionCount, false)
		return
	}
	if intent.ExpectedNetHKD <= 0 {
		intent.Reason = "negative_ev"
	} else if intent.Reason == "" || intent.Reason == "positive_expected_value" {
		intent.Reason = "optimizer_not_selected"
	}
	if intent.Metadata == nil {
		intent.Metadata = map[string]any{}
	}
	writeOptimizerMetadata(intent.Metadata, state, cashBudget, optionCount, false)
}

func r44VetoIntent(intent SubscriptionIntent, candidate CandidateSnapshot, originalEV float64, rank int) SubscriptionIntent {
	intent.Action = ActionSkip
	intent.Reason = "r44_rank_score_sidecar_veto"
	intent.ExpectedNetHKD = -0.01
	intent.ExpectedNetPct = 0
	intent.ExpectedCashROI = 0
	if intent.Metadata == nil {
		intent.Metadata = map[string]any{}
	}
	intent.Metadata["return_actual_model"] = "r44_rank_score_sidecar"
	intent.Metadata["return_model_version"] = ReturnModelVersionR44
	intent.Metadata["return_r44_sidecar_active"] = true
	intent.Metadata["return_r44_sidecar_rank"] = rank
	intent.Metadata["return_r44_sidecar_original_ev_hkd"] = roundHKD(originalEV)
	intent.Metadata["return_r44_sidecar_risk_score"] = r44RuntimeBreakRiskScore(candidate)
	intent.Metadata["return_r44_sidecar_tail_score"] = r44RuntimeTailRecoveryScore(candidate)
	return intent
}

type r44RuntimeScore struct {
	PredictedReturn float64
	ScoreReturn     float64
	BreakRisk       float64
	TailUpside      float64
	RankConfidence  float64
	Components      []string
}

type r48RuntimeScore struct {
	Score           r44RuntimeScore
	BaseScoreReturn float64
	Scale           float64
	ScaleSource     string
}

func r44ApplyRuntimeScoreToOption(option *optimizerOption, candidate CandidateSnapshot, score r44RuntimeScore) {
	r44ApplyRuntimeScoreToIntent(&option.Intent, candidate, score, true)
}

func r48ApplyRuntimeScoreToOption(option *optimizerOption, candidate CandidateSnapshot, score r48RuntimeScore) {
	r48ApplyRuntimeScoreToIntent(&option.Intent, candidate, score, true)
}

func r48ApplyRuntimeScoreToIntent(intent *SubscriptionIntent, candidate CandidateSnapshot, score r48RuntimeScore, candidateOption bool) {
	if intent == nil {
		return
	}
	expectedGrossHKD := intent.ExpectedAllocationHKD * score.Score.ScoreReturn
	costHKD := intent.FinancingCostHKD + intent.AllocationCostHKD + intent.FixedFeeHKD + intent.TailRiskCostHKD
	expectedNetHKD := expectedGrossHKD - costHKD
	intent.ExpectedReturnPct = score.Score.PredictedReturn
	intent.ExpectedGrossHKD = roundHKD(expectedGrossHKD)
	intent.ExpectedNetHKD = roundHKD(expectedNetHKD)
	if intent.ApplicationAmountHKD > 0 {
		intent.ExpectedNetPct = expectedNetHKD / intent.ApplicationAmountHKD
	}
	if intent.CashRequiredHKD > 0 {
		intent.ExpectedCashROI = expectedNetHKD / intent.CashRequiredHKD
		intent.Score = intent.ExpectedCashROI
	}
	if intent.Metadata == nil {
		intent.Metadata = map[string]any{}
	}
	intent.Metadata["return_actual_model"] = "r48_segment_scale_runtime"
	intent.Metadata["return_model_version"] = ReturnModelVersionR48
	intent.Metadata["return_r48_score_return"] = score.Score.ScoreReturn
	intent.Metadata["return_r48_predicted_return"] = score.Score.PredictedReturn
	intent.Metadata["return_r48_base_score_return"] = score.BaseScoreReturn
	intent.Metadata["return_r48_scale"] = score.Scale
	intent.Metadata["return_r48_scale_source"] = score.ScaleSource
	intent.Metadata["return_r48_break_risk_score"] = score.Score.BreakRisk
	intent.Metadata["return_r48_tail_upside_score"] = score.Score.TailUpside
	intent.Metadata["return_r48_rank_confidence"] = score.Score.RankConfidence
	intent.Metadata["return_r48_components"] = append([]string(nil), score.Score.Components...)
	intent.Metadata["return_r48_runtime_candidate_option"] = candidateOption
}

func r44ApplyRuntimeScoreToIntent(intent *SubscriptionIntent, candidate CandidateSnapshot, score r44RuntimeScore, candidateOption bool) {
	if intent == nil {
		return
	}
	score = applyHAPremiumRuntimeScoreConstraint(candidate, score)
	expectedGrossHKD := intent.ExpectedAllocationHKD * score.ScoreReturn
	costHKD := intent.FinancingCostHKD + intent.AllocationCostHKD + intent.FixedFeeHKD + intent.TailRiskCostHKD
	expectedNetHKD := expectedGrossHKD - costHKD
	intent.ExpectedReturnPct = score.PredictedReturn
	intent.ExpectedGrossHKD = roundHKD(expectedGrossHKD)
	intent.ExpectedNetHKD = roundHKD(expectedNetHKD)
	if intent.ApplicationAmountHKD > 0 {
		intent.ExpectedNetPct = expectedNetHKD / intent.ApplicationAmountHKD
	}
	if intent.CashRequiredHKD > 0 {
		intent.ExpectedCashROI = expectedNetHKD / intent.CashRequiredHKD
		intent.Score = intent.ExpectedCashROI
	}
	if intent.Metadata == nil {
		intent.Metadata = map[string]any{}
	}
	intent.Metadata["return_actual_model"] = "r44_sparse_gated_runtime"
	intent.Metadata["return_model_version"] = ReturnModelVersionR44
	intent.Metadata["return_r44_r41_score_return"] = score.ScoreReturn
	intent.Metadata["return_r44_predicted_return"] = score.PredictedReturn
	intent.Metadata["return_r44_break_risk_score"] = score.BreakRisk
	intent.Metadata["return_r44_tail_upside_score"] = score.TailUpside
	intent.Metadata["return_r44_rank_confidence"] = score.RankConfidence
	intent.Metadata["return_r44_components"] = append([]string(nil), score.Components...)
	intent.Metadata["return_r44_runtime_candidate_option"] = candidateOption
}

func r44BestExpectedAllocationHKD(options []optimizerOption, fallback SubscriptionIntent) float64 {
	bestNet := fallback.ExpectedNetHKD
	bestAllocation := fallback.ExpectedAllocationHKD
	for _, option := range options {
		if option.Intent.ExpectedNetHKD > bestNet {
			bestNet = option.Intent.ExpectedNetHKD
			bestAllocation = option.Intent.ExpectedAllocationHKD
		}
	}
	return bestAllocation
}

func BuildLadderEvaluations(candidate CandidateSnapshot, params Params, cashBudgetHKD float64, selectedLots int, selectedByOptimizer bool) []LadderEvaluation {
	return buildLadderEvaluations(candidate, cashBudgetHKD, clampConfig(params.Config), selectedLots, selectedLots > 0, selectedByOptimizer)
}

func attachLadderEvaluations(intent *SubscriptionIntent, candidate CandidateSnapshot, cashBudgetHKD float64, config ModelConfig, selectedByOptimizer bool) {
	if config.DisableLadderEvaluations {
		return
	}
	selectedLots := applicationLots(candidate, intent.ApplicationAmountHKD)
	intent.LadderEvaluations = buildLadderEvaluations(candidate, cashBudgetHKD, config, selectedLots, intent.Action == ActionSubscribe, selectedByOptimizer)
}

func buildLadderEvaluations(candidate CandidateSnapshot, cashBudgetHKD float64, config ModelConfig, selectedLots int, selectedByPlan, selectedByOptimizer bool) []LadderEvaluation {
	lots := ladderEvaluationLotOptions(candidate, cashBudgetHKD, config)
	if len(lots) == 0 {
		return nil
	}
	evaluations := make([]LadderEvaluation, 0, len(lots))
	previousNet := 0.0
	for _, lotCount := range lots {
		applicationAmount := boardLotAmount(candidate) * float64(lotCount)
		breakdown := scoreCandidateAtApplicationAmount(candidate, applicationAmount, config)
		selected := selectedByPlan && selectedLots == lotCount
		skipReason := ""
		if !selected {
			if breakdown.ExpectedNetHKD > 0 {
				skipReason = "optimizer_not_selected"
			} else {
				skipReason = "negative_ev"
			}
		}
		evaluation := LadderEvaluation{
			Lots:                              lotCount,
			ApplicationAmountHKD:              roundHKD(applicationAmount),
			CashRequiredHKD:                   roundHKD(breakdown.CashRequiredHKD),
			ExpectedAllocationRate:            breakdown.AllocationRate,
			ExpectedAllocatedAmountHKD:        roundHKD(breakdown.ExpectedAllocationHKD),
			ExpectedAllocatedLots:             breakdown.ExpectedAllocatedLots,
			OneLotSuccessRate:                 breakdown.OneLotSuccessRate,
			GuaranteedOneLotLots:              breakdown.GuaranteedOneLotLots,
			GuaranteedOneLotAmountHKD:         breakdown.GuaranteedOneLotAmountHKD,
			GuaranteedOneLotSource:            breakdown.GuaranteedOneLotSource,
			GuaranteedOneLotReason:            breakdown.GuaranteedOneLotReason,
			LotsToGuaranteedOneLot:            breakdown.LotsToGuaranteedOneLot,
			PredictedFirstDayReturn:           breakdown.ExpectedReturnPct,
			PredictedReturnP05:                breakdown.PredictedReturnP05,
			PredictedReturnP50:                breakdown.PredictedReturnP50,
			PredictedReturnP95:                breakdown.PredictedReturnP95,
			LossProbability:                   breakdown.LossProbability,
			GrossProfitHKD:                    breakdown.ExpectedGrossHKD,
			FixedFeeHKD:                       breakdown.FixedFeeHKD,
			TradingFeeHKD:                     breakdown.AllocationCostHKD,
			TailRiskCostHKD:                   breakdown.TailRiskCostHKD,
			FinancingCostHKD:                  0,
			ExpectedNetProfitHKD:              breakdown.ExpectedNetHKD,
			ExpectedNetProfitP05:              breakdown.ExpectedNetProfitP05,
			ExpectedNetProfitP50:              breakdown.ExpectedNetProfitP50,
			ExpectedNetProfitP95:              breakdown.ExpectedNetProfitP95,
			MarginalNetProfitHKD:              roundHKD(breakdown.ExpectedNetHKD - previousNet),
			SelectedByOptimizer:               selected && selectedByOptimizer,
			SkipReason:                        skipReason,
			AllocationSource:                  breakdown.AllocationSource,
			AllocationReason:                  breakdown.AllocationReason,
			AllocationConfidence:              breakdown.AllocationConfidence,
			CalibratedAllocationRate:          breakdown.CalibratedAllocationRate,
			CalibrationBucket:                 breakdown.CalibrationBucket,
			CalibrationSampleCount:            breakdown.CalibrationSampleCount,
			CalibrationShrinkageWeight:        breakdown.CalibrationShrinkageWeight,
			EmpiricalAllocationRate:           breakdown.EmpiricalAllocationRate,
			RuleAllocationRate:                breakdown.RuleAllocationRate,
			AllocationGroup:                   breakdown.AllocationGroup,
			AllocationRegime:                  breakdown.AllocationRegime,
			PublicFinalPct:                    breakdown.PublicFinalPct,
			EffectiveBHeadLots:                breakdown.EffectiveBHeadLots,
			EffectiveBHeadAmountHKD:           breakdown.EffectiveBHeadAmountHKD,
			BPositionRatio:                    breakdown.BPositionRatio,
			BLogPosition:                      breakdown.BLogPosition,
			BRankPct:                          breakdown.BRankPct,
			BAmountLog:                        breakdown.BAmountLog,
			PublicFinalPctSource:              breakdown.PublicFinalPctSource,
			DemandBucket:                      breakdown.DemandBucket,
			DemandBucketSource:                breakdown.DemandBucketSource,
			DemandBucketP25:                   breakdown.DemandBucketP25,
			DemandBucketP60:                   breakdown.DemandBucketP60,
			DemandBucketP85:                   breakdown.DemandBucketP85,
			BucketSelectedModel:               breakdown.BucketSelectedModel,
			BucketSelectorReason:              breakdown.BucketSelectorReason,
			BucketSelectorSampleCount:         breakdown.BucketSelectorSampleCount,
			BucketSelectorTrainProfitErrorHKD: breakdown.BucketSelectorTrainProfitErrorHKD,
			BucketSelectorTrainClippedMAPE:    breakdown.BucketSelectorTrainClippedMAPE,
			BucketSelectorTrainMAE:            breakdown.BucketSelectorTrainMAE,
			TopHeadLotsCap:                    breakdown.TopHeadLotsCap,
			TopHeadAmountHKD:                  breakdown.TopHeadAmountHKD,
			AllocationLadderStructure:         breakdown.AllocationLadderStructure,
		}
		evaluations = append(evaluations, evaluation)
		previousNet = breakdown.ExpectedNetHKD
	}
	return evaluations
}

func ladderEvaluationLotOptions(candidate CandidateSnapshot, cashBudget float64, config ModelConfig) []int {
	minLots := config.MinApplicationLots
	if minLots <= 0 {
		minLots = DefaultParams().Config.MinApplicationLots
	}
	topHeadLots := topHeadLotsCapForCandidate(candidate)
	if len(candidate.ApplicationLotTiers) > 0 {
		normalized := NormalizeApplicationLotTiersWithSource(candidate.ApplicationLotTiers, candidate.ApplicationLotTiersSource)
		out := make([]int, 0, len(normalized))
		for _, lots := range normalized {
			if lots < minLots {
				continue
			}
			if topHeadLots > 0 && lots > topHeadLots {
				continue
			}
			out = append(out, lots)
		}
		return out
	}
	if topHeadLots >= minLots {
		return generatedLotTiers(topHeadLots, minLots)
	}
	return optimizerLotOptions(candidate, cashBudget, config)
}

func scoreCandidate(candidate CandidateSnapshot, availableCashHKD float64, config ModelConfig) scoreBreakdown {
	return scoreCandidateWithCashReserve(candidate, availableCashHKD*config.MaxCashPctPerIPO, config)
}

func scoreCandidateWithCashReserve(candidate CandidateSnapshot, cashReserveHKD float64, config ModelConfig) scoreBreakdown {
	modelCandidate := applyModelFeatureDefaults(candidate, config)
	executionCandidate := applyAllocationFeatureDefaults(candidate, config)
	demand := demandScore(modelCandidate)
	quality := qualityScore(modelCandidate)
	market := marketScore(modelCandidate)
	valuation := valuationScore(modelCandidate)

	returnScore, expectedReturnPct := expectedReturn(modelCandidate, config, demand, quality, market, valuation)
	lossProbability := lossProbability(modelCandidate, config, returnScore, expectedReturnPct)

	if financingLeverage(config) <= 1 {
		return scoreCandidateExecution(executionCandidate, cashReserveHKD, cashExecutionConfig(config), ExecutionModeCash, returnScore, expectedReturnPct, lossProbability, demand, quality, market)
	}
	financing := scoreCandidateExecution(executionCandidate, cashReserveHKD, config, ExecutionModeFinancing, returnScore, expectedReturnPct, lossProbability, demand, quality, market)
	if config.ExecutionMode == ExecutionModeFinancing {
		return financing
	}
	cashConfig := cashExecutionConfig(config)
	cash := scoreCandidateExecution(executionCandidate, cashReserveHKD, cashConfig, ExecutionModeCash, returnScore, expectedReturnPct, lossProbability, demand, quality, market)
	if config.ExecutionMode == ExecutionModeCash {
		return cash
	}
	if betterExecution(cash, financing) {
		return cash
	}
	return financing
}

func scoreCandidateAtApplicationAmount(candidate CandidateSnapshot, applicationAmountHKD float64, config ModelConfig) scoreBreakdown {
	modelCandidate := applyModelFeatureDefaults(candidate, config)
	executionCandidate := applyAllocationFeatureDefaults(candidate, config)
	demand := demandScore(modelCandidate)
	quality := qualityScore(modelCandidate)
	market := marketScore(modelCandidate)
	valuation := valuationScore(modelCandidate)

	returnScore, expectedReturnPct := expectedReturn(modelCandidate, config, demand, quality, market, valuation)
	lossProbability := lossProbability(modelCandidate, config, returnScore, expectedReturnPct)

	if financingLeverage(config) <= 1 {
		return scoreCandidateExecutionAmount(executionCandidate, applicationAmountHKD, cashExecutionConfig(config), ExecutionModeCash, returnScore, expectedReturnPct, lossProbability, demand, quality, market)
	}
	financing := scoreCandidateExecutionAmount(executionCandidate, applicationAmountHKD, config, ExecutionModeFinancing, returnScore, expectedReturnPct, lossProbability, demand, quality, market)
	if config.ExecutionMode == ExecutionModeFinancing {
		return financing
	}
	cashConfig := cashExecutionConfig(config)
	cash := scoreCandidateExecutionAmount(executionCandidate, applicationAmountHKD, cashConfig, ExecutionModeCash, returnScore, expectedReturnPct, lossProbability, demand, quality, market)
	if config.ExecutionMode == ExecutionModeCash {
		return cash
	}
	if betterExecution(cash, financing) {
		return cash
	}
	return financing
}

func predictedReturnBands(p50 float64, config ModelConfig) (float64, float64, float64) {
	if config.ReturnResidualP05 != 0 || config.ReturnResidualP95 != 0 {
		p05 := math.Max(p50+config.ReturnResidualP05, -0.80)
		p95 := p50 + config.ReturnResidualP95
		if p05 > p50 {
			p05 = p50
		}
		if p95 < p50 {
			p95 = p50
		}
		return p05, p50, p95
	}
	return math.Max(p50-0.18, -0.80), p50, p50 + 0.25
}

func scenarioNetProfitHKD(applicationAmountHKD, allocationRate, predictedReturn, fixedFeeHKD, tradingFeeHKD, tailRiskCostHKD float64) float64 {
	allocatedAmountHKD := applicationAmountHKD * allocationRate
	grossProfitHKD := allocatedAmountHKD * predictedReturn
	return roundHKD(grossProfitHKD - fixedFeeHKD - tradingFeeHKD - tailRiskCostHKD)
}

func ForecastCandidateFeatures(candidate CandidateSnapshot, params Params) CandidateSnapshot {
	config := clampConfig(params.Config)
	return applyModelFeatureDefaults(applySubscriptionMultipleForecast(candidate, config), config)
}

func applyModelFeatureDefaults(candidate CandidateSnapshot, config ModelConfig) CandidateSnapshot {
	candidate = applySubscriptionMultipleForecast(candidate, config)
	if config.ModelKind != ModelKindRidgeV1 || candidate.Stage != StagePreSubscription {
		return candidate
	}
	defaults := ridgeV1EffectiveFeatureDefaults(config)
	if candidate.PublicSubscriptionMultiple <= 0 {
		candidate.PublicSubscriptionMultiple = defaults[featureDefaultPublicSubscriptionMultiple]
	}
	if candidate.MarginSubscriptionMultiple <= 0 {
		candidate.MarginSubscriptionMultiple = defaults[featureDefaultMarginSubscriptionMultiple]
	}
	if candidate.InternationalSubscriptionMultiple <= 0 {
		candidate.InternationalSubscriptionMultiple = defaults[featureDefaultInternationalSubscriptionMultiple]
	}
	return candidate
}

func applyAllocationFeatureDefaults(candidate CandidateSnapshot, config ModelConfig) CandidateSnapshot {
	if config.ModelKind != ModelKindRidgeV1 || candidate.Stage != StagePreSubscription {
		return candidate
	}
	defaults := ridgeV1EffectiveFeatureDefaults(config)
	if candidate.PublicSubscriptionMultiple <= 0 && candidate.MarginSubscriptionMultiple <= 0 {
		candidate.PublicSubscriptionMultiple = defaults[featureDefaultPublicSubscriptionMultiple]
	}
	return candidate
}

func ridgeV1EffectiveFeatureDefaults(config ModelConfig) map[string]float64 {
	defaults := defaultRidgeV1FeatureDefaults()
	for key, value := range config.FeatureDefaults {
		if value > 0 && !math.IsNaN(value) && !math.IsInf(value, 0) {
			defaults[key] = value
		}
	}
	if defaults[featureDefaultMarginSubscriptionMultiple] <= 0 {
		defaults[featureDefaultMarginSubscriptionMultiple] = defaults[featureDefaultPublicSubscriptionMultiple]
	}
	return defaults
}

func defaultRidgeV1FeatureDefaults() map[string]float64 {
	return map[string]float64{
		featureDefaultMarginSubscriptionMultiple:        750,
		featureDefaultPublicSubscriptionMultiple:        750,
		featureDefaultInternationalSubscriptionMultiple: 10,
	}
}

func scoreCandidateExecution(candidate CandidateSnapshot, cashReserveHKD float64, config ModelConfig, executionMode string, returnScore, expectedReturnPct, lossProbability, demand, quality, market float64) scoreBreakdown {
	applicationAmount := applicationAmountFromCashReserveHKD(candidate, cashReserveHKD, config)
	return scoreCandidateExecutionAmount(candidate, applicationAmount, config, executionMode, returnScore, expectedReturnPct, lossProbability, demand, quality, market)
}

func scoreCandidateExecutionAmount(candidate CandidateSnapshot, applicationAmount float64, config ModelConfig, executionMode string, returnScore, expectedReturnPct, lossProbability, demand, quality, market float64) scoreBreakdown {
	lotAmount := boardLotAmount(candidate)
	allocation := EstimateAllocation(allocationInputFromCandidateWithConfig(candidate, applicationAmount, config))
	allocationRate := allocation.ExpectedAllocationRate
	expectedAllocation := allocation.ExpectedAllocatedAmountHKD
	financingCostPct := estimatedFinancingCostPct(candidate, config)
	allocationCostPct := estimatedAllocationCostPct(candidate, config)
	fixedFeeHKD := fixedApplicationFeeHKD(config)
	cashRequired := cashRequiredForApplicationHKD(applicationAmount, config)

	expectedGrossHKD := expectedAllocation * expectedReturnPct
	financingCostHKD := applicationAmount * financingCostPct
	allocationCostHKD := expectedAllocation * allocationCostPct
	tailRiskCostHKD := applicationAmount * config.TailRiskPenalty * lossProbability * math.Max(0, -expectedReturnPct)
	expectedNetHKD := expectedGrossHKD - financingCostHKD - allocationCostHKD - fixedFeeHKD - tailRiskCostHKD
	predictedReturnP05, predictedReturnP50, predictedReturnP95 := predictedReturnBands(expectedReturnPct, config)
	expectedNetProfitP05 := scenarioNetProfitHKD(applicationAmount, allocationRate, predictedReturnP05, fixedFeeHKD, allocationCostHKD, tailRiskCostHKD)
	expectedNetProfitP50 := scenarioNetProfitHKD(applicationAmount, allocationRate, predictedReturnP50, fixedFeeHKD, allocationCostHKD, tailRiskCostHKD)
	expectedNetProfitP95 := scenarioNetProfitHKD(applicationAmount, allocationRate, predictedReturnP95, fixedFeeHKD, allocationCostHKD, tailRiskCostHKD)
	expectedNetPct := 0.0
	if applicationAmount > 0 {
		expectedNetPct = expectedNetHKD / applicationAmount
	}
	expectedCashROI := 0.0
	if cashRequired > 0 {
		expectedCashROI = expectedNetHKD / cashRequired
	}

	score := expectedCashROI
	if candidate.DaysLocked > 0 {
		score = expectedCashROI * 365 / float64(candidate.DaysLocked)
	}
	if applicationAmount < lotAmount {
		score = -1
	}

	return scoreBreakdown{
		ApplicationAmountHKD:              applicationAmount,
		CashRequiredHKD:                   cashRequired,
		ExecutionMode:                     executionMode,
		ExpectedAllocationHKD:             expectedAllocation,
		ExpectedAllocatedLots:             allocation.ExpectedAllocatedLots,
		ExpectedGrossHKD:                  roundHKD(expectedGrossHKD),
		FinancingCostHKD:                  roundHKD(financingCostHKD),
		AllocationCostHKD:                 roundHKD(allocationCostHKD),
		FixedFeeHKD:                       roundHKD(fixedFeeHKD),
		TailRiskCostHKD:                   roundHKD(tailRiskCostHKD),
		ExpectedReturnPct:                 expectedReturnPct,
		PredictedReturnP05:                predictedReturnP05,
		PredictedReturnP50:                predictedReturnP50,
		PredictedReturnP95:                predictedReturnP95,
		AllocationRate:                    allocationRate,
		OneLotSuccessRate:                 allocation.OneLotSuccessRate,
		GuaranteedOneLotLots:              allocation.GuaranteedOneLotLots,
		GuaranteedOneLotAmountHKD:         allocation.GuaranteedOneLotAmountHKD,
		GuaranteedOneLotSource:            allocation.GuaranteedOneLotSource,
		GuaranteedOneLotReason:            allocation.GuaranteedOneLotReason,
		LotsToGuaranteedOneLot:            allocation.LotsToGuaranteedOneLot,
		BaseAllocationRate:                allocation.BaseAllocationRate,
		OneLotAnchoredRate:                allocation.OneLotAnchoredRate,
		FinalAllocationRate:               allocation.FinalAllocationRate,
		AllocationSource:                  allocation.AllocationSource,
		AllocationConfidence:              allocation.AllocationConfidence,
		AllocationReason:                  allocation.AllocationReason,
		CalibratedAllocationRate:          allocation.CalibratedAllocationRate,
		CalibrationBucket:                 allocation.CalibrationBucket,
		CalibrationSampleCount:            allocation.CalibrationSampleCount,
		CalibrationShrinkageWeight:        allocation.CalibrationShrinkageWeight,
		EmpiricalAllocationRate:           allocation.EmpiricalAllocationRate,
		RuleAllocationRate:                allocation.RuleAllocationRate,
		AllocationGroup:                   allocation.AllocationGroup,
		AllocationRegime:                  allocation.AllocationRegime,
		PublicFinalPct:                    allocation.PublicFinalPct,
		EffectiveBHeadLots:                allocation.EffectiveBHeadLots,
		EffectiveBHeadAmountHKD:           allocation.EffectiveBHeadAmountHKD,
		BPositionRatio:                    allocation.BPositionRatio,
		BLogPosition:                      allocation.BLogPosition,
		BRankPct:                          allocation.BRankPct,
		BAmountLog:                        allocation.BAmountLog,
		PublicFinalPctSource:              allocation.PublicFinalPctSource,
		DemandBucket:                      allocation.DemandBucket,
		DemandBucketSource:                allocation.DemandBucketSource,
		DemandBucketP25:                   allocation.DemandBucketP25,
		DemandBucketP60:                   allocation.DemandBucketP60,
		DemandBucketP85:                   allocation.DemandBucketP85,
		BucketSelectedModel:               allocation.BucketSelectedModel,
		BucketSelectorReason:              allocation.BucketSelectorReason,
		BucketSelectorSampleCount:         allocation.BucketSelectorSampleCount,
		BucketSelectorTrainProfitErrorHKD: allocation.BucketSelectorTrainProfitErrorHKD,
		BucketSelectorTrainClippedMAPE:    allocation.BucketSelectorTrainClippedMAPE,
		BucketSelectorTrainMAE:            allocation.BucketSelectorTrainMAE,
		TopHeadLotsCap:                    allocation.TopHeadLotsCap,
		TopHeadAmountHKD:                  allocation.TopHeadAmountHKD,
		AllocationLadderStructure:         allocation.AllocationLadderStructure,
		LossProbability:                   lossProbability,
		ExpectedNetHKD:                    roundHKD(expectedNetHKD),
		ExpectedNetProfitP05:              expectedNetProfitP05,
		ExpectedNetProfitP50:              expectedNetProfitP50,
		ExpectedNetProfitP95:              expectedNetProfitP95,
		ExpectedNetPct:                    expectedNetPct,
		ExpectedCashROI:                   expectedCashROI,
		Score:                             score,
		CostPct:                           equivalentFeePct(financingCostHKD+allocationCostHKD+fixedFeeHKD+tailRiskCostHKD, applicationAmount),
		VariableCostPct:                   equivalentFeePct(financingCostHKD+allocationCostHKD, applicationAmount),
		ReturnScore:                       returnScore,
		DemandScore:                       demand,
		QualityScore:                      quality,
		MarketScore:                       market,
		Leverage:                          financingLeverage(config),
	}
}

func betterExecution(candidate, incumbent scoreBreakdown) bool {
	if candidate.ApplicationAmountHKD <= 0 {
		return false
	}
	if incumbent.ApplicationAmountHKD <= 0 {
		return true
	}
	if candidate.ExpectedCashROI != incumbent.ExpectedCashROI {
		return candidate.ExpectedCashROI > incumbent.ExpectedCashROI
	}
	if candidate.ExpectedNetHKD != incumbent.ExpectedNetHKD {
		return candidate.ExpectedNetHKD > incumbent.ExpectedNetHKD
	}
	return candidate.ApplicationAmountHKD > incumbent.ApplicationAmountHKD
}

func intentFromBreakdown(candidate CandidateSnapshot, breakdown scoreBreakdown, config ModelConfig) SubscriptionIntent {
	action := ActionSkip
	reason := "invalid_lot_or_cash"
	if breakdown.ApplicationAmountHKD <= 0 {
		reason = "invalid_lot_or_cash"
	} else if config.ApplicationPolicy == ApplicationPolicyAll {
		action = ActionSubscribe
		reason = "all_subscription_policy"
	} else if breakdown.ExpectedCashROI >= config.MinExpectedNetPct && breakdown.LossProbability <= config.MaxLossProbability {
		action = ActionSubscribe
		reason = "positive_expected_value"
	} else if breakdown.LossProbability > config.MaxLossProbability {
		reason = "tail_risk_above_threshold"
	} else {
		reason = "expected_value_below_threshold"
	}

	return SubscriptionIntent{
		Action:                            action,
		StockCode:                         candidate.StockCode,
		ApplicationAmountHKD:              roundHKD(breakdown.ApplicationAmountHKD),
		CashRequiredHKD:                   roundHKD(breakdown.CashRequiredHKD),
		ExecutionMode:                     breakdown.ExecutionMode,
		ExpectedAllocationHKD:             roundHKD(breakdown.ExpectedAllocationHKD),
		ExpectedAllocatedLots:             breakdown.ExpectedAllocatedLots,
		ExpectedGrossHKD:                  breakdown.ExpectedGrossHKD,
		FinancingCostHKD:                  breakdown.FinancingCostHKD,
		AllocationCostHKD:                 breakdown.AllocationCostHKD,
		FixedFeeHKD:                       breakdown.FixedFeeHKD,
		TailRiskCostHKD:                   breakdown.TailRiskCostHKD,
		ExpectedNetHKD:                    breakdown.ExpectedNetHKD,
		ExpectedNetPct:                    breakdown.ExpectedNetPct,
		ExpectedCashROI:                   breakdown.ExpectedCashROI,
		ExpectedReturnPct:                 breakdown.ExpectedReturnPct,
		PredictedReturnP05:                breakdown.PredictedReturnP05,
		PredictedReturnP50:                breakdown.PredictedReturnP50,
		PredictedReturnP95:                breakdown.PredictedReturnP95,
		ExpectedNetProfitP05:              breakdown.ExpectedNetProfitP05,
		ExpectedNetProfitP50:              breakdown.ExpectedNetProfitP50,
		ExpectedNetProfitP95:              breakdown.ExpectedNetProfitP95,
		AllocationRate:                    breakdown.AllocationRate,
		OneLotSuccessRate:                 breakdown.OneLotSuccessRate,
		GuaranteedOneLotLots:              breakdown.GuaranteedOneLotLots,
		GuaranteedOneLotAmountHKD:         breakdown.GuaranteedOneLotAmountHKD,
		GuaranteedOneLotSource:            breakdown.GuaranteedOneLotSource,
		GuaranteedOneLotReason:            breakdown.GuaranteedOneLotReason,
		LotsToGuaranteedOneLot:            breakdown.LotsToGuaranteedOneLot,
		BaseAllocationRate:                breakdown.BaseAllocationRate,
		OneLotAnchoredRate:                breakdown.OneLotAnchoredRate,
		FinalAllocationRate:               breakdown.FinalAllocationRate,
		AllocationSource:                  breakdown.AllocationSource,
		AllocationConfidence:              breakdown.AllocationConfidence,
		AllocationReason:                  breakdown.AllocationReason,
		CalibratedAllocationRate:          breakdown.CalibratedAllocationRate,
		CalibrationBucket:                 breakdown.CalibrationBucket,
		CalibrationSampleCount:            breakdown.CalibrationSampleCount,
		CalibrationShrinkageWeight:        breakdown.CalibrationShrinkageWeight,
		EmpiricalAllocationRate:           breakdown.EmpiricalAllocationRate,
		RuleAllocationRate:                breakdown.RuleAllocationRate,
		AllocationGroup:                   breakdown.AllocationGroup,
		AllocationRegime:                  breakdown.AllocationRegime,
		PublicFinalPct:                    breakdown.PublicFinalPct,
		EffectiveBHeadLots:                breakdown.EffectiveBHeadLots,
		EffectiveBHeadAmountHKD:           breakdown.EffectiveBHeadAmountHKD,
		BPositionRatio:                    breakdown.BPositionRatio,
		BLogPosition:                      breakdown.BLogPosition,
		BRankPct:                          breakdown.BRankPct,
		BAmountLog:                        breakdown.BAmountLog,
		PublicFinalPctSource:              breakdown.PublicFinalPctSource,
		DemandBucket:                      breakdown.DemandBucket,
		DemandBucketSource:                breakdown.DemandBucketSource,
		DemandBucketP25:                   breakdown.DemandBucketP25,
		DemandBucketP60:                   breakdown.DemandBucketP60,
		DemandBucketP85:                   breakdown.DemandBucketP85,
		BucketSelectedModel:               breakdown.BucketSelectedModel,
		BucketSelectorReason:              breakdown.BucketSelectorReason,
		BucketSelectorSampleCount:         breakdown.BucketSelectorSampleCount,
		BucketSelectorTrainProfitErrorHKD: breakdown.BucketSelectorTrainProfitErrorHKD,
		BucketSelectorTrainClippedMAPE:    breakdown.BucketSelectorTrainClippedMAPE,
		BucketSelectorTrainMAE:            breakdown.BucketSelectorTrainMAE,
		TopHeadLotsCap:                    breakdown.TopHeadLotsCap,
		TopHeadAmountHKD:                  breakdown.TopHeadAmountHKD,
		AllocationLadderStructure:         breakdown.AllocationLadderStructure,
		LossProbability:                   breakdown.LossProbability,
		Score:                             breakdown.Score,
		Reason:                            reason,
		Metadata: map[string]any{
			"stage":                                   candidate.Stage,
			"cost_pct":                                breakdown.CostPct,
			"variable_cost_pct":                       breakdown.VariableCostPct,
			"return_score":                            breakdown.ReturnScore,
			"demand_score":                            breakdown.DemandScore,
			"quality_score":                           breakdown.QualityScore,
			"market_score":                            breakdown.MarketScore,
			"fixed_fee_hkd":                           breakdown.FixedFeeHKD,
			"expected_gross_hkd":                      breakdown.ExpectedGrossHKD,
			"predicted_return_p05":                    breakdown.PredictedReturnP05,
			"predicted_return_p50":                    breakdown.PredictedReturnP50,
			"predicted_return_p95":                    breakdown.PredictedReturnP95,
			"expected_net_profit_p05":                 breakdown.ExpectedNetProfitP05,
			"expected_net_profit_p50":                 breakdown.ExpectedNetProfitP50,
			"expected_net_profit_p95":                 breakdown.ExpectedNetProfitP95,
			"expected_allocated_lots":                 breakdown.ExpectedAllocatedLots,
			"one_lot_success_rate":                    breakdown.OneLotSuccessRate,
			"guaranteed_one_lot_lots":                 breakdown.GuaranteedOneLotLots,
			"guaranteed_one_lot_amount_hkd":           breakdown.GuaranteedOneLotAmountHKD,
			"guaranteed_one_lot_source":               breakdown.GuaranteedOneLotSource,
			"guaranteed_one_lot_reason":               breakdown.GuaranteedOneLotReason,
			"lots_to_guaranteed_one_lot":              breakdown.LotsToGuaranteedOneLot,
			"financing_cost_hkd":                      breakdown.FinancingCostHKD,
			"allocation_cost_hkd":                     breakdown.AllocationCostHKD,
			"tail_risk_cost_hkd":                      breakdown.TailRiskCostHKD,
			"base_allocation_rate":                    breakdown.BaseAllocationRate,
			"one_lot_anchored_rate":                   breakdown.OneLotAnchoredRate,
			"final_allocation_rate":                   breakdown.FinalAllocationRate,
			"allocation_source":                       breakdown.AllocationSource,
			"allocation_confidence":                   breakdown.AllocationConfidence,
			"allocation_reason":                       breakdown.AllocationReason,
			"calibrated_allocation_rate":              breakdown.CalibratedAllocationRate,
			"calibration_bucket":                      breakdown.CalibrationBucket,
			"calibration_sample_count":                breakdown.CalibrationSampleCount,
			"calibration_shrinkage_weight":            breakdown.CalibrationShrinkageWeight,
			"empirical_allocation_rate":               breakdown.EmpiricalAllocationRate,
			"rule_allocation_rate":                    breakdown.RuleAllocationRate,
			"allocation_group":                        breakdown.AllocationGroup,
			"allocation_regime":                       breakdown.AllocationRegime,
			"public_final_pct":                        breakdown.PublicFinalPct,
			"effective_b_head_lots":                   breakdown.EffectiveBHeadLots,
			"effective_b_head_amount_hkd":             breakdown.EffectiveBHeadAmountHKD,
			"b_position_ratio":                        breakdown.BPositionRatio,
			"b_log_position":                          breakdown.BLogPosition,
			"b_rank_pct":                              breakdown.BRankPct,
			"b_amount_log":                            breakdown.BAmountLog,
			"public_final_pct_source":                 breakdown.PublicFinalPctSource,
			"demand_bucket":                           breakdown.DemandBucket,
			"demand_bucket_source":                    breakdown.DemandBucketSource,
			"demand_bucket_p25":                       breakdown.DemandBucketP25,
			"demand_bucket_p60":                       breakdown.DemandBucketP60,
			"demand_bucket_p85":                       breakdown.DemandBucketP85,
			"bucket_selected_model":                   breakdown.BucketSelectedModel,
			"bucket_selector_reason":                  breakdown.BucketSelectorReason,
			"bucket_selector_sample_count":            breakdown.BucketSelectorSampleCount,
			"bucket_selector_train_profit_error_hkd":  breakdown.BucketSelectorTrainProfitErrorHKD,
			"bucket_selector_train_clipped_mape":      breakdown.BucketSelectorTrainClippedMAPE,
			"bucket_selector_train_mae":               breakdown.BucketSelectorTrainMAE,
			"top_head_lots_cap":                       breakdown.TopHeadLotsCap,
			"top_head_amount_hkd":                     breakdown.TopHeadAmountHKD,
			"allocation_ladder_structure":             breakdown.AllocationLadderStructure,
			"leverage":                                breakdown.Leverage,
			"cash_required_hkd":                       roundHKD(breakdown.CashRequiredHKD),
			"execution_mode":                          breakdown.ExecutionMode,
			"expected_cash_roi":                       breakdown.ExpectedCashROI,
			"model_kind":                              config.ModelKind,
			"return_model_kind":                       config.ModelKind,
			"return_actual_model":                     returnPredictionSource(config),
			"return_model_version":                    returnModelVersion(config),
			"return_fallback_chain":                   returnFallbackChain(config),
			"return_enabled_modules":                  returnEnabledModules(config),
			"return_disabled_modules":                 returnDisabledModules(config),
			"return_prior_model":                      returnPriorModel(config),
			"return_prior_bucket_key":                 returnPriorBucketKey(candidate),
			"return_prior_sample_count":               candidate.RecentIPOCount30D,
			"return_prior_fallback_level":             returnPriorFallbackLevel(candidate),
			"return_prior_loss_rate":                  candidate.RecentIPOBreakRate,
			"return_alpha_enabled":                    returnModuleEnabled(config, "ridge_residual_alpha"),
			"return_alpha_reason":                     returnAlphaReason(config),
			"return_batch_rank_enabled":               false,
			"return_batch_rank_reason":                "batch_rank_disabled_no_topk_lift",
			"return_break_tail_enabled":               false,
			"return_break_tail_reason":                "break_tail_disabled_no_loss_avoid_lift",
			"return_final_fallback_model":             returnFinalFallbackModel(config),
			"return_leakage_guard_pass":               returnPredictionLiveSafe(config),
			"a_share_listed":                          candidate.AShareListed,
			"a_share_code":                            candidate.AShareCode,
			"a_share_price_cny":                       candidate.ASharePriceCNY,
			"h_a_premium_pct":                         candidate.HAPremiumPct,
			"return_ha_premium_cap":                   haPremiumCapMetadata(candidate),
			"application_policy":                      config.ApplicationPolicy,
			"offer_price_hkd":                         candidate.OfferPriceHKD,
			"board_lot_size":                          candidate.BoardLotSize,
			"application_lots":                        applicationLots(candidate, breakdown.ApplicationAmountHKD),
			"has_lot_tiers":                           len(candidate.ApplicationLotTiers) > 0,
			"same_batch_ipo_count":                    candidate.SameBatchIPOCount,
			"same_batch_total_offer_size_hkd":         roundHKD(candidate.SameBatchTotalOfferSizeHKD),
			"same_batch_offer_size_share":             candidate.SameBatchOfferSizeShare,
			"same_batch_public_subscription_rank_pct": candidate.SameBatchPublicSubscriptionRankPct,
			"same_batch_public_subscription_relative": candidate.SameBatchPublicSubscriptionRelative,
			"same_batch_hot_ipo_count":                candidate.SameBatchHotIPOCount,
			"same_batch_public_demand_hkd":            roundHKD(candidate.SameBatchPublicDemandHKD),
			"same_batch_total_public_demand_hkd":      roundHKD(candidate.SameBatchTotalPublicDemandHKD),
			"initial_public_offer_hkd":                roundHKD(candidate.InitialPublicOfferHKD),
			"estimated_final_public_offer_pct":        candidate.EstimatedFinalPublicOfferPct,
			"estimated_final_public_offer_hkd":        roundHKD(candidate.EstimatedFinalPublicOfferHKD),
			"top_head_application_lots":               candidate.TopHeadApplicationLots,
			"top_head_application_amount_hkd":         roundHKD(candidate.TopHeadApplicationAmountHKD),
			"top_head_to_offer_size_pct":              candidate.TopHeadToOfferSizePct,
			"sponsor_history_avg_day1_return":         candidate.SponsorHistoryAvgDay1Return,
			"sponsor_history_alpha":                   candidate.SponsorHistoryAlpha,
			"sponsor_history_win_rate":                candidate.SponsorHistoryWinRate,
			"sponsor_history_break_rate":              candidate.SponsorHistoryBreakRate,
			"sponsor_history_sample_count":            candidate.SponsorHistorySampleCount,
			"sponsor_history_decayed_count":           candidate.SponsorHistoryDecayedCount,
			"sponsor_history_recent_count":            candidate.SponsorHistoryRecentCount,
			"sponsor_history_confidence":              candidate.SponsorHistoryConfidence,
			"sponsor_syndicate_top_score":             candidate.SponsorSyndicateTopScore,
			"sponsor_syndicate_avg_score":             candidate.SponsorSyndicateAvgScore,
			"sponsor_syndicate_count":                 candidate.SponsorSyndicateCount,
		},
	}
}

func expectedReturn(candidate CandidateSnapshot, config ModelConfig, demand, quality, market, valuation float64) (float64, float64) {
	if config.ModelKind == ModelKindMarketRegimeAlphaReturn {
		prediction := marketRegimeAlphaProductionPrediction(candidate, config, demand, quality, market, valuation)
		prediction = applyHAPremiumReturnConstraint(candidate, prediction)
		return prediction, quant.ClipFloat64(prediction, -1.5, 2.5)
	}
	if prediction, ok := ridgeReturnPrediction(candidate, config); ok {
		prediction = applyHAPremiumReturnConstraint(candidate, prediction)
		return prediction, quant.ClipFloat64(prediction, -1.5, 2.5)
	}

	returnScore, prediction := heuristicReturnPrediction(candidate, config, demand, quality, market, valuation)
	constrained := applyHAPremiumReturnConstraint(candidate, prediction)
	if constrained != prediction {
		returnScore = returnScoreForExpectedReturn(constrained, config.ReturnScalePct)
	}
	return returnScore, constrained
}

func applyHAPremiumRuntimeScoreConstraint(candidate CandidateSnapshot, score r44RuntimeScore) r44RuntimeScore {
	score.PredictedReturn = applyHAPremiumReturnConstraint(candidate, score.PredictedReturn)
	score.ScoreReturn = applyHAPremiumReturnConstraint(candidate, score.ScoreReturn)
	return score
}

func applyHAPremiumReturnConstraint(candidate CandidateSnapshot, prediction float64) float64 {
	capValue, ok := haPremiumPositiveReturnCap(candidate)
	if !ok || prediction <= capValue {
		return quant.ClipFloat64(prediction, -1.5, 2.5)
	}
	return quant.ClipFloat64(capValue, -1.5, 2.5)
}

func haPremiumPositiveReturnCap(candidate CandidateSnapshot) (float64, bool) {
	if !candidate.AShareListed && candidate.HAPremiumPct == 0 {
		return 0, false
	}
	premium := quant.ClipFloat64(candidate.HAPremiumPct, -0.80, 1.50)
	capValue := 0.35
	if premium > 0 {
		capValue -= premium * 0.80
	} else if premium < 0 {
		capValue += math.Min(-premium*0.20, 0.15)
	}
	return quant.ClipFloat64(capValue, 0.04, 0.55), true
}

func haPremiumCapMetadata(candidate CandidateSnapshot) any {
	capValue, ok := haPremiumPositiveReturnCap(candidate)
	if !ok {
		return nil
	}
	return capValue
}

func returnScoreForExpectedReturn(expectedReturnPct, returnScalePct float64) float64 {
	scale := returnScalePct
	if scale <= 0 {
		scale = DefaultParams().Config.ReturnScalePct
	}
	ratio := quant.ClipFloat64(expectedReturnPct/scale, -0.999999, 0.999999)
	return 0.5 * math.Log((1+ratio)/(1-ratio))
}

func isR44ReturnModel(config ModelConfig) bool {
	return strings.TrimSpace(config.ReturnModelVersion) == ReturnModelVersionR44
}

func isR48ReturnModel(config ModelConfig) bool {
	return strings.TrimSpace(config.ReturnModelVersion) == ReturnModelVersionR48
}

func r44RuntimeVeto(candidate CandidateSnapshot, predictedEVHKD float64, rank, k int) bool {
	if rank > k || predictedEVHKD <= 0 || predictedEVHKD > 150 {
		return false
	}
	return r44RuntimeBreakRiskScore(candidate) >= 0.50 && r44RuntimeTailRecoveryScore(candidate) < 0.72
}

func r44RuntimeR41Score(candidate CandidateSnapshot, batchCandidates []CandidateSnapshot, baseReturn float64, baseRank, topK int) r44RuntimeScore {
	r40 := r44RuntimeR40Score(candidate, batchCandidates, baseReturn)
	demandAlpha := r44RuntimeDemandConvictionAlpha(candidate)
	batchAlpha := r44RuntimeSameBatchCapitalAlpha(candidate, batchCandidates)
	boundaryAlpha := r44RuntimeTopKBoundaryCorrection(candidate, batchCandidates)
	tailBonus := r44RuntimeTailBonus(candidate)
	breakPenalty := r44RuntimeBaseBreakPenalty(candidate)
	components := make([]string, 0, 5)
	boundaryWindow := baseRank >= maxInt(1, topK-1) && baseRank <= topK+3
	boundaryGate := boundaryWindow && math.Abs(boundaryAlpha) >= 0.030
	breakGate := breakPenalty >= 0.09 && baseReturn >= 0.10 && (baseRank <= topK+4 || candidate.SameBatchOfferSizeShare >= 0.45)
	tailGate := tailBonus >= 0.10 && baseRank >= topK+1 && baseRank <= topK+3
	mismatchGate := math.Abs(batchAlpha) >= 0.070 && boundaryWindow
	if !boundaryGate && !breakGate && !tailGate && !mismatchGate {
		return r44RuntimeScore{
			PredictedReturn: quant.ClipFloat64(baseReturn, -1.5, 2.5),
			ScoreReturn:     quant.ClipFloat64(baseReturn, -1.5, 2.5),
			BreakRisk:       breakPenalty,
			TailUpside:      tailBonus,
			Components:      []string{"base_only"},
		}
	}
	returnCorrection := r40.PredictedReturn - baseReturn
	scoreCorrection := returnCorrection
	shrink := 0.0
	if boundaryGate {
		shrink = math.Max(shrink, 0.42)
		components = append(components, "topk_boundary_correction")
	}
	if breakGate {
		shrink = math.Max(shrink, 0.58)
		components = append(components, "break_probability_penalty")
	}
	if tailGate {
		shrink = math.Max(shrink, 0.62)
		components = append(components, "tail_probability_bonus")
	}
	if mismatchGate {
		shrink = math.Max(shrink, 0.48)
		components = append(components, "same_batch_capital_competition_alpha")
	}
	if math.Abs(demandAlpha) >= 0.08 && (boundaryGate || tailGate || breakGate) {
		shrink = math.Max(shrink, 0.38)
		components = append(components, "demand_conviction_alpha")
	}
	returnCorrection = quant.ClipFloat64(returnCorrection*shrink*0.55, -0.08, 0.10)
	scoreCorrection = quant.ClipFloat64((scoreCorrection+boundaryAlpha*0.75+batchAlpha*0.45+tailBonus*0.45-breakPenalty*0.65)*shrink, -0.26, 0.24)
	if breakGate {
		scoreCorrection = math.Min(scoreCorrection, -0.12)
	}
	if tailGate {
		scoreCorrection = math.Max(scoreCorrection, 0.12)
	}
	if baseReturn >= 0 && baseReturn+returnCorrection < 0 && breakPenalty < 0.16 {
		returnCorrection = -math.Max(0, baseReturn-0.015)
	}
	if baseReturn < 0 && baseReturn+returnCorrection >= 0 && tailBonus < 0.12 {
		returnCorrection = math.Min(-baseReturn-0.015, returnCorrection)
	}
	if len(components) == 0 || math.Abs(scoreCorrection) <= 0.005 {
		components = []string{"base_only"}
	}
	return r44RuntimeScore{
		PredictedReturn: quant.ClipFloat64(baseReturn+returnCorrection, -1.5, 2.5),
		ScoreReturn:     quant.ClipFloat64(baseReturn+scoreCorrection, -1.5, 2.5),
		BreakRisk:       breakPenalty,
		TailUpside:      tailBonus,
		RankConfidence:  math.Abs(boundaryAlpha) + math.Abs(batchAlpha),
		Components:      components,
	}
}

func r44RuntimeR40Score(candidate CandidateSnapshot, batchCandidates []CandidateSnapshot, baseReturn float64) r44RuntimeScore {
	demandAlpha := r44RuntimeDemandConvictionAlpha(candidate)
	batchAlpha := r44RuntimeSameBatchCapitalAlpha(candidate, batchCandidates)
	boundaryAlpha := r44RuntimeTopKBoundaryCorrection(candidate, batchCandidates)
	tailBonus := r44RuntimeTailBonus(candidate)
	breakPenalty := r44RuntimeBaseBreakPenalty(candidate)
	positive := math.Max(0, demandAlpha) + math.Max(0, batchAlpha) + math.Max(0, boundaryAlpha) + tailBonus
	negative := math.Min(0, demandAlpha) + math.Min(0, batchAlpha) + math.Min(0, boundaryAlpha) - breakPenalty
	switch r44RuntimeMarketState(candidate) {
	case "hot":
		positive *= 1.12
		negative *= 0.85
	case "cold":
		positive *= 0.35
		negative *= 1.25
	}
	adjustment := quant.ClipFloat64(positive+negative, -0.30, 0.35)
	predictedReturn := quant.ClipFloat64(baseReturn+adjustment, -1.5, 2.5)
	scoreReturn := quant.ClipFloat64(predictedReturn+boundaryAlpha*0.65+batchAlpha*0.35, -1.5, 2.5)
	return r44RuntimeScore{
		PredictedReturn: predictedReturn,
		ScoreReturn:     scoreReturn,
		BreakRisk:       breakPenalty,
		TailUpside:      tailBonus,
		RankConfidence:  math.Abs(boundaryAlpha) + math.Abs(batchAlpha),
	}
}

func r48RuntimeScoreForCandidate(candidate CandidateSnapshot, batchCandidates []CandidateSnapshot, baseReturn float64) r48RuntimeScore {
	r40 := r44RuntimeR40Score(candidate, batchCandidates, baseReturn)
	scale, source := r48RuntimeScaleForCandidate(candidate)
	score := r40
	score.ScoreReturn = quant.ClipFloat64(r40.ScoreReturn*scale, -1.5, 2.5)
	if len(score.Components) == 0 {
		score.Components = []string{"r40_runtime_base"}
	}
	score.Components = append(append([]string(nil), score.Components...), "r48_segment_scale")
	return r48RuntimeScore{
		Score:           score,
		BaseScoreReturn: r40.ScoreReturn,
		Scale:           scale,
		ScaleSource:     source,
	}
}

func r48RuntimeScaleForCandidate(candidate CandidateSnapshot) (float64, string) {
	bestScale := 0.40
	bestSource := "global_scale"
	bestScore := 0.0
	if r48RuntimeSameBatchCountBucket(candidate.SameBatchIPOCount) == "two_to_three" {
		bestScale = 0.6351351351351351
		bestSource = "same_batch_count/two_to_three"
		bestScore = 68.86640056154712
	}
	if r48RuntimeIPOMarketPhase(candidate) == "hot_top_tail" && 10.364980261751468 > bestScore {
		bestScale = 0.53
		bestSource = "ipo_market_phase/hot_top_tail"
	}
	switch r48RuntimeDemandBucket(candidate.PublicSubscriptionMultiple) {
	case "mid":
		if 1.00 > bestScale {
			return 1.00, "public_demand_mid_floor"
		}
	case "high", "extreme":
		if 0.85 > bestScale {
			return 0.85, "public_demand_" + r48RuntimeDemandBucket(candidate.PublicSubscriptionMultiple) + "_floor"
		}
	}
	return bestScale, bestSource
}

func r48RuntimeDemandBucket(multiple float64) string {
	switch {
	case multiple >= 2800:
		return "extreme"
	case multiple >= 750:
		return "high"
	case multiple >= 140:
		return "mid"
	case multiple > 0:
		return "low"
	default:
		return "unknown"
	}
}

func r48RuntimeSameBatchCountBucket(count float64) string {
	switch {
	case count <= 1:
		return "single"
	case count <= 3:
		return "two_to_three"
	default:
		return "crowded"
	}
}

func r48RuntimeIPOMarketPhase(candidate CandidateSnapshot) string {
	state := r44RuntimeMarketState(candidate)
	switch {
	case state == "hot" && candidate.RecentIPOAvgReturn >= 0.35:
		return "hot_top_tail"
	case state == "cold" && candidate.RecentIPOBreakRate >= 0.45:
		return "cold_break_cluster"
	default:
		return state
	}
}

func R44RuntimeVetoForCandidate(candidate CandidateSnapshot, predictedEVHKD float64, rank, k int) bool {
	return r44RuntimeVeto(candidate, predictedEVHKD, rank, k)
}

func R44RuntimeBreakRiskScore(candidate CandidateSnapshot) float64 {
	return r44RuntimeBreakRiskScore(candidate)
}

func R44RuntimeTailRecoveryScore(candidate CandidateSnapshot) float64 {
	return r44RuntimeTailRecoveryScore(candidate)
}

func R44RuntimeScoreForCandidate(candidate CandidateSnapshot, batchCandidates []CandidateSnapshot, baseReturn float64, baseRank, topK int) (float64, float64) {
	score := r44RuntimeR41Score(candidate, batchCandidates, baseReturn, baseRank, topK)
	return score.PredictedReturn, score.ScoreReturn
}

func r44RuntimeDemandConvictionAlpha(candidate CandidateSnapshot) float64 {
	publicBucket := r44RuntimeDemandBucket(candidate.PublicSubscriptionMultiple)
	marginBucket := r44RuntimeDemandBucket(candidate.MarginSubscriptionMultiple)
	publicLog := math.Log1p(math.Max(0, candidate.PublicSubscriptionMultiple))
	marginLog := math.Log1p(math.Max(0, candidate.MarginSubscriptionMultiple))
	divergence := publicLog - marginLog
	alpha := 0.0
	if (publicBucket == "high" || publicBucket == "extreme") && (marginBucket == "high" || marginBucket == "extreme") {
		alpha += 0.055
	}
	if publicBucket == "extreme" && marginBucket == "extreme" {
		alpha += 0.045
	}
	if publicBucket == "extreme" && (marginBucket == "low" || marginBucket == "mid") {
		alpha -= 0.070
	}
	if marginBucket == "extreme" && (publicBucket == "low" || publicBucket == "mid") {
		alpha -= 0.035
	}
	if divergence > 2.2 {
		alpha -= 0.030
	}
	if divergence < -2.0 {
		alpha -= 0.020
	}
	return alpha
}

func r44RuntimeDemandBucket(multiple float64) string {
	if multiple <= 0 {
		return "unknown"
	}
	switch {
	case multiple > 2800:
		return "extreme"
	case multiple > 750:
		return "high"
	case multiple > 140:
		return "mid"
	default:
		return "low"
	}
}

func r44RuntimeSameBatchCapitalAlpha(candidate CandidateSnapshot, batchCandidates []CandidateSnapshot) float64 {
	if len(batchCandidates) < 2 {
		return 0
	}
	rankPct := candidate.SameBatchPublicSubscriptionRankPct
	if rankPct == 0 {
		rankPct = r44RuntimePercentileRank(candidate.PublicSubscriptionMultiple, batchCandidates, func(c CandidateSnapshot) float64 { return c.PublicSubscriptionMultiple })
	}
	demandShare := r44RuntimeSafeRatio(candidate.SameBatchPublicDemandHKD, candidate.SameBatchTotalPublicDemandHKD)
	alpha := (rankPct - 0.50) * 0.09
	if demandShare > 0 && candidate.SameBatchOfferSizeShare > 0 {
		alpha += quant.ClipFloat64((demandShare-candidate.SameBatchOfferSizeShare)*0.18, -0.06, 0.08)
	}
	if candidate.SameBatchOfferSizeShare >= 0.55 && rankPct < 0.65 {
		alpha -= 0.055
	}
	if candidate.SameBatchIPOCount >= 4 && rankPct < 0.35 {
		alpha -= 0.035
	}
	return alpha
}

func r44RuntimeTopKBoundaryCorrection(candidate CandidateSnapshot, batchCandidates []CandidateSnapshot) float64 {
	if len(batchCandidates) < 3 {
		return 0
	}
	publicRank := r44RuntimePercentileRank(candidate.PublicSubscriptionMultiple, batchCandidates, func(c CandidateSnapshot) float64 { return c.PublicSubscriptionMultiple })
	marginRank := r44RuntimePercentileRank(candidate.MarginSubscriptionMultiple, batchCandidates, func(c CandidateSnapshot) float64 { return c.MarginSubscriptionMultiple })
	sizeRank := r44RuntimePercentileRank(-math.Log1p(math.Max(0, candidate.OfferSizeHKD)), batchCandidates, func(c CandidateSnapshot) float64 {
		return -math.Log1p(math.Max(0, c.OfferSizeHKD))
	})
	sponsorRank := r44RuntimePercentileRank(candidate.SponsorScore, batchCandidates, func(c CandidateSnapshot) float64 { return c.SponsorScore })
	score := 0.48*publicRank + 0.22*marginRank + 0.20*sizeRank + 0.10*sponsorRank
	if score >= 0.72 {
		return 0.070
	}
	if score >= 0.62 {
		return 0.035
	}
	if score <= 0.30 {
		return -0.060
	}
	if score <= 0.40 {
		return -0.030
	}
	return 0
}

func r44RuntimePercentileRank(value float64, candidates []CandidateSnapshot, getter func(CandidateSnapshot) float64) float64 {
	if len(candidates) <= 1 {
		return 0.5
	}
	less := 0
	total := 0
	for _, candidate := range candidates {
		other := getter(candidate)
		if math.IsNaN(other) || math.IsInf(other, 0) {
			continue
		}
		total++
		if other < value {
			less++
		}
	}
	if total <= 1 {
		return 0.5
	}
	return float64(less) / float64(total-1)
}

func r44RuntimeSafeRatio(numerator, denominator float64) float64 {
	if denominator == 0 || math.IsNaN(denominator) || math.IsInf(denominator, 0) {
		return 0
	}
	return numerator / denominator
}

func r44RuntimeBreakRiskScore(candidate CandidateSnapshot) float64 {
	risk := r44RuntimeBaseBreakPenalty(candidate) * 1.6
	divergence := math.Abs(math.Log1p(math.Max(0, candidate.PublicSubscriptionMultiple)) - math.Log1p(math.Max(0, candidate.MarginSubscriptionMultiple)))
	if divergence >= 2.2 {
		risk += 0.16
	}
	if candidate.PublicSubscriptionMultiple >= 900 && candidate.MarginSubscriptionMultiple < 80 {
		risk += 0.18
	}
	if candidate.MarginSubscriptionMultiple <= 0 && candidate.PublicSubscriptionMultiple >= 250 {
		risk += 0.24
	}
	if candidate.MarginSubscriptionMultiple <= 0 && candidate.PublicSubscriptionMultiple >= 700 {
		risk += 0.12
	}
	if r44RuntimeOfferSizeBucket(candidate.OfferSizeHKD) == "large" {
		risk += 0.12
	}
	if candidate.SameBatchOfferSizeShare >= 0.45 && candidate.SameBatchPublicSubscriptionRankPct < 0.65 {
		risk += 0.16
	}
	if candidate.SponsorScore > 0 && candidate.SponsorScore < 0.38 {
		risk += 0.10
	}
	if r44RuntimeTailBonus(candidate) >= 0.10 {
		risk -= 0.20
	}
	return quant.ClipFloat64(risk, 0, 1)
}

func r44RuntimeTailRecoveryScore(candidate CandidateSnapshot) float64 {
	score := r44RuntimeTailBonus(candidate) * 2.8
	if candidate.SameBatchPublicSubscriptionRankPct >= 0.75 {
		score += 0.18
	}
	if candidate.PublicSubscriptionMultiple >= 1000 && candidate.MarginSubscriptionMultiple >= 120 {
		score += 0.18
	}
	if r44RuntimeOfferSizeBucket(candidate.OfferSizeHKD) == "small" {
		score += 0.10
	}
	if candidate.SponsorScore >= 0.65 {
		score += 0.08
	}
	if r44RuntimeBreakRiskScore(candidate) >= 0.55 {
		score -= 0.18
	}
	return quant.ClipFloat64(score, 0, 1)
}

func r44RuntimeBaseBreakPenalty(candidate CandidateSnapshot) float64 {
	penalty := 0.0
	if r44RuntimeMarketState(candidate) == "cold" {
		penalty += 0.060
	}
	if candidate.RecentIPOBreakRate >= 0.45 {
		penalty += 0.070
	}
	if r44RuntimeOfferSizeBucket(candidate.OfferSizeHKD) == "large" {
		penalty += 0.040
	}
	if candidate.IsSpecialist18C {
		penalty += 0.035
	}
	if candidate.SponsorScore > 0 && candidate.SponsorScore < 0.35 {
		penalty += 0.035
	}
	publicLog := math.Log1p(math.Max(0, candidate.PublicSubscriptionMultiple))
	marginLog := math.Log1p(math.Max(0, candidate.MarginSubscriptionMultiple))
	if publicLog-marginLog > 2.4 || marginLog-publicLog > 2.2 {
		penalty += 0.045
	}
	return math.Min(0.20, penalty)
}

func r44RuntimeMarketState(candidate CandidateSnapshot) string {
	if candidate.RecentIPOAvgReturn >= 0.20 || candidate.RecentIPOMomentum >= 0.10 {
		return "hot"
	}
	if candidate.RecentIPOAvgReturn <= -0.05 || candidate.RecentIPOBreakRate >= 0.45 || candidate.RecentIPOMomentum <= -0.05 {
		return "cold"
	}
	return "neutral"
}

func r44RuntimeTailBonus(candidate CandidateSnapshot) float64 {
	if r44RuntimeMarketState(candidate) != "hot" && candidate.RecentIPOAvgReturn < 0.20 {
		return 0
	}
	alpha := 0.0
	if candidate.PublicSubscriptionMultiple >= 800 && candidate.MarginSubscriptionMultiple >= 100 {
		alpha += 0.055
	}
	if candidate.PublicSubscriptionMultiple >= 2500 && candidate.SameBatchPublicSubscriptionRankPct >= 0.70 {
		alpha += 0.060
	}
	if r44RuntimeOfferSizeBucket(candidate.OfferSizeHKD) == "small" {
		alpha += 0.025
	}
	if candidate.SponsorScore >= 0.65 {
		alpha += 0.025
	}
	return math.Min(0.14, alpha)
}

func r44RuntimeOfferSizeBucket(offerSizeHKD float64) string {
	switch {
	case offerSizeHKD >= 5_000_000_000:
		return "large"
	case offerSizeHKD > 0 && offerSizeHKD < 500_000_000:
		return "small"
	default:
		return "mid"
	}
}

func ridgeReturnPrediction(candidate CandidateSnapshot, config ModelConfig) (float64, bool) {
	if config.ModelKind != ModelKindRidgeV1 && config.ModelKind != ModelKindMarketRegimeAlphaReturn {
		return 0, false
	}
	if len(config.ReturnCoefficients) == 0 || len(config.ReturnFeatureNames) != len(config.ReturnCoefficients) {
		return 0, false
	}
	rawPrediction := dot(config.ReturnCoefficients, ridgeV1ReturnFeaturesForNames(candidate, config.ReturnFeatureNames))
	prediction := calibratedReturnPrediction(rawPrediction, config)
	if candidate.Stage == StageGreyMarket && candidate.GreyMarketReturn != 0 {
		prediction = 0.45*prediction + 0.55*candidate.GreyMarketReturn
	}
	return prediction, true
}

func heuristicReturnPrediction(candidate CandidateSnapshot, config ModelConfig, demand, quality, market, valuation float64) (float64, float64) {
	returnScore := config.ReturnIntercept +
		config.DemandWeight*demand +
		config.QualityWeight*quality +
		config.MarketWeight*market +
		config.ValuationWeight*valuation
	if candidate.Stage == StageGreyMarket && candidate.GreyMarketReturn != 0 {
		returnScore = 0.45*returnScore + 0.55*quant.ClipFloat64(candidate.GreyMarketReturn/0.35, -1.5, 1.5)
	}
	return returnScore, math.Tanh(returnScore) * config.ReturnScalePct
}

func marketRegimeAlphaProductionPrediction(candidate CandidateSnapshot, config ModelConfig, demand, quality, market, valuation float64) float64 {
	_, heuristicPrediction := heuristicReturnPrediction(candidate, config, demand, quality, market, valuation)
	ridgePrediction, hasRidge := ridgeReturnPrediction(candidate, ModelConfig{
		ModelKind:                  ModelKindRidgeV1,
		ReturnFeatureNames:         config.ReturnFeatureNames,
		ReturnCoefficients:         config.ReturnCoefficients,
		ReturnCalibrationIntercept: config.ReturnCalibrationIntercept,
		ReturnCalibrationSlope:     config.ReturnCalibrationSlope,
	})
	fallback := heuristicPrediction
	if hasRidge {
		fallback = ridgePrediction
	}
	prior, ok := marketRegimePriorV2ProductionPrediction(candidate, fallback)
	if !ok {
		return fallback
	}
	if hasRidge && returnModuleEnabled(config, "ridge_residual_alpha") && config.ReturnAlphaWeight > 0 {
		clip := config.ReturnAlphaClip
		if clip <= 0 {
			clip = 0.20
		}
		alphaAdjustment := quant.ClipFloat64((ridgePrediction-prior)*config.ReturnAlphaWeight, -clip, clip)
		return quant.ClipFloat64(prior+alphaAdjustment, -1.5, 2.5)
	}
	return prior
}

func marketRegimePriorV2ProductionPrediction(candidate CandidateSnapshot, fallback float64) (float64, bool) {
	hasMarketPrior := candidate.RecentIPOCount30D >= 3 || candidate.RecentIPOAvgReturn != 0 || candidate.RecentIPOMomentum != 0 || candidate.RecentIPOBreakRate != 0
	if !hasMarketPrior {
		return fallback, false
	}
	base := candidate.RecentIPOAvgReturn
	if base == 0 && fallback != 0 {
		base = fallback
	}
	publicAdj := returnDemandAdjustment(candidate.PublicSubscriptionMultiple)
	marginAdj := 0.55 * returnDemandAdjustment(candidate.MarginSubscriptionMultiple)
	sizeAdj := returnOfferSizeAdjustment(candidate.OfferSizeHKD)
	breakPenalty := quant.ClipFloat64(candidate.RecentIPOBreakRate, 0, 1) * 0.08
	momentumAdj := quant.ClipFloat64(candidate.RecentIPOMomentum, -0.25, 0.25) * 0.25
	sponsorAdj := 0.0
	if candidate.SponsorHistoryConfidence > 0 {
		sponsorAdj = quant.ClipFloat64(candidate.SponsorHistoryAlpha, -0.20, 0.20) * quant.ClipFloat64(candidate.SponsorHistoryConfidence, 0, 1) * 0.20
	}
	prediction := base + publicAdj + marginAdj + sizeAdj + momentumAdj + sponsorAdj - breakPenalty
	if candidate.Stage == StageGreyMarket && candidate.GreyMarketReturn != 0 {
		prediction = 0.45*prediction + 0.55*candidate.GreyMarketReturn
	}
	return quant.ClipFloat64(prediction, -1.5, 2.5), true
}

func returnDemandAdjustment(multiple float64) float64 {
	switch {
	case multiple >= 2800:
		return 0.16
	case multiple >= 750:
		return 0.10
	case multiple >= 140:
		return 0.04
	case multiple > 0:
		return -0.04
	default:
		return 0
	}
}

func returnOfferSizeAdjustment(offerSizeHKD float64) float64 {
	switch {
	case offerSizeHKD >= 5_000_000_000:
		return -0.04
	case offerSizeHKD > 0 && offerSizeHKD < 500_000_000:
		return 0.03
	default:
		return 0
	}
}

func lossProbability(candidate CandidateSnapshot, config ModelConfig, returnScore, expectedReturnPct float64) float64 {
	if config.ModelKind == ModelKindRidgeV1 && len(config.LossCoefficients) > 0 && len(config.LossFeatureNames) == len(config.LossCoefficients) {
		return logistic(dot(config.LossCoefficients, ridgeV1LossFeaturesForNames(candidate, expectedReturnPct, config.LossFeatureNames)))
	}
	return logistic(config.LossIntercept + config.LossReturnWeight*returnScore + config.LossBreakRateWeight*quant.ClipFloat64(candidate.RecentIPOBreakRate, 0, 1))
}

func calibratedReturnPrediction(rawPrediction float64, config ModelConfig) float64 {
	if config.ReturnCalibrationSlope <= 0 || math.IsNaN(config.ReturnCalibrationSlope) || math.IsInf(config.ReturnCalibrationSlope, 0) {
		return rawPrediction
	}
	if math.IsNaN(config.ReturnCalibrationIntercept) || math.IsInf(config.ReturnCalibrationIntercept, 0) {
		return rawPrediction
	}
	return quant.ClipFloat64(config.ReturnCalibrationIntercept+config.ReturnCalibrationSlope*rawPrediction, -1.5, 2.5)
}

func returnPredictionSource(config ModelConfig) string {
	if isR48ReturnModel(config) {
		return "r48_segment_scale_runtime"
	}
	if isR44ReturnModel(config) {
		return "r44_sparse_gated_runtime"
	}
	if config.ModelKind == ModelKindMarketRegimeAlphaReturn {
		return "market_regime_alpha_production"
	}
	if config.ModelKind == ModelKindRidgeV1 && len(config.ReturnCoefficients) > 0 && len(config.ReturnFeatureNames) == len(config.ReturnCoefficients) {
		return "ridge_v1_affine_calibrated"
	}
	return "heuristic_rule_baseline"
}

func returnPredictionFeatureNames(config ModelConfig) []string {
	if isR48ReturnModel(config) {
		return []string{"r40_runtime_rank_base", "public_subscription_multiple", "same_batch_ipo_count", "same_batch_public_subscription_rank_pct", "same_batch_offer_size_share", "same_batch_public_demand_hkd", "same_batch_total_public_demand_hkd", "recent_ipo_avg_return", "recent_ipo_momentum", "recent_ipo_break_rate", "offer_size_hkd", "sponsor_score", "a_share_listed", "h_a_premium_pct"}
	}
	if isR44ReturnModel(config) {
		return []string{"r41_sparse_gated_r40_alpha", "public_subscription_multiple", "margin_subscription_multiple", "same_batch_public_subscription_rank_pct", "same_batch_offer_size_share", "same_batch_public_demand_hkd", "same_batch_total_public_demand_hkd", "recent_ipo_avg_return", "recent_ipo_momentum", "recent_ipo_break_rate", "offer_size_hkd", "sponsor_score", "a_share_listed", "h_a_premium_pct"}
	}
	if config.ModelKind == ModelKindMarketRegimeAlphaReturn {
		return []string{"market_regime_prior_v2", "recent_ipo_avg_return", "recent_ipo_momentum", "recent_ipo_break_rate", "public_subscription_multiple", "margin_subscription_multiple", "offer_size_hkd", "sponsor_history_alpha", "a_share_listed", "h_a_premium_pct"}
	}
	if config.ModelKind == ModelKindRidgeV1 && len(config.ReturnFeatureNames) > 0 && len(config.ReturnFeatureNames) == len(config.ReturnCoefficients) {
		return copyStrings(config.ReturnFeatureNames)
	}
	return []string{"demand_score", "quality_score", "market_score", "valuation_score", "a_share_listed", "h_a_premium_pct"}
}

func returnPredictionLeakageRisk(config ModelConfig) string {
	if isR48ReturnModel(config) {
		return "live_features_only_r48_frozen_segment_scale_with_train_validation_test_guard"
	}
	if isR44ReturnModel(config) {
		return "live_features_only_r44_runtime_rank_score_sidecar"
	}
	if config.ModelKind == ModelKindMarketRegimeAlphaReturn {
		return "live_features_only_market_regime_prior_v2_with_ridge_or_heuristic_fallback"
	}
	if config.ModelKind == ModelKindRidgeV1 && len(config.ReturnCoefficients) > 0 && len(config.ReturnFeatureNames) == len(config.ReturnCoefficients) {
		return "live_features_only_but_training_must_use_walk_forward_for_sponsor_and_batch_history"
	}
	return "low_rule_baseline"
}

func returnPredictionLiveSafe(config ModelConfig) bool {
	features := returnPredictionFeatureNames(config)
	for _, name := range features {
		switch name {
		case "one_lot_success_rate", "actual_allocation_rate", "actual_exit_return_pct", "actual_week1_return_pct":
			return false
		}
	}
	return true
}

func returnModelVersion(config ModelConfig) string {
	if config.ModelKind == ModelKindMarketRegimeAlphaReturn {
		if strings.TrimSpace(config.ReturnModelVersion) != "" {
			return config.ReturnModelVersion
		}
		return ReturnModelVersionV1AlphaSeeking
	}
	return ""
}

func returnEnabledModules(config ModelConfig) []string {
	if config.ModelKind == ModelKindMarketRegimeAlphaReturn {
		if isR48ReturnModel(config) && len(config.ReturnEnabledModules) == 0 {
			return []string{"r48_segment_scale_runtime", "r40_runtime_rank_base", "market_regime_prior_v2_production"}
		}
		if isR44ReturnModel(config) && len(config.ReturnEnabledModules) == 0 {
			return []string{"market_regime_prior_v2_production", "r41_sparse_gate", "r44_rank_score_sidecar"}
		}
		if len(config.ReturnEnabledModules) > 0 {
			return copyStrings(config.ReturnEnabledModules)
		}
		return []string{"market_regime_prior_v2_production"}
	}
	return nil
}

func returnDisabledModules(config ModelConfig) []string {
	if config.ModelKind == ModelKindMarketRegimeAlphaReturn {
		if isR48ReturnModel(config) && len(config.ReturnDisabledModules) == 0 {
			return []string{"alpha_overlay", "batch_rank", "break_tail", "global_break_penalty"}
		}
		if isR44ReturnModel(config) && len(config.ReturnDisabledModules) == 0 {
			return []string{"alpha_overlay", "batch_rank", "break_tail", "global_break_penalty"}
		}
		if len(config.ReturnDisabledModules) > 0 {
			return copyStrings(config.ReturnDisabledModules)
		}
		return []string{"alpha_overlay", "batch_rank", "break_tail"}
	}
	return nil
}

func returnModuleEnabled(config ModelConfig, module string) bool {
	for _, enabled := range config.ReturnEnabledModules {
		if enabled == module {
			return true
		}
	}
	return false
}

func returnAlphaReason(config ModelConfig) string {
	if returnModuleEnabled(config, "ridge_residual_alpha") {
		return "ridge_residual_alpha_enabled_from_backtest_guard"
	}
	return "alpha_disabled_no_business_lift"
}

func returnPriorModel(config ModelConfig) string {
	if isR48ReturnModel(config) {
		return "r40_topk_boundary_demand_batch_tail_alpha"
	}
	if isR44ReturnModel(config) {
		return "r41_sparse_gated_r40_alpha"
	}
	if config.ModelKind == ModelKindMarketRegimeAlphaReturn {
		return "market_regime_prior_v2"
	}
	return ""
}

func returnPriorBucketKey(candidate CandidateSnapshot) string {
	return strings.Join([]string{
		marketRegimeState(candidate),
		returnBucket(candidate.PublicSubscriptionMultiple),
		returnBucket(candidate.MarginSubscriptionMultiple),
		returnOfferSizeBucket(candidate.OfferSizeHKD),
	}, ":")
}

func returnPriorFallbackLevel(candidate CandidateSnapshot) string {
	if candidate.RecentIPOCount30D >= 3 || candidate.RecentIPOAvgReturn != 0 || candidate.RecentIPOMomentum != 0 || candidate.RecentIPOBreakRate != 0 {
		return "market_regime_prior_v2_production"
	}
	return "current_ridge_or_heuristic"
}

func returnFinalFallbackModel(config ModelConfig) string {
	if isR48ReturnModel(config) {
		return "r40_topk_boundary_demand_batch_tail_alpha"
	}
	if isR44ReturnModel(config) {
		return "r41_sparse_gated_r40_alpha"
	}
	if config.ModelKind == ModelKindMarketRegimeAlphaReturn && len(config.ReturnCoefficients) > 0 && len(config.ReturnFeatureNames) == len(config.ReturnCoefficients) {
		return "ridge_v1_affine_calibrated"
	}
	return "heuristic_rule_baseline"
}

func returnFallbackChain(config ModelConfig) []string {
	if config.ModelKind == ModelKindMarketRegimeAlphaReturn {
		if isR48ReturnModel(config) {
			return []string{"r48_segment_scale_runtime", "r40_topk_boundary_demand_batch_tail_alpha", "market_regime_alpha_production", "market_regime_prior_v2", "ridge_v1_affine_calibrated", "heuristic_rule_baseline"}
		}
		if isR44ReturnModel(config) {
			return []string{"r44_rank_score_sidecar", "r41_sparse_gated_r40_alpha", "market_regime_alpha_production", "market_regime_prior_v2", "ridge_v1_affine_calibrated", "heuristic_rule_baseline"}
		}
		if len(config.ReturnFallbackChain) > 0 {
			return copyStrings(config.ReturnFallbackChain)
		}
		chain := []string{"market_regime_alpha_production", "market_regime_prior_v2", returnFinalFallbackModel(config)}
		if chain[len(chain)-1] != "heuristic_rule_baseline" {
			chain = append(chain, "heuristic_rule_baseline")
		}
		return chain
	}
	if config.ModelKind == ModelKindRidgeV1 {
		return []string{"ridge_v1_affine_calibrated", "heuristic_rule_baseline"}
	}
	return []string{"heuristic_rule_baseline"}
}

func marketRegimeState(candidate CandidateSnapshot) string {
	if candidate.RecentIPOAvgReturn >= 0.20 || candidate.RecentIPOMomentum >= 0.10 {
		return "hot"
	}
	if candidate.RecentIPOAvgReturn <= -0.05 || candidate.RecentIPOBreakRate >= 0.45 || candidate.RecentIPOMomentum <= -0.05 {
		return "cold"
	}
	return "neutral"
}

func returnBucket(multiple float64) string {
	switch {
	case multiple >= 2800:
		return "extreme"
	case multiple >= 750:
		return "high"
	case multiple >= 140:
		return "mid"
	case multiple > 0:
		return "low"
	default:
		return "unknown"
	}
}

func returnOfferSizeBucket(offerSizeHKD float64) string {
	switch {
	case offerSizeHKD >= 5_000_000_000:
		return "large"
	case offerSizeHKD > 0 && offerSizeHKD < 500_000_000:
		return "small"
	case offerSizeHKD > 0:
		return "medium"
	default:
		return "unknown"
	}
}

func demandScore(candidate CandidateSnapshot) float64 {
	margin := scaledMultiple(candidate.MarginSubscriptionMultiple, 150)
	public := scaledMultiple(candidate.PublicSubscriptionMultiple, 250)
	international := scaledMultiple(candidate.InternationalSubscriptionMultiple, 30)
	grey := quant.ClipFloat64(candidate.GreyMarketReturn/0.25, -1.5, 1.5)

	score := 0.45*margin + 0.35*public + 0.20*international
	if candidate.Stage == StageGreyMarket {
		score = 0.65*score + 0.35*grey
	}
	return quant.ClipFloat64(score, -1.5, 1.5)
}

func qualityScore(candidate CandidateSnapshot) float64 {
	growth := quant.ClipFloat64(candidate.RevenueGrowth/0.80, -1, 1.5)
	grossMargin := quant.ClipFloat64((candidate.GrossMargin-0.30)/0.35, -1, 1)
	netMargin := quant.ClipFloat64(candidate.NetMargin/0.25, -1, 1)
	cashFlow := quant.ClipFloat64(candidate.OperatingCashFlowMargin/0.25, -1, 1)
	sponsor := quant.ClipFloat64(candidate.SponsorScore*2-1, -1, 1)
	underwriter := quant.ClipFloat64(candidate.UnderwriterScore*2-1, -1, 1)
	cornerstone := quant.ClipFloat64((candidate.CornerstonePct-0.20)/0.35, -0.5, 1)
	oldSharePenalty := quant.ClipFloat64(candidate.OldSharePct/0.35, 0, 1)

	return quant.ClipFloat64(
		0.20*growth+
			0.15*grossMargin+
			0.15*netMargin+
			0.15*cashFlow+
			0.15*sponsor+
			0.10*underwriter+
			0.10*cornerstone-
			0.15*oldSharePenalty,
		-1.5,
		1.5,
	)
}

func marketScore(candidate CandidateSnapshot) float64 {
	momentum := 0.25*candidate.HSI20DLogReturn + 0.35*candidate.HSTECH20DLogReturn + 0.40*candidate.Sector20DLogReturn
	momentumScore := quant.ClipFloat64(momentum/0.12, -1.5, 1.5)
	recentReturn := quant.ClipFloat64(candidate.RecentIPOAvgReturn/0.20, -1.5, 1.5)
	winRate := quant.ClipFloat64(candidate.RecentIPOWinRate*2-1, -1, 1)
	breakRatePenalty := quant.ClipFloat64(candidate.RecentIPOBreakRate, 0, 1)
	volPenalty := quant.ClipFloat64(candidate.MarketVolatility21D/0.035, 0, 1.5)
	recentMomentum := quant.ClipFloat64(candidate.RecentIPOMomentum/0.15, -1.5, 1.5)
	recentIPOVolPenalty := quant.ClipFloat64(candidate.RecentIPOReturnVolatility/0.30, 0, 1.5)
	calendarScore := quant.ClipFloat64((candidate.RecentIPOCount30D-2)/8, -0.5, 1)

	return quant.ClipFloat64(
		0.30*momentumScore+
			0.25*recentReturn+
			0.15*winRate+
			0.10*recentMomentum+
			0.05*calendarScore-
			0.25*breakRatePenalty-
			0.10*volPenalty-
			0.10*recentIPOVolPenalty,
		-1.5,
		1.5,
	)
}

func valuationScore(candidate CandidateSnapshot) float64 {
	psScore := 0.0
	if candidate.PriceToSales > 0 {
		psScore = -quant.ClipFloat64(math.Log1p(candidate.PriceToSales)/math.Log1p(30), 0, 1)
	}
	peScore := 0.0
	if candidate.PriceToEarnings > 0 {
		peScore = -quant.ClipFloat64(math.Log1p(candidate.PriceToEarnings)/math.Log1p(80), 0, 1)
	}
	sizeScore := 0.0
	if candidate.MarketCapHKD > 0 {
		sizeScore = quant.ClipFloat64(math.Log1p(candidate.MarketCapHKD/1_000_000_000)/math.Log1p(80), 0, 1)
	}
	offerRatio := candidate.OfferToMarketCapPct
	if offerRatio <= 0 && candidate.OfferSizeHKD > 0 && candidate.MarketCapHKD > 0 {
		offerRatio = candidate.OfferSizeHKD / candidate.MarketCapHKD
	}
	offerOverhangPenalty := quant.ClipFloat64((offerRatio-0.10)/0.25, -0.5, 1)
	return quant.ClipFloat64(0.35*psScore+0.25*peScore+0.25*sizeScore-0.15*offerOverhangPenalty, -1, 1)
}

func estimateAllocationRate(candidate CandidateSnapshot, applicationAmountHKD float64) float64 {
	return EstimateAllocation(allocationInputFromCandidate(candidate, applicationAmountHKD)).ExpectedAllocationRate
}

func applicationAmountHKD(candidate CandidateSnapshot, availableCashHKD float64, config ModelConfig) float64 {
	return applicationAmountFromCashReserveHKD(candidate, availableCashHKD*config.MaxCashPctPerIPO, config)
}

func applicationAmountFromCashReserveHKD(candidate CandidateSnapshot, cashReserveHKD float64, config ModelConfig) float64 {
	lotAmount := boardLotAmount(candidate)
	if lotAmount <= 0 || cashReserveHKD <= 0 {
		return 0
	}

	leverage := financingLeverage(config)
	fixedFee := fixedApplicationFeeHKD(config)
	if cashReserveHKD <= fixedFee {
		return 0
	}

	capAmount := (cashReserveHKD - fixedFee) * leverage
	if config.MaxApplicationHKD > 0 {
		capAmount = math.Min(capAmount, config.MaxApplicationHKD)
	}
	maxLotsByCash := int(capAmount / lotAmount)
	maxLots := maxLotsByCash
	if config.MaxApplicationLots > 0 {
		maxLots = minInt(maxLotsByCash, config.MaxApplicationLots)
	}
	if topHeadLots := topHeadLotsCapForCandidate(candidate); topHeadLots > 0 && topHeadLots < maxLots {
		maxLots = topHeadLots
	}
	if maxLots < config.MinApplicationLots {
		return 0
	}
	if len(candidate.ApplicationLotTiers) > 0 {
		return applicationAmountFromLotTier(candidate, maxLots, config)
	}
	return float64(maxLots) * lotAmount
}

func boardLotAmount(candidate CandidateSnapshot) float64 {
	if candidate.OfferPriceHKD <= 0 || candidate.BoardLotSize <= 0 {
		return 0
	}
	return candidate.OfferPriceHKD * float64(candidate.BoardLotSize)
}

func applicationAmountFromLotTier(candidate CandidateSnapshot, maxLots int, config ModelConfig) float64 {
	lotAmount := boardLotAmount(candidate)
	if lotAmount <= 0 || maxLots < config.MinApplicationLots {
		return 0
	}

	selectedLots := 0
	for _, lots := range NormalizeApplicationLotTiersWithSource(candidate.ApplicationLotTiers, candidate.ApplicationLotTiersSource) {
		if lots < config.MinApplicationLots || lots > maxLots {
			continue
		}
		if config.MaxApplicationLots > 0 && lots > config.MaxApplicationLots {
			continue
		}
		if lots > selectedLots {
			selectedLots = lots
		}
	}
	if selectedLots == 0 {
		return 0
	}
	return float64(selectedLots) * lotAmount
}

func topHeadLotsCapForCandidate(candidate CandidateSnapshot) int {
	return topHeadLimit(AllocationInput{
		OfferPriceHKD:    candidate.OfferPriceHKD,
		OfferSizeHKD:     candidate.OfferSizeHKD,
		LotSize:          candidate.BoardLotSize,
		PublicOfferRatio: candidate.PublicOfferPct,
	}).TopHeadLotsCap
}

func applicationLots(candidate CandidateSnapshot, applicationAmountHKD float64) int {
	lotAmount := boardLotAmount(candidate)
	if lotAmount <= 0 || applicationAmountHKD <= 0 {
		return 0
	}
	return int(math.Round(applicationAmountHKD / lotAmount))
}

func EstimatedCostPct(candidate CandidateSnapshot, params Params) float64 {
	return estimatedCostPct(candidate, clampConfig(params.Config))
}

func EstimatedCostPctForExecution(candidate CandidateSnapshot, params Params, executionMode string) float64 {
	return estimatedCostPct(candidate, executionConfig(clampConfig(params.Config), executionMode))
}

func estimatedCostPct(candidate CandidateSnapshot, config ModelConfig) float64 {
	return estimatedFinancingCostPct(candidate, config) + estimatedAllocationCostPct(candidate, config)
}

func EstimatedCostHKDForExecution(candidate CandidateSnapshot, applicationAmountHKD, allocationRate float64, params Params, executionMode string) float64 {
	return estimatedCostHKD(candidate, applicationAmountHKD, allocationRate, executionConfig(clampConfig(params.Config), executionMode))
}

func estimatedCostHKD(candidate CandidateSnapshot, applicationAmountHKD, allocationRate float64, config ModelConfig) float64 {
	if applicationAmountHKD <= 0 {
		return 0
	}
	allocationRate = quant.ClipFloat64(allocationRate, 0, 1)
	allocatedHKD := applicationAmountHKD * allocationRate
	return applicationAmountHKD*estimatedFinancingCostPct(candidate, config) +
		allocatedHKD*estimatedAllocationCostPct(candidate, config) +
		fixedApplicationFeeHKD(config)
}

func estimatedFinancingCostPct(_ CandidateSnapshot, _ ModelConfig) float64 {
	return 0
}

func estimatedAllocationCostPct(candidate CandidateSnapshot, config ModelConfig) float64 {
	return math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct) + config.LiquidityPenaltyPct
}

func FixedApplicationFeeHKD(params Params) float64 {
	return fixedApplicationFeeHKD(clampConfig(params.Config))
}

func FixedApplicationFeeHKDForExecution(params Params, executionMode string) float64 {
	return fixedApplicationFeeHKD(executionConfig(clampConfig(params.Config), executionMode))
}

func CashRequiredForApplicationHKD(applicationAmountHKD float64, params Params) float64 {
	return cashRequiredForApplicationHKD(applicationAmountHKD, clampConfig(params.Config))
}

func CashRequiredForIntentHKD(intent SubscriptionIntent, params Params) float64 {
	return cashRequiredForIntentHKD(intent, clampConfig(params.Config))
}

func cashRequiredForIntentHKD(intent SubscriptionIntent, config ModelConfig) float64 {
	if intent.CashRequiredHKD > 0 {
		return intent.CashRequiredHKD
	}
	return cashRequiredForApplicationHKD(intent.ApplicationAmountHKD, executionConfig(config, intent.ExecutionMode))
}

func executionConfig(config ModelConfig, executionMode string) ModelConfig {
	if executionMode == ExecutionModeCash || financingLeverage(config) <= 1 {
		return cashExecutionConfig(config)
	}
	return config
}

func cashExecutionConfig(config ModelConfig) ModelConfig {
	config.FinancingLeverage = 1
	config.FixedApplicationFee = 0
	return config
}

func financingLeverage(config ModelConfig) float64 {
	if config.FinancingLeverage <= 0 {
		return DefaultParams().Config.FinancingLeverage
	}
	return math.Max(1, config.FinancingLeverage)
}

func fixedApplicationFeeHKD(config ModelConfig) float64 {
	if financingLeverage(config) <= 1 {
		return 0
	}
	return math.Max(0, config.FixedApplicationFee)
}

func cashRequiredForApplicationHKD(applicationAmountHKD float64, config ModelConfig) float64 {
	if applicationAmountHKD <= 0 {
		return 0
	}
	return applicationAmountHKD/financingLeverage(config) + fixedApplicationFeeHKD(config)
}

func equivalentFeePct(fee, applicationAmount float64) float64 {
	if fee <= 0 || applicationAmount <= 0 {
		return 0
	}
	return fee / applicationAmount
}

func scaledMultiple(v, reference float64) float64 {
	if v <= 0 || reference <= 0 {
		return 0
	}
	return quant.ClipFloat64(math.Log1p(v)/math.Log1p(reference), 0, 1.5)
}

func scaledHKD(v, reference float64) float64 {
	if v <= 0 || reference <= 0 {
		return 0
	}
	return quant.ClipFloat64(math.Log1p(v/reference)/math.Log1p(10), 0, 2)
}

func logistic(v float64) float64 {
	return 1 / (1 + math.Exp(-v))
}

func roundHKD(v float64) float64 {
	return math.Round(v*100) / 100
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}
