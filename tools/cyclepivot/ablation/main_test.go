package main

import (
	"context"
	"encoding/csv"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/cyclepivot"
	"quantsaas/internal/strategies/cyclepivotma"
)

func TestEvaluateMultiStartSkipsUnavailableStartsAndSummarizes(t *testing.T) {
	bars := testBarsFrom(time.Date(2020, 1, 1, 0, 0, 0, 0, time.UTC), 1000)
	presets := presetsWithResearchModes(cyclepivot.ATHModeHigh, cyclepivot.DrawdownModeHighToClose)

	report, err := evaluateMultiStart(context.Background(), bars, presets)
	if err != nil {
		t.Fatalf("evaluateMultiStart failed: %v", err)
	}
	if len(report.Skipped) == 0 {
		t.Fatalf("expected unavailable starts to be skipped")
	}
	if len(report.Rows) == 0 {
		t.Fatalf("expected at least one evaluated multi-start row")
	}
	if len(report.MultiStartRankTable) == 0 {
		t.Fatalf("expected multi-start rank table")
	}
	if report.BestMultiStartCandidate == "" {
		t.Fatalf("expected best multi-start candidate to be populated")
	}
	for _, row := range report.MultiStartRankTable {
		if row.Name == "" || row.EvaluationCount == 0 {
			t.Fatalf("summary row missing fields: %+v", row)
		}
	}
}

func TestExplorationPresetsOnlyRequestedValidationSet(t *testing.T) {
	presets := presetsWithResearchModes(cyclepivot.ATHModeHigh, cyclepivot.DrawdownModeHighToClose)
	want := []string{
		legacyRunName,
		"legacy_low_turnover_overlay",
		sellBypassRunName,
		"legacy_low_turnover_risk_bypass",
		"legacy_low_turnover_drawdown_guard",
	}
	if len(presets) != len(want) {
		t.Fatalf("preset count = %d, want %d", len(presets), len(want))
	}
	for i, preset := range presets {
		if preset.Name != want[i] {
			t.Fatalf("preset %d = %s, want %s", i, preset.Name, want[i])
		}
		if preset.Params.Config.ATHMode != cyclepivot.ATHModeHigh || preset.Params.Config.DrawdownMode != cyclepivot.DrawdownModeHighToClose {
			t.Fatalf("research modes were not applied to %s: %+v", preset.Name, preset.Params.Config)
		}
	}
}

func TestSellBypassSensitivityPresetsCoverRequestedGrid(t *testing.T) {
	presets := sellBypassSensitivityPresets(cyclepivot.ATHModeHigh, cyclepivot.DrawdownModeHighToClose)
	if len(presets) != 27 {
		t.Fatalf("sensitivity preset count = %d, want 27", len(presets))
	}
	seen := map[string]struct{}{}
	for _, preset := range presets {
		if preset.Params.Config.Mode != cyclepivot.ModeLegacyOverlay || preset.Params.Config.LegacyOverlayMode != cyclepivot.LegacyOverlayLowTurnoverSellBypass {
			t.Fatalf("unexpected sensitivity config for %s: %+v", preset.Name, preset.Params.Config)
		}
		if preset.Params.Config.ATHMode != cyclepivot.ATHModeHigh || preset.Params.Config.DrawdownMode != cyclepivot.DrawdownModeHighToClose {
			t.Fatalf("research modes were not applied to %s: %+v", preset.Name, preset.Params.Config)
		}
		seen[preset.Name] = struct{}{}
	}
	if len(seen) != len(presets) {
		t.Fatalf("sensitivity preset names are not unique")
	}
}

func TestExplorationRejectsCloseOnlyAndDatasetFallback(t *testing.T) {
	if err := validateModes(dataSourceDatasetJSON, cyclepivot.ATHModeHigh, cyclepivot.DrawdownModeHighToClose); err == nil {
		t.Fatalf("dataset_json should be rejected for exploration")
	}
	quality, warnings := validateOHLCBars([]quant.Bar{
		{OpenTime: 1, Open: 100, High: 100, Low: 100, Close: 100},
		{OpenTime: 2, Open: 101, High: 101, Low: 101, Close: 101},
	})
	if quality != "close_only" || len(warnings) == 0 {
		t.Fatalf("quality=%s warnings=%v, want close_only warning", quality, warnings)
	}
}

func TestServiceBacktestRequestDoesNotSendVolume(t *testing.T) {
	rawParams, err := cyclepivot.EncodeParams(cyclepivot.DefaultParams())
	if err != nil {
		t.Fatalf("encode params: %v", err)
	}
	payload := serviceBacktestRequest{
		StrategyID: cyclepivot.StrategyID,
		Symbol:     "BTCUSDT",
		Interval:   "1d",
		FromMS:     1,
		ToMS:       2,
		ParamPack:  rawParams,
	}
	raw, err := json.Marshal(payload)
	if err != nil {
		t.Fatalf("marshal payload: %v", err)
	}
	if strings.Contains(strings.ToLower(string(raw)), "volume") {
		t.Fatalf("service exploration request must not include volume: %s", raw)
	}
}

