package main

import (
	"bytes"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"math"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"time"
)

const defaultRecommendedCommand = "go run ./tools/hkipo/evaluate_roi_guard --email \"$HKIPO_GUARD_EMAIL\" --password \"$HKIPO_GUARD_PASSWORD\""

type backtestRequest struct {
	StartingCashHKD   float64        `json:"starting_cash_hkd"`
	FinancingLeverage float64        `json:"financing_leverage"`
	ParamPack         map[string]any `json:"param_pack"`
}

type backtestMetrics struct {
	ROI                          float64        `json:"roi"`
	NetProfitHKD                 float64        `json:"net_profit_hkd"`
	FinalCashHKD                 float64        `json:"final_cash_hkd"`
	SubscribeCount               int            `json:"subscribe_count"`
	WinCount                     int            `json:"win_count"`
	LossCount                    int            `json:"loss_count"`
	MaxDrawdown                  float64        `json:"max_drawdown"`
	MissingActualAllocationCount int            `json:"missing_actual_allocation_count"`
	Trades                       []tradeOutcome `json:"trades"`
}

type tradeOutcome struct {
	DecisionMS                 int64   `json:"decision_ms"`
	StockCode                  string  `json:"stock_code"`
	Action                     string  `json:"action"`
	PublicSubscriptionMultiple float64 `json:"public_subscription_multiple,omitempty"`
	ApplicationLots            int     `json:"application_lots,omitempty"`
	ActualAllocationRate       float64 `json:"actual_allocation_rate,omitempty"`
	ActualExitReturnPct        float64 `json:"actual_exit_return_pct,omitempty"`
	RealizedPnLHKD             float64 `json:"realized_pnl_hkd"`
}

type evaluationRow struct {
	Label                string           `json:"label"`
	MinExpectedNetPct    float64          `json:"min_expected_net_pct"`
	MaxLossProbability   float64          `json:"max_loss_probability"`
	MaxApplicationHKD    float64          `json:"max_application_hkd"`
	ROI                  float64          `json:"roi"`
	NetProfitHKD         float64          `json:"net_profit_hkd"`
	FinalCashHKD         float64          `json:"final_cash_hkd"`
	SubscribeCount       int              `json:"subscribe_count"`
	WinCount             int              `json:"win_count"`
	LossCount            int              `json:"loss_count"`
	MaxDrawdown          float64          `json:"max_drawdown"`
	MissingActualCount   int              `json:"missing_actual_allocation_count"`
	DropTop1ROI          float64          `json:"drop_top1_roi"`
	DropTop2ROI          float64          `json:"drop_top2_roi"`
	DropTop3ROI          float64          `json:"drop_top3_roi"`
	MinPeriodROI         float64          `json:"min_period_roi"`
	WeakestPeriod        string           `json:"weakest_period"`
	WeakestPeriodPnLHKD  float64          `json:"weakest_period_net_profit_hkd"`
	PeriodSlices         []periodSlice    `json:"period_slices,omitempty"`
	MultipleBuckets      []multipleBucket `json:"public_subscription_multiple_buckets,omitempty"`
	ConcentrationPass    bool             `json:"concentration_pass"`
	RecentSliceGuardPass bool             `json:"recent_slice_guard_pass"`
	GuardPass            bool             `json:"guard_pass"`
}

type periodSlice struct {
	Period       string  `json:"period"`
	TradeCount   int     `json:"trade_count"`
	ROI          float64 `json:"roi"`
	NetProfitHKD float64 `json:"net_profit_hkd"`
	Wins         int     `json:"wins"`
	Losses       int     `json:"losses"`
}

type multipleBucket struct {
	Bucket       string  `json:"bucket"`
	TradeCount   int     `json:"trade_count"`
	ROI          float64 `json:"roi"`
	NetProfitHKD float64 `json:"net_profit_hkd"`
	Wins         int     `json:"wins"`
	Losses       int     `json:"losses"`
}

