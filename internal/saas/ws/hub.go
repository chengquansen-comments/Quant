package ws

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"sync"
	"time"

	"quantsaas/internal/protocol"
	"quantsaas/internal/saas/auth"
	"quantsaas/internal/saas/instance"
	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
	"github.com/gorilla/websocket"
	"go.uber.org/zap"
)

const firstMessageTimeout = 10 * time.Second

type Hub struct {
	db    *store.DB
	redis *store.Redis
	log   *zap.Logger

	upgrader websocket.Upgrader
	conns    sync.Map
}

type agentConn struct {
	userID uint
	conn   *websocket.Conn
	mu     sync.Mutex
}

func NewHub(db *store.DB, redis *store.Redis, logger *zap.Logger) *Hub {
	if logger == nil {
		logger = zap.NewNop()
	}
	return &Hub{
		db:    db,
		redis: redis,
		log:   logger,
		upgrader: websocket.Upgrader{
			CheckOrigin: func(_ *http.Request) bool { return true },
		},
	}
}

func (h *Hub) SendToAgent(_ context.Context, userID uint, cmd protocol.TradeCommand) error {
	value, ok := h.conns.Load(userID)
	if !ok {
		return instance.ErrAgentNotConnected
	}

	conn, ok := value.(*agentConn)
	if !ok || conn == nil {
		return instance.ErrAgentNotConnected
	}
	if err := conn.write(protocol.MessageTypeCommand, cmd); err != nil {
		h.conns.Delete(userID)
		_ = conn.close()
		return fmt.Errorf("send command to agent: %w", err)
	}
	return nil
}

func (h *Hub) HandleConnection(c *gin.Context) {
	wsConn, err := h.upgrader.Upgrade(c.Writer, c.Request, nil)
	if err != nil {
		h.log.Warn("upgrade websocket", zap.Error(err))
		return
	}
	defer wsConn.Close()

	_ = wsConn.SetReadDeadline(time.Now().Add(firstMessageTimeout))

	var first protocol.Message
	if err := wsConn.ReadJSON(&first); err != nil {
		h.log.Warn("read first websocket message", zap.Error(err))
		return
	}
	if first.Type != protocol.MessageTypeAuth {
		_ = writeWSMessage(wsConn, protocol.MessageTypeAuthResult, protocol.AuthResultMessage{
			Success: false,
			Error:   "first websocket message must be auth",
		})
		return
	}

	var authPayload protocol.AuthMessage
	if err := json.Unmarshal(first.Payload, &authPayload); err != nil {
		_ = writeWSMessage(wsConn, protocol.MessageTypeAuthResult, protocol.AuthResultMessage{
			Success: false,
			Error:   "invalid auth payload",
		})
		return
	}

	claims, err := auth.ParseToken(authPayload.Token)
	if err != nil {
		_ = writeWSMessage(wsConn, protocol.MessageTypeAuthResult, protocol.AuthResultMessage{
			Success: false,
			Error:   "invalid token",
		})
		return
	}

	agent := &agentConn{
		userID: claims.UserID,
		conn:   wsConn,
	}
	if previous, loaded := h.conns.LoadOrStore(claims.UserID, agent); loaded {
		prev := previous.(*agentConn)
		h.conns.Store(claims.UserID, agent)
		_ = prev.close()
	}

	if err := agent.write(protocol.MessageTypeAuthResult, protocol.AuthResultMessage{Success: true}); err != nil {
		h.conns.Delete(claims.UserID)
		return
	}
	_ = wsConn.SetReadDeadline(time.Time{})

	defer func() {
		if current, ok := h.conns.Load(claims.UserID); ok && current == agent {
			h.conns.Delete(claims.UserID)
		}
	}()

	for {
		var message protocol.Message
		if err := wsConn.ReadJSON(&message); err != nil {
			if !websocket.IsCloseError(err, websocket.CloseNormalClosure, websocket.CloseGoingAway) {
				h.log.Warn("read websocket message", zap.Uint("user_id", claims.UserID), zap.Error(err))
			}
			return
		}

		switch message.Type {
		case protocol.MessageTypeHeartbeat:
			var hb protocol.HeartbeatMessage
			_ = json.Unmarshal(message.Payload, &hb)
			if err := agent.write(protocol.MessageTypeHeartbeatAck, hb); err != nil {
				return
			}
		case protocol.MessageTypeDeltaReport:
			var report protocol.DeltaReport
			if err := json.Unmarshal(message.Payload, &report); err != nil {
				h.log.Warn("decode delta report", zap.Uint("user_id", claims.UserID), zap.Error(err))
				continue
			}
			if err := h.processDeltaReport(c.Request.Context(), claims.UserID, report); err != nil {
				h.log.Warn("process delta report", zap.Uint("user_id", claims.UserID), zap.String("client_order_id", report.ClientOrderID), zap.Error(err))
				continue
			}
			if err := agent.write(protocol.MessageTypeReportAck, protocol.ReportAckMessage{ClientOrderID: report.ClientOrderID}); err != nil {
				return
			}
		default:
			h.log.Debug("ignore websocket message", zap.Uint("user_id", claims.UserID), zap.String("type", message.Type))
		}
	}
}

func (h *Hub) IsConnected(userID uint) bool {
	_, ok := h.conns.Load(userID)
	return ok
}

func (h *Hub) Close() {
	h.conns.Range(func(key, value any) bool {
		conn, ok := value.(*agentConn)
		if ok && conn != nil {
			_ = conn.close()
		}
		h.conns.Delete(key)
		return true
	})
}

func (c *agentConn) write(messageType string, payload any) error {
	raw, err := json.Marshal(payload)
	if err != nil {
		return fmt.Errorf("marshal ws payload: %w", err)
	}

	c.mu.Lock()
	defer c.mu.Unlock()
	return c.conn.WriteJSON(protocol.Message{
		Type:    messageType,
		Payload: raw,
	})
}

func (c *agentConn) close() error {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.conn == nil {
		return nil
	}
	err := c.conn.Close()
	c.conn = nil
	return err
}

func writeWSMessage(conn *websocket.Conn, messageType string, payload any) error {
	raw, err := json.Marshal(payload)
	if err != nil {
		return err
	}
	return conn.WriteJSON(protocol.Message{
		Type:    messageType,
		Payload: raw,
	})
}
