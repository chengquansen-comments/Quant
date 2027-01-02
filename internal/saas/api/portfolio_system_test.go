package api

import (
	"bytes"
	"context"
	"encoding/json"
	"github.com/gin-gonic/gin"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	pb "quantsaas/internal/quant/positionbasis"
	"quantsaas/internal/saas/auth"
	"quantsaas/internal/saas/config"
	pp "quantsaas/internal/saas/portfoliopaper"
	"quantsaas/internal/saas/store"
	"sync"
	"testing"
	"time"
)

type isolatedFeed struct {
	missing int
	offline bool
	balanceBindingStub
	*pp.Service
	days   []pp.Market
	now    time.Time
	scope  pp.Scope
	db     *store.DB
	api    *gin.Engine
	modify func(*pp.Bundle)
}

func (f *isolatedFeed) sample(at int64) pp.Snapshot {
	s := pp.Snapshot{Scope: f.scope, From: at - 8*86400000, AsOf: at, Equity: "80000", Available: "65000", Pages: 1, Expected: 1, Ordinary: true, Conditional: true, Trades: true}
	for i, sym := range []string{"BTCUSDT", "ETHUSDT", "SOLUSDT", "HYPEUSDT", "SOXSUSDT", "SOXLUSDT", "SPYUSDT"} {
		spec := pb.Limits{Limit: "2000", QuoteSide: "BUY", Minimum: "5", MinimumQty: "0.01", BookMS: at, Shock: -.35, Tiers: [][3]float64{{1000000, .01, 0}}}
		if i == 4 {
			spec.QuoteSide = "SELL"
			spec.Shock = .45
		}
		p := pp.Position{Symbol: sym, Held: "0", Entry: "0", Mark: "2000", Step: "0.01", Limits: spec}
		if q, ok := map[string]string{"ETHUSDT": "8", "SOLUSDT": "5", "HYPEUSDT": "0.5", "SOXSUSDT": "-0.25"}[sym]; ok {
			p.Held = q
			p.Entry = "2000"
			p.Age = 3
			if sym == "ETHUSDT" || sym == "SOLUSDT" {
				p.Limits.QuoteSide = "SELL"
			}
		}
		s.Positions = append(s.Positions, p)
	}
	return s
}
func (f *isolatedFeed) Read(_ context.Context, scope pp.Scope, day string, now time.Time) (pp.Bundle, error) {
	if f.offline {
		return pp.Bundle{}, context.DeadlineExceeded
	}
	b := pp.Bundle{Current: f.sample(now.UnixMilli())}
	for _, m := range f.days {
		at, _ := m.Session.Decision()
		if m.Session.Day > day && at <= now.UnixMilli() {
			b.Closes = append(b.Closes, pp.Close{Market: m, Account: f.sample(at)})
		}
	}
	if f.modify != nil {
		f.modify(&b)
	}
	return b, nil
}
func (f *isolatedFeed) attach(t *testing.T, n *pp.Native) {
	t.Helper()
	if f.Service != nil {
		if e := f.Release(); e != nil {
			t.Fatal(e)
		}
	}
	srv, err := pp.New(f.db.DB, n, f.scope, f, func() time.Time { return f.now })
	if err != nil {
		t.Fatal(err)
	}
	f.Service = srv
	g := gin.New()
	group := g.Group("/api/v1", func(c *gin.Context) {
		c.Set("app_role", config.AppRoleDev)
		c.Set(claimsContextKey, &auth.Claims{UserID: 17})
	})
	registerPortfolioReview(group, f.db, f, t.TempDir())
	f.api = g
}

var simWorker = &pp.Native{}

func TestMain(m *testing.M) {
	code := m.Run()
	simWorker.Shutdown()
	os.Exit(code)
}

var sampleData = sync.OnceValues(func() ([]byte, error) {
	root, _ := filepath.Abs("../../..")
	simWorker.Root = root
	cmd := exec.Command("python", "-B", "-X", "utf8", "-m", "tools.soxs_template.test_z8_portfolio_review_feed")
	cmd.Dir = root
	return cmd.Output()
})

