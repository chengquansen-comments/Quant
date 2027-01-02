package api

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"quantsaas/internal/saas/rebalance"
	"testing"
)

func finishLiveCheck(t *testing.T) {
	t.Helper()
	if t.Failed() {
		return
	}
	// A functional test is not a production attestation. Only an independently
	// bound, read-only source can emit the production marker.
	t.Log("RB_ENGINEERING_OK")
	if os.Getenv("PORTFOLIO_AUDIT_ONLY") != "1" || os.Getenv("RB_SOURCE_SHA") == "" {
		return
	}
	path := filepath.Join("..", "..", "..", "data", "local", "soxs_template", "private", "portfolio-acceptance", "current.json")
	b, e := os.ReadFile(path)
	if e != nil || !json.Valid(b) || fmt.Sprintf("%x", sha256.Sum256(b)) != os.Getenv("RB_SOURCE_SHA") {
		t.Fatal("production input changed")
	}
	if e = rebalance.VerifyArchive(t.Name(), b); e == rebalance.ErrPending {
		t.Log("RB_EXTERNAL_PENDING")
		return
	} else if e != nil {
		t.Fatal("production provenance mismatch")
	}
	t.Logf("PORTFOLIO_AUDIT_SHA256=%x", sha256.Sum256(b))
}
