package api

import (
	"encoding/json"
	"github.com/gin-gonic/gin"
	"net/http/httptest"
	"os"
	"path/filepath"
	"quantsaas/internal/quant/positionbasis"
	"quantsaas/internal/saas/auth"
	"quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"
	"strings"
	"testing"
	"time"
)

func TestPortfolioWorkbench(t *testing.T) {
	dir := t.TempDir()
	db, err := store.NewDB(config.DatabaseConfig{DSN: "sqlite://" + filepath.ToSlash(filepath.Join(dir, "workbench.db"))})
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	owner := uint(15)
	g := gin.New()
	group := g.Group("/api/v1", func(c *gin.Context) {
		c.Set("app_role", config.AppRoleDev)
		c.Set(claimsContextKey, &auth.Claims{UserID: owner})
	})
	registerPortfolioReview(group, db, balanceBindingStub{9, 9}, dir)
	f := positionbasis.Frame{
		Version: positionbasis.Version, Strategy: "first", Registration: "v1", Receipt: "proofA", AsOf: time.Now().UnixMilli() - 500,
		Day: "2026-12-31", Equity: "100000", Available: "50000",
		Legs: []positionbasis.Leg{{Symbol: "ETHUSDT", Held: "5", Mark: "2000", Step: "0.001", Pending: "1", Weight: "0.20"}},
		Review: &positionbasis.ReviewInputs{Limits: map[string]positionbasis.Limits{"ETHUSDT": {
			Shock: -.35, Tiers: [][3]float64{{1000000, .01, 0}}, MinimumQty: "0.001", Minimum: "20", QuoteSide: "BUY", Limit: "1995", BookMS: time.Now().UnixMilli()}}},
	}
	write := func(p string, obj any) {
		path := filepath.Join(dir, p)
		if e := os.MkdirAll(filepath.Dir(path), 0700); e != nil {
			t.Fatal(e)
		}
		raw, e := json.Marshal(obj)
		if e != nil {
			t.Fatal(e)
		}
		if e = os.WriteFile(path, raw, 0600); e != nil {
			t.Fatal(e)
		}
	}
	sync := func() {
		write("runbooks/official-portfolio-review.json", map[string]string{"strategy": f.Strategy, "registration": f.Registration})
		write("data/local/soxs_template/private/position-basis/15-9.json", basisEnvelope{Owner: 15, Account: 9, Frame: f})
	}
	sync()
	call := func(id string, obj any, want int, out any) {
		t.Helper()
		buf, e := json.Marshal(obj)
		if e != nil {
			t.Fatal(e)
		}
		verb := map[string]string{"preview": "POST", "current": "GET", "funding": "PUT", "paper": "POST"}[id]
		r := httptest.NewRequest(verb, "/api/v1/portfolio-review/"+id, strings.NewReader(string(buf)))
		r.Header.Set("Content-Type", "application/json")
		r.RemoteAddr = "127.0.0.1:9000"
		w := httptest.NewRecorder()
		g.ServeHTTP(w, r)
		if w.Code != want {
			t.Fatalf("%s want %d got %d %s", id, want, w.Code, w.Body.String())
		}
		if out != nil {
			if err := json.Unmarshal(w.Body.Bytes(), out); err != nil {
				t.Fatal(err)
			}
		}
	}
	var v fundingView
	call("current", nil, 200, &v)
	if v.Policy.Mode != "manual" || v.Revision != 0 || v.OrdersEnabled {
		t.Fatal(v)
	}
	rev := uint64(0)
	cmd := portfolioCommand{Revision: &rev, Policy: v.Policy, Portion: "50"}
	cmd.Policy.Reserved = map[string]string{"ETHUSDT": "1"}
	cmd.Policy.Mode = "automatic"
	call("preview", cmd, 400, nil)
	cmd.Policy.Mode = "manual"
	var p positionbasis.Review
	call("preview", cmd, 200, &p)
	if p.OrdersEnabled || p.Lines[0].Allowed != "2.5" || p.Lines[0].Delta != "5" {
		t.Fatal(p)
	}
	cmd.PreviewID = p.PreviewID
	call("funding", cmd, 200, nil)
	call("funding", cmd, 409, nil)
	rev = 1
	call("preview", cmd, 200, &p)
	cmd.PreviewID = p.PreviewID
	cmd.RequestID = "simulation-0001"
	f.AsOf++
	sync()
	call("paper", cmd, 409, nil)
	call("preview", cmd, 200, &p)
	cmd.PreviewID = p.PreviewID
	var paper struct {
		Duplicate bool
		Status    string
		Review    positionbasis.Review
	}
	call("paper", cmd, 200, &paper)
	if paper.Duplicate || paper.Status != "SIMULATED" || paper.Review.OrdersEnabled {
		t.Fatal(paper)
	}
	call("paper", cmd, 200, &paper)
	if !paper.Duplicate {
		t.Fatal("duplicate submitted")
	}
	cmd.Portion = "100"
	call("paper", cmd, 409, nil)
	var count int64
	if e := db.Model(&store.PortfolioPaperBatch{}).Count(&count).Error; e != nil || count != 1 {
		t.Fatal(count, e)
	}
	t.Run("TestPortfolioPaperHasNoTradingEffects", func(t *testing.T) {
		for _, model := range []any{&store.ManualUMOrder{}, &store.ManualSOXSOrder{}, &store.TradeRecord{},
			&store.StrategyDecision{}, &store.SpotExecution{}, &store.PortfolioState{},
			&store.AccountBalance{}, &store.AccountPosition{}, &store.TradingRequest{}} {
			var n int64
			if err := db.Unscoped().Model(model).Count(&n).Error; err != nil || n != 0 {
				t.Fatalf("simulation changed %T: count=%d error=%v", model, n, err)
			}
		}
	})
	call("current", nil, 200, &v)
	if v.LastPaper == nil || v.LastPaper.PreviewID != cmd.PreviewID {
		t.Fatal("missing paper trail")
	}
	owner = 16
	call("current", nil, 409, nil)
	owner = 15
	f.Strategy = "second"
	f.Registration = "v2"
	f.Receipt = "proofB"
	f.Equity = "60000"
	f.AsOf++
	sync()
	v = fundingView{}
	call("current", nil, 200, &v)
	if !v.CarryAvailable || !v.NeedsSwitch || v.Policy.Selection.Seed != "100000" || v.Policy.Selection.Mode != "dated" || v.LastPaper != nil {
		t.Fatal(v)
	}
	cmd.Policy = v.Policy
	call("preview", cmd, 409, nil)
	f.Review.Paths = []positionbasis.FlatPath{{Strategy: "second", Registration: "v2", Requested: f.Day, Effective: f.Day, Prior: "2026-12-30", WarmThrough: "2026-12-30", Seed: "100000", Proof: "independent", Initial: "flat", Cost: "main", Weights: map[string]string{"ETHUSDT": "0.18"}}}
	sync()
	call("preview", cmd, 200, &p)
	if p.Equity != "60000" || p.Capital != "100000" || p.Lines[0].TargetUSDT != "18000" {
		t.Fatal(p)
	}
	cmd.PreviewID = p.PreviewID
	call("funding", cmd, 200, nil)
	var row store.PortfolioFundingRevision
	if e := db.Last(&row).Error; e != nil || row.CarriedFrom != 1 || row.Revision != 2 {
		t.Fatal(row, e)
	}
	f.Day = "2027-01-04"
	f.Strategy = "third"
	f.Registration = "v3"
	sync()
	v = fundingView{}
	call("current", nil, 200, &v)
	if v.CarryAvailable || v.Policy.Selection.Seed != "" {
		t.Fatal("old mark carried", v)
	}
}
