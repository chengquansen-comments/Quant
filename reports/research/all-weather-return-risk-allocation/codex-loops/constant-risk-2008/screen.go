//go:build ignore

// Numerical screening accelerator only. Recheck selected accounts in the archived Python adapter.
package main

import (
	"encoding/binary"
	"io"
	"math"
	"os"
	"runtime"
	"sync"
)

type vec [6]float64
type day struct {
	Open, Close         vec
	BillOpen, BillClose float64
}
type signal struct {
	Day int64
	Cov [6]vec
}

var panel []day
var schedule []signal
var cutoff int64

func dot(x, y *vec) float64 {
	return x[0]*y[0] + x[1]*y[1] + x[2]*y[2] + x[3]*y[3] + x[4]*y[4] + x[5]*y[5]
}
func solve(b *vec, c *[6]vec) vec {
	var x vec
	for i, v := range b {
		x[i] = math.Sqrt(v / c[i][i])
	}
	for step := 0; step < 400; step++ {
		delta := 0.
		for i, v := range b {
			if v == 0 {
				continue
			}
			a := c[i][i]
			z := dot(&x, &c[i]) - a*x[i]
			root := math.Sqrt(z*z + 4*a*v)
			q := 2 * v / (root + z)
			if z < 0 {
				q = (root - z) / (2 * a)
			}
			delta = math.Max(delta, math.Abs(x[i]-q)/q)
			x[i] = q
		}
		if delta < 1e-10 {
			sum := 0.
			for _, v := range x {
				sum += v
			}
			for i := range x {
				x[i] /= sum
			}
			return x
		}
	}
	panic("risk solver failed")
}
func tail(r []float64) float64 {
	// Partition the worst ceil(5% n) observations.
	n := (len(r) + 19) / 20
	lo, hi := 0, len(r)-1
	for lo < hi {
		i, j := lo, hi
		v := r[(lo+hi)/2]
		for i <= j {
			for r[i] < v {
				i++
			}
			for r[j] > v {
				j--
			}
			if i <= j {
				r[i], r[j] = r[j], r[i]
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
	t := 0.
	for _, v := range r[:n] {
		t -= v
	}
	return t / float64(n)
}
func evaluate(b *vec, r []float64) (out vec) {
	const k = .001
	var shares vec
	cash, nav, peak, dd := 1e5, 1e5, 1e5, 0.
	j := 0
	for i := 1; i < len(panel); i++ {
		prev, d := &panel[i-1], &panel[i]
		cash *= d.BillOpen / prev.BillClose
		if j < len(schedule) && int64(i) == schedule[j].Day {
			w := solve(b, &schedule[j].Cov)
			j++
			sale, buy := 0., 0.
			var delta vec
			for l, v := range w {
				q := nav*v/prev.Close[l] - shares[l]
				delta[l] = q
				if q < 0 {
					sale -= q * d.Open[l]
				} else {
					buy += q * d.Open[l]
				}
			}
			limit := (cash + sale) / (1. + 2*k)
			if cash < 2*k*sale {
				limit = cash + sale*(1.-2*k)
			}
			ratio := 1.
			if buy > limit {
				ratio = limit / buy
			}
			for l, q := range delta {
				if q > 0 {
					q *= ratio
				}
				shares[l] += q
			}
			buy *= ratio
			cash = math.Max(0., cash+sale-buy-k*(sale+buy+math.Abs(sale-buy)))
		}
		cash *= d.BillClose / d.BillOpen
		old := nav
		nav = cash + dot(&shares, &d.Close)
		r[i-1] = nav/old - 1
		peak = math.Max(peak, nav)
		dd = math.Max(dd, 1.-nav/peak)
		if int64(i) == cutoff {
			out[3] = nav
			out[4] = dd
			out[5] = tail(r[:i])
		}
	}
	out[0] = nav
	out[1] = dd
	out[2] = tail(r)
	return
}
func read(r io.Reader, v any) {
	if err := binary.Read(r, binary.LittleEndian, v); err != nil {
		panic(err)
	}
}
func main() {
	var n, p, q int64
	read(os.Stdin, &n)
	read(os.Stdin, &p)
	read(os.Stdin, &q)
	read(os.Stdin, &cutoff)
	panel = make([]day, p)
	schedule = make([]signal, q)
	read(os.Stdin, panel)
	read(os.Stdin, schedule)
	bs := make([]vec, n)
	read(os.Stdin, bs)
	result := make([]vec, n)
	tasks := make(chan int, 256)
	var wg sync.WaitGroup
	for i := 0; i < min(runtime.NumCPU(), 8); i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			r := make([]float64, len(panel)-1)
			for j := range tasks {
				result[j] = evaluate(&bs[j], r)
			}
		}()
	}
	for i := range bs {
		tasks <- i
	}
	close(tasks)
	wg.Wait()
	if err := binary.Write(os.Stdout, binary.LittleEndian, result); err != nil {
		panic(err)
	}
}
