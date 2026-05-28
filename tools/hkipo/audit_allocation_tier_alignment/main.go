package main

import (
	"database/sql"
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

	"github.com/goccy/go-yaml"
	"gorm.io/driver/postgres"
	"gorm.io/gorm"

	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/hkipo"
)

type report struct {
	GeneratedAt            time.Time      `json:"generated_at"`
	InputPath              string         `json:"input_path"`
	TotalResultRows        int            `json:"total_result_rows"`
	LoadedResultRows       int            `json:"loaded_result_rows"`
	TotalStocks            int            `json:"total_stocks"`
	StocksWithAppTiers     int            `json:"stocks_with_application_tiers"`
	StocksWithoutAppTiers  int            `json:"stocks_without_application_tiers"`
	ApplicationTierCount   int            `json:"application_tier_count"`
	AlignmentRecordCount   int            `json:"alignment_record_count"`
	ExactOneToOneRecords   int            `json:"exact_one_to_one_records"`
	NearestOneToOneRecords int            `json:"nearest_one_to_one_records"`
	OneToManyRecords       int            `json:"one_to_many_records"`
	FallbackResultRecords  int            `json:"fallback_result_records"`
	MaxResultPerAppTier    int            `json:"max_result_tiers_per_application_tier"`
	Warnings               []string       `json:"warnings,omitempty"`
	TopRisks               []stockRisk    `json:"top_risks,omitempty"`
	Records                []alignmentRow `json:"records,omitempty"`
	Recommendation         string         `json:"recommendation"`
}

type stockRisk struct {
	StockCode             string `json:"stock_code"`
	StockName             string `json:"stock_name,omitempty"`
	ResultRows            int    `json:"result_rows"`
	ApplicationTiers      int    `json:"application_tiers"`
	OneToManyRecords      int    `json:"one_to_many_records"`
	FallbackResultRecords int    `json:"fallback_result_records"`
	MaxResultPerAppTier   int    `json:"max_result_tiers_per_application_tier"`
	Reason                string `json:"reason"`
}

type alignmentRow struct {
	StockCode              string  `json:"stock_code"`
	StockName              string  `json:"stock_name,omitempty"`
	ListingDate            string  `json:"listing_date,omitempty"`
	ApplicationTierLots    int     `json:"application_tier_lots"`
	MappingType            string  `json:"mapping_type"`
	ResultTierLots         []int   `json:"result_tier_lots"`
	ResultTierCount        int     `json:"result_tier_count"`
	MinResultLots          int     `json:"min_result_lots,omitempty"`
	MaxResultLots          int     `json:"max_result_lots,omitempty"`
	AvgAllocationRate      float64 `json:"avg_allocation_rate"`
	AvgActualAllocatedLots float64 `json:"avg_actual_allocated_lots"`
	MinActualAllocatedLots float64 `json:"min_actual_allocated_lots,omitempty"`
	MaxActualAllocatedLots float64 `json:"max_actual_allocated_lots,omitempty"`
	AllocationRateStddev   float64 `json:"allocation_rate_stddev,omitempty"`
	ActualAllocatedStddev  float64 `json:"actual_allocated_lots_stddev,omitempty"`
	ApplicationTiersSource string  `json:"application_tiers_source,omitempty"`
	AlignmentSource        string  `json:"alignment_source"`
}

type appTierSet struct {
	Tiers  []int
	Source string
}

type appConfig struct {
	Database databaseConfig `yaml:"database"`
}

type databaseConfig struct {
	DSN      string `yaml:"dsn"`
	Host     string `yaml:"host"`
	Port     int    `yaml:"port"`
	User     string `yaml:"user"`
	Password string `yaml:"password"`
	Name     string `yaml:"name"`
	SSLMode  string `yaml:"ssl_mode"`
}

