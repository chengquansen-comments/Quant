package api

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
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
	payload := upsertHKIPOEventsRequest{
		Events: []hkipoEventPayload{{
			DecisionMS:           testMS(2024, time.January, 8),
			ListingMS:            testMS(2024, time.January, 15),
			DataAsOfMS:           testMS(2024, time.January, 7),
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

func TestHKIPOResearchHandlerCalibratePersistsChampion(t *testing.T) {
	router := newHKIPOResearchTestRouter(t)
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
			DecisionMS:          testMS(2024, time.January, 1+i),
			ListingMS:           testMS(2024, time.January, 8+i),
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
	if payload.ChampionID == 0 || payload.Report.SampleCount != 24 {
		t.Fatalf("unexpected calibration payload %+v", payload)
	}
	if payload.ParamPack.Config.ModelKind != hkipo.ModelKindRidgeV1 || len(payload.ParamPack.Config.ReturnCoefficients) == 0 {
		t.Fatalf("expected ridge-v1 model params, got %+v", payload.ParamPack.Config)
	}
	if payload.ParamPack.Config.FeatureDefaults["public_subscription_multiple"] <= 0 {
		t.Fatalf("expected calibration to persist live demand defaults, got %+v", payload.ParamPack.Config.FeatureDefaults)
	}
	if _, ok := payload.ParamPack.Config.FeatureDefaults["one_lot_success_rate"]; ok {
		t.Fatalf("clean calibration must not persist post-allocation one-lot defaults, got %+v", payload.ParamPack.Config.FeatureDefaults)
	}

	calibrationResp := performJSON(router, http.MethodGet, "/calibration", nil)
	if calibrationResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", calibrationResp.Code, calibrationResp.Body.String())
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

func TestHKIPOResearchHandlerLiveComparison(t *testing.T) {
	router := newHKIPOResearchTestRouter(t)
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
			DecisionMS:          testMS(2024, time.February, 1+i),
			ListingMS:           testMS(2024, time.February, 8+i),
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
	secondBatchCandidate := attractiveResearchCandidate("03388")
	secondBatchCandidate.ApplicationLotTiers = []int{1, 5, 10, 20, 50, 100}
	liveEvents = append(liveEvents, hkipoEventPayload{
		DecisionMS: testMS(2030, time.May, 28),
		ListingMS:  testMS(2030, time.June, 8),
		Candidate:  secondBatchCandidate,
	})
	upsertLiveResp := performJSON(router, http.MethodPost, "/events", upsertHKIPOEventsRequest{Events: liveEvents})
	if upsertLiveResp.Code != http.StatusCreated {
		t.Fatalf("expected status 201, got %d body=%s", upsertLiveResp.Code, upsertLiveResp.Body.String())
	}

	comparisonResp := performJSON(router, http.MethodGet, "/live-comparison?starting_cash_hkd=1000000&financing_leverage=10", nil)
	if comparisonResp.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d body=%s", comparisonResp.Code, comparisonResp.Body.String())
	}
	var comparison hkipoLiveComparisonResponse
	if err := json.Unmarshal(comparisonResp.Body.Bytes(), &comparison); err != nil {
		t.Fatalf("decode live comparison response: %v", err)
	}
	if len(comparison.Candidates) != 4 {
		t.Fatalf("expected 4 live candidates, got %+v", comparison.Candidates)
	}
	if len(comparison.Batches) != 2 {
		t.Fatalf("expected 2 live batches, got %+v", comparison.Batches)
	}
	if len(comparison.Batches[0].Candidates) != 3 || len(comparison.Batches[1].Candidates) != 1 {
		t.Fatalf("expected 3+1 live batch split, got %+v", comparison.Batches)
	}
	if len(comparison.Plans) < 5 {
		t.Fatalf("expected first batch baseline equal, three all-in baselines, and champion model, got %+v", comparison.Plans)
	}
	planByID := make(map[string]hkipoLiveComparisonPlanView, len(comparison.Plans))
	for _, plan := range comparison.Plans {
		planByID[plan.ID] = plan
	}
	equalPlan, ok := planByID["baseline_equal"]
	if !ok {
		t.Fatalf("expected baseline_equal plan, got %+v", comparison.Plans)
	}
	if equalPlan.Summary.SubscribeCount != 3 {
		t.Fatalf("expected equal baseline to subscribe all candidates, got %+v", equalPlan.Summary)
	}
	if planByID["baseline_all_in_02723"].Summary.SubscribeCount != 1 {
		t.Fatalf("expected 02723 all-in baseline, got %+v", planByID["baseline_all_in_02723"])
	}
	var modelPlan hkipoLiveComparisonPlanView
	hasModel := false
	for _, plan := range comparison.Plans {
		if plan.Kind == "model" && len(plan.Legs) == 3 {
			hasModel = true
			modelPlan = plan
		}
	}
	if !hasModel {
		t.Fatalf("expected at least one model comparison plan, got %+v", comparison.Plans)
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

func TestRowsToBatchesInjectsOfficialApplicationTiersForBacktestDecision(t *testing.T) {
	rows := []store.HKIPOEvent{{
		DecisionMS:                 testMS(2025, time.June, 1),
		StockCode:                  "09999",
		Stage:                      hkipo.StagePreSubscription,
		OfferPriceHKD:              10,
		BoardLotSize:               100,
		PublicSubscriptionMultiple: 100,
		OneLotSuccessRate:          0.50,
		ActualExitReturnPct:        0.20,
	}}
	batches := rowsToBatchesWithActualAllocationRates(rows, map[string]map[int]float64{
		"09999": map[int]float64{10: 0.20, 20: 0.15},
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
	if len(candidate.ApplicationLotTiers) != 2 || candidate.ApplicationLotTiers[0] != 10 || candidate.ApplicationLotTiers[1] != 20 {
		t.Fatalf("expected official application tiers to drive backtest decisions, got %+v", candidate.ApplicationLotTiers)
	}
}

func newHKIPOResearchTestRouter(t *testing.T) *gin.Engine {
	t.Helper()
	gin.SetMode(gin.TestMode)

	gormDB, err := gorm.Open(sqlite.Open(filepath.Join(t.TempDir(), "hkipo.db")), &gorm.Config{})
	if err != nil {
		t.Fatalf("open sqlite db: %v", err)
	}
	if err := gormDB.AutoMigrate(&store.HKIPOEvent{}, &store.GeneRecord{}); err != nil {
		t.Fatalf("auto migrate sqlite db: %v", err)
	}

	handler := NewHKIPOResearchHandler(&store.DB{DB: gormDB})
	router := gin.New()
	router.POST("/events", handler.UpsertEvents)
	router.GET("/events", handler.ListEvents)
	router.GET("/models", handler.ListModels)
	router.GET("/summary", handler.Summary)
	router.GET("/calibration", handler.Calibration)
	router.POST("/calibrate", handler.Calibrate)
	router.GET("/live-comparison", handler.LiveComparison)
	router.GET("/predictions", handler.Predictions)
	router.POST("/backtests", handler.Backtest)
	return router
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

func testMS(year int, month time.Month, day int) int64 {
	return time.Date(year, month, day, 0, 0, 0, 0, time.UTC).UnixMilli()
}

func twoDigit(value int) string {
	if value < 10 {
		return "0" + string(rune('0'+value))
	}
	return string(rune('0'+value/10)) + string(rune('0'+value%10))
}
