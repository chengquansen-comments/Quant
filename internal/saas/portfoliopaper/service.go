package portfoliopaper

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"gorm.io/gorm"
	pb "quantsaas/internal/quant/positionbasis"
	"quantsaas/internal/saas/store"
	"time"
)

type Close struct {
	Market  Market
	Account Snapshot
}
type Bundle struct {
	Current Snapshot
	Closes  []Close
}
type Feed interface {
	Read(context.Context, Scope, string, time.Time) (Bundle, error)
}

// Only explicitly injected paper services use these tables. Production has no writer.
type Receipt struct {
	Partition      string `gorm:"primaryKey;size:64"`
	Day            string `gorm:"primaryKey;size:10"`
	Parent, Digest string
	Body           []byte
}
type Daily struct {
	Partition        string `gorm:"primaryKey;size:64"`
	Date             string `gorm:"primaryKey;size:10"`
	Receipt          string
	Report, Activity []byte
}
type Service struct {
	epoch  uint64
	wall   func() time.Time
	db     *gorm.DB
	native *Native
	scope  Scope
	id     string
	feed   Feed
	now    func() time.Time
}

func hash(v any) string {
	b, e := json.Marshal(v)
	if e != nil {
		return ""
	}
	return fmt.Sprintf("%x", sha256.Sum256(b))
}
func New(db *gorm.DB, n *Native, s Scope, f Feed, now func() time.Time) (*Service, error) {
	return newAt(db, n, s, f, now, time.Now)
}
func newAt(db *gorm.DB, n *Native, s Scope, f Feed, now, wall func() time.Time) (*Service, error) {
	if db == nil || db.Dialector.Name() != "sqlite" || n == nil || f == nil || now == nil || s.User == 0 || s.UID <= 0 || s.Strategy != "Z8.MS275E@0.1.0" || s.Registration != "415035a8f0b359939dc2e959a9c3dae3b1a8d3ae41812fa285389347cb6d3d65" {
		return nil, invalid
	}
	srv := &Service{db: db, native: n, scope: s, id: hash(s), feed: f, now: now, wall: wall}
	if e := srv.acquire(); e != nil {
		return nil, e
	}
	if e := db.AutoMigrate(&Receipt{}, &Daily{}, &Instruction{}); e != nil {
		srv.Release()
		return nil, e
	}
	return srv, nil
}
func (s *Service) receipt(b Book, parent string) (Receipt, error) {
	data, e := json.Marshal(b)
	if e != nil {
		return Receipt{}, e
	}
	return Receipt{Partition: s.id, Day: b.Day, Parent: parent, Body: data, Digest: hash([]any{s.id, parent, b})}, nil
}

