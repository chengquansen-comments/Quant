package api

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"reflect"
	"testing"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"

	"github.com/gin-gonic/gin"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
)

func TestHKIPOResearchHandlerUpsertListAndBacktest(t *testing.T) {
	router := newHKIPOResearchTestRouter(t)
	candidate := attractiveResearchCandidate("9999")
	candidate.ApplicationLotTiers = []int{20, 10, 5, 1}
	candidate.ApplicationLotTiersSource = hkipo.ApplicationLotTiersSourceHKEXProspectus
	candidate.AShareListed = true
	candidate.AShareCode = "600999"
	candidate.ASharePriceCNY = 18.5
	candidate.HAPremiumPct = 0.22
	payload := upsertHKIPOEventsRequest{
		Events: []hkipoEventPayload{{
			DecisionMS:           testMS(2025, time.June, 8),
			ListingMS:            testMS(2025, time.June, 15),
			DataAsOfMS:           testMS(2025, time.June, 7),
			Source:               "unit-test",
			Sponsors:             "China International Capital Corporation Hong Kong Securities Limited",
			Candidate:            candidate,
			ActualAllocationRate: 0.40,
			ActualExitReturnPct:  0.25,
			ActualWeek1ReturnPct: 0.18,
			ActualCostPct:        0,
		}},
	}

	upsertResp := performJSON(router, http.MethodPost, "/events", payload)
	if upsertResp.Code != http.StatusCreated {
		t.Fatalf("expected status 201, got %d body=%s", upsertResp.Code, upsertResp.Body.String())
	}
	futureCandidate := attractiveResearchCandidate("8888")
	futureResp := performJSON(router, http.MethodPost, "/events", upsertHKIPOEventsRequest{Events: []hkipoEventPayload{{
		DecisionMS: testMS(2030, time.January, 8),
		ListingMS:  testMS(2030, time.January, 15),
		Candidate:  futureCandidate,
	}}})
	if futureResp.Code != http.StatusCreated {
		t.Fatalf("expected future status 201, got %d body=%s", futureResp.Code, futureResp.Body.String())
	}

	listResp := performJSON(router, http.MethodGet, "/events?stock_code=9999", nil)
	if listResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", listResp.Code, listResp.Body.String())
	}
	var listPayload struct {
		Events []hkipoEventPayload `json:"events"`
	}
	if err := json.Unmarshal(listResp.Body.Bytes(), &listPayload); err != nil {
		t.Fatalf("decode list response: %v", err)
	}
	if len(listPayload.Events) != 1 {
		t.Fatalf("expected one event, got %d", len(listPayload.Events))
	}
	if listPayload.Events[0].Candidate.StockCode != "9999" {
		t.Fatalf("unexpected stock code %q", listPayload.Events[0].Candidate.StockCode)
	}
	if len(listPayload.Events[0].Candidate.ApplicationLotTiers) != 4 {
		t.Fatalf("expected application lot tiers to round trip, got %+v", listPayload.Events[0].Candidate.ApplicationLotTiers)
	}
	if listPayload.Events[0].Candidate.ApplicationLotTiersSource != hkipo.ApplicationLotTiersSourceHKEXProspectus {
		t.Fatalf("expected application lot tiers source to round trip, got %q", listPayload.Events[0].Candidate.ApplicationLotTiersSource)
	}
	if !listPayload.Events[0].Candidate.AShareListed || listPayload.Events[0].Candidate.AShareCode != "600999" || listPayload.Events[0].Candidate.HAPremiumPct != 0.22 {
		t.Fatalf("expected A/H premium fields to round trip, got %+v", listPayload.Events[0].Candidate)
	}
	if listPayload.Events[0].ActualWeek1ReturnPct != 0.18 {
		t.Fatalf("unexpected week-1 return %.4f", listPayload.Events[0].ActualWeek1ReturnPct)
	}

	summaryResp := performJSON(router, http.MethodGet, "/summary", nil)
	if summaryResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", summaryResp.Code, summaryResp.Body.String())
	}
	var summary hkipoDatasetSummary
	if err := json.Unmarshal(summaryResp.Body.Bytes(), &summary); err != nil {
		t.Fatalf("decode summary response: %v", err)
	}
	if summary.Count != 1 || summary.OneLotSuccessRateCount != 1 || summary.Day1WinRate != 1 {
		t.Fatalf("unexpected summary %+v", summary)
	}

	predictionResp := performJSON(router, http.MethodGet, "/predictions", nil)
	if predictionResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", predictionResp.Code, predictionResp.Body.String())
	}
	var predictionPayload struct {
		Predictions []hkipoPredictionView `json:"predictions"`
	}
	if err := json.Unmarshal(predictionResp.Body.Bytes(), &predictionPayload); err != nil {
		t.Fatalf("decode prediction response: %v", err)
	}
	if len(predictionPayload.Predictions) != 1 {
		t.Fatalf("expected one prediction, got %d", len(predictionPayload.Predictions))
	}
	if predictionPayload.Predictions[0].ApplicationLots != 20 || !predictionPayload.Predictions[0].HasLotTiers {
		t.Fatalf("expected tier-aware prediction, got %+v", predictionPayload.Predictions[0])
	}

	financingPredictionResp := performJSON(router, http.MethodGet, "/predictions?financing_leverage=10", nil)
	if financingPredictionResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", financingPredictionResp.Code, financingPredictionResp.Body.String())
	}
	var financingPredictionPayload struct {
		Predictions []hkipoPredictionView `json:"predictions"`
	}
	if err := json.Unmarshal(financingPredictionResp.Body.Bytes(), &financingPredictionPayload); err != nil {
		t.Fatalf("decode financing prediction response: %v", err)
	}
	if len(financingPredictionPayload.Predictions) != 1 || financingPredictionPayload.Predictions[0].ExecutionMode != hkipo.ExecutionModeFinancing {
		t.Fatalf("expected financing prediction when leverage is supplied, got %+v", financingPredictionPayload.Predictions)
	}

	backtestResp := performJSON(router, http.MethodPost, "/backtests", hkipoBacktestRequest{
		StartingCashHKD: 200_000,
	})
	if backtestResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", backtestResp.Code, backtestResp.Body.String())
	}
	var metrics backtest.HKIPOMetrics
	if err := json.Unmarshal(backtestResp.Body.Bytes(), &metrics); err != nil {
		t.Fatalf("decode backtest response: %v", err)
	}
	if metrics.SubscribeCount != 1 {
		t.Fatalf("expected one subscription, got %+v", metrics)
	}
	if metrics.FinalCashHKD <= metrics.StartingCashHKD {
		t.Fatalf("expected profitable final cash, got %+v", metrics)
	}

	financingBacktestResp := performJSON(router, http.MethodPost, "/backtests", hkipoBacktestRequest{
		StartingCashHKD:   200_000,
		FinancingLeverage: 10,
	})
	if financingBacktestResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", financingBacktestResp.Code, financingBacktestResp.Body.String())
	}
	var financingMetrics backtest.HKIPOMetrics
	if err := json.Unmarshal(financingBacktestResp.Body.Bytes(), &financingMetrics); err != nil {
		t.Fatalf("decode financing backtest response: %v", err)
	}
	if len(financingMetrics.Trades) != 1 || financingMetrics.Trades[0].ExecutionMode != hkipo.ExecutionModeFinancing {
		t.Fatalf("expected financing backtest when leverage is supplied, got %+v", financingMetrics.Trades)
	}
}

