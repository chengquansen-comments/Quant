package main

import (
	"encoding/json"
	"io"
	"os"
	svc "quantsaas/internal/saas/reviewobserver"
)

func main() {
	var r svc.Request
	d := json.NewDecoder(io.LimitReader(os.Stdin, 8<<20))
	d.DisallowUnknownFields()
	if d.Decode(&r) != nil || d.Decode(new(any)) != io.EOF {
		os.Exit(2)
	}
	p, e := svc.Rehearse(r)
	if e != nil {
		os.Exit(3)
	}
	if json.NewEncoder(os.Stdout).Encode(p) != nil {
		os.Exit(4)
	}
}
