package rebalance

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestArchiveRejectsUntrustedAndStale(t *testing.T) {
	t.Setenv("RB_AUDIT_READONLY_DSN", "")
	id := strings.Repeat("a", 64)
	d := map[string]any{"environment": "PRODUCTION", "source": "SAAS_POSTGRES_AGENT", "ledger": id,
		"account": id, "registration": id, "instance": id, "release": id, "orders": []any{map[string]any{"quantity": "1"}}}
	b, _ := json.Marshal(d)
	if VerifyArchive("TestPortfolioLiveMakerAndUnknownOrder", b) != ErrPending {
		t.Fatal("JSON alone is not proof")
	}
	if VerifyArchive("TestPortfolioLiveNoSuchCase", b) != ErrBlocked {
		t.Fatal("unregistered test")
	}
	if len(origins) != 16 {
		t.Fatal("missing registered origins")
	}
	for test, keys := range origins {
		seen := map[string]bool{}
		for _, k := range keys {
			seen[strings.Split(k, ".")[0]] = true
		}
		if len(seen) < 2 {
			t.Fatal(test, "needs independent producers")
		}
	}
	r := SourceRecord{Environment: "PRODUCTION", Account: id, Instance: id, Release: id, Ledger: id, Registration: id,
		Producer: "venue", Kind: "orders", ObservedMS: 8, EventID: "event", Body: []byte(`[{"quantity":"1"}]`)}
	if e := matching(r, "venue.orders", d, 12); e != nil {
		t.Fatal(e)
	}
	for i, change := range []func(*SourceRecord){
		func(r *SourceRecord) { r.Ledger = "another" }, func(r *SourceRecord) { r.Producer = "local" },
		func(r *SourceRecord) { r.Body = []byte(`[{"quantity":"2"}]`) }, func(r *SourceRecord) { r.Environment = "PAPER" },
		func(r *SourceRecord) { r.ObservedMS = 13 }, func(r *SourceRecord) { r.Account = "alternate" },
	} {
		x := r
		change(&x)
		if matching(x, "venue.orders", d, 12) != ErrBlocked {
			t.Fatal(i)
		}
	}
}