func TestSellBypassValidationArtifactsGenerate(t *testing.T) {
	outDir := t.TempDir()
	rep := explorationReport{
		DataQuality: explorationDataQuality{
			DataSource:  dataSourceKLineTable,
			Symbol:      "BTCUSDT",
			Interval:    "1d",
			DataQuality: "ohlc",
			RowCount:    2,
		},
		RankTable: []runReport{
			{Name: legacyRunName, ROI: 1.2, CAGR: 0.2, MaxDD: 0.3, MAR: 0.66, Sharpe: 1, Sortino: 1.1, Turnover: 4, Trades: 10},
			{Name: sellBypassRunName, ROI: 1.0, CAGR: 0.18, MaxDD: 0.25, MAR: 0.72, Sharpe: 1.1, Sortino: 1.2, Turnover: 2, Trades: 7, CandidateTopCount: 1},
		},
		SellBypassMultiStart: sellBypassMultiStartReport{
			Rows: []sellBypassMultiStartRow{
				{StartDate: "2020-05-11", Name: legacyRunName, ROI: 1.2, CAGR: 0.2, MaxDD: 0.3, MAR: 0.66, Turnover: 4, Trades: 10, ROIRetentionVsLegacy: 1, ValidationGatePassed: true},
				{StartDate: "2020-05-11", Name: sellBypassRunName, ROI: 1.0, CAGR: 0.18, MaxDD: 0.25, MAR: 0.72, Turnover: 2, Trades: 7, ROIRetentionVsLegacy: 0.9, MaxDDDeltaVsLegacy: -0.05, MARDeltaVsLegacy: 0.06, TurnoverReductionVsLegacy: 2, TradesReductionVsLegacy: 3, ValidationGatePassed: true},
			},
		},
		SellBypassStageSegments: sellBypassStageSegmentReport{
			Rows: []sellBypassStageSegmentRow{
				{Segment: "2022_bear", Name: legacyRunName, StartDate: "2022-01-01", EndDate: "2022-12-31", ROI: -0.4, MaxDD: 0.5, MAR: -0.8, Turnover: 2, Trades: 8, AveragePosition: 0.7},
				{Segment: "2022_bear", Name: sellBypassRunName, StartDate: "2022-01-01", EndDate: "2022-12-31", ROI: -0.35, MaxDD: 0.45, MAR: -0.7, Turnover: 1.4, Trades: 5, AveragePosition: 0.6, ROIRetentionVsLegacy: 0.8, DrawdownDeltaVsLegacy: -0.05, TurnoverDeltaVsLegacy: -0.6, SellBypassTriggerCount: 2},
			},
		},
		SellBypassSensitivity: sellBypassSensitivityReport{
			Rows: []sellBypassSensitivityRow{
				{Name: "sell_bypass_delta_0_07_state_7_same_10", MinRebalanceDelta: 0.07, StateChangeCooldownBars: 7, SameDirectionTradeCooldownBars: 10, ROI: 1.0, CAGR: 0.18, MaxDD: 0.25, MAR: 0.72, Turnover: 2, Trades: 7, ROIRetentionVsLegacy: 0.9, MaxDDDeltaVsLegacy: -0.05, MARDeltaVsLegacy: 0.06, TurnoverReductionVsLegacy: 2, TradesReductionVsLegacy: 3, BlockedReductions: 1, BypassedReductions: 2, ValidationGatePassed: true},
			},
		},
	}
	artifacts, err := writeExplorationArtifacts(outDir, rep)
	if err != nil {
		t.Fatalf("writeExplorationArtifacts failed: %v", err)
	}
	for _, key := range []string{"multistart_csv", "stage_segments_csv", "sensitivity_csv"} {
		if _, err := os.Stat(artifacts[key]); err != nil {
			t.Fatalf("%s missing: %v", key, err)
		}
	}
	file, err := os.Open(filepath.Clean(artifacts["multistart_csv"]))
	if err != nil {
		t.Fatalf("open multistart csv: %v", err)
	}
	defer file.Close()
	records, err := csv.NewReader(file).ReadAll()
	if err != nil {
		t.Fatalf("read multistart csv: %v", err)
	}
	if len(records) != 3 || records[0][0] != "start_date" || records[1][1] != legacyRunName {
		t.Fatalf("unexpected multistart csv records: %#v", records)
	}
	if !strings.Contains(filepath.ToSlash(artifacts["report_json"]), "cyclepivot_sell_bypass_validation_report.json") {
		t.Fatalf("unexpected report artifact path: %s", artifacts["report_json"])
	}
}

func TestSellBypassValidationSummariesAndReviewGenerate(t *testing.T) {
	rows := []sellBypassMultiStartRow{
		{StartDate: "2015-01-01", Name: sellBypassRunName, ROIRetentionVsLegacy: 0.90, MaxDDDeltaVsLegacy: -0.01, MARDeltaVsLegacy: 0.02, TurnoverReductionVsLegacy: 1, TradesReductionVsLegacy: 2, ValidationGatePassed: true},
		{StartDate: "2017-01-01", Name: sellBypassRunName, ROIRetentionVsLegacy: 0.86, MaxDDDeltaVsLegacy: 0.00, MARDeltaVsLegacy: 0.01, TurnoverReductionVsLegacy: 1, TradesReductionVsLegacy: 2, ValidationGatePassed: true},
		{StartDate: "2021-11-10", Name: sellBypassRunName, ROIRetentionVsLegacy: 0.70, MaxDDDeltaVsLegacy: 0.02, MARDeltaVsLegacy: -0.01, TurnoverReductionVsLegacy: 1, TradesReductionVsLegacy: 2},
	}
	summaries := summarizeSellBypassMultiStart(rows)
	if len(summaries) != 1 || summaries[0].StartsPassingValidationGate != 2 || summaries[0].StartsROIRetentionAbove85 != 2 {
		t.Fatalf("unexpected multi-start summary: %+v", summaries)
	}

	stage := sellBypassStageSegmentReport{
		BullRecoverySegmentsChecked: 2,
		BullRecoverySegmentsPassed:  1,
		BearSegmentsChecked:         1,
		BearSegmentsPassed:          1,
	}
	sensitivity := sellBypassSensitivityReport{Rows: []sellBypassSensitivityRow{
		{MinRebalanceDelta: 0.05, ValidationGatePassed: true},
		{MinRebalanceDelta: 0.07, ValidationGatePassed: true},
		{MinRebalanceDelta: 0.10, ValidationGatePassed: true},
	}}
	review := buildSellBypassCandidateReview(
		[]runReport{
			{Name: legacyRunName, ROI: 1.0, MaxDD: 0.30, MAR: 1.0, Turnover: 10, Trades: 100},
			{Name: sellBypassRunName, ROI: 0.90, MaxDD: 0.29, MAR: 1.05, Turnover: 7, Trades: 70},
		},
		sellBypassMultiStartReport{Summary: summaries[0]},
		stage,
		sensitivity,
	)
	if !review.FullSamplePassed || !review.MultiStartPassed || !review.StageSegmentPassed || !review.SensitivityPassed {
		t.Fatalf("expected validation gates to pass: %+v", review)
	}
	if !review.ShouldEnterGASearch || review.ShouldBeCandidateDefault != "watchlist" || !review.KeepDefaultLegacy {
		t.Fatalf("unexpected candidate review: %+v", review)
	}
}

