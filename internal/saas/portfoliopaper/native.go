package portfoliopaper

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"os/exec"
	"quantsaas/internal/saas/strategyregistry"
	"quantsaas/internal/strategies/ms275e"
	"sync"
	"time"
)

type Market struct {
	Session Session
	Row     json.RawMessage
}

func (n *Native) Latest(ctx context.Context, at time.Time) (string, error) {
	var day string
	err := n.run(ctx, map[string]int64{"Latest": at.UnixMilli()}, 0, &day)
	if err == nil {
		_, err = time.Parse(time.DateOnly, day)
	}
	return day, err
}

type Book struct {
	Day     string
	Weights map[string]string
	State   json.RawMessage
}
type Native struct {
	Root  string
	mu    sync.Mutex
	cmd   *exec.Cmd
	input io.WriteCloser
	out   *json.Decoder
}

func (n *Native) Shutdown() { n.mu.Lock(); defer n.mu.Unlock(); n.stop() }
func (n *Native) stop() {
	if n.cmd != nil {
		n.input.Close()
		_ = n.cmd.Process.Kill()
		_ = n.cmd.Wait()
		n.cmd = nil
	}
}
func (n *Native) start() error {
	if n.cmd != nil {
		return nil
	}
	cmd := exec.Command("python", "-B", "-X", "utf8", "-m", "tools.soxs_template.z8_portfolio_review_adapter")
	cmd.Dir = n.Root
	in, e := cmd.StdinPipe()
	if e != nil {
		return e
	}
	out, e := cmd.StdoutPipe()
	if e != nil {
		in.Close()
		return e
	}
	if e = cmd.Start(); e != nil {
		in.Close()
		out.Close()
		return e
	}
	n.cmd, n.input, n.out = cmd, in, json.NewDecoder(out)
	return nil
}

// A bounded, private stream connects the existing allocation adapter to SaaS.
// No phase or order is accepted from a browser, Agent or network socket.
func (n *Native) run(ctx context.Context, req any, expected int, out any) (err error) {
	n.mu.Lock()
	defer n.mu.Unlock()
	if err = ctx.Err(); err != nil {
		return err
	}
	if err = n.start(); err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(ctx, 60*time.Second)
	defer cancel()
	proc := n.cmd.Process
	done := make(chan struct{})
	cancelWatch := context.AfterFunc(ctx, func() { _ = proc.Kill(); close(done) })
	defer func() {
		if !cancelWatch() {
			<-done
			err = ctx.Err()
		}
		if err != nil {
			n.stop()
		}
	}()
	enc := json.NewEncoder(n.input)
	if err = enc.Encode(req); err != nil {
		return err
	}
	var state *ms275e.State
	count := 0
	for {
		var msg struct {
			Init   *ms275e.State
			Event  *ms275e.Event
			Result json.RawMessage
			Error  string
		}
		if err = n.out.Decode(&msg); err != nil {
			return err
		}
		switch {
		case msg.Init != nil && count%5 == 0 && (state == nil || state.Phase == "basket") && msg.Init.Phase == "basket":
			state = msg.Init
		case msg.Event != nil && state != nil && count < expected:
			next, y, e := strategyregistry.RunMS275EEvent(*state, *msg.Event, ms275e.DefaultParams())
			if e != nil {
				return e
			}
			if err = enc.Encode(map[string]any{"State": next, "Decision": y}); err != nil {
				return err
			}
			state = &next
			count++
		case len(msg.Result) > 0 && count == expected && (expected == 0 || state != nil && state.Phase == "basket"):
			return json.Unmarshal(msg.Result, out)
		default:
			return errors.New("原生输入或审批不完整 " + msg.Error)
		}
	}
}
func (n *Native) Close(ctx context.Context, market Market, a Checked, previous *Book) (Book, error) {
	var b Book
	ms, e := market.Session.Decision()
	if e != nil || ms > a.AsOf || (previous != nil && previous.Day != market.Session.Previous) {
		return b, invalid
	}
	var prior json.RawMessage
	if previous != nil {
		prior = previous.State
		if len(prior) == 0 {
			return b, invalid
		}
	}
	e = n.run(ctx, map[string]any{"Account": a, "Market": market, "Previous": prior}, 5, &b)
	if e != nil {
		return Book{}, e
	}
	if b.Day != market.Session.Day || len(b.State) == 0 || len(b.Weights) != 7 {
		return Book{}, invalid
	}
	return b, nil
}
