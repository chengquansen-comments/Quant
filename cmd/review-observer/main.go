package main

import (
	"encoding/json"
	"io"
	"os"
	svc "quantsaas/internal/saas/reviewobserver"
	"time"
)

func main() {
	var r svc.Request
	decoder := json.NewDecoder(io.LimitReader(os.Stdin, 8<<20))
	decoder.DisallowUnknownFields()
	if decoder.Decode(&r) != nil || decoder.Decode(new(any)) != io.EOF {
		os.Exit(2)
	}
	result, err := svc.Audit(r, time.Now())
	if err != nil {
		os.Exit(3)
	}
	if json.NewEncoder(os.Stdout).Encode(result) != nil {
		os.Exit(4)
	}
}
