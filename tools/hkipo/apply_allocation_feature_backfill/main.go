package main

import (
	"encoding/csv"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"time"
)

type report struct {
	GeneratedAt   time.Time      `json:"generated_at"`
	InputPath     string         `json:"input_path"`
	BackfillPath  string         `json:"backfill_path"`
	OutputPath    string         `json:"output_path,omitempty"`
	Apply         bool           `json:"apply"`
	RowsRead      int            `json:"rows_read"`
	RowsChanged   int            `json:"rows_changed"`
	StocksChanged int            `json:"stocks_changed"`
	FieldChanges  map[string]int `json:"field_changes"`
	StockChanges  []stockChange  `json:"stock_changes"`
	Warnings      []string       `json:"warnings"`
	NextStep      string         `json:"next_step"`
}

type stockChange struct {
	StockCode string         `json:"stock_code"`
	Fields    map[string]int `json:"fields"`
}

type backfill struct {
	StockCode string
	Values    map[string]string
}

func main() {
	input := flag.String("input", "data/hkipo/allocation_ladder_results.tsv", "allocation ladder TSV path")
	backfillPath := flag.String("backfill", "data/hkipo/allocation_feature_backfill_template.tsv", "filled backfill TSV path")
	output := flag.String("output", "data/hkipo/allocation_ladder_results.backfilled.tsv", "output TSV path when --apply is set")
	jsonOut := flag.String("json", "data/hkipo/allocation_feature_backfill_apply_preview.json", "preview JSON output")
	mdOut := flag.String("md", "data/hkipo/allocation_feature_backfill_apply_preview.md", "preview markdown output")
	apply := flag.Bool("apply", false, "write updated TSV to --output; default is preview only")
	flag.Parse()

	rep, records, err := run(*input, *backfillPath, *output, *apply)
	if err != nil {
		fmt.Fprintf(os.Stderr, "apply allocation feature backfill: %v\n", err)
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
	if *apply {
		if err := writeTSV(*output, records); err != nil {
			fmt.Fprintf(os.Stderr, "write output tsv: %v\n", err)
			os.Exit(1)
		}
	}
	fmt.Printf("allocation_feature_backfill_apply apply=%t rows_changed=%d stocks_changed=%d warnings=%d\n", rep.Apply, rep.RowsChanged, rep.StocksChanged, len(rep.Warnings))
	fmt.Printf("wrote %s\nwrote %s\n", *jsonOut, *mdOut)
	if *apply {
		fmt.Printf("wrote %s\n", *output)
	}
}

func run(inputPath, backfillPath, outputPath string, apply bool) (report, [][]string, error) {
	backfills, warnings, err := loadBackfills(backfillPath)
	if err != nil {
		return report{}, nil, err
	}
	records, header, err := readTSV(inputPath)
	if err != nil {
		return report{}, nil, err
	}
	index := map[string]int{}
	for i, col := range header {
		index[strings.TrimSpace(col)] = i
	}
	required := []string{"stock_code", "margin_subscription_multiple", "final_public_offer_shares", "pool_public_offer_shares", "public_final_pct"}
	for _, col := range required {
		if _, ok := index[col]; !ok {
			return report{}, nil, fmt.Errorf("input TSV missing column %s", col)
		}
	}
	rep := report{GeneratedAt: time.Now().UTC(), InputPath: inputPath, BackfillPath: backfillPath, OutputPath: outputPath, Apply: apply, FieldChanges: map[string]int{}, Warnings: warnings}
	stockFields := map[string]map[string]int{}
	for rowIdx := 1; rowIdx < len(records); rowIdx++ {
		rec := records[rowIdx]
		rep.RowsRead++
		code := strings.ToUpper(strings.TrimSpace(cell(rec, index["stock_code"])))
		bf, ok := backfills[code]
		if !ok {
			continue
		}
		rowChanged := false
		for field, value := range bf.Values {
			col, ok := index[field]
			if !ok || strings.TrimSpace(value) == "" {
				continue
			}
			current := strings.TrimSpace(cell(rec, col))
			if current != "" && current != "0" {
				if normalizeNumber(current) != normalizeNumber(value) {
					rep.Warnings = append(rep.Warnings, fmt.Sprintf("%s row %d field %s already has %q, skip fill %q", code, rowIdx+1, field, current, value))
				}
				continue
			}
			rec[col] = value
			records[rowIdx] = rec
			rowChanged = true
			rep.FieldChanges[field]++
			if stockFields[code] == nil {
				stockFields[code] = map[string]int{}
			}
			stockFields[code][field]++
		}
		if rowChanged {
			rep.RowsChanged++
		}
	}
	stocks := make([]string, 0, len(stockFields))
	for code := range stockFields {
		stocks = append(stocks, code)
	}
	sort.Strings(stocks)
	for _, code := range stocks {
		rep.StockChanges = append(rep.StockChanges, stockChange{StockCode: code, Fields: stockFields[code]})
	}
	rep.StocksChanged = len(rep.StockChanges)
	if apply {
		rep.NextStep = "run audit_allocation_feature_backfill and evaluate_allocation_alpha against the output TSV before replacing production data"
	} else {
		rep.NextStep = "preview only; review warnings and rerun with --apply to write the output TSV"
	}
	return rep, records, nil
}

func loadBackfills(path string) (map[string]backfill, []string, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, nil, err
	}
	defer f.Close()
	r := csv.NewReader(f)
	r.Comma = '\t'
	r.FieldsPerRecord = -1
	records, err := r.ReadAll()
	if err != nil {
		return nil, nil, err
	}
	if len(records) == 0 {
		return map[string]backfill{}, nil, nil
	}
	idx := map[string]int{}
	for i, col := range records[0] {
		idx[strings.TrimSpace(col)] = i
	}
	out := map[string]backfill{}
	warnings := []string{}
	mappings := map[string]string{
		"fill_margin_subscription_multiple": "margin_subscription_multiple",
		"fill_final_public_offer_shares":    "final_public_offer_shares",
		"fill_pool_public_offer_shares":     "pool_public_offer_shares",
		"fill_public_final_pct":             "public_final_pct",
	}
	for row := 1; row < len(records); row++ {
		rec := records[row]
		code := strings.ToUpper(strings.TrimSpace(value(rec, idx, "stock_code")))
		if code == "" {
			continue
		}
		bf := out[code]
		bf.StockCode = code
		if bf.Values == nil {
			bf.Values = map[string]string{}
		}
		for fillCol, target := range mappings {
			v := strings.TrimSpace(value(rec, idx, fillCol))
			if v == "" {
				continue
			}
			if _, err := strconv.ParseFloat(v, 64); err != nil {
				warnings = append(warnings, fmt.Sprintf("%s invalid %s=%q", code, fillCol, v))
				continue
			}
			bf.Values[target] = v
		}
		out[code] = bf
	}
	return out, warnings, nil
}

