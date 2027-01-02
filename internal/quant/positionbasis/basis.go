// Package positionbasis sizes read-only contract targets. It has no I/O or execution hooks.
package positionbasis

import (
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"math/big"
	"regexp"
	"sort"
	"strings"
	"time"
)

const (
	Unified = "unified"
	Dated   = "dated"
	Version = "position-basis@1.0.0"
)

type Selection struct {
	Mode string `json:"mode"`
	Date string `json:"start_date,omitempty"`
	Seed string `json:"initial_usdt,omitempty"`
}

// Curve contains one verified, transfer-neutral strategy series, never account equity.
type Close struct {
	Day      string `json:"day"`
	NAV      string `json:"nav"`
	Previous string `json:"previous"`
}
type Leg struct {
	Symbol  string `json:"symbol"`
	Weight  string `json:"weight"`
	Mark    string `json:"mark"`
	Step    string `json:"step"`
	Held    string `json:"held"`
	Pending string `json:"pending"` // signed, unfilled only
}
type Frame struct {
	Version      string        `json:"version"`
	Strategy     string        `json:"strategy"`
	Registration string        `json:"registration"`
	Receipt      string        `json:"receipt"`
	Day          string        `json:"day"`
	AsOf         int64         `json:"as_of_ms"`
	Equity       string        `json:"actual_equity"`
	Available    string        `json:"available_usdt"`
	Curve        []Close       `json:"curve"`
	Legs         []Leg         `json:"legs"`
	Review       *ReviewInputs `json:"review,omitempty"`
}
type ResultLeg struct {
	Leg
	TargetUSDT     string `json:"target_usdt"`
	TargetQuantity string `json:"target_quantity"`
	Delta          string `json:"delta"`
	After          string `json:"after"`
}
type Preview struct {
	Selection     Selection   `json:"selection"`
	Effective     string      `json:"effective_date,omitempty"`
	Day           string      `json:"day"`
	Strategy      string      `json:"strategy"`
	Receipt       string      `json:"receipt"`
	BasisID       string      `json:"basis_id"`
	AsOf          int64       `json:"as_of_ms"`
	Equity        string      `json:"actual_equity"`
	Available     string      `json:"available_usdt"`
	Capital       string      `json:"capital_usdt"`
	Factor        string      `json:"net_growth,omitempty"`
	Gross         string      `json:"gross_target_usdt"`
	GrossToEquity string      `json:"gross_to_equity"`
	Legs          []ResultLeg `json:"legs"`
	OrdersEnabled bool        `json:"orders_enabled"`
}

var amount = regexp.MustCompile(`^-?(0|[1-9][0-9]{0,17})(\.[0-9]{1,24})?$`)
var symbol = regexp.MustCompile(`^[A-Z0-9]{2,18}USDT$`)

func number(s string) (*big.Rat, error) {
	if !amount.MatchString(s) {
		return nil, errors.New("金额、权重或数量格式无效")
	}
	v, ok := new(big.Rat).SetString(s)
	if !ok {
		return nil, errors.New("数值无效")
	}
	return v, nil
}
func show(x *big.Rat) string {
	s := strings.TrimRight(strings.TrimRight(x.FloatString(24), "0"), ".")
	if s == "-0" {
		return "0"
	}
	return s
}
func dateOK(s string) bool {
	d, e := time.Parse("2006-01-02", s)
	return e == nil && d.Year() > 0 && s == d.Format("2006-01-02")
}
func (s Selection) Validate() error {
	switch s.Mode {
	case Unified:
		if s.Date != "" || s.Seed != "" {
			return errors.New("统一账户模式不能携带入市参数")
		}
	case Dated:
		n, err := number(s.Seed)
		if !dateOK(s.Date) || err != nil || n.Sign() <= 0 {
			return errors.New("请填写有效的入市日期和正数本金")
		}
	default:
		return errors.New("请选择仓位资金基准")
	}
	return nil
}

func capital(f Frame, s Selection, eq *big.Rat) (*big.Rat, string, string, error) {
	if s.Mode == Unified {
		return eq, "", "", nil
	}
	if s.Date > f.Day {
		return nil, "", "", errors.New("指定日期尚无已完成的共同收盘")
	}
	c := f.Curve
	if len(c) == 0 || c[len(c)-1].Day != f.Day {
		return nil, "", "", errors.New("策略净值未覆盖最新信号日")
	}
	if s.Date < c[0].Day && (!dateOK(c[0].Previous) || s.Date <= c[0].Previous || c[0].Previous >= c[0].Day) {
		return nil, "", "", fmt.Errorf("净值历史不足，最早可核实收盘为 %s", c[0].Day)
	}
	for i, p := range c {
		if !dateOK(p.Day) || (i > 0 && (p.Previous != c[i-1].Day || p.Day <= c[i-1].Day)) {
			return nil, "", "", errors.New("共同收盘净值断链")
		}
		nav, err := number(p.NAV)
		if err != nil || nav.Sign() <= 0 {
			return nil, "", "", errors.New("策略净值无效")
		}
	}
	i := sort.Search(len(c), func(i int) bool { return c[i].Day >= s.Date })
	start, _ := number(c[i].NAV)
	end, _ := number(c[len(c)-1].NAV)
	seed, _ := number(s.Seed)
	factor := new(big.Rat).Quo(end, start)
	return new(big.Rat).Mul(seed, factor), c[i].Day, show(factor), nil
}