func (c databaseConfig) effectiveDSN() string {
	if strings.TrimSpace(c.DSN) != "" {
		return c.DSN
	}
	pass := c.Password
	if strings.TrimSpace(pass) == "" {
		pass = os.Getenv("DATABASE_PASSWORD")
	}
	host := c.Host
	if host == "" {
		host = "127.0.0.1"
	}
	port := c.Port
	if port == 0 {
		port = 5432
	}
	user := c.User
	if user == "" {
		user = "quantsaas"
	}
	name := c.Name
	if name == "" {
		name = "quantsaas"
	}
	ssl := c.SSLMode
	if ssl == "" {
		ssl = "disable"
	}
	parts := []string{fmt.Sprintf("host=%s", host), fmt.Sprintf("port=%d", port), fmt.Sprintf("user=%s", user), fmt.Sprintf("dbname=%s", name), fmt.Sprintf("sslmode=%s", ssl)}
	if pass != "" {
		parts = append(parts, fmt.Sprintf("password=%s", pass))
	}
	return strings.Join(parts, " ")
}

func main() {
	input := flag.String("input", "data/hkipo/allocation_ladder_results.tsv", "allocation ladder TSV path")
	jsonOut := flag.String("json", "data/hkipo/allocation_tier_alignment_summary.json", "summary JSON output")
	mdOut := flag.String("md", "data/hkipo/allocation_tier_alignment_report.md", "markdown report output")
	tsvOut := flag.String("tsv", "data/hkipo/allocation_tier_alignment_records.tsv", "alignment record TSV output")
	flag.Parse()

	rep, err := run(*input)
	if err != nil {
		fmt.Fprintf(os.Stderr, "audit allocation tier alignment: %v\n", err)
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
	if err := writeAlignmentTSV(*tsvOut, rep.Records); err != nil {
		fmt.Fprintf(os.Stderr, "write tsv: %v\n", err)
		os.Exit(1)
	}
	fmt.Printf("allocation_tier_alignment stocks=%d with_tiers=%d records=%d one_to_many=%d fallback=%d\n", rep.TotalStocks, rep.StocksWithAppTiers, rep.AlignmentRecordCount, rep.OneToManyRecords, rep.FallbackResultRecords)
	fmt.Printf("wrote %s\nwrote %s\nwrote %s\n", *jsonOut, *mdOut, *tsvOut)
}

func run(inputPath string) (report, error) {
	f, err := os.Open(inputPath)
	if err != nil {
		return report{}, err
	}
	defer f.Close()
	results, load, err := hkipo.ParseAllocationLadderResultsTSV(f)
	if err != nil {
		return report{}, err
	}
	results = validResults(results)
	byStock := groupResultsByStock(results)
	tiersByStock, err := loadApplicationTiersByStock()
	if err != nil {
		return report{}, err
	}

	rep := report{GeneratedAt: time.Now().UTC(), InputPath: inputPath, TotalResultRows: load.TotalRows, LoadedResultRows: len(results), TotalStocks: len(byStock)}
	for code, rows := range byStock {
		set := tiersByStock[code]
		if len(set.Tiers) > 0 {
			rep.StocksWithAppTiers++
			rep.ApplicationTierCount += len(set.Tiers)
		} else {
			rep.StocksWithoutAppTiers++
		}
		records := alignStock(rows, set)
		stockRisk := stockRisk{StockCode: code, ResultRows: len(rows), ApplicationTiers: len(set.Tiers)}
		if len(rows) > 0 {
			stockRisk.StockName = rows[0].StockName
		}
		for _, rec := range records {
			rep.AlignmentRecordCount++
			rep.MaxResultPerAppTier = maxInt(rep.MaxResultPerAppTier, rec.ResultTierCount)
			stockRisk.MaxResultPerAppTier = maxInt(stockRisk.MaxResultPerAppTier, rec.ResultTierCount)
			switch rec.MappingType {
			case "1:1_exact":
				rep.ExactOneToOneRecords++
			case "1:1_nearest":
				rep.NearestOneToOneRecords++
			case "1:N_aligned":
				rep.OneToManyRecords++
				stockRisk.OneToManyRecords++
			case "fallback_result_tier":
				rep.FallbackResultRecords++
				stockRisk.FallbackResultRecords++
			}
			rep.Records = append(rep.Records, rec)
		}
		if stockRisk.OneToManyRecords > 0 || stockRisk.FallbackResultRecords > 0 || stockRisk.MaxResultPerAppTier >= 3 {
			parts := []string{}
			if stockRisk.OneToManyRecords > 0 {
				parts = append(parts, "one_to_many")
			}
			if stockRisk.FallbackResultRecords > 0 {
				parts = append(parts, "missing_application_tiers")
			}
			if stockRisk.MaxResultPerAppTier >= 3 {
				parts = append(parts, "many_result_tiers_per_application_tier")
			}
			stockRisk.Reason = strings.Join(parts, ";")
			rep.TopRisks = append(rep.TopRisks, stockRisk)
		}
	}
	sort.Slice(rep.Records, func(i, j int) bool {
		if rep.Records[i].StockCode == rep.Records[j].StockCode {
			return rep.Records[i].ApplicationTierLots < rep.Records[j].ApplicationTierLots
		}
		return rep.Records[i].StockCode < rep.Records[j].StockCode
	})
	sort.Slice(rep.TopRisks, func(i, j int) bool {
		if rep.TopRisks[i].OneToManyRecords == rep.TopRisks[j].OneToManyRecords {
			return rep.TopRisks[i].MaxResultPerAppTier > rep.TopRisks[j].MaxResultPerAppTier
		}
		return rep.TopRisks[i].OneToManyRecords > rep.TopRisks[j].OneToManyRecords
	})
	if len(rep.TopRisks) > 25 {
		rep.TopRisks = rep.TopRisks[:25]
	}
	if rep.StocksWithoutAppTiers > 0 {
		rep.Warnings = append(rep.Warnings, fmt.Sprintf("%d stocks do not have stored application tiers; fallback result tiers were preserved", rep.StocksWithoutAppTiers))
	}
	if rep.OneToManyRecords > 0 {
		rep.Warnings = append(rep.Warnings, fmt.Sprintf("%d application tiers aggregate multiple result tiers", rep.OneToManyRecords))
	}
	rep.Recommendation = "consume alignment_records as application-tier supervised labels; do not train or backtest directly on raw result-tier keys when stored application tiers exist"
	return rep, nil
}

func validResults(rows []hkipo.AllocationLadderResult) []hkipo.AllocationLadderResult {
	out := []hkipo.AllocationLadderResult{}
	for _, r := range rows {
		if strings.TrimSpace(r.StockCode) == "" || r.ApplicationLots <= 0 || r.ActualAllocationRate <= 0 {
			continue
		}
		r.StockCode = normalizeStockCode(r.StockCode)
		out = append(out, r)
	}
	return out
}

func groupResultsByStock(rows []hkipo.AllocationLadderResult) map[string][]hkipo.AllocationLadderResult {
	out := map[string][]hkipo.AllocationLadderResult{}
	for _, r := range rows {
		out[r.StockCode] = append(out[r.StockCode], r)
	}
	for code := range out {
		sort.Slice(out[code], func(i, j int) bool { return out[code][i].ApplicationLots < out[code][j].ApplicationLots })
	}
	return out
}

func alignStock(rows []hkipo.AllocationLadderResult, set appTierSet) []alignmentRow {
	if len(rows) == 0 {
		return nil
	}
	if len(set.Tiers) == 0 {
		out := make([]alignmentRow, 0, len(rows))
		for _, r := range rows {
			out = append(out, buildAlignmentRow(r, r.ApplicationLots, []hkipo.AllocationLadderResult{r}, "fallback_result_tier", set.Source))
		}
		return out
	}
	groups := map[int][]hkipo.AllocationLadderResult{}
	for _, r := range rows {
		tier := nearestApplicationTier(r.ApplicationLots, set.Tiers)
		if tier <= 0 {
			continue
		}
		groups[tier] = append(groups[tier], r)
	}
	out := []alignmentRow{}
	for _, tier := range set.Tiers {
		matches := groups[tier]
		if len(matches) == 0 {
			continue
		}
		mappingType := "1:N_aligned"
		if len(matches) == 1 {
			if matches[0].ApplicationLots == tier {
				mappingType = "1:1_exact"
			} else {
				mappingType = "1:1_nearest"
			}
		}
		out = append(out, buildAlignmentRow(matches[0], tier, matches, mappingType, set.Source))
	}
	return out
}

func buildAlignmentRow(first hkipo.AllocationLadderResult, appTier int, matches []hkipo.AllocationLadderResult, mappingType, appSource string) alignmentRow {
	lots := make([]int, 0, len(matches))
	minLots, maxLots := 0, 0
	minAllocated, maxAllocated := 0.0, 0.0
	sumRate, sumAllocated := 0.0, 0.0
	rates := make([]float64, 0, len(matches))
	allocated := make([]float64, 0, len(matches))
	for _, m := range matches {
		lots = append(lots, m.ApplicationLots)
		if minLots == 0 || m.ApplicationLots < minLots {
			minLots = m.ApplicationLots
		}
		if m.ApplicationLots > maxLots {
			maxLots = m.ApplicationLots
		}
		sumRate += m.ActualAllocationRate
		gotLots := actualLots(m)
		if minAllocated == 0 || gotLots < minAllocated {
			minAllocated = gotLots
		}
		if gotLots > maxAllocated {
			maxAllocated = gotLots
		}
		sumAllocated += gotLots
		rates = append(rates, m.ActualAllocationRate)
		allocated = append(allocated, gotLots)
	}
	sort.Ints(lots)
	return alignmentRow{
		StockCode:              first.StockCode,
		StockName:              first.StockName,
		ListingDate:            formatDate(first.ListingDate),
		ApplicationTierLots:    appTier,
		MappingType:            mappingType,
		ResultTierLots:         lots,
		ResultTierCount:        len(matches),
		MinResultLots:          minLots,
		MaxResultLots:          maxLots,
		AvgAllocationRate:      safeRatio(sumRate, float64(len(matches))),
		AvgActualAllocatedLots: safeRatio(sumAllocated, float64(len(matches))),
		MinActualAllocatedLots: minAllocated,
		MaxActualAllocatedLots: maxAllocated,
		AllocationRateStddev:   stddev(rates),
		ActualAllocatedStddev:  stddev(allocated),
		ApplicationTiersSource: appSource,
		AlignmentSource:        "result_tier_to_application_tier_nearest",
	}
}

func loadApplicationTiersByStock() (map[string]appTierSet, error) {
	db, sqlDB, err := openDB("config.yaml")
	if err != nil {
		return nil, err
	}
	defer sqlDB.Close()
	var rows []store.HKIPOEvent
	if err := db.Where("application_lot_tiers_json <> ''").Find(&rows).Error; err != nil {
		return nil, err
	}
	out := map[string]appTierSet{}
	for _, row := range rows {
		code := normalizeStockCode(row.StockCode)
		if code == "" {
			continue
		}
		tiers := decodeApplicationLotTiers(row.ApplicationLotTiersJSON, row.ApplicationLotTiersSource)
		if len(tiers) == 0 {
			continue
		}
		current := out[code]
		if len(tiers) > len(current.Tiers) || (len(tiers) == len(current.Tiers) && isPreferredTierSource(row.ApplicationLotTiersSource, current.Source)) {
			out[code] = appTierSet{Tiers: tiers, Source: row.ApplicationLotTiersSource}
		}
	}
	return out, nil
}

func decodeApplicationLotTiers(raw string, source string) []int {
	var tiers []int
	if strings.TrimSpace(raw) == "" {
		return nil
	}
	if err := json.Unmarshal([]byte(raw), &tiers); err != nil {
		return nil
	}
	return hkipo.NormalizeApplicationLotTiersWithSource(tiers, source)
}

func isPreferredTierSource(next, current string) bool {
	rank := func(source string) int {
		switch strings.TrimSpace(source) {
		case hkipo.ApplicationLotTiersSourceHKEXProspectus:
			return 5
		case hkipo.ApplicationLotTiersSourceOfficialProspectus:
			return 4
		case hkipo.ApplicationLotTiersSourceManualImport:
			return 3
		case hkipo.ApplicationLotTiersSourceDuetopia:
			return 2
		case hkipo.ApplicationLotTiersSourceDerivedPublicOfferCap:
			return 1
		default:
			return 0
		}
	}
	return rank(next) > rank(current)
}

func nearestApplicationTier(resultLots int, applicationTiers []int) int {
	best := 0
	bestDistance := 0
	for _, tier := range applicationTiers {
		if tier <= 0 {
			continue
		}
		distance := absInt(tier - resultLots)
		if best == 0 || distance < bestDistance || (distance == bestDistance && tier < best) {
			best = tier
			bestDistance = distance
		}
	}
	return best
}

func actualLots(r hkipo.AllocationLadderResult) float64 {
	if r.ActualAllocatedLots > 0 {
		return r.ActualAllocatedLots
	}
	return r.ActualAllocationRate * float64(r.ApplicationLots)
}

func renderMarkdown(rep report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Allocation Tier Alignment Audit\n\n")
	fmt.Fprintf(&b, "- generated_at: `%s`\n", rep.GeneratedAt.Format(time.RFC3339))
	fmt.Fprintf(&b, "- input: `%s`\n", rep.InputPath)
	fmt.Fprintf(&b, "- total_stocks: `%d`\n", rep.TotalStocks)
	fmt.Fprintf(&b, "- stocks_with_application_tiers: `%d`\n", rep.StocksWithAppTiers)
	fmt.Fprintf(&b, "- stocks_without_application_tiers: `%d`\n", rep.StocksWithoutAppTiers)
	fmt.Fprintf(&b, "- alignment_records: `%d`\n", rep.AlignmentRecordCount)
	fmt.Fprintf(&b, "- exact_1_to_1: `%d`\n", rep.ExactOneToOneRecords)
	fmt.Fprintf(&b, "- nearest_1_to_1: `%d`\n", rep.NearestOneToOneRecords)
	fmt.Fprintf(&b, "- one_to_many: `%d`\n", rep.OneToManyRecords)
	fmt.Fprintf(&b, "- fallback_result_records: `%d`\n", rep.FallbackResultRecords)
	fmt.Fprintf(&b, "- max_result_tiers_per_application_tier: `%d`\n\n", rep.MaxResultPerAppTier)
	if len(rep.Warnings) > 0 {
		fmt.Fprintf(&b, "## Warnings\n\n")
		for _, warning := range rep.Warnings {
			fmt.Fprintf(&b, "- %s\n", warning)
		}
		fmt.Fprintf(&b, "\n")
	}
	fmt.Fprintf(&b, "## Top Mapping Risks\n\n")
	fmt.Fprintf(&b, "| stock | result_rows | app_tiers | one_to_many | fallback | max_result_per_app_tier | reason |\n")
	fmt.Fprintf(&b, "|---|---:|---:|---:|---:|---:|---|\n")
	for _, risk := range rep.TopRisks {
		fmt.Fprintf(&b, "| %s | %d | %d | %d | %d | %d | %s |\n", risk.StockCode, risk.ResultRows, risk.ApplicationTiers, risk.OneToManyRecords, risk.FallbackResultRecords, risk.MaxResultPerAppTier, risk.Reason)
	}
	fmt.Fprintf(&b, "\nRecommendation: %s\n", rep.Recommendation)
	return b.String()
}

func writeAlignmentTSV(path string, rows []alignmentRow) error {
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
	if err := w.Write([]string{"stock_code", "stock_name", "listing_date", "application_tier_lots", "mapping_type", "result_tier_lots", "result_tier_count", "min_result_lots", "max_result_lots", "avg_allocation_rate", "avg_actual_allocated_lots", "min_actual_allocated_lots", "max_actual_allocated_lots", "allocation_rate_stddev", "actual_allocated_lots_stddev", "application_tiers_source", "alignment_source"}); err != nil {
		return err
	}
	for _, row := range rows {
		record := []string{
			row.StockCode,
			row.StockName,
			row.ListingDate,
			fmt.Sprintf("%d", row.ApplicationTierLots),
			row.MappingType,
			intsString(row.ResultTierLots),
			fmt.Sprintf("%d", row.ResultTierCount),
			fmt.Sprintf("%d", row.MinResultLots),
			fmt.Sprintf("%d", row.MaxResultLots),
			fmt.Sprintf("%.10f", row.AvgAllocationRate),
			fmt.Sprintf("%.6f", row.AvgActualAllocatedLots),
			fmt.Sprintf("%.6f", row.MinActualAllocatedLots),
			fmt.Sprintf("%.6f", row.MaxActualAllocatedLots),
			fmt.Sprintf("%.10f", row.AllocationRateStddev),
			fmt.Sprintf("%.6f", row.ActualAllocatedStddev),
			row.ApplicationTiersSource,
			row.AlignmentSource,
		}
		if err := w.Write(record); err != nil {
			return err
		}
	}
	w.Flush()
	return w.Error()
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

func openDB(configPath string) (*gorm.DB, *sql.DB, error) {
	raw, err := os.ReadFile(configPath)
	if err != nil {
		return nil, nil, fmt.Errorf("read config: %w", err)
	}
	cfg := appConfig{}
	if err := yaml.Unmarshal([]byte(os.ExpandEnv(string(raw))), &cfg); err != nil {
		return nil, nil, err
	}
	if strings.TrimSpace(cfg.Database.DSN) == "" {
		cfg.Database.DSN = os.Getenv("DATABASE_DSN")
	}
	db, err := gorm.Open(postgres.Open(cfg.Database.effectiveDSN()), &gorm.Config{})
	if err != nil {
		return nil, nil, err
	}
	sqlDB, err := db.DB()
	if err != nil {
		return nil, nil, err
	}
	if err := sqlDB.Ping(); err != nil {
		_ = sqlDB.Close()
		return nil, nil, err
	}
	return db, sqlDB, nil
}

func normalizeStockCode(code string) string { return strings.ToUpper(strings.TrimSpace(code)) }
func formatDate(t time.Time) string {
	if t.IsZero() {
		return ""
	}
	return t.Format("2006-01-02")
}
func safeRatio(n, d float64) float64 {
	if d == 0 || math.IsNaN(n) || math.IsNaN(d) || math.IsInf(n, 0) || math.IsInf(d, 0) {
		return 0
	}
	return n / d
}
func stddev(v []float64) float64 {
	if len(v) <= 1 {
		return 0
	}
	sum := 0.0
	for _, x := range v {
		sum += x
	}
	mean := sum / float64(len(v))
	ss := 0.0
	for _, x := range v {
		d := x - mean
		ss += d * d
	}
	return math.Sqrt(ss / float64(len(v)))
}
func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}
func absInt(v int) int {
	if v < 0 {
		return -v
	}
	return v
}
func intsString(v []int) string {
	parts := make([]string, 0, len(v))
	for _, n := range v {
		parts = append(parts, fmt.Sprintf("%d", n))
	}
	return strings.Join(parts, ",")
}
