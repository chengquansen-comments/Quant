package strategyregistry

import (
	"context"
	"fmt"
	"strings"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/saas/ga"
	"quantsaas/internal/strategies/bitlanglang"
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
	"quantsaas/internal/strategies/donchianlunar"
	"quantsaas/internal/strategies/donchianslow"
	"quantsaas/internal/strategies/jm1"
	"quantsaas/internal/strategies/jm2"
	"quantsaas/internal/strategies/jm3"
	"quantsaas/internal/strategies/jm4"
	"quantsaas/internal/strategies/jm5"
	"quantsaas/internal/strategies/jm6"
	"quantsaas/internal/strategies/jm7"
	"quantsaas/internal/strategies/jm8"
	"quantsaas/internal/strategies/p0rv10"
	"quantsaas/internal/strategies/pricecycleml"
	"quantsaas/internal/strategies/researchspot"
	"quantsaas/internal/strategies/sigbalance"
	"quantsaas/internal/strategies/soxsfrozen"
	"quantsaas/internal/strategies/sqqqreference"
	"quantsaas/internal/strategies/stablelead"
	"quantsaas/internal/strategies/stableleadalpha25"
	"quantsaas/internal/strategies/stableleadpriorguard"
	"quantsaas/internal/strategies/stableleadpriorguard4h"
	"quantsaas/internal/strategies/stableleadpriorguardcap015loop"
	"quantsaas/internal/strategies/stableleadpriorguardcap60cooldown9"
	"quantsaas/internal/strategies/stableleadpriorguardcap60score"
	"quantsaas/internal/strategies/stableleadpriorguardlunar"
	"quantsaas/internal/strategies/stableleadpriorguardlunarc6"
	"quantsaas/internal/strategies/stableleadpriorguardlunarc6decayc29"
	"quantsaas/internal/strategies/stableleadpriorguardlunarprobability"
	"quantsaas/internal/strategies/stableleadpriorguardshortcap"
	"quantsaas/internal/strategies/stableleadpriorguardshortcaploop"
	"quantsaas/internal/strategies/trendvol"
	"quantsaas/internal/strategies/usdailyresearch"
	"quantsaas/internal/strategies/z1"
	"quantsaas/internal/strategies/z2"
	"quantsaas/internal/strategy"
)

const (
	DefaultStrategyID = sigbalance.StrategyID
	defaultLotStep    = 0.000001
	defaultLotMin     = 0.000001
)

