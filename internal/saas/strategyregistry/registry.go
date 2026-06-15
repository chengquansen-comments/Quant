package strategyregistry

import (
	"context"
	"fmt"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/saas/ga"
	"quantsaas/internal/strategies/cyclebreak"
	"quantsaas/internal/strategies/cycleguard"
	"quantsaas/internal/strategies/cyclepivot"
	"quantsaas/internal/strategies/cyclepivotalpha"
	"quantsaas/internal/strategies/cyclepivotflex"
	"quantsaas/internal/strategies/cyclepivotflexv2"
	"quantsaas/internal/strategies/cyclepivotma"
	"quantsaas/internal/strategies/cyclepivotplus"
	"quantsaas/internal/strategies/cyclesig"
	"quantsaas/internal/strategies/cyclesigdonchian"
	"quantsaas/internal/strategies/donchian"
	"quantsaas/internal/strategies/hkipo"
	"quantsaas/internal/strategies/pricecycleml"
	"quantsaas/internal/strategies/researchspot"
	"quantsaas/internal/strategies/shorttcn"
	"quantsaas/internal/strategies/sigbalance"
	"quantsaas/internal/strategies/trendvol"
	"quantsaas/internal/strategy"
)

const (
	DefaultStrategyID = sigbalance.StrategyID
	defaultLotStep    = 0.000001
	defaultLotMin     = 0.000001
)

type Entry struct {
	Manifest         strategy.Manifest
	DefaultParams    func() any
	DecodeParams     func([]byte) (any, error)
	MutateSpawnPoint func(any, func(*quant.SpawnPoint)) (any, error)
	SpawnPoint       func(any) (quant.SpawnPoint, error)
	RunStep          func(quant.StrategyInput, any) (quant.StrategyOutput, error)
	RunBacktest      func(context.Context, []quant.Bar, int64, any) (backtest.Metrics, error)
	NewEvolvable     func() ga.EvolvableStrategy
}

var (
	entries = buildEntries()
	byID    = indexEntries(entries)
)

func Entries() []Entry {
	out := make([]Entry, len(entries))
	copy(out, entries)
	return out
}

func Manifests() []strategy.Manifest {
	out := make([]strategy.Manifest, 0, len(entries))
	for _, entry := range entries {
		out = append(out, entry.Manifest)
	}
	return out
}

func Lookup(strategyID string) (Entry, bool) {
	entry, ok := byID[strategyID]
	return entry, ok
}

func SpotSupported(strategyID string) bool {
	entry, ok := Lookup(strategyID)
	return ok && entry.Manifest.IsSpot && entry.RunStep != nil
}

func EvolvableEntries() []Entry {
	out := make([]Entry, 0, len(entries))
	for _, entry := range entries {
		if entry.NewEvolvable != nil {
			out = append(out, entry)
		}
	}
	return out
}

func DefaultParams(strategyID string) (any, error) {
	entry, ok := Lookup(strategyID)
	if !ok || entry.DefaultParams == nil {
		return nil, fmt.Errorf("unsupported strategy %q", strategyID)
	}
	return entry.DefaultParams(), nil
}

func DecodeParams(strategyID string, raw []byte) (any, error) {
	entry, ok := Lookup(strategyID)
	if !ok || entry.DecodeParams == nil {
		return nil, fmt.Errorf("unsupported strategy %q", strategyID)
	}
	return entry.DecodeParams(raw)
}

func MutateSpawnPoint(strategyID string, params any, mutate func(*quant.SpawnPoint)) (any, error) {
	entry, ok := Lookup(strategyID)
	if !ok || entry.MutateSpawnPoint == nil {
		return nil, fmt.Errorf("unsupported strategy %q", strategyID)
	}
	return entry.MutateSpawnPoint(params, mutate)
}

func SpawnPointFromParams(strategyID string, params any) (quant.SpawnPoint, error) {
	entry, ok := Lookup(strategyID)
	if !ok || entry.SpawnPoint == nil {
		return quant.SpawnPoint{}, fmt.Errorf("unsupported strategy %q", strategyID)
	}
	return entry.SpawnPoint(params)
}

