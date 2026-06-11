package hkipo

import (
	"encoding/json"
	"fmt"
	"math"
	"testing"
)

func TestRidgePredictionUsesParamPackFeatureNamesForBackwardCompatibility(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	oldFeatureNames := copyStrings(ridgeV1ReturnFeatureNames[:23])
	params.Config.ReturnFeatureNames = oldFeatureNames
	params.Config.ReturnCoefficients = make([]float64, len(oldFeatureNames))
	params.Config.ReturnCoefficients[0] = -0.05
	params.Config.ReturnCoefficients[1] = 0.20

	candidate := CandidateSnapshot{
		StockCode:                  "old",
		Stage:                      StagePreSubscription,
		OfferPriceHKD:              10,
		BoardLotSize:               100,
		PublicSubscriptionMultiple: 250,
	}
	returnScore, expectedReturnPct := expectedReturn(candidate, params.Config, 0, 0, 0, 0)

	if returnScore <= 0 {
		t.Fatalf("expected legacy feature-name param pack to stay active, got return_score %.4f", returnScore)
	}
	if expectedReturnPct != returnScore {
		t.Fatalf("expected ridge prediction to pass through without legacy tanh fallback, got %.4f vs %.4f", expectedReturnPct, returnScore)
	}
}

func TestMarketRegimeAlphaProductionUsesPriorAndKeepsRidgeFallback(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindMarketRegimeAlphaReturn
	params.Config.ReturnFeatureNames = []string{"intercept"}
	params.Config.ReturnCoefficients = []float64{0.12}

	candidate := CandidateSnapshot{
		StockCode:                  "prior",
		Stage:                      StagePreSubscription,
		OfferPriceHKD:              10,
		BoardLotSize:               100,
		PublicSubscriptionMultiple: 1000,
		MarginSubscriptionMultiple: 800,
		OfferSizeHKD:               300_000_000,
		RecentIPOAvgReturn:         0.20,
		RecentIPOMomentum:          0.08,
		RecentIPOBreakRate:         0.05,
		RecentIPOCount30D:          6,
	}
	_, expectedReturnPct := expectedReturn(candidate, params.Config, 0, 0, 0, 0)
	if expectedReturnPct <= 0.20 {
		t.Fatalf("expected market regime prior to adjust above recent IPO prior, got %.4f", expectedReturnPct)
	}

	noPrior := candidate
	noPrior.RecentIPOAvgReturn = 0
	noPrior.RecentIPOMomentum = 0
	noPrior.RecentIPOBreakRate = 0
	noPrior.RecentIPOCount30D = 0
	returnScore, fallbackReturnPct := expectedReturn(noPrior, params.Config, 0, 0, 0, 0)
	if math.Abs(fallbackReturnPct-0.12) > 1e-9 || math.Abs(returnScore-0.12) > 1e-9 {
		t.Fatalf("expected ridge fallback when market prior is unavailable, got score %.4f return %.4f", returnScore, fallbackReturnPct)
	}
}

func TestMarketRegimeAlphaProductionAppliesRidgeResidualAlpha(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindMarketRegimeAlphaReturn
	params.Config.ReturnFeatureNames = []string{"intercept"}
	params.Config.ReturnCoefficients = []float64{0.80}
	params.Config.ReturnEnabledModules = []string{"market_regime_prior_v2_production", "ridge_residual_alpha"}
	params.Config.ReturnDisabledModules = []string{"batch_rank", "break_tail"}
	params.Config.ReturnAlphaWeight = 0.50
	params.Config.ReturnAlphaClip = 0.20

	candidate := CandidateSnapshot{
		StockCode:                  "alpha",
		Stage:                      StagePreSubscription,
		OfferPriceHKD:              10,
		BoardLotSize:               100,
		PublicSubscriptionMultiple: 1000,
		MarginSubscriptionMultiple: 800,
		OfferSizeHKD:               300_000_000,
		RecentIPOAvgReturn:         0.20,
		RecentIPOMomentum:          0.08,
		RecentIPOBreakRate:         0.05,
		RecentIPOCount30D:          6,
	}
	noAlpha := params.Config
	noAlpha.ReturnEnabledModules = []string{"market_regime_prior_v2_production"}
	_, priorReturnPct := expectedReturn(candidate, noAlpha, 0, 0, 0, 0)
	_, alphaReturnPct := expectedReturn(candidate, params.Config, 0, 0, 0, 0)
	if alphaReturnPct <= priorReturnPct {
		t.Fatalf("expected ridge residual alpha to lift return above prior, got prior %.4f alpha %.4f", priorReturnPct, alphaReturnPct)
	}
	if alphaReturnPct-priorReturnPct > params.Config.ReturnAlphaClip+1e-9 {
		t.Fatalf("expected alpha adjustment to respect clip %.4f, got delta %.4f", params.Config.ReturnAlphaClip, alphaReturnPct-priorReturnPct)
	}
}

