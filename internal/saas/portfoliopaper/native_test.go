package portfoliopaper

import (
	"context"
	"encoding/json"
	"os/exec"
	"path/filepath"
	"testing"
)

func marketDays(t *testing.T) (Native, []Market) {
	t.Helper()
	root, e := filepath.Abs("../../..")
	if e != nil {
		t.Fatal(e)
	}
	cmd := exec.Command("python", "-B", "-X", "utf8", "-m", "tools.soxs_template.test_z8_portfolio_review_feed")
	cmd.Dir = root
	data, e := cmd.CombinedOutput()
	if e != nil {
		t.Fatalf("synthetic market: %v %s", e, data)
	}
	var v []Market
	if json.Unmarshal(data, &v) != nil || len(v) != 3 {
		t.Fatal("calendar")
	}
	return Native{Root: root}, v
}
func Flat(t *testing.T, m Market) Checked {
	at, _ := m.Session.Decision()
	s := example(at)
	s.From = at - 7*86400000
	s.Orders = nil
	s.Fills = nil
	s.Positions = nil
	for i, sym := range []string{"BTCUSDT", "ETHUSDT", "SOLUSDT", "HYPEUSDT", "SOXSUSDT", "SOXLUSDT", "SPYUSDT"} {
		p := example(at).Positions[0]
		p.Held = "0"
		p.Age = 0
		p.Entry = "0"
		p.Symbol = sym
		p.Limits.Shock = -.35
		p.Limits.QuoteSide = "BUY"
		if i == 4 {
			p.Limits.QuoteSide = "SELL"
			p.Limits.Shock = .45
		}
		p.Limits.Limit = "2000"
		p.Limits.BookMS = at
		p.Limits.Minimum = "5"
		p.Limits.MinimumQty = "0.01"
		p.Limits.Tiers = [][3]float64{{1000000, .01, 0}}
		s.Positions = append(s.Positions, p)
	}
	c, e := Reconcile(s, s.Scope, at)
	if e != nil {
		t.Fatal(e)
	}
	return c
}
func TestPortfolioLoopNativeReceipt(t *testing.T) {
	n, m := marketDays(t)
	defer n.Shutdown()
	c := context.Background()
	first, e := n.Close(c, m[0], Flat(t, m[0]), nil)
	if e != nil || first.Day != "2026-12-31" || !positive(first.Weights["ETHUSDT"]) {
		t.Fatal("seed", e, first.Weights)
	}
	next, e := n.Close(c, m[1], Flat(t, m[1]), &first)
	if e != nil || next.Day != "2027-01-04" || len(next.Weights) != 7 || !positive(next.Weights["ETHUSDT"]) {
		t.Fatal("native", e)
	}
	if _, e = n.Close(c, m[2], Flat(t, m[2]), &first); e == nil {
		t.Fatal("skipped close")
	}
}
