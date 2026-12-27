package main

import (
	"compress/gzip"
	"encoding/json"
	"os"
	p "quantsaas/internal/saas/p07lab"
)

func main() {
	raw, err := os.Open(os.Args[1])
	if err != nil {
		panic(err)
	}
	defer raw.Close()
	z, err := gzip.NewReader(raw)
	if err != nil {
		panic(err)
	}
	defer z.Close()
	var events []p.Event
	if err := json.NewDecoder(z).Decode(&events); err != nil {
		panic(err)
	}
	var specs []p.Spec
	if err := json.NewDecoder(os.Stdin).Decode(&specs); err != nil {
		panic(err)
	}
	writer := json.NewEncoder(os.Stdout)
	if err := p.Batches(events, specs, func(b p.Batch) error { return writer.Encode(b) }); err != nil {
		panic(err)
	}
}