func TestRepairDiagnosticsAttributionAndConclusionGenerate(t *testing.T) {
	runs := []runResult{
		{Name: "cyclepivot_legacy", Metrics: backtestMetricsForTest(1000, 2.0, 0.40, 1.2, 10, []float64{0.8, 0.8, 0.6})},
		{Name: "legacy_low_turnover_sell_bypass", Metrics: backtestMetricsForTest(1950, 1.8, 0.41, 0.6, 6, []float64{0.8, 0.7, 0.6})},
	}
	rows := []runReport{
		runReportFromMetrics(runs[0].Name, runs[0].Metrics),
		runReportFromMetrics(runs[1].Name, runs[1].Metrics),
	}
	diagnostics := buildOverlayDiagnostics(runs)
	diag := diagnostics["legacy_low_turnover_sell_bypass"]
	if diag.DaysBelowLegacyPosition != 1 || diag.TurnoverDeltaVsLegacy >= 0 || diag.TradesDeltaVsLegacy >= 0 {
		t.Fatalf("unexpected overlay diagnostics: %+v", diag)
	}
	attribution := buildDrawdownAttribution(runs)
	if attribution["legacy_low_turnover_sell_bypass"].MissedDeleveragingEvents == 0 {
		t.Fatalf("expected drawdown attribution to count missed deleveraging: %+v", attribution)
	}
	conclusion := buildLowTurnoverRepairConclusion(rows, attribution)
	if !conclusion.KeepDefaultLegacy || conclusion.ShouldEnterGASearch {
		t.Fatalf("unexpected conclusion guardrails: %+v", conclusion)
	}
	if conclusion.MostPromisingVariant != "legacy_low_turnover_sell_bypass" {
		t.Fatalf("most_promising_variant = %s", conclusion.MostPromisingVariant)
	}
}

func TestComboResearchSpecsCanRunWithoutMutatingLegacyDefault(t *testing.T) {
	if got := cyclepivot.DefaultParams().Config.Mode; got != cyclepivot.ModeLegacy {
		t.Fatalf("legacy DefaultParams mode changed: %s", got)
	}
	bars := testBarsFrom(time.Date(2019, 1, 1, 0, 0, 0, 0, time.UTC), 1600)
	specs := comboResearchSpecs(cyclepivot.ATHModeHigh, cyclepivot.DrawdownModeHighToClose)
	runs, err := runComboResearchSpecs(context.Background(), bars, bars[900].OpenTime, specs)
	if err != nil {
		t.Fatalf("combo research specs failed: %v", err)
	}
	if len(runs) != len(specs) {
		t.Fatalf("run count=%d, want %d", len(runs), len(specs))
	}
	seenCombo := false
	for _, run := range runs {
		if isComboResearchRun(run.Name) {
			seenCombo = true
		}
		if run.Metrics.DecisionCount == 0 {
			t.Fatalf("%s did not run decisions", run.Name)
		}
	}
	if !seenCombo {
		t.Fatalf("expected combo research variants")
	}
}

func TestComboRefineSpecsCanRunNewVariantsWithoutMutatingLegacyDefault(t *testing.T) {
	if got := cyclepivot.DefaultParams().Config.Mode; got != cyclepivot.ModeLegacy {
		t.Fatalf("legacy DefaultParams mode changed: %s", got)
	}
	bars := testBarsFrom(time.Date(2019, 1, 1, 0, 0, 0, 0, time.UTC), 1600)
	specs := comboRefineSpecs(cyclepivot.ATHModeHigh, cyclepivot.DrawdownModeHighToClose)
	runs, err := runComboResearchSpecs(context.Background(), bars, bars[900].OpenTime, specs)
	if err != nil {
		t.Fatalf("combo refine specs failed: %v", err)
	}
	wantNames := map[string]bool{
		maLowTurnoverRelaxedTrendRunName:  false,
		maLowTurnoverRebalanceOnlyRunName: false,
		maSellBypassDrawdownCapRunName:    false,
	}
	for _, run := range runs {
		if _, ok := wantNames[run.Name]; ok {
			wantNames[run.Name] = true
		}
		if run.Metrics.DecisionCount == 0 {
			t.Fatalf("%s did not run decisions", run.Name)
		}
	}
	for name, seen := range wantNames {
		if !seen {
			t.Fatalf("missing refine variant %s", name)
		}
	}
}

