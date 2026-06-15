package cyclepivot

import (
	"encoding/json"
	"reflect"
	"sort"
	"time"

	"quantsaas/internal/quant"
)

const strategyConfigKey = "cyclepivot_btc_spot_config"

const (
	ModeLegacy        = "legacy"
	ModeAdaptive      = "adaptive"
	ModeLegacyOverlay = "legacy_overlay"
)

const (
	LegacyOverlayConfirmedRisk            = "confirmed_risk_overlay"
	LegacyOverlaySoftTop                  = "soft_top_overlay"
	LegacyOverlayBottomThrottle           = "bottom_throttle_overlay"
	LegacyOverlayLowTurnover              = "low_turnover_overlay"
	LegacyOverlayLowTurnoverSellBypass    = "low_turnover_sell_bypass"
	LegacyOverlayLowTurnoverRiskBypass    = "low_turnover_risk_bypass"
	LegacyOverlayLowTurnoverDrawdownGuard = "low_turnover_drawdown_guard"
	LegacyOverlayLowTurnoverHybrid        = "low_turnover_hybrid"
)

const (
	ATHModeClose = "close"
	ATHModeHigh  = "high"

	DrawdownModeCloseToClose = "close_to_close"
	DrawdownModeHighToClose  = "high_to_close"
	DrawdownModeHighToLow    = "high_to_low"
)

type Params struct {
	Config     Config           `json:"config"`
	SpawnPoint quant.SpawnPoint `json:"spawn_point"`
}

type Config struct {
	Mode                 string  `json:"mode,omitempty"`
	LegacyOverlayMode    string  `json:"legacy_overlay_mode,omitempty"`
	CycleAnchorBottomMS  int64   `json:"cycle_anchor_bottom_ms"`
	CycleLengthDays      int     `json:"cycle_length_days"`
	TopCenterDay         int     `json:"top_center_day"`
	BottomCenterDay      int     `json:"bottom_center_day"`
	TopBandDays          int     `json:"top_band_days"`
	BottomBandDays       int     `json:"bottom_band_days"`
	BottomLookbackN      int     `json:"bottom_lookback_n"`
	BottomReversalN      int     `json:"bottom_reversal_n"`
	TopExitN             int     `json:"top_exit_n"`
	FloatBreakoutN       int     `json:"float_breakout_n"`
	VolN                 int     `json:"vol_n"`
	FastEMAN             int     `json:"fast_ema_n"`
	SlowEMAN             int     `json:"slow_ema_n"`
	ConfirmBars          int     `json:"confirm_bars"`
	BottomCooldownBars   int     `json:"bottom_cooldown_bars"`
	TopCooldownBars      int     `json:"top_cooldown_bars"`
	SigmaFloor           float64 `json:"sigma_floor"`
	BottomScoreThreshold float64 `json:"bottom_score_threshold"`
	TopScoreThreshold    float64 `json:"top_score_threshold"`
	BottomDiscountZ      float64 `json:"bottom_discount_z"`
	BottomReversalZ      float64 `json:"bottom_reversal_z"`
	BottomFailPct        float64 `json:"bottom_fail_pct"`
	TopDrawdownPct       float64 `json:"top_drawdown_pct"`
	TopReentryPct        float64 `json:"top_reentry_pct"`
	FloatBreakoutZ       float64 `json:"float_breakout_z"`
	FloatWeaknessZ       float64 `json:"float_weakness_z"`
	HoldWeight           float64 `json:"hold_weight"`
	BottomProbeWeight    float64 `json:"bottom_probe_weight"`
	BottomConfirmWeight  float64 `json:"bottom_confirm_weight"`
	BottomRetryWeight    float64 `json:"bottom_retry_weight"`
	TopEscapeWeight      float64 `json:"top_escape_weight"`
	TopReentryWeight     float64 `json:"top_reentry_weight"`
	FloatOverlayWeight   float64 `json:"float_overlay_weight"`
	MaxWeightCap         float64 `json:"max_weight_cap"`
	RebalanceBand        float64 `json:"rebalance_band"`
	MaxWeightStep        float64 `json:"max_weight_step"`

	HalvingDatesMS                  []int64 `json:"halving_dates_ms,omitempty"`
	AverageHalvingCycleDays         int     `json:"average_halving_cycle_days,omitempty"`
	TopPreheatStartDaysAfterHalving int     `json:"top_preheat_start_days_after_halving,omitempty"`
	TopPreheatEndDaysAfterHalving   int     `json:"top_preheat_end_days_after_halving,omitempty"`
	TopCoreStartDaysAfterHalving    int     `json:"top_core_start_days_after_halving,omitempty"`
	TopCoreEndDaysAfterHalving      int     `json:"top_core_end_days_after_halving,omitempty"`
	TopLateStartDaysAfterHalving    int     `json:"top_late_start_days_after_halving,omitempty"`
	TopLateEndDaysAfterHalving      int     `json:"top_late_end_days_after_halving,omitempty"`
	TopInvalidAfterHalvingDays      int     `json:"top_invalid_after_halving_days,omitempty"`
	BottomPreheatStartDaysSinceATH  int     `json:"bottom_preheat_start_days_since_ath,omitempty"`
	BottomPreheatEndDaysSinceATH    int     `json:"bottom_preheat_end_days_since_ath,omitempty"`
	BottomCoreStartDaysSinceATH     int     `json:"bottom_core_start_days_since_ath,omitempty"`
	BottomCoreEndDaysSinceATH       int     `json:"bottom_core_end_days_since_ath,omitempty"`
	BottomLateStartDaysSinceATH     int     `json:"bottom_late_start_days_since_ath,omitempty"`
	BottomLateEndDaysSinceATH       int     `json:"bottom_late_end_days_since_ath,omitempty"`
	BottomInvalidAfterATHDays       int     `json:"bottom_invalid_after_ath_days,omitempty"`
	PreHalvingBottomWideStartDays   int     `json:"pre_halving_bottom_wide_start_days,omitempty"`
	PreHalvingBottomWideEndDays     int     `json:"pre_halving_bottom_wide_end_days,omitempty"`
	PreHalvingBottomCoreStartDays   int     `json:"pre_halving_bottom_core_start_days,omitempty"`
	PreHalvingBottomCoreEndDays     int     `json:"pre_halving_bottom_core_end_days,omitempty"`
	SMA200D                         int     `json:"sma_200d,omitempty"`
	SMA20W                          int     `json:"sma_20w,omitempty"`
	SMA50W                          int     `json:"sma_50w,omitempty"`
	RollingLowLookbackN             int     `json:"rolling_low_lookback_n,omitempty"`
	PivotConfirmBars                int     `json:"pivot_confirm_bars,omitempty"`
	TopQuickDropDays                int     `json:"top_quick_drop_days,omitempty"`
	CandidateTopScoreThreshold      float64 `json:"candidate_top_score_threshold,omitempty"`
	ConfirmedTopScoreThreshold      float64 `json:"confirmed_top_score_threshold,omitempty"`
	ConfirmedTopMinSignals          int     `json:"confirmed_top_min_signals,omitempty"`
	BottomWatchScoreThreshold       float64 `json:"bottom_watch_score_threshold,omitempty"`
	BottomReclaimScoreThreshold     float64 `json:"bottom_reclaim_score_threshold,omitempty"`
	ConfirmedBottomScoreThreshold   float64 `json:"confirmed_bottom_score_threshold,omitempty"`
	CandidateTopDrawdownPct         float64 `json:"candidate_top_drawdown_pct,omitempty"`
	TopShakeoutDrawdownPct          float64 `json:"top_shakeout_drawdown_pct,omitempty"`
	ConfirmTopDrawdownPct           float64 `json:"confirm_top_drawdown_pct,omitempty"`
	FailedReboundRetracementPct     float64 `json:"failed_rebound_retracement_pct,omitempty"`
	SMA200ExtensionPct              float64 `json:"sma_200_extension_pct,omitempty"`
	ExtremeReturn90D                float64 `json:"extreme_return_90d,omitempty"`
	ExtremeReturn180D               float64 `json:"extreme_return_180d,omitempty"`
	RapidDropDrawdownPct            float64 `json:"rapid_drop_drawdown_pct,omitempty"`
	DeepDrawdown50Pct               float64 `json:"deep_drawdown_50_pct,omitempty"`
	DeepDrawdown60Pct               float64 `json:"deep_drawdown_60_pct,omitempty"`
	DeepDrawdown70Pct               float64 `json:"deep_drawdown_70_pct,omitempty"`
	RollingLowRebound20Pct          float64 `json:"rolling_low_rebound_20_pct,omitempty"`
	RollingLowRebound30Pct          float64 `json:"rolling_low_rebound_30_pct,omitempty"`
	CorePosition                    float64 `json:"core_position,omitempty"`
	RunnerPositionMinBeforeTop      float64 `json:"runner_position_min_before_confirmed_top,omitempty"`
	MidRiskPosition                 float64 `json:"mid_risk_position,omitempty"`
	ConfirmedTopPositionMin         float64 `json:"confirmed_top_position_min,omitempty"`
	ConfirmedTopPositionMax         float64 `json:"confirmed_top_position_max,omitempty"`
	BullAdvanceMaxPosition          float64 `json:"bull_advance_max_position,omitempty"`
	TopWatchMaxPosition             float64 `json:"top_watch_max_position,omitempty"`
	CandidateTopMaxPosition         float64 `json:"candidate_top_max_position,omitempty"`
	TopShakeoutMaxPosition          float64 `json:"top_shakeout_max_position,omitempty"`
	ConfirmedBearMaxPosition        float64 `json:"confirmed_bear_max_position,omitempty"`
	BearDeclineMaxPosition          float64 `json:"bear_decline_max_position,omitempty"`
	BottomWatchMaxPosition          float64 `json:"bottom_watch_max_position,omitempty"`
	BottomCoreNoTrendMaxPosition    float64 `json:"bottom_core_no_trend_max_position,omitempty"`
	BottomCapitulationMaxPosition   float64 `json:"bottom_capitulation_max_position,omitempty"`
	BottomReclaimMaxPosition        float64 `json:"bottom_reclaim_max_position,omitempty"`
	ConfirmedBottomMaxPosition      float64 `json:"confirmed_bottom_max_position,omitempty"`
	FailedBottomMaxPosition         float64 `json:"failed_bottom_max_position,omitempty"`
	MinCash                         float64 `json:"min_cash,omitempty"`
	TopWatchSellPct                 float64 `json:"top_watch_sell_pct,omitempty"`
	CandidateTopSellPct             float64 `json:"candidate_top_sell_pct,omitempty"`
	TopShakeoutSellPct              float64 `json:"top_shakeout_sell_pct,omitempty"`
	FailedReboundSellPct            float64 `json:"failed_rebound_sell_pct,omitempty"`
	TrendBreakSellPct               float64 `json:"trend_break_sell_pct,omitempty"`
	BottomWatchBuyPct               float64 `json:"bottom_watch_buy_pct,omitempty"`
	BottomCoreBuyPct                float64 `json:"bottom_core_buy_pct,omitempty"`
	CapitulationBuyPct              float64 `json:"capitulation_buy_pct,omitempty"`
	ReclaimBuyPct                   float64 `json:"reclaim_buy_pct,omitempty"`
	ConfirmedBottomBuyPct           float64 `json:"confirmed_bottom_buy_pct,omitempty"`
	ReclaimReentryPct               float64 `json:"reclaim_reentry_pct,omitempty"`
	ReclaimBuybackPct               float64 `json:"reclaim_buyback_pct,omitempty"`
	MinRebalanceDelta               float64 `json:"min_rebalance_delta,omitempty"`
	StateChangeCooldownBars         int     `json:"state_change_cooldown_bars,omitempty"`
	SameDirectionTradeCooldownBars  int     `json:"same_direction_trade_cooldown_bars,omitempty"`
	ReclaimRequiredHoldBars         int     `json:"reclaim_required_hold_bars,omitempty"`
	WeeklyCloseNewATHStrongReset    bool    `json:"weekly_close_new_ath_strong_reset,omitempty"`
	FailedReclaimLookbackWeeks      int     `json:"failed_reclaim_lookback_weeks,omitempty"`
	MaxTradesPerMonth               int     `json:"max_trades_per_month,omitempty"`
	MaxTurnoverPerMonth             float64 `json:"max_turnover_per_month,omitempty"`
	BottomReclaimRebalanceCooldown  int     `json:"bottom_reclaim_rebalance_cooldown,omitempty"`
	BottomWatchRebalanceCooldown    int     `json:"bottom_watch_rebalance_cooldown,omitempty"`
	ATHMode                         string  `json:"ath_mode,omitempty"`
	DrawdownMode                    string  `json:"drawdown_mode,omitempty"`
	DiagnosticsLookaheadBars        int     `json:"diagnostics_lookahead_bars,omitempty"`
	FalseTopRallyPct                float64 `json:"false_top_rally_pct,omitempty"`
	FalseBottomDrawdownPct          float64 `json:"false_bottom_drawdown_pct,omitempty"`
	ReclaimReentrySuccessPct        float64 `json:"reclaim_reentry_success_pct,omitempty"`
}