type guardSummary struct {
	GuardVersion              string          `json:"guard_version"`
	GeneratedAt               string          `json:"generated_at"`
	BaseURL                   string          `json:"base_url"`
	ParamPackPath             string          `json:"param_pack_path"`
	StartingCashHKD           float64         `json:"starting_cash_hkd"`
	FinancingLeverage         float64         `json:"financing_leverage"`
	MinExpectedNetPctGrid     []float64       `json:"min_expected_net_pct_grid"`
	MaxLossProbabilityGrid    []float64       `json:"max_loss_probability_grid"`
	MaxApplicationHKDGrid     []float64       `json:"max_application_hkd_grid"`
	GuardRules                guardRules      `json:"guard_rules"`
	EvaluatedCount            int             `json:"evaluated_count"`
	EligibleCount             int             `json:"eligible_count"`
	Selected                  evaluationRow   `json:"selected"`
	TopRaw                    []evaluationRow `json:"top_raw"`
	TopGuarded                []evaluationRow `json:"top_guarded"`
	RecommendedCICommand      string          `json:"recommended_ci_command"`
	RecommendedNextAction     string          `json:"recommended_next_action"`
	RecentSliceGuardEnabled   bool            `json:"recent_slice_guard_enabled"`
	ConcentrationGuardEnabled bool            `json:"concentration_guard_enabled"`
}

type guardRules struct {
	MinDropTop1ROI     float64 `json:"min_drop_top1_roi"`
	MinDropTop2ROI     float64 `json:"min_drop_top2_roi"`
	MinSubscribeCount  int     `json:"min_subscribe_count"`
	MaxDrawdown        float64 `json:"max_drawdown"`
	MinRecentPeriodROI float64 `json:"min_recent_period_roi"`
	RequireTop2Pass    bool    `json:"require_top2_pass"`
	RequireRecentPass  bool    `json:"require_recent_pass"`
	Period             string  `json:"period"`
}

func main() {
	baseURL := flag.String("base-url", envDefault("HKIPO_GUARD_BASE_URL", "http://localhost:8080"), "SaaS base URL")
	email := flag.String("email", os.Getenv("HKIPO_GUARD_EMAIL"), "login email; can use HKIPO_GUARD_EMAIL")
	password := flag.String("password", os.Getenv("HKIPO_GUARD_PASSWORD"), "login password; can use HKIPO_GUARD_PASSWORD")
	token := flag.String("token", os.Getenv("HKIPO_GUARD_TOKEN"), "bearer token; can use HKIPO_GUARD_TOKEN")
	paramPackPath := flag.String("param-pack", "data/hkipo/return_model_champion_param_pack.json", "seed param pack path")
	jsonPath := flag.String("json", "data/hkipo/roi_alpha_guard_evaluation_summary.json", "json summary output path")
	mdPath := flag.String("md", "data/hkipo/roi_alpha_guard_evaluation_report.md", "markdown report output path")
	startingCash := flag.Float64("starting-cash-hkd", 1_000_000, "starting cash in HKD")
	leverage := flag.Float64("financing-leverage", 10, "financing leverage")
	minGrid := flag.String("min-expected-net-pcts", "0.0004,0.0005,0.0006,0.00075,0.001,0.00125,0.0015,0.00175,0.002,0.0025,0.003,0.004", "comma-separated min_expected_net_pct values")
	lossGrid := flag.String("max-loss-probabilities", "0.18,0.20,0.22,0.24,0.25,0.26,0.28,0.30", "comma-separated max_loss_probability values")
	maxAppGrid := flag.String("max-application-hkd", "0", "comma-separated max_application_hkd values; 0 means no cap")
	minDropTop1 := flag.Float64("min-drop-top1-roi", 0.40, "minimum ROI after removing the largest winning trade")
	minDropTop2 := flag.Float64("min-drop-top2-roi", 0.40, "minimum ROI after removing the top two winning trades")
	minSubs := flag.Int("min-subscribe-count", 20, "minimum subscribe count")
	maxDD := flag.Float64("max-drawdown", 0.12, "maximum drawdown")
	minRecent := flag.Float64("min-recent-period-roi", 0, "minimum period ROI across populated slices")
	requireTop2 := flag.Bool("require-top2-pass", true, "require drop-top-2 ROI guard")
	requireRecent := flag.Bool("require-recent-pass", true, "require recent/period slice guard")
	flag.Parse()

	if err := run(*baseURL, *email, *password, *token, *paramPackPath, *jsonPath, *mdPath, *startingCash, *leverage, *minGrid, *lossGrid, *maxAppGrid, guardRules{
		MinDropTop1ROI:     *minDropTop1,
		MinDropTop2ROI:     *minDropTop2,
		MinSubscribeCount:  *minSubs,
		MaxDrawdown:        *maxDD,
		MinRecentPeriodROI: *minRecent,
		RequireTop2Pass:    *requireTop2,
		RequireRecentPass:  *requireRecent,
		Period:             "quarter",
	}); err != nil {
		fmt.Fprintf(os.Stderr, "evaluate roi guard: %v\n", err)
		os.Exit(1)
	}
}