func TestMarketRegimeAlphaProductionFallsBackToHeuristicAndEmitsMetadata(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindMarketRegimeAlphaReturn
	params.Config.ApplicationPolicy = ApplicationPolicyEVFilter

	candidate := CandidateSnapshot{
		StockCode:                  "heuristic",
		Stage:                      StagePreSubscription,
		OfferPriceHKD:              10,
		BoardLotSize:               100,
		PublicOfferPct:             0.10,
		PublicSubscriptionMultiple: 120,
		MarginSubscriptionMultiple: 90,
		OfferSizeHKD:               300_000_000,
	}
	demand := demandScore(candidate)
	quality := qualityScore(candidate)
	market := marketScore(candidate)
	valuation := valuationScore(candidate)
	_, expectedHeuristic := heuristicReturnPrediction(candidate, params.Config, demand, quality, market, valuation)
	returnScore, expectedReturnPct := expectedReturn(candidate, params.Config, demand, quality, market, valuation)
	if math.Abs(expectedReturnPct-expectedHeuristic) > 1e-9 || math.Abs(returnScore-expectedHeuristic) > 1e-9 {
		t.Fatalf("expected heuristic fallback when market prior and ridge are unavailable, got score %.4f return %.4f heuristic %.4f", returnScore, expectedReturnPct, expectedHeuristic)
	}

	breakdown := scoreCandidate(candidate, 1_000_000, params.Config)
	intent := intentFromBreakdown(candidate, breakdown, params.Config)
	if got := intent.Metadata["return_actual_model"]; got != "market_regime_alpha_production" {
		t.Fatalf("expected return_actual_model metadata, got %v", got)
	}
	if got := intent.Metadata["return_model_version"]; got != "HKIPO_RETURN_MODEL_V1_0_ALPHA_SEEKING" {
		t.Fatalf("expected return_model_version metadata, got %v", got)
	}
	chain, ok := intent.Metadata["return_fallback_chain"].([]string)
	if !ok || len(chain) == 0 || chain[len(chain)-1] != "heuristic_rule_baseline" {
		t.Fatalf("expected fallback chain ending in heuristic_rule_baseline, got %#v", intent.Metadata["return_fallback_chain"])
	}
}

func TestChampionParamPackDecodePromotesMarketRegimeAlphaReturn(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindMarketRegimeAlphaReturn
	params.Config.ReturnFeatureNames = []string{"intercept"}
	params.Config.ReturnCoefficients = []float64{0.11}
	raw, err := json.Marshal(CalibrationParamPack{Config: params.Config})
	if err != nil {
		t.Fatalf("marshal champion param pack: %v", err)
	}
	decoded, err := DecodeParams(raw)
	if err != nil {
		t.Fatalf("decode champion param pack: %v", err)
	}
	if decoded.Config.ModelKind != ModelKindMarketRegimeAlphaReturn {
		t.Fatalf("expected champion param model kind %s, got %s", ModelKindMarketRegimeAlphaReturn, decoded.Config.ModelKind)
	}
	if decoded.Config.ReturnModelVersion != ReturnModelVersionV1AlphaSeeking {
		t.Fatalf("expected return model version, got %q", decoded.Config.ReturnModelVersion)
	}
	if len(decoded.Config.ReturnEnabledModules) != 1 || decoded.Config.ReturnEnabledModules[0] != "market_regime_prior_v2_production" {
		t.Fatalf("expected prior module enabled, got %#v", decoded.Config.ReturnEnabledModules)
	}
	if len(decoded.Config.ReturnDisabledModules) != 3 {
		t.Fatalf("expected disabled alpha modules, got %#v", decoded.Config.ReturnDisabledModules)
	}
	if len(decoded.Config.ReturnFallbackChain) != 4 || decoded.Config.ReturnFallbackChain[2] != "ridge_v1_affine_calibrated" || decoded.Config.ReturnFallbackChain[3] != "heuristic_rule_baseline" {
		t.Fatalf("expected ridge and heuristic fallback chain, got %#v", decoded.Config.ReturnFallbackChain)
	}
}

func TestLegacyRidgeParamPackStillDecodes(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ReturnFeatureNames = []string{"intercept"}
	params.Config.ReturnCoefficients = []float64{0.09}
	raw, err := EncodeParams(params)
	if err != nil {
		t.Fatalf("encode ridge param pack: %v", err)
	}
	decoded, err := DecodeParams(raw)
	if err != nil {
		t.Fatalf("decode ridge param pack: %v", err)
	}
	if decoded.Config.ModelKind != ModelKindRidgeV1 {
		t.Fatalf("expected ridge model kind, got %s", decoded.Config.ModelKind)
	}
	if decoded.Config.ReturnModelVersion != "" || len(decoded.Config.ReturnFallbackChain) != 0 {
		t.Fatalf("expected legacy ridge pack to avoid market-regime metadata, got version=%q chain=%#v", decoded.Config.ReturnModelVersion, decoded.Config.ReturnFallbackChain)
	}
}

