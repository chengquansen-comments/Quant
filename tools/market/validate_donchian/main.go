package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"strings"
	"text/tabwriter"
	"time"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/donchian"

	"gorm.io/driver/postgres"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
	_ "modernc.org/sqlite"
)

const defaultWarmupDays = 1200

type windowResult struct {
	Window       string  `json:"window"`
	Weight       float64 `json:"weight"`
	Start        string  `json:"start"`
	End          string  `json:"end"`
	ROI          float64 `json:"roi"`
	DCAROI       float64 `json:"dca_roi"`
	AlphaROI     float64 `json:"alpha_roi"`
	MaxDrawdown  float64 `json:"max_drawdown"`
	DCADrawdown  float64 `json:"dca_drawdown"`
	FinalEquity  float64 `json:"final_equity"`
	DCAEquity    float64 `json:"dca_equity"`
	Score        float64 `json:"score"`
	DecisionBars int     `json:"decision_bars"`
}

func main() {
	var (
		configPath = flag.String("config", "config.yaml", "path to SaaS config")
		symbol     = flag.String("symbol", "BTCUSDT", "spot trading pair")
		interval   = flag.String("interval", "1d", "local kline interval label")
		warmupDays = flag.Int("warmup-days", defaultWarmupDays, "warmup days before short validation windows")
		jsonOutput = flag.Bool("json", false, "print JSON instead of a table")

		entryN          = flag.Int("entry-n", -1, "override Donchian entry window")
		exitN           = flag.Int("exit-n", -1, "override Donchian exit window")
		confirmBars     = flag.Int("confirm-bars", -1, "override entry confirmation bars")
		volN            = flag.Int("vol-n", -1, "override volatility window")
		cooldownBars    = flag.Int("cooldown-bars", -1, "override cooldown bars")
		sigmaTarget     = flag.Float64("sigma-target", -1, "override volatility target")
		strengthScale   = flag.Float64("strength-scale", -1, "override breakout strength scale")
		baseWeight      = flag.Float64("base-weight", -1, "override active base weight")
		cashWeight      = flag.Float64("cash-weight", -1, "override inactive cash weight")
		maxWeightCap    = flag.Float64("max-weight-cap", -1, "override max target weight")
		rebalanceBand   = flag.Float64("rebalance-band", -1, "override rebalance band")
		maxWeightStep   = flag.Float64("max-weight-step", -1, "override max per-bar weight step")
		breakoutBufferZ = flag.Float64("breakout-buffer-z", -1, "override breakout buffer z")
	)
	flag.Parse()

	overrides := configOverrides{
		EntryN:          *entryN,
		ExitN:           *exitN,
		ConfirmBars:     *confirmBars,
		VolN:            *volN,
		CooldownBars:    *cooldownBars,
		SigmaTarget:     *sigmaTarget,
		StrengthScale:   *strengthScale,
		BaseWeight:      *baseWeight,
		CashWeight:      *cashWeight,
		MaxWeightCap:    *maxWeightCap,
		RebalanceBand:   *rebalanceBand,
		MaxWeightStep:   *maxWeightStep,
		BreakoutBufferZ: *breakoutBufferZ,
	}

	if err := run(context.Background(), *configPath, *symbol, *interval, *warmupDays, *jsonOutput, overrides); err != nil {
		fmt.Fprintf(os.Stderr, "validate donchian: %v\n", err)
		os.Exit(1)
	}
}

type configOverrides struct {
	EntryN          int
	ExitN           int
	ConfirmBars     int
	VolN            int
	CooldownBars    int
	SigmaTarget     float64
	StrengthScale   float64
	BaseWeight      float64
	CashWeight      float64
	MaxWeightCap    float64
	RebalanceBand   float64
	MaxWeightStep   float64
	BreakoutBufferZ float64
}