func run(baseURL, email, password, token, paramPackPath, jsonPath, mdPath string, startingCash, leverage float64, minGridRaw, lossGridRaw, maxAppGridRaw string, rules guardRules) error {
	minGrid, err := parseFloatCSV(minGridRaw)
	if err != nil {
		return fmt.Errorf("parse min expected net pct grid: %w", err)
	}
	lossGrid, err := parseFloatCSV(lossGridRaw)
	if err != nil {
		return fmt.Errorf("parse max loss probability grid: %w", err)
	}
	maxAppGrid, err := parseFloatCSV(maxAppGridRaw)
	if err != nil {
		return fmt.Errorf("parse max application grid: %w", err)
	}
	paramPack, err := readParamPack(paramPackPath)
	if err != nil {
		return err
	}
	client := &http.Client{Timeout: 60 * time.Second}
	if strings.TrimSpace(token) == "" {
		token, err = login(client, baseURL, email, password)
		if err != nil {
			return err
		}
	}

	rows := []evaluationRow{}
	for _, maxApp := range maxAppGrid {
		for _, maxLoss := range lossGrid {
			for _, minPct := range minGrid {
				trialPack, err := cloneMap(paramPack)
				if err != nil {
					return err
				}
				config, ok := trialPack["config"].(map[string]any)
				if !ok {
					return fmt.Errorf("param pack missing config object")
				}
				config["min_expected_net_pct"] = minPct
				config["max_loss_probability"] = maxLoss
				config["max_application_hkd"] = maxApp
				config["default_days_locked"] = float64(1)
				metrics, err := runBacktest(client, baseURL, token, startingCash, leverage, trialPack)
				if err != nil {
					return fmt.Errorf("backtest min=%g loss=%g max_app=%g: %w", minPct, maxLoss, maxApp, err)
				}
				row := evaluateMetrics(metrics, startingCash, minPct, maxLoss, maxApp, rules)
				row.Label = fmt.Sprintf("min_%g_loss_%g_maxapp_%g", minPct, maxLoss, maxApp)
				rows = append(rows, row)
			}
		}
	}
	if len(rows) == 0 {
		return fmt.Errorf("no rows evaluated")
	}
	sort.Slice(rows, func(i, j int) bool { return rows[i].ROI > rows[j].ROI })
	eligible := make([]evaluationRow, 0)
	for _, row := range rows {
		if row.GuardPass {
			eligible = append(eligible, row)
		}
	}
	if len(eligible) == 0 {
		return fmt.Errorf("no threshold candidate passed guard")
	}
	sort.Slice(eligible, func(i, j int) bool { return eligible[i].ROI > eligible[j].ROI })
	summary := guardSummary{
		GuardVersion:              "HKIPO_ROI_ALPHA_GUARD_EVALUATOR_V1",
		GeneratedAt:               time.Now().UTC().Format(time.RFC3339),
		BaseURL:                   strings.TrimRight(baseURL, "/"),
		ParamPackPath:             paramPackPath,
		StartingCashHKD:           startingCash,
		FinancingLeverage:         leverage,
		MinExpectedNetPctGrid:     minGrid,
		MaxLossProbabilityGrid:    lossGrid,
		MaxApplicationHKDGrid:     maxAppGrid,
		GuardRules:                rules,
		EvaluatedCount:            len(rows),
		EligibleCount:             len(eligible),
		Selected:                  eligible[0],
		TopRaw:                    limitRows(rows, 12),
		TopGuarded:                limitRows(eligible, 12),
		RecommendedCICommand:      defaultRecommendedCommand,
		RecommendedNextAction:     "promote_selected_threshold_if_it_improves_current_champion",
		RecentSliceGuardEnabled:   rules.RequireRecentPass,
		ConcentrationGuardEnabled: true,
	}
	if err := writeJSON(jsonPath, summary); err != nil {
		return err
	}
	if err := writeFile(mdPath, []byte(renderMarkdown(summary))); err != nil {
		return err
	}
	fmt.Printf("evaluated=%d eligible=%d selected_min_expected_net_pct=%g selected_max_loss_probability=%g roi=%.4f drop_top2_roi=%.4f min_period_roi=%.4f\n",
		summary.EvaluatedCount, summary.EligibleCount, summary.Selected.MinExpectedNetPct, summary.Selected.MaxLossProbability, summary.Selected.ROI, summary.Selected.DropTop2ROI, summary.Selected.MinPeriodROI)
	fmt.Printf("wrote %s\n", jsonPath)
	fmt.Printf("wrote %s\n", mdPath)
	return nil
}

