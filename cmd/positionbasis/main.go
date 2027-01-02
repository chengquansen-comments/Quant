// Command positionbasis projects a verified sizing frame. It has no trading path.
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"os"

	"quantsaas/internal/quant/positionbasis"
)

func main() {
	var req struct {
		Selection positionbasis.Selection `json:"selection"`
		Frame     positionbasis.Frame     `json:"frame"`
	}
	dec := json.NewDecoder(io.LimitReader(os.Stdin, 4<<20))
	dec.DisallowUnknownFields()
	if dec.Decode(&req) != nil || dec.Decode(&struct{}{}) != io.EOF {
		fmt.Fprintln(os.Stderr, "试算请求格式无效")
		os.Exit(2)
	}
	result, err := positionbasis.Calculate(req.Frame, req.Selection)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	if err := json.NewEncoder(os.Stdout).Encode(result); err != nil {
		os.Exit(1)
	}
}
