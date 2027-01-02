package strategyregistry

import (
	"context"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/ms275e"
	"testing"
)

func TestMS275EReadOnly(t *testing.T) {
	e, ok := Lookup("ms275e")
	if !ok || e.RunStep == nil || e.RunBacktest == nil || !e.Manifest.ResearchOnly || !e.Manifest.ShadowOnly || e.Manifest.IsSpot || e.Manifest.ProductionEnabled || e.NewEvolvable != nil {
		t.Fatal("gate")
	}
	if _, err := e.RunStep(quant.StrategyInput{}, e.DefaultParams()); err == nil {
		t.Fatal("missing frame")
	}
	if _, err := e.RunBacktest(context.Background(), []quant.Bar{{Close: 1}}, 0, e.DefaultParams()); err == nil {
		t.Fatal("spot bars")
	}
	s, _, err := RunMS275EEvent(ms275e.State{}, ms275e.Event{Phase: "basket", Day: "2021-10-06", Market: &ms275e.Market{}}, e.DefaultParams())
	if err != nil || s.Phase != "recall" {
		t.Fatal(err)
	}
}
