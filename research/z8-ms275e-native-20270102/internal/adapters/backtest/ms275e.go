package backtest

import (
	"context"
	"encoding/binary"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"sort"
	"time"

	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/ms275e"
)

// The exchange adapter and the decision kernel share a clock, never a future price.
type PortfolioPipe struct {
	Input  io.Reader
	Output io.Writer
}
type pipeKey struct{}

func WithMS275E(ctx context.Context, stream PortfolioPipe) context.Context {
	return context.WithValue(ctx, pipeKey{}, stream)
}

type QuoteWindow struct {
	Begin, Leg                           int
	Buy                                  bool
	Price, Lot, Remaining, Participation float64
	// Little-endian columns high, low, volume and taker buy volume; open and expiry minutes excluded.
	Bars []byte
}
type Execution struct {
	Minute, Leg int
	Qty, Price  float64
}
type Funding struct {
	At   int
	Unit [4]float64
}
type Subscription struct {
	Before              [3]float64
	Debit               float64
	Parts               [4]float64
	Factors, Exposure   [3]float64
	Capital, Multiplier float64
}
type ThirdLeg struct{ Old, Units, Prior, Open, Close float64 }
type ThirdSettlement struct {
	Legs                                      []ThirdLeg
	Financing, Funding, ResizeFee, Commission float64
}
type ProxyMark struct {
	Held, After, Open, Mark [4]float64
	BridgeFee               float64
	SemiReturn, ThirdReturn float64
}

func (s Subscription) pnl() float64 {
	var mass, weighted, value float64
	for i, f := range s.Factors {
		mass += math.Abs(s.Exposure[i])
		weighted += math.Abs(s.Exposure[i]) * (f - 1)
		value += f * s.Parts[i]
	}
	if mass > 1e-12 {
		weighted /= mass
	} else {
		weighted = 0
	}
	return (value + (1+weighted)*s.Parts[3]) * 1.075 * s.Capital * s.Multiplier
}
func (t ThirdSettlement) pnl() float64 {
	// Gross resize is superseded by the actual leg-level subscription fee.
	value := t.Funding - t.Financing
	for _, l := range t.Legs {
		value += l.Old*(l.Open-l.Prior) + l.Units*(l.Close-l.Open) - math.Abs(l.Units-l.Old)*l.Open*t.Commission
	}
	return value
}

type Settlement struct {
	Day                       string
	Common                    bool
	End                       int
	Mark, Start, Lot, Initial [4]float64
	Funding                   []Funding
	Semi                      *Subscription
	Third                     *ThirdSettlement
	Proxy                     bool
	Early                     *ProxyMark
}
type Packet struct {
	Event  *ms275e.Event
	Quote  *QuoteWindow
	Settle *Settlement
	Cost   string
	Finish bool
}
type Reply struct {
	Decision   *ms275e.Result
	State      *ms275e.State
	Executions []Execution
	Account    *DayMark
	Stats      *Summary
}
type Summary struct {
	Days, Common, Decisions, Fills           int
	NAV, MaxDrawdown, CommonDD, CAGR, Calmar float64
}
type DayMark struct {
	Transfer                                                                          float64
	Day                                                                               string
	Nav, Return, Drawdown, CommonDD, CommonReturn, Crypto, Fees, Funding, Semi, Third float64
	Position                                                                          [4]float64
}

const fixed = 75000.

func Match275(q QuoteWindow) ([]Execution, error) {
	if q.Begin < 0 || q.Leg < 0 || q.Leg >= 4 || q.Price <= 0 || q.Lot <= 0 || q.Remaining < 0 || q.Participation <= 0 || q.Participation > 1 || len(q.Bars)%32 != 0 {
		return nil, errors.New("无效分钟委托")
	}
	out := []Execution{}
	read := func(k int) float64 { return math.Float64frombits(binary.LittleEndian.Uint64(q.Bars[k : k+8])) }
	for i := 0; i < len(q.Bars) && q.Remaining >= q.Lot*.5; i += 32 {
		hi, lo, v, taker := read(i), read(i+8), read(i+16), read(i+24)
		if math.IsNaN(hi+lo+v+taker) || math.IsInf(hi+lo+v+taker, 0) || hi < lo || v < 0 || taker < 0 {
			return nil, errors.New("分钟行情缺口")
		}
		if q.Buy && hi >= q.Price || !q.Buy && lo <= q.Price {
			continue
		}
		vol := taker
		if q.Buy {
			vol = v - taker
		}
		if vol*q.Participation < q.Lot {
			continue
		}
		amount := min(q.Remaining, math.Floor(vol*q.Participation/q.Lot)*q.Lot)
		q.Remaining -= amount
		if !q.Buy {
			amount = -amount
		}
		out = append(out, Execution{q.Begin + 2 + i/32, q.Leg, amount, q.Price})
	}
	return out, nil
}

