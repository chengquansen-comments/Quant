package portfoliopaper

import (
	"context"
	"encoding/json"
	"errors"
)

// A simulation source supplies observations only. There is deliberately no
// real order submission function, account configuration or transport.
type PaperFeed interface {
	PaperQuote(context.Context, string) (Quote, error)
	PaperReport(context.Context, Instruction, Attempt) (Update, error)
}

// ProcessPaper advances each existing approval once. An uncertain submission
// is queried by its original client ID, never changed back into a new intent.
func (s *Service) ProcessPaper(ctx context.Context) error {
	rows, e := s.Instructions()
	if e != nil {
		return e
	}
	if len(rows) == 0 {
		return nil
	}
	provider, ok := s.feed.(PaperFeed)
	if !ok {
		return errors.New("缺少隔离模拟回报源")
	}
	var issues []error
	for _, r := range rows {
		if err := ctx.Err(); err != nil {
			return err
		}
		switch r.State {
		case "QUEUED":
			q, err := provider.PaperQuote(ctx, r.Symbol)
			if err == nil {
				_, err = s.Advance(r.ID, Update{Event: "SEND", Book: q})
			}
			if err != nil {
				issues = append(issues, err)
			}
		case "SENT", "UNKNOWN", "PARTIAL", "WORKING":
			var tape Record
			if json.Unmarshal(r.Tape, &tape) != nil || len(tape.Attempts) == 0 {
				return invalid
			}
			a := tape.Attempts[len(tape.Attempts)-1]
			u, err := provider.PaperReport(ctx, r, a)
			if err != nil {
				issues = append(issues, err)
				continue
			}
			if u.Event == "" {
				continue
			}
			if u.Client != a.Client || u.Event == "REPLACE" || u.Event == "SEND" {
				issues = append(issues, invalid)
				continue
			}
			if _, err = s.Advance(r.ID, u); err != nil {
				issues = append(issues, err)
			}
		}
	}
	// Failed coverage never implies cancellation or releases an obligation.
	if len(issues) > 0 {
		return errors.Join(issues...)
	}
	_, e = s.Sweep(ctx)
	return e
}
