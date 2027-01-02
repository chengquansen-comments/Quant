package positionbasis

import (
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"math/big"
	"strings"
)

const Manual = "manual"
const Automatic = "automatic"

type Policy struct {
	Selection   Selection         `json:"selection"`
	RiskPercent string            `json:"risk_percent"`
	Reserved    map[string]string `json:"reserved"`
	Mode        string            `json:"execution_mode"`
}

type ReplayPeriod struct {
	Day      string `json:"day"`
	Previous string `json:"previous"`
	Opening  string `json:"opening_usdt"`
	Gross    string `json:"gross_pnl_usdt"`
	Costs    string `json:"costs_usdt"`
	Funding  string `json:"funding_pnl_usdt"`
}
type FlatPath struct {
	Registration string            `json:"registration"`
	Strategy     string            `json:"strategy"`
	Requested    string            `json:"requested"`
	Seed         string            `json:"seed"`
	Effective    string            `json:"effective"`
	Prior        string            `json:"prior"`
	WarmThrough  string            `json:"warm_through"`
	Initial      string            `json:"initial"`
	Cost         string            `json:"cost"`
	Proof        string            `json:"proof"`
	Periods      []ReplayPeriod    `json:"periods"`
	Weights      map[string]string `json:"weights"`
}

type Limits struct {
	Shock       float64      `json:"shock"`
	Tiers       [][3]float64 `json:"tiers"`
	InitialRate float64      `json:"initial_rate"`
	PendingUSD  string       `json:"pending_open_usdt,omitempty"`
	Minimum     string       `json:"minimum"`
	MinimumQty  string       `json:"minimum_qty"`
	Limit       string       `json:"limit,omitempty"`
	QuoteSide   string       `json:"quote_side,omitempty"`
	BookMS      int64        `json:"book_ms,omitempty"`
}
type ReviewInputs struct {
	Paths  []FlatPath        `json:"paths,omitempty"`
	Limits map[string]Limits `json:"limits,omitempty"`
}
type OrderLine struct {
	ResultLeg
	AccountHeld string `json:"account_held"`
	Reserved    string `json:"reserved"`
	AccountGoal string `json:"account_goal"`
	Requested   string `json:"requested"`
	Allowed     string `json:"allowed"`
	Remainder   string `json:"remainder"`
	Side        string `json:"side"`
	ReduceOnly  bool   `json:"reduce_only"`
	Reason      string `json:"reason,omitempty"`
	Limit       string `json:"limit,omitempty"`
	Notional    string `json:"notional,omitempty"`
	BookMS      int64  `json:"book_ms,omitempty"`
}
type Review struct {
	Policy        Policy      `json:"policy"`
	Revision      uint64      `json:"revision"`
	Strategy      string      `json:"strategy"`
	Registration  string      `json:"registration"`
	Receipt       string      `json:"receipt"`
	AsOf          int64       `json:"as_of_ms"`
	Day           string      `json:"day"`
	Effective     string      `json:"effective,omitempty"`
	Capital       string      `json:"capital_usdt"`
	Equity        string      `json:"actual_equity"`
	Available     string      `json:"available_usdt"`
	Total         string      `json:"target_gross_usdt"`
	Ratio         string      `json:"gross_to_equity"`
	RiskMax       float64     `json:"risk_max"`
	RiskBefore    *float64    `json:"risk_before"`
	RiskAfter     *float64    `json:"risk_after"`
	Margin        string      `json:"new_margin_usdt,omitempty"`
	Portion       string      `json:"portion_percent"`
	Lines         []OrderLine `json:"lines"`
	Warnings      []string    `json:"warnings"`
	PreviewID     string      `json:"preview_id"`
	OrdersEnabled bool        `json:"orders_enabled"`
}

func DefaultPolicy() Policy {
	return Policy{Selection: Selection{Mode: Unified}, RiskPercent: "80", Reserved: map[string]string{}, Mode: Manual}
}
func percent(s string) (*big.Rat, error) {
	v, e := number(s)
	if e != nil || v.Sign() <= 0 || v.Cmp(big.NewRat(100, 1)) > 0 {
		return nil, errors.New("百分比必须大于 0 且不超过 100")
	}
	return v.Quo(v, big.NewRat(100, 1)), nil
}
func (p Policy) Validate() error {
	if p.Mode != Manual {
		return errors.New("当前仅开放人工模拟确认，自动模式未开放")
	}
	if err := p.Selection.Validate(); err != nil {
		return err
	}
	if _, e := percent(p.RiskPercent); e != nil {
		return e
	}
	for k, s := range p.Reserved {
		v, e := number(s)
		if !symbol.MatchString(k) || e != nil || v.Sign() == 0 {
			return errors.New("保留量须为有效的有符号非零数量")
		}
	}
	return nil
}