type account275 struct {
	debit                                      [3]float64
	lastCommon                                 string
	decisions                                  []string
	settled                                    int
	fee, nav, peak, commonPeak, commonNav, pnl float64
	next                                       int
	stamp, first                               time.Time
	position, prev                             [4]float64
	fills                                      []Execution
	started                                    bool
	stats                                      Summary
}

func (a *account275) settle(m Settlement) (DayMark, error) {
	out := DayMark{Day: m.Day}
	d, err := time.Parse("2006-01-02", m.Day)
	if err != nil || (!a.stamp.IsZero() && !d.Equal(a.stamp.AddDate(0, 0, 1))) {
		return out, errors.New("估值日不连续")
	}
	if a.stamp.IsZero() {
		if !m.Common || m.Early != nil || !m.Proxy {
			return out, errors.New("缺少首个归一共同日")
		}
		a.first = d
		a.peak = 1
		a.nav = 1
		a.commonPeak = 1
		a.commonNav = 1
	}
	a.stamp = d
	if m.Proxy {
		if a.started {
			return out, errors.New("禁止回退到代理")
		}
		if !d.Equal(a.first) {
			if m.Early == nil {
				return out, errors.New("代理估值缺口")
			}
			v := m.Early
			for j, q := range v.After {
				out.Crypto += fixed * (v.Held[j]*(v.Open[j]-1) + q*(v.Mark[j]-v.Open[j]))
				out.Fees += fixed * math.Abs(q-v.Held[j]) * v.Open[j] * a.fee
			}
			out.Fees += v.BridgeFee * fixed
			out.Crypto -= out.Fees
			if m.Common {
				out.Semi = fixed * v.SemiReturn
				out.Third = fixed * v.ThirdReturn
			}
			a.pnl = out.Crypto + out.Semi + out.Third
		}
	} else {
		if !a.started {
			sort.SliceStable(a.fills, func(i, j int) bool { return a.fills[i].Minute < a.fills[j].Minute })
			a.position = m.Initial
			a.prev = m.Start
			a.started = true
		}
		if m.End <= a.next {
			return out, errors.New("结算区间重叠")
		}
		for j, v := range m.Mark {
			if v <= 0 || m.Lot[j] <= 0 || a.prev[j] <= 0 {
				return out, errors.New("缺少标记或合约步长")
			}
			out.Crypto += a.position[j] * (v - a.prev[j])
		}
		apply := func(stop int) {
			for len(a.fills) > 0 && a.fills[0].Minute < stop {
				f := a.fills[0]
				a.fills = a.fills[1:]
				j := f.Leg
				a.position[j] = math.RoundToEven((a.position[j]+f.Qty)/m.Lot[j]) * m.Lot[j]
				out.Crypto += f.Qty * (m.Mark[j] - f.Price)
				out.Fees += math.Abs(f.Qty*f.Price) * a.fee
			}
		}
		for _, f := range m.Funding {
			if f.At < a.next || f.At >= m.End {
				return out, errors.New("资金费时点异常")
			}
			apply(f.At + 1)
			for j, v := range f.Unit {
				out.Funding += v * a.position[j]
			}
			a.next = f.At + 1
		}
		apply(m.End)
		a.prev = m.Mark
		a.next = m.End
		out.Position = a.position
		out.Crypto -= out.Fees + out.Funding
		if !m.Common && (m.Semi != nil || m.Third != nil) {
			return out, errors.New("休市期间结算非加密仓")
		}
		if m.Common {
			if m.Semi == nil || m.Third == nil || len(m.Third.Legs) == 0 || m.Semi.Capital <= 0 {
				return out, errors.New("缺失子账结算要素")
			}
			if a.settled >= len(a.decisions) || a.decisions[a.settled] != a.lastCommon {
				return out, errors.New("决策日和结算日不连续")
			}
			a.settled++
			for i, f := range m.Semi.Factors {
				d := 1 - (1-m.Semi.Debit)*f
				out.Transfer += math.Abs((d-a.debit[i])*m.Semi.Before[i]) * fixed * a.fee
				a.debit[i] = d
			}
			if m.Semi.Factors == [3]float64{1, 1, 1} {
				for i := range a.debit {
					a.debit[i] = m.Semi.Debit
				}
			}
			out.Semi = m.Semi.pnl() - out.Transfer
			out.Third = m.Third.pnl()
		}
		a.pnl += out.Crypto + out.Semi + out.Third
	}
	out.Nav = a.commonNav * (1 + a.pnl/fixed)
	if out.Nav <= 0 || math.IsNaN(out.Nav) || math.IsInf(out.Nav, 0) {
		return out, errors.New("组合净值异常")
	}
	out.Return = out.Nav/a.nav - 1
	a.nav = out.Nav
	a.peak = max(a.peak, out.Nav)
	out.Drawdown = 1 - out.Nav/a.peak
	if m.Common {
		out.CommonReturn = out.Nav/a.commonNav - 1
		a.lastCommon = m.Day
		a.commonNav = out.Nav
		a.pnl = 0
		a.commonPeak = max(a.commonPeak, out.Nav)
		out.CommonDD = 1 - out.Nav/a.commonPeak
		a.stats.Common++
		a.stats.CommonDD = max(a.stats.CommonDD, out.CommonDD)
	}
	a.stats.Days++
	a.stats.NAV = out.Nav
	a.stats.MaxDrawdown = max(a.stats.MaxDrawdown, out.Drawdown)
	return out, nil
}

