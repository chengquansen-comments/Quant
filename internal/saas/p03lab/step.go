// Package p03lab is an offline SaaS Lab. It cannot send orders.
package p03lab

import "math"

type Signal struct {
	Trend, Long, Short, PriorLong, PriorShort, LossLong, LossShort float64
}
type Config struct {
	ID, Mode, Scenario                string
	Cap, Budget, Fee, Fraction, Scale float64
	Delay                             int
	Perp                              bool
}
type Choice struct {
	Asset    int
	Side     int
	Exposure float64
	Reason   string
}

func controlled(mode string) bool {
	switch mode {
	case "forecast", "confirm", "trend", "prior", "long", "short":
		return true
	}
	return false
}

// Step consumes only frozen scores and prior account state. It has no I/O.
func Step(cfg Config, s []Signal, drawdown float64, previous Choice) Choice {
	skip := Choice{Asset: -1, Reason: "wait"}
	if cfg.Mode == "flat" {
		return skip
	}
	if cfg.Mode == "anchor" {
		return Choice{0, 1, 1, "anchor"}
	}
	risk := controlled(cfg.Mode)
	if risk && drawdown >= cfg.Budget {
		skip.Reason = "limit"
		return skip
	}
	best := 0.
	winner := skip
	for i, x := range s {
		for _, side := range []int{1, -1} {
			if side < 0 && (!cfg.Perp || cfg.Mode == "long" || cfg.Mode == "leader") || side > 0 && cfg.Mode == "short" {
				continue
			}
			score, loss := x.Long, x.LossLong
			if side < 0 {
				score, loss = x.Short, x.LossShort
			}
			switch cfg.Mode {
			case "leader", "signed", "trend", "matched":
				score = float64(side) * x.Trend
				if cfg.Mode == "matched" && !cfg.Perp {
					score = math.Exp(x.Trend)
				}
			case "prior":
				score = x.PriorLong
				if side < 0 {
					score = x.PriorShort
				}
				score -= 2 * cfg.Fee
			default:
				if cfg.Mode == "confirm" && float64(side)*x.Trend <= 0 {
					continue
				}
				score -= 2 * cfg.Fee
			}
			if score <= best {
				continue
			}
			limit := cfg.Cap
			reason := "selected"
			if risk {
				room := (cfg.Budget - drawdown) / (1 - drawdown)
				limit = math.Min(limit, .5*room/math.Max(loss, 1e-9))
				if i != previous.Asset || side != previous.Side {
					limit = math.Min(limit, .5*cfg.Cap)
					reason = "first"
				}
			}
			winner = Choice{i, side, limit * cfg.Scale, reason}
			best = score
		}
	}
	return winner
}