func TestHKIPOResearchHandlerCalibratePersistsChallengerWithoutRetiringChampion(t *testing.T) {
	router, gormDB := newHKIPOResearchTestRouterWithDB(t)
	activatedAt := time.Date(2026, time.May, 23, 0, 0, 0, 0, time.UTC)
	existingChampion := store.GeneRecord{
		StrategyID:  hkipo.StrategyID,
		ModelType:   hkipoModelTypeReturn,
		Role:        store.GeneRoleChampion,
		ParamPack:   []byte(`{"config":{"model_kind":"ridge_v1","min_expected_net_pct":0.0004,"max_loss_probability":0.24,"default_days_locked":1}}`),
		ActivatedAt: &activatedAt,
	}
	if err := gormDB.Create(&existingChampion).Error; err != nil {
		t.Fatalf("seed existing champion: %v", err)
	}

	events := make([]hkipoEventPayload, 0, 24)
	for i := 0; i < 24; i++ {
		candidate := attractiveResearchCandidate("88" + twoDigit(i))
		candidate.PublicSubscriptionMultiple = float64(20 + i*8)
		candidate.OneLotSuccessRate = 0.05 + float64(i%5)*0.03
		candidate.RecentIPOAvgReturn = float64(i-8) / 100
		day1Return := -0.08 + float64(i)*0.012
		if i%6 == 0 {
			day1Return = -0.18
		}
		events = append(events, hkipoEventPayload{
			DecisionMS:          testMS(2025, time.May, 1+i),
			ListingMS:           testMS(2025, time.May, 8+i),
			Candidate:           candidate,
			ActualExitReturnPct: day1Return,
		})
	}

	upsertResp := performJSON(router, http.MethodPost, "/events", upsertHKIPOEventsRequest{Events: events})
	if upsertResp.Code != http.StatusCreated {
		t.Fatalf("expected status 201, got %d body=%s", upsertResp.Code, upsertResp.Body.String())
	}

	calibrateResp := performJSON(router, http.MethodPost, "/calibrate", hkipoCalibrateRequest{TestRatio: 0.25})
	if calibrateResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", calibrateResp.Code, calibrateResp.Body.String())
	}
	var payload hkipoCalibrationResponse
	if err := json.Unmarshal(calibrateResp.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode calibration response: %v", err)
	}
	if payload.ModelID == 0 || payload.ModelRole != store.GeneRoleChallenger || payload.ChampionID != 0 || payload.Report.SampleCount != 24 {
		t.Fatalf("unexpected calibration payload %+v", payload)
	}
	if payload.ParamPack.Config.ModelKind != hkipo.ModelKindMarketRegimeAlphaReturn || len(payload.ParamPack.Config.ReturnCoefficients) == 0 {
		t.Fatalf("expected market-regime alpha model params, got %+v", payload.ParamPack.Config)
	}
	if payload.ParamPack.Config.ReturnModelVersion != hkipo.ReturnModelVersionModel20 {
		t.Fatalf("expected return model version, got %q", payload.ParamPack.Config.ReturnModelVersion)
	}
	if payload.ParamPack.Config.MinExpectedNetPct != hkipo.Model20MinExpectedNetPct {
		t.Fatalf("expected model #20 min expected net pct, got %.8f", payload.ParamPack.Config.MinExpectedNetPct)
	}
	if payload.ParamPack.Config.MaxLossProbability != hkipo.Model20MaxLossProbability {
		t.Fatalf("expected model #20 max loss probability, got %.4f", payload.ParamPack.Config.MaxLossProbability)
	}
	if payload.ParamPack.Config.FeatureDefaults["public_subscription_multiple"] <= 0 {
		t.Fatalf("expected calibration to persist live demand defaults, got %+v", payload.ParamPack.Config.FeatureDefaults)
	}
	if _, ok := payload.ParamPack.Config.FeatureDefaults["one_lot_success_rate"]; ok {
		t.Fatalf("clean calibration must not persist post-allocation one-lot defaults, got %+v", payload.ParamPack.Config.FeatureDefaults)
	}
	var championAfter store.GeneRecord
	if err := gormDB.Where("id = ?", existingChampion.ID).First(&championAfter).Error; err != nil {
		t.Fatalf("load existing champion: %v", err)
	}
	if championAfter.Role != store.GeneRoleChampion || championAfter.ActivatedAt == nil {
		t.Fatalf("calibration must not retire existing champion, got %+v", championAfter)
	}
	var challenger store.GeneRecord
	if err := gormDB.Where("id = ?", payload.ModelID).First(&challenger).Error; err != nil {
		t.Fatalf("load calibration challenger: %v", err)
	}
	if challenger.Role != store.GeneRoleChallenger || challenger.ActivatedAt != nil {
		t.Fatalf("expected calibration result to be an inactive challenger, got %+v", challenger)
	}

	calibrationResp := performJSON(router, http.MethodGet, "/calibration", nil)
	if calibrationResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", calibrationResp.Code, calibrationResp.Body.String())
	}
	var current hkipoCalibrationResponse
	if err := json.Unmarshal(calibrationResp.Body.Bytes(), &current); err != nil {
		t.Fatalf("decode current calibration response: %v", err)
	}
	if current.ChampionID != existingChampion.ID || current.ModelRole != store.GeneRoleChampion {
		t.Fatalf("expected existing champion to remain current calibration, got %+v", current)
	}

	modelsResp := performJSON(router, http.MethodGet, "/models", nil)
	if modelsResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", modelsResp.Code, modelsResp.Body.String())
	}

	predictionResp := performJSON(router, http.MethodGet, "/predictions?limit=5", nil)
	if predictionResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", predictionResp.Code, predictionResp.Body.String())
	}

	baselinePredictionResp := performJSON(router, http.MethodGet, "/predictions?limit=5&model_id=baseline", nil)
	if baselinePredictionResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", baselinePredictionResp.Code, baselinePredictionResp.Body.String())
	}

	backtestResp := performJSON(router, http.MethodPost, "/backtests", hkipoBacktestRequest{
		StartingCashHKD: 300_000,
		ModelID:         "baseline",
	})
	if backtestResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", backtestResp.Code, backtestResp.Body.String())
	}
}

func TestHKIPOModelComponentPromoteIsScopedByModelType(t *testing.T) {
	router, gormDB := newHKIPOResearchTestRouterWithDB(t)
	allocationChampion := seedHKIPOTestGene(t, gormDB, 7, hkipoModelTypeAllocation, store.GeneRoleChampion, hkipo.DefaultParams())
	subscriptionChampion := seedHKIPOTestGene(t, gormDB, 22, hkipoModelTypeSubscription, store.GeneRoleChampion, hkipo.DefaultParams())
	subscriptionChallenger := seedHKIPOTestGene(t, gormDB, 23, hkipoModelTypeSubscription, store.GeneRoleChallenger, hkipo.DefaultParams())
	oldReturnChampion := seedHKIPOTestGene(t, gormDB, 18, hkipoModelTypeReturn, store.GeneRoleChampion, hkipo.DefaultParams())
	returnChallenger := seedHKIPOTestGene(t, gormDB, 20, hkipoModelTypeReturn, store.GeneRoleChallenger, hkipo.DefaultParams())
	decisionChampion := seedHKIPOTestGene(t, gormDB, 19, hkipoModelTypeDecision, store.GeneRoleChampion, hkipo.DefaultParams())
	decisionChallenger := seedHKIPOTestGene(t, gormDB, 21, hkipoModelTypeDecision, store.GeneRoleChallenger, hkipo.DefaultParams())

	promoteReturnResp := performJSON(router, http.MethodPost, "/model-components/20/promote", nil)
	if promoteReturnResp.Code != http.StatusOK {
		t.Fatalf("expected return promote status 200, got %d body=%s", promoteReturnResp.Code, promoteReturnResp.Body.String())
	}
	assertHKIPOTestGeneRole(t, gormDB, returnChallenger.ID, hkipoModelTypeReturn, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, oldReturnChampion.ID, hkipoModelTypeReturn, store.GeneRoleRetired)
	assertHKIPOTestGeneRole(t, gormDB, allocationChampion.ID, hkipoModelTypeAllocation, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, subscriptionChampion.ID, hkipoModelTypeSubscription, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, subscriptionChallenger.ID, hkipoModelTypeSubscription, store.GeneRoleChallenger)
	assertHKIPOTestGeneRole(t, gormDB, decisionChampion.ID, hkipoModelTypeDecision, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, decisionChallenger.ID, hkipoModelTypeDecision, store.GeneRoleChallenger)

	promoteSubscriptionResp := performJSON(router, http.MethodPost, "/model-components/23/promote", nil)
	if promoteSubscriptionResp.Code != http.StatusOK {
		t.Fatalf("expected subscription promote status 200, got %d body=%s", promoteSubscriptionResp.Code, promoteSubscriptionResp.Body.String())
	}
	assertHKIPOTestGeneRole(t, gormDB, subscriptionChallenger.ID, hkipoModelTypeSubscription, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, subscriptionChampion.ID, hkipoModelTypeSubscription, store.GeneRoleRetired)
	assertHKIPOTestGeneRole(t, gormDB, returnChallenger.ID, hkipoModelTypeReturn, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, allocationChampion.ID, hkipoModelTypeAllocation, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, decisionChampion.ID, hkipoModelTypeDecision, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, decisionChallenger.ID, hkipoModelTypeDecision, store.GeneRoleChallenger)

	promoteDecisionResp := performJSON(router, http.MethodPost, "/model-components/21/promote", nil)
	if promoteDecisionResp.Code != http.StatusOK {
		t.Fatalf("expected decision promote status 200, got %d body=%s", promoteDecisionResp.Code, promoteDecisionResp.Body.String())
	}
	assertHKIPOTestGeneRole(t, gormDB, returnChallenger.ID, hkipoModelTypeReturn, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, subscriptionChallenger.ID, hkipoModelTypeSubscription, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, allocationChampion.ID, hkipoModelTypeAllocation, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, decisionChallenger.ID, hkipoModelTypeDecision, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, decisionChampion.ID, hkipoModelTypeDecision, store.GeneRoleRetired)
}

