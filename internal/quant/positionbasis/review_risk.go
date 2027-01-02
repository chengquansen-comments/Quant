package positionbasis

import (
	"errors"
	"math"
	"math/big"
)

// Worst case includes every existing holding, reserved stock and outstanding
// addition. No pending sale or proposed reduction funds a new purchase.
func stressLimit(limit Limits, notional float64) (float64, bool) {
	if notional == 0 {
		return 0, true
	}
	if limit.Shock == 0 || !finite(limit.Shock) || 1+1.3*limit.Shock <= 0 || len(limit.Tiers) == 0 {
		return 0, false
	}
	worst := notional * (1 + 1.3*limit.Shock)
	prior, priorRate, priorOffset := 0., 0., 0.
	cost := -1.
	for _, tier := range limit.Tiers {
		upper, rate, offset := tier[0], tier[1], tier[2]
		if !finite(upper) || !finite(rate) || !finite(offset) || upper <= prior || rate < 0 || rate > 1 || offset < 0 ||
			prior*rate-offset+1e-7 < prior*priorRate-priorOffset {
			return 0, false
		}
		if cost < 0 && worst <= upper {
			cost = worst*rate - offset
		}
		prior, priorRate, priorOffset = upper, rate, offset
	}
	if cost < 0 {
		return 0, false
	}
	return notional*math.Abs(limit.Shock)*1.3 + cost*1.05, true
}
func finite(v float64) bool      { return !math.IsNaN(v) && !math.IsInf(v, 0) }
func asFloat(x *big.Rat) float64 { v, _ := x.Float64(); return v }

// Check before sharing the budget, then again after risk scaling and lot rounding.
// This is only about new proposals. Existing obligations always remain in fixed.
func proposalPrice(l OrderLine, q *big.Rat, spec Limits) (*big.Rat, string, error) {
	minQty, err := number(spec.MinimumQty)
	minUSD, err2 := number(spec.Minimum)
	if err != nil || err2 != nil || minQty.Sign() <= 0 || minUSD.Sign() < 0 {
		return nil, "合约门槛待核", nil
	}
	if absRat(q).Cmp(minQty) < 0 {
		return nil, "低于最小数量", nil
	}
	if spec.Limit == "" || spec.QuoteSide != l.Side || spec.BookMS <= 0 {
		return nil, "该方向的 Maker 参考价待核", nil
	}
	px, err := number(spec.Limit)
	if err != nil || px.Sign() <= 0 {
		return nil, "限价无效", errors.New("限价无效")
	}
	if !l.ReduceOnly && new(big.Rat).Mul(absRat(q), px).Cmp(minUSD) < 0 {
		return nil, "低于最低名义额", nil
	}
	return px, "", nil
}

func applyRisk(f Frame, out *Review) error {
	eq, _ := number(f.Equity)
	available, e := number(f.Available)
	if e != nil {
		return errors.New("可用保证金未核实")
	}
	type charge struct {
		fixed, add, margin float64
		spec               Limits
	}
	charges := make([]charge, len(out.Lines))
	for i, l := range out.Lines {
		held, _ := number(l.AccountHeld)
		pending, _ := number(l.Pending)
		mark, _ := number(l.Mark)
		req, _ := number(l.Requested)
		spec := f.Review.Limits[l.Symbol]
		fixed := asFloat(absRat(held)) * asFloat(mark)
		if held.Sign() == 0 || held.Sign() == pending.Sign() {
			obligation := asFloat(absRat(pending)) * asFloat(mark)
			if spec.PendingUSD != "" {
				open, err := number(spec.PendingUSD)
				if err != nil || open.Sign() < 0 {
					return errors.New("在途名义金额无效")
				}
				obligation = math.Max(obligation, asFloat(open))
			}
			fixed += obligation
		}
		add := 0.
		if req.Sign() != 0 {
			price, reason, err := proposalPrice(l, req, spec)
			if err != nil {
				return err
			}
			if reason != "" {
				out.Lines[i].Reason = reason
			} else if !l.ReduceOnly {
				add = asFloat(absRat(req)) * math.Max(asFloat(mark), asFloat(price))
			}
		}
		if spec.InitialRate <= 0 || spec.InitialRate > 1 || !finite(spec.InitialRate) {
			spec.InitialRate = 1
		}
		charges[i] = charge{fixed, add, add * spec.InitialRate, spec}
	}
	measure := func(ratio float64) (float64, float64, bool) {
		loss, margin := 0., 0.
		for _, c := range charges {
			stress, ok := stressLimit(c.spec, c.fixed+ratio*c.add)
			if !ok {
				return 0, 0, false
			}
			loss += stress
			margin += ratio * c.margin
		}
		return loss / asFloat(eq), margin, true
	}
	allowed := func(x float64) bool {
		risk, m, ok := measure(x)
		return ok && risk <= out.RiskMax && m <= math.Max(0, asFloat(available))
	}
	factor := 1.
	before, _, ok := measure(0)
	if ok {
		out.RiskBefore = &before
	}
	if !ok {
		factor = 0
		out.Warnings = append(out.Warnings, "已有风险或档位未核实，仅列减仓")
	} else if !allowed(1) {
		lo, hi := 0., 1.
		for i := 0; i < 50; i++ {
			mid := (lo + hi) / 2
			if allowed(mid) {
				lo = mid
			} else {
				hi = mid
			}
		}
		factor = lo
		out.Warnings = append(out.Warnings, "新增部分受压力上限、保证金或合约档位限制，完整目标保留")
	}
	if out.RiskMax < asFloatMust(out.Policy.RiskPercent)/100 {
		out.Warnings = append(out.Warnings, "按更严格的组合压力上限核算")
	}
	for i := range out.Lines {
		l := &out.Lines[i]
		q, _ := number(l.Requested)
		wanted, _ := number(l.Delta)
		step, _ := number(l.Step)
		original := new(big.Rat).Set(q)
		if l.Reason != "" {
			q.SetInt64(0)
		}
		if !l.ReduceOnly && factor < 1 && q.Sign() != 0 {
			q = lots(q.Mul(q, new(big.Rat).SetFloat64(factor)), step)
			l.Reason = "风险限额缩量"
		}
		if q.Sign() != 0 {
			px, reason, err := proposalPrice(*l, q, charges[i].spec)
			if err != nil {
				return err
			}
			if reason != "" {
				l.Reason = reason
				q.SetInt64(0)
			} else {
				l.Limit = show(px)
				l.Notional = show(new(big.Rat).Mul(absRat(q), px))
				l.BookMS = charges[i].spec.BookMS
			}
		}
		if original.Sign() != 0 {
			x := asFloat(new(big.Rat).Quo(q, original))
			charges[i].add *= x
			charges[i].margin *= x
		}
		l.Allowed = show(q)
		l.Remainder = show(wanted.Sub(wanted, q))
	}
	after, m, valid := measure(1)
	if valid {
		out.RiskAfter = &after
		out.Margin = show(new(big.Rat).SetFloat64(m))
		if m > math.Max(0, asFloat(available))+1e-7 || after > math.Max(before, out.RiskMax)+1e-10 {
			return errors.New("批次风险复核失败")
		}
	}
	return nil
}
func asFloatMust(s string) float64 { v, _ := number(s); return asFloat(v) }
