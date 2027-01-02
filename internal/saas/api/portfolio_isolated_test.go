//go:build portfolio_install

package api

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	pb "quantsaas/internal/quant/positionbasis"
	"strings"
	"testing"
	"time"
)

func TestPortfolioSystemIsolatedInstall(t *testing.T) {
	root := os.Getenv("PAPER_INSTALLED_ROOT")
	work, e := os.Getwd()
	if e != nil || root == "" || os.Getenv("PYTHONPATH") != "" || !strings.EqualFold(work, filepath.Join(root, "internal", "saas", "api")) {
		t.Fatal("requires a separate locked installation")
	}
	for _, bad := range []string{"config.agent.yaml", "config.yaml", "data", "paper-state", ".git"} {
		if _, e = os.Stat(filepath.Join(root, bad)); !os.IsNotExist(e) {
			t.Fatal("dirty install", bad)
		}
	}
	client := &http.Client{Timeout: 20 * time.Second, Transport: &http.Transport{Proxy: nil, DisableKeepAlives: true}}
	var base string
	start := func() func() {
		ctx, cancel := context.WithTimeout(context.Background(), 100*time.Second)
		proc := exec.CommandContext(ctx, filepath.Join(root, "portfolio-paper.exe"))
		proc.Dir = root
		stdin, err := proc.StdinPipe()
		if err != nil {
			t.Fatal(err)
		}
		stdout, err := proc.StdoutPipe()
		if err != nil {
			t.Fatal(err)
		}
		var stderr bytes.Buffer
		proc.Stderr = &stderr
		if err = proc.Start(); err != nil {
			cancel()
			t.Fatal(err)
		}
		stopped := false
		stop := func() {
			if stopped {
				return
			}
			stopped = true
			stdin.Close()
			if err := proc.Wait(); err != nil {
				t.Errorf("shutdown %v %.240s", err, stderr.String())
			}
			cancel()
		}
		t.Cleanup(stop)
		lines := bufio.NewScanner(stdout)
		base = ""
		for lines.Scan() {
			if strings.HasPrefix(lines.Text(), "PAPER http://127.0.0.1:") {
				base = strings.TrimPrefix(lines.Text(), "PAPER ")
				break
			}
		}
		if base == "" {
			stop()
			t.Fatal("isolated server did not start")
		}
		go func() {
			for lines.Scan() {
			}
		}()
		return stop
	}
	call := func(method, path string, p any, v any) {
		t.Helper()
		data, _ := json.Marshal(p)
		req, err := http.NewRequest(method, base+path, bytes.NewReader(data))
		if err != nil {
			t.Fatal(err)
		}
		req.Header.Set("Content-Type", "application/json")
		r, err := client.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		defer r.Body.Close()
		raw, _ := io.ReadAll(r.Body)
		if r.StatusCode != 200 {
			t.Fatalf("%s %d %.200s", path, r.StatusCode, raw)
		}
		if path == "/" {
			if !bytes.Contains(raw, []byte("/assets/")) || !bytes.Contains(raw, []byte("组合工作台")) {
				t.Fatal("missing workbench")
			}
			return
		}
		if err = json.Unmarshal(raw, v); err != nil {
			t.Fatal(err)
		}
	}
	const route = "/api/v1/portfolio-review/"
	type state struct {
		Simulation    bool
		OrdersEnabled bool `json:"orders_enabled"`
		Orders        []struct{ Symbol, Status, Filled, Notional, Open string }
	}
	orders := func() state {
		var v state
		call("GET", "/sandbox/orders", nil, &v)
		if !v.Simulation || v.OrdersEnabled {
			t.Fatal("wrong mode")
		}
		return v
	}
	stop := start()
	call("GET", "/", nil, nil)
	if len(orders().Orders) != 0 {
		t.Fatal("orders before confirmation")
	}
	var cmd = trial()
	var r pb.Review
	call("POST", route+"preview", cmd, &r)
	if r.Day != "2027-01-05" || r.Capital != "80000" || r.OrdersEnabled || len(r.Lines) != 7 {
		t.Fatal("preview")
	}
	cmd.PreviewID = r.PreviewID
	var save struct{ Revision uint64 }
	call("PUT", route+"funding", cmd, &save)
	if save.Revision != 1 {
		t.Fatal("funding")
	}
	cmd.Revision = &save.Revision
	call("POST", route+"preview", cmd, &r)
	cmd.PreviewID = r.PreviewID
	cmd.RequestID = "isolated-approval-001"
	var result struct {
		Status    string
		Duplicate bool
	}
	call("POST", route+"paper", cmd, &result)
	if result.Status != "SIMULATED" || result.Duplicate {
		t.Fatal("paper approval")
	}
	deadline := time.Now().Add(18 * time.Second)
	for {
		z := orders()
		if len(z.Orders) == 4 && z.Orders[0].Status == "PARTIAL" && z.Orders[0].Notional == "20" {
			break
		}
		if time.Now().After(deadline) {
			t.Fatal("isolated background paper processing did not complete")
		}
		time.Sleep(120 * time.Millisecond)
	}
	stop()
	stop = start()
	call("POST", route+"paper", cmd, &result)
	if !result.Duplicate || len(orders().Orders) != 4 {
		t.Fatal("restart duplicated batch")
	}
	var expired struct{ Expired int }
	call("POST", "/sandbox/expiry", nil, &expired)
	if expired.Expired != 4 {
		t.Fatal("expiry", expired)
	}
	post := orders()
	if len(post.Orders) != 4 || post.Orders[0].Notional != "20" {
		t.Fatal("lost partial fill")
	}
	for _, r := range post.Orders {
		if r.Status != "EXPIRED" || r.Open != "0" {
			t.Fatal("orphan order")
		}
	}
	stop()
}
