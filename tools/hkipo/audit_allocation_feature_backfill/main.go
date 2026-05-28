package main

import (
	"encoding/csv"
	"encoding/json"
	"flag"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"

	"quantsaas/internal/strategies/hkipo"
)

type manifest struct {
	GeneratedAt        time.Time       `json:"generated_at"`
	InputPath          string          `json:"input_path"`
	AlphaSummaryPath   string          `json:"alpha_summary_path,omitempty"`
	TotalRows          int             `json:"total_rows"`
	ParsedRows         int             `json:"parsed_rows"`
	TotalStocks        int             `json:"total_stocks"`
	HighTierRows       int             `json:"high_tier_rows"`
	V14LikeRows        int             `json:"v14_like_rows"`
	TopContributorRows int             `json:"top_contributor_rows"`
	Coverage           []coverage      `json:"coverage"`
	PriorityStocks     []stockBackfill `json:"priority_stocks"`
	Warnings           []string        `json:"warnings"`
	NextStep           string          `json:"next_step"`
}

type coverage struct {
	Group                       string  `json:"group"`
	Rows                        int     `json:"rows"`
	UniqueStocks                int     `json:"unique_stocks"`
	MarginCoverage              float64 `json:"margin_subscription_multiple_coverage"`
	BPositionCoverage           float64 `json:"b_position_coverage"`
	FinalPublicSharesCoverage   float64 `json:"final_public_offer_shares_coverage"`
	PoolPublicSharesCoverage    float64 `json:"pool_public_offer_shares_coverage"`
	InitialPublicSharesCoverage float64 `json:"initial_public_offer_shares_coverage"`
	PublicFinalPctCoverage      float64 `json:"public_final_pct_coverage"`
	ValidApplicationsCoverage   float64 `json:"valid_applications_coverage"`
}

type stockBackfill struct {
	StockCode              string   `json:"stock_code"`
	StockName              string   `json:"stock_name,omitempty"`
	ListingDate            string   `json:"listing_date,omitempty"`
	PriorityScore          float64  `json:"priority_score"`
	Reason                 string   `json:"reason"`
	Rows                   int      `json:"rows"`
	HighTierRows           int      `json:"high_tier_rows"`
	V14LikeRows            int      `json:"v14_like_rows"`
	TopContributor         bool     `json:"top_contributor"`
	TopContributorShare    float64  `json:"top_contributor_share,omitempty"`
	MissingFields          []string `json:"missing_fields"`
	MissingMarginRows      int      `json:"missing_margin_rows"`
	MissingBPositionRows   int      `json:"missing_b_position_rows"`
	MissingFinalSharesRows int      `json:"missing_final_public_offer_shares_rows"`
	MissingPoolSharesRows  int      `json:"missing_pool_public_offer_shares_rows"`
	OfferProxyHKD          float64  `json:"offer_proxy_hkd,omitempty"`
	PublicMultiple         float64  `json:"public_subscription_multiple,omitempty"`
	MarginMultiple         float64  `json:"margin_subscription_multiple,omitempty"`
	SourceNote             string   `json:"source_note,omitempty"`
	CurrentFinalShares     float64  `json:"current_final_public_offer_shares,omitempty"`
	CurrentPoolShares      float64  `json:"current_pool_public_offer_shares,omitempty"`
	CurrentPublicFinalPct  float64  `json:"current_public_final_pct,omitempty"`
	ResultLadderSampleLots []int    `json:"result_ladder_sample_lots,omitempty"`
}

type stockRows struct {
	Rows      []hkipo.AllocationLadderResult
	Tiers     []int
	ATailLots int
}

type alphaSummary struct {
	FeatureAudit struct {
		TopContributors []struct {
			StockCode         string  `json:"stock_code"`
			ContributionShare float64 `json:"contribution_share"`
		} `json:"top_contributors"`
	} `json:"feature_audit"`
}