type paramPack struct {
	SpawnPoint     quant.SpawnPoint `json:"spawn_point"`
	StrategyConfig *Config          `json:"cyclepivot_btc_spot_config"`
	Config         *Config          `json:"config"`
}

type intBounds struct {
	Min int
	Max int
}

type floatBounds struct {
	Min float64
	Max float64
}

var DefaultSpawnPoint = quant.SpawnPoint{
	Policy: quant.CapitalPolicy{
		InitialCapitalUSDT: 1000,
		MonthlyInjectUSDT:  0,
		ForceDeployPct:     0,
		ColdSealedBTC:      0,
	},
	Risk: quant.RiskBounds{
		TakerFeeRate:       0.001,
		GlobalStopDrawdown: 0.88,
		MinOrderUSDT:       quant.DefaultMinOrderUSDT,
	},
}

var configIntBounds = struct {
	CycleLengthDays    intBounds
	TopCenterDay       intBounds
	BottomCenterDay    intBounds
	TopBandDays        intBounds
	BottomBandDays     intBounds
	BottomLookbackN    intBounds
	BottomReversalN    intBounds
	TopExitN           intBounds
	FloatBreakoutN     intBounds
	VolN               intBounds
	FastEMAN           intBounds
	SlowEMAN           intBounds
	ConfirmBars        intBounds
	BottomCooldownBars intBounds
	TopCooldownBars    intBounds
}{
	CycleLengthDays:    intBounds{Min: 1000, Max: 1800},
	TopCenterDay:       intBounds{Min: 700, Max: 1300},
	BottomCenterDay:    intBounds{Min: 0, Max: 1799},
	TopBandDays:        intBounds{Min: 90, Max: 360},
	BottomBandDays:     intBounds{Min: 90, Max: 360},
	BottomLookbackN:    intBounds{Min: 20, Max: 220},
	BottomReversalN:    intBounds{Min: 8, Max: 90},
	TopExitN:           intBounds{Min: 10, Max: 180},
	FloatBreakoutN:     intBounds{Min: 20, Max: 220},
	VolN:               intBounds{Min: 10, Max: 90},
	FastEMAN:           intBounds{Min: 20, Max: 120},
	SlowEMAN:           intBounds{Min: 80, Max: 320},
	ConfirmBars:        intBounds{Min: 1, Max: 5},
	BottomCooldownBars: intBounds{Min: 0, Max: 60},
	TopCooldownBars:    intBounds{Min: 0, Max: 60},
}

