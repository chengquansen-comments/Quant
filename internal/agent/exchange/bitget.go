package exchange

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"

	agentconfig "quantsaas/internal/agent/config"
	"quantsaas/internal/protocol"
)

const (
	bitgetProdBaseURL    = "https://api.bitget.com"
	bitgetSandboxBaseURL = "https://api.bitget.com"
	defaultLocale        = "en-US"

	bitgetSpotAssetsPath = "/api/v2/spot/account/assets"
	bitgetUTAAssetsPath  = "/api/v3/account/assets"
)

type BitgetClient struct {
	baseURL    string
	apiKey     string
	secretKey  string
	passphrase string
	locale     string
	httpClient *http.Client
}

type bitgetEnvelope struct {
	Code        string          `json:"code"`
	Msg         string          `json:"msg"`
	Message     string          `json:"message"`
	RequestTime int64           `json:"requestTime"`
	Data        json.RawMessage `json:"data"`
}

type placeOrderRequest struct {
	Symbol    string `json:"symbol"`
	Side      string `json:"side"`
	OrderType string `json:"orderType"`
	Size      string `json:"size"`
	ClientOID string `json:"clientOid"`
}

type placeOrderResponse struct {
	OrderID   string `json:"orderId"`
	ClientOID string `json:"clientOid"`
}

type assetResponse struct {
	Coin      string `json:"coin"`
	Available string `json:"available"`
	Frozen    string `json:"frozen"`
	Locked    string `json:"locked"`
}

type utaAssetsResponse struct {
	Assets []utaAssetResponse `json:"assets"`
}

type utaAssetResponse struct {
	Coin      string `json:"coin"`
	Available string `json:"available"`
	Locked    string `json:"locked"`
}

func NewBitgetClient(cfg agentconfig.ExchangeConfig) (*BitgetClient, error) {
	if strings.TrimSpace(cfg.Name) == "" || !strings.EqualFold(cfg.Name, "bitget") {
		return nil, fmt.Errorf("unsupported exchange %q", cfg.Name)
	}
	baseURL := bitgetProdBaseURL
	if cfg.Sandbox {
		baseURL = bitgetSandboxBaseURL
	}

	return &BitgetClient{
		baseURL:    baseURL,
		apiKey:     cfg.APIKey,
		secretKey:  cfg.SecretKey,
		passphrase: cfg.Passphrase,
		locale:     defaultLocale,
		httpClient: &http.Client{Timeout: 15 * time.Second},
	}, nil
}

func (c *BitgetClient) PlaceOrder(cmd protocol.TradeCommand) (protocol.Execution, error) {
	side := strings.ToLower(strings.TrimSpace(cmd.Action))
	if side != "buy" && side != "sell" {
		return protocol.Execution{}, fmt.Errorf("unsupported action %q", cmd.Action)
	}

	size := cmd.QtyAsset
	if side == "buy" {
		size = cmd.AmountUSDT
	}
	if size <= 0 {
		return protocol.Execution{}, errors.New("order size must be greater than 0")
	}

	reqBody := placeOrderRequest{
		Symbol:    cmd.Symbol,
		Side:      side,
		OrderType: "market",
		Size:      formatFloat(size),
		ClientOID: cmd.ClientOrderID,
	}
	bodyBytes, err := json.Marshal(reqBody)
	if err != nil {
		return protocol.Execution{}, fmt.Errorf("marshal bitget order: %w", err)
	}

	var resp placeOrderResponse
	if err := c.signedRequest(http.MethodPost, "/api/v2/spot/trade/place-order", nil, bodyBytes, &resp); err != nil {
		return protocol.Execution{}, err
	}

	return protocol.Execution{
		OrderID:       resp.OrderID,
		ClientOrderID: firstNonEmpty(resp.ClientOID, cmd.ClientOrderID),
		Symbol:        cmd.Symbol,
		Action:        strings.ToUpper(side),
		ExecutedAtMS:  time.Now().UnixMilli(),
		Raw: map[string]any{
			"order_id":        resp.OrderID,
			"client_order_id": firstNonEmpty(resp.ClientOID, cmd.ClientOrderID),
		},
	}, nil
}

func (c *BitgetClient) GetBalances() ([]protocol.Balance, error) {
	balances, err := c.getClassicSpotBalances()
	if err == nil {
		return balances, nil
	}
	if !isUnifiedAccountModeError(err) {
		return nil, err
	}
	return c.getUTABalances()
}