func main() {
	input := flag.String("input", "data/hkipo/allocation_ladder_results.tsv", "allocation ladder TSV path")
	alpha := flag.String("alpha-summary", "data/hkipo/allocation_alpha_summary.json", "allocation alpha summary path")
	jsonOut := flag.String("json", "data/hkipo/allocation_feature_backfill_manifest.json", "manifest JSON output")
	mdOut := flag.String("md", "data/hkipo/allocation_feature_backfill_manifest.md", "manifest markdown output")
	templateOut := flag.String("template", "data/hkipo/allocation_feature_backfill_template.tsv", "reviewable TSV template output")
	limit := flag.Int("limit", 40, "priority stock output limit")
	flag.Parse()

	rep, err := run(*input, *alpha, *limit)
	if err != nil {
		fmt.Fprintf(os.Stderr, "audit allocation feature backfill: %v\n", err)
		os.Exit(1)
	}
	if err := writeJSON(*jsonOut, rep); err != nil {
		fmt.Fprintf(os.Stderr, "write json: %v\n", err)
		os.Exit(1)
	}
	if err := writeFile(*mdOut, []byte(renderMarkdown(rep))); err != nil {
		fmt.Fprintf(os.Stderr, "write md: %v\n", err)
		os.Exit(1)
	}
	if err := writeBackfillTemplate(*templateOut, rep); err != nil {
		fmt.Fprintf(os.Stderr, "write template: %v\n", err)
		os.Exit(1)
	}
	fmt.Printf("allocation_feature_backfill rows=%d stocks=%d high_tier=%d v14_like=%d priority_stocks=%d warnings=%d\n", rep.ParsedRows, rep.TotalStocks, rep.HighTierRows, rep.V14LikeRows, len(rep.PriorityStocks), len(rep.Warnings))
	fmt.Printf("wrote %s\nwrote %s\nwrote %s\n", *jsonOut, *mdOut, *templateOut)
}

func run(inputPath, alphaPath string, limit int) (manifest, error) {
	f, err := os.Open(inputPath)
	if err != nil {
		return manifest{}, err
	}
	defer f.Close()
	rows, load, err := hkipo.ParseAllocationLadderResultsTSV(f)
	if err != nil {
		return manifest{}, err
	}
	rows = validRows(rows)
	stocks := buildStocks(rows)
	topContrib := loadTopContributors(alphaPath)
	rep := manifest{GeneratedAt: time.Now().UTC(), InputPath: inputPath, AlphaSummaryPath: alphaPath, TotalRows: load.TotalRows, ParsedRows: len(rows), TotalStocks: len(stocks)}
	filters := []struct {
		name   string
		filter func(hkipo.AllocationLadderResult, stockRows) bool
	}{
		{"all", func(hkipo.AllocationLadderResult, stockRows) bool { return true }},
		{"high_tier", func(r hkipo.AllocationLadderResult, s stockRows) bool { return isHighTier(r, s) }},
		{"v14_like", func(r hkipo.AllocationLadderResult, s stockRows) bool { return isV14Like(r, s) }},
		{"top_contributor", func(r hkipo.AllocationLadderResult, s stockRows) bool { _, ok := topContrib[r.StockCode]; return ok }},
	}
	for _, f := range filters {
		rep.Coverage = append(rep.Coverage, coverageFor(f.name, rows, stocks, f.filter))
	}
	for _, r := range rows {
		s := stocks[r.StockCode]
		if isHighTier(r, s) {
			rep.HighTierRows++
		}
		if isV14Like(r, s) {
			rep.V14LikeRows++
		}
		if _, ok := topContrib[r.StockCode]; ok {
			rep.TopContributorRows++
		}
	}
	for code, s := range stocks {
		item := stockBackfillFor(code, s, topContrib)
		if item.PriorityScore <= 0 {
			continue
		}
		rep.PriorityStocks = append(rep.PriorityStocks, item)
	}
	sort.Slice(rep.PriorityStocks, func(i, j int) bool {
		if rep.PriorityStocks[i].PriorityScore == rep.PriorityStocks[j].PriorityScore {
			return rep.PriorityStocks[i].StockCode < rep.PriorityStocks[j].StockCode
		}
		return rep.PriorityStocks[i].PriorityScore > rep.PriorityStocks[j].PriorityScore
	})
	if limit > 0 && len(rep.PriorityStocks) > limit {
		rep.PriorityStocks = rep.PriorityStocks[:limit]
	}
	rep.Warnings = warnings(rep.Coverage)
	rep.NextStep = "backfill margin_subscription_multiple first for v14_like/top contributor stocks, then final/pool public shares for high_tier stocks; rerun evaluate_allocation_alpha after backfill"
	return rep, nil
}

