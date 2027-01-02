package api

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"os/exec"
	"path/filepath"
	pp "quantsaas/internal/saas/portfoliopaper"
	ro "quantsaas/internal/saas/reviewobserver"
	"testing"
	"time"
)

func TestPortfolioLiveReadOnlySource(t *testing.T) {
	f := fixture(t)
	// The Gin handler must require the authenticated user and both account routes.
	if s, _ := f.call("current", trial()); s != 200 {
		t.Fatal("authenticated observation failed", s)
	}
	f.balanceBindingStub = balanceBindingStub{9, 18}
	if s, _ := f.call("current", trial()); s != 409 {
		t.Fatal("mixed binding accepted", s)
	}
	f.balanceBindingStub = balanceBindingStub{18, 18}
	if s, _ := f.call("preview", trial()); s != 409 {
		t.Fatal("wrong account accepted", s)
	}
	f.balanceBindingStub = balanceBindingStub{9, 9}
	f.modify = func(b *pp.Bundle) { b.Current.Scope.User++ }
	if s, _ := f.call("preview", trial()); s != 409 {
		t.Fatal("wrong owner accepted", s)
	}
	// Revalidate a separately authenticated account observation as of its recorded
	// time. Missing live evidence is never inferred from the test fixture.
	if file := os.Getenv("RB_SEALED_OBSERVATION"); file != "" {
		b, e := os.ReadFile(file)
		if e != nil || fmt.Sprintf("%x", sha256.Sum256(b)) != os.Getenv("RB_OBSERVATION_HASH") {
			t.Fatal("observation hash")
		}
		var x struct {
			Request ro.Request
			Reply   ro.Report
			Checked int64  `json:"checked_ms"`
			Fresh   bool   `json:"fresh_capture"`
			Type    string `json:"source_type"`
		}
		if json.Unmarshal(b, &x) != nil || !x.Fresh || x.Type != "authenticated_local_read_only" || x.Request.OriginalMS >= x.Request.EndMS {
			t.Fatal("invalid real input")
		}
		v, e := ro.Audit(x.Request, time.UnixMilli(x.Checked))
		if e != nil || v.Status != x.Reply.Status || v.Matched != len(x.Request.Frame.Legs) || v.OrdersEnabled {
			t.Fatal("observer drift")
		}
		if len(v.Conflicts) > 0 && v.Review != nil {
			t.Fatal("held approval escaped")
		}
		x.Request.SignalThrough++
		if _, e = ro.Audit(x.Request, time.UnixMilli(x.Checked)); e == nil {
			t.Fatal("future signal accepted")
		}
		t.Log("VERIFIED_RECORDED_OBSERVATION")
	}
	finishLiveCheck(t)
}

func TestPortfolioLiveScheduleAndNoProjection(t *testing.T) {
	f := fixture(t)
	ctx := context.Background()
	// registerPortfolioReview was given an empty root. No position-basis file exists.
	f.now = time.Date(2027, 1, 4, 21, 19, 59, 0, time.UTC)
	if v, e := f.Tick(ctx); e != nil || v != nil {
		t.Fatal("early timer")
	}
	f.now = f.now.Add(time.Second)
	scheduled, e := f.Tick(ctx)
	if e != nil || scheduled == nil || scheduled.Day != "2027-01-04" {
		t.Fatal("missed timer", e)
	}
	manual := f.preview(t, trial())
	if manual.Receipt != scheduled.Receipt || manual.PreviewID != scheduled.PreviewID || manual.AsOf != f.now.UnixMilli() {
		t.Fatal("manual clock diverged")
	}
	f.attach(t, simWorker)
	replay, e := f.Tick(ctx)
	if e != nil || replay.PreviewID != scheduled.PreviewID {
		t.Fatal("non-idempotent restart", e)
	}
	var n int64
	if f.db.Model(&pp.Receipt{}).Count(&n).Error != nil || n != 2 {
		t.Fatal("duplicate strategy day")
	}
	f.offline = true
	if s, _ := f.call("preview", trial()); s != 409 {
		t.Fatal("fell back to projection")
	}
	f.offline = false
	f.modify = func(b *pp.Bundle) { b.Current.AsOf -= 900000 }
	if s, _ := f.call("preview", trial()); s != 409 {
		t.Fatal("stale observed time")
	}
	day := fixture(t)
	day.now = time.Date(2027, 1, 1, 21, 20, 0, 0, time.UTC)
	r, e := day.Tick(ctx)
	if e != nil || r.Day != "2026-12-31" || day.db.Model(&pp.Receipt{}).Count(&n).Error != nil || n != 1 {
		t.Fatal("holiday wrote signal")
	}
	finishLiveCheck(t)
}

