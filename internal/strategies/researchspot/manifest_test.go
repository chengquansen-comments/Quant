package researchspot

import "testing"

func TestManifestsAreUniqueSpotTemplates(t *testing.T) {
	seen := make(map[string]struct{}, len(Manifests))
	for _, manifest := range Manifests {
		if manifest.StrategyID == "" {
			t.Fatal("strategy id is required")
		}
		if !manifest.IsSpot {
			t.Fatalf("expected %s to be a spot template", manifest.StrategyID)
		}
		if _, ok := seen[manifest.StrategyID]; ok {
			t.Fatalf("duplicate strategy id %s", manifest.StrategyID)
		}
		seen[manifest.StrategyID] = struct{}{}
		if !IsStrategyID(manifest.StrategyID) {
			t.Fatalf("IsStrategyID rejected %s", manifest.StrategyID)
		}
	}
}