func stockBackfillFor(code string, s stockRows, top map[string]float64) stockBackfill {
	item := stockBackfill{StockCode: code, Rows: len(s.Rows)}
	if len(s.Rows) > 0 {
		item.StockName = s.Rows[0].StockName
		item.ListingDate = s.Rows[0].ListingDate.Format("2006-01-02")
		item.PublicMultiple = s.Rows[0].PublicSubscriptionMultiple
		item.MarginMultiple = s.Rows[0].MarginSubscriptionMultiple
		item.OfferProxyHKD = offerProxy(s.Rows[0])
		item.SourceNote = s.Rows[0].SourceNote
		item.CurrentFinalShares = s.Rows[0].FinalPublicOfferShares
		item.CurrentPoolShares = s.Rows[0].PoolPublicOfferShares
		item.CurrentPublicFinalPct = s.Rows[0].PublicFinalPct
	}
	missing := map[string]bool{}
	for _, r := range s.Rows {
		if isHighTier(r, s) {
			item.HighTierRows++
			if r.MarginSubscriptionMultiple <= 0 {
				item.MissingMarginRows++
				missing["margin_subscription_multiple"] = true
			}
			if requiresBPosition(r) && strings.TrimSpace(r.BPosition) == "" {
				item.MissingBPositionRows++
				missing["b_position"] = true
			}
			if r.FinalPublicOfferShares <= 0 {
				item.MissingFinalSharesRows++
				missing["final_public_offer_shares"] = true
			}
			if r.PoolPublicOfferShares <= 0 {
				item.MissingPoolSharesRows++
				missing["pool_public_offer_shares"] = true
			}
		}
		if isV14Like(r, s) {
			item.V14LikeRows++
		}
	}
	if share, ok := top[code]; ok {
		item.TopContributor = true
		item.TopContributorShare = share
	}
	for field := range missing {
		item.MissingFields = append(item.MissingFields, field)
	}
	sort.Strings(item.MissingFields)
	item.ResultLadderSampleLots = sampleHighTierResultLots(s)
	item.PriorityScore = priorityScore(item)
	item.Reason = priorityReason(item)
	return item
}

func priorityScore(item stockBackfill) float64 {
	score := 0.0
	if item.TopContributor {
		score += 1000 + item.TopContributorShare*1000
	}
	score += float64(item.V14LikeRows) * 8
	score += float64(item.MissingMarginRows) * 6
	score += float64(item.MissingFinalSharesRows+item.MissingPoolSharesRows) * 3
	score += float64(item.MissingBPositionRows) * 2
	score += float64(item.HighTierRows)
	return score
}

func priorityReason(item stockBackfill) string {
	reasons := []string{}
	if item.TopContributor {
		reasons = append(reasons, fmt.Sprintf("v14_top_contributor_share=%.2f%%", item.TopContributorShare*100))
	}
	if item.V14LikeRows > 0 {
		reasons = append(reasons, fmt.Sprintf("v14_like_rows=%d", item.V14LikeRows))
	}
	if item.MissingMarginRows > 0 {
		reasons = append(reasons, fmt.Sprintf("missing_margin_rows=%d", item.MissingMarginRows))
	}
	if item.MissingFinalSharesRows > 0 || item.MissingPoolSharesRows > 0 {
		reasons = append(reasons, fmt.Sprintf("missing_public_share_rows=%d", item.MissingFinalSharesRows+item.MissingPoolSharesRows))
	}
	if item.MissingBPositionRows > 0 {
		reasons = append(reasons, fmt.Sprintf("missing_b_position_rows=%d", item.MissingBPositionRows))
	}
	return strings.Join(reasons, ";")
}