// ReplayCapital starts flat after warm-up. Each next period must actually have
// been run at the preceding closing capital. Deposits and account PnL cannot enter.
func ReplayCapital(f Frame, sel Selection, run FlatPath) (string, error) {
	if sel.Mode != Dated || sel.Validate() != nil || run.Strategy != f.Strategy || run.Registration != f.Registration ||
		run.Cost != "main" || run.Initial != "flat" || run.Proof == "" || sel.Date != run.Requested || !dateOK(run.Effective) ||
		!dateOK(run.Prior) || run.WarmThrough != run.Prior || run.Prior >= sel.Date || run.Effective < sel.Date || run.Effective > f.Day {
		return "", errors.New("独立入市路径、预热或日期不符")
	}
	seed, _ := number(sel.Seed)
	cash, err := number(run.Seed)
	if err != nil || cash.Cmp(seed) != 0 {
		return "", errors.New("独立回放起始金额不一致")
	}
	last := run.Effective
	for _, r := range run.Periods {
		if !dateOK(r.Day) || r.Previous != last || r.Day <= last || r.Day > f.Day {
			return "", errors.New("独立入市日期不连续")
		}
		start, e := number(r.Opening)
		if e != nil || start.Cmp(cash) != 0 {
			return "", errors.New("期初资金与上一期净权益不符")
		}
		gross, e1 := number(r.Gross)
		cost, e2 := number(r.Costs)
		funding, e3 := number(r.Funding)
		if e1 != nil || e2 != nil || e3 != nil || cost.Sign() < 0 {
			return "", errors.New("独立净损益证据无效")
		}
		cash.Add(cash, gross).Sub(cash, cost).Add(cash, funding)
		if cash.Sign() <= 0 {
			return "", errors.New("独立权益已耗尽")
		}
		last = r.Day
	}
	if last != f.Day {
		return "", errors.New("独立回放未覆盖信号日")
	}
	return show(cash), nil
}

