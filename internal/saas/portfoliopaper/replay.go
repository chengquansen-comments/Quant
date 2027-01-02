package portfoliopaper

import (
	"context"
	pb "quantsaas/internal/quant/positionbasis"
)

type Interval struct {
	Market   Market
	Marks    map[string]string
	Fills    []Fill
	Funding  string
	AsOf     int64
	Complete bool
}
type HistoryFeed interface {
	History(context.Context, Scope, pb.Selection, string) ([]Interval, error)
}

func (s *Service) attachPath(ctx context.Context, f *pb.Frame, sel pb.Selection) error {
	if sel.Mode == "" || sel.Mode == pb.Unified {
		return nil
	}
	feed, ok := s.feed.(HistoryFeed)
	if !ok || sel.Validate() != nil || sel.Mode != pb.Dated {
		return invalid
	}
	data, e := feed.History(ctx, s.scope, sel, f.Day)
	if e != nil || len(data) == 0 || data[len(data)-1].Market.Session.Day != f.Day {
		return invalid
	}
	for i, v := range data {
		d := v.Market.Session
		at, err := d.Decision()
		if err != nil || !v.Complete || at != v.AsOf || at > f.AsOf || d.Day < sel.Date || i == 0 && d.Previous >= sel.Date || i > 0 && d.Previous != data[i-1].Market.Session.Day {
			return invalid
		}
	}
	var path pb.FlatPath
	e = s.native.run(ctx, map[string]any{"Intervals": data, "Selection": sel, "End": f.Day}, 5*len(data), &path)
	if e != nil {
		return e
	}
	if _, e = pb.ReplayCapital(*f, sel, path); e != nil {
		return e
	}
	f.Review.Paths = []pb.FlatPath{path}
	return nil
}
