package cyclepivotalpha

import (
	"encoding/json"
	"math"
	"testing"
)

func TestDefaultConfigUsesAlphaMicroTuning(t *testing.T) {
	config := DefaultConfig()

	assertInt(t, "TopExitN", config.TopExitN, 55)
	assertFloat(t, "TopDrawdownPct", config.TopDrawdownPct, 0.27)
	assertFloat(t, "FloatWeaknessZ", config.FloatWeaknessZ, 0.40)
	assertFloat(t, "HoldWeight", config.HoldWeight, 0.805)
	assertFloat(t, "BottomProbeWeight", config.BottomProbeWeight, 0.40)
	assertFloat(t, "BottomConfirmWeight", config.BottomConfirmWeight, 0.98)
	assertFloat(t, "TopEscapeWeight", config.TopEscapeWeight, 0.10)
	assertFloat(t, "FloatOverlayWeight", config.FloatOverlayWeight, 0.10)
}

func TestEncodeParamsUsesAlphaConfigKey(t *testing.T) {
	raw, err := EncodeParams(DefaultParams())
	if err != nil {
		t.Fatalf("EncodeParams: %v", err)
	}

	var payload map[string]json.RawMessage
	if err := json.Unmarshal(raw, &payload); err != nil {
		t.Fatalf("unmarshal encoded params: %v", err)
	}
	if _, ok := payload[strategyConfigKey]; !ok {
		t.Fatalf("expected encoded params to include %q, got keys %#v", strategyConfigKey, payload)
	}
	if _, ok := payload["cyclepivot_btc_spot_config"]; ok {
		t.Fatal("alpha params must not encode under the original cyclepivot config key")
	}
}

func assertInt(t *testing.T, name string, got, want int) {
	t.Helper()
	if got != want {
		t.Fatalf("%s got %d, want %d", name, got, want)
	}
}

func assertFloat(t *testing.T, name string, got, want float64) {
	t.Helper()
	if math.Abs(got-want) > 1e-9 {
		t.Fatalf("%s got %.12f, want %.12f", name, got, want)
	}
}