func coverageFor(name string, rows []hkipo.AllocationLadderResult, stocks map[string]stockRows, filter func(hkipo.AllocationLadderResult, stockRows) bool) coverage {
	c := coverage{Group: name}
	stockSet := map[string]bool{}
	var margin, bpos, finalShares, poolShares, initialShares, publicFinalPct, validApps int
	for _, r := range rows {
		s := stocks[r.StockCode]
		if !filter(r, s) {
			continue
		}
		c.Rows++
		stockSet[r.StockCode] = true
		if r.MarginSubscriptionMultiple > 0 {
			margin++
		}
		if strings.TrimSpace(r.BPosition) != "" {
			bpos++
		}
		if r.FinalPublicOfferShares > 0 {
			finalShares++
		}
		if r.PoolPublicOfferShares > 0 {
			poolShares++
		}
		if r.InitialPublicOfferShares > 0 {
			initialShares++
		}
		if r.PublicFinalPct > 0 {
			publicFinalPct++
		}
		if r.ValidApplications > 0 {
			validApps++
		}
	}
	c.UniqueStocks = len(stockSet)
	den := float64(c.Rows)
	c.MarginCoverage = ratio(float64(margin), den)
	c.BPositionCoverage = ratio(float64(bpos), den)
	c.FinalPublicSharesCoverage = ratio(float64(finalShares), den)
	c.PoolPublicSharesCoverage = ratio(float64(poolShares), den)
	c.InitialPublicSharesCoverage = ratio(float64(initialShares), den)
	c.PublicFinalPctCoverage = ratio(float64(publicFinalPct), den)
	c.ValidApplicationsCoverage = ratio(float64(validApps), den)
	return c
}

func warnings(cov []coverage) []string {
	out := []string{}
	for _, c := range cov {
		if c.Rows == 0 {
			continue
		}
		if c.Group == "high_tier" || c.Group == "v14_like" || c.Group == "top_contributor" {
			if c.MarginCoverage < 0.80 {
				out = append(out, fmt.Sprintf("%s margin_subscription_multiple coverage %.1f%%", c.Group, c.MarginCoverage*100))
			}
			if c.FinalPublicSharesCoverage < 0.90 {
				out = append(out, fmt.Sprintf("%s final_public_offer_shares coverage %.1f%%", c.Group, c.FinalPublicSharesCoverage*100))
			}
			if c.PoolPublicSharesCoverage < 0.90 {
				out = append(out, fmt.Sprintf("%s pool_public_offer_shares coverage %.1f%%", c.Group, c.PoolPublicSharesCoverage*100))
			}
		}
	}
	return out
}

func validRows(rows []hkipo.AllocationLadderResult) []hkipo.AllocationLadderResult {
	out := []hkipo.AllocationLadderResult{}
	for _, r := range rows {
		if strings.TrimSpace(r.StockCode) == "" || r.ListingDate.IsZero() || r.OfferPrice <= 0 || r.LotSize <= 0 || r.ApplicationLots <= 0 || r.ApplicationAmountHKD <= 0 {
			continue
		}
		r.StockCode = strings.ToUpper(strings.TrimSpace(r.StockCode))
		out = append(out, r)
	}
	return out
}