func run(ctx context.Context, configPath, symbol, interval string, warmupDays int, jsonOutput bool, overrides configOverrides) error {
	if os.Getenv("JWT_SECRET") == "" {
		if err := os.Setenv("JWT_SECRET", "local-donchian-validation-not-used"); err != nil {
			return err
		}
	}

	cfg, err := saasconfig.Load(configPath)
	if err != nil {
		return err
	}

	db, closeDB, err := openReadOnlyDB(cfg.Database)
	if err != nil {
		return err
	}
	defer func() { _ = closeDB() }()

	bars, err := loadBars(ctx, db, symbol, interval)
	if err != nil {
		return err
	}
	if len(bars) == 0 {
		return fmt.Errorf("no bars available for %s %s", symbol, interval)
	}

	windows, err := quant.BuildCrucibleWindows(bars, warmupDays)
	if err != nil {
		return err
	}

	params := donchian.DefaultParams()
	params.Config = applyOverrides(params.Config, overrides)
	results := make([]windowResult, 0, len(windows))
	scoreTotal := 0.0
	for _, window := range windows {
		metrics, err := backtest.RunDonchianBacktest(ctx, window.Bars, window.EvalStartMS, params, 0.000001, 0.000001)
		if err != nil {
			return err
		}
		evalBars := sliceEvalBars(window)
		if len(evalBars) == 0 {
			return fmt.Errorf("window %s has no evaluation bars", window.Label)
		}
		score := metrics.AlphaROI - 1.5*maxFloat(0, metrics.MaxDrawdown-metrics.DCABaseline.MaxDrawdown)
		scoreTotal += window.Weight * score
		results = append(results, windowResult{
			Window:       window.Label,
			Weight:       window.Weight,
			Start:        time.UnixMilli(evalBars[0].OpenTime).UTC().Format("2006-01-02"),
			End:          time.UnixMilli(evalBars[len(evalBars)-1].OpenTime).UTC().Format("2006-01-02"),
			ROI:          metrics.ROI,
			DCAROI:       metrics.DCABaseline.ROI,
			AlphaROI:     metrics.AlphaROI,
			MaxDrawdown:  metrics.MaxDrawdown,
			DCADrawdown:  metrics.DCABaseline.MaxDrawdown,
			FinalEquity:  metrics.FinalEquity,
			DCAEquity:    metrics.DCABaseline.FinalEquity,
			Score:        score,
			DecisionBars: metrics.DecisionCount,
		})
	}

	if jsonOutput {
		payload, err := json.MarshalIndent(struct {
			StrategyID string         `json:"strategy_id"`
			Symbol     string         `json:"symbol"`
			Interval   string         `json:"interval"`
			ScoreTotal float64        `json:"score_total"`
			Windows    []windowResult `json:"windows"`
		}{
			StrategyID: donchian.StrategyID,
			Symbol:     symbol,
			Interval:   interval,
			ScoreTotal: scoreTotal,
			Windows:    results,
		}, "", "  ")
		if err != nil {
			return err
		}
		fmt.Println(string(payload))
		return nil
	}

	printTable(symbol, interval, scoreTotal, results)
	return nil
}

func applyOverrides(config donchian.Config, overrides configOverrides) donchian.Config {
	if overrides.EntryN >= 0 {
		config.EntryN = overrides.EntryN
	}
	if overrides.ExitN >= 0 {
		config.ExitN = overrides.ExitN
	}
	if overrides.ConfirmBars >= 0 {
		config.ConfirmBars = overrides.ConfirmBars
	}
	if overrides.VolN >= 0 {
		config.VolN = overrides.VolN
	}
	if overrides.CooldownBars >= 0 {
		config.CooldownBars = overrides.CooldownBars
	}
	if overrides.SigmaTarget >= 0 {
		config.SigmaTarget = overrides.SigmaTarget
	}
	if overrides.StrengthScale >= 0 {
		config.StrengthScale = overrides.StrengthScale
	}
	if overrides.BaseWeight >= 0 {
		config.BaseWeight = overrides.BaseWeight
	}
	if overrides.CashWeight >= 0 {
		config.CashWeight = overrides.CashWeight
	}
	if overrides.MaxWeightCap >= 0 {
		config.MaxWeightCap = overrides.MaxWeightCap
	}
	if overrides.RebalanceBand >= 0 {
		config.RebalanceBand = overrides.RebalanceBand
	}
	if overrides.MaxWeightStep >= 0 {
		config.MaxWeightStep = overrides.MaxWeightStep
	}
	if overrides.BreakoutBufferZ >= 0 {
		config.BreakoutBufferZ = overrides.BreakoutBufferZ
	}
	return donchian.ClampConfig(config)
}