func TestPortfolioLiveHistoryCoverage(t *testing.T) {
	f := fixture(t)
	now := f.now.UnixMilli()
	snapshot := func() pp.Snapshot {
		s := f.sample(now)
		o := pp.Order{ID: "open", Symbol: "ETHUSDT", Side: "SELL", Qty: "1.2", Filled: "0.4", Limit: "2000", State: "PARTIAL", Created: now - 80}
		x := pp.Fill{Order: o.ID, Symbol: o.Symbol, ID: "fill", Side: o.Side, Qty: o.Filled, Price: "2000", Fee: "0.3", MS: now - 12}
		s.Orders = []pp.Order{o, o}
		s.Fills = []pp.Fill{x, x}
		return s
	}
	c, e := pp.Reconcile(snapshot(), f.scope, now)
	if e != nil || len(c.Fills) != 1 || len(c.Orders) != 1 || c.FilledNotional != "800" || c.Pending["ETHUSDT"] != "-0.8" || c.OpenNotional != "1600" {
		t.Fatal("incorrect obligations", e)
	}
	for i, bad := range []func(*pp.Snapshot){
		func(a *pp.Snapshot) { a.Expected++ }, func(a *pp.Snapshot) { a.Trades = false }, func(a *pp.Snapshot) { a.Conditional = false },
		func(a *pp.Snapshot) { a.Ordinary = false }, func(a *pp.Snapshot) { a.Fills[1].Price = "2001" },
		func(a *pp.Snapshot) { a.Orders[0].Conditional = true }, func(a *pp.Snapshot) { a.Positions[1].Age = -1 },
		func(a *pp.Snapshot) { a.Positions[1].Entry = "" }, func(a *pp.Snapshot) { a.Available = "" }, func(a *pp.Snapshot) { a.Fills = nil },
	} {
		s := snapshot()
		bad(&s)
		if _, e := pp.Reconcile(s, f.scope, now); e == nil {
			t.Fatal("incomplete activity", i)
		}
	}
	finishLiveCheck(t)
}

func exact(t *testing.T, v string) *big.Rat {
	t.Helper()
	r, ok := new(big.Rat).SetString(v)
	if !ok {
		t.Fatal("bad decimal")
	}
	return r
}