func TestCalibrateStoresReturnAffineCalibrationAndResidualBands(t *testing.T) {
	samples := make([]CalibrationSample, 0, 48)
	for i := 0; i < 48; i++ {
		multiple := 20.0 + float64(i%12)*60
		recent := -0.10 + float64(i%8)*0.04
		target := -0.05 + scaledMultiple(multiple, 250)*0.16 + recent*0.35
		if i%5 == 0 {
			target -= 0.12
		}
		samples = append(samples, CalibrationSample{
			Candidate: CandidateSnapshot{
				StockCode:                  "cal",
				Stage:                      StagePreSubscription,
				OfferPriceHKD:              10,
				BoardLotSize:               100,
				PublicOfferPct:             0.10,
				PublicSubscriptionMultiple: multiple,
				MarginSubscriptionMultiple: multiple * 0.8,
				OneLotSuccessRate:          0.02 + float64(i%4)*0.01,
				RecentIPOAvgReturn:         recent,
				RecentIPOWinRate:           0.45 + float64(i%5)*0.08,
				RecentIPOBreakRate:         0.20 + float64(i%4)*0.10,
				RecentIPOMomentum:          recent * 0.6,
				RecentIPOReturnVolatility:  0.20 + float64(i%6)*0.04,
				SponsorScore:               0.45 + float64(i%6)*0.07,
				UnderwriterScore:           0.40 + float64(i%5)*0.08,
				MarketCapHKD:               2_000_000_000 + float64(i)*120_000_000,
				OfferSizeHKD:               200_000_000,
				DaysLocked:                 6 + i%3,
			},
			Day1ReturnPct: target,
		})
	}

	result, err := Calibrate(samples, CalibrationOptions{RidgeLambda: 0.50, TestRatio: 0.25})
	if err != nil {
		t.Fatalf("calibrate: %v", err)
	}
	config := result.Params.Config
	if config.ModelKind != ModelKindMarketRegimeAlphaReturn {
		t.Fatalf("expected calibrated production return model kind, got %s", config.ModelKind)
	}
	if config.ReturnModelVersion != ReturnModelVersionModel20 {
		t.Fatalf("expected return model version %s, got %s", ReturnModelVersionModel20, config.ReturnModelVersion)
	}
	if config.MinExpectedNetPct != Model20MinExpectedNetPct {
		t.Fatalf("expected model #20 min expected net pct, got %.8f", config.MinExpectedNetPct)
	}
	if config.MaxLossProbability != Model20MaxLossProbability {
		t.Fatalf("expected model #20 max loss probability, got %.4f", config.MaxLossProbability)
	}
	if config.DefaultDaysLocked != 1 {
		t.Fatalf("expected model #20 one-day lock assumption, got %d", config.DefaultDaysLocked)
	}
	if !returnModuleEnabled(config, "ridge_residual_alpha") {
		t.Fatalf("expected model #20 ridge residual alpha module, got %#v", config.ReturnEnabledModules)
	}
	if len(config.ReturnFallbackChain) != 4 || config.ReturnFallbackChain[2] != "ridge_v1_affine_calibrated" || config.ReturnFallbackChain[3] != "heuristic_rule_baseline" {
		t.Fatalf("expected champion fallback chain, got %#v", config.ReturnFallbackChain)
	}
	if len(config.ReturnFeatureNames) != len(ridgeV1ReturnFeatureNames) {
		t.Fatalf("expected expanded return features, got %d vs %d", len(config.ReturnFeatureNames), len(ridgeV1ReturnFeatureNames))
	}
	if config.ReturnCalibrationSlope <= 0 {
		t.Fatalf("expected positive affine slope, got %.4f", config.ReturnCalibrationSlope)
	}
	if config.ReturnResidualP05 > config.ReturnResidualP50 || config.ReturnResidualP50 > config.ReturnResidualP95 {
		t.Fatalf("expected ordered residual bands, got %.4f %.4f %.4f", config.ReturnResidualP05, config.ReturnResidualP50, config.ReturnResidualP95)
	}
	if result.Report.RawTestRMSE == 0 || result.Report.ReturnCalibrationSlope != config.ReturnCalibrationSlope {
		t.Fatalf("expected report to expose raw RMSE and calibration parameters, got %+v", result.Report)
	}
}

func TestCleanRidgeFeatureSetExcludesPostAllocationSignals(t *testing.T) {
	if containsString(ridgeV1ReturnFeatureNames, "one_lot_success_rate") {
		t.Fatalf("return feature set must not use post-allocation one-lot success rate")
	}
	if containsString(ridgeV1LossFeatureNames, "one_lot_success_rate") {
		t.Fatalf("loss feature set must not use post-allocation one-lot success rate")
	}
	defaults := defaultRidgeV1FeatureDefaults()
	if _, ok := defaults[featureDefaultOneLotSuccessRate]; ok {
		t.Fatalf("clean ridge defaults must not impute a synthetic one-lot success rate")
	}
}

func TestRidgeReturnFeaturesIncludeAHSharePremiumSignals(t *testing.T) {
	candidate := CandidateSnapshot{
		AShareListed:   true,
		HAPremiumPct:   0.25,
		OfferPriceHKD:  20,
		BoardLotSize:   100,
		PublicOfferPct: 0.10,
	}
	if got := ridgeV1ReturnFeatureByName(candidate, "a_share_listed"); got != 1 {
		t.Fatalf("expected listed A-share flag feature, got %.4f", got)
	}
	if got := ridgeV1ReturnFeatureByName(candidate, "h_a_premium_pct"); got != 0.50 {
		t.Fatalf("expected scaled H/A premium feature, got %.4f", got)
	}
}

