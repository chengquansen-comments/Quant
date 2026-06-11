package ws

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"strings"
	"sync"
	"time"

	agentconfig "quantsaas/internal/agent/config"
	"quantsaas/internal/protocol"

	"github.com/gorilla/websocket"
	"go.uber.org/zap"
)

const (
	initialReconnectDelay = time.Second
	maxReconnectDelay     = 5 * time.Minute
	heartbeatInterval     = 30 * time.Second
)

type Exchange interface {
	PlaceOrder(cmd protocol.TradeCommand) (protocol.Execution, error)
	GetBalances() ([]protocol.Balance, error)
}

type AgentClient struct {
	cfg        agentconfig.AgentConfig
	exchange   Exchange
	logger     *zap.Logger
	httpClient *http.Client
	dialer     *websocket.Dialer
}

type loginRequest struct {
	Email    string `json:"email"`
	Password string `json:"password"`
}

type loginResponse struct {
	Token       string `json:"token"`
	AccessToken string `json:"access_token"`
	JWT         string `json:"jwt"`
}

type connWriter struct {
	conn *websocket.Conn
	mu   sync.Mutex
}

func NewAgentClient(cfg agentconfig.AgentConfig, exchange Exchange, logger *zap.Logger) *AgentClient {
	if logger == nil {
		logger = zap.NewNop()
	}
	return &AgentClient{
		cfg:      cfg,
		exchange: exchange,
		logger:   logger,
		httpClient: &http.Client{
			Timeout: 15 * time.Second,
		},
		dialer: websocket.DefaultDialer,
	}
}

func (c *AgentClient) Run(ctx context.Context) {
	delay := initialReconnectDelay
	for {
		select {
		case <-ctx.Done():
			return
		default:
		}

		err := c.runOnce(ctx)
		if err != nil && !errors.Is(err, context.Canceled) {
			c.logger.Warn("agent connection loop", zap.Error(err))
		}

		select {
		case <-ctx.Done():
			return
		case <-time.After(delay):
		}

		delay *= 2
		if delay > maxReconnectDelay {
			delay = maxReconnectDelay
		}
	}
}

func (c *AgentClient) runOnce(ctx context.Context) error {
	token, err := c.login(ctx)
	if err != nil {
		return fmt.Errorf("login to saas: %w", err)
	}

	wsURL, err := agentWebSocketURL(c.cfg.SaaSURL)
	if err != nil {
		return err
	}

	conn, _, err := c.dialer.DialContext(ctx, wsURL, nil)
	if err != nil {
		return fmt.Errorf("connect websocket: %w", err)
	}
	defer conn.Close()

	writer := &connWriter{conn: conn}
	if err := writer.write(protocol.MessageTypeAuth, protocol.AuthMessage{Token: token}); err != nil {
		return err
	}
	if err := c.awaitAuthResult(conn); err != nil {
		return err
	}
	if err := c.sendInitialDelta(writer); err != nil {
		return err
	}

	heartbeatCtx, cancelHeartbeat := context.WithCancel(ctx)
	defer cancelHeartbeat()
	go c.heartbeatLoop(heartbeatCtx, writer)

	for {
		select {
		case <-ctx.Done():
			return ctx.Err()
		default:
		}

		var message protocol.Message
		if err := conn.ReadJSON(&message); err != nil {
			return fmt.Errorf("read websocket message: %w", err)
		}

		switch message.Type {
		case protocol.MessageTypeCommand:
			var cmd protocol.TradeCommand
			if err := json.Unmarshal(message.Payload, &cmd); err != nil {
				c.logger.Warn("decode trade command", zap.Error(err))
				continue
			}
			if err := writer.write(protocol.MessageTypeCommandAck, protocol.CommandAckMessage{ClientOrderID: cmd.ClientOrderID}); err != nil {
				return err
			}
			go c.executeCommand(writer, cmd)
		case protocol.MessageTypeHeartbeatAck:
		case protocol.MessageTypeReportAck:
		default:
			c.logger.Debug("ignore websocket message", zap.String("type", message.Type))
		}
	}
}