func openReadOnlyDB(cfg saasconfig.DatabaseConfig) (*gorm.DB, func() error, error) {
	dsn := cfg.EffectiveDSN()
	var dialector gorm.Dialector
	if path, ok := sqlitePathFromDSN(dsn); ok {
		dialector = sqlite.Dialector{DriverName: "sqlite", DSN: path}
	} else {
		dialector = postgres.Open(dsn)
	}

	db, err := gorm.Open(dialector, &gorm.Config{})
	if err != nil {
		return nil, nil, err
	}
	sqlDB, err := db.DB()
	if err != nil {
		return nil, nil, err
	}
	if _, ok := sqlitePathFromDSN(dsn); ok {
		sqlDB.SetMaxOpenConns(1)
		sqlDB.SetMaxIdleConns(1)
		_, _ = sqlDB.Exec("PRAGMA busy_timeout = 30000")
	}
	return db, sqlDB.Close, nil
}

func sqlitePathFromDSN(dsn string) (string, bool) {
	trimmed := strings.TrimSpace(dsn)
	if strings.HasPrefix(trimmed, "sqlite://") {
		return strings.TrimPrefix(trimmed, "sqlite://"), true
	}
	if strings.HasPrefix(trimmed, "sqlite:") {
		return strings.TrimPrefix(trimmed, "sqlite:"), true
	}
	return "", false
}

func loadBars(ctx context.Context, db *gorm.DB, symbol, interval string) ([]quant.Bar, error) {
	var rows []store.KLine
	if err := db.WithContext(ctx).
		Where("symbol = ? AND interval = ?", symbol, interval).
		Order("open_time ASC").
		Find(&rows).Error; err != nil {
		return nil, err
	}

	bars := make([]quant.Bar, 0, len(rows))
	for _, row := range rows {
		bars = append(bars, quant.Bar{
			OpenTime: row.OpenTime,
			Open:     row.Open,
			High:     row.High,
			Low:      row.Low,
			Close:    row.Close,
			Volume:   row.Volume,
		})
	}
	return bars, nil
}

func sliceEvalBars(window quant.CrucibleWindow) []quant.Bar {
	for i, bar := range window.Bars {
		if bar.OpenTime >= window.EvalStartMS {
			out := make([]quant.Bar, len(window.Bars[i:]))
			copy(out, window.Bars[i:])
			return out
		}
	}
	return nil
}

func printTable(symbol, interval string, scoreTotal float64, results []windowResult) {
	fmt.Printf("strategy=%s symbol=%s interval=%s score_total=%.4f\n", donchian.StrategyID, symbol, interval, scoreTotal)
	writer := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', 0)
	fmt.Fprintln(writer, "window\tstart\tend\troi\tdca_roi\talpha\tmax_dd\tdca_dd\tfinal_eq\tdca_eq\tscore\tbars")
	for _, result := range results {
		fmt.Fprintf(
			writer,
			"%s\t%s\t%s\t%.2f%%\t%.2f%%\t%.2f%%\t%.2f%%\t%.2f%%\t%.2f\t%.2f\t%.4f\t%d\n",
			result.Window,
			result.Start,
			result.End,
			result.ROI*100,
			result.DCAROI*100,
			result.AlphaROI*100,
			result.MaxDrawdown*100,
			result.DCADrawdown*100,
			result.FinalEquity,
			result.DCAEquity,
			result.Score,
			result.DecisionBars,
		)
	}
	_ = writer.Flush()
}

func maxFloat(a, b float64) float64 {
	if a > b {
		return a
	}
	return b
}