var configFloatBounds = struct {
	SigmaFloor           floatBounds
	BottomScoreThreshold floatBounds
	TopScoreThreshold    floatBounds
	BottomDiscountZ      floatBounds
	BottomReversalZ      floatBounds
	BottomFailPct        floatBounds
	TopDrawdownPct       floatBounds
	TopReentryPct        floatBounds
	FloatBreakoutZ       floatBounds
	FloatWeaknessZ       floatBounds
	HoldWeight           floatBounds
	BottomProbeWeight    floatBounds
	BottomConfirmWeight  floatBounds
	BottomRetryWeight    floatBounds
	TopEscapeWeight      floatBounds
	TopReentryWeight     floatBounds
	FloatOverlayWeight   floatBounds
	MaxWeightCap         floatBounds
	RebalanceBand        floatBounds
	MaxWeightStep        floatBounds
}{
	SigmaFloor:           floatBounds{Min: 0.001, Max: 0.150},
	BottomScoreThreshold: floatBounds{Min: 0.100, Max: 0.800},
	TopScoreThreshold:    floatBounds{Min: 0.100, Max: 0.800},
	BottomDiscountZ:      floatBounds{Min: 0.000, Max: 3.000},
	BottomReversalZ:      floatBounds{Min: 0.000, Max: 2.500},
	BottomFailPct:        floatBounds{Min: 0.050, Max: 0.500},
	TopDrawdownPct:       floatBounds{Min: 0.080, Max: 0.550},
	TopReentryPct:        floatBounds{Min: 0.030, Max: 0.350},
	FloatBreakoutZ:       floatBounds{Min: 0.000, Max: 2.000},
	FloatWeaknessZ:       floatBounds{Min: 0.000, Max: 2.000},
	HoldWeight:           floatBounds{Min: 0.200, Max: 1.000},
	BottomProbeWeight:    floatBounds{Min: 0.050, Max: 0.800},
	BottomConfirmWeight:  floatBounds{Min: 0.300, Max: 1.000},
	BottomRetryWeight:    floatBounds{Min: 0.000, Max: 0.500},
	TopEscapeWeight:      floatBounds{Min: 0.000, Max: 0.500},
	TopReentryWeight:     floatBounds{Min: 0.200, Max: 1.000},
	FloatOverlayWeight:   floatBounds{Min: 0.000, Max: 0.300},
	MaxWeightCap:         floatBounds{Min: 0.300, Max: 1.000},
	RebalanceBand:        floatBounds{Min: 0.005, Max: 0.200},
	MaxWeightStep:        floatBounds{Min: 0.050, Max: 1.000},
}

func DefaultConfig() Config {
	return Config{
		Mode:                 ModeLegacy,
		CycleAnchorBottomMS:  time.Date(2015, 1, 14, 0, 0, 0, 0, time.UTC).UnixMilli(),
		CycleLengthDays:      1434,
		TopCenterDay:         1060,
		BottomCenterDay:      9,
		TopBandDays:          260,
		BottomBandDays:       260,
		BottomLookbackN:      90,
		BottomReversalN:      21,
		TopExitN:             60,
		FloatBreakoutN:       80,
		VolN:                 21,
		FastEMAN:             50,
		SlowEMAN:             200,
		ConfirmBars:          2,
		BottomCooldownBars:   10,
		TopCooldownBars:      5,
		SigmaFloor:           0.010,
		BottomScoreThreshold: 0.25,
		TopScoreThreshold:    0.25,
		BottomDiscountZ:      0.80,
		BottomReversalZ:      0.20,
		BottomFailPct:        0.16,
		TopDrawdownPct:       0.28,
		TopReentryPct:        0.12,
		FloatBreakoutZ:       0.25,
		FloatWeaknessZ:       0.50,
		HoldWeight:           0.80,
		BottomProbeWeight:    0.35,
		BottomConfirmWeight:  0.95,
		BottomRetryWeight:    0.10,
		TopEscapeWeight:      0.15,
		TopReentryWeight:     0.70,
		FloatOverlayWeight:   0.12,
		MaxWeightCap:         1.00,
		RebalanceBand:        0.020,
		MaxWeightStep:        0.50,

		HalvingDatesMS:                  defaultHalvingDatesMS(),
		AverageHalvingCycleDays:         1458,
		TopPreheatStartDaysAfterHalving: 300,
		TopPreheatEndDaysAfterHalving:   450,
		TopCoreStartDaysAfterHalving:    450,
		TopCoreEndDaysAfterHalving:      650,
		TopLateStartDaysAfterHalving:    650,
		TopLateEndDaysAfterHalving:      800,
		TopInvalidAfterHalvingDays:      800,
		BottomPreheatStartDaysSinceATH:  250,
		BottomPreheatEndDaysSinceATH:    320,
		BottomCoreStartDaysSinceATH:     320,
		BottomCoreEndDaysSinceATH:       450,
		BottomLateStartDaysSinceATH:     450,
		BottomLateEndDaysSinceATH:       560,
		BottomInvalidAfterATHDays:       560,
		PreHalvingBottomWideStartDays:   420,
		PreHalvingBottomWideEndDays:     650,
		PreHalvingBottomCoreStartDays:   500,
		PreHalvingBottomCoreEndDays:     560,
		SMA200D:                         200,
		SMA20W:                          140,
		SMA50W:                          350,
		RollingLowLookbackN:             365,
		PivotConfirmBars:                5,
		TopQuickDropDays:                45,
		CandidateTopScoreThreshold:      30,
		ConfirmedTopScoreThreshold:      70,
		ConfirmedTopMinSignals:          3,
		BottomWatchScoreThreshold:       30,
		BottomReclaimScoreThreshold:     50,
		ConfirmedBottomScoreThreshold:   70,
		CandidateTopDrawdownPct:         0.20,
		TopShakeoutDrawdownPct:          0.30,
		ConfirmTopDrawdownPct:           0.25,
		FailedReboundRetracementPct:     0.786,
		SMA200ExtensionPct:              1.60,
		ExtremeReturn90D:                0.80,
		ExtremeReturn180D:               1.40,
		RapidDropDrawdownPct:            0.20,
		DeepDrawdown50Pct:               0.50,
		DeepDrawdown60Pct:               0.60,
		DeepDrawdown70Pct:               0.70,
		RollingLowRebound20Pct:          0.20,
		RollingLowRebound30Pct:          0.30,
		CorePosition:                    0.20,
		RunnerPositionMinBeforeTop:      0.35,
		MidRiskPosition:                 0.45,
		ConfirmedTopPositionMin:         0.20,
		ConfirmedTopPositionMax:         0.30,
		BullAdvanceMaxPosition:          0.70,
		TopWatchMaxPosition:             0.60,
		CandidateTopMaxPosition:         0.55,
		TopShakeoutMaxPosition:          0.50,
		ConfirmedBearMaxPosition:        0.25,
		BearDeclineMaxPosition:          0.30,
		BottomWatchMaxPosition:          0.35,
		BottomCoreNoTrendMaxPosition:    0.45,
		BottomCapitulationMaxPosition:   0.45,
		BottomReclaimMaxPosition:        0.60,
		ConfirmedBottomMaxPosition:      0.70,
		FailedBottomMaxPosition:         0.30,
		MinCash:                         0.30,
		TopWatchSellPct:                 0.05,
		CandidateTopSellPct:             0.10,
		TopShakeoutSellPct:              0.05,
		FailedReboundSellPct:            0.15,
		TrendBreakSellPct:               0.20,
		BottomWatchBuyPct:               0.05,
		BottomCoreBuyPct:                0.10,
		CapitulationBuyPct:              0.10,
		ReclaimBuyPct:                   0.15,
		ConfirmedBottomBuyPct:           0.15,
		ReclaimReentryPct:               0.35,
		ReclaimBuybackPct:               0.35,
		MinRebalanceDelta:               0,
		StateChangeCooldownBars:         0,
		SameDirectionTradeCooldownBars:  0,
		ReclaimRequiredHoldBars:         0,
		WeeklyCloseNewATHStrongReset:    false,
		FailedReclaimLookbackWeeks:      4,
		MaxTradesPerMonth:               0,
		MaxTurnoverPerMonth:             0,
		BottomReclaimRebalanceCooldown:  0,
		BottomWatchRebalanceCooldown:    0,
		ATHMode:                         ATHModeClose,
		DrawdownMode:                    DrawdownModeCloseToClose,
		DiagnosticsLookaheadBars:        60,
		FalseTopRallyPct:                0.10,
		FalseBottomDrawdownPct:          0.10,
		ReclaimReentrySuccessPct:        0.10,
	}
}

