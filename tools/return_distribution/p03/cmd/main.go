package main

import (
	"encoding/json"
	"os"
	"quantsaas/internal/saas/p03lab"
)

func main() {
	var in struct {
		Start   int
		Tape    []p03lab.Session
		Configs []p03lab.Config
	}
	if err := json.NewDecoder(os.Stdin).Decode(&in); err != nil {
		panic(err)
	}
	enc := json.NewEncoder(os.Stdout)
	for _, c := range in.Configs {
		r := p03lab.Run(c, in.Tape, in.Start)
		if err := enc.Encode(r); err != nil {
			panic(err)
		}
		if (c.Mode == "forecast" || c.Mode == "confirm") && (c.Scenario == "main" || c.Scenario == "stress") && r.Status == "ok" {
			if err := enc.Encode(p03lab.Match(r, in.Tape, in.Start)); err != nil {
				panic(err)
			}
		}
	}
}