func fixture(t *testing.T) *isolatedFeed {
	t.Helper()
	data, e := sampleData()
	if e != nil {
		t.Fatal(e)
	}
	db, e := store.NewDB(config.DatabaseConfig{DSN: "sqlite://" + filepath.ToSlash(filepath.Join(t.TempDir(), "paper.db"))})
	if e != nil {
		t.Fatal(e)
	}
	t.Cleanup(func() { db.Close() })
	f := &isolatedFeed{db: db, balanceBindingStub: balanceBindingStub{9, 9}, scope: pp.Scope{User: 17, UID: 9, Strategy: "Z8.MS275E@0.1.0", Registration: "415035a8f0b359939dc2e959a9c3dae3b1a8d3ae41812fa285389347cb6d3d65"}}
	if json.Unmarshal(data, &f.days) != nil || len(f.days) != 3 {
		t.Fatal("market")
	}
	n := simWorker
	f.attach(t, n)
	m := f.days[0]
	at, _ := m.Session.Decision()
	a, e := pp.Reconcile(f.sample(at), f.scope, at)
	if e != nil {
		t.Fatal(e)
	}
	prior, e := n.Close(context.Background(), m, a, nil)
	if e != nil {
		t.Fatal(e)
	}
	if e = f.LoadAuthorizedPaper(prior); e != nil {
		t.Fatal(e)
	}
	f.now = time.UnixMilli(at).Add(20 * time.Minute)
	return f
}
func (f *isolatedFeed) call(action string, cmd portfolioCommand) (int, []byte) {
	body, _ := json.Marshal(cmd)
	verb := map[string]string{"preview": "POST", "current": "GET", "funding": "PUT", "paper": "POST"}[action]
	r := httptest.NewRequest(verb, "/api/v1/portfolio-review/"+action, bytes.NewReader(body))
	r.Header.Set("Content-Type", "application/json")
	r.RemoteAddr = "127.0.0.1:1010"
	w := httptest.NewRecorder()
	f.api.ServeHTTP(w, r)
	return w.Code, w.Body.Bytes()
}
func (f *isolatedFeed) preview(t *testing.T, cmd portfolioCommand) pb.Review {
	t.Helper()
	status, b := f.call("preview", cmd)
	var out pb.Review
	if status != 200 || json.Unmarshal(b, &out) != nil || out.OrdersEnabled || len(out.Lines) != 7 || out.PreviewID == "" {
		t.Fatalf("preview %d %s", status, b)
	}
	return out
}
func trial() portfolioCommand {
	var rev uint64
	return portfolioCommand{Revision: &rev, Policy: pb.DefaultPolicy(), Portion: "100"}
}
func TestPortfolioSystemDailyWithoutChat(t *testing.T) {
	f := fixture(t)
	ctx := context.Background()
	for i, m := range f.days[1:] {
		at, _ := m.Session.Decision()
		f.now = time.UnixMilli(at).Add(20 * time.Minute)
		job, e := f.Tick(ctx)
		if e != nil || job == nil {
			t.Fatal("scheduled", e)
		}
		p := f.preview(t, trial())
		if p.Day != m.Session.Day || p.Receipt != job.Receipt || p.PreviewID != job.PreviewID || p.Lines[1].TargetUSDT == "0" || p.Lines[1].Limit == "" || p.Lines[1].Notional == "" || p.Lines[1].Allowed == "0" || p.Capital != "80000" {
			t.Fatal("scheduled/manual mismatch", p.Day)
		}
		if _, e = f.Tick(ctx); e != nil {
			t.Fatal(e)
		}
		var count int64
		for model, num := range map[any]int64{&pp.Receipt{}: int64(i + 2), &pp.Daily{}: int64(i + 1), &store.PortfolioPaperBatch{}: 0, &store.TradingRequest{}: 0} {
			if e = f.db.Model(model).Count(&count).Error; e != nil || count != num {
				t.Fatalf("count %T = %d %v", model, count, e)
			}
		}
	}
}
