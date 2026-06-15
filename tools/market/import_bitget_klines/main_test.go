package main

import "testing"

func TestDefaultImportYears(t *testing.T) {
	if defaultImportYears != 12 {
		t.Fatalf("expected default import window to be 12 years, got %d", defaultImportYears)
	}
}

func TestCandleDurationSupportsBTCResearchIntervals(t *testing.T) {
	tests := map[string]int64{
		"1h":    60 * 60 * 1000,
		"4h":    4 * 60 * 60 * 1000,
		"1day":  24 * 60 * 60 * 1000,
		"1Dutc": 24 * 60 * 60 * 1000,
	}
	for granularity, wantMS := range tests {
		got, err := candleDuration(granularity)
		if err != nil {
			t.Fatalf("candleDuration(%q): %v", granularity, err)
		}
		if got.Milliseconds() != wantMS {
			t.Fatalf("candleDuration(%q) = %dms, want %dms", granularity, got.Milliseconds(), wantMS)
		}
	}
}