func login(client *http.Client, baseURL, email, password string) (string, error) {
	if strings.TrimSpace(email) == "" || strings.TrimSpace(password) == "" {
		return "", fmt.Errorf("token or email/password required")
	}
	payload := map[string]string{"email": email, "password": password}
	raw, _ := json.Marshal(payload)
	req, err := http.NewRequest(http.MethodPost, strings.TrimRight(baseURL, "/")+"/api/v1/auth/login", bytes.NewReader(raw))
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := client.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	if resp.StatusCode >= 300 {
		return "", fmt.Errorf("login status %d: %s", resp.StatusCode, strings.TrimSpace(string(body)))
	}
	var out struct {
		Token string `json:"token"`
	}
	if err := json.Unmarshal(body, &out); err != nil {
		return "", fmt.Errorf("decode login response: %w", err)
	}
	if out.Token == "" {
		return "", fmt.Errorf("login response missing token")
	}
	return out.Token, nil
}

func runBacktest(client *http.Client, baseURL, token string, startingCash, leverage float64, paramPack map[string]any) (backtestMetrics, error) {
	reqBody := backtestRequest{StartingCashHKD: startingCash, FinancingLeverage: leverage, ParamPack: paramPack}
	raw, err := json.Marshal(reqBody)
	if err != nil {
		return backtestMetrics{}, err
	}
	req, err := http.NewRequest(http.MethodPost, strings.TrimRight(baseURL, "/")+"/api/v1/research/hkipo/backtests", bytes.NewReader(raw))
	if err != nil {
		return backtestMetrics{}, err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer "+token)
	resp, err := client.Do(req)
	if err != nil {
		return backtestMetrics{}, err
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	if resp.StatusCode >= 300 {
		return backtestMetrics{}, fmt.Errorf("status %d: %s", resp.StatusCode, strings.TrimSpace(string(body)))
	}
	var metrics backtestMetrics
	if err := json.Unmarshal(body, &metrics); err != nil {
		return backtestMetrics{}, fmt.Errorf("decode backtest response: %w", err)
	}
	return metrics, nil
}

func evaluateMetrics(metrics backtestMetrics, startingCash, minPct, maxLoss, maxApp float64, rules guardRules) evaluationRow {
	trades := subscribedTrades(metrics.Trades)
	pnls := make([]float64, 0, len(trades))
	for _, trade := range trades {
		pnls = append(pnls, trade.RealizedPnLHKD)
	}
	sort.Slice(pnls, func(i, j int) bool { return pnls[i] > pnls[j] })
	dropTop := func(n int) float64 {
		removed := 0.0
		for i := 0; i < n && i < len(pnls); i++ {
			removed += pnls[i]
		}
		return roi(startingCash, metrics.NetProfitHKD-removed)
	}
	slices := buildPeriodSlices(trades, startingCash)
	minPeriodROI := 0.0
	weakestPeriod := ""
	weakestPnL := 0.0
	if len(slices) > 0 {
		minPeriodROI = slices[0].ROI
		weakestPeriod = slices[0].Period
		weakestPnL = slices[0].NetProfitHKD
		for _, slice := range slices[1:] {
			if slice.ROI < minPeriodROI {
				minPeriodROI = slice.ROI
				weakestPeriod = slice.Period
				weakestPnL = slice.NetProfitHKD
			}
		}
	}
	concentrationPass := dropTop(1) >= rules.MinDropTop1ROI && (!rules.RequireTop2Pass || dropTop(2) >= rules.MinDropTop2ROI)
	recentPass := !rules.RequireRecentPass || minPeriodROI >= rules.MinRecentPeriodROI
	guardPass := concentrationPass && recentPass && metrics.SubscribeCount >= rules.MinSubscribeCount && metrics.MaxDrawdown <= rules.MaxDrawdown
	return evaluationRow{
		MinExpectedNetPct:    minPct,
		MaxLossProbability:   maxLoss,
		MaxApplicationHKD:    maxApp,
		ROI:                  metrics.ROI,
		NetProfitHKD:         metrics.NetProfitHKD,
		FinalCashHKD:         metrics.FinalCashHKD,
		SubscribeCount:       metrics.SubscribeCount,
		WinCount:             metrics.WinCount,
		LossCount:            metrics.LossCount,
		MaxDrawdown:          metrics.MaxDrawdown,
		MissingActualCount:   metrics.MissingActualAllocationCount,
		DropTop1ROI:          dropTop(1),
		DropTop2ROI:          dropTop(2),
		DropTop3ROI:          dropTop(3),
		MinPeriodROI:         minPeriodROI,
		WeakestPeriod:        weakestPeriod,
		WeakestPeriodPnLHKD:  weakestPnL,
		PeriodSlices:         slices,
		MultipleBuckets:      buildMultipleBuckets(trades, startingCash),
		ConcentrationPass:    concentrationPass,
		RecentSliceGuardPass: recentPass,
		GuardPass:            guardPass,
	}
}

func subscribedTrades(trades []tradeOutcome) []tradeOutcome {
	out := make([]tradeOutcome, 0, len(trades))
	for _, trade := range trades {
		if strings.EqualFold(trade.Action, "SUBSCRIBE") {
			out = append(out, trade)
		}
	}
	return out
}

func buildPeriodSlices(trades []tradeOutcome, startingCash float64) []periodSlice {
	type acc struct {
		pnl    float64
		count  int
		wins   int
		losses int
	}
	byPeriod := map[string]*acc{}
	for _, trade := range trades {
		t := time.UnixMilli(trade.DecisionMS).UTC()
		period := fmt.Sprintf("%dQ%d", t.Year(), int(t.Month()-1)/3+1)
		if byPeriod[period] == nil {
			byPeriod[period] = &acc{}
		}
		a := byPeriod[period]
		a.pnl += trade.RealizedPnLHKD
		a.count++
		if trade.RealizedPnLHKD > 0 {
			a.wins++
		} else if trade.RealizedPnLHKD < 0 {
			a.losses++
		}
	}
	keys := make([]string, 0, len(byPeriod))
	for key := range byPeriod {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	out := make([]periodSlice, 0, len(keys))
	for _, key := range keys {
		a := byPeriod[key]
		out = append(out, periodSlice{Period: key, TradeCount: a.count, ROI: roi(startingCash, a.pnl), NetProfitHKD: round2(a.pnl), Wins: a.wins, Losses: a.losses})
	}
	return out
}

func buildMultipleBuckets(trades []tradeOutcome, startingCash float64) []multipleBucket {
	defs := []struct {
		name string
		fn   func(float64) bool
	}{
		{"lt50", func(v float64) bool { return v < 50 }},
		{"50_100", func(v float64) bool { return v >= 50 && v < 100 }},
		{"100_200", func(v float64) bool { return v >= 100 && v < 200 }},
		{"200_500", func(v float64) bool { return v >= 200 && v < 500 }},
		{"gte500", func(v float64) bool { return v >= 500 }},
	}
	out := make([]multipleBucket, 0, len(defs))
	for _, def := range defs {
		b := multipleBucket{Bucket: def.name}
		for _, trade := range trades {
			if !def.fn(trade.PublicSubscriptionMultiple) {
				continue
			}
			b.TradeCount++
			b.NetProfitHKD += trade.RealizedPnLHKD
			if trade.RealizedPnLHKD > 0 {
				b.Wins++
			} else if trade.RealizedPnLHKD < 0 {
				b.Losses++
			}
		}
		b.NetProfitHKD = round2(b.NetProfitHKD)
		b.ROI = roi(startingCash, b.NetProfitHKD)
		out = append(out, b)
	}
	return out
}

func renderMarkdown(summary guardSummary) string {
	var b strings.Builder
	s := summary.Selected
	fmt.Fprintf(&b, "# HKIPO ROI Alpha Guard Evaluation\n\n")
	fmt.Fprintf(&b, "Generated: `%s`\n\n", summary.GeneratedAt)
	fmt.Fprintf(&b, "## Selected Threshold\n\n")
	fmt.Fprintf(&b, "| Field | Value |\n|---|---:|\n")
	fmt.Fprintf(&b, "| min_expected_net_pct | %.4f%% |\n", s.MinExpectedNetPct*100)
	fmt.Fprintf(&b, "| max_loss_probability | %.2f%% |\n", s.MaxLossProbability*100)
	fmt.Fprintf(&b, "| max_application_hkd | %.2f |\n", s.MaxApplicationHKD)
	fmt.Fprintf(&b, "\n## Selected Metrics\n\n")
	fmt.Fprintf(&b, "| Metric | Value |\n|---|---:|\n")
	fmt.Fprintf(&b, "| ROI | %.2f%% |\n", s.ROI*100)
	fmt.Fprintf(&b, "| Net profit | HK$ %.2f |\n", s.NetProfitHKD)
	fmt.Fprintf(&b, "| Subscribe count | %d |\n", s.SubscribeCount)
	fmt.Fprintf(&b, "| Wins / losses | %d / %d |\n", s.WinCount, s.LossCount)
	fmt.Fprintf(&b, "| Max drawdown | %.2f%% |\n", s.MaxDrawdown*100)
	fmt.Fprintf(&b, "| Drop-top-1 ROI | %.2f%% |\n", s.DropTop1ROI*100)
	fmt.Fprintf(&b, "| Drop-top-2 ROI | %.2f%% |\n", s.DropTop2ROI*100)
	fmt.Fprintf(&b, "| Min period ROI | %.2f%% (%s) |\n", s.MinPeriodROI*100, s.WeakestPeriod)
	fmt.Fprintf(&b, "\n## Guard Rules\n\n")
	fmt.Fprintf(&b, "- drop-top-1 ROI >= %.2f%%\n", summary.GuardRules.MinDropTop1ROI*100)
	fmt.Fprintf(&b, "- drop-top-2 ROI >= %.2f%%, enabled=%t\n", summary.GuardRules.MinDropTop2ROI*100, summary.GuardRules.RequireTop2Pass)
	fmt.Fprintf(&b, "- minimum populated period ROI >= %.2f%%, enabled=%t\n", summary.GuardRules.MinRecentPeriodROI*100, summary.GuardRules.RequireRecentPass)
	fmt.Fprintf(&b, "- subscribe count >= %d\n", summary.GuardRules.MinSubscribeCount)
	fmt.Fprintf(&b, "- max drawdown <= %.2f%%\n", summary.GuardRules.MaxDrawdown*100)
	fmt.Fprintf(&b, "\n## Time Slices\n\n")
	fmt.Fprintf(&b, "| Period | Trades | ROI | Net profit | Wins / losses |\n|---|---:|---:|---:|---:|\n")
	for _, p := range s.PeriodSlices {
		fmt.Fprintf(&b, "| %s | %d | %.2f%% | HK$ %.2f | %d / %d |\n", p.Period, p.TradeCount, p.ROI*100, p.NetProfitHKD, p.Wins, p.Losses)
	}
	fmt.Fprintf(&b, "\n## Top Guarded Candidates\n\n")
	fmt.Fprintf(&b, "| Rank | min_net_pct | max_loss | ROI | Drop-top-2 | Min period | Subs | Max DD |\n|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for i, row := range limitRows(summary.TopGuarded, 10) {
		fmt.Fprintf(&b, "| %d | %.4f%% | %.2f%% | %.2f%% | %.2f%% | %.2f%% | %d | %.2f%% |\n", i+1, row.MinExpectedNetPct*100, row.MaxLossProbability*100, row.ROI*100, row.DropTop2ROI*100, row.MinPeriodROI*100, row.SubscribeCount, row.MaxDrawdown*100)
	}
	return b.String()
}

func readParamPack(path string) (map[string]any, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("read param pack %q: %w", path, err)
	}
	var out map[string]any
	if err := json.Unmarshal(raw, &out); err != nil {
		return nil, fmt.Errorf("decode param pack %q: %w", path, err)
	}
	return out, nil
}

func cloneMap(in map[string]any) (map[string]any, error) {
	raw, err := json.Marshal(in)
	if err != nil {
		return nil, err
	}
	var out map[string]any
	if err := json.Unmarshal(raw, &out); err != nil {
		return nil, err
	}
	return out, nil
}

func parseFloatCSV(raw string) ([]float64, error) {
	parts := strings.Split(raw, ",")
	out := make([]float64, 0, len(parts))
	for _, part := range parts {
		part = strings.TrimSpace(part)
		if part == "" {
			continue
		}
		value, err := strconv.ParseFloat(part, 64)
		if err != nil {
			return nil, fmt.Errorf("parse %q: %w", part, err)
		}
		out = append(out, value)
	}
	if len(out) == 0 {
		return nil, fmt.Errorf("empty float grid")
	}
	return out, nil
}

func writeJSON(path string, value any) error {
	raw, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return fmt.Errorf("marshal %q: %w", path, err)
	}
	raw = append(raw, '\n')
	return writeFile(path, raw)
}

func writeFile(path string, contents []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return fmt.Errorf("create output dir for %q: %w", path, err)
	}
	if err := os.WriteFile(path, contents, 0o644); err != nil {
		return fmt.Errorf("write %q: %w", path, err)
	}
	return nil
}

func limitRows(rows []evaluationRow, limit int) []evaluationRow {
	if len(rows) <= limit {
		return rows
	}
	return rows[:limit]
}

func envDefault(key, fallback string) string {
	if value := strings.TrimSpace(os.Getenv(key)); value != "" {
		return value
	}
	return fallback
}

func roi(startingCash, profit float64) float64 {
	if startingCash <= 0 {
		return 0
	}
	return profit / startingCash
}

func round2(value float64) float64 {
	return math.Round(value*100) / 100
}
