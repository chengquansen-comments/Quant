package trendvol

import "testing"

func TestClampConfigRepairsBoundsAndStructure(t *testing.T) {
	config := ClampConfig(Config{
		FastN:           500,
		SlowN:           10,
		VolShortN:       300,
		VolLongN:        2,
		MaxWeightCap:    0.20,
		CrashWeightCap:  0.50,
		MaxWeightStep:   0.90,
		RebalanceBand:   0.90,
		SigmaFloor:      9,
		SigmaTarget:     -1,
		SigmoidK:        0,
		VolRatioCut:     0,
		TrendActivation: 9,
	})

	if config.SlowN <= config.FastN {
		t.Fatalf("expected slow_n > fast_n, got fast=%d slow=%d", config.FastN, config.SlowN)
	}
	if config.VolLongN <= config.VolShortN {
		t.Fatalf("expected vol_long_n > vol_short_n, got short=%d long=%d", config.VolShortN, config.VolLongN)
	}
	if config.CrashWeightCap > config.MaxWeightCap {
		t.Fatalf("expected crash cap <= max cap")
	}
	if config.MaxWeightStep > config.MaxWeightCap {
		t.Fatalf("expected max step <= max cap")
	}
	if config.RebalanceBand > config.MaxWeightStep {
		t.Fatalf("expected rebalance band <= max step")
	}
	if config.SigmaFloor != configFloatBounds.SigmaFloor.Max {
		t.Fatalf("expected sigma floor clamped to max, got %.6f", config.SigmaFloor)
	}
	if config.SigmaTarget != configFloatBounds.SigmaTarget.Min {
		t.Fatalf("expected sigma target clamped to min, got %.6f", config.SigmaTarget)
	}
}