// LoadAuthorizedPaper accepts an existing paper checkpoint. It never synthesizes
// a predecessor or initializes a real strategy journal.
func (s *Service) LoadAuthorizedPaper(b Book) error {
	var state struct {
		Scope    Scope
		Day      string
		Approval struct {
			Day, Strategy string
			Core          []json.Number
			Third         []float64
			Approved      bool `json:"submission_approved"`
		}
	}
	if json.Unmarshal(b.State, &state) != nil || state.Scope != s.scope || state.Day != b.Day || state.Approval.Strategy != s.scope.Strategy || state.Approval.Day != b.Day || state.Approval.Approved || b.Day != "2026-12-31" {
		return invalid
	}
	assets := []string{"BTCUSDT", "ETHUSDT", "SOLUSDT", "HYPEUSDT", "SOXSUSDT", "SOXLUSDT", "SPYUSDT"}
	if len(state.Approval.Core) != len(assets) || len(b.Weights) != len(assets) || len(state.Approval.Third) != 4 {
		return invalid
	}
	for i, name := range assets {
		v, e := state.Approval.Core[i].Float64()
		q := rat(b.Weights[name])
		if e != nil || q == nil {
			return invalid
		}
		actual, _ := q.Float64()
		if actual != v {
			return invalid
		}
	}
	for _, w := range state.Approval.Third {
		if w != 0 {
			return invalid
		}
	}
	row, e := s.receipt(b, "")
	if e != nil {
		return e
	}
	return s.write(s.db, func(tx *gorm.DB) error { return tx.Create(&row).Error })
}
func (s *Service) read(ctx context.Context, tx *gorm.DB) (pb.Frame, Checked, error) {
	var f pb.Frame
	var empty Checked
	var row Receipt
	if e := tx.Where("partition = ?", s.id).Order("day DESC").Take(&row).Error; e != nil {
		return f, empty, e
	}
	var book Book
	if json.Unmarshal(row.Body, &book) != nil || row.Day != book.Day || row.Digest != hash([]any{s.id, row.Parent, book}) {
		return f, empty, invalid
	}
	now := s.now()
	batch, e := s.feed.Read(ctx, s.scope, book.Day, now)
	if e != nil {
		return f, empty, e
	}
	a, e := Reconcile(batch.Current, s.scope, now.UnixMilli())
	if e != nil {
		return f, empty, e
	}
	var add []Receipt
	latest, err := s.native.Latest(ctx, now)
	if err != nil {
		return f, empty, err
	}
	end := row.Day
	if len(batch.Closes) > 0 {
		end = batch.Closes[len(batch.Closes)-1].Market.Session.Day
	}
	if end != latest {
		return f, empty, errors.New("缺少最新共同收盘，暂停审批")
	}
	if len(a.Positions) != 7 {
		if feed, ok := s.feed.(RecallFeed); ok {
			return f, empty, assessThird(feed.RecallDemand(), a, latest)
		}
		return f, empty, invalid
	}
	for _, x := range batch.Closes {
		at, err := x.Market.Session.Decision()
		if err != nil || at > a.AsOf || x.Account.AsOf != at {
			return f, empty, invalid
		}
		pos, err := Reconcile(x.Account, s.scope, at)
		if err != nil {
			return f, empty, err
		}
		book, e = s.native.Close(ctx, x.Market, pos, &book)
		if e != nil {
			return f, empty, e
		}
		row, e = s.receipt(book, row.Digest)
		if e != nil {
			return f, empty, e
		}
		add = append(add, row)
	}
	f = pb.Frame{Version: pb.Version, Strategy: s.scope.Strategy, Registration: s.scope.Registration, Receipt: row.Digest, Day: row.Day, AsOf: a.AsOf, Equity: a.Equity, Available: a.Available, Review: &pb.ReviewInputs{Limits: map[string]pb.Limits{}}}
	if len(a.Positions) != len(book.Weights) {
		return f, empty, invalid
	}
	for _, p := range a.Positions {
		w, ok := book.Weights[p.Symbol]
		if !ok {
			return f, empty, invalid
		}
		f.Legs = append(f.Legs, pb.Leg{Symbol: p.Symbol, Weight: w, Mark: p.Mark, Step: p.Step, Held: p.Held, Pending: a.Pending[p.Symbol]})
		f.Review.Limits[p.Symbol] = p.Limits
	}
	if len(add) > 0 {
		if e = s.write(tx, func(t *gorm.DB) error { return t.Create(&add).Error }); e != nil {
			return pb.Frame{}, empty, e
		}
	}
	return f, a, nil
}
func (s *Service) ReviewFrame(ctx context.Context, tx *gorm.DB, user uint, uid int64, sel pb.Selection) (pb.Frame, error) {
	if user != s.scope.User || uid != s.scope.UID {
		return pb.Frame{}, invalid
	}
	f, _, e := s.read(ctx, tx)
	if e == nil {
		e = s.attachPath(ctx, &f, sel)
	}
	return f, e
}
func (s *Service) Tick(ctx context.Context) (*pb.Review, error) {
	now := s.now()
	if !Due(now) {
		return nil, nil
	}
	f, a, e := s.read(ctx, s.db.WithContext(ctx))
	if e != nil {
		return nil, e
	}
	tx := s.db.WithContext(ctx)
	policy := pb.DefaultPolicy()
	var rev store.PortfolioFundingRevision
	e = tx.Where("user_id = ? AND account_uid = ?", s.scope.User, s.scope.UID).Order("revision DESC").Take(&rev).Error
	if e == nil {
		if rev.Strategy != s.scope.Strategy || rev.Registration != s.scope.Registration || json.Unmarshal(rev.Policy, &policy) != nil {
			return nil, invalid
		}
	} else if !errors.Is(e, gorm.ErrRecordNotFound) {
		return nil, e
	}
	if e = s.attachPath(ctx, &f, policy.Selection); e != nil {
		return nil, e
	}
	review, e := pb.BuildReview(f, policy, "100", rev.Revision, fmt.Sprintf("%d:%d", s.scope.User, s.scope.UID))
	if e != nil {
		return nil, e
	}
	raw, e := json.Marshal(review)
	if e != nil {
		return nil, e
	}
	activity, e := json.Marshal(a)
	if e != nil {
		return nil, e
	}
	key := Daily{Partition: s.id, Date: now.In(Beijing).Format(time.DateOnly)}
	entry := key
	if e = s.write(tx, func(t *gorm.DB) error {
		return t.Where(&key).Attrs(Daily{Receipt: f.Receipt, Report: raw, Activity: activity}).FirstOrCreate(&entry).Error
	}); e != nil {
		return nil, e
	}
	if entry.Receipt != f.Receipt || json.Unmarshal(entry.Report, &review) != nil {
		return nil, invalid
	}
	return &review, nil
}

// Run is opt-in, with no automatic startup or production scheduling.
func (s *Service) Run(ctx context.Context, report func(*pb.Review, error)) {
	defer s.Release()
	last := ""
	for {
		if ctx.Err() != nil {
			return
		}
		if e := s.Fence(s.db.WithContext(ctx)); e != nil {
			report(nil, e)
			return
		}
		now := s.now()
		day := now.In(Beijing).Format(time.DateOnly)
		if e := s.ProcessPaper(ctx); e != nil {
			report(nil, e)
		}
		if Due(now) && last != day {
			r, e := s.Tick(ctx)
			report(r, e)
			if e == nil {
				last = day
			}
		}
		select {
		case <-ctx.Done():
			return
		case <-time.After(15 * time.Second):
		}
	}
}