func DefaultParams() Params {
	return Params{
		Config:     DefaultConfig(),
		SpawnPoint: DefaultSpawnPoint,
	}
}

func DecodeParams(raw []byte) (Params, error) {
	params := DefaultParams()
	if len(raw) == 0 {
		return params, nil
	}

	var pack paramPack
	if err := json.Unmarshal(raw, &pack); err != nil {
		return params, err
	}
	if pack.StrategyConfig != nil {
		params.Config = ClampConfig(*pack.StrategyConfig)
	} else if pack.Config != nil {
		params.Config = ClampConfig(*pack.Config)
	}
	if pack.SpawnPoint != (quant.SpawnPoint{}) {
		params.SpawnPoint = pack.SpawnPoint
	}
	if params.SpawnPoint.Risk.MinOrderUSDT <= 0 {
		params.SpawnPoint.Risk.MinOrderUSDT = quant.DefaultMinOrderUSDT
	}
	return params, nil
}

func EncodeParams(params Params) ([]byte, error) {
	config := ClampConfig(params.Config)
	pack := paramPack{
		SpawnPoint:     params.SpawnPoint,
		StrategyConfig: &config,
	}
	return json.Marshal(pack)
}

func ClampConfig(config Config) Config {
	defaults := DefaultConfig()
	if reflect.ValueOf(config).IsZero() {
		config = defaults
	}
	if config.Mode == "" {
		config.Mode = defaults.Mode
	}
	switch config.Mode {
	case ModeAdaptive, ModeLegacyOverlay:
	default:
		config.Mode = ModeLegacy
	}
	if config.Mode == ModeLegacyOverlay {
		switch config.LegacyOverlayMode {
		case LegacyOverlayConfirmedRisk,
			LegacyOverlaySoftTop,
			LegacyOverlayBottomThrottle,
			LegacyOverlayLowTurnover,
			LegacyOverlayLowTurnoverSellBypass,
			LegacyOverlayLowTurnoverRiskBypass,
			LegacyOverlayLowTurnoverDrawdownGuard,
			LegacyOverlayLowTurnoverHybrid:
		default:
			config.LegacyOverlayMode = LegacyOverlayConfirmedRisk
		}
	} else {
		config.LegacyOverlayMode = ""
	}
	if config.CycleAnchorBottomMS == 0 {
		config.CycleAnchorBottomMS = defaults.CycleAnchorBottomMS
	}
	config.HalvingDatesMS = normalizeHalvingDates(config.HalvingDatesMS, defaults.HalvingDatesMS)
	config.CycleLengthDays = clampInt(defaultIfZeroInt(config.CycleLengthDays, defaults.CycleLengthDays), configIntBounds.CycleLengthDays)
	config.TopCenterDay = clampInt(defaultIfZeroInt(config.TopCenterDay, defaults.TopCenterDay), configIntBounds.TopCenterDay)
	config.BottomCenterDay = clampInt(defaultIfZeroInt(config.BottomCenterDay, defaults.BottomCenterDay), configIntBounds.BottomCenterDay)
	config.TopBandDays = clampInt(defaultIfZeroInt(config.TopBandDays, defaults.TopBandDays), configIntBounds.TopBandDays)
	config.BottomBandDays = clampInt(defaultIfZeroInt(config.BottomBandDays, defaults.BottomBandDays), configIntBounds.BottomBandDays)
	config.BottomLookbackN = clampInt(defaultIfZeroInt(config.BottomLookbackN, defaults.BottomLookbackN), configIntBounds.BottomLookbackN)
	config.BottomReversalN = clampInt(defaultIfZeroInt(config.BottomReversalN, defaults.BottomReversalN), configIntBounds.BottomReversalN)
	config.TopExitN = clampInt(defaultIfZeroInt(config.TopExitN, defaults.TopExitN), configIntBounds.TopExitN)
	config.FloatBreakoutN = clampInt(defaultIfZeroInt(config.FloatBreakoutN, defaults.FloatBreakoutN), configIntBounds.FloatBreakoutN)
	config.VolN = clampInt(defaultIfZeroInt(config.VolN, defaults.VolN), configIntBounds.VolN)
	config.FastEMAN = clampInt(defaultIfZeroInt(config.FastEMAN, defaults.FastEMAN), configIntBounds.FastEMAN)
	config.SlowEMAN = clampInt(defaultIfZeroInt(config.SlowEMAN, defaults.SlowEMAN), configIntBounds.SlowEMAN)
	config.ConfirmBars = clampInt(defaultIfZeroInt(config.ConfirmBars, defaults.ConfirmBars), configIntBounds.ConfirmBars)
	config.BottomCooldownBars = clampInt(config.BottomCooldownBars, configIntBounds.BottomCooldownBars)
	config.TopCooldownBars = clampInt(config.TopCooldownBars, configIntBounds.TopCooldownBars)

	config.SigmaFloor = clampFloat(defaultIfZeroFloat(config.SigmaFloor, defaults.SigmaFloor), configFloatBounds.SigmaFloor)
	config.BottomScoreThreshold = clampFloat(defaultIfZeroFloat(config.BottomScoreThreshold, defaults.BottomScoreThreshold), configFloatBounds.BottomScoreThreshold)
	config.TopScoreThreshold = clampFloat(defaultIfZeroFloat(config.TopScoreThreshold, defaults.TopScoreThreshold), configFloatBounds.TopScoreThreshold)
	config.BottomDiscountZ = clampFloat(defaultIfZeroFloat(config.BottomDiscountZ, defaults.BottomDiscountZ), configFloatBounds.BottomDiscountZ)
	config.BottomReversalZ = clampFloat(defaultIfZeroFloat(config.BottomReversalZ, defaults.BottomReversalZ), configFloatBounds.BottomReversalZ)
	config.BottomFailPct = clampFloat(defaultIfZeroFloat(config.BottomFailPct, defaults.BottomFailPct), configFloatBounds.BottomFailPct)
	config.TopDrawdownPct = clampFloat(defaultIfZeroFloat(config.TopDrawdownPct, defaults.TopDrawdownPct), configFloatBounds.TopDrawdownPct)
	config.TopReentryPct = clampFloat(defaultIfZeroFloat(config.TopReentryPct, defaults.TopReentryPct), configFloatBounds.TopReentryPct)
	config.FloatBreakoutZ = clampFloat(defaultIfZeroFloat(config.FloatBreakoutZ, defaults.FloatBreakoutZ), configFloatBounds.FloatBreakoutZ)
	config.FloatWeaknessZ = clampFloat(defaultIfZeroFloat(config.FloatWeaknessZ, defaults.FloatWeaknessZ), configFloatBounds.FloatWeaknessZ)
	config.HoldWeight = clampFloat(defaultIfZeroFloat(config.HoldWeight, defaults.HoldWeight), configFloatBounds.HoldWeight)
	config.BottomProbeWeight = clampFloat(defaultIfZeroFloat(config.BottomProbeWeight, defaults.BottomProbeWeight), configFloatBounds.BottomProbeWeight)
	config.BottomConfirmWeight = clampFloat(defaultIfZeroFloat(config.BottomConfirmWeight, defaults.BottomConfirmWeight), configFloatBounds.BottomConfirmWeight)
	config.BottomRetryWeight = clampFloat(config.BottomRetryWeight, configFloatBounds.BottomRetryWeight)
	config.TopEscapeWeight = clampFloat(defaultIfZeroFloat(config.TopEscapeWeight, defaults.TopEscapeWeight), configFloatBounds.TopEscapeWeight)
	config.TopReentryWeight = clampFloat(defaultIfZeroFloat(config.TopReentryWeight, defaults.TopReentryWeight), configFloatBounds.TopReentryWeight)
	config.FloatOverlayWeight = clampFloat(config.FloatOverlayWeight, configFloatBounds.FloatOverlayWeight)
	config.MaxWeightCap = clampFloat(defaultIfZeroFloat(config.MaxWeightCap, defaults.MaxWeightCap), configFloatBounds.MaxWeightCap)
	config.RebalanceBand = clampFloat(defaultIfZeroFloat(config.RebalanceBand, defaults.RebalanceBand), configFloatBounds.RebalanceBand)
	config.MaxWeightStep = clampFloat(defaultIfZeroFloat(config.MaxWeightStep, defaults.MaxWeightStep), configFloatBounds.MaxWeightStep)
	config.AverageHalvingCycleDays = clampInt(defaultIfZeroInt(config.AverageHalvingCycleDays, defaults.AverageHalvingCycleDays), intBounds{Min: 1200, Max: 1800})
	config.TopPreheatStartDaysAfterHalving = clampInt(defaultIfZeroInt(config.TopPreheatStartDaysAfterHalving, defaults.TopPreheatStartDaysAfterHalving), intBounds{Min: 0, Max: 1200})
	config.TopPreheatEndDaysAfterHalving = clampInt(defaultIfZeroInt(config.TopPreheatEndDaysAfterHalving, defaults.TopPreheatEndDaysAfterHalving), intBounds{Min: 0, Max: 1200})
	config.TopCoreStartDaysAfterHalving = clampInt(defaultIfZeroInt(config.TopCoreStartDaysAfterHalving, defaults.TopCoreStartDaysAfterHalving), intBounds{Min: 0, Max: 1200})
	config.TopCoreEndDaysAfterHalving = clampInt(defaultIfZeroInt(config.TopCoreEndDaysAfterHalving, defaults.TopCoreEndDaysAfterHalving), intBounds{Min: 0, Max: 1200})
	config.TopLateStartDaysAfterHalving = clampInt(defaultIfZeroInt(config.TopLateStartDaysAfterHalving, defaults.TopLateStartDaysAfterHalving), intBounds{Min: 0, Max: 1200})
	config.TopLateEndDaysAfterHalving = clampInt(defaultIfZeroInt(config.TopLateEndDaysAfterHalving, defaults.TopLateEndDaysAfterHalving), intBounds{Min: 0, Max: 1200})
	config.TopInvalidAfterHalvingDays = clampInt(defaultIfZeroInt(config.TopInvalidAfterHalvingDays, defaults.TopInvalidAfterHalvingDays), intBounds{Min: 0, Max: 1400})
	config.BottomPreheatStartDaysSinceATH = clampInt(defaultIfZeroInt(config.BottomPreheatStartDaysSinceATH, defaults.BottomPreheatStartDaysSinceATH), intBounds{Min: 0, Max: 1200})
	config.BottomPreheatEndDaysSinceATH = clampInt(defaultIfZeroInt(config.BottomPreheatEndDaysSinceATH, defaults.BottomPreheatEndDaysSinceATH), intBounds{Min: 0, Max: 1200})
	config.BottomCoreStartDaysSinceATH = clampInt(defaultIfZeroInt(config.BottomCoreStartDaysSinceATH, defaults.BottomCoreStartDaysSinceATH), intBounds{Min: 0, Max: 1200})
	config.BottomCoreEndDaysSinceATH = clampInt(defaultIfZeroInt(config.BottomCoreEndDaysSinceATH, defaults.BottomCoreEndDaysSinceATH), intBounds{Min: 0, Max: 1200})
	config.BottomLateStartDaysSinceATH = clampInt(defaultIfZeroInt(config.BottomLateStartDaysSinceATH, defaults.BottomLateStartDaysSinceATH), intBounds{Min: 0, Max: 1200})
	config.BottomLateEndDaysSinceATH = clampInt(defaultIfZeroInt(config.BottomLateEndDaysSinceATH, defaults.BottomLateEndDaysSinceATH), intBounds{Min: 0, Max: 1200})
	config.BottomInvalidAfterATHDays = clampInt(defaultIfZeroInt(config.BottomInvalidAfterATHDays, defaults.BottomInvalidAfterATHDays), intBounds{Min: 0, Max: 1400})
	config.PreHalvingBottomWideStartDays = clampInt(defaultIfZeroInt(config.PreHalvingBottomWideStartDays, defaults.PreHalvingBottomWideStartDays), intBounds{Min: 0, Max: 1400})
	config.PreHalvingBottomWideEndDays = clampInt(defaultIfZeroInt(config.PreHalvingBottomWideEndDays, defaults.PreHalvingBottomWideEndDays), intBounds{Min: 0, Max: 1400})
	config.PreHalvingBottomCoreStartDays = clampInt(defaultIfZeroInt(config.PreHalvingBottomCoreStartDays, defaults.PreHalvingBottomCoreStartDays), intBounds{Min: 0, Max: 1400})
	config.PreHalvingBottomCoreEndDays = clampInt(defaultIfZeroInt(config.PreHalvingBottomCoreEndDays, defaults.PreHalvingBottomCoreEndDays), intBounds{Min: 0, Max: 1400})
	config.SMA200D = clampInt(defaultIfZeroInt(config.SMA200D, defaults.SMA200D), intBounds{Min: 50, Max: 400})
	config.SMA20W = clampInt(defaultIfZeroInt(config.SMA20W, defaults.SMA20W), intBounds{Min: 60, Max: 220})
	config.SMA50W = clampInt(defaultIfZeroInt(config.SMA50W, defaults.SMA50W), intBounds{Min: 180, Max: 500})
	config.RollingLowLookbackN = clampInt(defaultIfZeroInt(config.RollingLowLookbackN, defaults.RollingLowLookbackN), intBounds{Min: 90, Max: 900})
	config.PivotConfirmBars = clampInt(defaultIfZeroInt(config.PivotConfirmBars, defaults.PivotConfirmBars), intBounds{Min: 2, Max: 20})
	config.TopQuickDropDays = clampInt(defaultIfZeroInt(config.TopQuickDropDays, defaults.TopQuickDropDays), intBounds{Min: 7, Max: 120})
	config.CandidateTopScoreThreshold = clampFloat(defaultIfZeroFloat(config.CandidateTopScoreThreshold, defaults.CandidateTopScoreThreshold), floatBounds{Min: 0, Max: 100})
	config.ConfirmedTopScoreThreshold = clampFloat(defaultIfZeroFloat(config.ConfirmedTopScoreThreshold, defaults.ConfirmedTopScoreThreshold), floatBounds{Min: 0, Max: 100})
	config.ConfirmedTopMinSignals = clampInt(defaultIfZeroInt(config.ConfirmedTopMinSignals, defaults.ConfirmedTopMinSignals), intBounds{Min: 1, Max: 8})
	config.BottomWatchScoreThreshold = clampFloat(defaultIfZeroFloat(config.BottomWatchScoreThreshold, defaults.BottomWatchScoreThreshold), floatBounds{Min: 0, Max: 100})
	config.BottomReclaimScoreThreshold = clampFloat(defaultIfZeroFloat(config.BottomReclaimScoreThreshold, defaults.BottomReclaimScoreThreshold), floatBounds{Min: 0, Max: 100})
	config.ConfirmedBottomScoreThreshold = clampFloat(defaultIfZeroFloat(config.ConfirmedBottomScoreThreshold, defaults.ConfirmedBottomScoreThreshold), floatBounds{Min: 0, Max: 100})
	config.CandidateTopDrawdownPct = clampFloat(defaultIfZeroFloat(config.CandidateTopDrawdownPct, defaults.CandidateTopDrawdownPct), floatBounds{Min: 0.05, Max: 0.60})
	config.TopShakeoutDrawdownPct = clampFloat(defaultIfZeroFloat(config.TopShakeoutDrawdownPct, defaults.TopShakeoutDrawdownPct), floatBounds{Min: 0.10, Max: 0.70})
	config.ConfirmTopDrawdownPct = clampFloat(defaultIfZeroFloat(config.ConfirmTopDrawdownPct, defaults.ConfirmTopDrawdownPct), floatBounds{Min: 0.10, Max: 0.70})
	config.FailedReboundRetracementPct = clampFloat(defaultIfZeroFloat(config.FailedReboundRetracementPct, defaults.FailedReboundRetracementPct), floatBounds{Min: 0.50, Max: 0.95})
	config.SMA200ExtensionPct = clampFloat(defaultIfZeroFloat(config.SMA200ExtensionPct, defaults.SMA200ExtensionPct), floatBounds{Min: 0.20, Max: 4.00})
	config.ExtremeReturn90D = clampFloat(defaultIfZeroFloat(config.ExtremeReturn90D, defaults.ExtremeReturn90D), floatBounds{Min: 0.10, Max: 5.00})
	config.ExtremeReturn180D = clampFloat(defaultIfZeroFloat(config.ExtremeReturn180D, defaults.ExtremeReturn180D), floatBounds{Min: 0.20, Max: 8.00})
	config.RapidDropDrawdownPct = clampFloat(defaultIfZeroFloat(config.RapidDropDrawdownPct, defaults.RapidDropDrawdownPct), floatBounds{Min: 0.05, Max: 0.50})
	config.DeepDrawdown50Pct = clampFloat(defaultIfZeroFloat(config.DeepDrawdown50Pct, defaults.DeepDrawdown50Pct), floatBounds{Min: 0.20, Max: 0.90})
	config.DeepDrawdown60Pct = clampFloat(defaultIfZeroFloat(config.DeepDrawdown60Pct, defaults.DeepDrawdown60Pct), floatBounds{Min: 0.20, Max: 0.95})
	config.DeepDrawdown70Pct = clampFloat(defaultIfZeroFloat(config.DeepDrawdown70Pct, defaults.DeepDrawdown70Pct), floatBounds{Min: 0.20, Max: 0.98})
	config.RollingLowRebound20Pct = clampFloat(defaultIfZeroFloat(config.RollingLowRebound20Pct, defaults.RollingLowRebound20Pct), floatBounds{Min: 0.05, Max: 1.00})
	config.RollingLowRebound30Pct = clampFloat(defaultIfZeroFloat(config.RollingLowRebound30Pct, defaults.RollingLowRebound30Pct), floatBounds{Min: 0.05, Max: 1.50})
	config.CorePosition = clampFloat(defaultIfZeroFloat(config.CorePosition, defaults.CorePosition), floatBounds{Min: 0, Max: 0.80})
	config.RunnerPositionMinBeforeTop = clampFloat(defaultIfZeroFloat(config.RunnerPositionMinBeforeTop, defaults.RunnerPositionMinBeforeTop), floatBounds{Min: 0, Max: 0.90})
	config.MidRiskPosition = clampFloat(defaultIfZeroFloat(config.MidRiskPosition, defaults.MidRiskPosition), floatBounds{Min: 0, Max: 1})
	config.ConfirmedTopPositionMin = clampFloat(defaultIfZeroFloat(config.ConfirmedTopPositionMin, defaults.ConfirmedTopPositionMin), floatBounds{Min: 0, Max: 0.80})
	config.ConfirmedTopPositionMax = clampFloat(defaultIfZeroFloat(config.ConfirmedTopPositionMax, defaults.ConfirmedTopPositionMax), floatBounds{Min: 0, Max: 0.80})
	config.BullAdvanceMaxPosition = clampFloat(defaultIfZeroFloat(config.BullAdvanceMaxPosition, defaults.BullAdvanceMaxPosition), floatBounds{Min: 0, Max: 1})
	config.TopWatchMaxPosition = clampFloat(defaultIfZeroFloat(config.TopWatchMaxPosition, defaults.TopWatchMaxPosition), floatBounds{Min: 0, Max: 1})
	config.CandidateTopMaxPosition = clampFloat(defaultIfZeroFloat(config.CandidateTopMaxPosition, defaults.CandidateTopMaxPosition), floatBounds{Min: 0, Max: 1})
	config.TopShakeoutMaxPosition = clampFloat(defaultIfZeroFloat(config.TopShakeoutMaxPosition, defaults.TopShakeoutMaxPosition), floatBounds{Min: 0, Max: 1})
	config.ConfirmedBearMaxPosition = clampFloat(defaultIfZeroFloat(config.ConfirmedBearMaxPosition, defaults.ConfirmedBearMaxPosition), floatBounds{Min: 0, Max: 0.80})
	config.BearDeclineMaxPosition = clampFloat(defaultIfZeroFloat(config.BearDeclineMaxPosition, defaults.BearDeclineMaxPosition), floatBounds{Min: 0, Max: 0.80})
	config.BottomWatchMaxPosition = clampFloat(defaultIfZeroFloat(config.BottomWatchMaxPosition, defaults.BottomWatchMaxPosition), floatBounds{Min: 0, Max: 1})
	config.BottomCoreNoTrendMaxPosition = clampFloat(defaultIfZeroFloat(config.BottomCoreNoTrendMaxPosition, defaults.BottomCoreNoTrendMaxPosition), floatBounds{Min: 0, Max: 1})
	config.BottomCapitulationMaxPosition = clampFloat(defaultIfZeroFloat(config.BottomCapitulationMaxPosition, defaults.BottomCapitulationMaxPosition), floatBounds{Min: 0, Max: 1})
	config.BottomReclaimMaxPosition = clampFloat(defaultIfZeroFloat(config.BottomReclaimMaxPosition, defaults.BottomReclaimMaxPosition), floatBounds{Min: 0, Max: 1})
	config.ConfirmedBottomMaxPosition = clampFloat(defaultIfZeroFloat(config.ConfirmedBottomMaxPosition, defaults.ConfirmedBottomMaxPosition), floatBounds{Min: 0, Max: 1})
	config.FailedBottomMaxPosition = clampFloat(defaultIfZeroFloat(config.FailedBottomMaxPosition, defaults.FailedBottomMaxPosition), floatBounds{Min: 0, Max: 1})
	config.MinCash = clampFloat(defaultIfZeroFloat(config.MinCash, defaults.MinCash), floatBounds{Min: 0, Max: 0.80})
	config.TopWatchSellPct = clampFloat(defaultIfZeroFloat(config.TopWatchSellPct, defaults.TopWatchSellPct), floatBounds{Min: 0, Max: 0.50})
	config.CandidateTopSellPct = clampFloat(defaultIfZeroFloat(config.CandidateTopSellPct, defaults.CandidateTopSellPct), floatBounds{Min: 0, Max: 0.70})
	config.TopShakeoutSellPct = clampFloat(defaultIfZeroFloat(config.TopShakeoutSellPct, defaults.TopShakeoutSellPct), floatBounds{Min: 0, Max: 0.70})
	config.FailedReboundSellPct = clampFloat(defaultIfZeroFloat(config.FailedReboundSellPct, defaults.FailedReboundSellPct), floatBounds{Min: 0, Max: 0.80})
	config.TrendBreakSellPct = clampFloat(defaultIfZeroFloat(config.TrendBreakSellPct, defaults.TrendBreakSellPct), floatBounds{Min: 0, Max: 0.90})
	config.BottomWatchBuyPct = clampFloat(defaultIfZeroFloat(config.BottomWatchBuyPct, defaults.BottomWatchBuyPct), floatBounds{Min: 0, Max: 0.50})
	config.BottomCoreBuyPct = clampFloat(defaultIfZeroFloat(config.BottomCoreBuyPct, defaults.BottomCoreBuyPct), floatBounds{Min: 0, Max: 0.50})
	config.CapitulationBuyPct = clampFloat(defaultIfZeroFloat(config.CapitulationBuyPct, defaults.CapitulationBuyPct), floatBounds{Min: 0, Max: 0.50})
	config.ReclaimBuyPct = clampFloat(defaultIfZeroFloat(config.ReclaimBuyPct, defaults.ReclaimBuyPct), floatBounds{Min: 0, Max: 0.50})
	config.ConfirmedBottomBuyPct = clampFloat(defaultIfZeroFloat(config.ConfirmedBottomBuyPct, defaults.ConfirmedBottomBuyPct), floatBounds{Min: 0, Max: 0.50})
	if config.ReclaimReentryPct == 0 && config.ReclaimBuybackPct > 0 {
		config.ReclaimReentryPct = config.ReclaimBuybackPct
	}
	config.ReclaimReentryPct = clampFloat(defaultIfZeroFloat(config.ReclaimReentryPct, defaults.ReclaimReentryPct), floatBounds{Min: 0, Max: 1})
	config.ReclaimBuybackPct = config.ReclaimReentryPct
	config.MinRebalanceDelta = clampFloat(config.MinRebalanceDelta, floatBounds{Min: 0, Max: 0.25})
	config.StateChangeCooldownBars = clampInt(config.StateChangeCooldownBars, intBounds{Min: 0, Max: 60})
	config.SameDirectionTradeCooldownBars = clampInt(config.SameDirectionTradeCooldownBars, intBounds{Min: 0, Max: 60})
	config.ReclaimRequiredHoldBars = clampInt(config.ReclaimRequiredHoldBars, intBounds{Min: 0, Max: 30})
	config.FailedReclaimLookbackWeeks = clampInt(defaultIfZeroInt(config.FailedReclaimLookbackWeeks, defaults.FailedReclaimLookbackWeeks), intBounds{Min: 1, Max: 26})
	config.MaxTradesPerMonth = clampInt(config.MaxTradesPerMonth, intBounds{Min: 0, Max: 1000})
	config.MaxTurnoverPerMonth = clampFloat(config.MaxTurnoverPerMonth, floatBounds{Min: 0, Max: 100})
	config.BottomReclaimRebalanceCooldown = clampInt(config.BottomReclaimRebalanceCooldown, intBounds{Min: 0, Max: 60})
	config.BottomWatchRebalanceCooldown = clampInt(config.BottomWatchRebalanceCooldown, intBounds{Min: 0, Max: 60})
	config.ATHMode = normalizeATHMode(config.ATHMode, defaults.ATHMode)
	config.DrawdownMode = normalizeDrawdownMode(config.DrawdownMode, defaults.DrawdownMode)
	config.DiagnosticsLookaheadBars = clampInt(defaultIfZeroInt(config.DiagnosticsLookaheadBars, defaults.DiagnosticsLookaheadBars), intBounds{Min: 1, Max: 365})
	config.FalseTopRallyPct = clampFloat(defaultIfZeroFloat(config.FalseTopRallyPct, defaults.FalseTopRallyPct), floatBounds{Min: 0.01, Max: 1.00})
	config.FalseBottomDrawdownPct = clampFloat(defaultIfZeroFloat(config.FalseBottomDrawdownPct, defaults.FalseBottomDrawdownPct), floatBounds{Min: 0.01, Max: 1.00})
	config.ReclaimReentrySuccessPct = clampFloat(defaultIfZeroFloat(config.ReclaimReentrySuccessPct, defaults.ReclaimReentrySuccessPct), floatBounds{Min: 0.01, Max: 1.00})

	if config.TopCenterDay >= config.CycleLengthDays {
		config.TopCenterDay = config.CycleLengthDays - 1
	}
	if config.BottomCenterDay >= config.CycleLengthDays {
		config.BottomCenterDay = defaults.BottomCenterDay
	}
	if config.FastEMAN >= config.SlowEMAN {
		config.SlowEMAN = minInt(configIntBounds.SlowEMAN.Max, config.FastEMAN+1)
	}
	if config.BottomReversalN > config.BottomLookbackN {
		config.BottomReversalN = config.BottomLookbackN
	}
	if config.BottomRetryWeight > config.BottomProbeWeight {
		config.BottomRetryWeight = config.BottomProbeWeight
	}
	if config.BottomProbeWeight > config.BottomConfirmWeight {
		config.BottomConfirmWeight = config.BottomProbeWeight
	}
	if config.TopEscapeWeight > config.HoldWeight {
		config.TopEscapeWeight = config.HoldWeight
	}
	if config.TopReentryWeight < config.TopEscapeWeight {
		config.TopReentryWeight = config.TopEscapeWeight
	}
	if config.HoldWeight > config.MaxWeightCap {
		config.HoldWeight = config.MaxWeightCap
	}
	if config.BottomConfirmWeight > config.MaxWeightCap {
		config.BottomConfirmWeight = config.MaxWeightCap
	}
	if config.TopReentryWeight > config.MaxWeightCap {
		config.TopReentryWeight = config.MaxWeightCap
	}
	if config.RebalanceBand > config.MaxWeightStep {
		config.RebalanceBand = config.MaxWeightStep
	}
	config = normalizeAdaptiveOrdering(config)
	return config
}