func TestHKIPOUnlistedSubscriptionsRefreshAfterModelBundleChange(t *testing.T) {
	router, gormDB := newHKIPOResearchTestRouterWithDB(t)
	seedHKIPOTestGene(t, gormDB, 7, hkipoModelTypeAllocation, store.GeneRoleChampion, hkipo.DefaultParams())
	seedHKIPOTestGene(t, gormDB, 8, hkipoModelTypeSubscription, store.GeneRoleChampion, hkipo.DefaultParams())
	seedHKIPOTestGene(t, gormDB, 20, hkipoModelTypeReturn, store.GeneRoleChampion, hkipo.DefaultParams())
	decisionParams := hkipo.DefaultParams()
	decisionParams.Config.ApplicationPolicy = hkipo.ApplicationPolicyAll
	decisionChampion := seedHKIPOTestGene(t, gormDB, 19, hkipoModelTypeDecision, store.GeneRoleChampion, decisionParams)
	decisionChallenger := seedHKIPOTestGene(t, gormDB, 21, hkipoModelTypeDecision, store.GeneRoleChallenger, decisionParams)

	decisionMS := testMS(2030, time.January, 8)
	candidate := attractiveResearchCandidate("09999")
	candidate.ApplicationLotTiers = []int{1, 5, 10}
	candidate.ApplicationLotTiersSource = hkipo.ApplicationLotTiersSourceHKEXProspectus
	upsertResp := performJSON(router, http.MethodPost, "/events", upsertHKIPOEventsRequest{Events: []hkipoEventPayload{{
		DecisionMS: decisionMS,
		ListingMS:  testMS(2030, time.January, 15),
		Candidate:  candidate,
	}}})
	if upsertResp.Code != http.StatusCreated {
		t.Fatalf("expected status 201, got %d body=%s", upsertResp.Code, upsertResp.Body.String())
	}

	stalePrediction, err := json.Marshal(hkipoPredictionView{
		DecisionMS: decisionMS,
		StockCode:  "09999",
		Action:     "STALE",
	})
	if err != nil {
		t.Fatalf("encode stale prediction: %v", err)
	}
	if err := gormDB.Model(&store.HKIPOUnlistedSubscription{}).
		Where("stock_code = ? AND decision_ms = ?", "09999", decisionMS).
		Updates(map[string]any{
			"prediction_json":  stalePrediction,
			"predicted_action": "STALE",
		}).Error; err != nil {
		t.Fatalf("mark unlisted prediction stale: %v", err)
	}

	promoteDecisionResp := performJSON(router, http.MethodPost, "/model-components/21/promote", nil)
	if promoteDecisionResp.Code != http.StatusOK {
		t.Fatalf("expected decision promote status 200, got %d body=%s", promoteDecisionResp.Code, promoteDecisionResp.Body.String())
	}
	assertHKIPOTestGeneRole(t, gormDB, decisionChallenger.ID, hkipoModelTypeDecision, store.GeneRoleChampion)
	assertHKIPOTestGeneRole(t, gormDB, decisionChampion.ID, hkipoModelTypeDecision, store.GeneRoleRetired)

	listResp := performJSON(router, http.MethodGet, "/unlisted-subscriptions?stock_code=09999", nil)
	if listResp.Code != http.StatusOK {
		t.Fatalf("expected unlisted status 200, got %d body=%s", listResp.Code, listResp.Body.String())
	}
	var payload struct {
		Records []hkipoUnlistedSubscriptionView `json:"records"`
	}
	if err := json.Unmarshal(listResp.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode unlisted response: %v", err)
	}
	if len(payload.Records) != 1 {
		t.Fatalf("expected one unlisted record, got %+v", payload.Records)
	}
	record := payload.Records[0]
	if record.ModelBundle.DecisionModelID != "gene:21" || record.ModelBundle.Decision.ID != "gene:21" {
		t.Fatalf("expected unlisted record to refresh to promoted decision bundle, got %+v", record.ModelBundle)
	}
	if record.Prediction.Action == "STALE" || record.PredictedAction == "STALE" {
		t.Fatalf("expected stale prediction to be recomputed, got prediction=%+v predicted_action=%q", record.Prediction, record.PredictedAction)
	}
	if record.LastPredictedAt == nil {
		t.Fatalf("expected refreshed prediction timestamp, got %+v", record)
	}
}

func TestHKIPOModelComponentsSplitLegacyGenesIntoComponentTypes(t *testing.T) {
	router, gormDB := newHKIPOResearchTestRouterWithDB(t)
	legacyParams := hkipo.DefaultParams()
	legacyParams.Config.MinExpectedNetPct = 0.091
	seedHKIPOTestGene(t, gormDB, 19, "", store.GeneRoleChampion, legacyParams)
	seedHKIPOTestGene(t, gormDB, 20, "", store.GeneRoleChallenger, hkipo.DefaultParams())

	resp := performJSON(router, http.MethodGet, "/model-components", nil)
	if resp.Code != http.StatusOK {
		t.Fatalf("expected model-components status 200, got %d body=%s", resp.Code, resp.Body.String())
	}
	var payload struct {
		Components []hkipoModelView     `json:"components"`
		Bundle     hkipoModelBundleView `json:"bundle"`
	}
	if err := json.Unmarshal(resp.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode model-components response: %v", err)
	}

	seenPersisted := map[string]int{}
	for _, component := range payload.Components {
		if !component.IsDefault {
			seenPersisted[component.ModelType]++
		}
	}
	for _, modelType := range hkipoModelTypes {
		if seenPersisted[modelType] == 0 {
			t.Fatalf("expected persisted %s components, got %+v", modelType, payload.Components)
		}
	}
	if payload.Bundle.Decision.DisplayID != "D19-A21R22" {
		t.Fatalf("expected decision display id to include source bundle, got %+v", payload.Bundle.Decision)
	}
	if payload.Bundle.AllocationModelID == "baseline" || payload.Bundle.SubscriptionModelID == "baseline" || payload.Bundle.ReturnModelID == "baseline" || payload.Bundle.DecisionModelID == "baseline" {
		t.Fatalf("expected split legacy champions in bundle, got %+v", payload.Bundle)
	}
	assertHKIPOTestGeneRole(t, gormDB, 19, hkipoModelTypeDecision, store.GeneRoleChampion)
	var decisionGene store.GeneRecord
	if err := gormDB.Where("id = ?", 19).First(&decisionGene).Error; err != nil {
		t.Fatalf("load decision gene: %v", err)
	}
	if decisionGene.SourceModels != "allocation:21,return:22" {
		t.Fatalf("expected decision source refs to be backfilled, got %q", decisionGene.SourceModels)
	}
}

