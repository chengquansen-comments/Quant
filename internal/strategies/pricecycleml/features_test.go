package pricecycleml

import (
	"math"
	"reflect"
	"testing"

	"quantsaas/internal/quant"
)

func TestBuildFeatureSeriesDoesNotLookAhead(t *testing.T) {
	bars := testPriceBars(430)
	baseline := BuildFeatureSeries(bars, DefaultConfig())

	mutated := append([]quant.PriceBar(nil), bars...)
	mutated[425].Open *= 4
	mutated[425].High *= 5
	mutated[425].Low *= 3
	mutated[425].Close *= 4.5
	got := BuildFeatureSeries(mutated, DefaultConfig())

	for i := 0; i < 425; i++ {
		if !reflect.DeepEqual(baseline[i], got[i]) {
			t.Fatalf("feature at index %d changed after mutating a future bar", i)
		}
	}
}

func testPriceBars(n int) []quant.PriceBar {
	start := dateMS(2020, 5, 11)
	out := make([]quant.PriceBar, 0, n)
	for i := 0; i < n; i++ {
		x := float64(i)
		close := 18_000 + x*38 + math.Sin(x/17)*650 + math.Cos(x/41)*260
		open := close * (1 + math.Sin(x/11)*0.004)
		high := math.Max(open, close) * (1.012 + math.Sin(x/23)*0.002)
		low := math.Min(open, close) * (0.988 - math.Cos(x/29)*0.002)
		out = append(out, quant.PriceBar{
			OpenTime: start + int64(i)*dayMillis,
			Open:     open,
			High:     high,
			Low:      low,
			Close:    close,
		})
	}
	return out
}

func testCloses(bars []quant.PriceBar) []float64 {
	out := make([]float64, 0, len(bars))
	for _, bar := range bars {
		out = append(out, bar.Close)
	}
	return out
}

func testTimestamps(bars []quant.PriceBar) []int64 {
	out := make([]int64, 0, len(bars))
	for _, bar := range bars {
		out = append(out, bar.OpenTime)
	}
	return out
}