func readTSV(path string) ([][]string, []string, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, nil, err
	}
	defer f.Close()
	r := csv.NewReader(f)
	r.Comma = '\t'
	r.FieldsPerRecord = -1
	records, err := r.ReadAll()
	if err != nil {
		return nil, nil, err
	}
	if len(records) == 0 {
		return nil, nil, fmt.Errorf("empty TSV")
	}
	return records, records[0], nil
}

func writeTSV(path string, records [][]string) error {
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
	if err := w.WriteAll(records); err != nil {
		return err
	}
	w.Flush()
	return w.Error()
}

func cell(rec []string, idx int) string {
	if idx < 0 || idx >= len(rec) {
		return ""
	}
	return rec[idx]
}

func value(rec []string, idx map[string]int, col string) string {
	i, ok := idx[col]
	if !ok || i >= len(rec) {
		return ""
	}
	return rec[i]
}

func normalizeNumber(v string) string {
	f, err := strconv.ParseFloat(strings.TrimSpace(v), 64)
	if err != nil {
		return strings.TrimSpace(v)
	}
	return strconv.FormatFloat(f, 'g', 12, 64)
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

func renderMarkdown(rep report) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HKIPO Allocation Feature Backfill Apply Preview\n\n")
	fmt.Fprintf(&b, "- apply: `%t`\n- rows_read: `%d`\n- rows_changed: `%d`\n- stocks_changed: `%d`\n- next_step: `%s`\n\n", rep.Apply, rep.RowsRead, rep.RowsChanged, rep.StocksChanged, rep.NextStep)
	fmt.Fprintf(&b, "## Field Changes\n\n")
	if len(rep.FieldChanges) == 0 {
		fmt.Fprintf(&b, "- none\n")
	} else {
		fields := make([]string, 0, len(rep.FieldChanges))
		for field := range rep.FieldChanges {
			fields = append(fields, field)
		}
		sort.Strings(fields)
		for _, field := range fields {
			fmt.Fprintf(&b, "- %s: %d\n", field, rep.FieldChanges[field])
		}
	}
	fmt.Fprintf(&b, "\n## Stock Changes\n\n| stock | fields |\n|---|---|\n")
	for _, s := range rep.StockChanges {
		parts := make([]string, 0, len(s.Fields))
		for field, n := range s.Fields {
			parts = append(parts, fmt.Sprintf("%s=%d", field, n))
		}
		sort.Strings(parts)
		fmt.Fprintf(&b, "| %s | %s |\n", s.StockCode, strings.Join(parts, ", "))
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