func TestHKIPOModelComponentsBackfillLegacyReturnReport(t *testing.T) {
	router, gormDB := newHKIPOResearchTestRouterWithDB(t)
	historical := make([]hkipoEventPayload, 0, 24)
	for i := 0; i < 24; i++ {
		candidate := attractiveResearchCandidate("88" + twoDigit(i))
		candidate.PublicSubscriptionMultiple = float64(30 + i*12)
		candidate.MarginSubscriptionMultiple = candidate.PublicSubscriptionMultiple * 0.8
		candidate.RecentIPOAvgReturn = -0.08 + float64(i%6)*0.05
		historical = append(historical, hkipoEventPayload{
			DecisionMS:          testMS(2024, time.March, 1+i),
			ListingMS:           testMS(2024, time.March, 8+i),
			Candidate:           candidate,
			ActualExitReturnPct: -0.05 + float64(i)*0.012,
		})
	}
	upsertResp := performJSON(router, http.MethodPost, "/events", upsertHKIPOEventsRequest{Events: historical})
	if upsertResp.Code != http.StatusCreated {
		t.Fatalf("expected status 201, got %d body=%s", upsertResp.Code, upsertResp.Body.String())
	}

	legacyParams := hkipo.DefaultParams()
	legacyParams.Config.ModelKind = hkipo.ModelKindRidgeV1
	legacyParams.Config.ReturnFeatureNames = []string{"intercept", "public_subscription_log", "recent_ipo_avg_return"}
	legacyParams.Config.ReturnCoefficients = []float64{-0.05, 0.10, 0.25}
	legacyParams.Config.ReturnCalibrationIntercept = -0.02
	legacyParams.Config.ReturnCalibrationSlope = 1.05
	legacyGene := seedHKIPOTestGene(t, gormDB, 19, "", store.GeneRoleChampion, legacyParams)
	legacySummary := []byte(`{"roi":1.04,"win_count":52,"loss_count":6}`)
	if err := gormDB.Model(&store.GeneRecord{}).Where("id = ?", legacyGene.ID).Update("window_scores", legacySummary).Error; err != nil {
		t.Fatalf("update legacy summary: %v", err)
	}

	resp := performJSON(router, http.MethodGet, "/model-components", nil)
	if resp.Code != http.StatusOK {
		t.Fatalf("expected model-components status 200, got %d body=%s", resp.Code, resp.Body.String())
	}
	var payload struct {
		Components []hkipoModelView     `json:"components"`
		Bundle     hkipoModelBundleView `json:"bundle"`
	}
	if err := json.Unmarshal(resp.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode model-components response: %v", err)
	}

	var legacyReturn hkipoModelView
	for _, component := range payload.Components {
		if component.ModelType == hkipoModelTypeReturn && !component.IsDefault && component.DisplayID == "R21" {
			legacyReturn = component
			break
		}
	}
	if legacyReturn.ID == "" {
		t.Fatalf("expected split legacy return component, got %+v", payload.Components)
	}
	if legacyReturn.Report == nil || legacyReturn.Report.SampleCount == 0 {
		t.Fatalf("expected fallback report for legacy return component, got %+v", legacyReturn)
	}
	if payload.Bundle.Return.Report == nil || payload.Bundle.Return.Report.SampleCount == 0 {
		t.Fatalf("expected fallback report in bundle return component, got %+v", payload.Bundle.Return)
	}
}

func TestHKIPOModelComponentsBackfillLegacyAllocationReport(t *testing.T) {
	ladderPath := filepath.Join(t.TempDir(), "allocation_ladder_results.tsv")
	fixture := "stock_code\tstock_name\tlisting_date\toffer_price\tlot_size\tpublic_subscription_multiple\tmargin_subscription_multiple\tpublic_offer_ratio\tclawback_ratio\tapplication_lots\tapplication_amount_hkd\tvalid_applications\tactual_allocated_lots\tactual_allocated_amount_hkd\tactual_allocation_rate\tbasis_of_allocation\tsource\tsource_note\n" +
		"09999\tA\t2024-01-02\t10\t100\t200\t200\t0.1\t3.5\t10\t10000\t10\t2\t200\t0.20\tbasis\tofficial_allotment_result\tunit\n" +
		"08888\tB\t2024-02-02\t10\t100\t500\t400\t0.1\t4.0\t20\t20000\t10\t1\t100\t0.05\tbasis\tofficial_allotment_result\tunit\n"
	if err := os.WriteFile(ladderPath, []byte(fixture), 0o644); err != nil {
		t.Fatalf("write ladder fixture: %v", err)
	}
	t.Setenv("HKIPO_ALLOCATION_LADDER_RESULTS_PATH", ladderPath)

	router, gormDB := newHKIPOResearchTestRouterWithDB(t)
	legacyParams := hkipo.DefaultParams()
	legacyGene := seedHKIPOTestGene(t, gormDB, 19, "", store.GeneRoleChampion, legacyParams)
	legacySummary := []byte(`{"roi":1.04,"win_count":52,"loss_count":6}`)
	if err := gormDB.Model(&store.GeneRecord{}).Where("id = ?", legacyGene.ID).Update("window_scores", legacySummary).Error; err != nil {
		t.Fatalf("update legacy summary: %v", err)
	}

	resp := performJSON(router, http.MethodGet, "/model-components", nil)
	if resp.Code != http.StatusOK {
		t.Fatalf("expected model-components status 200, got %d body=%s", resp.Code, resp.Body.String())
	}
	var payload struct {
		Components []hkipoModelView     `json:"components"`
		Bundle     hkipoModelBundleView `json:"bundle"`
	}
	if err := json.Unmarshal(resp.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode model-components response: %v", err)
	}

	var legacyAllocation hkipoModelView
	for _, component := range payload.Components {
		if component.ModelType == hkipoModelTypeAllocation && !component.IsDefault && component.DisplayID == "A20" {
			legacyAllocation = component
			break
		}
	}
	if legacyAllocation.ID == "" {
		t.Fatalf("expected split legacy allocation component, got %+v", payload.Components)
	}
	if legacyAllocation.Report == nil || legacyAllocation.Report.SampleCount == 0 || legacyAllocation.Report.AllocationRMSE == 0 {
		t.Fatalf("expected fallback allocation report, got %+v", legacyAllocation)
	}
	if payload.Bundle.Allocation.Report == nil || payload.Bundle.Allocation.Report.SampleCount == 0 {
		t.Fatalf("expected fallback allocation report in bundle, got %+v", payload.Bundle.Allocation)
	}
}