func buildTargets(f Frame, p Policy) (Frame, string, string, error) {
	if p.Selection.Mode == Unified {
		return f, f.Equity, "", nil
	}
	seed, _ := number(p.Selection.Seed)
	var chosen *FlatPath
	for i := range f.Review.Paths {
		v := &f.Review.Paths[i]
		a, e := number(v.Seed)
		if v.Requested != p.Selection.Date || e != nil || a.Cmp(seed) != 0 {
			continue
		}
		if chosen != nil {
			return Frame{}, "", "", errors.New("存在多个相同起点的独立回放")
		}
		chosen = v
	}
	if chosen == nil {
		return Frame{}, "", "", errors.New("尚缺该日期、本金的空仓起步回放，未改用账户权益")
	}
	cash, e := ReplayCapital(f, p.Selection, *chosen)
	if e != nil {
		return Frame{}, "", "", e
	}
	f.Legs = append([]Leg(nil), f.Legs...)
	if len(chosen.Weights) != len(f.Legs) {
		return Frame{}, "", "", errors.New("独立回放标的覆盖不完整")
	}
	for i, l := range f.Legs {
		w, ok := chosen.Weights[l.Symbol]
		if !ok {
			return Frame{}, "", "", errors.New("独立回放标的不匹配")
		}
		f.Legs[i].Weight = w
	}
	return f, cash, chosen.Effective, nil
}
func absRat(v *big.Rat) *big.Rat { return new(big.Rat).Abs(v) }
func lots(n, step *big.Rat) *big.Rat {
	count := new(big.Rat).Quo(n, step)
	return new(big.Rat).Mul(new(big.Rat).SetInt(new(big.Int).Quo(count.Num(), count.Denom())), step)
}
func reserveInventory(f Frame, p Policy) (Frame, error) {
	f.Legs = append([]Leg(nil), f.Legs...)
	count := 0
	for i, l := range f.Legs {
		z, ok := p.Reserved[l.Symbol]
		if !ok {
			continue
		}
		count++
		keep, _ := number(z)
		pos, e := number(l.Held)
		step, e2 := number(l.Step)
		w, ew := number(l.Weight)
		if ew != nil || w.Sign()*keep.Sign() < 0 {
			return Frame{}, fmt.Errorf("%s 策略目标与保留方向冲突，须独立核对", l.Symbol)
		}
		if e != nil || e2 != nil || step.Sign() <= 0 || pos.Sign() != keep.Sign() || absRat(keep).Cmp(absRat(pos)) > 0 || lots(keep, step).Cmp(keep) != 0 {
			return Frame{}, fmt.Errorf("%s 保留仓必须与实仓同向、不超实仓且符合步长", l.Symbol)
		}
		f.Legs[i].Held = show(new(big.Rat).Sub(pos, keep))
	}
	if count != len(p.Reserved) {
		return Frame{}, errors.New("保留仓包含当前账户未核实的标的")
	}
	return f, nil
}
func BuildReview(f Frame, p Policy, portion string, revision uint64, scope string) (Review, error) {
	var out Review
	if err := p.Validate(); err != nil {
		return out, err
	}
	part, err := percent(portion)
	if err != nil {
		return out, err
	}
	risk, _ := percent(p.RiskPercent)
	if f.Review == nil {
		return out, errors.New("尚缺组合核验输入，请先同步账户")
	}
	adjusted, cash, effective, err := buildTargets(f, p)
	if err != nil {
		return out, err
	}
	adjusted, err = reserveInventory(adjusted, p)
	if err != nil {
		return out, err
	}
	// Use only the independently settled capital and matching weights for sizing.
	// All risk checks below use the unchanged real account.
	adjusted.Equity = cash
	preview, err := Calculate(adjusted, Selection{Mode: Unified})
	if err != nil {
		return out, err
	}
	equity, e := number(f.Equity)
	if e != nil || equity.Sign() <= 0 {
		return out, errors.New("实际权益无效")
	}
	limit, _ := risk.Float64()
	out = Review{Policy: p, Revision: revision, Strategy: f.Strategy, Registration: f.Registration, Receipt: f.Receipt,
		AsOf: f.AsOf, Day: f.Day, Effective: effective, Capital: cash, Equity: f.Equity, Available: f.Available, Total: preview.Gross,
		RiskMax: min(limit, 0.8), Portion: portion, Warnings: []string{}}
	gross := new(big.Rat)
	for i, q := range preview.Legs {
		delta, _ := number(q.Delta)
		step, _ := number(q.Step)
		after, _ := number(q.After)
		res := new(big.Rat)
		if s, ok := p.Reserved[q.Symbol]; ok {
			res, _ = number(s)
		}
		held, _ := number(q.Held)
		qty := lots(new(big.Rat).Mul(delta, part), step)
		line := OrderLine{ResultLeg: q, AccountHeld: f.Legs[i].Held, Reserved: show(res),
			AccountGoal: show(new(big.Rat).Add(after, res)), Requested: show(qty), Allowed: "0", Side: "HOLD",
			ReduceOnly: qty.Sign()*held.Sign() < 0}
		if qty.Sign() > 0 {
			line.Side = "BUY"
		} else if qty.Sign() < 0 {
			line.Side = "SELL"
		}
		if delta.Sign() != 0 && qty.Sign() == 0 {
			line.Reason = "本次比例不足一个数量步长"
		}
		mark, _ := number(q.Mark)
		t, _ := number(q.TargetUSDT)
		gross.Add(gross, absRat(t.Add(t, new(big.Rat).Mul(res, mark))))
		out.Lines = append(out.Lines, line)
	}
	out.Ratio = show(gross.Quo(gross, equity))
	if err = applyRisk(f, &out); err != nil {
		return Review{}, err
	}
	if strings.TrimSpace(scope) == "" {
		return Review{}, errors.New("缺少账户归属")
	}
	buf, err := json.Marshal([]any{"portfolio-review@2.0.0", scope, revision, f, p, portion})
	if err != nil {
		return Review{}, err
	}
	out.PreviewID = fmt.Sprintf("%x", sha256.Sum256(buf))
	return out, nil
}
