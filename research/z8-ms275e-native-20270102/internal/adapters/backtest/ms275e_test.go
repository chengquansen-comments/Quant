package backtest

import (
	"encoding/binary"
	"math"
	"testing"
)

func TestMS275EMakerAndLots(t *testing.T) {
	q := QuoteWindow{Begin: 5, Price: 10, Buy: true, Lot: 1, Remaining: 3, Participation: .01}
	for _, v := range []float64{10, 8, 400, 0, 9, 8, 249, 100, 8, 7, 400, 0} {
		q.Bars = binary.LittleEndian.AppendUint64(q.Bars, math.Float64bits(v))
	}
	fills, err := Match275(q)
	if err != nil || len(fills) != 2 || fills[0].Qty != 1 || fills[1].Qty != 2 || fills[0].Minute != 8 || fills[1].Minute != 9 {
		t.Fatal(err, fills)
	}
	q.Bars = q.Bars[:1]
	if _, err = Match275(q); err == nil {
		t.Fatal("invalid tape")
	}
}
func TestMS275ECalendarAndFees(t *testing.T) {
	a := account275{fee: .001, decisions: []string{"2021-05-03"}}
	_, err := a.settle(Settlement{Day: "2021-05-03", Common: true, Proxy: true})
	if err != nil {
		t.Fatal(err)
	}
	a.fills = []Execution{{Minute: 0, Leg: 0, Qty: 2, Price: 5}}
	px := [4]float64{6, 1, 1, 1}
	x, err := a.settle(Settlement{Day: "2021-05-04", Common: true, End: 1, Mark: px, Start: px, Lot: [4]float64{1, 1, 1, 1},
		Funding: []Funding{{At: 0, Unit: [4]float64{.1}}}, Semi: &Subscription{Capital: fixed, Multiplier: 1, Factors: [3]float64{1, 1, 1}, Before: [3]float64{.5}, Debit: .1}, Third: &ThirdSettlement{Legs: []ThirdLeg{{}}, ResizeFee: 900}})
	if err != nil || math.Abs(x.Crypto-1.79) > 1e-10 || math.Abs(x.Semi+3.75) > 1e-10 || x.Third != 0 {
		t.Fatal(err, x)
	}
	if _, err = a.settle(Settlement{Day: "2021-05-06"}); err == nil {
		t.Fatal("gap")
	}
}
