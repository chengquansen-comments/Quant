package api

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/gin-gonic/gin"
	"quantsaas/internal/quant/positionbasis"
	"quantsaas/internal/saas/auth"
	"quantsaas/internal/saas/config"
)

type balanceBindingStub struct{ um, soxs int64 }

func (s balanceBindingStub) ManualUMAccount(uint) (int64, error) { return s.um, nil }
func (s balanceBindingStub) ManualSOXSAccount(uint) (int64, bool, int, error) {
	return s.soxs, true, 1, nil
}

func TestPositionBasisPreview(t *testing.T) {
	root := t.TempDir()
	dir := filepath.Join(root, "data", "local", "soxs_template", "private", "position-basis")
	write := func(name string, v any) {
		t.Helper()
		if e := os.MkdirAll(filepath.Dir(name), 0700); e != nil {
			t.Fatal(e)
		}
		raw, e := json.Marshal(v)
		if e != nil {
			t.Fatal(e)
		}
		if e = os.WriteFile(name, raw, 0600); e != nil {
			t.Fatal(e)
		}
	}
	active := filepath.Join(root, "runbooks", "official-portfolio-review.json")
	write(active, gin.H{"strategy": "s", "registration": "r"})
	doc := basisEnvelope{Owner: 7, Account: 9, Frame: positionbasis.Frame{
		Version: positionbasis.Version, Strategy: "s", Registration: "r", Receipt: "p", AsOf: time.Now().UnixMilli(),
		Day: "2026-12-30", Equity: "80000", Available: "19000",
		Curve: []positionbasis.Close{{Day: "2026-12-29", NAV: "10", Previous: "2026-12-28"}, {Day: "2026-12-30", NAV: "11", Previous: "2026-12-29"}},
		Legs:  []positionbasis.Leg{{Symbol: "ETHUSDT", Weight: "0.1", Held: "3", Pending: "1", Step: "0.01", Mark: "2000"}},
	}}
	target := filepath.Join(dir, "7-9.json")
	write(target, doc)
	preview := func(body string, status int, user uint, role config.AppRole, stub balanceBindingStub) positionbasis.Preview {
		t.Helper()
		g := gin.New()
		group := g.Group("/api/v1", func(c *gin.Context) { c.Set("app_role", role); c.Set(claimsContextKey, &auth.Claims{UserID: user}) })
		registerPositionBasis(group, stub, root)
		req := httptest.NewRequest(http.MethodPost, "/api/v1/account-holdings/position-basis", strings.NewReader(body))
		req.RemoteAddr = "127.0.0.1:7777"
		req.Header.Set("Content-Type", "application/json")
		w := httptest.NewRecorder()
		g.ServeHTTP(w, req)
		if w.Code != status || w.Header().Get("Cache-Control") != "no-store" && w.Code == 200 {
			t.Fatalf("%d %s", w.Code, w.Body.String())
		}
		var out positionbasis.Preview
		if status == 200 {
			if e := json.Unmarshal(w.Body.Bytes(), &out); e != nil {
				t.Fatal(e)
			}
			if out.OrdersEnabled {
				t.Fatal("order authority")
			}
		}
		return out
	}
	mode := config.AppRoleDev
	who := balanceBindingStub{9, 9}
	unified := `{"mode":"unified"}`
	dated := `{"mode":"dated","start_date":"2026-12-29","initial_usdt":"100000"}`
	a := preview(unified, 200, 7, mode, who)
	b := preview(dated, 200, 7, mode, who)
	if a.Capital != "80000" || b.Capital != "110000" || a.Legs[0].Delta != "0" || b.Legs[0].Delta != "1.5" || a.BasisID == b.BasisID {
		t.Fatal(a, b)
	}
	preview(unified, 403, 0, mode, who)
	preview(unified, 403, 7, config.AppRoleLab, who)
	preview(unified, 409, 8, mode, who)
	preview(unified, 409, 7, mode, balanceBindingStub{8, 9})
	preview(unified, 409, 7, mode, balanceBindingStub{})
	preview(`{"mode":"unified","actual_equity":"500000"}`, 400, 7, mode, who)
	preview(`{"mode":"dated","start_date":"2026-12-28","initial_usdt":"500"}`, 422, 7, mode, who)
	doc.Frame.AsOf -= 16 * 60000
	write(target, doc)
	preview(unified, 409, 7, mode, who)
	doc.Frame.AsOf = time.Now().UnixMilli()
	write(target, doc)
	write(active, gin.H{"strategy": "other", "registration": "r"})
	preview(unified, 409, 7, mode, who)
}
