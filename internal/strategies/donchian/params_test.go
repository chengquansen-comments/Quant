package donchian

import "testing"

func TestClampConfigRepairsBoundsAndStructure(t *testing.T) {
	config := ClampConfig(Config{
		EntryN:          5,
		ExitN:           500,
		ConfirmBars:     99,
		VolN:            1,
		CooldownBars:    99,
		SigmaFloor:      9,
		SigmaTarget:     -1,
		StrengthScale:   9,
		BaseWeight:      9,
		CashWeight:      9,
		MaxWeightCap:    0.20,
		RebalanceBand:   0.90,
		MaxWeightStep:   0.90,
		BreakoutBufferZ: 9,
	})

	if config.EntryN <= config.ExitN {
		t.Fatalf("expected entry_n > exit_n, got entry=%d exit=%d", config.EntryN, config.ExitN)
	}
	if config.ConfirmBars != configIntBounds.ConfirmBars.Max {
		t.Fatalf("expected confirm bars clamped to max, got %d", config.ConfirmBars)
	}
	if config.CooldownBars != configIntBounds.CooldownBars.Max {
		t.Fatalf("expected cooldown bars clamped to max, got %d", config.CooldownBars)
	}
	if config.BaseWeight > config.MaxWeightCap {
		t.Fatalf("expected base weight <= max cap")
	}
	if config.CashWeight > config.MaxWeightCap {
		t.Fatalf("expected cash weight <= max cap")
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