func TestComboMAExitUsesCyclePivotMATarget(t *testing.T) {
	bars := testBarsFrom(time.Date(2021, 1, 1, 0, 0, 0, 0, time.UTC), 520)
	input := comboStrategyInputForTest(bars, 420, quant.PortfolioSnapshot{USDTBalance: 1000, FloatBTC: 0.05})
	params := cyclepivotma.DefaultParams()
	base := cyclepivotma.Step(input, params)
	stats := &comboRunStats{}
	out := applyComboOrderPolicy(input, base, comboStepOptions{
		Name:           maCoreSellBypassExitRunName,
		BaseStrategy:   maRunName,
		Spawn:          params.SpawnPoint,
		RebalanceBand:  params.Config.RebalanceBand,
		MaxWeightStep:  params.Config.MaxWeightStep,
		SellBypassExit: true,
	}, stats)
	baseTarget, _ := floatFromAny(base.Diagnostics["target_weight"])
	comboBaseTarget, _ := floatFromAny(out.Diagnostics["base_target_weight"])
	comboTarget, _ := floatFromAny(out.Diagnostics["target_weight"])
	if comboBaseTarget != baseTarget || comboTarget != baseTarget {
		t.Fatalf("combo target must come from cyclepivot-ma, base=%f combo_base=%f combo=%f", baseTarget, comboBaseTarget, comboTarget)
	}
	if out.Diagnostics["base_strategy"] != maRunName {
		t.Fatalf("base_strategy=%v, want %s", out.Diagnostics["base_strategy"], maRunName)
	}
}

func TestComboSellBypassOnlyReducesAndNeverAdds(t *testing.T) {
	input := comboPolicyInputForTest(100, quant.PortfolioSnapshot{USDTBalance: 1000})
	addBase := quant.StrategyOutput{
		Orders:           []quant.TradeIntent{{Engine: "MICRO", Action: "BUY", LotType: quant.SpotLotTypeFloating, AmountUSDT: 100, Reason: "base_buy"}},
		RuntimeStateNext: map[string]any{},
		Diagnostics: map[string]any{
			"target_weight":  0.20,
			"current_weight": 0.00,
			"total_equity":   1000.0,
		},
	}
	stats := &comboRunStats{}
	out := applyComboOrderPolicy(input, addBase, comboStepOptions{
		Name:           maCoreSellBypassExitRunName,
		BaseStrategy:   maRunName,
		Spawn:          quant.SpawnPoint{Risk: quant.RiskBounds{MinOrderUSDT: 1}},
		MaxWeightStep:  0.50,
		SellBypassExit: true,
	}, stats)
	if hasOrderAction(out.Orders, "SELL") || stats.SellBypassTriggerCount != 0 {
		t.Fatalf("sell_bypass must not actively add or create sells during buy target: orders=%+v stats=%+v", out.Orders, stats)
	}

	reduceInput := comboPolicyInputForTest(100, quant.PortfolioSnapshot{FloatBTC: 1})
	reduceBase := quant.StrategyOutput{
		RuntimeStateNext: map[string]any{},
		Diagnostics: map[string]any{
			"target_weight":  0.40,
			"current_weight": 1.00,
			"total_equity":   100.0,
		},
	}
	stats = &comboRunStats{}
	out = applyComboOrderPolicy(reduceInput, reduceBase, comboStepOptions{
		Name:           maCoreSellBypassExitRunName,
		BaseStrategy:   maRunName,
		Spawn:          quant.SpawnPoint{Risk: quant.RiskBounds{MinOrderUSDT: 1}},
		MaxWeightStep:  0.50,
		SellBypassExit: true,
	}, stats)
	if !hasOrderAction(out.Orders, "SELL") || stats.SellBypassTriggerCount != 1 {
		t.Fatalf("sell_bypass should create reduction only, orders=%+v stats=%+v", out.Orders, stats)
	}
}

func TestComboLowTurnoverBuyFiltersOnlyBuysNotReductions(t *testing.T) {
	opts := comboStepOptions{
		Name:              maCoreSellBypassLowTurnoverRunName,
		BaseStrategy:      maRunName,
		Spawn:             quant.SpawnPoint{Risk: quant.RiskBounds{MinOrderUSDT: 1}},
		MaxWeightStep:     0.50,
		SellBypassExit:    true,
		LowTurnoverBuy:    true,
		MinRebalanceDelta: 0.05,
	}
	buyInput := comboPolicyInputForTest(100, quant.PortfolioSnapshot{USDTBalance: 1000, FloatBTC: 1})
	buyBase := quant.StrategyOutput{
		Orders:           []quant.TradeIntent{{Engine: "MICRO", Action: "BUY", LotType: quant.SpotLotTypeFloating, AmountUSDT: 20, Reason: "base_buy"}},
		RuntimeStateNext: map[string]any{},
		Diagnostics: map[string]any{
			"target_weight":  0.11,
			"current_weight": 0.10,
			"total_equity":   1100.0,
			"cycle_phase":    "test_phase",
		},
	}
	stats := &comboRunStats{}
	out := applyComboOrderPolicy(buyInput, buyBase, opts, stats)
	if len(out.Orders) != 0 || stats.BuyFilteredCount != 1 || stats.OrdinaryRebalanceFilteredCount != 1 {
		t.Fatalf("low_turnover_buy should filter small buys, orders=%+v stats=%+v", out.Orders, stats)
	}

	reduceInput := comboPolicyInputForTest(100, quant.PortfolioSnapshot{FloatBTC: 1})
	reduceBase := quant.StrategyOutput{
		RuntimeStateNext: map[string]any{},
		Diagnostics: map[string]any{
			"target_weight":  0.40,
			"current_weight": 1.00,
			"total_equity":   100.0,
			"cycle_phase":    "test_phase",
		},
	}
	stats = &comboRunStats{}
	out = applyComboOrderPolicy(reduceInput, reduceBase, opts, stats)
	if !hasOrderAction(out.Orders, "SELL") || stats.BuyFilteredCount != 0 {
		t.Fatalf("low_turnover_buy must not filter reductions, orders=%+v stats=%+v", out.Orders, stats)
	}
}

