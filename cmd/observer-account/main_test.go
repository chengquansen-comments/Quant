package main

import (
	"fmt"
	"io"
	"net/http"
	"strings"
	"testing"
	"time"
)

type testRoundTrip func(*http.Request) (*http.Response, error)

func (f testRoundTrip) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }
func TestObserverClockTransport(t *testing.T) {
	for _, test := range []struct {
		offset int64
		status int
		pass   bool
	}{{1000, 200, true}, {-60000, 200, false}, {60000, 200, false}, {0, 400, false}} {
		req, _ := http.NewRequest(http.MethodGet, "https://api.binance.com/api/v3/time?_=1", nil)
		tr := readOnly{testRoundTrip(func(in *http.Request) (*http.Response, error) {
			if in.URL.RawQuery != "" || in.Header.Get("Cache-Control") == "" {
				t.Fatal("unexpected clock parameters")
			}
			data := fmt.Sprintf(`{"serverTime":%d}`, time.Now().UnixMilli()+test.offset)
			return &http.Response{StatusCode: test.status, Body: io.NopCloser(strings.NewReader(data))}, nil
		})}
		reply, err := tr.RoundTrip(req)
		if (err == nil) != test.pass {
			t.Fatal("incorrect verification result")
		}
		if err == nil {
			body, e := io.ReadAll(reply.Body)
			reply.Body.Close()
			if e != nil || len(body) == 0 {
				t.Fatal("time client cannot read verified body")
			}
		}
		if req.URL.RawQuery != "_=1" {
			t.Fatal("mutated input")
		}
	}
}
func TestObserverRejectsTrades(t *testing.T) {
	tr := readOnly{}
	for _, path := range []string{"/api/v3/time", "/api/v3/account", "/papi/v1/um/order"} {
		req, _ := http.NewRequest(http.MethodPost, "https://api.binance.com"+path, nil)
		if _, err := tr.RoundTrip(req); err == nil {
			t.Fatal("write request")
		}
	}
}
