package portfoliopaper

import (
	"context"
	"encoding/json"
	"errors"
	"time"
)

func (n *Native) NextClose(ctx context.Context, t time.Time) (time.Time, error) {
	var at int64
	e := n.run(ctx, map[string]int64{"NextClose": t.UnixMilli()}, 0, &at)
	if e != nil || at <= t.UnixMilli() {
		return time.Time{}, invalid
	}
	return time.UnixMilli(at), nil
}
func dueCrypto(now, created time.Time) bool {
	local := now.In(Beijing)
	return local.Hour() >= 8 && local.AddDate(0, 0, -1).Format(time.DateOnly) == created.In(Beijing).Format(time.DateOnly)
}

// Only accepted, still working paper orders can expire. Creation comes from
// the current simulated acknowledgement, not the plan or its predecessor.
func (s *Service) Sweep(ctx context.Context) (int, error) {
	rows, e := s.Instructions()
	if e != nil {
		return 0, e
	}
	now := s.now()
	confirmed := 0
	verified := false
	var from int64
	var issues []error
	for _, r := range rows {
		if r.State == "UNKNOWN" {
			issues = append(issues, errors.New("未核实订单待查"))
			continue
		}
		if r.State != "WORKING" && r.State != "PARTIAL" {
			continue
		}
		var tape Record
		if json.Unmarshal(r.Tape, &tape) != nil || len(tape.Attempts) == 0 {
			return confirmed, invalid
		}
		current := tape.Attempts[len(tape.Attempts)-1]
		if current.Created <= 0 || current.Created > now.UnixMilli() {
			return confirmed, invalid
		}
		created := time.UnixMilli(current.Created)
		due := dueCrypto(now, created)
		if r.Symbol == "SOXSUSDT" {
			close, e := s.native.NextClose(ctx, created)
			if e != nil {
				return confirmed, e
			}
			due = !now.Before(close)
		}
		if !verified {
			sample, e := s.feed.Read(ctx, s.scope, "", now)
			if e != nil {
				return confirmed, e
			}
			checked, e := Reconcile(sample.Current, s.scope, now.UnixMilli())
			if e != nil || checked.From > current.Created {
				return confirmed, invalid
			}
			from = checked.From
			verified = true
		}
		if from > current.Created {
			return confirmed, invalid
		}
		if !due {
			continue
		}
		if _, e = s.advance(r.ID, Update{Event: "EXPIRE", Client: current.Client}, true); e != nil {
			issues = append(issues, e)
		} else {
			confirmed++
		}
	}
	return confirmed, errors.Join(issues...)
}
