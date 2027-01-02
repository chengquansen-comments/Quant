package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"quantsaas/internal/agent/config"
	"quantsaas/internal/agent/exchange"
	"strings"
	"time"
)

type readOnly struct{ upstream http.RoundTripper }

func (t readOnly) RoundTrip(req *http.Request) (*http.Response, error) {
	if req.Method != http.MethodGet || req.URL.Scheme != "https" || req.URL.Host != "api.binance.com" ||
		(req.URL.Path != "/api/v3/time" && req.URL.Path != "/api/v3/account") {
		return nil, errors.New("not a read operation")
	}
	if req.URL.Path == "/api/v3/time" {
		req = req.Clone(req.Context())
		// The spot time endpoint requires zero query parameters. Check the
		// reply itself for staleness before allowing any signed account read.
		req.URL.RawQuery = ""
		req.Header.Set("Cache-Control", "no-cache, no-store")
		start := time.Now().UnixMilli()
		resp, err := t.upstream.RoundTrip(req)
		if err != nil {
			return nil, err
		}
		defer resp.Body.Close()
		data, err := io.ReadAll(io.LimitReader(resp.Body, 4097))
		end := time.Now().UnixMilli()
		var clock struct {
			Server int64 `json:"serverTime"`
		}
		if err != nil || resp.StatusCode != 200 || len(data) > 4096 || json.Unmarshal(data, &clock) != nil ||
			end < start || clock.Server <= (start+end)/2-30000 || clock.Server >= (start+end)/2+30000 {
			return nil, errors.New("time request failed verification")
		}
		resp.Body = io.NopCloser(bytes.NewReader(data))
		return resp, nil
	}
	return t.upstream.RoundTrip(req)
}

// This helper has one operation: query the UID of the existing local Binance
// profile. Its stdout is a private pipe to the observer, never an application log.
func main() {
	http.DefaultTransport = readOnly{http.DefaultTransport}
	c, e := config.Load("config.agent.binance.yaml")
	if e != nil || c.Exchange.Sandbox {
		os.Exit(2)
	}
	c.Exchange.ManualSOXSLimit = false
	c.Exchange.ManualSOXSAdd = false
	client, e := exchange.NewBinanceClient(c.Exchange)
	if e != nil {
		os.Exit(3)
	}
	uid, e := client.ManualUMAccountUID()
	if e != nil {
		for i, kind := range []string{"-1021", "-2015", "-1022", "transport failure", "time request", "missing Binance", "decode binance", "-1003", "not a read"} {
			if strings.Contains(e.Error(), kind) {
				os.Exit(10 + i)
			}
		}
	}
	if e != nil || uid <= 0 {
		os.Exit(4)
	}
	fmt.Print(uid)
}
