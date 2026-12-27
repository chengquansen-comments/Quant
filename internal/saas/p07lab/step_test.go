package p07lab

import (
	"math"
	"testing"
)

func sample() (Spec, Event) {
	s := Spec{Rule: Rule{Family: "extended", Side: 1, K: 4, Arm: "follow"}, Stop: .01, Entry: 1, Exit: 1, Leverage: 10, Share: .1, Hold: 5, Fill: 1}
	e := Event{Signal: Signal{A: 5, B: 5, Sign: 1, Finish: .9}, Bars: make([]Minute, 40)}
	for i := range e.Bars {
		e.Bars[i] = Minute{1, 1, 1, 1, 0}
	}
	return s, e
}
func TestTriggerAndDelayedExit(t *testing.T) {
	s, e := sample()
	e.Bars[2][3] = .989
	e.Bars[3] = Minute{.98, .98, .98, .98, 0}
	v := Replay(s, e)
	if v.Trigger != 2 || v.Exit != 3 || math.Abs(v.Net+.02) > 1e-10 || v.Overrun < .009 {
		t.Fatal(v)
	}
	s.Exit = 3
	if Replay(s, e).Exit != 5 {
		t.Fatal("late")
	}
}
func TestStopCannotPreemptMargin(t *testing.T) {
	s, e := sample()
	s.Leverage = 20
	e.Bars[1][3] = .979
	if Replay(s, e).Status != "margin_stress" {
		t.Fatal("early stop")
	}
	s.Side = -1
	e.Bars[1][2] = 1.021
	if Replay(s, e).Status != "margin_stress" {
		t.Fatal("short stress")
	}
}
func TestShortFundingAndPartial(t *testing.T) {
	s, e := sample()
	s.Side = -1
	e.Bars[2][4] = .001
	e.Bars[3][2] = 1.02
	e.Bars[4][0] = 1.02
	s.Fill = .5
	v := Replay(s, e)
	if v.Exit != 5 || v.Funding >= 0 || math.Abs(v.Net+.0045) > 1e-10 {
		t.Fatal(v)
	}
	e.Bars[2][1] = 0
	if Replay(s, e).Status != "missing_mark" {
		t.Fatal("missing mark")
	}
}
func TestFirstOnly(t *testing.T) {
	s, e := sample()
	es := []Event{e, e, e, e}
	for i, v := range []int{100, 130, 160, 170} {
		es[i].T = v
	}
	ids := origins(es, s.Rule)
	if len(ids) != 2 || ids[1] != 2 {
		t.Fatal(ids)
	}
	s.Arm = "fade"
	s.Side = -1
	if len(origins(es, s.Rule)) != 2 {
		t.Fatal("pair")
	}
}
