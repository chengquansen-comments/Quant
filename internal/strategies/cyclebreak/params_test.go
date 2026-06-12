package cyclebreak

import "testing"

func TestClampConfigRepairsBoundsAndStructure(t *testing.T) {
	config := ClampConfig(Config{
		CycleLengthDays: 1,
		TopCenterDay:    9999,
		BottomCenterDay: 9999,
		EntryN:          10,
		AddN:            5,
		ExitN:           200,
		FastEMAN:        300,
		SlowEMAN:        80,
		ProbeWeight:     0.9,
		TrendWeight:     0.1,
		MaxWeightCap:    0.4,
		RebalanceBand:   0.9,
		MaxWeightStep:   0.1,
	})

	if config.AddN < config.EntryN {
		t.Fatalf("expected add_n >= entry_n")
	}
	if config.EntryN <= config.ExitN {
		t.Fatalf("expected entry_n > exit_n")
	}
	if config.FastEMAN >= config.SlowEMAN {
		t.Fatalf("expected slow EMA > fast EMA")
	}
	if config.ProbeWeight > config.TrendWeight || config.TrendWeight > config.MaxWeightCap {
		t.Fatalf("unexpected weight structure: %+v", config)
	}
	if config.RebalanceBand > config.MaxWeightStep {
		t.Fatalf("expected rebalance band <= max step")
	}
}
