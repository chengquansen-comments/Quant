package pricecycleml

import (
	"encoding/json"
	"testing"
)

func TestEncodeParamsUsesPriceCycleConfigKey(t *testing.T) {
	raw, err := EncodeParams(DefaultParams())
	if err != nil {
		t.Fatalf("EncodeParams: %v", err)
	}
	var payload map[string]any
	if err := json.Unmarshal(raw, &payload); err != nil {
		t.Fatalf("decode payload: %v", err)
	}
	if _, ok := payload[strategyConfigKey]; !ok {
		t.Fatalf("expected config key %q in payload: %v", strategyConfigKey, payload)
	}
	if _, ok := payload["cyclepivot_btc_spot_config"]; ok {
		t.Fatal("pricecycleml params must not encode under the original cyclepivot config key")
	}
}
