// Historical eligibility check, not a trading rule. Reject a path at the first
// observable leverage excess, without changing the position using the day's low.
package main

import (
	"encoding/binary"
	"math"
	"os"
	"sync"
)

type bar struct{ Gap, Day, Floor, Funding, Signal float64 }
type pair struct{ Up, Down float64 }
type header struct {
	N, M       uint32
	Fee, Limit float64
}
type summary struct{ Final, DD, Breach, Exit, Peak, Stress float64 }

func evaluate(data []bar, p pair, fee, L float64) summary {
	cash, position, peak := 0., 1., 1.
	out := summary{Final: 1, Peak: 1, Stress: 1}
	for j, b := range data {
		if position == 0 {
			break
		}
		last := position + cash
		if cash < 0 {
			cash *= 1 + b.Funding
		}
		opening := position * b.Gap
		net := opening + cash
		if net <= 0 || opening > (L+1e-9)*net {
			return summary{Breach: float64(j + 1)}
		}
		k := p.Up
		if b.Signal < 0 {
			k = p.Down
		}
		order := math.Max(-opening, -k*b.Signal*opening)
		maxBuy := math.Max(0., (L*net-opening)/(1+L*fee))
		order = math.Min(maxBuy, order)
		cash -= order + fee*math.Abs(order)
		after := opening + order
		floor := after * b.Floor
		equity := floor + cash
		if equity <= 0 || floor > (L+1e-9)*equity || after > (L+1e-9)*(after+cash) {
			return summary{Breach: float64(j + 1)}
		}
		out.Stress = math.Min(out.Stress, equity/last)
		out.Peak = math.Max(out.Peak, math.Max(opening/net, floor/equity))
		position = after * b.Day
		out.Final = position + cash
		peak = math.Max(peak, out.Final)
		out.DD = math.Max(out.DD, 1-out.Final/peak)
		if position == 0 {
			out.Exit = float64(j + 1)
		}
	}
	return out
}
func main() {
	e := binary.LittleEndian
	read := func(v any) {
		if err := binary.Read(os.Stdin, e, v); err != nil {
			panic(err)
		}
	}
	var h header
	read(&h)
	if h.N > 10000 || h.M > 1000000 || h.Limit != 3 {
		panic("invalid batch")
	}
	series := make([]bar, h.N)
	pairs := make([]pair, h.M)
	read(series)
	read(pairs)
	results := make([]summary, h.M)
	var syncer sync.WaitGroup
	for part := 0; part < 2; part++ {
		syncer.Add(1)
		go func(first int) {
			defer syncer.Done()
			for i := first; i < len(results); i += 2 {
				results[i] = evaluate(series, pairs[i], h.Fee, h.Limit)
			}
		}(part)
	}
	syncer.Wait()
	if err := binary.Write(os.Stdout, e, results); err != nil {
		panic(err)
	}
}
