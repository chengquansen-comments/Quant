package strategyregistry

import (
	"context"
	"errors"
	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/ms275e"
)

func ms275eEntry() Entry {
	return Entry{
		Manifest:      ms275e.Manifest,
		DefaultParams: func() any { return ms275e.DefaultParams() },
		DecodeParams:  func(data []byte) (any, error) { return ms275e.DecodeParams(data) },
		RunStep: func(input quant.StrategyInput, params any) (quant.StrategyOutput, error) {
			event, ok := input.RuntimeState["event"].(ms275e.Event)
			state, okState := input.RuntimeState["state"].(ms275e.State)
			p, okParams := params.(ms275e.Params)
			if !ok || !okState || !okParams || input.Symbol != ms275e.StrategyID {
				return quant.StrategyOutput{}, errors.New("需要只读 MS275E 组合事件及相邻状态")
			}
			s, y, err := ms275e.Step(state, event, p)
			if err != nil {
				return quant.StrategyOutput{}, err
			}
			return quant.StrategyOutput{RuntimeStateNext: map[string]any{"state": s}, Diagnostics: map[string]any{"decision": y}}, nil
		},
		RunBacktest: func(ctx context.Context, bars []quant.Bar, start int64, params any) (backtest.Metrics, error) {
			return backtest.RunMS275E(ctx, bars, start, func(s ms275e.State, e ms275e.Event) (ms275e.State, ms275e.Result, error) {
				p, ok := params.(ms275e.Params)
				if !ok {
					return s, ms275e.Result{}, errors.New("MS275E 只接受正式参数")
				}
				return ms275e.Step(s, e, p)
			})
		},
	}
}
func RunMS275EEvent(s ms275e.State, e ms275e.Event, params any) (ms275e.State, ms275e.Result, error) {
	in := quant.StrategyInput{Symbol: ms275e.StrategyID, RuntimeState: map[string]any{"state": s, "event": e}}
	out, err := RunStep(ms275e.StrategyID, in, params)
	if err != nil {
		return s, ms275e.Result{}, err
	}
	if len(out.Orders) != 0 {
		return s, ms275e.Result{}, errors.New("只读接口不能发出委托")
	}
	return out.RuntimeStateNext["state"].(ms275e.State), out.Diagnostics["decision"].(ms275e.Result), nil
}
