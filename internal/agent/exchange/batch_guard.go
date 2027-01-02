package exchange

import "quantsaas/internal/protocol"

// CheckBatchLimit verifies a server-bound draft against the Agent's current
// account and instrument. Pure preflight only, with no HTTP calls or signing.
func CheckBatchLimit(b protocol.BatchBound, account, client string, now int64, q protocol.BatchBook, history []protocol.BatchAttempt, spec BatchInstrument) (protocol.BatchDraft, error) {
	invalid := func() (protocol.BatchDraft, error) { return protocol.BatchDraft{}, protocol.ErrBatch }
	if spec.Symbol != b.Symbol || spec.Tick != b.Tick || spec.Step != b.Step || !spec.Trading || !spec.PostOnly || !spec.OneWay {
		return invalid()
	}
	switch b.Symbol {
	case "ETHUSDT", "SOLUSDT", "HYPEUSDT":
		if b.ReduceOnly != (b.Side == "SELL") {
			return invalid()
		}
	case "SOXSUSDT":
		if !spec.ExistingShort || b.ReduceOnly != (b.Side == "BUY") {
			return invalid()
		}
	default:
		return invalid()
	}
	draft, err := protocol.MakerDraft(b, account, client, now, q, history)
	if err != nil || draft.Action == "LOOKUP" {
		return draft, err
	}
	if !protocol.BatchSizeAllowed(b, draft, spec.MinQty, spec.MaxQty, spec.MinNotional) {
		return invalid()
	}
	return draft, nil
}

type BatchInstrument struct {
	Symbol, Tick, Step, MinQty, MaxQty, MinNotional string
	Trading, PostOnly, OneWay, ExistingShort        bool
}