func TestComboRelaxedTrendOnlyRelaxesBuyFilterInStrongTrend(t *testing.T) {
	opts := comboStepOptions{
		Name:                         maLowTurnoverRelaxedTrendRunName,
		BaseStrategy:                 maRunName,
		Spawn:                        quant.SpawnPoint{Risk: quant.RiskBounds{MinOrderUSDT: 1}},
		MaxWeightStep:                0.50,
		SellBypassExit:               true,
		LowTurnoverBuy:               true,
		BuyFilterMode:                comboBuyFilterRelaxedTrend,
		NormalMinRebalanceDelta:      0.07,
		NormalStateCooldownBars:      7,
		NormalSameTradeCooldownBars:  14,
		StrongTrendMinRebalanceDelta: 0.03,
		StrongTrendStateCooldownBars: 3,
		StrongTrendSameTradeCooldown: 5,
	}
	base := quant.StrategyOutput{
		Orders:           []quant.TradeIntent{{Engine: "MICRO", Action: "BUY", LotType: quant.SpotLotTypeFloating, AmountUSDT: 40, Reason: "base_buy"}},
		RuntimeStateNext: map[string]any{},
		Diagnostics: map[string]any{
			"target_weight":  0.04,
			"current_weight": 0.00,
			"cycle_phase":    "trend_test",
		},
	}
	flatCloses := make([]float64, 220)
	risingCloses := make([]float64, 220)
	price := 100.0
	for i := range flatCloses {
		flatCloses[i] = 100
		price *= 1.002
		risingCloses[i] = price
	}
	stats := &comboRunStats{}
	flat := applyComboOrderPolicy(comboPolicyInputWithClosesForTest(flatCloses, quant.PortfolioSnapshot{USDTBalance: 1000}), base, opts, stats)
	if len(flat.Orders) != 0 || stats.BuyFilteredCount != 1 {
		t.Fatalf("non-strong trend should keep normal buy filter, orders=%+v stats=%+v", flat.Orders, stats)
	}
	if relaxed, _ := flat.Diagnostics["strong_trend_buy_relaxed"].(bool); relaxed {
		t.Fatalf("flat market must not mark strong trend relaxation")
	}

	stats = &comboRunStats{}
	strong := applyComboOrderPolicy(comboPolicyInputWithClosesForTest(risingCloses, quant.PortfolioSnapshot{USDTBalance: 1000}), base, opts, stats)
	if len(strong.Orders) == 0 || stats.BuyFilteredCount != 0 {
		t.Fatalf("strong trend should relax the buy filter, orders=%+v stats=%+v", strong.Orders, stats)
	}
	if relaxed, _ := strong.Diagnostics["strong_trend_buy_relaxed"].(bool); !relaxed {
		t.Fatalf("strong trend relaxation diagnostic not set")
	}
}

func TestComboRebalanceOnlyFilterDistinguishesDirectionalBuyAndOrdinaryRebalance(t *testing.T) {
	opts := comboStepOptions{
		Name:                    maLowTurnoverRebalanceOnlyRunName,
		BaseStrategy:            maRunName,
		Spawn:                   quant.SpawnPoint{Risk: quant.RiskBounds{MinOrderUSDT: 1}},
		MaxWeightStep:           0.50,
		SellBypassExit:          true,
		LowTurnoverBuy:          true,
		BuyFilterMode:           comboBuyFilterRebalanceOnly,
		DirectionalMinDelta:     0.03,
		OrdinaryMinDelta:        0.08,
		DirectionalCooldownBars: 5,
		OrdinaryCooldownBars:    14,
	}
	input := comboPolicyInputForTest(100, quant.PortfolioSnapshot{USDTBalance: 1000, FloatBTC: 2})
	directionalBase := quant.StrategyOutput{
		Orders:           []quant.TradeIntent{{Engine: "MICRO", Action: "BUY", LotType: quant.SpotLotTypeFloating, AmountUSDT: 80, Reason: "base_buy"}},
		RuntimeStateNext: map[string]any{},
		Diagnostics: map[string]any{
			"target_weight":  0.28,
			"current_weight": 0.20,
			"cycle_phase":    "bucket_cross",
		},
	}
	stats := &comboRunStats{}
	directional := applyComboOrderPolicy(input, directionalBase, opts, stats)
	if len(directional.Orders) == 0 || stats.DirectionalBuyAllowedCount != 1 || stats.OrdinaryRebalanceFilteredCount != 0 {
		t.Fatalf("directional bucket-crossing buy should be allowed, orders=%+v stats=%+v", directional.Orders, stats)
	}

	ordinaryBase := directionalBase
	ordinaryBase.Diagnostics = map[string]any{
		"target_weight":  0.54,
		"current_weight": 0.50,
		"cycle_phase":    "small_rebalance",
	}
	stats = &comboRunStats{}
	ordinary := applyComboOrderPolicy(input, ordinaryBase, opts, stats)
	if len(ordinary.Orders) != 0 || stats.BuyFilteredCount != 1 || stats.OrdinaryRebalanceFilteredCount != 1 {
		t.Fatalf("ordinary small rebalance should be filtered, orders=%+v stats=%+v", ordinary.Orders, stats)
	}
}

