package p03lab

import "math"

type Bar struct{ Px, Mark, Low, High, Peak, Funding float64 }
type Session struct {
	Day    string
	Quotes []Bar
	Scores []Signal
}
type Point struct {
	Day, Reason                                                                             string
	Asset                                                                                   int
	Target, Nominal, Equity, Stress, Fees, Funding, Traded, MarginBuffer, LongPnL, ShortPnL float64
}
type Result struct {
	Config Config
	Status string
	Rows   []Point
}

func Run(c Config, tape []Session, start int) Result {
	return replay(c, tape, start, nil)
}

// Match the reference's open gross path, for attribution only.
func Match(source Result, tape []Session, start int) Result {
	c := source.Config
	c.Mode = "matched"
	c.ID = "match-" + c.ID
	return replay(c, tape, start, source.Rows)
}

func replay(c Config, tape []Session, start int, reference []Point) Result {
	out := Result{Config: c, Status: "ok"}
	qty, cash, peak := 0., 1., 1.
	held := -1
	prev := Choice{Asset: -1}
	pending := false
	halted := false
	for i := start; i < len(tape); i++ {
		bar := tape[i]
		final := i == len(tape)-1
		before := cash
		if held >= 0 {
			before += qty * bar.Quotes[held].Mark
		}
		peak = math.Max(peak, before)
		drawdown := 1 - before/peak
		if controlled(c.Mode) && drawdown >= c.Budget {
			halted = true
		}
		signal := Step(c, tape[i-c.Delay].Scores, drawdown, prev)
		if reference != nil {
			r := reference[i-start]
			signal.Exposure = math.Abs(r.Nominal / r.Equity)
			if signal.Exposure == 0 {
				signal = Choice{Asset: -1, Reason: "matched_cash"}
			}
		}
		prev = signal
		if halted {
			signal = Choice{Asset: -1, Reason: "limit"}
		}
		if final {
			signal = Choice{Asset: -1, Reason: "terminal"}
		}
		row := Point{Day: bar.Day, Reason: signal.Reason, Asset: -1, Target: signal.Exposure * float64(signal.Side),
			MarginBuffer: 1, Stress: before}
		trade := func(asset int, change float64) {
			v := change * bar.Quotes[asset].Px
			fee := math.Abs(v) * c.Fee
			cash -= v + fee
			row.Fees += fee
			row.Traded += math.Abs(v)
			qty += change
			held = asset
			if math.Abs(qty) < 1e-13 {
				held = -1
				qty = 0
			}
		}
		canOpen := true
		if held >= 0 && (held != signal.Asset || qty*float64(signal.Side) < 0) {
			if c.Fraction < 1 && !pending && !final {
				trade(held, -qty*c.Fraction)
				canOpen = false
				pending = true
				row.Reason = "partial_exit"
			} else {
				trade(held, -qty)
				pending = false
			}
		} else {
			pending = false
		}
		if canOpen && signal.Asset >= 0 && !(c.Mode == "anchor" && held >= 0) {
			x := bar.Quotes[signal.Asset]
			nav := cash + qty*x.Mark
			// Solve q*mark = target * (nav - delta*basis - abs(delta*trade)*fee).
			direction := math.Copysign(1, row.Target*nav-qty*x.Mark)
			unit := x.Px - x.Mark + direction*x.Px*c.Fee
			change := (row.Target*nav - qty*x.Mark) / (x.Mark + row.Target*unit)
			if math.Abs(change*x.Px) > 1e-12 {
				trade(signal.Asset, change*c.Fraction)
			}
		}
		row.Asset = held
		row.Equity = cash
		if held >= 0 {
			x := bar.Quotes[held]
			row.Equity += qty * x.Mark
			row.Nominal = qty * x.Mark
			low := x.Low
			if qty < 0 {
				low = x.High
			}
			row.Stress = math.Min(row.Stress, cash+qty*low)
			if c.Perp {
				row.MarginBuffer = (row.Stress - .03*math.Abs(qty)*x.Peak) / math.Max(before, 1e-12)
			}
			row.Funding = qty * x.Funding
			cash -= row.Funding
			if !final {
				pnl := qty*(tape[i+1].Quotes[held].Mark-x.Mark) - row.Funding
				if qty > 0 {
					row.LongPnL = pnl
				} else {
					row.ShortPnL = pnl
				}
			}
		}
		row.Stress = math.Min(row.Stress, row.Equity)
		peak = math.Max(peak, row.Equity)
		out.Rows = append(out.Rows, row)
		if row.Equity <= 0 || row.Stress <= 0 || row.MarginBuffer <= 0 {
			out.Status = "stress_failure"
			break
		}
	}
	return out
}
