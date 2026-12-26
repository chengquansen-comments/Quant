// Run an immutable cross-section through the same P04 SaaS sizing and P03 ledger.
package main

import (
	"encoding/json"
	"math"
	"os"
	p "quantsaas/internal/saas/p03lab"
	q "quantsaas/internal/saas/p04lab"
)

type Variant struct {
	p.Config
	Pool string
}
type Input struct {
	Tape    []p.Session
	Signals [][]q.Opportunity
	Configs []Variant
	BNB     int
}

func selectPool(in *Input, pool string) [][]q.Opportunity {
	rows := make([][]q.Opportunity, len(in.Signals))
	for t, current := range in.Signals {
		rows[t] = make([]q.Opportunity, len(current))
		for j, x := range current {
			if j >= 3 && (pool == "core" || (pool == "four" && j != in.BNB)) {
				continue
			}
			if pool == "scaled" && x.DailyVol > 0 {
				x.Fast /= x.DailyVol
			}
			rows[t][j] = x
		}
	}
	return rows
}

func match(in *Input, r p.Result) p.Result {
	tape := make([]p.Session, len(in.Tape))
	for t, bar := range in.Tape {
		tape[t] = p.Session{Day: bar.Day, Quotes: bar.Quotes, Scores: make([]p.Signal, 3)}
		if t == 0 {
			continue
		}
		side := math.Copysign(1, r.Rows[t-1].Nominal)
		for j := 0; j < 3; j++ {
			tape[t].Scores[j].Trend = side * math.Exp(side*in.Signals[t][j].Fast)
		}
	}
	return p.Match(r, tape, 1)
}
func main() {
	var in Input
	if err := json.NewDecoder(os.Stdin).Decode(&in); err != nil {
		panic(err)
	}
	enc := json.NewEncoder(os.Stdout)
	pools := map[string][][]q.Opportunity{}
	for _, v := range in.Configs {
		c := v.Config
		risk := c.Scale
		c.Scale = 1
		if pools[v.Pool] == nil {
			pools[v.Pool] = selectPool(&in, v.Pool)
		}
		r := q.Run(in.Tape, pools[v.Pool], 1, c, risk)
		if err := enc.Encode(r); err != nil {
			panic(err)
		}
		if (v.Pool == "ten" || v.Pool == "scaled") && r.Status == "ok" && (c.Scenario == "main" || c.Scenario == "stress") {
			if err := enc.Encode(match(&in, r)); err != nil {
				panic(err)
			}
		}
	}
}
