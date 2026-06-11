package exchange

import (
	"net/http"
	"net/http/httptest"
	"reflect"
	"testing"

	"quantsaas/internal/protocol"
)

func TestGetBalancesFallsBackToUTAAssetsForUnifiedAccount(t *testing.T) {
	paths := []string{}
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		paths = append(paths, r.URL.Path)
		switch r.URL.Path {
		case bitgetSpotAssetsPath:
			if got := r.URL.Query().Get("assetType"); got != "all" {
				t.Fatalf("expected classic assets query assetType=all, got %q", got)
			}
			w.WriteHeader(http.StatusBadRequest)
			_, _ = w.Write([]byte(`{"code":"40085","msg":"You are in Unified Account mode, and the Classic Account API is not supported at this time","requestTime":1781148218118,"data":null}`))
		case bitgetUTAAssetsPath:
			_, _ = w.Write([]byte(`{"code":"00000","msg":"success","data":{"accountEquity":"388.02908049","assets":[{"coin":"BGB","equity":"219.61685169","usdValue":"388.02908049","available":"219.61685169","locked":"0","debt":"0"},{"coin":"USDT","equity":"6.3","usdValue":"6.3","available":"6.1","locked":"0.2","debt":"0"}]}}`))
		default:
			t.Fatalf("unexpected path %s", r.URL.Path)
		}
	}))
	defer server.Close()

	client := newBitgetTestClient(server)
	balances, err := client.GetBalances()
	if err != nil {
		t.Fatalf("get balances: %v", err)
	}

	want := []protocol.Balance{
		{Asset: "BGB", Available: 219.61685169, Frozen: 0},
		{Asset: "USDT", Available: 6.1, Frozen: 0.2},
	}
	if !reflect.DeepEqual(balances, want) {
		t.Fatalf("unexpected balances\nwant=%+v\n got=%+v", want, balances)
	}
	if !reflect.DeepEqual(paths, []string{bitgetSpotAssetsPath, bitgetUTAAssetsPath}) {
		t.Fatalf("unexpected request paths %v", paths)
	}
}

func TestGetBalancesUsesClassicSpotAssetsWhenSupported(t *testing.T) {
	paths := []string{}
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		paths = append(paths, r.URL.Path)
		if r.URL.Path != bitgetSpotAssetsPath {
			t.Fatalf("unexpected path %s", r.URL.Path)
		}
		_, _ = w.Write([]byte(`{"code":"00000","msg":"success","data":[{"coin":"usdt","available":"1.5","frozen":"0.25","locked":"0.75"}]}`))
	}))
	defer server.Close()

	client := newBitgetTestClient(server)
	balances, err := client.GetBalances()
	if err != nil {
		t.Fatalf("get balances: %v", err)
	}

	want := []protocol.Balance{{Asset: "USDT", Available: 1.5, Frozen: 1}}
	if !reflect.DeepEqual(balances, want) {
		t.Fatalf("unexpected balances\nwant=%+v\n got=%+v", want, balances)
	}
	if !reflect.DeepEqual(paths, []string{bitgetSpotAssetsPath}) {
		t.Fatalf("unexpected request paths %v", paths)
	}
}

func newBitgetTestClient(server *httptest.Server) *BitgetClient {
	return &BitgetClient{
		baseURL:    server.URL,
		apiKey:     "api-key",
		secretKey:  "secret-key",
		passphrase: "passphrase",
		locale:     defaultLocale,
		httpClient: server.Client(),
	}
}