func TestRidgeReturnFeaturesIncludeProspectusDerivedInteractions(t *testing.T) {
	candidate := CandidateSnapshot{
		OfferSizeHKD:                 500_000_000,
		MarketCapHKD:                 2_000_000_000,
		EstimatedFinalPublicOfferPct: 0.50,
		PublicSubscriptionMultiple:   99,
		PublicOfferPct:               0.10,
		SponsorScore:                 0.80,
		RevenueGrowth:                0.40,
		GrossMargin:                  0.50,
		NetMargin:                    0.12,
		OperatingCashFlowMargin:      0.10,
		CornerstonePct:               0.20,
		OldSharePct:                  0.10,
	}
	if got := ridgeV1ReturnFeatureByName(candidate, "float_pressure"); got <= 0 {
		t.Fatalf("expected positive float pressure feature, got %.4f", got)
	}
	if got := ridgeV1ReturnFeatureByName(candidate, "scarcity_adjusted_float"); got <= 0 {
		t.Fatalf("expected positive scarcity adjusted float feature, got %.4f", got)
	}
	if got := ridgeV1ReturnFeatureByName(candidate, "old_share_pressure"); got <= 0 {
		t.Fatalf("expected positive old share pressure feature, got %.4f", got)
	}
	if got := ridgeV1ReturnFeatureByName(candidate, "quality_x_demand"); got == 0 {
		t.Fatalf("expected non-zero quality demand interaction, got %.4f", got)
	}
}

func containsString(values []string, target string) bool {
	for _, value := range values {
		if value == target {
			return true
		}
	}
	return false
}

func TestPredictedReturnBandsUseCalibratedResiduals(t *testing.T) {
	config := DefaultParams().Config
	config.ReturnResidualP05 = -0.06
	config.ReturnResidualP50 = 0.01
	config.ReturnResidualP95 = 0.14

	p05, p50, p95 := predictedReturnBands(0.20, config)
	if p05 != 0.14 || p50 != 0.20 || p95 != 0.34 {
		t.Fatalf("expected calibrated residual bands, got %.4f %.4f %.4f", p05, p50, p95)
	}
}

func TestEvaluateCalibrationReportSupportsLegacyRidgeParams(t *testing.T) {
	params := DefaultParams()
	params.Config.ModelKind = ModelKindRidgeV1
	params.Config.ReturnFeatureNames = []string{"intercept", "public_subscription_log", "recent_ipo_avg_return"}
	params.Config.ReturnCoefficients = []float64{-0.04, 0.12, 0.28}
	params.Config.ReturnCalibrationIntercept = -0.02
	params.Config.ReturnCalibrationSlope = 1.10

	samples := make([]CalibrationSample, 0, 32)
	for i := 0; i < 32; i++ {
		multiple := 15.0 + float64(i%10)*80
		recent := -0.06 + float64(i%6)*0.05
		samples = append(samples, CalibrationSample{
			DecisionMS: int64(1 + i/2),
			Candidate: CandidateSnapshot{
				StockCode:                  "legacy",
				Stage:                      StagePreSubscription,
				OfferPriceHKD:              10,
				BoardLotSize:               100,
				PublicOfferPct:             0.10,
				PublicSubscriptionMultiple: multiple,
				MarginSubscriptionMultiple: multiple * 0.75,
				RecentIPOAvgReturn:         recent,
				RecentIPOWinRate:           0.42 + float64(i%5)*0.08,
				RecentIPOBreakRate:         0.12 + float64(i%4)*0.06,
				RecentIPOMomentum:          recent * 0.5,
				RecentIPOReturnVolatility:  0.18 + float64(i%4)*0.05,
			},
			Day1ReturnPct: -0.03 + scaledMultiple(multiple, 220)*0.15 + recent*0.30,
		})
	}

	report, err := EvaluateCalibrationReport(samples, params, CalibrationOptions{TestRatio: 0.25})
	if err != nil {
		t.Fatalf("evaluate calibration report: %v", err)
	}
	if report.ModelKind != ModelKindRidgeV1 {
		t.Fatalf("expected ridge model kind, got %s", report.ModelKind)
	}
	if report.SampleCount != len(samples) {
		t.Fatalf("expected sample count %d, got %d", len(samples), report.SampleCount)
	}
	if report.FeatureCount != len(params.Config.ReturnFeatureNames) {
		t.Fatalf("expected feature count %d, got %d", len(params.Config.ReturnFeatureNames), report.FeatureCount)
	}
	if report.TrainCount == 0 || report.TestCount == 0 {
		t.Fatalf("expected non-zero split, got %+v", report)
	}
	if report.RawTrainRMSE == 0 || report.RawTestRMSE == 0 {
		t.Fatalf("expected raw RMSE for legacy ridge params, got %+v", report)
	}
	if report.ReturnCalibrationSlope != params.Config.ReturnCalibrationSlope {
		t.Fatalf("expected calibration slope %.4f, got %.4f", params.Config.ReturnCalibrationSlope, report.ReturnCalibrationSlope)
	}
}

