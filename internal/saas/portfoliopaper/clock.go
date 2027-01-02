// Package portfoliopaper runs only with an isolated store and an explicit simulated feed.
package portfoliopaper

import (
	"errors"
	"time"
	_ "time/tzdata"
)

type Session struct {
	Day, Previous string
	CloseMS       int64
}

var Beijing = time.FixedZone("CST", 8*3600)

func (s Session) Decision() (int64, error) {
	ny, e := time.LoadLocation("America/New_York")
	if e != nil {
		return 0, e
	}
	d, e := time.Parse(time.DateOnly, s.Day)
	p, pe := time.Parse(time.DateOnly, s.Previous)
	close := time.UnixMilli(s.CloseMS).In(ny)
	if e != nil || pe != nil || !p.Before(d) || close.Format(time.DateOnly) != s.Day || close.Weekday() == time.Sunday || close.Weekday() == time.Saturday ||
		(close.Hour() != 13 && close.Hour() != 16) || close.Minute() != 0 || close.Second() != 0 || close.Nanosecond() != 0 {
		return 0, errors.New("纽约交易时钟不符")
	}
	return max(s.CloseMS, d.Add(20*time.Hour).UnixMilli()), nil
}
func Due(now time.Time) bool { v := now.In(Beijing); return v.Hour()*60+v.Minute() >= 320 }