func TestComboDrawdownCapLightOnlyCapsUpperBound(t *testing.T) {
	opts := comboStepOptions{
		Name:              maSellBypassDrawdownCapRunName,
		BaseStrategy:      maRunName,
		Spawn:             quant.SpawnPoint{Risk: quant.RiskBounds{MinOrderUSDT: 1}},
		MaxWeightStep:     0.50,
		SellBypassExit:    true,
		DrawdownCapLight:  true,
		DrawdownCoreFloor: 0.25,
	}
	closes := []float64{80, 100, 90, 70, 60}
	input := comboPolicyInputWithClosesForTest(closes, quant.PortfolioSnapshot{USDTBalance: 15, FloatBTC: 1})
	base := quant.StrategyOutput{
		RuntimeStateNext: map[string]any{},
		Diagnostics: map[string]any{
			"target_weight":  0.90,
			"current_weight": 0.80,
		},
	}
	stats := &comboRunStats{}
	out := applyComboOrderPolicy(input, base, opts, stats)
	target, _ := floatFromAny(out.Diagnostics["target_weight"])
	if target != 0.65 || !hasOrderAction(out.Orders, "SELL") || stats.DrawdownCapTriggerCount != 1 {
		t.Fatalf("drawdown cap should lower upper target to 0.65 and allow reduction, target=%f orders=%+v stats=%+v", target, out.Orders, stats)
	}
	target, triggered, _, _ := comboApplyDrawdownCapLight(input, 0.20, opts)
	if target != 0.20 || triggered {
		t.Fatalf("drawdown cap must not force a base target below the core floor upward, target=%f triggered=%t", target, triggered)
	}
}

func TestComboResearchRunnerPreservesTPlusOneExecution(t *testing.T) {
	bars := testBarsFrom(time.Date(2024, 1, 1, 0, 0, 0, 0, time.UTC), 12)
	evalStartMS := bars[3].OpenTime
	spawn := quant.SpawnPoint{
		Policy: quant.CapitalPolicy{InitialCapitalUSDT: 1000},
		Risk:   quant.RiskBounds{MinOrderUSDT: 1},
	}
	step := func(input quant.StrategyInput) quant.StrategyOutput {
		if input.NowMS != evalStartMS {
			return quant.StrategyOutput{RuntimeStateNext: input.RuntimeState}
		}
		return quant.StrategyOutput{
			Orders:           []quant.TradeIntent{{Engine: "MICRO", Action: "BUY", LotType: quant.SpotLotTypeFloating, AmountUSDT: 100, Reason: "test_signal"}},
			RuntimeStateNext: input.RuntimeState,
			Diagnostics:      map[string]any{"target_position": 0.10},
		}
	}
	metrics, err := backtest.RunSpotStrategyBacktestWithExecutionLag(context.Background(), bars, evalStartMS, spawn, step, defaultLotStep, defaultLotMin, comboResearchExecutionLagBars)
	if err != nil {
		t.Fatalf("run t+1 backtest: %v", err)
	}
	if len(metrics.RebalanceEvents) != 1 || metrics.RebalanceEvents[0].TimestampMS != bars[4].OpenTime {
		t.Fatalf("expected next-bar execution at %d, got %+v", bars[4].OpenTime, metrics.RebalanceEvents)
	}
}

func TestComboRefineArtifactsGenerate(t *testing.T) {
	rep := comboRefineReport{
		DataQuality: explorationDataQuality{DataSource: dataSourceKLineTable, Symbol: "BTCUSDT", Interval: "1d", DataQuality: "ohlc", RowCount: 2},
		Rows: []comboRefineRow{{
			Name:                           maLowTurnoverRelaxedTrendRunName,
			ROI:                            320,
			CAGR:                           0.60,
			MaxDD:                          0.40,
			MAR:                            1.50,
			Turnover:                       4000,
			Trades:                         120,
			ROI20240420:                    0.13,
			MAR2024:                        0.25,
			Bear2022MaxDD:                  0.20,
			BuyFilteredCount:               10,
			OrdinaryRebalanceFilteredCount: 8,
			DirectionalBuyAllowedCount:     2,
			SellBypassTriggerCount:         20,
		}},
		GateResults: []comboRefineGateResult{{
			Name:              maLowTurnoverRelaxedTrendRunName,
			PassedRequired:    []string{"ROI >= 311"},
			RequiredPassCount: 1,
			Verdict:           "research",
		}},
	}
	artifacts, err := writeComboRefineArtifacts(t.TempDir(), rep)
	if err != nil {
		t.Fatalf("write combo refine artifacts: %v", err)
	}
	for _, key := range []string{"report_json", "summary_csv"} {
		if _, err := os.Stat(artifacts[key]); err != nil {
			t.Fatalf("%s missing: %v", key, err)
		}
	}
	if !strings.Contains(filepath.ToSlash(artifacts["report_json"]), "strategy_combo_ma_sell_bypass_refine_report.json") {
		t.Fatalf("unexpected refine report path: %s", artifacts["report_json"])
	}
}