func TestHKIPOResolveModelBundleComposesThreeChampions(t *testing.T) {
	router, gormDB := newHKIPOResearchTestRouterWithDB(t)
	allocationParams := hkipo.DefaultParams()
	allocationParams.Config.FeatureDefaults = map[string]float64{"public_subscription_multiple": 88}
	allocationParams.Config.AllocationModelVersion = "HKIPO_ALLOCATION_MAE_V1"
	allocationParams.Config.AllocationProductionModel = hkipo.AllocationEvaluationModelResidualSurface
	allocationParams.Config.AllocationPrimaryMetric = "mae"
	subscriptionParams := hkipo.DefaultParams()
	subscriptionParams.Config.SubscriptionModelVersion = hkipo.SubscriptionModelVersionV1
	subscriptionParams.Config.SubscriptionFeatureNames = []string{"intercept"}
	subscriptionParams.Config.SubscriptionCoefficients = []float64{0.71}
	subscriptionParams.Config.SubscriptionDefaultMultiple = 123
	returnParams := hkipo.DefaultParams()
	returnParams.Config.ReturnScalePct = 0.77
	returnParams.Config.ReturnIntercept = 0.12
	decisionParams := hkipo.DefaultParams()
	decisionParams.Config.MinExpectedNetPct = 0.123
	decisionParams.Config.MaxLossProbability = 0.88
	decisionParams.Config.MaxCashPctPerIPO = 0.11
	seedHKIPOTestGene(t, gormDB, 7, hkipoModelTypeAllocation, store.GeneRoleChampion, allocationParams)
	seedHKIPOTestGene(t, gormDB, 8, hkipoModelTypeSubscription, store.GeneRoleChampion, subscriptionParams)
	seedHKIPOTestGene(t, gormDB, 20, hkipoModelTypeReturn, store.GeneRoleChampion, returnParams)
	seedHKIPOTestGene(t, gormDB, 19, hkipoModelTypeDecision, store.GeneRoleChampion, decisionParams)

	bundleResp := performJSON(router, http.MethodGet, "/model-bundle", nil)
	if bundleResp.Code != http.StatusOK {
		t.Fatalf("expected bundle status 200, got %d body=%s", bundleResp.Code, bundleResp.Body.String())
	}
	var bundle hkipoModelBundleView
	if err := json.Unmarshal(bundleResp.Body.Bytes(), &bundle); err != nil {
		t.Fatalf("decode bundle response: %v", err)
	}
	if bundle.AllocationModelID != "gene:7" || bundle.SubscriptionModelID != "gene:8" || bundle.ReturnModelID != "gene:20" || bundle.DecisionModelID != "gene:19" {
		t.Fatalf("unexpected bundle ids %+v", bundle)
	}
	config := bundle.ParamPack.Config
	if config.FeatureDefaults["public_subscription_multiple"] != 88 {
		t.Fatalf("expected allocation feature defaults in bundle, got %+v", config.FeatureDefaults)
	}
	if config.AllocationModelVersion != "HKIPO_ALLOCATION_MAE_V1" || config.AllocationProductionModel != hkipo.AllocationEvaluationModelResidualSurface || config.AllocationPrimaryMetric != "mae" {
		t.Fatalf("expected allocation model fields in bundle, got %+v", config)
	}
	if config.SubscriptionModelVersion != hkipo.SubscriptionModelVersionV1 || config.SubscriptionDefaultMultiple != 123 || len(config.SubscriptionCoefficients) != 1 {
		t.Fatalf("expected subscription model fields in bundle, got %+v", config)
	}
	if config.ReturnScalePct != 0.77 || config.ReturnIntercept != 0.12 {
		t.Fatalf("expected return fields in bundle, got %+v", config)
	}
	if config.MinExpectedNetPct != 0.123 || config.MaxLossProbability != 0.88 || config.MaxCashPctPerIPO != 0.11 {
		t.Fatalf("expected decision fields in bundle, got %+v", config)
	}
}