func TestPortfolioLivePairedReviews(t *testing.T) {
	f := fixture(t)
	ctx := context.Background()
	var last string
	for _, m := range f.days[1:] {
		at, _ := m.Session.Decision()
		f.now = time.UnixMilli(at).Add(20 * time.Minute)
		p := f.preview(t, trial())
		if p.Day != m.Session.Day || p.Receipt == "" || p.AsOf <= at {
			t.Fatal("calendar or state drift")
		}
		if last != "" && m.Session.Previous != last {
			t.Fatal("gap")
		}
		last = p.Day
		var receipt pp.Receipt
		if e := f.db.Where("day = ?", p.Day).Take(&receipt).Error; e != nil || receipt.Digest != p.Receipt {
			t.Fatal("missing book")
		}
		var b pp.Book
		if json.Unmarshal(receipt.Body, &b) != nil {
			t.Fatal("book")
		}
		a := f.sample(p.AsOf)
		for i, l := range p.Lines {
			// Independent exact arithmetic, without positionbasis.Calculate.
			w := exact(t, b.Weights[l.Symbol])
			target := new(big.Rat).Mul(w, exact(t, a.Equity))
			q := new(big.Rat).Quo(target, exact(t, a.Positions[i].Mark))
			gap := q.Sub(q, exact(t, a.Positions[i].Held))
			step := exact(t, a.Positions[i].Step)
			units := gap.Quo(gap, step)
			delta := new(big.Rat).Mul(new(big.Rat).SetInt(new(big.Int).Quo(units.Num(), units.Denom())), step)
			if l.Symbol != a.Positions[i].Symbol || w.Cmp(exact(t, l.Weight)) != 0 || target.Cmp(exact(t, l.TargetUSDT)) != 0 || delta.Cmp(exact(t, l.Delta)) != 0 {
				t.Fatal("independent sizing drift", l.Symbol)
			}
		}
		r, e := f.Tick(ctx)
		if e != nil || r.PreviewID != p.PreviewID {
			t.Fatal("paired entry point mismatch")
		}
	}
	finishLiveCheck(t)
}

func TestPortfolioLiveDatedCapitalAndRisk(t *testing.T) {
	f := fixture(t)
	f.now = time.Date(2027, 1, 5, 21, 20, 0, 0, time.UTC)
	cmd := from("2026-12-31", "80000")
	orig := f.preview(t, cmd)
	if orig.Capital != "80195.24" {
		t.Fatal("net settlement drift")
	}
	f.modify = func(b *pp.Bundle) { b.Current.Available = "0"; b.Current.Equity = "50000" }
	changed := f.preview(t, cmd)
	if changed.Capital != orig.Capital || changed.Total != orig.Total || changed.PreviewID == orig.PreviewID || changed.RiskBefore == nil || orig.RiskBefore == nil || *changed.RiskBefore <= *orig.RiskBefore {
		t.Fatal("transfer or stress")
	}
	addition := false
	for _, l := range changed.Lines {
		if !l.ReduceOnly && l.Requested != "0" {
			addition = true
			if l.Allowed != "0" || l.Remainder != l.Delta {
				t.Fatal("spent unavailable margin")
			}
		}
	}
	if !addition {
		t.Fatal("no positive control")
	}
	if p := f.preview(t, trial()); p.Capital != "50000" {
		t.Fatal("unified source")
	}
	f.missing = 2
	if s, _ := f.call("preview", cmd); s != 409 {
		t.Fatal("missing period allowed")
	}
	finishLiveCheck(t)
}

func TestPortfolioLiveFrontendParity(t *testing.T) {
	f := fixture(t)
	f.now = time.Date(2027, 1, 5, 21, 20, 0, 0, time.UTC)
	cmd := trial()
	cmd.Portion = "50"
	cmd.Policy.Reserved = map[string]string{"ETHUSDT": "1"}
	p := f.preview(t, cmd)
	// Run the actual front-end normalizer/checkReview with the Go response.
	obj, _ := json.Marshal(map[string]any{"cmd": cmd, "result": p})
	file := filepath.Join(t.TempDir(), "pair.json")
	if e := os.WriteFile(file, obj, 0600); e != nil {
		t.Fatal(e)
	}
	n := exec.Command("node", "tests/live-parity.mjs", file)
	n.Dir = "../../../web-frontend"
	b, e := n.CombinedOutput()
	if e != nil || string(b) != "OK" {
		t.Fatal("web parity", e, string(b))
	}
	if p.Lines[1].Reserved != "1" || p.Lines[1].AccountHeld != "8" || p.Lines[1].Held != "7" {
		t.Fatal("reserved inventory")
	}
	finishLiveCheck(t)
}