func (c *AgentClient) login(ctx context.Context) (string, error) {
	endpoint := strings.TrimRight(c.cfg.SaaSURL, "/") + "/api/v1/auth/login"
	body, err := json.Marshal(loginRequest{
		Email:    c.cfg.Email,
		Password: c.cfg.Password,
	})
	if err != nil {
		return "", err
	}

	req, err := http.NewRequestWithContext(ctx, http.MethodPost, endpoint, bytes.NewReader(body))
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "application/json")

	resp, err := c.httpClient.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	var payload loginResponse
	if err := json.NewDecoder(resp.Body).Decode(&payload); err != nil {
		return "", fmt.Errorf("decode login response: %w", err)
	}

	token := firstNonEmpty(payload.Token, payload.AccessToken, payload.JWT)
	if token == "" {
		return "", errors.New("login response did not contain a token")
	}
	return token, nil
}

func (c *AgentClient) awaitAuthResult(conn *websocket.Conn) error {
	_ = conn.SetReadDeadline(time.Now().Add(10 * time.Second))
	defer conn.SetReadDeadline(time.Time{})

	var message protocol.Message
	if err := conn.ReadJSON(&message); err != nil {
		return fmt.Errorf("read auth result: %w", err)
	}
	if message.Type != protocol.MessageTypeAuthResult {
		return fmt.Errorf("unexpected first websocket response %q", message.Type)
	}

	var payload protocol.AuthResultMessage
	if err := json.Unmarshal(message.Payload, &payload); err != nil {
		return fmt.Errorf("decode auth result payload: %w", err)
	}
	if !payload.Success {
		return fmt.Errorf("agent websocket auth rejected: %s", payload.Error)
	}
	return nil
}

func (c *AgentClient) sendInitialDelta(writer *connWriter) error {
	balances, err := c.exchange.GetBalances()
	if err != nil {
		return fmt.Errorf("load initial balances: %w", err)
	}
	report := protocol.DeltaReport{
		Balances: balances,
	}
	return writer.write(protocol.MessageTypeDeltaReport, report)
}

func (c *AgentClient) executeCommand(writer *connWriter, cmd protocol.TradeCommand) {
	report := protocol.DeltaReport{
		ClientOrderID: cmd.ClientOrderID,
	}

	execution, err := c.exchange.PlaceOrder(cmd)
	if err != nil {
		report.Error = err.Error()
	} else {
		report.Execution = &execution
	}

	balances, balanceErr := c.exchange.GetBalances()
	if balanceErr != nil {
		if report.Error == "" {
			report.Error = balanceErr.Error()
		} else {
			report.Error += "; balance refresh: " + balanceErr.Error()
		}
	}
	report.Balances = balances

	if err := writer.write(protocol.MessageTypeDeltaReport, report); err != nil {
		c.logger.Warn("send delta report", zap.String("client_order_id", cmd.ClientOrderID), zap.Error(err))
	}
}

func (c *AgentClient) heartbeatLoop(ctx context.Context, writer *connWriter) {
	ticker := time.NewTicker(heartbeatInterval)
	defer ticker.Stop()

	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			if err := writer.write(protocol.MessageTypeHeartbeat, protocol.HeartbeatMessage{
				TimestampMS: time.Now().UnixMilli(),
			}); err != nil {
				c.logger.Warn("send heartbeat", zap.Error(err))
				return
			}
		}
	}
}

func (w *connWriter) write(messageType string, payload any) error {
	raw, err := json.Marshal(payload)
	if err != nil {
		return fmt.Errorf("marshal websocket payload: %w", err)
	}

	w.mu.Lock()
	defer w.mu.Unlock()
	return w.conn.WriteJSON(protocol.Message{
		Type:    messageType,
		Payload: raw,
	})
}

func agentWebSocketURL(saasURL string) (string, error) {
	parsed, err := url.Parse(strings.TrimSpace(saasURL))
	if err != nil {
		return "", fmt.Errorf("parse saas_url: %w", err)
	}
	switch parsed.Scheme {
	case "http":
		parsed.Scheme = "ws"
	case "https":
		parsed.Scheme = "wss"
	case "ws", "wss":
	default:
		return "", fmt.Errorf("unsupported saas_url scheme %q", parsed.Scheme)
	}
	parsed.Path = strings.TrimRight(parsed.Path, "/") + "/ws/agent"
	parsed.RawQuery = ""
	parsed.Fragment = ""
	return parsed.String(), nil
}

func firstNonEmpty(values ...string) string {
	for _, value := range values {
		if strings.TrimSpace(value) != "" {
			return value
		}
	}
	return ""
}