func (c *BitgetClient) getClassicSpotBalances() ([]protocol.Balance, error) {
	query := url.Values{}
	query.Set("assetType", "all")

	var assets []assetResponse
	if err := c.signedRequest(http.MethodGet, bitgetSpotAssetsPath, query, nil, &assets); err != nil {
		return nil, err
	}

	balances := make([]protocol.Balance, 0, len(assets))
	for _, asset := range assets {
		available, err := strconv.ParseFloat(asset.Available, 64)
		if err != nil {
			continue
		}
		frozen := parseFloat(asset.Frozen) + parseFloat(asset.Locked)
		balances = append(balances, protocol.Balance{
			Asset:     strings.ToUpper(asset.Coin),
			Available: available,
			Frozen:    frozen,
		})
	}
	return balances, nil
}

func (c *BitgetClient) getUTABalances() ([]protocol.Balance, error) {
	var resp utaAssetsResponse
	if err := c.signedRequest(http.MethodGet, bitgetUTAAssetsPath, nil, nil, &resp); err != nil {
		return nil, err
	}

	balances := make([]protocol.Balance, 0, len(resp.Assets))
	for _, asset := range resp.Assets {
		available, err := strconv.ParseFloat(asset.Available, 64)
		if err != nil {
			continue
		}
		balances = append(balances, protocol.Balance{
			Asset:     strings.ToUpper(asset.Coin),
			Available: available,
			Frozen:    parseFloat(asset.Locked),
		})
	}
	return balances, nil
}

func isUnifiedAccountModeError(err error) bool {
	if err == nil {
		return false
	}
	return strings.Contains(err.Error(), `"code":"40085"`) ||
		strings.Contains(err.Error(), "Unified Account mode") ||
		strings.Contains(err.Error(), "Classic Account API is not supported")
}

func (c *BitgetClient) signedRequest(method, path string, query url.Values, body []byte, dst any) error {
	queryString := ""
	if query != nil {
		queryString = query.Encode()
	}

	fullURL := c.baseURL + path
	if queryString != "" {
		fullURL += "?" + queryString
	}

	req, err := http.NewRequest(method, fullURL, bytes.NewReader(body))
	if err != nil {
		return fmt.Errorf("build bitget request: %w", err)
	}

	timestamp := strconv.FormatInt(time.Now().UnixMilli(), 10)
	signature := c.signature(timestamp, method, path, queryString, body)

	req.Header.Set("ACCESS-KEY", c.apiKey)
	req.Header.Set("ACCESS-SIGN", signature)
	req.Header.Set("ACCESS-TIMESTAMP", timestamp)
	req.Header.Set("ACCESS-PASSPHRASE", c.passphrase)
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("locale", c.locale)

	resp, err := c.httpClient.Do(req)
	if err != nil {
		return fmt.Errorf("perform bitget request: %w", err)
	}
	defer resp.Body.Close()

	raw, err := io.ReadAll(resp.Body)
	if err != nil {
		return fmt.Errorf("read bitget response: %w", err)
	}

	if resp.StatusCode >= 300 {
		return fmt.Errorf("bitget http %d: %s", resp.StatusCode, strings.TrimSpace(string(raw)))
	}

	var envelope bitgetEnvelope
	if err := json.Unmarshal(raw, &envelope); err != nil {
		return fmt.Errorf("decode bitget envelope: %w", err)
	}
	if envelope.Code != "00000" {
		return fmt.Errorf("bitget api error %s: %s", envelope.Code, firstNonEmpty(envelope.Message, envelope.Msg))
	}
	if dst == nil || len(envelope.Data) == 0 {
		return nil
	}
	if err := json.Unmarshal(envelope.Data, dst); err != nil {
		return fmt.Errorf("decode bitget data: %w", err)
	}
	return nil
}

func (c *BitgetClient) signature(timestamp, method, path, query string, body []byte) string {
	payload := timestamp + strings.ToUpper(method) + path
	if query != "" {
		payload += "?" + query
	}
	payload += string(body)

	mac := hmac.New(sha256.New, []byte(c.secretKey))
	_, _ = mac.Write([]byte(payload))
	return base64.StdEncoding.EncodeToString(mac.Sum(nil))
}

func formatFloat(v float64) string {
	return strconv.FormatFloat(v, 'f', -1, 64)
}

func parseFloat(s string) float64 {
	v, err := strconv.ParseFloat(s, 64)
	if err != nil {
		return 0
	}
	return v
}

func firstNonEmpty(values ...string) string {
	for _, value := range values {
		if strings.TrimSpace(value) != "" {
			return value
		}
	}
	return ""
}