func buildStocks(rows []hkipo.AllocationLadderResult) map[string]stockRows {
	out := map[string]stockRows{}
	for _, r := range rows {
		s := out[r.StockCode]
		s.Rows = append(s.Rows, r)
		s.Tiers = append(s.Tiers, r.ApplicationLots)
		out[r.StockCode] = s
	}
	for code, s := range out {
		sort.Ints(s.Tiers)
		dedup := s.Tiers[:0]
		last := -1
		for _, tier := range s.Tiers {
			if tier != last {
				dedup = append(dedup, tier)
				last = tier
			}
		}
		s.Tiers = dedup
		s.ATailLots = aTailLots(s)
		out[code] = s
	}
	return out
}

func aTailLots(s stockRows) int {
	if len(s.Rows) == 0 {
		return 0
	}
	lotAmount := s.Rows[0].OfferPrice * float64(s.Rows[0].LotSize)
	best := 0
	for _, tier := range s.Tiers {
		if lotAmount > 0 && float64(tier)*lotAmount <= 5_000_000 {
			best = tier
		}
	}
	return best
}

func isHighTier(r hkipo.AllocationLadderResult, s stockRows) bool {
	if s.ATailLots > 0 {
		return r.ApplicationLots >= s.ATailLots
	}
	return r.ApplicationAmountHKD >= 4_000_000
}

func isV14Like(r hkipo.AllocationLadderResult, s stockRows) bool {
	if !isHighTier(r, s) || r.PublicSubscriptionMultiple <= 0 {
		return false
	}
	bucket := demandBucket(r.PublicSubscriptionMultiple)
	if bucket != "low" && bucket != "mid" {
		return false
	}
	return demandDivergence(r.PublicSubscriptionMultiple, r.MarginSubscriptionMultiple) >= 0.55
}

func demandBucket(public float64) string {
	switch {
	case public >= 2800:
		return "extreme"
	case public >= 750:
		return "high"
	case public >= 140:
		return "mid"
	default:
		return "low"
	}
}

func demandDivergence(public, margin float64) float64 {
	p := math.Max(public, 1)
	m := math.Max(margin, 1)
	return math.Max(-2, math.Min(2, math.Log(p/m)/math.Log(10)))
}

func offerProxy(r hkipo.AllocationLadderResult) float64 {
	shares := r.FinalPublicOfferShares
	if shares <= 0 {
		shares = r.PoolPublicOfferShares
	}
	return shares * r.OfferPrice
}

func sampleHighTierResultLots(s stockRows) []int {
	out := []int{}
	for _, r := range s.Rows {
		if isHighTier(r, s) {
			out = append(out, r.ApplicationLots)
		}
		if len(out) >= 6 {
			break
		}
	}
	return out
}

func loadTopContributors(path string) map[string]float64 {
	out := map[string]float64{}
	raw, err := os.ReadFile(path)
	if err != nil {
		return out
	}
	var summary alphaSummary
	if err := json.Unmarshal(raw, &summary); err != nil {
		return out
	}
	for _, c := range summary.FeatureAudit.TopContributors {
		out[strings.ToUpper(strings.TrimSpace(c.StockCode))] = c.ContributionShare
	}
	return out
}

func ratio(n, d float64) float64 {
	if d == 0 || math.IsNaN(d) || math.IsInf(d, 0) {
		return 0
	}
	return n / d
}

func writeJSON(path string, v any) error {
	b, err := json.MarshalIndent(v, "", "  ")
	if err != nil {
		return err
	}
	b = append(b, '\n')
	return writeFile(path, b)
}

func writeFile(path string, b []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	return os.WriteFile(path, b, 0o644)
}

