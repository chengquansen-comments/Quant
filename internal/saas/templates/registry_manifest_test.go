package templates

import "testing"

func TestBuiltinTemplatesExposeLaunchMetadata(t *testing.T) {
	seen := make(map[string]struct{})
	for _, manifest := range BuiltinManifests() {
		if manifest.StrategyID == "" {
			t.Fatalf("builtin manifest has empty strategy id: %+v", manifest)
		}
		if _, ok := seen[manifest.StrategyID]; ok {
			t.Fatalf("duplicate builtin strategy id %s", manifest.StrategyID)
		}
		seen[manifest.StrategyID] = struct{}{}

		if manifest.Name == "" || manifest.Version == "" || manifest.Description == "" {
			t.Fatalf("builtin manifest %s must include name, version, and description", manifest.StrategyID)
		}
		if manifest.Title == "" || manifest.Color == "" || manifest.Exchange == "" || len(manifest.Pairs) == 0 {
			t.Fatalf("builtin manifest %s must include frontend metadata", manifest.StrategyID)
		}
		if manifest.IsSpot && len(manifest.DataIntervals) == 0 {
			t.Fatalf("spot builtin manifest %s must include data_intervals", manifest.StrategyID)
		}
		if manifest.SupportsEvolution && manifest.StrategyConfigKey == "" {
			t.Fatalf("evolvable manifest %s must include config_key", manifest.StrategyID)
		}
	}
}
