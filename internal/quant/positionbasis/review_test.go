package positionbasis

import (
	"testing"
)

func reviewSample() Frame {
	f := sample()
	f.Review = &ReviewInputs{
		Limits: map[string]Limits{
			"ETHUSDT":  {Shock: -.3, Tiers: [][3]float64{{1000000, .01, 0}}, InitialRate: .1, Minimum: "20", MinimumQty: "0.01", Limit: "399", QuoteSide: "BUY", BookMS: 101},
			"SOXSUSDT": {Shock: .5, Tiers: [][3]float64{{1000000, .02, 0}}, InitialRate: .1, Minimum: "5", MinimumQty: "0.01", Limit: "41", QuoteSide: "SELL", BookMS: 101}},
		Paths: []FlatPath{{Strategy: f.Strategy, Registration: f.Registration, Requested: "2026-12-26", Seed: "80000", Prior: "2026-12-24", Effective: "2026-12-28", WarmThrough: "2026-12-24", Initial: "flat", Proof: "p1", Cost: "main",
			Periods: []ReplayPeriod{{"2026-12-29", "2026-12-28", "80000", "8050", "40", "-10"}, {"2026-12-30", "2026-12-29", "88000", "-4300", "100", "0"}},
			Weights: map[string]string{"ETHUSDT": "0.2", "SOXSUSDT": "-0.05"}}},
	}
	return f
}
func datedPolicy() Policy {
	p := DefaultPolicy()
	p.Selection = Selection{Dated, "2026-12-26", "80000"}
	return p
}
func TestPolicyReplayAndPartial(t *testing.T) {
	f := reviewSample()
	p := datedPolicy()
	p.Reserved["ETHUSDT"] = "5"
	out, e := BuildReview(f, p, "25", 1, "first")
	if e != nil {
		t.Fatal(e)
	}
	l := out.Lines[0]
	if out.OrdersEnabled || out.Capital != "83600" || l.AccountGoal != "46.8" || l.Delta != "14.8" || l.Allowed != "3.7" || l.Remainder != "11.1" || l.Held != "25" {
		t.Fatal(out)
	}
	if out.Lines[1].Requested != "-2.37" || out.Lines[1].Allowed != "-2.37" {
		t.Fatal(out.Lines[1])
	}
	f.Equity = "110000"
	f.Legs[0].Held = "33"
	f.Legs[0].Pending = "2.7"
	out2, e := BuildReview(f, p, "100", 1, "first")
	if e != nil || out2.Capital != out.Capital || out2.Lines[0].Delta != "11.1" || out2.PreviewID == out.PreviewID {
		t.Fatal(out2, e)
	}
}
func TestPolicyRequiresProofAndStableCapital(t *testing.T) {
	for _, modify := range []func(*FlatPath){
		func(r *FlatPath) { r.Initial = "actual" }, func(r *FlatPath) { r.Seed = "90000" }, func(r *FlatPath) { r.WarmThrough = r.Effective },
		func(r *FlatPath) { r.Periods[1].Opening = "95000" }, func(r *FlatPath) { r.Periods[0].Previous = "2026-12-27" },
		func(r *FlatPath) { r.Periods = r.Periods[:1] }, func(r *FlatPath) { r.Proof = "" }, func(r *FlatPath) { r.Registration = "other" },
		func(r *FlatPath) { delete(r.Weights, "ETHUSDT") }, func(r *FlatPath) { r.Periods[0].Costs = "-20" },
	} {
		f := reviewSample()
		modify(&f.Review.Paths[0])
		if _, err := BuildReview(f, datedPolicy(), "100", 1, "acct"); err == nil {
			t.Fatal("accepted bad path")
		}
	}
}
func TestPolicyRiskAndMarginNeverChangeGoal(t *testing.T) {
	f := reviewSample()
	p := datedPolicy()
	p.RiskPercent = "5"
	out, e := BuildReview(f, p, "100", 0, "acct")
	if e != nil || out.Lines[0].Allowed != "0" || out.Lines[0].Delta != "9.8" || len(out.Warnings) == 0 {
		t.Fatal(out, e)
	}
	p.RiskPercent = "80"
	f.Available = "50"
	out, e = BuildReview(f, p, "100", 0, "acct")
	if e != nil || out.Lines[0].Allowed == "9.8" || out.Lines[0].Allowed == "0" || out.Lines[1].Delta != "-9.5" {
		t.Fatal(out, e)
	}
	outMargin, _ := number(out.Margin)
	if asFloat(outMargin) > 50 {
		t.Fatal("margin exceeded")
	}
	f.Review.Limits = nil
	missing, e := BuildReview(f, p, "100", 0, "acct")
	if e != nil || missing.Lines[0].Allowed != "0" || missing.RiskBefore != nil {
		t.Fatal(missing, e)
	}
}
func TestPolicyNeverSpendsReservedInventory(t *testing.T) {
	f := reviewSample()
	f.Legs = f.Legs[:1]
	f.Legs[0].Weight = "0"
	f.Legs[0].Pending = "-5"
	f.Available = "0"
	p := DefaultPolicy()
	p.Reserved["ETHUSDT"] = "12"
	p.RiskPercent = "1"
	spec := f.Review.Limits["ETHUSDT"]
	spec.QuoteSide = "SELL"
	f.Review.Limits["ETHUSDT"] = spec
	out, e := BuildReview(f, p, "100", 1, "acct")
	if e != nil || out.Lines[0].Allowed != "-13" || out.Lines[0].AccountGoal != "12" || !out.Lines[0].ReduceOnly {
		t.Fatal(out, e)
	}
	for _, s := range []string{"-1", "35", "29", "1.003"} {
		p.Reserved["ETHUSDT"] = s
		if _, err := BuildReview(f, p, "100", 1, "acct"); err == nil {
			t.Fatal("accepted", s)
		}
	}
	p = DefaultPolicy()
	p.Mode = Automatic
	if _, err := BuildReview(f, p, "100", 1, "acct"); err == nil {
		t.Fatal("automatic allowed")
	}
}
