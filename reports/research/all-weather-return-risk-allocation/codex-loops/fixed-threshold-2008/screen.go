// Research-only batch evaluator. Inputs are the archived adjusted ETF indices.
package main

import (
	"encoding/binary"
	"math"
	"os"
	"strconv"
	"sync"
)

type Day struct{ C, O [7]float64 }
type Result struct{ End, DD, ES, Count float64 }

func must(e error) {
	if e != nil {
		panic(e)
	}
}
func tail(x []float64, n int) float64 {
	lo, hi := 0, len(x)-1
	for lo < hi {
		pivot := x[(lo+hi)/2]
		i, j := lo, hi
		for i <= j {
			for x[i] < pivot {
				i++
			}
			for x[j] > pivot {
				j--
			}
			if i <= j {
				x[i], x[j] = x[j], x[i]
				i++
				j--
			}
		}
		if n-1 <= j {
			hi = j
		} else if n-1 >= i {
			lo = i
		} else {
			break
		}
	}
	total := 0.
	for _, v := range x[:n] {
		total += v
	}
	return -total / float64(n)
}

func run(days []Day, weights []byte, gap float64, ret []float64) Result {
	var w [7]float64
	for i, z := range weights {
		w[i] = float64(z) / 100
	}
	var sh [6]float64
	cash, prev, peak, dd, cnt := 100000., 100000., 100000., 0., 0.
	pending := true
	const k = .001
	for t := 1; t < len(days); t++ {
		d := &days[t]
		p := &days[t-1]
		if pending {
			cash *= d.O[6] / p.C[6]
			var adds [6]float64
			sale, buy := 0., 0.
			for j := 0; j < 6; j++ {
				delta := prev*w[j]/p.C[j] - sh[j]
				if delta < 0 {
					sh[j] += delta
					sale -= delta * d.O[j]
				} else {
					adds[j] = delta
					buy += delta * d.O[j]
				}
			}
			limit := cash + sale*(1-2*k)
			if cash >= 2*k*sale {
				limit = (cash + sale) / (1 + 2*k)
			}
			ratio := 1.
			if buy > limit {
				ratio = limit / buy
			}
			for j := 0; j < 6; j++ {
				sh[j] += ratio * adds[j]
			}
			buy *= ratio
			cash = math.Max(0, cash+sale-buy-k*(sale+buy+math.Abs(sale-buy)))
			cash *= d.C[6] / d.O[6]
			cnt++
		} else {
			cash *= d.C[6] / p.C[6]
		}
		nav := cash
		var mv [6]float64
		for j := 0; j < 6; j++ {
			mv[j] = sh[j] * d.C[j]
			nav += mv[j]
		}
		ret[t-1] = nav/prev - 1
		prev = nav
		if nav > peak {
			peak = nav
		} else if 1-nav/peak > dd {
			dd = 1 - nav/peak
		}
		threshold := nav * gap
		pending = math.Abs(cash-w[6]*nav) >= threshold
		if !pending {
			for j := 0; j < 6; j++ {
				if math.Abs(mv[j]-w[j]*nav) >= threshold {
					pending = true
					break
				}
			}
		}
	}
	return Result{prev, dd, tail(ret, (len(ret)+19)/20), cnt - 1}
}
func main() {
	a := os.Args
	f, e := os.Open(a[1])
	must(e)
	days := make([]Day, 4655)
	must(binary.Read(f, binary.LittleEndian, days))
	must(f.Close())
	b, e := os.ReadFile(a[2])
	must(e)
	if len(b)%7 != 0 {
		panic("weight length")
	}
	g, e := strconv.Atoi(a[3])
	must(e)
	out := make([]Result, len(b)/7)
	var wg sync.WaitGroup
	const workers = 8
	for worker := 0; worker < workers; worker++ {
		wg.Add(1)
		go func(start int) {
			defer wg.Done()
			r := make([]float64, len(days)-1)
			for i := start; i < len(out); i += workers {
				out[i] = run(days, b[i*7:i*7+7], float64(g)/100, r)
			}
		}(worker)
	}
	wg.Wait()
	w, e := os.Create(a[4])
	must(e)
	must(binary.Write(w, binary.LittleEndian, out))
	must(w.Close())
}
