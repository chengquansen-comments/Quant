package api

import (
	"encoding/json"
	"quantsaas/internal/saas/store"
	"sync"
	"testing"
	"time"
)

func approved(t *testing.T, f *isolatedFeed) portfolioCommand {
	t.Helper()
	f.now = time.Date(2027, 1, 5, 21, 20, 0, 0, time.UTC)
	cmd := trial()
	cmd.PreviewID = f.preview(t, cmd).PreviewID
	if status, b := f.call("funding", cmd); status != 200 {
		t.Fatal(status, string(b))
	}
	*cmd.Revision = 1
	cmd.PreviewID = f.preview(t, cmd).PreviewID
	cmd.RequestID = "manual-paper-001"
	return cmd
}
func TestPortfolioSystemConcurrentManualConfirm(t *testing.T) {
	f := fixture(t)
	cmd := approved(t, f)
	var wg sync.WaitGroup
	fresh := make(chan bool, 8)
	for i := 0; i < 8; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			status, b := f.call("paper", cmd)
			var res struct {
				Duplicate bool
				Status    string
			}
			if status != 200 || json.Unmarshal(b, &res) != nil || res.Status != "SIMULATED" {
				t.Errorf("manual confirm %d", status)
				return
			}
			fresh <- !res.Duplicate
		}()
	}
	wg.Wait()
	close(fresh)
	n := 0
	for first := range fresh {
		if first {
			n++
		}
	}
	if n != 1 {
		t.Fatal("approval count", n)
	}
	rows, e := f.Instructions()
	if e != nil || len(rows) != 4 {
		t.Fatal("missing per-order queue", e, len(rows))
	}
	seen := map[string]bool{}
	for _, r := range rows {
		if seen[r.Client] || r.State != "QUEUED" || r.Preview != cmd.PreviewID || r.Client == "" || r.Batch != rows[0].Batch {
			t.Fatal("queue")
		}
		seen[r.Client] = true
	}
	var count int64
	for m, want := range map[any]int64{&store.PortfolioPaperBatch{}: 1, &store.TradingRequest{}: 0, &store.ManualUMOrder{}: 0, &store.ManualSOXSOrder{}: 0} {
		if f.db.Model(m).Count(&count).Error != nil || count != want {
			t.Fatal("wrong writes", count, want)
		}
	}
	cmd.Portion = "50"
	if status, _ := f.call("paper", cmd); status != 409 {
		t.Fatal("mutable manual confirmation")
	}
}