func TestHKIPOResearchHandlerLiveComparison(t *testing.T) {
	router, gormDB := newHKIPOResearchTestRouterWithDB(t)
	historical := make([]hkipoEventPayload, 0, 24)
	for i := 0; i < 24; i++ {
		candidate := attractiveResearchCandidate("77" + twoDigit(i))
		candidate.PublicSubscriptionMultiple = float64(30 + i*7)
		candidate.OneLotSuccessRate = 0.04 + float64(i%6)*0.025
		day1Return := -0.12 + float64(i)*0.011
		if i%8 == 0 {
			day1Return = -0.20
		}
		historical = append(historical, hkipoEventPayload{
			DecisionMS:          testMS(2025, time.May, 1+i),
			ListingMS:           testMS(2025, time.May, 8+i),
			Candidate:           candidate,
			ActualExitReturnPct: day1Return,
		})
	}
	upsertHistoricalResp := performJSON(router, http.MethodPost, "/events", upsertHKIPOEventsRequest{Events: historical})
	if upsertHistoricalResp.Code != http.StatusCreated {
		t.Fatalf("expected status 201, got %d body=%s", upsertHistoricalResp.Code, upsertHistoricalResp.Body.String())
	}
	calibrateResp := performJSON(router, http.MethodPost, "/calibrate", hkipoCalibrateRequest{TestRatio: 0.25})
	if calibrateResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", calibrateResp.Code, calibrateResp.Body.String())
	}
	model19Params := hkipo.DefaultParams()
	model19Raw, err := hkipo.EncodeParams(model19Params)
	if err != nil {
		t.Fatalf("encode decision model #19 params: %v", err)
	}
	model19 := store.GeneRecord{
		BaseModel:  store.BaseModel{ID: 19},
		StrategyID: hkipo.StrategyID,
		ModelType:  hkipoModelTypeDecision,
		Role:       store.GeneRoleChampion,
		ParamPack:  model19Raw,
	}
	model19ActivatedAt := time.Date(2026, time.May, 22, 19, 0, 0, 0, time.UTC)
	model19.ActivatedAt = &model19ActivatedAt
	if err := gormDB.Create(&model19).Error; err != nil {
		t.Fatalf("seed decision model #19: %v", err)
	}
	returnChampionParams := hkipo.DefaultParams()
	returnChampionParams.Config.MaxLossProbability = 0.11
	returnChampionRaw, err := hkipo.EncodeParams(returnChampionParams)
	if err != nil {
		t.Fatalf("encode return champion params: %v", err)
	}
	returnChampion := store.GeneRecord{
		BaseModel:  store.BaseModel{ID: 20},
		StrategyID: hkipo.StrategyID,
		ModelType:  hkipoModelTypeReturn,
		Role:       store.GeneRoleChampion,
		ParamPack:  returnChampionRaw,
	}
	if err := gormDB.Create(&returnChampion).Error; err != nil {
		t.Fatalf("seed return champion #20: %v", err)
	}

	calibrationResp := performJSON(router, http.MethodGet, "/calibration", nil)
	if calibrationResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", calibrationResp.Code, calibrationResp.Body.String())
	}
	var calibration hkipoCalibrationResponse
	if err := json.Unmarshal(calibrationResp.Body.Bytes(), &calibration); err != nil {
		t.Fatalf("decode calibration response: %v", err)
	}
	if calibration.ChampionID != 20 || calibration.ModelRole != store.GeneRoleChampion {
		t.Fatalf("expected #20 to be current return champion, got %+v", calibration)
	}

	modelsResp := performJSON(router, http.MethodGet, "/models", nil)
	if modelsResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", modelsResp.Code, modelsResp.Body.String())
	}
	var modelsPayload struct {
		Models []hkipoModelView `json:"models"`
	}
	if err := json.Unmarshal(modelsResp.Body.Bytes(), &modelsPayload); err != nil {
		t.Fatalf("decode models response: %v", err)
	}
	modelByID := make(map[string]hkipoModelView, len(modelsPayload.Models))
	for _, model := range modelsPayload.Models {
		modelByID[model.ID] = model
	}
	if modelByID["gene:19"].ModelType != hkipoModelTypeDecision || modelByID["gene:19"].Role != store.GeneRoleChampion || !modelByID["gene:19"].IsChampion {
		t.Fatalf("expected model #19 to display as decision champion, got %+v", modelByID["gene:19"])
	}
	if modelByID["gene:20"].ModelType != hkipoModelTypeReturn || !modelByID["gene:20"].IsChampion {
		t.Fatalf("expected model #20 to display as return champion, got %+v", modelByID["gene:20"])
	}
	var persisted19 store.GeneRecord
	if err := gormDB.Where("id = ?", uint(19)).First(&persisted19).Error; err != nil {
		t.Fatalf("load persisted #19: %v", err)
	}
	if persisted19.Role != store.GeneRoleChampion || persisted19.ActivatedAt == nil {
		t.Fatalf("expected #19 to be persisted as active champion, got %+v", persisted19)
	}
	var persisted20 store.GeneRecord
	if err := gormDB.Where("id = ?", uint(20)).First(&persisted20).Error; err != nil {
		t.Fatalf("load persisted #20: %v", err)
	}
	if persisted20.Role != store.GeneRoleChampion || persisted20.ModelType != hkipoModelTypeReturn {
		t.Fatalf("expected #20 to remain return champion, got %+v", persisted20)
	}

	liveEvents := []hkipoEventPayload{}
	for _, code := range []string{"02723", "00901", "03310"} {
		candidate := attractiveResearchCandidate(code)
		candidate.ApplicationLotTiers = []int{1, 5, 10, 20, 50, 100}
		liveEvents = append(liveEvents, hkipoEventPayload{
			DecisionMS: testMS(2030, time.May, 20),
			ListingMS:  testMS(2030, time.June, 1),
			Candidate:  candidate,
		})
	}
	adjacentListingCandidate := attractiveResearchCandidate("09998")
	adjacentListingCandidate.ApplicationLotTiers = []int{1, 5, 10, 20, 50, 100}
	liveEvents = append(liveEvents, hkipoEventPayload{
		DecisionMS: testMS(2030, time.May, 21),
		ListingMS:  testMS(2030, time.June, 2),
		Candidate:  adjacentListingCandidate,
	})
	secondBatchCandidate := attractiveResearchCandidate("03388")
	secondBatchCandidate.ApplicationLotTiers = []int{1, 5, 10, 20, 50, 100}
	liveEvents = append(liveEvents, hkipoEventPayload{
		DecisionMS: testMS(2030, time.May, 28),
		ListingMS:  testMS(2030, time.June, 8),
		Candidate:  secondBatchCandidate,
	})
	listedCandidate := attractiveResearchCandidate("06666")
	listedCandidate.Stage = hkipo.StagePostAllocation
	liveEvents = append(liveEvents, hkipoEventPayload{
		DecisionMS:          testMS(2030, time.May, 28),
		ListingMS:           testMS(2030, time.June, 8),
		Candidate:           listedCandidate,
		ActualExitReturnPct: 0.16,
	})
	completedBatchCandidate := attractiveResearchCandidate("05555")
	completedBatchCandidate.Stage = hkipo.StagePostAllocation
	liveEvents = append(liveEvents, hkipoEventPayload{
		DecisionMS:          testMS(2030, time.May, 15),
		ListingMS:           testMS(2030, time.May, 30),
		Candidate:           completedBatchCandidate,
		ActualExitReturnPct: 0.09,
	})
	upsertLiveResp := performJSON(router, http.MethodPost, "/events", upsertHKIPOEventsRequest{Events: liveEvents})
	if upsertLiveResp.Code != http.StatusCreated {
		t.Fatalf("expected status 201, got %d body=%s", upsertLiveResp.Code, upsertLiveResp.Body.String())
	}

	comparisonResp := performJSON(router, http.MethodGet, "/live-comparison?starting_cash_hkd=1000000&financing_leverage=10&limit=3", nil)
	if comparisonResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", comparisonResp.Code, comparisonResp.Body.String())
	}
	var comparison hkipoLiveComparisonResponse
	if err := json.Unmarshal(comparisonResp.Body.Bytes(), &comparison); err != nil {
		t.Fatalf("decode live comparison response: %v", err)
	}
	if len(comparison.Candidates) != 7 {
		t.Fatalf("expected 7 live candidates, got %+v", comparison.Candidates)
	}
	if len(comparison.Batches) != 3 {
		t.Fatalf("expected 3 live batches, got %+v", comparison.Batches)
	}
	if comparison.Batches[0].DecisionMS != testMS(2030, time.May, 28) || comparison.Batches[1].DecisionMS != testMS(2030, time.May, 21) || comparison.Batches[2].DecisionMS != testMS(2030, time.May, 15) {
		t.Fatalf("expected newest live batches first, got %+v", comparison.Batches)
	}
	if len(comparison.Batches[0].Candidates) != 2 || len(comparison.Batches[1].Candidates) != 4 || len(comparison.Batches[2].Candidates) != 1 {
		t.Fatalf("expected 2+4+1 live batch split, got %+v", comparison.Batches)
	}
	if comparison.Batches[1].ListingFromMS != testMS(2030, time.June, 1) || comparison.Batches[1].ListingToMS != testMS(2030, time.June, 2) {
		t.Fatalf("expected adjacent listing dates to share one funding batch, got %+v", comparison.Batches[1])
	}
	if comparison.Batches[2].Candidates[0].StockCode != "05555" {
		t.Fatalf("expected completed historical batch to stay available, got %+v", comparison.Batches[2])
	}
	if comparison.Batches[2].Candidates[0].ActualDay1ReturnPct != 0.09 {
		t.Fatalf("expected completed historical batch to expose actual return, got %+v", comparison.Batches[2].Candidates[0])
	}
	if len(comparison.Plans) < 5 {
		t.Fatalf("expected first batch baseline equal, two all-in baselines, and champion model, got %+v", comparison.Plans)
	}
	planByID := make(map[string]hkipoLiveComparisonPlanView, len(comparison.Plans))
	for _, plan := range comparison.Plans {
		planByID[plan.ID] = plan
	}
	equalPlan, ok := planByID["baseline_equal"]
	if !ok {
		t.Fatalf("expected baseline_equal plan, got %+v", comparison.Plans)
	}
	if equalPlan.Summary.SubscribeCount != 2 {
		t.Fatalf("expected equal baseline to subscribe all candidates, got %+v", equalPlan.Summary)
	}
	if planByID["baseline_all_in_03388"].Summary.SubscribeCount != 1 {
		t.Fatalf("expected 03388 all-in baseline, got %+v", planByID["baseline_all_in_03388"])
	}
	modelPlan, hasModel := planByID["gene:19"]
	if !hasModel || len(modelPlan.Legs) != 2 {
		t.Fatalf("expected champion model #19 comparison plan, got %+v", comparison.Plans)
	}
	if modelPlan.Role != store.GeneRoleChampion || !modelPlan.IsChampion {
		t.Fatalf("expected champion model #19 plan metadata, got %+v", modelPlan)
	}
	bundlePlan, hasBundlePlan := planByID["champion_bundle"]
	if !hasBundlePlan {
		t.Fatalf("expected default champion bundle plan, got %+v", comparison.Plans)
	}
	if bundlePlan.ReturnModel != "gene:20" || bundlePlan.DecisionModel != "gene:19" {
		t.Fatalf("expected live comparison to use champion bundle instead of newest gene, got %+v", bundlePlan)
	}
	if decisionPlan, ok := planByID["gene:19"]; ok && (!decisionPlan.IsChampion || decisionPlan.DecisionModel != "gene:19") {
		t.Fatalf("expected model #19 plan to be decision champion, got %+v", decisionPlan)
	}
	if len(equalPlan.Legs) == len(modelPlan.Legs) && len(equalPlan.Legs) > 0 {
		for i := range equalPlan.Legs {
			if equalPlan.Legs[i].StockCode != modelPlan.Legs[i].StockCode {
				continue
			}
			if equalPlan.Legs[i].LossProbability != modelPlan.Legs[i].LossProbability {
				t.Fatalf("expected baseline to reuse model loss probability for %s, baseline=%f model=%f", equalPlan.Legs[i].StockCode, equalPlan.Legs[i].LossProbability, modelPlan.Legs[i].LossProbability)
			}
		}
	}
}

