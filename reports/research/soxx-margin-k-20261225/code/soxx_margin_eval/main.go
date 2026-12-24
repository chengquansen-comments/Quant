// Offline vector of unconnected SOXX shadow accounts. Reads one little-endian batch.
package main

import (
	"encoding/binary"
	"math"
	"os"
	"sync"
)

type bar struct {
	OpenRatio, CloseRatio, LowRatio, Interest, PriorChange float64
}

type input struct {
	Days, Pairs uint32
	Fee, Cap    float64
}
type pair struct{ Up, Down float64 }
type result struct{ End, Drawdown, Ruin, Flat, PeakOpen, LowRatio float64 }

func simulate(series []bar, p pair, fee, ceiling float64, onlyBuy bool) result {
	// Inventory in dollars at the last close. Interest is paid on yesterday's debt.
	cash, value := 0., 1.
	peak := 1.
	out := result{End: 1., PeakOpen: 1., LowRatio: 1.}
	for i, b := range series {
		if value == 0 {
			break
		}
		prev := cash + value
		if cash < 0 {
			cash *= 1 + b.Interest
		}
		old := value * b.OpenRatio
		equity := old + cash
		if equity <= 0 {
			out.End, out.Drawdown, out.Ruin, out.LowRatio = 0, 1, float64(i+1), equity/prev
			break
		}
		k := p.Up
		if b.PriorChange < 0 {
			k = p.Down
		}
		req := -k * b.PriorChange * old
		room := ceiling*equity - old
		maximum := room / (1 + ceiling*fee)
		if room < 0 {
			if onlyBuy {
				maximum = 0
			} else {
				maximum = room / (1 - ceiling*fee)
			}
		}
		trade := math.Max(-old, math.Min(maximum, req))
		cash -= trade + fee*math.Abs(trade)
		invested := old + trade
		worst := cash + invested*b.LowRatio
		out.LowRatio = math.Min(out.LowRatio, worst/prev)
		if worst <= 0 {
			out.End, out.Drawdown, out.Ruin = 0, 1, float64(i+1)
			break
		}
		out.PeakOpen = math.Max(out.PeakOpen, invested/(invested+cash))
		value = invested * b.CloseRatio
		out.End = value + cash
		peak = math.Max(peak, out.End)
		out.Drawdown = math.Max(out.Drawdown, 1-out.End/peak)
		if value == 0 {
			out.Flat = float64(i + 1)
		}
	}
	return out
}

func main() {
	endian := binary.LittleEndian
	read := func(a any) {
		if err := binary.Read(os.Stdin, endian, a); err != nil {
			panic(err)
		}
	}
	var config input
	read(&config)
	if config.Days > 10000 || config.Pairs > 1000000 || config.Cap < 1 || config.Cap > 3 || config.Fee < 0 || config.Fee > .01 {
		panic("invalid research batch")
	}
	days := make([]bar, config.Days)
	pairs := make([]pair, config.Pairs)
	read(days)
	read(pairs)
	outcomes := make([][2]result, len(pairs))
	var wg sync.WaitGroup
	const workers = 2
	for j := 0; j < workers; j++ {
		wg.Add(1)
		go func(j int) {
			defer wg.Done()
			for i := j; i < len(pairs); i += workers {
				outcomes[i][0] = simulate(days, pairs[i], config.Fee, config.Cap, false)
				outcomes[i][1] = simulate(days, pairs[i], config.Fee, config.Cap, true)
			}
		}(j)
	}
	wg.Wait()
	if err := binary.Write(os.Stdout, endian, outcomes); err != nil {
		panic(err)
	}
}
