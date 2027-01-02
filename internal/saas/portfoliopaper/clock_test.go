package portfoliopaper

import (
	"testing"
	"time"
)

func ts(s string) int64 {
	v, e := time.Parse(time.RFC3339, s)
	if e != nil {
		panic(e)
	}
	return v.UnixMilli()
}
func TestPortfolioLoopDecisionClock(t *testing.T) {
	for _, v := range []struct{ day, prior, close, want string }{
		{"2026-11-27", "2026-11-25", "18:00", "20:00"},
		{"2026-07-06", "2026-07-02", "20:00", "20:00"},
		{"2027-01-04", "2026-12-31", "21:00", "21:00"},
		{"2027-01-04", "2026-12-31", "20:00", ""},
		{"2027-01-03", "2026-12-31", "21:00", ""},
	} {
		s := Session{v.day, v.prior, ts(v.day + "T" + v.close + ":00Z")}
		got, err := s.Decision()
		if v.want == "" {
			if err == nil {
				t.Error("invalid session accepted", v.day)
			}
		} else if err != nil || got != ts(v.day+"T"+v.want+":00Z") {
			t.Error("wrong decision instant", v.day, got, err)
		}
	}
	if Due(time.UnixMilli(ts("2027-01-04T21:19:59Z"))) || !Due(time.UnixMilli(ts("2027-01-04T21:20:00Z"))) {
		t.Error("05:20 gate")
	}
}
