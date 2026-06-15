package strategyregistry

import (
	"os"
	"testing"
)

func TestRegistryEntriesAreComplete(t *testing.T) {
	for _, entry := range Entries() {
		manifest := entry.Manifest
		if manifest.StrategyID == "" || manifest.Name == "" || manifest.Version == "" {
			t.Fatalf("registry entry must include strategy id, name, and version: %+v", manifest)
		}
		if manifest.Title == "" || manifest.Color == "" || manifest.Exchange == "" || len(manifest.Pairs) == 0 {
			t.Fatalf("registry entry %s must include frontend metadata", manifest.StrategyID)
		}
		if manifest.IsSpot {
			if entry.DefaultParams == nil || entry.DecodeParams == nil || entry.MutateSpawnPoint == nil || entry.SpawnPoint == nil || entry.RunStep == nil || entry.RunBacktest == nil {
				t.Fatalf("spot registry entry %s must include live and backtest hooks", manifest.StrategyID)
			}
			if len(manifest.DataIntervals) == 0 {
				t.Fatalf("spot registry entry %s must include data intervals", manifest.StrategyID)
			}
		}
		if manifest.SupportsEvolution {
			if manifest.StrategyConfigKey == "" {
				t.Fatalf("evolvable registry entry %s must include config key", manifest.StrategyID)
			}
			if entry.NewEvolvable == nil {
				t.Fatalf("evolvable registry entry %s must include evolvable factory", manifest.StrategyID)
			}
			if entry.NewEvolvable().StrategyID() != manifest.StrategyID {
				t.Fatalf("evolvable factory for %s returned %s", manifest.StrategyID, entry.NewEvolvable().StrategyID())
			}
		}
	}
}

func TestDefaultStrategyIsRegistered(t *testing.T) {
	entry, ok := Lookup(DefaultStrategyID)
	if !ok {
		t.Fatalf("default strategy %s is not registered", DefaultStrategyID)
	}
	if entry.NewEvolvable == nil {
		t.Fatalf("default strategy %s is not evolvable", DefaultStrategyID)
	}
}

func TestRequestedStrategyIDIsRegistered(t *testing.T) {
	strategyID := os.Getenv("QUANTSAAS_CHECK_STRATEGY_ID")
	if strategyID == "" {
		t.Skip("QUANTSAAS_CHECK_STRATEGY_ID not set")
	}
	if _, ok := Lookup(strategyID); !ok {
		t.Fatalf("strategy %s is not registered", strategyID)
	}
}
