package cyclesig

import (
	"testing"
	"time"

	"quantsaas/internal/quant"
)

func TestCycleSnapshotClassifiesHistoricalWindows(t *testing.T) {
	config := DefaultCycleConfig()

	top := computeCycleSnapshot(time.Date(2017, 12, 17, 0, 0, 0, 0, time.UTC).UnixMilli(), config)
	if top.Phase != PhaseTopDistribution {
		t.Fatalf("expected top distribution phase, got %+v", top)
	}

	bottom := computeCycleSnapshot(time.Date(2018, 12, 15, 0, 0, 0, 0, time.UTC).UnixMilli(), config)
	if bottom.Phase != PhaseBottomAccumulation {
		t.Fatalf("expected bottom accumulation phase, got %+v", bottom)
	}
}

func TestCycleOverlayAdjustsSigbalanceRiskPosture(t *testing.T) {
	base := quant.DefaultSeedChromosome

	top := adjustChromosomeForCycle(base, CycleSnapshot{Phase: PhaseTopDistribution})
	if top.MicroReservePct <= base.MicroReservePct {
		t.Fatalf("top phase should raise reserve: base=%v top=%v", base.MicroReservePct, top.MicroReservePct)
	}
	if top.MacroBaseOrderPct >= base.MacroBaseOrderPct {
		t.Fatalf("top phase should reduce macro order pct: base=%v top=%v", base.MacroBaseOrderPct, top.MacroBaseOrderPct)
	}
	if top.ReleaseSoftCapPct <= base.ReleaseSoftCapPct {
		t.Fatalf("top phase should loosen soft release cap: base=%v top=%v", base.ReleaseSoftCapPct, top.ReleaseSoftCapPct)
	}

	bottom := adjustChromosomeForCycle(base, CycleSnapshot{Phase: PhaseBottomAccumulation})
	if bottom.MacroBaseOrderPct <= base.MacroBaseOrderPct {
		t.Fatalf("bottom phase should raise macro order pct: base=%v bottom=%v", base.MacroBaseOrderPct, bottom.MacroBaseOrderPct)
	}
	if bottom.MacroCadenceDays >= base.MacroCadenceDays {
		t.Fatalf("bottom phase should shorten cadence: base=%v bottom=%v", base.MacroCadenceDays, bottom.MacroCadenceDays)
	}
	if bottom.ReleaseSoftCapPct >= base.ReleaseSoftCapPct {
		t.Fatalf("bottom phase should suppress soft release: base=%v bottom=%v", base.ReleaseSoftCapPct, bottom.ReleaseSoftCapPct)
	}
}
