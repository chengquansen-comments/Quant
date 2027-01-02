//go:build portfolio_install

// Standalone loopback-only simulation. No authentication bypass is compiled
// into the normal application. Only the fixed synthetic identity exists here.
package api

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"github.com/gin-gonic/gin"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	pb "quantsaas/internal/quant/positionbasis"
	"quantsaas/internal/saas/auth"
	"quantsaas/internal/saas/config"
	pp "quantsaas/internal/saas/portfoliopaper"
	"quantsaas/internal/saas/store"
	"sync"
	"time"
)

type demoPaper struct {
	*pp.Service
	days  []pp.Market
	now   time.Time
	scope pp.Scope
}

func (d *demoPaper) ManualUMAccount(user uint) (int64, error) {
	if user != d.scope.User {
		return 0, errors.New("only the paper identity is supported")
	}
	return d.scope.UID, nil
}
func (f *demoPaper) sample(at int64) pp.Snapshot {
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
func (f *demoPaper) Read(_ context.Context, scope pp.Scope, day string, now time.Time) (pp.Bundle, error) {

	b := pp.Bundle{Current: f.sample(now.UnixMilli())}
	for _, m := range f.days {
		at, _ := m.Session.Decision()
		if m.Session.Day > day && at <= now.UnixMilli() {
			b.Closes = append(b.Closes, pp.Close{Market: m, Account: f.sample(at)})
		}
	}

	return b, nil
}
func (f *demoPaper) History(_ context.Context, s pp.Scope, sel pb.Selection, end string) ([]pp.Interval, error) {
	var out []pp.Interval
	for _, m := range f.days {
		d := m.Session.Day
		if d < sel.Date || d > end {
			continue
		}
		at, _ := m.Session.Decision()
		marks := map[string]string{}
		for _, p := range f.sample(at).Positions {
			marks[p.Symbol] = "2000"
		}
		period := pp.Interval{Market: m, Marks: marks, Funding: "0", AsOf: at, Complete: true}
		if len(out) > 0 {
			period.Funding = "-2"
			period.Fills = []pp.Fill{{Symbol: "ETHUSDT", Order: "p", ID: d, Side: "BUY", Qty: "1", Price: "1900", Fee: "0.38", MS: out[len(out)-1].AsOf + 120000}}
		}

		out = append(out, period)
	}
	return out, nil
}
func (f *demoPaper) PaperQuote(ctx context.Context, sym string) (pp.Quote, error) {

	return pp.Quote{Bid: "1999.9", Ask: "2000.1", Tick: "0.1", MS: f.now.UnixMilli()}, nil
}
func (f *demoPaper) PaperReport(ctx context.Context, r pp.Instruction, a pp.Attempt) (pp.Update, error) {

	if r.State == "SENT" || r.State == "UNKNOWN" {
		return pp.Update{Event: "ACK", Client: a.Client, Created: a.MS}, nil
	}
	if r.State == "WORKING" && r.Symbol == "ETHUSDT" {
		tr := pp.Fill{ID: "demo-fill-1", Order: a.Client, Symbol: r.Symbol, Side: r.Side, Qty: "0.01", Price: a.Price, Fee: "0", MS: f.now.UnixMilli()}
		return pp.Update{Event: "FILL", Client: a.Client, Trades: []pp.Fill{tr, tr}}, nil
	}
	return pp.Update{}, nil
}

// DemoServer installs only the synthetic workbench routes. The paper clock is
// frozen for reproducibility. A separate simulation action moves to expiry.
func DemoServer(root, host string) (http.Handler, func(), error) {
	fail := func(e error) (http.Handler, func(), error) { return nil, nil, e }
	gin.SetMode(gin.ReleaseMode)
	cmd := exec.Command("python", "-B", "-X", "utf8", "-m", "tools.soxs_template.test_z8_portfolio_review_feed")
	cmd.Dir = root
	data, e := cmd.Output()
	if e != nil {
		return fail(e)
	}
	clock := time.Date(2027, 1, 5, 21, 20, 0, 0, time.UTC)
	d := &demoPaper{now: clock, scope: pp.Scope{User: 17, UID: 9, Strategy: "Z8.MS275E@0.1.0", Registration: "415035a8f0b359939dc2e959a9c3dae3b1a8d3ae41812fa285389347cb6d3d65"}}
	if e = json.Unmarshal(data, &d.days); e != nil || len(d.days) != 3 {
		return fail(errors.New("合成行情缺失"))
	}
	dir := filepath.Join(root, "paper-state")
	if e = os.MkdirAll(dir, 0700); e != nil {
		return fail(e)
	}
	db, e := store.NewDB(config.DatabaseConfig{DSN: "sqlite://" + filepath.ToSlash(filepath.Join(dir, "isolated.db"))})
	if e != nil {
		return fail(e)
	}
	n := &pp.Native{Root: root}
	release := func() {
		if d.Service != nil {
			_ = d.Release()
		}
		n.Shutdown()
		_ = db.Close()
	}
	d.Service, e = pp.New(db.DB, n, d.scope, d, func() time.Time { return d.now })
	if e != nil {
		release()
		return fail(e)
	}
	ctx := context.Background()
	var count int64
	if err := db.Model(&pp.Receipt{}).Count(&count).Error; err != nil {
		release()
		return fail(err)
	}
	if count == 0 {
		m := d.days[0]
		at, _ := m.Session.Decision()
		a, e := pp.Reconcile(d.sample(at), d.scope, at)
		if e != nil {
			release()
			return fail(e)
		}
		b, e := n.Close(ctx, m, a, nil)
		if e != nil {
			release()
			return fail(e)
		}
		if e = d.LoadAuthorizedPaper(b); e != nil {
			release()
			return fail(e)
		}
	}
	if _, e = d.Tick(ctx); e != nil {
		release()
		return fail(e)
	}
	g := gin.New()
	g.Use(func(c *gin.Context) {
		if c.Request.Host != host || (c.GetHeader("Origin") != "" && c.GetHeader("Origin") != "http://"+host) || c.GetHeader("Sec-Fetch-Site") == "cross-site" {
			c.AbortWithStatus(403)
			return
		}
		c.Header("Cache-Control", "no-store")
		c.Header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
		c.Set("app_role", config.AppRoleDev)
		c.Set(claimsContextKey, &auth.Claims{UserID: d.scope.User})
	})
	registerPortfolioReview(g.Group("/api/v1"), db, d, root)
	g.GET("/", func(c *gin.Context) { c.File(filepath.Join(root, "web", "index.html")) })
	g.Static("/assets", filepath.Join(root, "web", "assets"))
	g.GET("/sandbox/orders", func(c *gin.Context) {
		rows, err := d.Instructions()
		if err != nil {
			c.AbortWithStatus(409)
			return
		}
		var list []any
		for _, r := range rows {
			var tape pp.Record
			if len(r.Tape) > 0 && json.Unmarshal(r.Tape, &tape) != nil {
				c.AbortWithStatus(409)
				return
			}
			list = append(list, gin.H{"symbol": r.Symbol, "status": r.State, "filled": tape.Filled, "notional": tape.Notional, "remaining": tape.Remaining, "open": tape.Open})
		}
		c.JSON(200, gin.H{"simulation": true, "orders_enabled": false, "orders": list})
	})
	g.POST("/sandbox/expiry", func(c *gin.Context) {
		if c.ContentType() != "application/json" {
			c.AbortWithStatus(400)
			return
		}
		d.now = time.Date(2027, 1, 7, 8, 0, 0, 0, pp.Beijing)
		defer func() { d.now = clock }()
		total, e := d.Sweep(c.Request.Context())
		if e != nil {
			c.AbortWithStatus(409)
			return
		}
		c.JSON(200, gin.H{"expired": total})
	})
	var mu sync.Mutex
	stop := make(chan struct{})
	done := make(chan struct{})
	go func() {
		defer close(done)
		poll := time.NewTicker(time.Second)
		defer poll.Stop()
		for {
			select {
			case <-stop:
				return
			case <-poll.C:
				mu.Lock()
				e := d.Fence(db.DB)
				if e == nil {
					e = d.ProcessPaper(ctx)
				}
				mu.Unlock()
				if e != nil {
					fmt.Fprintln(os.Stderr, "模拟任务待核", e)
				}
			}
		}
	}()
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { mu.Lock(); defer mu.Unlock(); g.ServeHTTP(w, r) }), func() { close(stop); <-done; mu.Lock(); defer mu.Unlock(); release() }, nil
}