func TestSummarizeLivePlanIgnoresSkippedLegForecasts(t *testing.T) {
	legs := []hkipoLivePlanLegView{
		{
			Action:                hkipo.ActionSkip,
			ApplicationAmountHKD:  10_000_000,
			CashRequiredHKD:       1_000_000,
			ExpectedDay1ReturnPct: 0.88,
			LossProbability:       0.92,
			ExpectedNetHKD:        200_000,
		},
		{
			Action:                hkipo.ActionSubscribe,
			ApplicationAmountHKD:  100_000,
			CashRequiredHKD:       10_000,
			ExpectedDay1ReturnPct: 0.12,
			LossProbability:       0.31,
			ExpectedNetHKD:        500,
		},
	}

	summary := summarizeLivePlan(legs)
	if summary.SubscribeCount != 1 || summary.SkipCount != 1 {
		t.Fatalf("expected one subscribed and one skipped leg, got %+v", summary)
	}
	if summary.TotalApplicationHKD != 100_000 || summary.TotalCashRequiredHKD != 10_000 || summary.ExpectedNetHKD != 500 {
		t.Fatalf("expected skipped leg to be excluded from totals, got %+v", summary)
	}
	if diff := summary.AverageDay1ReturnPct - 0.12; diff < -1e-12 || diff > 1e-12 {
		t.Fatalf("expected skipped leg to be excluded from weighted day1 return, got %+v", summary)
	}
	if diff := summary.AverageLossProbability - 0.31; diff < -1e-12 || diff > 1e-12 {
		t.Fatalf("expected skipped leg to be excluded from weighted forecasts, got %+v", summary)
	}
}

func TestHKIPOResearchLiveComparisonUsesAllocationLadderFile(t *testing.T) {
	ladderPath := filepath.Join(t.TempDir(), "allocation_ladder_results.tsv")
	fixture := "stock_code\tstock_name\tlisting_date\toffer_price\tlot_size\tpublic_subscription_multiple\tmargin_subscription_multiple\tpublic_offer_ratio\tclawback_ratio\tapplication_lots\tapplication_amount_hkd\tvalid_applications\tactual_allocated_lots\tactual_allocated_amount_hkd\tactual_allocation_rate\tbasis_of_allocation\tsource\tsource_note\n" +
		"09999\tHistorical\t2024-01-02\t10\t100\t200\t200\t0.1\t3.5\t2000\t2000000\t10\t8\t8000\t0.004\tbasis\tofficial_allotment_result\tunit\n" +
		"08888\tFuture\t2035-01-02\t10\t100\t200\t200\t0.1\t3.5\t2000\t2000000\t10\t100\t100000\t0.05\tbasis\tofficial_allotment_result\tfuture\n"
	if err := os.WriteFile(ladderPath, []byte(fixture), 0o644); err != nil {
		t.Fatalf("write ladder fixture: %v", err)
	}
	t.Setenv("HKIPO_ALLOCATION_LADDER_RESULTS_PATH", ladderPath)

	router := newHKIPOResearchTestRouter(t)
	candidate := attractiveResearchCandidate("09998")
	candidate.OfferPriceHKD = 10
	candidate.BoardLotSize = 100
	candidate.PublicSubscriptionMultiple = 200
	candidate.MarginSubscriptionMultiple = 200
	candidate.ApplicationLotTiers = []int{2000}
	upsertResp := performJSON(router, http.MethodPost, "/events", upsertHKIPOEventsRequest{Events: []hkipoEventPayload{{
		DecisionMS: testMS(2030, time.May, 20),
		ListingMS:  testMS(2030, time.June, 1),
		Candidate:  candidate,
	}}})
	if upsertResp.Code != http.StatusCreated {
		t.Fatalf("expected status 201, got %d body=%s", upsertResp.Code, upsertResp.Body.String())
	}

	comparisonResp := performJSON(router, http.MethodGet, "/live-comparison?starting_cash_hkd=1000000&financing_leverage=10", nil)
	if comparisonResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", comparisonResp.Code, comparisonResp.Body.String())
	}
	var comparison hkipoLiveComparisonResponse
	if err := json.Unmarshal(comparisonResp.Body.Bytes(), &comparison); err != nil {
		t.Fatalf("decode live comparison response: %v", err)
	}
	if comparison.CalibrationCoverageSummary.TotalLadderRows != 2 {
		t.Fatalf("expected coverage to see two ladder rows, got %+v", comparison.CalibrationCoverageSummary)
	}
	if comparison.CalibrationCoverageSummary.UsableLadderSamples != 0 {
		t.Fatalf("expected post-decision ladder samples to be excluded from prediction calibration, got %+v", comparison.CalibrationCoverageSummary)
	}
	if len(comparison.Plans) == 0 || len(comparison.Plans[0].Legs) == 0 {
		t.Fatalf("expected live plan leg, got %+v", comparison.Plans)
	}
	if comparison.Plans[0].Legs[0].AllocationSource == hkipo.AllocationSourceCalibratedLadder {
		t.Fatalf("expected live prediction to avoid post-decision ladder calibration, got %+v", comparison.Plans[0].Legs[0])
	}
}

func TestRowsToBatchesAlignsAllotmentResultsToApplicationTiersForBacktestDecision(t *testing.T) {
	rows := []store.HKIPOEvent{{
		DecisionMS:                 testMS(2025, time.June, 1),
		StockCode:                  "09999",
		Stage:                      hkipo.StagePreSubscription,
		OfferPriceHKD:              10,
		BoardLotSize:               100,
		PublicSubscriptionMultiple: 100,
		OneLotSuccessRate:          0.50,
		ActualExitReturnPct:        0.20,
		ApplicationLotTiersJSON:    `[10,20,40]`,
		ApplicationLotTiersSource:  hkipo.ApplicationLotTiersSourceHKEXProspectus,
	}}
	batches := rowsToBatchesWithActualAllocationRates(rows, map[string]map[int]float64{
		"09999": {9: 0.30, 11: 0.20, 40: 0.05},
	})

	if len(batches) != 1 || len(batches[0].Events) != 1 {
		t.Fatalf("expected one backtest event, got %+v", batches)
	}
	candidate := batches[0].Events[0].Candidate
	if candidate.OneLotSuccessRate != 0 {
		t.Fatalf("decision candidate must not expose post-allocation one-lot rate, got %+v", candidate)
	}
	if candidate.ApplicationLotTiersSource != hkipo.ApplicationLotTiersSourceHKEXProspectus {
		t.Fatalf("expected official public application tier source, got %+v", candidate)
	}
	if len(candidate.ApplicationLotTiers) != 3 || candidate.ApplicationLotTiers[0] != 10 || candidate.ApplicationLotTiers[1] != 20 || candidate.ApplicationLotTiers[2] != 40 {
		t.Fatalf("expected stored application tiers to drive backtest decisions, got %+v", candidate.ApplicationLotTiers)
	}
	rates := batches[0].Events[0].ActualAllocationRatesByLots
	if len(rates) != 2 {
		t.Fatalf("expected result rates to align onto application tiers, got %+v", rates)
	}
	if diff := rates[10] - 0.25; diff < -1e-12 || diff > 1e-12 {
		t.Fatalf("expected 9/11 result tiers to align into 10-lot application tier average, got %+v", rates)
	}
	if diff := rates[40] - 0.05; diff < -1e-12 || diff > 1e-12 {
		t.Fatalf("expected exact 40-lot result tier to remain at 40-lot application tier, got %+v", rates)
	}
	if _, ok := rates[9]; ok {
		t.Fatalf("result tier 9 should not be recorded as an application tier, got %+v", rates)
	}
}

func TestRowsToBatchesDerivesApplicationTiersFromAllotmentResults(t *testing.T) {
	rows := []store.HKIPOEvent{{
		DecisionMS:                 testMS(2025, time.June, 2),
		StockCode:                  "09999",
		Stage:                      hkipo.StagePreSubscription,
		OfferPriceHKD:              10,
		BoardLotSize:               100,
		PublicSubscriptionMultiple: 100,
		ActualExitReturnPct:        0.20,
	}}
	batches := rowsToBatchesWithActualAllocationRates(rows, map[string]map[int]float64{
		"09999": {10: 0.30, 20: 0.20, 40: 0.05},
	})

	if len(batches) != 1 || len(batches[0].Events) != 1 {
		t.Fatalf("expected one backtest event, got %+v", batches)
	}
	candidate := batches[0].Events[0].Candidate
	if candidate.ApplicationLotTiersSource != hkipo.ApplicationLotTiersSourceOfficialAllotment {
		t.Fatalf("expected official allotment tiers to be injected, got %+v", candidate)
	}
	if !reflect.DeepEqual(candidate.ApplicationLotTiers, []int{10, 20, 40}) {
		t.Fatalf("expected official result lots to become application tiers, got %+v", candidate.ApplicationLotTiers)
	}
}