func size(l Leg, base *big.Rat) (ResultLeg, *big.Rat, error) {
	var out ResultLeg
	x := make([]*big.Rat, 5)
	for i, s := range []string{l.Weight, l.Mark, l.Step, l.Held, l.Pending} {
		v, e := number(s)
		if e != nil {
			return out, nil, e
		}
		x[i] = v
	}
	w, mark, step, held, pending := x[0], x[1], x[2], x[3], x[4]
	if mark.Sign() <= 0 || step.Sign() <= 0 {
		return out, nil, errors.New("标记价或数量步长无效")
	}
	target := new(big.Rat).Mul(base, w)
	quantity := new(big.Rat).Quo(target, mark)
	if quantity.Sign()*held.Sign() < 0 {
		return out, nil, errors.New("反向仓位须先单独核实旧仓")
	}
	gap := new(big.Rat).Sub(quantity, held)
	if pending.Sign() != 0 && (pending.Sign() != gap.Sign() || new(big.Rat).Abs(pending).Cmp(new(big.Rat).Abs(gap)) > 0) {
		return out, nil, errors.New("挂单与新目标冲突或超量，先核实旧单")
	}
	units := new(big.Rat).Quo(new(big.Rat).Sub(gap, pending), step)
	count := new(big.Int).Quo(units.Num(), units.Denom())
	delta := new(big.Rat).Mul(new(big.Rat).SetInt(count), step)
	after := new(big.Rat).Add(new(big.Rat).Add(held, pending), delta)
	return ResultLeg{l, show(target), show(quantity), show(delta), show(after)}, target, nil
}

// Calculate projects one verified weight vector. It cannot approve orders or change a ledger.
func Calculate(f Frame, s Selection) (Preview, error) {
	var p Preview
	if err := s.Validate(); err != nil {
		return p, err
	}
	if !dateOK(f.Day) || f.Strategy == "" || f.Registration == "" || f.Receipt == "" || f.Version != Version || f.AsOf <= 0 || len(f.Legs) == 0 {
		return p, errors.New("缺少可核实的策略、时间或持仓")
	}
	eq, err := number(f.Equity)
	if err != nil || eq.Sign() <= 0 {
		return p, errors.New("实际权益无效")
	}
	if _, err = number(f.Available); err != nil {
		return p, errors.New("可用余额未核实")
	}
	base, eff, factor, err := capital(f, s, eq)
	if err != nil {
		return p, err
	}
	if s.Mode == Dated {
		seed, _ := number(s.Seed)
		s.Seed = show(seed)
	}
	source, _ := json.Marshal([]any{Version, s, f.Strategy, f.Registration, f.Receipt, f.Day, eff, base.RatString()})
	p = Preview{Selection: s, Effective: eff, Day: f.Day, Strategy: f.Strategy, Receipt: f.Receipt,
		BasisID: fmt.Sprintf("%x", sha256.Sum256(source)), AsOf: f.AsOf, Equity: f.Equity, Available: f.Available,
		Capital: show(base), Factor: factor, Legs: make([]ResultLeg, 0, len(f.Legs))}
	gross := new(big.Rat)
	seen := map[string]bool{}
	for _, l := range f.Legs {
		if !symbol.MatchString(l.Symbol) || seen[l.Symbol] {
			return Preview{}, errors.New("标的重复或无效")
		}
		seen[l.Symbol] = true
		row, v, e := size(l, base)
		if e != nil {
			return Preview{}, fmt.Errorf("%s %w", l.Symbol, e)
		}
		gross.Add(gross, new(big.Rat).Abs(v))
		p.Legs = append(p.Legs, row)
	}
	p.Gross = show(gross)
	p.GrossToEquity = show(new(big.Rat).Quo(gross, eq))
	return p, nil
}

// Refresh recomputes inventory and marks for a saved preview. Never accept a
// caller-supplied sizing mode during a refresh, or reuse a previous signal.
func Refresh(previous Preview, fresh Frame) (Preview, error) {
	if previous.OrdersEnabled || previous.BasisID == "" || previous.Strategy != fresh.Strategy ||
		previous.Receipt != fresh.Receipt || previous.Day != fresh.Day || fresh.AsOf < previous.AsOf {
		return Preview{}, errors.New("检阅版本、收据或快照已变更，须重新试算")
	}
	out, err := Calculate(fresh, previous.Selection)
	if err != nil {
		return Preview{}, err
	}
	if previous.Selection.Mode == Dated && previous.BasisID != out.BasisID {
		return Preview{}, errors.New("指定日期的策略净值发生变化，须重新试算")
	}
	return out, nil
}
