//go:build ignore

// Run explicitly with go run probe.go from the Quant checkout containing FactorHub.
package main

import (
	"encoding/json"
	"fmt"
	"os"
	"time"

	"quantsaas/internal/quant/factorhub"
)

type request struct {
	Days    []string             `json:"days"`
	Assets  []string             `json:"assets"`
	Prices  map[string][]float64 `json:"prices"`
	Factors []factorhub.Spec     `json:"factors"`
}

func run() error {
	var in request
	if err := json.NewDecoder(os.Stdin).Decode(&in); err != nil {
		return err
	}
	if len(in.Assets) != 3 || len(in.Days) == 0 {
		return fmt.Errorf("expected three assets and a daily calendar")
	}
	panel := factorhub.Panel{Frequency: "1d", PeriodsPerYear: 365.25, Bars: make(map[string][]factorhub.Bar)}
	for _, asset := range in.Assets {
		if len(in.Prices[asset]) != len(in.Days) {
			return fmt.Errorf("incomplete panel for %s", asset)
		}
	}
	var prev time.Time
	for i, day := range in.Days {
		d, err := time.Parse(time.DateOnly, day)
		if err != nil || (i > 0 && d.Sub(prev) != 24*time.Hour) {
			return fmt.Errorf("invalid day %s", day)
		}
		prev = d
		closeTime := d.Add(20 * time.Hour).UnixMilli()
		panel.Sessions = append(panel.Sessions, factorhub.Session{Day: day, CloseAt: closeTime, DecisionAt: closeTime})
		for _, asset := range in.Assets {
			price := in.Prices[asset][i]
			if price <= 0 {
				return fmt.Errorf("invalid price %s %s", day, asset)
			}
			panel.Bars[asset] = append(panel.Bars[asset], factorhub.Bar{Close: price, AvailableAt: closeTime})
		}
	}
	weights := []float64{1.0 / 3, 1.0 / 3, 1.0 / 3}
	results, err := factorhub.Compute(panel, in.Assets, in.Assets[0], weights, in.Factors, nil, 0)
	if err != nil {
		return err
	}
	out := make(map[string][]*float64)
	for _, series := range results {
		key := series.ID + "/" + series.Asset
		for _, v := range series.Values {
			out[key] = append(out[key], factorhub.Null(v))
		}
	}
	return json.NewEncoder(os.Stdout).Encode(out)
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
