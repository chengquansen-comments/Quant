// Package ms275ereview hosts the read-only portfolio service; no exchange or database access.
package ms275ereview

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/saas/strategyregistry"
	"quantsaas/internal/strategies/ms275e"
)

func Serve(ctx context.Context, mode string, in io.Reader, out io.Writer) error {
	p := ms275e.DefaultParams()
	switch mode {
	case "backtest":
		_, err := strategyregistry.RunBacktest(backtest.WithMS275E(ctx, backtest.PortfolioPipe{Input: in, Output: out}), ms275e.StrategyID, nil, 0, p)
		return err
	case "review":
		dec := json.NewDecoder(in)
		dec.DisallowUnknownFields()
		enc := json.NewEncoder(out)
		var s ms275e.State
		if err := dec.Decode(&s); err != nil {
			return err
		}
		if s.Phase != "" && s.Phase != "basket" {
			return errors.New("只接受上期完整收盘状态")
		}
		if err := enc.Encode(struct{}{}); err != nil {
			return err
		}
		for {
			if err := ctx.Err(); err != nil {
				return err
			}
			var e ms275e.Event
			if err := dec.Decode(&e); err != nil {
				return err
			}
			next, y, err := strategyregistry.RunMS275EEvent(s, e, p)
			if err != nil {
				return err
			}
			s = next
			if err := enc.Encode(backtest.Reply{State: &s, Decision: &y}); err != nil {
				return err
			}
			if s.Phase == "basket" {
				return nil
			}
		}
	default:
		return errors.New("只支持 review 或 backtest")
	}
}
