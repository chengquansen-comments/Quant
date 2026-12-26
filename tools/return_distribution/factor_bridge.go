//go:build quantlab

// Run by file name in the Lab checkout. Public audit of derived rows needs no Lab.
package main

import (
	"encoding/json"
	"fmt"
	"math"
	"os"

	"quantsaas/internal/quant/factorhub"
)

func main() {
	var req struct {
		Panel  factorhub.Panel
		Assets []string
		Specs  []factorhub.Spec
		Keys   []string
	}
	if err := json.NewDecoder(os.Stdin).Decode(&req); err != nil {
		panic(err)
	}
	if len(req.Keys) != len(req.Specs) || len(req.Assets) == 0 {
		panic("invalid keys/assets")
	}
	weights := make([]float64, len(req.Assets))
	weights[0] = 1 // required by the API, all requested factors are single-asset
	series, err := factorhub.Compute(req.Panel, req.Assets, req.Assets[0], weights, req.Specs, nil, 0)
	if err != nil {
		panic(err)
	}
	if len(series) != len(req.Keys)*len(req.Assets) {
		panic("incomplete factor panel")
	}
	out := map[string]map[string][]*float64{}
	for i, s := range series {
		key := req.Keys[i/len(req.Assets)]
		if out[s.Asset] == nil {
			out[s.Asset] = map[string][]*float64{}
		}
		if out[s.Asset][key] != nil {
			panic(fmt.Sprintf("duplicate %s %s", s.Asset, key))
		}
		column := make([]*float64, len(s.Values))
		for j, v := range s.Values {
			if !math.IsNaN(v) {
				column[j] = &s.Values[j]
			}
		}
		out[s.Asset][key] = column
	}
	if err := json.NewEncoder(os.Stdout).Encode(out); err != nil {
		panic(err)
	}
}
