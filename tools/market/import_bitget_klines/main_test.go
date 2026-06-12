package main

import "testing"

func TestDefaultImportYears(t *testing.T) {
	if defaultImportYears != 12 {
		t.Fatalf("expected default import window to be 12 years, got %d", defaultImportYears)
	}
}
