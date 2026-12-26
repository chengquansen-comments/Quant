package main

import (
	"encoding/json"
	"os"
	p "quantsaas/internal/saas/p03lab"
	q "quantsaas/internal/saas/p04lab"
	r "quantsaas/internal/saas/p06lab"
)

func main() {
	var in struct {
		Tape    []p.Session
		Signals [][]q.Opportunity
		Configs []r.Plan
	}
	if err := json.NewDecoder(os.Stdin).Decode(&in); err != nil {
		panic(err)
	}
	enc := json.NewEncoder(os.Stdout)
	for _, plan := range in.Configs {
		if err := enc.Encode(r.Run(in.Tape, in.Signals, plan)); err != nil {
			panic(err)
		}
	}
}
