package protocol

import "encoding/json"

const (
	MessageTypeAuth         = "auth"
	MessageTypeAuthResult   = "auth_result"
	MessageTypeCommand      = "command"
	MessageTypeCommandAck   = "command_ack"
	MessageTypeDeltaReport  = "delta_report"
	MessageTypeReportAck    = "report_ack"
	MessageTypeHeartbeat    = "heartbeat"
	MessageTypeHeartbeatAck = "heartbeat_ack"
)

type Message struct {
	Type    string          `json:"type"`
	Payload json.RawMessage `json:"payload,omitempty"`
}

type AuthMessage struct {
	Token string `json:"token"`
}

type AuthResultMessage struct {
	Success bool   `json:"success"`
	Error   string `json:"error,omitempty"`
}

type CommandAckMessage struct {
	ClientOrderID string `json:"client_order_id"`
}

type ReportAckMessage struct {
	ClientOrderID string `json:"client_order_id,omitempty"`
}

type HeartbeatMessage struct {
	TimestampMS int64 `json:"timestamp_ms"`
}

type DeltaReport struct {
	ClientOrderID string     `json:"client_order_id,omitempty"`
	Execution     *Execution `json:"execution,omitempty"`
	Balances      []Balance  `json:"balances"`
	Error         string     `json:"error,omitempty"`
}
