package main

import (
	"encoding/json"
	"os"
	p "quantsaas/internal/saas/p03lab"
	q "quantsaas/internal/saas/p04lab"
)

func main() {
	var in struct {
		Start   int
		Tape    []p.Session
		Signals [][]q.Opportunity
		Configs []p.Config
	}
	if err := json.NewDecoder(os.Stdin).Decode(&in); err != nil {
		panic(err)
	}
	enc := json.NewEncoder(os.Stdout)
	for _, c := range in.Configs {
		risk := c.Scale
		c.Scale = 1
		r := q.Run(in.Tape, in.Signals, in.Start, c, risk)
		if err := enc.Encode(r); err != nil {
			panic(err)
		}
		if c.Mode == "filter" && r.Status == "ok" && (c.Scenario == "main" || c.Scenario == "stress") {
			if err := enc.Encode(p.Match(r, in.Tape, in.Start)); err != nil {
				panic(err)
			}
		}
	}
}
