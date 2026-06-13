package cyclepivotma

import (
	"encoding/json"
	"math"
	"testing"
)

func TestDefaultConfigUsesMAExplorationSeed(t *testing.T) {
	config := DefaultConfig()

	assertInt(t, "TrendMAN", config.TrendMAN, 120)
	assertInt(t, "ExitMAN", config.ExitMAN, 320)
	assertInt(t, "ValueMAWeeks", config.ValueMAWeeks, 100)
	assertFloat(t, "MABottomDiscountZ", config.MABottomDiscountZ, 0.01)
	assertFloat(t, "MARecoveryZ", config.MARecoveryZ, 1.50)
	assertFloat(t, "MATopBreakZ", config.MATopBreakZ, 2.00)
}

func TestEncodeParamsUsesMAConfigKey(t *testing.T) {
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
		t.Fatal("MA params must not encode under the original cyclepivot config key")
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