func defaultHalvingDatesMS() []int64 {
	return []int64{
		time.Date(2012, 11, 28, 0, 0, 0, 0, time.UTC).UnixMilli(),
		time.Date(2016, 7, 9, 0, 0, 0, 0, time.UTC).UnixMilli(),
		time.Date(2020, 5, 11, 0, 0, 0, 0, time.UTC).UnixMilli(),
		time.Date(2024, 4, 20, 0, 0, 0, 0, time.UTC).UnixMilli(),
	}
}

func normalizeHalvingDates(values []int64, fallback []int64) []int64 {
	if len(values) == 0 {
		values = fallback
	}
	out := make([]int64, 0, len(values))
	for _, value := range values {
		if value > 0 {
			out = append(out, value)
		}
	}
	if len(out) == 0 {
		out = append(out, fallback...)
	}
	sort.Slice(out, func(i, j int) bool { return out[i] < out[j] })
	unique := out[:0]
	for _, value := range out {
		if len(unique) == 0 || unique[len(unique)-1] != value {
			unique = append(unique, value)
		}
	}
	return unique
}

func normalizeAdaptiveOrdering(config Config) Config {
	config.TopPreheatEndDaysAfterHalving = maxInt(config.TopPreheatEndDaysAfterHalving, config.TopPreheatStartDaysAfterHalving)
	config.TopCoreStartDaysAfterHalving = maxInt(config.TopCoreStartDaysAfterHalving, config.TopPreheatStartDaysAfterHalving)
	config.TopCoreEndDaysAfterHalving = maxInt(config.TopCoreEndDaysAfterHalving, config.TopCoreStartDaysAfterHalving)
	config.TopLateStartDaysAfterHalving = maxInt(config.TopLateStartDaysAfterHalving, config.TopCoreStartDaysAfterHalving)
	config.TopLateEndDaysAfterHalving = maxInt(config.TopLateEndDaysAfterHalving, config.TopLateStartDaysAfterHalving)
	config.TopInvalidAfterHalvingDays = maxInt(config.TopInvalidAfterHalvingDays, config.TopLateEndDaysAfterHalving)

	config.BottomPreheatEndDaysSinceATH = maxInt(config.BottomPreheatEndDaysSinceATH, config.BottomPreheatStartDaysSinceATH)
	config.BottomCoreStartDaysSinceATH = maxInt(config.BottomCoreStartDaysSinceATH, config.BottomPreheatStartDaysSinceATH)
	config.BottomCoreEndDaysSinceATH = maxInt(config.BottomCoreEndDaysSinceATH, config.BottomCoreStartDaysSinceATH)
	config.BottomLateStartDaysSinceATH = maxInt(config.BottomLateStartDaysSinceATH, config.BottomCoreStartDaysSinceATH)
	config.BottomLateEndDaysSinceATH = maxInt(config.BottomLateEndDaysSinceATH, config.BottomLateStartDaysSinceATH)
	config.BottomInvalidAfterATHDays = maxInt(config.BottomInvalidAfterATHDays, config.BottomLateEndDaysSinceATH)

	config.PreHalvingBottomWideEndDays = maxInt(config.PreHalvingBottomWideEndDays, config.PreHalvingBottomWideStartDays)
	config.PreHalvingBottomCoreEndDays = maxInt(config.PreHalvingBottomCoreEndDays, config.PreHalvingBottomCoreStartDays)
	if config.SMA50W < config.SMA20W {
		config.SMA50W = config.SMA20W
	}
	if config.ConfirmTopDrawdownPct < config.CandidateTopDrawdownPct {
		config.ConfirmTopDrawdownPct = config.CandidateTopDrawdownPct
	}
	if config.TopShakeoutDrawdownPct < config.CandidateTopDrawdownPct {
		config.TopShakeoutDrawdownPct = config.CandidateTopDrawdownPct
	}
	if config.DeepDrawdown60Pct < config.DeepDrawdown50Pct {
		config.DeepDrawdown60Pct = config.DeepDrawdown50Pct
	}
	if config.DeepDrawdown70Pct < config.DeepDrawdown60Pct {
		config.DeepDrawdown70Pct = config.DeepDrawdown60Pct
	}
	if config.RollingLowRebound30Pct < config.RollingLowRebound20Pct {
		config.RollingLowRebound30Pct = config.RollingLowRebound20Pct
	}
	if config.ConfirmedTopPositionMax < config.ConfirmedTopPositionMin {
		config.ConfirmedTopPositionMax = config.ConfirmedTopPositionMin
	}
	if config.RunnerPositionMinBeforeTop < config.CorePosition {
		config.RunnerPositionMinBeforeTop = config.CorePosition
	}
	if config.CandidateTopMaxPosition < config.RunnerPositionMinBeforeTop {
		config.CandidateTopMaxPosition = config.RunnerPositionMinBeforeTop
	}
	if config.TopShakeoutMaxPosition < config.RunnerPositionMinBeforeTop {
		config.TopShakeoutMaxPosition = config.RunnerPositionMinBeforeTop
	}
	maxAllowedByCash := 1 - config.MinCash
	config.BullAdvanceMaxPosition = minFloatLocal(config.BullAdvanceMaxPosition, maxAllowedByCash)
	config.TopWatchMaxPosition = minFloatLocal(config.TopWatchMaxPosition, maxAllowedByCash)
	config.CandidateTopMaxPosition = minFloatLocal(config.CandidateTopMaxPosition, maxAllowedByCash)
	config.TopShakeoutMaxPosition = minFloatLocal(config.TopShakeoutMaxPosition, maxAllowedByCash)
	config.BottomWatchMaxPosition = minFloatLocal(config.BottomWatchMaxPosition, maxAllowedByCash)
	config.BottomCoreNoTrendMaxPosition = minFloatLocal(config.BottomCoreNoTrendMaxPosition, maxAllowedByCash)
	config.BottomCapitulationMaxPosition = minFloatLocal(config.BottomCapitulationMaxPosition, maxAllowedByCash)
	config.BottomReclaimMaxPosition = minFloatLocal(config.BottomReclaimMaxPosition, maxAllowedByCash)
	config.ConfirmedBottomMaxPosition = minFloatLocal(config.ConfirmedBottomMaxPosition, maxAllowedByCash)
	config.MaxWeightCap = minFloatLocal(config.MaxWeightCap, maxAllowedByCash)
	return config
}

func normalizeATHMode(value, fallback string) string {
	switch value {
	case ATHModeHigh, ATHModeClose:
		return value
	case "":
		return fallback
	default:
		return fallback
	}
}

func normalizeDrawdownMode(value, fallback string) string {
	switch value {
	case DrawdownModeHighToClose, DrawdownModeHighToLow, DrawdownModeCloseToClose:
		return value
	case "":
		return fallback
	default:
		return fallback
	}
}

func clampInt(v int, bounds intBounds) int {
	if v < bounds.Min {
		return bounds.Min
	}
	if v > bounds.Max {
		return bounds.Max
	}
	return v
}

func clampFloat(v float64, bounds floatBounds) float64 {
	return quant.ClipFloat64(v, bounds.Min, bounds.Max)
}

func defaultIfZeroInt(v, fallback int) int {
	if v == 0 {
		return fallback
	}
	return v
}

func defaultIfZeroFloat(v, fallback float64) float64 {
	if v == 0 {
		return fallback
	}
	return v
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}

func minFloatLocal(a, b float64) float64 {
	if a < b {
		return a
	}
	return b
}