func TestResearchCashCapKeeps07630BelowTenTimesStartingCash(t *testing.T) {
	rows := []store.HKIPOEvent{{
		DecisionMS:                 testMS(2026, time.May, 5),
		StockCode:                  "07630",
		Stage:                      hkipo.StagePreSubscription,
		OfferPriceHKD:              20.1,
		BoardLotSize:               200,
		PublicSubscriptionMultiple: 2281.4,
		RecentIPOAvgReturn:         1.08,
		RecentIPOWinRate:           0.93,
		ActualExitReturnPct:        1.08,
	}}
	batches := rowsToBatchesWithActualAllocationRates(rows, map[string]map[int]float64{
		"07630": {2000: 0.0003739863, 2500: 0.000344629, 3000: 0.0003333333},
	})
	if len(batches) != 1 || len(batches[0].Events) != 1 {
		t.Fatalf("expected one backtest event, got %+v", batches)
	}

	params := hkipo.DefaultParams()
	params.Config.MaxCashPctPerIPO = 2
	params.Config.FinancingLeverage = 10
	params.Config.FixedApplicationFee = 0
	params.Config.MaxLossProbability = 1
	params.Config.MinExpectedNetPct = -1
	params = applyHKIPOResearchCashCap(params, 1_000_000)

	output := hkipo.Step(hkipo.Input{
		NowMS:            rows[0].DecisionMS,
		AvailableCashHKD: 1_000_000,
		Candidates:       []hkipo.CandidateSnapshot{batches[0].Events[0].Candidate},
	}, params)
	if len(output.Subscriptions) != 1 {
		t.Fatalf("expected one prediction, got %+v", output.Subscriptions)
	}
	intent := output.Subscriptions[0]
	if intent.ApplicationAmountHKD > 10_000_000 {
		t.Fatalf("07630 application amount must not exceed 10x starting cash, got %.2f", intent.ApplicationAmountHKD)
	}
	if intent.ApplicationAmountHKD != 8_040_000 {
		t.Fatalf("expected 07630 to choose 2000 lots under 10m cap, got %+v", intent)
	}
	if intent.Metadata["application_lots"] != 2000 {
		t.Fatalf("expected selected official tier to be 2000 lots, got %+v", intent.Metadata)
	}
}

func newHKIPOResearchTestRouter(t *testing.T) *gin.Engine {
	router, _ := newHKIPOResearchTestRouterWithDB(t)
	return router
}

func newHKIPOResearchTestRouterWithDB(t *testing.T) (*gin.Engine, *gorm.DB) {
	t.Helper()
	gin.SetMode(gin.TestMode)

	gormDB, err := gorm.Open(sqlite.Dialector{DriverName: "sqlite", DSN: t.TempDir() + "/hkipo.db"}, &gorm.Config{})
	if err != nil {
		t.Fatalf("open sqlite db: %v", err)
	}
	sqlDB, err := gormDB.DB()
	if err != nil {
		t.Fatalf("unwrap sqlite db: %v", err)
	}
	t.Cleanup(func() {
		_ = sqlDB.Close()
	})
	if err := gormDB.AutoMigrate(&store.HKIPOEvent{}, &store.HKIPOUnlistedSubscription{}, &store.GeneRecord{}); err != nil {
		t.Fatalf("auto migrate sqlite db: %v", err)
	}

	handler := NewHKIPOResearchHandler(&store.DB{DB: gormDB})
	router := gin.New()
	router.POST("/events", handler.UpsertEvents)
	router.GET("/events", handler.ListEvents)
	router.GET("/unlisted-subscriptions", handler.ListUnlistedSubscriptions)
	router.GET("/models", handler.ListModels)
	router.GET("/model-components", handler.ListModelComponents)
	router.POST("/model-components/:id/promote", handler.PromoteModelComponent)
	router.GET("/model-bundle", handler.ModelBundle)
	router.GET("/summary", handler.Summary)
	router.GET("/calibration", handler.Calibration)
	router.POST("/calibrate", handler.Calibrate)
	router.GET("/live-comparison", handler.LiveComparison)
	router.GET("/predictions", handler.Predictions)
	router.POST("/backtests", handler.Backtest)
	return router, gormDB
}

func performJSON(router *gin.Engine, method, path string, body any) *httptest.ResponseRecorder {
	var buf bytes.Buffer
	if body != nil {
		_ = json.NewEncoder(&buf).Encode(body)
	}
	req := httptest.NewRequest(method, path, &buf)
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	rec := httptest.NewRecorder()
	router.ServeHTTP(rec, req)
	return rec
}

func attractiveResearchCandidate(code string) hkipo.CandidateSnapshot {
	return hkipo.CandidateSnapshot{
		StockCode:                         code,
		Stage:                             hkipo.StagePreSubscription,
		OfferPriceHKD:                     20,
		BoardLotSize:                      100,
		DaysLocked:                        6,
		PublicOfferPct:                    0.10,
		RevenueGrowth:                     0.65,
		GrossMargin:                       0.58,
		NetMargin:                         0.22,
		OperatingCashFlowMargin:           0.20,
		SponsorScore:                      0.85,
		UnderwriterScore:                  0.80,
		CornerstonePct:                    0.35,
		HSI20DLogReturn:                   0.04,
		HSTECH20DLogReturn:                0.10,
		Sector20DLogReturn:                0.12,
		MarketVolatility21D:               0.015,
		RecentIPOAvgReturn:                0.16,
		RecentIPOWinRate:                  0.75,
		RecentIPOBreakRate:                0.12,
		MarginSubscriptionMultiple:        80,
		PublicSubscriptionMultiple:        120,
		InternationalSubscriptionMultiple: 12,
		OneLotSuccessRate:                 0.35,
		FinancingAPR:                      0.04,
		FeePct:                            0.0005,
	}
}

func seedHKIPOTestGene(t *testing.T, db *gorm.DB, id uint, modelType, role string, params hkipo.Params) store.GeneRecord {
	t.Helper()
	raw, err := hkipo.EncodeParams(params)
	if err != nil {
		t.Fatalf("encode hkipo test gene params: %v", err)
	}
	gene := store.GeneRecord{
		BaseModel:  store.BaseModel{ID: id},
		StrategyID: hkipo.StrategyID,
		ModelType:  modelType,
		Role:       role,
		ParamPack:  raw,
	}
	if role == store.GeneRoleChampion {
		activatedAt := time.Date(2026, time.May, 23, int(id), 0, 0, 0, time.UTC)
		gene.ActivatedAt = &activatedAt
	}
	if err := db.Create(&gene).Error; err != nil {
		t.Fatalf("seed hkipo %s gene #%d: %v", modelType, id, err)
	}
	return gene
}

func assertHKIPOTestGeneRole(t *testing.T, db *gorm.DB, id uint, modelType, role string) {
	t.Helper()
	var gene store.GeneRecord
	if err := db.Where("id = ?", id).First(&gene).Error; err != nil {
		t.Fatalf("load hkipo gene #%d: %v", id, err)
	}
	if gene.ModelType != modelType || gene.Role != role {
		t.Fatalf("expected gene #%d to be %s %s, got model_type=%s role=%s", id, modelType, role, gene.ModelType, gene.Role)
	}
}

func testMS(year int, month time.Month, day int) int64 {
	return time.Date(year, month, day, 0, 0, 0, 0, time.UTC).UnixMilli()
}

func twoDigit(value int) string {
	if value < 10 {
		return "0" + string(rune('0'+value))
	}
	return string(rune('0'+value/10)) + string(rune('0'+value%10))
}
