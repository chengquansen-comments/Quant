package main

import "testing"

func TestIsLiveSafeCandidateRejectsLabelSideDiagnostics(t *testing.T) {
	if isLiveSafeCandidate("exp_structural_curve_combo_v5") {
		t.Fatalf("exp_structural_curve_combo_v5 uses aligned-label diagnostics and must not be live-safe")
	}
	if !isLiveSafeCandidate("exp_live_safe_segment_residual_v8") {
		t.Fatalf("expected explicitly live-safe segment residual candidate to remain live-safe")
	}
}