func TestBroadResearchSpecsCoverSweepRequirements(t *testing.T) {
	if got := cyclepivot.DefaultParams().Config.Mode; got != cyclepivot.ModeLegacy {
		t.Fatalf("legacy DefaultParams mode changed: %s", got)
	}
	specs := broadResearchSpecs(cyclepivot.ATHModeHigh, cyclepivot.DrawdownModeHighToClose)
	if len(specs) < broadDefaultMinRun || len(specs) > broadDefaultMaxRun {
		t.Fatalf("broad run count=%d, want within [%d,%d]", len(specs), broadDefaultMinRun, broadDefaultMaxRun)
	}
	familyCounts := map[string]int{}
	for _, spec := range specs {
		if !spec.ResearchOnly {
			t.Fatalf("%s must be marked research_only", spec.PresetName)
		}
		if spec.Family == "" || spec.PresetName == "" || spec.BaseStrategy == "" {
			t.Fatalf("spec missing required metadata: %+v", spec)
		}
		familyCounts[spec.Family]++
	}
	for _, family := range []string{broadFamilyMA, broadFamilyAlpha, broadFamilyHybrid, broadFamilyExit, broadFamilyPositionSizing} {
		if familyCounts[family] < 2 {
			t.Fatalf("family %s count=%d, want at least 2", family, familyCounts[family])
		}
	}
}

func TestBroadTop20FamilySummaryAndArtifactsGenerate(t *testing.T) {
	rows := []broadRunRow{
		{Family: broadFamilyMA, PresetName: "ma_a", ResearchOnly: true, ROI: 320, MAR: 1.3, MaxDD: 0.45, Turnover: 4000, ROI20240420: 0.13, MAR2024: 0.25, Bear2022MaxDD: 0.20, ResearchScore: 90, PassedBasicGate: true, PassedStrongGate: true, Verdict: "watchlist"},
		{Family: broadFamilyAlpha, PresetName: "alpha_a", ResearchOnly: true, ROI: 310, MAR: 1.21, MaxDD: 0.51, Turnover: 7000, ROI20240420: 0.11, MAR2024: 0.20, Bear2022MaxDD: 0.22, ResearchScore: 80, PassedBasicGate: true, Verdict: "research"},
		{Family: broadFamilyExit, PresetName: "exit_a", ResearchOnly: true, ROI: 100, MAR: 0.8, MaxDD: 0.40, Turnover: 2000, ResearchScore: 40, Verdict: "reject"},
	}
	rankBroadRows(rows)
	top := selectBroadTopN(rows, 2)
	if len(top) != 2 || top[0].PresetName != "ma_a" {
		t.Fatalf("unexpected top selection: %+v", top)
	}
	families := buildBroadFamilySummary(rows)
	if len(families) == 0 || families[0].BestRun != "ma_a" {
		t.Fatalf("unexpected family summary: %+v", families)
	}
	rep := broadExplorationReport{
		DataQuality:   explorationDataQuality{DataSource: dataSourceKLineTable, Symbol: "BTCUSDT", Interval: "1d", DataQuality: "ohlc", RowCount: 2},
		RunCount:      len(rows),
		Rows:          rows,
		Top20:         top,
		FamilySummary: families,
		MultiStart: broadMultiStartReport{
			Rows:      []broadMultiStartRow{{StartDate: "2024-04-20", Family: broadFamilyMA, PresetName: "ma_a", ROI: 0.13, MAR: 0.25}},
			Summaries: []broadMultiStartSummary{{Family: broadFamilyMA, PresetName: "ma_a", MeanROI: 0.13, MeanMAR: 0.25, EvaluationCount: 1}},
		},
		BroadExplorationConclusion: buildBroadExplorationConclusion(rows, families),
	}
	artifacts, err := writeBroadExplorationArtifacts(t.TempDir(), rep)
	if err != nil {
		t.Fatalf("write broad artifacts: %v", err)
	}
	for _, key := range []string{"report_json", "summary_csv", "top20_csv", "multistart_csv", "family_summary_csv"} {
		if _, err := os.Stat(artifacts[key]); err != nil {
			t.Fatalf("%s missing: %v", key, err)
		}
	}
	if !strings.Contains(filepath.ToSlash(artifacts["report_json"]), "cyclepivot_broad_exploration_report.json") {
		t.Fatalf("unexpected broad report path: %s", artifacts["report_json"])
	}
}

func TestBroadMultiStartGeneratesForTopSpecs(t *testing.T) {
	bars := testBarsFrom(time.Date(2014, 6, 12, 0, 0, 0, 0, time.UTC), 3700)
	specs := broadResearchSpecs(cyclepivot.ATHModeHigh, cyclepivot.DrawdownModeHighToClose)
	report, err := evaluateBroadMultiStart(context.Background(), bars, specs[:2])
	if err != nil {
		t.Fatalf("evaluate broad multi-start: %v", err)
	}
	if len(report.Rows) == 0 || len(report.Summaries) == 0 {
		t.Fatalf("expected broad multi-start rows and summaries: %+v", report)
	}
}