func renderMarkdown(rep manifest) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Allocation Feature Backfill Manifest\n\n")
	fmt.Fprintf(&b, "- generated_at: `%s`\n- parsed_rows: `%d`\n- total_stocks: `%d`\n- high_tier_rows: `%d`\n- v14_like_rows: `%d`\n- next_step: `%s`\n\n", rep.GeneratedAt.Format(time.RFC3339), rep.ParsedRows, rep.TotalStocks, rep.HighTierRows, rep.V14LikeRows, rep.NextStep)
	fmt.Fprintf(&b, "## Coverage\n\n| group | rows | stocks | margin | b_position | final_shares | pool_shares | public_final_pct | valid_apps |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
	for _, c := range rep.Coverage {
		fmt.Fprintf(&b, "| %s | %d | %d | %.1f%% | %.1f%% | %.1f%% | %.1f%% | %.1f%% | %.1f%% |\n", c.Group, c.Rows, c.UniqueStocks, c.MarginCoverage*100, c.BPositionCoverage*100, c.FinalPublicSharesCoverage*100, c.PoolPublicSharesCoverage*100, c.PublicFinalPctCoverage*100, c.ValidApplicationsCoverage*100)
	}
	fmt.Fprintf(&b, "\n## Priority Stocks\n\n| stock | date | score | reason | high_tier | v14_like | missing_fields | public | margin | offer_proxy |\n|---|---|---:|---|---:|---:|---|---:|---:|---:|\n")
	for _, s := range rep.PriorityStocks {
		fmt.Fprintf(&b, "| %s | %s | %.1f | %s | %d | %d | %s | %.2f | %.2f | %.0f |\n", s.StockCode, s.ListingDate, s.PriorityScore, s.Reason, s.HighTierRows, s.V14LikeRows, strings.Join(s.MissingFields, ","), s.PublicMultiple, s.MarginMultiple, s.OfferProxyHKD)
	}
	fmt.Fprintf(&b, "\n## Warnings\n\n")
	if len(rep.Warnings) == 0 {
		fmt.Fprintf(&b, "- none\n")
	} else {
		for _, w := range rep.Warnings {
			fmt.Fprintf(&b, "- %s\n", w)
		}
	}
	return b.String()
}

func writeBackfillTemplate(path string, rep manifest) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	f, err := os.Create(path)
	if err != nil {
		return err
	}
	defer f.Close()
	w := csv.NewWriter(f)
	w.Comma = '\t'
	header := []string{
		"stock_code", "stock_name", "listing_date", "source_note", "priority_score", "reason", "missing_fields",
		"current_margin_subscription_multiple", "fill_margin_subscription_multiple",
		"current_final_public_offer_shares", "fill_final_public_offer_shares",
		"current_pool_public_offer_shares", "fill_pool_public_offer_shares",
		"current_public_final_pct", "fill_public_final_pct",
		"review_b_position", "result_ladder_sample_lots_not_live_menu", "notes",
	}
	if err := w.Write(header); err != nil {
		return err
	}
	for _, s := range rep.PriorityStocks {
		reviewBPosition := ""
		if s.MissingBPositionRows > 0 {
			reviewBPosition = "yes"
		}
		record := []string{
			s.StockCode,
			s.StockName,
			s.ListingDate,
			s.SourceNote,
			fmt.Sprintf("%.4f", s.PriorityScore),
			s.Reason,
			strings.Join(s.MissingFields, ","),
			floatString(s.MarginMultiple),
			"",
			floatString(s.CurrentFinalShares),
			"",
			floatString(s.CurrentPoolShares),
			"",
			floatString(s.CurrentPublicFinalPct),
			"",
			reviewBPosition,
			intsString(s.ResultLadderSampleLots),
			"",
		}
		if err := w.Write(record); err != nil {
			return err
		}
	}
	w.Flush()
	return w.Error()
}

func requiresBPosition(r hkipo.AllocationLadderResult) bool {
	return strings.EqualFold(strings.TrimSpace(r.AllocationPool), "B") || r.ApplicationAmountHKD > 5_000_000
}

func floatString(v float64) string {
	if v <= 0 {
		return ""
	}
	return fmt.Sprintf("%.10g", v)
}

func intsString(values []int) string {
	parts := make([]string, 0, len(values))
	for _, value := range values {
		parts = append(parts, fmt.Sprintf("%d", value))
	}
	return strings.Join(parts, ",")
}