func TestEnrichBatchCandidateFeaturesAddsCompetitionAndIssuanceStructure(t *testing.T) {
	candidates := EnrichBatchCandidateFeatures([]CandidateSnapshot{
		{
			StockCode:                  "A",
			OfferPriceHKD:              10,
			BoardLotSize:               100,
			OfferSizeHKD:               1_000_000_000,
			PublicOfferPct:             0.10,
			PublicSubscriptionMultiple: 500,
			CornerstonePct:             0.30,
		},
		{
			StockCode:                  "B",
			OfferPriceHKD:              5,
			BoardLotSize:               200,
			OfferSizeHKD:               500_000_000,
			PublicOfferPct:             0.10,
			PublicSubscriptionMultiple: 50,
		},
	})

	if len(candidates) != 2 {
		t.Fatalf("expected two candidates")
	}
	if candidates[0].SameBatchIPOCount != 2 || candidates[1].SameBatchIPOCount != 2 {
		t.Fatalf("expected batch count propagated, got %+v", candidates)
	}
	if candidates[0].SameBatchPublicSubscriptionRankPct != 1 || candidates[1].SameBatchPublicSubscriptionRankPct != 0 {
		t.Fatalf("expected public multiple rank pct, got %.2f %.2f", candidates[0].SameBatchPublicSubscriptionRankPct, candidates[1].SameBatchPublicSubscriptionRankPct)
	}
	if candidates[0].SameBatchTotalOfferSizeHKD != 1_500_000_000 {
		t.Fatalf("expected total offer size, got %.2f", candidates[0].SameBatchTotalOfferSizeHKD)
	}
	if candidates[0].InitialPublicOfferHKD != 100_000_000 {
		t.Fatalf("expected initial public offer hkd, got %.2f", candidates[0].InitialPublicOfferHKD)
	}
	if candidates[0].EstimatedFinalPublicOfferPct <= candidates[0].PublicOfferPct {
		t.Fatalf("expected hot IPO final public pct to reflect fallback clawback, got %.4f", candidates[0].EstimatedFinalPublicOfferPct)
	}
	if candidates[0].TopHeadApplicationAmountHKD <= 0 || candidates[0].TopHeadApplicationLots <= 0 {
		t.Fatalf("expected top-head features, got %+v", candidates[0])
	}
}

func TestCalibrateEnrichesSamplesWithinDecisionBatch(t *testing.T) {
	samples := []CalibrationSample{
		{DecisionMS: 1, Candidate: CandidateSnapshot{StockCode: "A", OfferPriceHKD: 10, BoardLotSize: 100, OfferSizeHKD: 1_000_000_000, PublicOfferPct: 0.10, PublicSubscriptionMultiple: 300}},
		{DecisionMS: 1, Candidate: CandidateSnapshot{StockCode: "B", OfferPriceHKD: 10, BoardLotSize: 100, OfferSizeHKD: 500_000_000, PublicOfferPct: 0.10, PublicSubscriptionMultiple: 30}},
		{DecisionMS: 2, Candidate: CandidateSnapshot{StockCode: "C", OfferPriceHKD: 10, BoardLotSize: 100, OfferSizeHKD: 300_000_000, PublicOfferPct: 0.10, PublicSubscriptionMultiple: 80}},
	}

	enriched := EnrichCalibrationSamplesByDecision(samples)
	if enriched[0].Candidate.SameBatchIPOCount != 2 || enriched[1].Candidate.SameBatchIPOCount != 2 {
		t.Fatalf("expected first decision batch to be enriched, got %+v", enriched)
	}
	if enriched[2].Candidate.SameBatchIPOCount != 1 {
		t.Fatalf("expected single-name batch count 1, got %.2f", enriched[2].Candidate.SameBatchIPOCount)
	}
	if got := ridgeV1ReturnFeatureByName(enriched[0].Candidate, "same_batch_public_subscription_rank_pct"); got <= 0 {
		t.Fatalf("expected same-batch feature to be usable by ridge, got %.4f", got)
	}
}

func TestSubscriptionHistoryUsesOnlyPriorDecisionSamples(t *testing.T) {
	samples := []CalibrationSample{
		{DecisionMS: 1_700_000_000_000, Candidate: CandidateSnapshot{StockCode: "A", OfferPriceHKD: 10, BoardLotSize: 100, PublicSubscriptionMultiple: 100}},
		{DecisionMS: 1_700_000_000_000 + millisecondsPerDay, Candidate: CandidateSnapshot{StockCode: "B", OfferPriceHKD: 10, BoardLotSize: 100, PublicSubscriptionMultiple: 900}},
		{DecisionMS: 1_700_000_000_000 + 2*millisecondsPerDay, Candidate: CandidateSnapshot{StockCode: "C", OfferPriceHKD: 10, BoardLotSize: 100, PublicSubscriptionMultiple: 3000}},
	}

	enriched := EnrichCalibrationSamplesByDecision(samples)
	if enriched[0].Candidate.RecentPublicSubscriptionMedian != 0 {
		t.Fatalf("first decision should not see its own subscription multiple, got %.2f", enriched[0].Candidate.RecentPublicSubscriptionMedian)
	}
	if enriched[1].Candidate.RecentPublicSubscriptionMedian != 100 {
		t.Fatalf("second decision should see only first decision, got %.2f", enriched[1].Candidate.RecentPublicSubscriptionMedian)
	}
	if enriched[2].Candidate.RecentPublicSubscriptionMedian != 500 {
		t.Fatalf("third decision should use prior history median, got %.2f", enriched[2].Candidate.RecentPublicSubscriptionMedian)
	}
	if got := subscriptionMultipleFeatureByName(enriched[2].Candidate, "recent_public_subscription_heat_boost"); got <= 0 {
		t.Fatalf("expected S57 recent heat feature to be positive, got %.4f", got)
	}
}

