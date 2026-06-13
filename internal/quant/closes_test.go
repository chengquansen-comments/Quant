package quant

import (
	"reflect"
	"testing"
)

func TestExtractPriceBarsDropsVolume(t *testing.T) {
	a := []Bar{{
		OpenTime: 1,
		Open:     100,
		High:     110,
		Low:      90,
		Close:    105,
		Volume:   1,
	}}
	b := []Bar{{
		OpenTime: 1,
		Open:     100,
		High:     110,
		Low:      90,
		Close:    105,
		Volume:   999_999,
	}}

	if !reflect.DeepEqual(ExtractPriceBars(a), ExtractPriceBars(b)) {
		t.Fatal("volume-only changes must not affect stripped price bars")
	}
	want := []PriceBar{{OpenTime: 1, Open: 100, High: 110, Low: 90, Close: 105}}
	if got := ExtractPriceBars(a); !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected stripped bars: %#v", got)
	}
}