func DefaultSpawnPoint(strategyID string) (quant.SpawnPoint, error) {
	params, err := DefaultParams(strategyID)
	if err != nil {
		return quant.SpawnPoint{}, err
	}
	return SpawnPointFromParams(strategyID, params)
}

func RunStep(strategyID string, input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
	entry, ok := Lookup(strategyID)
	if !ok || entry.RunStep == nil {
		return quant.StrategyOutput{}, fmt.Errorf("unsupported strategy %q", strategyID)
	}
	return entry.RunStep(input, params)
}

func RunBacktest(ctx context.Context, strategyID string, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
	entry, ok := Lookup(strategyID)
	if !ok || entry.RunBacktest == nil {
		return backtest.Metrics{}, fmt.Errorf("unsupported strategy %q", strategyID)
	}
	return entry.RunBacktest(ctx, bars, evalStartMS, params)
}

func buildEntries() []Entry {
	out := []Entry{
		newSpotEntry(
			sigbalance.Manifest,
			sigbalance.DefaultParams,
			sigbalance.DecodeParams,
			func(params *sigbalance.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			sigbalance.Step,
			ga.NewSigbalanceEvolvable,
		),
		newSpotEntry(
			cyclesig.Manifest,
			cyclesig.DefaultParams,
			cyclesig.DecodeParams,
			func(params *cyclesig.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			cyclesig.Step,
			ga.NewCycleSigEvolvable,
		),
		newSpotEntry(
			cyclesigdonchian.Manifest,
			cyclesigdonchian.DefaultParams,
			cyclesigdonchian.DecodeParams,
			func(params *cyclesigdonchian.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			cyclesigdonchian.Step,
			ga.NewCycleSigDonchianEvolvable,
		),
		newSpotEntry(
			cyclebreak.Manifest,
			cyclebreak.DefaultParams,
			cyclebreak.DecodeParams,
			func(params *cyclebreak.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			cyclebreak.Step,
			ga.NewCyclebreakEvolvable,
		),
		newSpotEntry(
			cycleguard.Manifest,
			cycleguard.DefaultParams,
			cycleguard.DecodeParams,
			func(params *cycleguard.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			cycleguard.Step,
			ga.NewCycleGuardEvolvable,
		),
		newSpotEntry(
			cyclepivot.Manifest,
			cyclepivot.DefaultParams,
			cyclepivot.DecodeParams,
			func(params *cyclepivot.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			cyclepivot.Step,
			ga.NewCyclePivotEvolvable,
		),
		newSpotEntry(
			cyclepivotplus.Manifest,
			cyclepivotplus.DefaultParams,
			cyclepivotplus.DecodeParams,
			func(params *cyclepivotplus.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			cyclepivotplus.Step,
			ga.NewCyclePivotPlusEvolvable,
		),
		newSpotEntry(
			cyclepivotalpha.Manifest,
			cyclepivotalpha.DefaultParams,
			cyclepivotalpha.DecodeParams,
			func(params *cyclepivotalpha.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			cyclepivotalpha.Step,
			ga.NewCyclePivotAlphaEvolvable,
		),
		newSpotEntry(
			cyclepivotma.Manifest,
			cyclepivotma.DefaultParams,
			cyclepivotma.DecodeParams,
			func(params *cyclepivotma.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			cyclepivotma.Step,
			ga.NewCyclePivotMAEvolvable,
		),
		newSpotEntry(
			cyclepivotflex.Manifest,
			cyclepivotflex.DefaultParams,
			cyclepivotflex.DecodeParams,
			func(params *cyclepivotflex.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			cyclepivotflex.Step,
			ga.NewCyclePivotFlexEvolvable,
		),
		newSpotEntry(
			cyclepivotflexv2.Manifest,
			cyclepivotflexv2.DefaultParams,
			cyclepivotflexv2.DecodeParams,
			func(params *cyclepivotflexv2.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			cyclepivotflexv2.Step,
			ga.NewCyclePivotFlexV2Evolvable,
		),
		newSpotEntry(
			pricecycleml.Manifest,
			pricecycleml.DefaultParams,
			pricecycleml.DecodeParams,
			func(params *pricecycleml.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			pricecycleml.Step,
			ga.NewPriceCycleMLEvolvable,
		),
		newSpotEntry(
			trendvol.Manifest,
			trendvol.DefaultParams,
			trendvol.DecodeParams,
			func(params *trendvol.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			trendvol.Step,
			ga.NewTrendvolEvolvable,
		),
		newSpotEntry(
			donchian.Manifest,
			donchian.DefaultParams,
			donchian.DecodeParams,
			func(params *donchian.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			donchian.Step,
			ga.NewDonchianEvolvable,
		),
		newTemplateOnlyEntry(hkipo.Manifest),
		newTemplateOnlyEntry(shorttcn.Manifest),
	}

	for _, manifest := range researchspot.Manifests {
		strategyID := manifest.StrategyID
		out = append(out, newSpotEntry(
			manifest,
			func() trendvol.Params {
				return researchspot.DefaultTrendvolParams(strategyID)
			},
			func(raw []byte) (trendvol.Params, error) {
				return researchspot.DecodeTrendvolParams(strategyID, raw)
			},
			func(params *trendvol.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			trendvol.Step,
			func() ga.EvolvableStrategy {
				return ga.NewResearchSpotTrendvolEvolvable(strategyID)
			},
		))
	}
	return out
}

func newSpotEntry[P any](
	manifest strategy.Manifest,
	defaultParams func() P,
	decodeParams func([]byte) (P, error),
	spawnPoint func(*P) *quant.SpawnPoint,
	step func(quant.StrategyInput, P) quant.StrategyOutput,
	newEvolvable func() ga.EvolvableStrategy,
) Entry {
	manifest = strategy.NormalizeManifest(manifest)
	return Entry{
		Manifest: manifest,
		DefaultParams: func() any {
			return defaultParams()
		},
		DecodeParams: func(raw []byte) (any, error) {
			return decodeParams(raw)
		},
		MutateSpawnPoint: func(params any, mutate func(*quant.SpawnPoint)) (any, error) {
			typed, err := castParams[P](manifest.StrategyID, params)
			if err != nil {
				return nil, err
			}
			point := spawnPoint(&typed)
			mutate(point)
			if point.Risk.MinOrderUSDT <= 0 {
				point.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
			}
			return typed, nil
		},
		SpawnPoint: func(params any) (quant.SpawnPoint, error) {
			typed, err := castParams[P](manifest.StrategyID, params)
			if err != nil {
				return quant.SpawnPoint{}, err
			}
			point := *spawnPoint(&typed)
			if point.Risk.MinOrderUSDT <= 0 {
				point.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
			}
			return point, nil
		},
		RunStep: func(input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
			typed, err := castParams[P](manifest.StrategyID, params)
			if err != nil {
				return quant.StrategyOutput{}, err
			}
			return step(input, typed), nil
		},
		RunBacktest: func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
			typed, err := castParams[P](manifest.StrategyID, params)
			if err != nil {
				return backtest.Metrics{}, err
			}
			point := *spawnPoint(&typed)
			if point.Risk.MinOrderUSDT <= 0 {
				point.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
			}
			return backtest.RunSpotStrategyBacktest(ctx, bars, evalStartMS, point, func(input quant.StrategyInput) quant.StrategyOutput {
				return step(input, typed)
			}, defaultLotStep, defaultLotMin)
		},
		NewEvolvable: newEvolvable,
	}
}

func newTemplateOnlyEntry(manifest strategy.Manifest) Entry {
	return Entry{Manifest: strategy.NormalizeManifest(manifest)}
}

func castParams[P any](strategyID string, params any) (P, error) {
	typed, ok := params.(P)
	if !ok {
		var zero P
		return zero, fmt.Errorf("invalid params for strategy %q", strategyID)
	}
	return typed, nil
}

func indexEntries(entries []Entry) map[string]Entry {
	out := make(map[string]Entry, len(entries))
	for _, entry := range entries {
		if entry.Manifest.StrategyID == "" {
			panic("strategy registry entry has empty strategy id")
		}
		if _, exists := out[entry.Manifest.StrategyID]; exists {
			panic("duplicate strategy registry entry: " + entry.Manifest.StrategyID)
		}
		out[entry.Manifest.StrategyID] = entry
	}
	return out
}