func TestSubscriptionHistoryTracksPriorPublicDemandPool(t *testing.T) {
	samples := []CalibrationSample{
		{DecisionMS: 1_700_000_000_000, Candidate: CandidateSnapshot{StockCode: "A", OfferPriceHKD: 10, BoardLotSize: 100, OfferSizeHKD: 100_000_000, PublicOfferPct: 0.10, PublicSubscriptionMultiple: 100}},
		{DecisionMS: 1_700_000_000_000, Candidate: CandidateSnapshot{StockCode: "B", OfferPriceHKD: 10, BoardLotSize: 100, OfferSizeHKD: 100_000_000, PublicOfferPct: 0.10, PublicSubscriptionMultiple: 200}},
		{DecisionMS: 1_700_000_000_000 + millisecondsPerDay, Candidate: CandidateSnapshot{StockCode: "C", OfferPriceHKD: 10, BoardLotSize: 100, OfferSizeHKD: 100_000_000, PublicOfferPct: 0.10, PublicSubscriptionMultiple: 500}},
	}

	enriched := EnrichCalibrationSamplesByDecision(samples)
	if enriched[0].Candidate.RecentPublicDemandPoolHKD != 0 {
		t.Fatalf("first decision should not see its own public demand pool, got %.2f", enriched[0].Candidate.RecentPublicDemandPoolHKD)
	}
	if got, want := enriched[2].Candidate.RecentPublicDemandPoolHKD, 3_000_000_000.0; math.Abs(got-want) > 1e-9 {
		t.Fatalf("expected second decision to see prior batch demand pool %.2f, got %.2f", want, got)
	}
	if got := subscriptionMultipleFeatureByName(enriched[2].Candidate, "initial_public_offer_to_pool"); got <= 0 {
		t.Fatalf("expected S58 capital pool size feature to be positive, got %.4f", got)
	}
}

func TestSubscriptionEquilibriumDampensOverheatedMultiple(t *testing.T) {
	config := DefaultParams().Config
	config.ModelKind = ModelKindRidgeV1
	config.SubscriptionModelVersion = SubscriptionModelVersionS60
	config.SubscriptionDefaultMultiple = 500
	config.SubscriptionPredictionFloor = 1
	config.SubscriptionPredictionCeiling = 20000
	config.SubscriptionEquilibriumStrength = 1
	config.SubscriptionEquilibriumMinDamp = 0.35
	config.SubscriptionEquilibriumTargetEV = 0.00025
	config.ReturnFeatureNames = []string{"intercept"}
	config.ReturnCoefficients = []float64{1.20}
	candidate := enrichIssuanceStructureFeatures(CandidateSnapshot{
		StockCode:      "9999",
		Stage:          StagePreSubscription,
		OfferPriceHKD:  10,
		BoardLotSize:   100,
		OfferSizeHKD:   1_000_000_000,
		PublicOfferPct: 0.10,
		DaysLocked:     7,
	})

	adjusted := subscriptionEquilibriumAdjustedMultiple(candidate, 10000, config)
	if adjusted >= 10000 {
		t.Fatalf("expected EV feedback to dampen overheated multiple, got %.2f", adjusted)
	}
	if adjusted <= config.SubscriptionDefaultMultiple {
		t.Fatalf("expected EV feedback to preserve excess demand above baseline, got %.2f", adjusted)
	}
}

func TestSubscriptionMAPEVariants(t *testing.T) {
	pred := []float64{110, 1000, 1000}
	actual := []float64{100, 500, 10}

	if got, want := subscriptionMAPE(pred, actual), (0.10+1.0+99.0)/3; math.Abs(got-want) > 1e-12 {
		t.Fatalf("expected MAPE %.6f, got %.6f", want, got)
	}
	if got, want := subscriptionClippedMAPE(pred, actual, 20), (0.10+1.0+20.0)/3; math.Abs(got-want) > 1e-12 {
		t.Fatalf("expected clipped MAPE %.6f, got %.6f", want, got)
	}
}

func TestSubscriptionPublicDemandTargetRoundTrip(t *testing.T) {
	config := DefaultParams().Config
	config.SubscriptionTargetKind = SubscriptionTargetPublicDemand
	config.SubscriptionDefaultMultiple = 100
	config.SubscriptionPredictionFloor = 1
	config.SubscriptionPredictionCeiling = 20000
	config.SubscriptionPredictionShrinkage = 1
	config.SubscriptionDemandTargetScaleHKD = subscriptionPublicDemandTargetScaleHKD

	candidate := CandidateSnapshot{
		OfferSizeHKD:   1_000_000_000,
		PublicOfferPct: 0.10,
	}
	target := subscriptionTargetForCandidate(candidate, 250, SubscriptionTargetPublicDemand, config.SubscriptionDemandTargetScaleHKD)
	if got := subscriptionMultiplePredictionFromTargetForCandidate(target, candidate, config); math.Abs(got-250) > 1e-9 {
		t.Fatalf("expected demand target round trip to 250x, got %.6f", got)
	}

	largerOffer := candidate
	largerOffer.OfferSizeHKD = 2_000_000_000
	if got := subscriptionMultiplePredictionFromTargetForCandidate(target, largerOffer, config); math.Abs(got-125) > 1e-9 {
		t.Fatalf("expected same public demand to imply lower multiple for larger offer, got %.6f", got)
	}
}

func TestSubscriptionMAPETrainingWeightsFavorLowMultiples(t *testing.T) {
	samples := []CalibrationSample{
		{DecisionMS: 1, Candidate: CandidateSnapshot{PublicSubscriptionMultiple: 10}},
		{DecisionMS: 2, Candidate: CandidateSnapshot{PublicSubscriptionMultiple: 1000}},
	}
	weights := subscriptionTrainingWeightsForTarget(samples, CalibrationOptions{
		SubscriptionTrainingWeighting: SubscriptionWeightMAPEInverse,
	})
	if len(weights) != 2 {
		t.Fatalf("expected two weights, got %+v", weights)
	}
	if weights[0] <= weights[1]*50 {
		t.Fatalf("expected low-multiple sample to receive much larger MAPE weight, got %+v", weights)
	}
}