func TestComboResearchArtifactsGenerate(t *testing.T) {
	rep := comboResearchReport{
		DataQuality: explorationDataQuality{DataSource: dataSourceKLineTable, Symbol: "BTCUSDT", Interval: "1d", DataQuality: "ohlc", RowCount: 2},
		FullRows: []comboMetricsRow{{
			Name:          maCoreSellBypassExitRunName,
			ROI:           320,
			CAGR:          0.60,
			MaxDD:         0.40,
			MAR:           1.50,
			Turnover:      4000,
			Trades:        120,
			ROI20240420:   0.13,
			MAR2024:       0.25,
			Bear2022MaxDD: 0.20,
		}},
		MultiStart: comboMultiStartReport{
			Rows:      []comboMultiStartRow{{StartDate: "2024-04-20", Name: maCoreSellBypassExitRunName, ROI: 0.13, MAR: 0.25}},
			Summaries: []comboMultiStartSummary{{Name: maCoreSellBypassExitRunName, PositiveROICount: 8, EvaluationCount: 8}},
		},
		OverlayDiagnostics: map[string]comboOverlayDiagnostics{maCoreSellBypassExitRunName: {BaseStrategy: maRunName}},
		GateResults:        []comboGateResult{{Name: maCoreSellBypassExitRunName, PassedGates: []string{"ROI >= 311"}, TotalPassCount: 1, Verdict: "research"}},
	}
	artifacts, err := writeComboResearchArtifacts(t.TempDir(), rep)
	if err != nil {
		t.Fatalf("write combo artifacts: %v", err)
	}
	for _, key := range []string{"report_json", "summary_csv", "multistart_csv"} {
		if _, err := os.Stat(artifacts[key]); err != nil {
			t.Fatalf("%s missing: %v", key, err)
		}
	}
	if !strings.Contains(filepath.ToSlash(artifacts["report_json"]), "strategy_combo_ma_sell_bypass_report.json") {
		t.Fatalf("unexpected combo report path: %s", artifacts["report_json"])
	}
}

func testBarsFrom(start time.Time, count int) []quant.Bar {
	bars := make([]quant.Bar, 0, count)
	price := 100.0
	for i := 0; i < count; i++ {
		price *= 1 + 0.001 + 0.01*float64((i%11)-5)/100
		if price <= 1 {
			price = 1
		}
		bars = append(bars, quant.Bar{
			OpenTime: start.AddDate(0, 0, i).UnixMilli(),
			Open:     price * 0.99,
			High:     price * 1.03,
			Low:      price * 0.97,
			Close:    price,
		})
	}
	return bars
}

func backtestMetricsForTest(finalEquity, roi, maxDD, turnover float64, trades int, position []float64) backtest.Metrics {
	timestamps := []int64{
		time.Date(2024, 1, 1, 0, 0, 0, 0, time.UTC).UnixMilli(),
		time.Date(2024, 1, 2, 0, 0, 0, 0, time.UTC).UnixMilli(),
		time.Date(2024, 1, 3, 0, 0, 0, 0, time.UTC).UnixMilli(),
	}
	return backtest.Metrics{
		FinalEquity:      finalEquity,
		ROI:              roi,
		CAGR:             roi,
		MaxDrawdown:      maxDD,
		MAR:              roi / maxDD,
		Turnover:         turnover,
		Trades:           trades,
		PositionCurve:    position,
		EquityCurve:      []float64{1000, 1200, 900},
		EquityTimestamps: timestamps,
		AdaptiveCycleStateSeries: []backtest.AdaptiveCycleStatePoint{
			{
				TimestampMS:                 timestamps[1],
				LowTurnoverReductionBlocked: true,
				CooldownBlockedReduction:    true,
				SellBypassTriggered:         true,
			},
		},
		AdaptiveDiagnostics: &backtest.AdaptiveDiagnostics{
			PnLByState: map[string]float64{cyclepivot.TopStateCandidateTop: finalEquity - 1000},
		},
	}
}

func comboStrategyInputForTest(bars []quant.Bar, idx int, portfolio quant.PortfolioSnapshot) quant.StrategyInput {
	closes := make([]float64, 0, idx+1)
	priceBars := make([]quant.PriceBar, 0, idx+1)
	timestamps := make([]int64, 0, idx+1)
	for _, bar := range bars[:idx+1] {
		closes = append(closes, bar.Close)
		timestamps = append(timestamps, bar.OpenTime)
		priceBars = append(priceBars, quant.PriceBar{
			OpenTime: bar.OpenTime,
			Open:     bar.Open,
			High:     bar.High,
			Low:      bar.Low,
			Close:    bar.Close,
		})
	}
	return quant.StrategyInput{
		Symbol:       "BTCUSDT",
		Closes:       closes,
		Timestamps:   timestamps,
		PriceBars:    priceBars,
		Portfolio:    portfolio,
		RuntimeState: map[string]any{},
		NowMS:        bars[idx].OpenTime,
	}
}

func comboPolicyInputForTest(price float64, portfolio quant.PortfolioSnapshot) quant.StrategyInput {
	now := time.Date(2024, 1, 1, 0, 0, 0, 0, time.UTC).UnixMilli()
	return quant.StrategyInput{
		Symbol:       "BTCUSDT",
		Closes:       []float64{price},
		Timestamps:   []int64{now},
		PriceBars:    []quant.PriceBar{{OpenTime: now, Open: price, High: price, Low: price, Close: price}},
		Portfolio:    portfolio,
		RuntimeState: map[string]any{},
		NowMS:        now,
	}
}

func comboPolicyInputWithClosesForTest(closes []float64, portfolio quant.PortfolioSnapshot) quant.StrategyInput {
	now := time.Date(2024, 1, 1, 0, 0, 0, 0, time.UTC)
	priceBars := make([]quant.PriceBar, 0, len(closes))
	timestamps := make([]int64, 0, len(closes))
	for i, close := range closes {
		openTime := now.AddDate(0, 0, i-len(closes)+1).UnixMilli()
		timestamps = append(timestamps, openTime)
		priceBars = append(priceBars, quant.PriceBar{OpenTime: openTime, Open: close, High: close, Low: close, Close: close})
	}
	return quant.StrategyInput{
		Symbol:       "BTCUSDT",
		Closes:       append([]float64(nil), closes...),
		Timestamps:   timestamps,
		PriceBars:    priceBars,
		Portfolio:    portfolio,
		RuntimeState: map[string]any{},
		NowMS:        timestamps[len(timestamps)-1],
	}
}