type Step275 func(state ms275e.State, e ms275e.Event) (ms275e.State, ms275e.Result, error)

// RunMS275E is a streaming multi-asset backtest, not a single-symbol bar strategy.
func RunMS275E(ctx context.Context, bars []quant.Bar, start int64, step Step275) (Metrics, error) {
	pipe, ok := ctx.Value(pipeKey{}).(PortfolioPipe)
	if !ok || pipe.Input == nil || pipe.Output == nil || len(bars) != 0 || start != 0 {
		return Metrics{}, errors.New("MS275E 需要共同日组合输入")
	}
	dec := json.NewDecoder(pipe.Input)
	dec.DisallowUnknownFields()
	enc := json.NewEncoder(pipe.Output)
	var a account275
	var state ms275e.State
	var result Metrics
	for {
		if err := ctx.Err(); err != nil {
			return Metrics{}, err
		}
		var p Packet
		if err := dec.Decode(&p); err != nil {
			return Metrics{}, err
		}
		var out Reply
		n := 0
		for _, b := range []bool{p.Event != nil, p.Quote != nil, p.Settle != nil, p.Finish, p.Cost != ""} {
			if b {
				n++
			}
		}
		if n != 1 {
			return Metrics{}, errors.New("组合包不唯一")
		}
		switch {
		case p.Cost != "":
			if a.fee != 0 {
				return Metrics{}, errors.New("不可切换成本")
			}
			switch p.Cost {
			case "main":
				a.fee = .001
			case "stress":
				a.fee = .003
			default:
				return Metrics{}, errors.New("缺少成本")
			}
		case a.fee == 0:
			return Metrics{}, errors.New("未设置成本")
		case p.Event != nil:
			if a.stats.Days != 0 {
				return Metrics{}, errors.New("结算后禁止补算决策")
			}
			s, y, err := step(state, *p.Event)
			if err != nil {
				return Metrics{}, fmt.Errorf("%s %s: %w", p.Event.Day, p.Event.Phase, err)
			}
			state = s
			out.Decision = &y
			out.State = &state
			if p.Event.Phase == "protect" {
				a.stats.Decisions++
				a.decisions = append(a.decisions, p.Event.Day)
			}
		case p.Quote != nil:
			if a.stats.Days != 0 || a.stats.Decisions == 0 {
				return Metrics{}, errors.New("委托窗口顺序错误")
			}
			if p.Quote.Participation != map[float64]float64{.001: .01, .003: .005}[a.fee] {
				return Metrics{}, errors.New("成交参与率与成本不符")
			}
			x, err := Match275(*p.Quote)
			if err != nil {
				return Metrics{}, err
			}
			out.Executions = x
			a.fills = append(a.fills, x...)
			a.stats.Fills += len(x)
		case p.Settle != nil:
			x, err := a.settle(*p.Settle)
			if err != nil {
				return Metrics{}, err
			}
			out.Account = &x
			if p.Settle.Common {
				result.EquityCurve = append(result.EquityCurve, x.Nav*fixed)
				result.EquityTimestamps = append(result.EquityTimestamps, a.stamp.UnixMilli())
			}
		case p.Finish:
			if len(a.fills) > 0 || !a.started || a.stats.Decisions == 0 || state.Phase != "basket" || a.stats.Days < 2 || a.commonNav != a.nav || a.settled != a.stats.Decisions || a.stamp.Format("2006-01-02") != a.lastCommon {
				return Metrics{}, errors.New("组合回测尚未完整结算")
			}
			a.stats.CAGR = math.Pow(a.nav, 365.25/float64(a.stats.Days-1)) - 1
			if a.stats.CommonDD > 0 {
				a.stats.Calmar = a.stats.CAGR / a.stats.CommonDD
			}
			out.Stats = &a.stats
			result.FinalEquity = a.nav * fixed
			result.TotalInjected = fixed
			result.DecisionCount = a.stats.Decisions
			result.MaxDrawdown = a.stats.MaxDrawdown
			result.MAR = a.stats.Calmar
			result.CAGR = a.stats.CAGR
			result.ROI = a.nav - 1
		}
		if err := enc.Encode(out); err != nil {
			return Metrics{}, err
		}
		if p.Finish {
			return result, nil
		}
	}
}