func TestCalibrateSubscriptionMultipleDefaultsToS63MAPEDemand(t *testing.T) {
	samples := make([]CalibrationSample, 0, 48)
	for i := 0; i < 48; i++ {
		multiple := 40.0 + float64((i%12)*45)
		if i%10 == 0 {
			multiple = 2500 + float64(i*20)
		}
		samples = append(samples, CalibrationSample{
			DecisionMS: int64(1_700_000_000_000 + i*int(millisecondsPerDay)),
			Candidate: CandidateSnapshot{
				StockCode:                  fmt.Sprintf("%05d", i+1),
				Name:                       fmt.Sprintf("IPO %d", i+1),
				Industry:                   "technology",
				OfferPriceHKD:              5 + float64(i%5),
				BoardLotSize:               500,
				OfferSizeHKD:               200_000_000 + float64(i%8)*75_000_000,
				PublicOfferPct:             0.10,
				MarketCapHKD:               2_000_000_000 + float64(i%8)*500_000_000,
				SponsorScore:               0.45 + float64(i%6)*0.04,
				UnderwriterScore:           0.40 + float64(i%5)*0.05,
				PublicSubscriptionMultiple: multiple,
			},
		})
	}

	result, err := CalibrateSubscriptionMultiple(samples, CalibrationOptions{TestRatio: 0.25})
	if err != nil {
		t.Fatalf("calibrate S63: %v", err)
	}
	config := result.Params.Config
	if config.SubscriptionModelVersion != SubscriptionModelVersionS63 {
		t.Fatalf("expected S63 model version, got %s", config.SubscriptionModelVersion)
	}
	if config.SubscriptionTargetKind != SubscriptionTargetPublicDemand {
		t.Fatalf("expected public-demand target kind, got %s", config.SubscriptionTargetKind)
	}
	if config.SubscriptionTrainingWeighting != SubscriptionWeightMAPEInverse {
		t.Fatalf("expected MAPE inverse weighting, got %s", config.SubscriptionTrainingWeighting)
	}
	if config.SubscriptionEquilibriumStrength != 0 {
		t.Fatalf("expected S63 to keep EV equilibrium disabled by default, got %.4f", config.SubscriptionEquilibriumStrength)
	}
	if result.Report.SubscriptionBaselineQuantile != subscriptionMultipleS63BaselineQuantile {
		t.Fatalf("expected S63 baseline quantile %.2f, got %.2f", subscriptionMultipleS63BaselineQuantile, result.Report.SubscriptionBaselineQuantile)
	}
}

func TestParseSponsorNamesCanonicalizesSyndicate(t *testing.T) {
	names := ParseSponsorNames("China International Capital Corporation Hong Kong Securities Limited / J.P. Morgan Securities (Far East) Limited / CMB International Capital Limited")
	expected := []string{"cicc", "jpmorgan", "cmb"}
	if len(names) != len(expected) {
		t.Fatalf("expected %+v, got %+v", expected, names)
	}
	for i := range expected {
		if names[i] != expected[i] {
			t.Fatalf("expected %+v, got %+v", expected, names)
		}
	}
}

func TestSponsorBaseScoreCoversCurrentHKEXSponsorNames(t *testing.T) {
	tests := []struct {
		raw  string
		name string
		want float64
	}{
		{"Sinolink Securities (Hong Kong) Company Limited", "sinolink", 0.50},
		{"DBS Asia Capital Limited", "dbs", 0.60},
		{"GF Securities (Hong Kong) Brokerage Limited", "gf", 0.70},
		{"China Merchants Securities (HK) Co., Limited", "cmb", 0.60},
	}
	for _, test := range tests {
		names := ParseSponsorNames(test.raw)
		if len(names) != 1 || names[0] != test.name {
			t.Fatalf("expected %q to canonicalize to %q, got %+v", test.raw, test.name, names)
		}
		if got := SponsorBaseScore(names[0], 0); got != test.want {
			t.Fatalf("expected %s score %.2f, got %.2f", names[0], test.want, got)
		}
	}
}

func TestSponsorPerformanceUsesOnlyPriorDecisionSamples(t *testing.T) {
	samples := []CalibrationSample{
		{
			DecisionMS:    1,
			Candidate:     CandidateSnapshot{StockCode: "old", Sponsors: "China International Capital Corporation Hong Kong Securities Limited", OfferPriceHKD: 10, BoardLotSize: 100},
			Day1ReturnPct: 0.20,
		},
		{
			DecisionMS:    2,
			Candidate:     CandidateSnapshot{StockCode: "new", Sponsors: "China International Capital Corporation Hong Kong Securities Limited", OfferPriceHKD: 10, BoardLotSize: 100},
			Day1ReturnPct: -0.40,
		},
		{
			DecisionMS:    3,
			Candidate:     CandidateSnapshot{StockCode: "next", Sponsors: "China International Capital Corporation Hong Kong Securities Limited", OfferPriceHKD: 10, BoardLotSize: 100},
			Day1ReturnPct: 0.10,
		},
	}

	enriched := EnrichCalibrationSamplesByDecision(samples)
	if enriched[0].Candidate.SponsorHistorySampleCount != 0 {
		t.Fatalf("first sample must not see future sponsor history, got %+v", enriched[0].Candidate)
	}
	if enriched[1].Candidate.SponsorHistorySampleCount != 1 {
		t.Fatalf("second sample should see one prior sponsor sample, got %+v", enriched[1].Candidate)
	}
	if enriched[1].Candidate.SponsorHistoryAvgDay1Return <= 0 {
		t.Fatalf("second sample should be anchored by prior positive return, got %+v", enriched[1].Candidate)
	}
	if enriched[2].Candidate.SponsorHistorySampleCount != 2 {
		t.Fatalf("third sample should see two prior sponsor samples, got %+v", enriched[2].Candidate)
	}
	if enriched[2].Candidate.SponsorHistoryAvgDay1Return >= 0 {
		t.Fatalf("third sample should include prior loss after it exists, got %+v", enriched[2].Candidate)
	}
}

