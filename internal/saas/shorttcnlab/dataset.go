package shorttcnlab

import (
	"errors"
	"sort"
	"strings"
)

var ErrInsufficientBars = errors.New("insufficient shorttcn bars")

func BuildDataset(symbol, timeframe string, bars []PriceBar, cfg Config) (Dataset, error) {
	cfg = cfg.Normalize()
	symbol = strings.ToUpper(strings.TrimSpace(symbol))
	timeframe = strings.TrimSpace(timeframe)
	if symbol == "" {
		symbol = cfg.Symbol
	}
	if timeframe == "" {
		timeframe = cfg.Timeframe
	}
	bars = normalizeBars(symbol, timeframe, bars)
	minRows := cfg.InputLength + cfg.MaxHoldBars + 2
	if len(bars) < minRows {
		return Dataset{}, ErrInsufficientBars
	}

	points, schema, err := BuildFeaturePoints(symbol, timeframe, bars)
	if err != nil {
		return Dataset{}, err
	}
	rows := make([]DatasetRow, 0, len(points))
	lastTrainingIndex := len(points) - cfg.MaxHoldBars - 1
	for i := cfg.InputLength - 1; i <= lastTrainingIndex; i++ {
		label, ok := BuildTripleBarrierLabel(bars, i, cfg)
		if !ok {
			continue
		}
		rows = append(rows, DatasetRow{
			Symbol:           symbol,
			Timeframe:        timeframe,
			Index:            points[i].Index,
			WindowStartIndex: i - cfg.InputLength + 1,
			WindowEndIndex:   i,
			OpenTime:         points[i].OpenTime,
			Features:         append([]float64(nil), points[i].Values...),
			Label:            label,
			HasLabel:         true,
		})
	}
	if len(rows) < 2 {
		return Dataset{}, ErrInsufficientBars
	}
	dataset := Dataset{
		StrategyID:     StrategyID,
		Symbol:         symbol,
		Timeframe:      timeframe,
		Config:         cfg,
		FeatureSchema:  schema,
		FeatureColumns: append([]string(nil), schema.FeatureNames...),
		LabelColumns: []string{
			"label_long_win", "label_long_loss", "label_neutral", "label_short_risk",
			"fwd_return_1", "fwd_return_3", "fwd_return_5", "fwd_return_10",
			"fwd_max_drawdown", "fwd_max_runup", "expected_edge_after_cost",
		},
		Rows:         rows,
		TrainStartMS: rows[0].OpenTime,
		TrainEndMS:   rows[len(rows)-1].OpenTime,
	}
	return dataset, nil
}

func BuildInferenceDataset(symbol, timeframe string, bars []PriceBar, cfg Config) (Dataset, []FeaturePoint, error) {
	cfg = cfg.Normalize()
	bars = normalizeBars(symbol, timeframe, bars)
	if len(bars) < cfg.InputLength+2 {
		return Dataset{}, nil, ErrInsufficientBars
	}
	points, schema, err := BuildFeaturePoints(symbol, timeframe, bars)
	if err != nil {
		return Dataset{}, nil, err
	}
	rows := make([]DatasetRow, 0, len(points))
	for i := cfg.InputLength - 1; i < len(points)-1; i++ {
		rows = append(rows, DatasetRow{
			Symbol:           symbol,
			Timeframe:        timeframe,
			Index:            points[i].Index,
			WindowStartIndex: i - cfg.InputLength + 1,
			WindowEndIndex:   i,
			OpenTime:         points[i].OpenTime,
			Features:         append([]float64(nil), points[i].Values...),
			HasLabel:         false,
		})
	}
	return Dataset{
		StrategyID:     StrategyID,
		Symbol:         symbol,
		Timeframe:      timeframe,
		Config:         cfg,
		FeatureSchema:  schema,
		FeatureColumns: append([]string(nil), schema.FeatureNames...),
		Rows:           rows,
	}, points, nil
}

func SplitTrainValidation(rows []DatasetRow, ratio float64) ([]DatasetRow, []DatasetRow) {
	if len(rows) == 0 {
		return nil, nil
	}
	if ratio <= 0 || ratio >= 1 {
		ratio = 0.8
	}
	trainN := int(float64(len(rows)) * ratio)
	if trainN < 1 {
		trainN = 1
	}
	if trainN >= len(rows) {
		trainN = len(rows) - 1
	}
	return rows[:trainN], rows[trainN:]
}

func normalizeBars(symbol, timeframe string, bars []PriceBar) []PriceBar {
	out := make([]PriceBar, 0, len(bars))
	for _, bar := range bars {
		bar.Symbol = symbol
		bar.Timeframe = timeframe
		if bar.Open <= 0 || bar.High <= 0 || bar.Low <= 0 || bar.Close <= 0 {
			continue
		}
		out = append(out, bar)
	}
	sort.SliceStable(out, func(i, j int) bool {
		return out[i].OpenTime < out[j].OpenTime
	})
	return out
}