type Entry struct {
	Manifest                 strategy.Manifest
	DefaultParams            func() any
	DecodeParams             func([]byte) (any, error)
	MutateSpawnPoint         func(any, func(*quant.SpawnPoint)) (any, error)
	SpawnPoint               func(any) (quant.SpawnPoint, error)
	RunStep                  func(quant.StrategyInput, any) (quant.StrategyOutput, error)
	RunBacktest              func(context.Context, []quant.Bar, int64, any) (backtest.Metrics, error)
	WarmupRuntime            func(context.Context, []quant.Bar, any) (map[string]any, error)
	BacktestAuxiliarySymbols []string
	NewEvolvable             func() ga.EvolvableStrategy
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

func BacktestAuxiliarySymbols(strategyID string) []string {
	entry, ok := Lookup(strategyID)
	if !ok || len(entry.BacktestAuxiliarySymbols) == 0 {
		return nil
	}
	out := make([]string, len(entry.BacktestAuxiliarySymbols))
	copy(out, entry.BacktestAuxiliarySymbols)
	return out
}

func PrimaryDataInterval(strategyID string) string {
	entry, ok := Lookup(strategyID)
	if !ok || len(entry.Manifest.DataIntervals) == 0 {
		return "1d"
	}
	return entry.Manifest.DataIntervals[0]
}

func LiveSeedOnFirstTick(strategyID string) bool {
	return strings.HasPrefix(strings.TrimSpace(strategyID), "stablelead-prior-guard")
}

func RuntimeStatePatchFromAuxiliaryBar(strategyID string, symbol string, bar quant.Bar) (map[string]any, bool) {
	symbol = normalizeAuxiliarySymbol(symbol)
	switch strategyID {
	case stablelead.StrategyID:
		if symbol != stablelead.SignalSymbol {
			return nil, false
		}
		return stablelead.RuntimeStatePatchFromStableBar(bar)
	case stableleadalpha25.StrategyID:
		if symbol != stableleadalpha25.SignalSymbol {
			return nil, false
		}
		return stableleadalpha25.RuntimeStatePatchFromStableBar(bar)
	default:
		return nil, false
	}
}

func RuntimeStatePatchFromAuxiliaryBars(strategyID string, symbol string, primaryBars []quant.Bar, auxiliaryBars []quant.Bar, latestBarMS int64) (map[string]any, bool) {
	if patches := RuntimeStatePatchesFromAuxiliaryBars(strategyID, symbol, primaryBars, auxiliaryBars); len(patches) > 0 {
		patch := patches[latestBarMS]
		return patch, len(patch) > 0
	}
	symbol = normalizeAuxiliarySymbol(symbol)
	switch strategyID {
	case stableleadpriorguard.StrategyID:
		if symbol != stableleadpriorguard.SignalSymbol {
			return nil, false
		}
		return stableleadpriorguard.RuntimeStatePatchFromBars(primaryBars, auxiliaryBars, latestBarMS)
	case stableleadpriorguard4h.StrategyID:
		if symbol != stableleadpriorguard4h.SignalSymbol {
			return nil, false
		}
		return stableleadpriorguard4h.RuntimeStatePatchFromBars(primaryBars, auxiliaryBars, latestBarMS)
	case stableleadpriorguardlunar.StrategyID:
		if symbol != stableleadpriorguardlunar.SignalSymbol {
			return nil, false
		}
		return stableleadpriorguardlunar.RuntimeStatePatchFromBars(primaryBars, auxiliaryBars, latestBarMS)
	case stableleadpriorguardlunarprobability.StrategyID:
		if symbol != stableleadpriorguardlunarprobability.SignalSymbol {
			return nil, false
		}
		return stableleadpriorguardlunarprobability.RuntimeStatePatchFromBars(primaryBars, auxiliaryBars, latestBarMS)
	case stableleadpriorguardlunarc6.StrategyID:
		if symbol != stableleadpriorguardlunarc6.SignalSymbol {
			return nil, false
		}
		return stableleadpriorguardlunarc6.RuntimeStatePatchFromBars(primaryBars, auxiliaryBars, latestBarMS)
	case stableleadpriorguardlunarc6decayc29.StrategyID:
		if symbol != stableleadpriorguardlunarc6decayc29.SignalSymbol {
			return nil, false
		}
		return stableleadpriorguardlunarc6decayc29.RuntimeStatePatchFromBars(primaryBars, auxiliaryBars, latestBarMS)
	case stableleadpriorguardshortcap.StrategyID:
		if symbol != stableleadpriorguardshortcap.SignalSymbol {
			return nil, false
		}
		return stableleadpriorguardshortcap.RuntimeStatePatchFromBars(primaryBars, auxiliaryBars, latestBarMS)
	case stableleadpriorguardshortcaploop.StrategyID:
		if symbol != stableleadpriorguardshortcaploop.SignalSymbol {
			return nil, false
		}
		return stableleadpriorguardshortcaploop.RuntimeStatePatchFromBars(primaryBars, auxiliaryBars, latestBarMS)
	case stableleadpriorguardcap015loop.StrategyID:
		if symbol != stableleadpriorguardcap015loop.SignalSymbol {
			return nil, false
		}
		return stableleadpriorguardcap015loop.RuntimeStatePatchFromBars(primaryBars, auxiliaryBars, latestBarMS)
	case stableleadpriorguardcap60score.StrategyID:
		if symbol != stableleadpriorguardcap60score.SignalSymbol {
			return nil, false
		}
		return stableleadpriorguardcap60score.RuntimeStatePatchFromBars(primaryBars, auxiliaryBars, latestBarMS)
	case stableleadpriorguardcap60cooldown9.StrategyID:
		if symbol != stableleadpriorguardcap60cooldown9.SignalSymbol {
			return nil, false
		}
		return stableleadpriorguardcap60cooldown9.RuntimeStatePatchFromBars(primaryBars, auxiliaryBars, latestBarMS)
	default:
		for _, bar := range auxiliaryBars {
			if bar.OpenTime != latestBarMS {
				continue
			}
			return RuntimeStatePatchFromAuxiliaryBar(strategyID, symbol, bar)
		}
		return nil, false
	}
}

func RuntimeStatePatchesFromAuxiliaryBars(strategyID string, symbol string, primaryBars []quant.Bar, auxiliaryBars []quant.Bar) map[int64]map[string]any {
	symbol = normalizeAuxiliarySymbol(symbol)
	switch strategyID {
	case stableleadpriorguard.StrategyID:
		if symbol != stableleadpriorguard.SignalSymbol {
			return nil
		}
		return stableleadpriorguard.RuntimeStatePatchesByOpenTime(primaryBars, auxiliaryBars)
	case stableleadpriorguard4h.StrategyID:
		if symbol != stableleadpriorguard4h.SignalSymbol {
			return nil
		}
		return stableleadpriorguard4h.RuntimeStatePatchesByOpenTime(primaryBars, auxiliaryBars)
	case stableleadpriorguardlunar.StrategyID:
		if symbol != stableleadpriorguardlunar.SignalSymbol {
			return nil
		}
		return stableleadpriorguardlunar.RuntimeStatePatchesByOpenTime(primaryBars, auxiliaryBars)
	case stableleadpriorguardlunarprobability.StrategyID:
		if symbol != stableleadpriorguardlunarprobability.SignalSymbol {
			return nil
		}
		return stableleadpriorguardlunarprobability.RuntimeStatePatchesByOpenTime(primaryBars, auxiliaryBars)
	case stableleadpriorguardlunarc6.StrategyID:
		if symbol != stableleadpriorguardlunarc6.SignalSymbol {
			return nil
		}
		return stableleadpriorguardlunarc6.RuntimeStatePatchesByOpenTime(primaryBars, auxiliaryBars)
	case stableleadpriorguardlunarc6decayc29.StrategyID:
		if symbol != stableleadpriorguardlunarc6decayc29.SignalSymbol {
			return nil
		}
		return stableleadpriorguardlunarc6decayc29.RuntimeStatePatchesByOpenTime(primaryBars, auxiliaryBars)
	case stableleadpriorguardshortcap.StrategyID:
		if symbol != stableleadpriorguardshortcap.SignalSymbol {
			return nil
		}
		return stableleadpriorguardshortcap.RuntimeStatePatchesByOpenTime(primaryBars, auxiliaryBars)
	case stableleadpriorguardshortcaploop.StrategyID:
		if symbol != stableleadpriorguardshortcaploop.SignalSymbol {
			return nil
		}
		return stableleadpriorguardshortcaploop.RuntimeStatePatchesByOpenTime(primaryBars, auxiliaryBars)
	case stableleadpriorguardcap015loop.StrategyID:
		if symbol != stableleadpriorguardcap015loop.SignalSymbol {
			return nil
		}
		return stableleadpriorguardcap015loop.RuntimeStatePatchesByOpenTime(primaryBars, auxiliaryBars)
	case stableleadpriorguardcap60score.StrategyID:
		if symbol != stableleadpriorguardcap60score.SignalSymbol {
			return nil
		}
		return stableleadpriorguardcap60score.RuntimeStatePatchesByOpenTime(primaryBars, auxiliaryBars)
	case stableleadpriorguardcap60cooldown9.StrategyID:
		if symbol != stableleadpriorguardcap60cooldown9.SignalSymbol {
			return nil
		}
		return stableleadpriorguardcap60cooldown9.RuntimeStatePatchesByOpenTime(primaryBars, auxiliaryBars)
	default:
		return nil
	}
}

func AuxiliaryBarLimit(strategyID string, defaultLimit int) int {
	switch strategyID {
	case stableleadpriorguard.StrategyID, stableleadpriorguard4h.StrategyID, stableleadpriorguardlunar.StrategyID, stableleadpriorguardlunarprobability.StrategyID, stableleadpriorguardlunarc6.StrategyID, stableleadpriorguardlunarc6decayc29.StrategyID, stableleadpriorguardshortcap.StrategyID, stableleadpriorguardshortcaploop.StrategyID, stableleadpriorguardcap015loop.StrategyID, stableleadpriorguardcap60score.StrategyID, stableleadpriorguardcap60cooldown9.StrategyID:
		return defaultLimit
	default:
		return 8
	}
}

type backtestAuxiliaryBarsContextKey struct{}

func WithBacktestAuxiliaryBars(ctx context.Context, symbol string, bars []quant.Bar) context.Context {
	symbol = normalizeAuxiliarySymbol(symbol)
	if symbol == "" || len(bars) == 0 {
		return ctx
	}
	next := map[string][]quant.Bar{}
	if existing, ok := ctx.Value(backtestAuxiliaryBarsContextKey{}).(map[string][]quant.Bar); ok {
		for k, v := range existing {
			next[k] = v
		}
	}
	copied := make([]quant.Bar, len(bars))
	copy(copied, bars)
	next[symbol] = copied
	return context.WithValue(ctx, backtestAuxiliaryBarsContextKey{}, next)
}

func backtestAuxiliaryBarsFromContext(ctx context.Context, symbol string) ([]quant.Bar, bool) {
	values, ok := ctx.Value(backtestAuxiliaryBarsContextKey{}).(map[string][]quant.Bar)
	if !ok {
		return nil, false
	}
	bars, ok := values[normalizeAuxiliarySymbol(symbol)]
	return bars, ok && len(bars) > 0
}

func normalizeAuxiliarySymbol(symbol string) string {
	return strings.ToUpper(strings.TrimSpace(symbol))
}

func WarmupRuntimeState(ctx context.Context, strategyID string, bars []quant.Bar, params any) (map[string]any, error) {
	entry, ok := Lookup(strategyID)
	if !ok || entry.WarmupRuntime == nil {
		return nil, fmt.Errorf("unsupported strategy %q", strategyID)
	}
	return entry.WarmupRuntime(ctx, bars, params)
}

func WarmupRuntimeStateWithAuxiliaryBars(ctx context.Context, strategyID string, bars []quant.Bar, auxiliaryBarsBySymbol map[string][]quant.Bar, params any) (map[string]any, bool, error) {
	entry, ok := Lookup(strategyID)
	if !ok || entry.RunStep == nil || entry.SpawnPoint == nil {
		return nil, false, fmt.Errorf("unsupported strategy %q", strategyID)
	}
	auxSymbols := BacktestAuxiliarySymbols(strategyID)
	if len(auxSymbols) == 0 {
		return nil, false, nil
	}
	runtimePatchByOpenTime := map[int64]map[string]any{}
	for _, symbol := range auxSymbols {
		auxBars := auxiliaryBarsForSymbol(auxiliaryBarsBySymbol, symbol)
		if len(auxBars) == 0 {
			return nil, true, fmt.Errorf("%s requires auxiliary %s bars for runtime warmup", strategyID, symbol)
		}
		patches := RuntimeStatePatchesFromAuxiliaryBars(strategyID, symbol, bars, auxBars)
		if len(patches) == 0 {
			return nil, true, fmt.Errorf("%s rejected auxiliary %s bars for runtime warmup", strategyID, symbol)
		}
		for openTime, patch := range patches {
			if len(patch) == 0 {
				continue
			}
			dst := runtimePatchByOpenTime[openTime]
			if dst == nil {
				dst = map[string]any{}
				runtimePatchByOpenTime[openTime] = dst
			}
			for key, value := range patch {
				dst[key] = value
			}
		}
	}
	if len(runtimePatchByOpenTime) == 0 {
		return nil, true, fmt.Errorf("%s produced no auxiliary runtime patches", strategyID)
	}
	spawn, err := entry.SpawnPoint(params)
	if err != nil {
		return nil, true, err
	}
	var stepErr error
	runtimeState, err := backtest.RunContractStrategyRuntimeWarmup(ctx, bars, spawn, func(input quant.StrategyInput) quant.StrategyOutput {
		if stepErr != nil {
			return quant.StrategyOutput{RuntimeStateNext: input.RuntimeState}
		}
		output, err := entry.RunStep(input, params)
		if err != nil {
			stepErr = err
			return quant.StrategyOutput{RuntimeStateNext: input.RuntimeState}
		}
		return output
	}, defaultLotStep, defaultLotMin, 1, func(bar quant.Bar, runtimeState map[string]any) map[string]any {
		patch, ok := runtimePatchByOpenTime[bar.OpenTime]
		if !ok || len(patch) == 0 {
			return runtimeState
		}
		next := cloneRuntimeMap(runtimeState)
		for key, value := range patch {
			next[key] = value
		}
		return next
	})
	if err != nil {
		return nil, true, err
	}
	if stepErr != nil {
		return nil, true, stepErr
	}
	return runtimeState, true, nil
}

func auxiliaryBarsForSymbol(values map[string][]quant.Bar, symbol string) []quant.Bar {
	if len(values) == 0 {
		return nil
	}
	if bars := values[symbol]; len(bars) > 0 {
		return bars
	}
	normalized := normalizeAuxiliarySymbol(symbol)
	for key, bars := range values {
		if normalizeAuxiliarySymbol(key) == normalized {
			return bars
		}
	}
	return nil
}

func cloneRuntimeMap(values map[string]any) map[string]any {
	if len(values) == 0 {
		return map[string]any{}
	}
	out := make(map[string]any, len(values))
	for key, value := range values {
		out[key] = value
	}
	return out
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
		newStableleadEntry(),
		newStableleadAlpha25Entry(),
		newStableleadPriorGuardEntry(),
		newStableleadPriorGuard4HEntry(),
		newStableleadPriorGuardLunarEntry(),
		newStableleadPriorGuardLunarProbabilityEntry(),
		newStableleadPriorGuardLunarC6Entry(),
		newStableleadPriorGuardLunarC6DecayC29Entry(),
		newStableleadPriorGuardShortCapEntry(),
		newStableleadPriorGuardShortCapLoopEntry(),
		newStableleadPriorGuardCap015LoopEntry(),
		newStableleadPriorGuardCap60ScoreEntry(),
		newStableleadPriorGuardCap60Cooldown9Entry(),
		newSpotEntry(
			donchian.Manifest,
			donchian.DefaultParams,
			donchian.DecodeParams,
			func(params *donchian.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			donchian.Step,
			ga.NewDonchianEvolvable,
		),
		newSpotEntryWithExecutionLag(
			donchianslow.Manifest,
			donchianslow.DefaultParams,
			donchianslow.DecodeParams,
			func(params *donchianslow.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			donchianslow.Step,
			nil,
			1,
		),
		newSpotEntry(
			donchianlunar.Manifest,
			donchianlunar.DefaultParams,
			donchianlunar.DecodeParams,
			func(params *donchianlunar.Params) *quant.SpawnPoint { return &params.SpawnPoint },
			donchianlunar.Step,
			ga.NewDonchianLunarEvolvable,
		),
		newTemplateOnlyEntry(bitlanglang.Manifest),
		newTemplateOnlyEntry(soxsfrozen.Manifest),
		newTemplateOnlyEntry(sqqqreference.Manifest),
		newTemplateOnlyEntry(p0rv10.Manifest),
		newTemplateOnlyEntry(jm1.Manifest),
		newTemplateOnlyEntry(jm2.Manifest),
		newTemplateOnlyEntry(jm3.Manifest),
		newTemplateOnlyEntry(jm4.Manifest),
		newTemplateOnlyEntry(jm5.Manifest),
		newTemplateOnlyEntry(jm6.Manifest),
		newTemplateOnlyEntry(jm7.Manifest),
		newTemplateOnlyEntry(jm8.Manifest),
		newTemplateOnlyEntry(z1.Manifest),
		newTemplateOnlyEntry(z2.Manifest),
		ms275eEntry(),
	}

	for _, manifest := range usdailyresearch.Manifests {
		out = append(out, newTemplateOnlyEntry(manifest))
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
		WarmupRuntime: func(ctx context.Context, bars []quant.Bar, params any) (map[string]any, error) {
			typed, err := castParams[P](manifest.StrategyID, params)
			if err != nil {
				return nil, err
			}
			point := *spawnPoint(&typed)
			if point.Risk.MinOrderUSDT <= 0 {
				point.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
			}
			return backtest.RunSpotStrategyRuntimeWarmup(ctx, bars, point, func(input quant.StrategyInput) quant.StrategyOutput {
				return step(input, typed)
			}, defaultLotStep, defaultLotMin)
		},
		NewEvolvable: newEvolvable,
	}
}

func newStableleadEntry() Entry {
	manifest := stablelead.Manifest
	entry := newSpotEntry(
		manifest,
		stablelead.DefaultParams,
		stablelead.DecodeParams,
		func(params *stablelead.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stablelead.Step,
		ga.NewStableleadEvolvable,
	)
	entry.BacktestAuxiliarySymbols = []string{stablelead.SignalSymbol}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stablelead.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		if typed.SpawnPoint.Risk.MinOrderUSDT <= 0 {
			typed.SpawnPoint.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
		}
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stablelead.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stablelead.SignalSymbol)
		}
		return backtest.RunStableleadBacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadAlpha25Entry() Entry {
	manifest := stableleadalpha25.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadalpha25.DefaultParams,
		stableleadalpha25.DecodeParams,
		func(params *stableleadalpha25.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadalpha25.Step,
		nil,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadalpha25.SignalSymbol}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadalpha25.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		if typed.SpawnPoint.Risk.MinOrderUSDT <= 0 {
			typed.SpawnPoint.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
		}
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadalpha25.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stableleadalpha25.SignalSymbol)
		}
		return backtest.RunStableleadAlpha25BacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadPriorGuardEntry() Entry {
	manifest := stableleadpriorguard.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadpriorguard.DefaultParams,
		stableleadpriorguard.DecodeParams,
		func(params *stableleadpriorguard.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadpriorguard.Step,
		ga.NewStableleadPriorGuardEvolvable,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadpriorguard.SignalSymbol}
	entry.MutateSpawnPoint = func(params any, mutate func(*quant.SpawnPoint)) (any, error) {
		typed, err := castParams[stableleadpriorguard.Params](manifest.StrategyID, params)
		if err != nil {
			return nil, err
		}
		mutate(&typed.SpawnPoint)
		typed.SpawnPoint = stableleadpriorguard.NormalizeSpawnPoint(typed.SpawnPoint)
		return typed, nil
	}
	entry.SpawnPoint = func(params any) (quant.SpawnPoint, error) {
		typed, err := castParams[stableleadpriorguard.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.SpawnPoint{}, err
		}
		return stableleadpriorguard.NormalizeSpawnPoint(typed.SpawnPoint), nil
	}
	entry.RunStep = func(input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
		typed, err := castParams[stableleadpriorguard.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.StrategyOutput{}, err
		}
		typed.SpawnPoint = stableleadpriorguard.NormalizeSpawnPoint(typed.SpawnPoint)
		return stableleadpriorguard.Step(input, typed), nil
	}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadpriorguard.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		typed.SpawnPoint = stableleadpriorguard.NormalizeSpawnPoint(typed.SpawnPoint)
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadpriorguard.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stableleadpriorguard.SignalSymbol)
		}
		return backtest.RunStableleadPriorGuardBacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadPriorGuard4HEntry() Entry {
	manifest := stableleadpriorguard4h.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadpriorguard4h.DefaultParams,
		stableleadpriorguard4h.DecodeParams,
		func(params *stableleadpriorguard4h.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadpriorguard4h.Step,
		ga.NewStableleadPriorGuard4HEvolvable,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadpriorguard4h.SignalSymbol}
	entry.MutateSpawnPoint = func(params any, mutate func(*quant.SpawnPoint)) (any, error) {
		typed, err := castParams[stableleadpriorguard4h.Params](manifest.StrategyID, params)
		if err != nil {
			return nil, err
		}
		mutate(&typed.SpawnPoint)
		typed.SpawnPoint = stableleadpriorguard4h.NormalizeSpawnPoint(typed.SpawnPoint)
		return typed, nil
	}
	entry.SpawnPoint = func(params any) (quant.SpawnPoint, error) {
		typed, err := castParams[stableleadpriorguard4h.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.SpawnPoint{}, err
		}
		return stableleadpriorguard4h.NormalizeSpawnPoint(typed.SpawnPoint), nil
	}
	entry.RunStep = func(input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
		typed, err := castParams[stableleadpriorguard4h.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.StrategyOutput{}, err
		}
		typed.SpawnPoint = stableleadpriorguard4h.NormalizeSpawnPoint(typed.SpawnPoint)
		return stableleadpriorguard4h.Step(input, typed), nil
	}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadpriorguard4h.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		typed.SpawnPoint = stableleadpriorguard4h.NormalizeSpawnPoint(typed.SpawnPoint)
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadpriorguard4h.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 4h bars", manifest.StrategyID, stableleadpriorguard4h.SignalSymbol)
		}
		return backtest.RunStableleadPriorGuard4HBacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadPriorGuardLunarEntry() Entry {
	manifest := stableleadpriorguardlunar.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadpriorguardlunar.DefaultParams,
		stableleadpriorguardlunar.DecodeParams,
		func(params *stableleadpriorguardlunar.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadpriorguardlunar.Step,
		ga.NewStableleadPriorGuardLunarEvolvable,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadpriorguardlunar.SignalSymbol}
	entry.MutateSpawnPoint = func(params any, mutate func(*quant.SpawnPoint)) (any, error) {
		typed, err := castParams[stableleadpriorguardlunar.Params](manifest.StrategyID, params)
		if err != nil {
			return nil, err
		}
		mutate(&typed.SpawnPoint)
		typed.SpawnPoint = stableleadpriorguardlunar.NormalizeSpawnPoint(typed.SpawnPoint)
		return typed, nil
	}
	entry.SpawnPoint = func(params any) (quant.SpawnPoint, error) {
		typed, err := castParams[stableleadpriorguardlunar.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.SpawnPoint{}, err
		}
		return stableleadpriorguardlunar.NormalizeSpawnPoint(typed.SpawnPoint), nil
	}
	entry.RunStep = func(input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
		typed, err := castParams[stableleadpriorguardlunar.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.StrategyOutput{}, err
		}
		typed.SpawnPoint = stableleadpriorguardlunar.NormalizeSpawnPoint(typed.SpawnPoint)
		return stableleadpriorguardlunar.Step(input, typed), nil
	}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadpriorguardlunar.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		typed.SpawnPoint = stableleadpriorguardlunar.NormalizeSpawnPoint(typed.SpawnPoint)
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadpriorguardlunar.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stableleadpriorguardlunar.SignalSymbol)
		}
		return backtest.RunStableleadPriorGuardLunarBacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadPriorGuardLunarProbabilityEntry() Entry {
	manifest := stableleadpriorguardlunarprobability.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadpriorguardlunarprobability.DefaultParams,
		stableleadpriorguardlunarprobability.DecodeParams,
		func(params *stableleadpriorguardlunarprobability.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadpriorguardlunarprobability.Step,
		nil,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadpriorguardlunarprobability.SignalSymbol}
	entry.MutateSpawnPoint = func(params any, mutate func(*quant.SpawnPoint)) (any, error) {
		typed, err := castParams[stableleadpriorguardlunarprobability.Params](manifest.StrategyID, params)
		if err != nil {
			return nil, err
		}
		mutate(&typed.SpawnPoint)
		typed.SpawnPoint = stableleadpriorguardlunarprobability.NormalizeSpawnPoint(typed.SpawnPoint)
		return typed, nil
	}
	entry.SpawnPoint = func(params any) (quant.SpawnPoint, error) {
		typed, err := castParams[stableleadpriorguardlunarprobability.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.SpawnPoint{}, err
		}
		return stableleadpriorguardlunarprobability.NormalizeSpawnPoint(typed.SpawnPoint), nil
	}
	entry.RunStep = func(input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
		typed, err := castParams[stableleadpriorguardlunarprobability.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.StrategyOutput{}, err
		}
		typed.SpawnPoint = stableleadpriorguardlunarprobability.NormalizeSpawnPoint(typed.SpawnPoint)
		return stableleadpriorguardlunarprobability.Step(input, typed), nil
	}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadpriorguardlunarprobability.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		typed.SpawnPoint = stableleadpriorguardlunarprobability.NormalizeSpawnPoint(typed.SpawnPoint)
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadpriorguardlunarprobability.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stableleadpriorguardlunarprobability.SignalSymbol)
		}
		return backtest.RunStableleadPriorGuardLunarBacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadPriorGuardLunarC6Entry() Entry {
	manifest := stableleadpriorguardlunarc6.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadpriorguardlunarc6.DefaultParams,
		stableleadpriorguardlunarc6.DecodeParams,
		func(params *stableleadpriorguardlunarc6.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadpriorguardlunarc6.Step,
		nil,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadpriorguardlunarc6.SignalSymbol}
	entry.MutateSpawnPoint = func(params any, mutate func(*quant.SpawnPoint)) (any, error) {
		typed, err := castParams[stableleadpriorguardlunarc6.Params](manifest.StrategyID, params)
		if err != nil {
			return nil, err
		}
		mutate(&typed.SpawnPoint)
		typed.SpawnPoint = stableleadpriorguardlunarc6.NormalizeSpawnPoint(typed.SpawnPoint)
		return typed, nil
	}
	entry.SpawnPoint = func(params any) (quant.SpawnPoint, error) {
		typed, err := castParams[stableleadpriorguardlunarc6.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.SpawnPoint{}, err
		}
		return stableleadpriorguardlunarc6.NormalizeSpawnPoint(typed.SpawnPoint), nil
	}
	entry.RunStep = func(input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
		typed, err := castParams[stableleadpriorguardlunarc6.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.StrategyOutput{}, err
		}
		typed.SpawnPoint = stableleadpriorguardlunarc6.NormalizeSpawnPoint(typed.SpawnPoint)
		return stableleadpriorguardlunarc6.Step(input, typed), nil
	}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadpriorguardlunarc6.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		typed.SpawnPoint = stableleadpriorguardlunarc6.NormalizeSpawnPoint(typed.SpawnPoint)
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadpriorguardlunarc6.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stableleadpriorguardlunarc6.SignalSymbol)
		}
		return backtest.RunStableleadPriorGuardLunarC6BacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadPriorGuardLunarC6DecayC29Entry() Entry {
	manifest := stableleadpriorguardlunarc6decayc29.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadpriorguardlunarc6decayc29.DefaultParams,
		stableleadpriorguardlunarc6decayc29.DecodeParams,
		func(params *stableleadpriorguardlunarc6decayc29.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadpriorguardlunarc6decayc29.Step,
		nil,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadpriorguardlunarc6decayc29.SignalSymbol}
	entry.MutateSpawnPoint = func(params any, mutate func(*quant.SpawnPoint)) (any, error) {
		typed, err := castParams[stableleadpriorguardlunarc6decayc29.Params](manifest.StrategyID, params)
		if err != nil {
			return nil, err
		}
		mutate(&typed.SpawnPoint)
		typed.SpawnPoint = stableleadpriorguardlunarc6decayc29.NormalizeSpawnPoint(typed.SpawnPoint)
		return typed, nil
	}
	entry.SpawnPoint = func(params any) (quant.SpawnPoint, error) {
		typed, err := castParams[stableleadpriorguardlunarc6decayc29.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.SpawnPoint{}, err
		}
		return stableleadpriorguardlunarc6decayc29.NormalizeSpawnPoint(typed.SpawnPoint), nil
	}
	entry.RunStep = func(input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
		typed, err := castParams[stableleadpriorguardlunarc6decayc29.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.StrategyOutput{}, err
		}
		typed.SpawnPoint = stableleadpriorguardlunarc6decayc29.NormalizeSpawnPoint(typed.SpawnPoint)
		return stableleadpriorguardlunarc6decayc29.Step(input, typed), nil
	}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadpriorguardlunarc6decayc29.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		typed.SpawnPoint = stableleadpriorguardlunarc6decayc29.NormalizeSpawnPoint(typed.SpawnPoint)
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadpriorguardlunarc6decayc29.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stableleadpriorguardlunarc6decayc29.SignalSymbol)
		}
		return backtest.RunStableleadPriorGuardLunarC6DecayC29BacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadPriorGuardShortCapEntry() Entry {
	manifest := stableleadpriorguardshortcap.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadpriorguardshortcap.DefaultParams,
		stableleadpriorguardshortcap.DecodeParams,
		func(params *stableleadpriorguardshortcap.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadpriorguardshortcap.Step,
		nil,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadpriorguardshortcap.SignalSymbol}
	entry.MutateSpawnPoint = func(params any, mutate func(*quant.SpawnPoint)) (any, error) {
		typed, err := castParams[stableleadpriorguardshortcap.Params](manifest.StrategyID, params)
		if err != nil {
			return nil, err
		}
		mutate(&typed.SpawnPoint)
		typed.SpawnPoint = stableleadpriorguardshortcap.NormalizeSpawnPoint(typed.SpawnPoint)
		return typed, nil
	}
	entry.SpawnPoint = func(params any) (quant.SpawnPoint, error) {
		typed, err := castParams[stableleadpriorguardshortcap.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.SpawnPoint{}, err
		}
		return stableleadpriorguardshortcap.NormalizeSpawnPoint(typed.SpawnPoint), nil
	}
	entry.RunStep = func(input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
		typed, err := castParams[stableleadpriorguardshortcap.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.StrategyOutput{}, err
		}
		typed.SpawnPoint = stableleadpriorguardshortcap.NormalizeSpawnPoint(typed.SpawnPoint)
		return stableleadpriorguardshortcap.Step(input, typed), nil
	}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadpriorguardshortcap.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		typed.SpawnPoint = stableleadpriorguardshortcap.NormalizeSpawnPoint(typed.SpawnPoint)
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadpriorguardshortcap.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stableleadpriorguardshortcap.SignalSymbol)
		}
		return backtest.RunStableleadPriorGuardShortCapBacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadPriorGuardShortCapLoopEntry() Entry {
	manifest := stableleadpriorguardshortcaploop.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadpriorguardshortcaploop.DefaultParams,
		stableleadpriorguardshortcaploop.DecodeParams,
		func(params *stableleadpriorguardshortcaploop.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadpriorguardshortcaploop.Step,
		nil,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadpriorguardshortcaploop.SignalSymbol}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadpriorguardshortcaploop.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		if typed.SpawnPoint.Risk.MinOrderUSDT <= 0 {
			typed.SpawnPoint.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
		}
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadpriorguardshortcaploop.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stableleadpriorguardshortcaploop.SignalSymbol)
		}
		return backtest.RunStableleadPriorGuardShortCapLoopBacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadPriorGuardCap015LoopEntry() Entry {
	manifest := stableleadpriorguardcap015loop.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadpriorguardcap015loop.DefaultParams,
		stableleadpriorguardcap015loop.DecodeParams,
		func(params *stableleadpriorguardcap015loop.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadpriorguardcap015loop.Step,
		nil,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadpriorguardcap015loop.SignalSymbol}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadpriorguardcap015loop.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		if typed.SpawnPoint.Risk.MinOrderUSDT <= 0 {
			typed.SpawnPoint.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
		}
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadpriorguardcap015loop.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stableleadpriorguardcap015loop.SignalSymbol)
		}
		return backtest.RunStableleadPriorGuardCap015LoopBacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadPriorGuardCap60ScoreEntry() Entry {
	manifest := stableleadpriorguardcap60score.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadpriorguardcap60score.DefaultParams,
		stableleadpriorguardcap60score.DecodeParams,
		func(params *stableleadpriorguardcap60score.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadpriorguardcap60score.Step,
		nil,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadpriorguardcap60score.SignalSymbol}
	entry.MutateSpawnPoint = func(params any, mutate func(*quant.SpawnPoint)) (any, error) {
		typed, err := castParams[stableleadpriorguardcap60score.Params](manifest.StrategyID, params)
		if err != nil {
			return nil, err
		}
		mutate(&typed.SpawnPoint)
		typed.SpawnPoint = stableleadpriorguardcap60score.NormalizeSpawnPoint(typed.SpawnPoint)
		return typed, nil
	}
	entry.SpawnPoint = func(params any) (quant.SpawnPoint, error) {
		typed, err := castParams[stableleadpriorguardcap60score.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.SpawnPoint{}, err
		}
		return stableleadpriorguardcap60score.NormalizeSpawnPoint(typed.SpawnPoint), nil
	}
	entry.RunStep = func(input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
		typed, err := castParams[stableleadpriorguardcap60score.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.StrategyOutput{}, err
		}
		typed.SpawnPoint = stableleadpriorguardcap60score.NormalizeSpawnPoint(typed.SpawnPoint)
		return stableleadpriorguardcap60score.Step(input, typed), nil
	}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadpriorguardcap60score.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		typed.SpawnPoint = stableleadpriorguardcap60score.NormalizeSpawnPoint(typed.SpawnPoint)
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadpriorguardcap60score.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stableleadpriorguardcap60score.SignalSymbol)
		}
		return backtest.RunStableleadPriorGuardCap60ScoreBacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newStableleadPriorGuardCap60Cooldown9Entry() Entry {
	manifest := stableleadpriorguardcap60cooldown9.Manifest
	entry := newSpotEntry(
		manifest,
		stableleadpriorguardcap60cooldown9.DefaultParams,
		stableleadpriorguardcap60cooldown9.DecodeParams,
		func(params *stableleadpriorguardcap60cooldown9.Params) *quant.SpawnPoint { return &params.SpawnPoint },
		stableleadpriorguardcap60cooldown9.Step,
		nil,
	)
	entry.BacktestAuxiliarySymbols = []string{stableleadpriorguardcap60cooldown9.SignalSymbol}
	entry.MutateSpawnPoint = func(params any, mutate func(*quant.SpawnPoint)) (any, error) {
		typed, err := castParams[stableleadpriorguardcap60cooldown9.Params](manifest.StrategyID, params)
		if err != nil {
			return nil, err
		}
		mutate(&typed.SpawnPoint)
		typed.SpawnPoint = stableleadpriorguardcap60cooldown9.NormalizeSpawnPoint(typed.SpawnPoint)
		return typed, nil
	}
	entry.SpawnPoint = func(params any) (quant.SpawnPoint, error) {
		typed, err := castParams[stableleadpriorguardcap60cooldown9.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.SpawnPoint{}, err
		}
		return stableleadpriorguardcap60cooldown9.NormalizeSpawnPoint(typed.SpawnPoint), nil
	}
	entry.RunStep = func(input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
		typed, err := castParams[stableleadpriorguardcap60cooldown9.Params](manifest.StrategyID, params)
		if err != nil {
			return quant.StrategyOutput{}, err
		}
		typed.SpawnPoint = stableleadpriorguardcap60cooldown9.NormalizeSpawnPoint(typed.SpawnPoint)
		return stableleadpriorguardcap60cooldown9.Step(input, typed), nil
	}
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[stableleadpriorguardcap60cooldown9.Params](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		typed.SpawnPoint = stableleadpriorguardcap60cooldown9.NormalizeSpawnPoint(typed.SpawnPoint)
		stableBars, ok := backtestAuxiliaryBarsFromContext(ctx, stableleadpriorguardcap60cooldown9.SignalSymbol)
		if !ok {
			return backtest.Metrics{}, fmt.Errorf("%s requires auxiliary %s 1d bars", manifest.StrategyID, stableleadpriorguardcap60cooldown9.SignalSymbol)
		}
		return backtest.RunStableleadPriorGuardCap60ScoreBacktestWithStableBars(ctx, bars, stableBars, evalStartMS, typed, defaultLotStep, defaultLotMin)
	}
	return entry
}

func newSpotEntryWithExecutionLag[P any](
	manifest strategy.Manifest,
	defaultParams func() P,
	decodeParams func([]byte) (P, error),
	spawnPoint func(*P) *quant.SpawnPoint,
	step func(quant.StrategyInput, P) quant.StrategyOutput,
	newEvolvable func() ga.EvolvableStrategy,
	executionLagBars int,
) Entry {
	entry := newSpotEntry(manifest, defaultParams, decodeParams, spawnPoint, step, newEvolvable)
	entry.RunBacktest = func(ctx context.Context, bars []quant.Bar, evalStartMS int64, params any) (backtest.Metrics, error) {
		typed, err := castParams[P](manifest.StrategyID, params)
		if err != nil {
			return backtest.Metrics{}, err
		}
		point := *spawnPoint(&typed)
		if point.Risk.MinOrderUSDT <= 0 {
			point.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
		}
		return backtest.RunSpotStrategyBacktestWithExecutionLag(ctx, bars, evalStartMS, point, func(input quant.StrategyInput) quant.StrategyOutput {
			return step(input, typed)
		}, defaultLotStep, defaultLotMin, executionLagBars)
	}
	return entry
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
