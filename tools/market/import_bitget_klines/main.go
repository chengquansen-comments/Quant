package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"sort"
	"strconv"
	"time"

	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"

	"gorm.io/gorm/clause"
)

const (
	bitgetHistoryCandlesURL = "https://api.bitget.com/api/v2/spot/market/history-candles"
	defaultImportYears      = 12
)

type bitgetCandlesEnvelope struct {
	Code string     `json:"code"`
	Msg  string     `json:"msg"`
	Data [][]string `json:"data"`
}

func main() {
	var (
		configPath  = flag.String("config", "config.yaml", "path to SaaS config")
		symbol      = flag.String("symbol", "BTCUSDT", "spot trading pair")
		granularity = flag.String("granularity", "1day", "Bitget candle granularity")
		interval    = flag.String("interval", "1d", "local kline interval label")
		years       = flag.Int("years", defaultImportYears, "number of years to import")
		limit       = flag.Int("limit", 200, "Bitget page size, max 200")
		storeVolume = flag.Bool("store-volume", false, "store candle volume instead of forcing OHLC-only rows")
	)
	flag.Parse()

	if err := run(context.Background(), *configPath, *symbol, *granularity, *interval, *years, *limit, *storeVolume); err != nil {
		fmt.Fprintf(os.Stderr, "import bitget klines: %v\n", err)
		os.Exit(1)
	}
}

func run(ctx context.Context, configPath, symbol, granularity, interval string, years, limit int, storeVolume bool) error {
	if years <= 0 {
		return fmt.Errorf("years must be greater than 0")
	}
	if limit <= 0 || limit > 200 {
		return fmt.Errorf("limit must be in [1,200]")
	}

	if os.Getenv("JWT_SECRET") == "" {
		if err := os.Setenv("JWT_SECRET", "local-kline-import-not-used"); err != nil {
			return err
		}
	}

	cfg, err := saasconfig.Load(configPath)
	if err != nil {
		return err
	}

	db, err := store.NewDB(cfg.Database)
	if err != nil {
		return err
	}
	defer func() { _ = db.Close() }()

	duration, err := candleDuration(granularity)
	if err != nil {
		return err
	}

	endTime := time.Now().UTC().UnixMilli()
	startTime := time.Now().UTC().AddDate(-years, 0, 0).UnixMilli()
	allRows := make(map[int64]store.KLine)

	for {
		select {
		case <-ctx.Done():
			return ctx.Err()
		default:
		}

		candles, err := fetchBitgetCandles(ctx, symbol, granularity, endTime, limit)
		if err != nil {
			return err
		}
		if len(candles) == 0 {
			break
		}

		earliest := int64(0)
		for _, candle := range candles {
			row, err := parseCandle(symbol, interval, duration, candle, storeVolume)
			if err != nil {
				return err
			}
			if row.OpenTime < startTime {
				continue
			}
			allRows[row.OpenTime] = row
			if earliest == 0 || row.OpenTime < earliest {
				earliest = row.OpenTime
			}
		}

		if earliest == 0 || earliest <= startTime {
			break
		}

		nextEndTime := earliest - 1
		if nextEndTime >= endTime {
			break
		}
		endTime = nextEndTime
		time.Sleep(80 * time.Millisecond)
	}

	rows := make([]store.KLine, 0, len(allRows))
	for _, row := range allRows {
		rows = append(rows, row)
	}
	sort.Slice(rows, func(i, j int) bool {
		return rows[i].OpenTime < rows[j].OpenTime
	})

	if len(rows) == 0 {
		fmt.Println("imported=0")
		return nil
	}

	if err := db.Clauses(clause.OnConflict{
		Columns: []clause.Column{
			{Name: "symbol"},
			{Name: "interval"},
			{Name: "open_time"},
		},
		DoUpdates: clause.AssignmentColumns([]string{
			"open",
			"high",
			"low",
			"close",
			"volume",
			"close_time",
			"updated_at",
		}),
	}).CreateInBatches(rows, 200).Error; err != nil {
		return err
	}

	fmt.Printf("imported=%d symbol=%s interval=%s from=%s to=%s\n",
		len(rows),
		symbol,
		interval,
		time.UnixMilli(rows[0].OpenTime).UTC().Format("2006-01-02"),
		time.UnixMilli(rows[len(rows)-1].OpenTime).UTC().Format("2006-01-02"),
	)
	return nil
}

func fetchBitgetCandles(ctx context.Context, symbol, granularity string, endTime int64, limit int) ([][]string, error) {
	values := url.Values{}
	values.Set("symbol", symbol)
	values.Set("granularity", granularity)
	values.Set("endTime", strconv.FormatInt(endTime, 10))
	values.Set("limit", strconv.Itoa(limit))

	req, err := http.NewRequestWithContext(ctx, http.MethodGet, bitgetHistoryCandlesURL+"?"+values.Encode(), nil)
	if err != nil {
		return nil, err
	}

	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return nil, fmt.Errorf("bitget http %d", resp.StatusCode)
	}

	var envelope bitgetCandlesEnvelope
	if err := json.NewDecoder(resp.Body).Decode(&envelope); err != nil {
		return nil, err
	}
	if envelope.Code != "00000" {
		return nil, fmt.Errorf("bitget api error %s: %s", envelope.Code, envelope.Msg)
	}
	return envelope.Data, nil
}

func parseCandle(symbol, interval string, duration time.Duration, candle []string, storeVolume bool) (store.KLine, error) {
	if len(candle) < 5 {
		return store.KLine{}, fmt.Errorf("unexpected candle shape: %v", candle)
	}

	openTime, err := strconv.ParseInt(candle[0], 10, 64)
	if err != nil {
		return store.KLine{}, fmt.Errorf("parse open time: %w", err)
	}
	open, err := parseFloat(candle[1], "open")
	if err != nil {
		return store.KLine{}, err
	}
	high, err := parseFloat(candle[2], "high")
	if err != nil {
		return store.KLine{}, err
	}
	low, err := parseFloat(candle[3], "low")
	if err != nil {
		return store.KLine{}, err
	}
	closePrice, err := parseFloat(candle[4], "close")
	if err != nil {
		return store.KLine{}, err
	}
	var volume float64
	if storeVolume {
		if len(candle) < 6 {
			return store.KLine{}, fmt.Errorf("volume is unavailable in candle shape: %v", candle)
		}
		volume, err = parseFloat(candle[5], "volume")
		if err != nil {
			return store.KLine{}, err
		}
	}

	return store.KLine{
		Symbol:    symbol,
		Interval:  interval,
		OpenTime:  openTime,
		Open:      open,
		High:      high,
		Low:       low,
		Close:     closePrice,
		Volume:    volume,
		CloseTime: openTime + duration.Milliseconds() - 1,
	}, nil
}

func parseFloat(raw, name string) (float64, error) {
	value, err := strconv.ParseFloat(raw, 64)
	if err != nil {
		return 0, fmt.Errorf("parse %s: %w", name, err)
	}
	return value, nil
}

func candleDuration(granularity string) (time.Duration, error) {
	switch granularity {
	case "1h":
		return time.Hour, nil
	case "4h":
		return 4 * time.Hour, nil
	case "1day", "1Dutc":
		return 24 * time.Hour, nil
	default:
		return 0, fmt.Errorf("unsupported granularity %q", granularity)
	}
}