func TestEnrichCandidatesWithSponsorHistoryForLiveUsesAllProvidedHistory(t *testing.T) {
	history := []CalibrationSample{
		{Candidate: CandidateSnapshot{Sponsors: "CITIC Securities (Hong Kong) Limited"}, Day1ReturnPct: 0.10},
		{Candidate: CandidateSnapshot{Sponsors: "CITIC Securities (Hong Kong) Limited"}, Day1ReturnPct: 0.30},
		{Candidate: CandidateSnapshot{Sponsors: "Morgan Stanley Asia Limited"}, Day1ReturnPct: -0.10},
	}
	candidates := EnrichCandidatesWithSponsorHistory([]CandidateSnapshot{{
		StockCode: "live",
		Sponsors:  "CITIC Securities (Hong Kong) Limited / Morgan Stanley Asia Limited",
	}}, history)

	if candidates[0].SponsorHistorySampleCount != 3 {
		t.Fatalf("expected all matching historical sponsor observations, got %+v", candidates[0])
	}
	if candidates[0].SponsorSyndicateTopScore != 0.85 || candidates[0].SponsorSyndicateAvgScore != 0.85 {
		t.Fatalf("expected top-tier syndicate scores, got %+v", candidates[0])
	}
	if ridgeV1ReturnFeatureByName(candidates[0], "sponsor_history_confidence") <= 0 {
		t.Fatalf("expected sponsor history feature to be visible")
	}
}

func TestSponsorPerformanceAlphaUsesBenchmarkAndShrinkage(t *testing.T) {
	history := []CalibrationSample{
		{
			DecisionMS:    int64(100 * millisecondsPerDay),
			Candidate:     CandidateSnapshot{Sponsors: "CITIC Securities (Hong Kong) Limited", RecentIPOAvgReturn: 0.05},
			Day1ReturnPct: 0.25,
		},
		{
			DecisionMS:    int64(110 * millisecondsPerDay),
			Candidate:     CandidateSnapshot{Sponsors: "CITIC Securities (Hong Kong) Limited", RecentIPOAvgReturn: 0.02},
			Day1ReturnPct: 0.12,
		},
	}
	candidates := EnrichCandidatesWithSponsorHistory([]CandidateSnapshot{{
		StockCode: "live",
		Sponsors:  "CITIC Securities (Hong Kong) Limited",
	}}, history)
	candidate := candidates[0]
	if candidate.SponsorHistoryAlpha <= 0 {
		t.Fatalf("expected positive benchmark-adjusted sponsor alpha, got %+v", candidate)
	}
	if candidate.SponsorHistoryAlpha >= 0.15 {
		t.Fatalf("expected sponsor alpha to be shrunk below raw average alpha, got %+v", candidate)
	}
	if candidate.SponsorHistoryDecayedCount <= 0 || candidate.SponsorHistoryDecayedCount > candidate.SponsorHistorySampleCount {
		t.Fatalf("expected bounded decayed count, got %+v", candidate)
	}
	if ridgeV1ReturnFeatureByName(candidate, "sponsor_history_alpha") <= 0 {
		t.Fatalf("expected sponsor alpha feature to be visible")
	}
}

func TestSponsorPerformanceTimeDecayDownweightsOldSamples(t *testing.T) {
	oldMS := int64(1 * millisecondsPerDay)
	recentMS := int64(730 * millisecondsPerDay)
	stats := sponsorPerformanceStats{}
	stats.add(CalibrationSample{
		DecisionMS:    oldMS,
		Candidate:     CandidateSnapshot{Sponsors: "Morgan Stanley Asia Limited", RecentIPOAvgReturn: 0},
		Day1ReturnPct: 1.00,
	}, 0)
	stats.add(CalibrationSample{
		DecisionMS:    recentMS,
		Candidate:     CandidateSnapshot{Sponsors: "Morgan Stanley Asia Limited", RecentIPOAvgReturn: 0},
		Day1ReturnPct: 0.00,
	}, 0)
	candidate := enrichCandidatesWithSponsorStats([]CandidateSnapshot{{
		StockCode: "live",
		Sponsors:  "Morgan Stanley Asia Limited",
	}}, stats, recentMS)[0]
	if candidate.SponsorHistoryDecayedCount >= candidate.SponsorHistorySampleCount {
		t.Fatalf("expected old sample to be time-decayed, got %+v", candidate)
	}
	if math.Abs(candidate.SponsorHistoryRecentCount-1) > 1e-9 {
		t.Fatalf("expected only the recent observation inside recent window, got %+v", candidate)
	}
	if candidate.SponsorHistoryAvgDay1Return >= 0.20 {
		t.Fatalf("expected old positive return to be materially downweighted, got %+v", candidate)
	}
}
