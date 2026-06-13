package pricecycleml

import (
	"encoding/json"
	"reflect"
	"time"

	"quantsaas/internal/quant"
)

const strategyConfigKey = "pricecycleml_btc_spot_config"

type Params struct {
	Config     Config           `json:"config"`
	SpawnPoint quant.SpawnPoint `json:"spawn_point"`
}

type Config struct {
	HalvingDatesMS           []int64 `json:"halving_dates_ms"`
	EstimatedNextHalvingMS   int64   `json:"estimated_next_halving_ms"`
	AverageCycleDays         int     `json:"average_cycle_days"`
	TopPreheatStartDays      int     `json:"top_preheat_start_days"`
	TopPreheatEndDays        int     `json:"top_preheat_end_days"`
	TopCoreStartDays         int     `json:"top_core_start_days"`
	TopCoreEndDays           int     `json:"top_core_end_days"`
	TopLateStartDays         int     `json:"top_late_start_days"`
	TopLateEndDays           int     `json:"top_late_end_days"`
	TopInvalidAfterDays      int     `json:"top_invalid_after_days"`
	BottomPreheatStartDays   int     `json:"bottom_preheat_start_days"`
	BottomPreheatEndDays     int     `json:"bottom_preheat_end_days"`
	BottomCoreStartDays      int     `json:"bottom_core_start_days"`
	BottomCoreEndDays        int     `json:"bottom_core_end_days"`
	BottomLateStartDays      int     `json:"bottom_late_start_days"`
	BottomLateEndDays        int     `json:"bottom_late_end_days"`
	BottomInvalidAfterDays   int     `json:"bottom_invalid_after_days"`
	PreHalvingWideStartDays  int     `json:"pre_halving_wide_start_days"`
	PreHalvingWideEndDays    int     `json:"pre_halving_wide_end_days"`
	PreHalvingCoreStartDays  int     `json:"pre_halving_core_start_days"`
	PreHalvingCoreEndDays    int     `json:"pre_halving_core_end_days"`
	VolFloor                 float64 `json:"vol_floor"`
	SMA20D                   int     `json:"sma_20d"`
	SMA50D                   int     `json:"sma_50d"`
	SMA100D                  int     `json:"sma_100d"`
	SMA200D                  int     `json:"sma_200d"`
	SMA20W                   int     `json:"sma_20w"`
	SMA50W                   int     `json:"sma_50w"`
	ATR14D                   int     `json:"atr_14d"`
	ATR30D                   int     `json:"atr_30d"`
	MACDFast                 int     `json:"macd_fast"`
	MACDSlow                 int     `json:"macd_slow"`
	MACDSignal               int     `json:"macd_signal"`
	BottomPreheatBuyScore    float64 `json:"bottom_preheat_buy_score"`
	BottomCoreBuyScore       float64 `json:"bottom_core_buy_score"`
	Drawdown50BuyScore       float64 `json:"drawdown_50_buy_score"`
	Drawdown60BuyScore       float64 `json:"drawdown_60_buy_score"`
	Drawdown70BuyScore       float64 `json:"drawdown_70_buy_score"`
	CrossSMA200BuyScore      float64 `json:"cross_sma_200_buy_score"`
	CrossSMA20WBuyScore      float64 `json:"cross_sma_20w_buy_score"`
	MomentumRecoveryBuyScore float64 `json:"momentum_recovery_buy_score"`
	VolCoolingBuyScore       float64 `json:"vol_cooling_buy_score"`
	Rebound20BuyScore        float64 `json:"rebound_20_buy_score"`
	Rebound30BuyScore        float64 `json:"rebound_30_buy_score"`
	BreakSMA200BuyPenalty    float64 `json:"break_sma_200_buy_penalty"`
	BreakSMA20WBuyPenalty    float64 `json:"break_sma_20w_buy_penalty"`
	NewLowBuyPenalty         float64 `json:"new_low_buy_penalty"`
	HighRiskBuyPenalty       float64 `json:"high_risk_buy_penalty"`
	ExpiredWindowBuyPenalty  float64 `json:"expired_window_buy_penalty"`
	TopPreheatSellScore      float64 `json:"top_preheat_sell_score"`
	TopCoreSellScore         float64 `json:"top_core_sell_score"`
	TopLateExtendedScore     float64 `json:"top_late_extended_sell_score"`
	SMA200Extension1         float64 `json:"sma_200_extension_1"`
	SMA200Extension2         float64 `json:"sma_200_extension_2"`
	SMA200Extension1Score    float64 `json:"sma_200_extension_1_score"`
	SMA200Extension2Score    float64 `json:"sma_200_extension_2_score"`
	ExtremeReturn90D         float64 `json:"extreme_return_90d"`
	ExtremeReturn180D        float64 `json:"extreme_return_180d"`
	ExtremeReturnSellScore   float64 `json:"extreme_return_sell_score"`
	BreakSMA20WSellScore     float64 `json:"break_sma_20w_sell_score"`
	BreakSMA50WSellScore     float64 `json:"break_sma_50w_sell_score"`
	ATHDrawdown20SellScore   float64 `json:"ath_drawdown_20_sell_score"`
	ATHDrawdown30SellScore   float64 `json:"ath_drawdown_30_sell_score"`
	ConstructiveTrendCredit  float64 `json:"constructive_trend_sell_credit"`
	NoDrawdownTrendCredit    float64 `json:"no_drawdown_trend_sell_credit"`
	RuleWeight               float64 `json:"rule_weight"`
	TCNWeight                float64 `json:"tcn_weight"`
	PatchTSTWeight           float64 `json:"patchtst_weight"`
	MaxModelDisagreement     float64 `json:"max_model_disagreement"`
	LowConfidenceMultiplier  float64 `json:"low_confidence_ml_weight_multiplier"`
	MinModelConfidence       float64 `json:"min_model_confidence"`
	InitialPosition          float64 `json:"initial_position"`
	CorePosition             float64 `json:"core_position"`
	MaxPosition              float64 `json:"max_position"`
	MinCash                  float64 `json:"min_cash"`
	MaxLeftSidePosition      float64 `json:"max_left_side_position"`
	MaxRightSidePosition     float64 `json:"max_right_side_position"`
	BuyTier1Threshold        float64 `json:"buy_tier_1_threshold"`
	BuyTier2Threshold        float64 `json:"buy_tier_2_threshold"`
	BuyTier3Threshold        float64 `json:"buy_tier_3_threshold"`
	BuyTier0Cap              float64 `json:"buy_tier_0_cap"`
	BuyTier1Cap              float64 `json:"buy_tier_1_cap"`
	BuyTier2Cap              float64 `json:"buy_tier_2_cap"`
	BuyTier3Cap              float64 `json:"buy_tier_3_cap"`
	SellReduceThreshold      float64 `json:"sell_reduce_threshold"`
	DrawdownPauseThreshold   float64 `json:"drawdown_pause_threshold"`
	MaxTrendBadPosition      float64 `json:"max_trend_bad_position"`
	MaxOutsideBottomWindow   float64 `json:"max_outside_bottom_window"`
	RebalanceBand            float64 `json:"rebalance_band"`
	MaxWeightStep            float64 `json:"max_weight_step"`
}

type paramPack struct {
	SpawnPoint     quant.SpawnPoint `json:"spawn_point"`
	StrategyConfig Config           `json:"pricecycleml_btc_spot_config"`
	Config         Config           `json:"config"`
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

func DefaultConfig() Config {
	return Config{
		HalvingDatesMS: []int64{
			dateMS(2012, time.November, 28),
			dateMS(2016, time.July, 9),
			dateMS(2020, time.May, 11),
			dateMS(2024, time.April, 20),
		},
		AverageCycleDays:         1458,
		TopPreheatStartDays:      300,
		TopPreheatEndDays:        450,
		TopCoreStartDays:         450,
		TopCoreEndDays:           650,
		TopLateStartDays:         650,
		TopLateEndDays:           800,
		TopInvalidAfterDays:      800,
		BottomPreheatStartDays:   250,
		BottomPreheatEndDays:     320,
		BottomCoreStartDays:      320,
		BottomCoreEndDays:        450,
		BottomLateStartDays:      450,
		BottomLateEndDays:        560,
		BottomInvalidAfterDays:   560,
		PreHalvingWideStartDays:  420,
		PreHalvingWideEndDays:    650,
		PreHalvingCoreStartDays:  500,
		PreHalvingCoreEndDays:    560,
		VolFloor:                 0.001,
		SMA20D:                   20,
		SMA50D:                   50,
		SMA100D:                  100,
		SMA200D:                  200,
		SMA20W:                   140,
		SMA50W:                   350,
		ATR14D:                   14,
		ATR30D:                   30,
		MACDFast:                 12,
		MACDSlow:                 26,
		MACDSignal:               9,
		BottomPreheatBuyScore:    10,
		BottomCoreBuyScore:       20,
		Drawdown50BuyScore:       10,
		Drawdown60BuyScore:       10,
		Drawdown70BuyScore:       10,
		CrossSMA200BuyScore:      15,
		CrossSMA20WBuyScore:      10,
		MomentumRecoveryBuyScore: 10,
		VolCoolingBuyScore:       5,
		Rebound20BuyScore:        5,
		Rebound30BuyScore:        5,
		BreakSMA200BuyPenalty:    15,
		BreakSMA20WBuyPenalty:    10,
		NewLowBuyPenalty:         15,
		HighRiskBuyPenalty:       20,
		ExpiredWindowBuyPenalty:  15,
		TopPreheatSellScore:      10,
		TopCoreSellScore:         20,
		TopLateExtendedScore:     10,
		SMA200Extension1:         1.00,
		SMA200Extension2:         1.50,
		SMA200Extension1Score:    15,
		SMA200Extension2Score:    10,
		ExtremeReturn90D:         0.80,
		ExtremeReturn180D:        1.20,
		ExtremeReturnSellScore:   10,
		BreakSMA20WSellScore:     15,
		BreakSMA50WSellScore:     20,
		ATHDrawdown20SellScore:   10,
		ATHDrawdown30SellScore:   10,
		ConstructiveTrendCredit:  10,
		NoDrawdownTrendCredit:    10,
		RuleWeight:               0.55,
		TCNWeight:                0.35,
		PatchTSTWeight:           0.10,
		MaxModelDisagreement:     35,
		LowConfidenceMultiplier:  0.50,
		MinModelConfidence:       0.40,
		InitialPosition:          0.25,
		CorePosition:             0.20,
		MaxPosition:              0.65,
		MinCash:                  0.30,
		MaxLeftSidePosition:      0.45,
		MaxRightSidePosition:     0.65,
		BuyTier1Threshold:        40,
		BuyTier2Threshold:        60,
		BuyTier3Threshold:        75,
		BuyTier0Cap:              0.25,
		BuyTier1Cap:              0.35,
		BuyTier2Cap:              0.50,
		BuyTier3Cap:              0.65,
		SellReduceThreshold:      70,
		DrawdownPauseThreshold:   75,
		MaxTrendBadPosition:      0.45,
		MaxOutsideBottomWindow:   0.50,
		RebalanceBand:            0.02,
		MaxWeightStep:            0.25,
	}
}

func DefaultParams() Params {
	return Params{Config: DefaultConfig(), SpawnPoint: DefaultSpawnPoint}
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
	if !reflect.DeepEqual(pack.StrategyConfig, Config{}) {
		params.Config = ClampConfig(pack.StrategyConfig)
	} else if !reflect.DeepEqual(pack.Config, Config{}) {
		params.Config = ClampConfig(pack.Config)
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
	pack := paramPack{SpawnPoint: params.SpawnPoint, StrategyConfig: ClampConfig(params.Config)}
	return json.Marshal(pack)
}

func ClampConfig(config Config) Config {
	defaults := DefaultConfig()
	if reflect.DeepEqual(config, Config{}) {
		config = defaults
	}
	if len(config.HalvingDatesMS) == 0 {
		config.HalvingDatesMS = defaults.HalvingDatesMS
	}
	config.AverageCycleDays = clampInt(defaultIfZeroInt(config.AverageCycleDays, defaults.AverageCycleDays), 1000, 1800)
	config.TopPreheatStartDays, config.TopPreheatEndDays = clampRange(config.TopPreheatStartDays, config.TopPreheatEndDays, defaults.TopPreheatStartDays, defaults.TopPreheatEndDays)
	config.TopCoreStartDays, config.TopCoreEndDays = clampRange(config.TopCoreStartDays, config.TopCoreEndDays, defaults.TopCoreStartDays, defaults.TopCoreEndDays)
	config.TopLateStartDays, config.TopLateEndDays = clampRange(config.TopLateStartDays, config.TopLateEndDays, defaults.TopLateStartDays, defaults.TopLateEndDays)
	config.TopInvalidAfterDays = clampInt(defaultIfZeroInt(config.TopInvalidAfterDays, defaults.TopInvalidAfterDays), 1, 1200)
	config.BottomPreheatStartDays, config.BottomPreheatEndDays = clampRange(config.BottomPreheatStartDays, config.BottomPreheatEndDays, defaults.BottomPreheatStartDays, defaults.BottomPreheatEndDays)
	config.BottomCoreStartDays, config.BottomCoreEndDays = clampRange(config.BottomCoreStartDays, config.BottomCoreEndDays, defaults.BottomCoreStartDays, defaults.BottomCoreEndDays)
	config.BottomLateStartDays, config.BottomLateEndDays = clampRange(config.BottomLateStartDays, config.BottomLateEndDays, defaults.BottomLateStartDays, defaults.BottomLateEndDays)
	config.BottomInvalidAfterDays = clampInt(defaultIfZeroInt(config.BottomInvalidAfterDays, defaults.BottomInvalidAfterDays), 1, 900)
	config.PreHalvingWideStartDays, config.PreHalvingWideEndDays = clampRange(config.PreHalvingWideStartDays, config.PreHalvingWideEndDays, defaults.PreHalvingWideStartDays, defaults.PreHalvingWideEndDays)
	config.PreHalvingCoreStartDays, config.PreHalvingCoreEndDays = clampRange(config.PreHalvingCoreStartDays, config.PreHalvingCoreEndDays, defaults.PreHalvingCoreStartDays, defaults.PreHalvingCoreEndDays)
	config.VolFloor = clampFloat(defaultIfZeroFloat(config.VolFloor, defaults.VolFloor), 0.0001, 0.20)
	config.SMA20D = clampInt(defaultIfZeroInt(config.SMA20D, defaults.SMA20D), 2, 80)
	config.SMA50D = clampInt(defaultIfZeroInt(config.SMA50D, defaults.SMA50D), 5, 150)
	config.SMA100D = clampInt(defaultIfZeroInt(config.SMA100D, defaults.SMA100D), 20, 260)
	config.SMA200D = clampInt(defaultIfZeroInt(config.SMA200D, defaults.SMA200D), 50, 420)
	config.SMA20W = clampInt(defaultIfZeroInt(config.SMA20W, defaults.SMA20W), 30, 260)
	config.SMA50W = clampInt(defaultIfZeroInt(config.SMA50W, defaults.SMA50W), 100, 500)
	config.ATR14D = clampInt(defaultIfZeroInt(config.ATR14D, defaults.ATR14D), 2, 60)
	config.ATR30D = clampInt(defaultIfZeroInt(config.ATR30D, defaults.ATR30D), 5, 120)
	config.MACDFast = clampInt(defaultIfZeroInt(config.MACDFast, defaults.MACDFast), 2, 60)
	config.MACDSlow = clampInt(defaultIfZeroInt(config.MACDSlow, defaults.MACDSlow), config.MACDFast+1, 120)
	config.MACDSignal = clampInt(defaultIfZeroInt(config.MACDSignal, defaults.MACDSignal), 2, 60)
	clampScoreWeights(&config, defaults)
	config.RuleWeight = clampFloat(defaultIfZeroFloat(config.RuleWeight, defaults.RuleWeight), 0, 1)
	config.TCNWeight = clampFloat(config.TCNWeight, 0, 1)
	config.PatchTSTWeight = clampFloat(config.PatchTSTWeight, 0, 1)
	config.MaxModelDisagreement = clampFloat(defaultIfZeroFloat(config.MaxModelDisagreement, defaults.MaxModelDisagreement), 0, 100)
	config.LowConfidenceMultiplier = clampFloat(defaultIfZeroFloat(config.LowConfidenceMultiplier, defaults.LowConfidenceMultiplier), 0, 1)
	config.MinModelConfidence = clampFloat(defaultIfZeroFloat(config.MinModelConfidence, defaults.MinModelConfidence), 0, 1)
	config.InitialPosition = clampFloat(defaultIfZeroFloat(config.InitialPosition, defaults.InitialPosition), 0, 1)
	config.CorePosition = clampFloat(defaultIfZeroFloat(config.CorePosition, defaults.CorePosition), 0, 1)
	config.MaxPosition = clampFloat(defaultIfZeroFloat(config.MaxPosition, defaults.MaxPosition), 0, 1)
	config.MinCash = clampFloat(defaultIfZeroFloat(config.MinCash, defaults.MinCash), 0, 0.95)
	config.MaxLeftSidePosition = clampFloat(defaultIfZeroFloat(config.MaxLeftSidePosition, defaults.MaxLeftSidePosition), 0, 1)
	config.MaxRightSidePosition = clampFloat(defaultIfZeroFloat(config.MaxRightSidePosition, defaults.MaxRightSidePosition), 0, 1)
	config.BuyTier1Threshold = clampFloat(defaultIfZeroFloat(config.BuyTier1Threshold, defaults.BuyTier1Threshold), 0, 100)
	config.BuyTier2Threshold = clampFloat(defaultIfZeroFloat(config.BuyTier2Threshold, defaults.BuyTier2Threshold), config.BuyTier1Threshold, 100)
	config.BuyTier3Threshold = clampFloat(defaultIfZeroFloat(config.BuyTier3Threshold, defaults.BuyTier3Threshold), config.BuyTier2Threshold, 100)
	config.BuyTier0Cap = clampFloat(defaultIfZeroFloat(config.BuyTier0Cap, defaults.BuyTier0Cap), 0, 1)
	config.BuyTier1Cap = clampFloat(defaultIfZeroFloat(config.BuyTier1Cap, defaults.BuyTier1Cap), 0, 1)
	config.BuyTier2Cap = clampFloat(defaultIfZeroFloat(config.BuyTier2Cap, defaults.BuyTier2Cap), 0, 1)
	config.BuyTier3Cap = clampFloat(defaultIfZeroFloat(config.BuyTier3Cap, defaults.BuyTier3Cap), 0, 1)
	config.SellReduceThreshold = clampFloat(defaultIfZeroFloat(config.SellReduceThreshold, defaults.SellReduceThreshold), 0, 100)
	config.DrawdownPauseThreshold = clampFloat(defaultIfZeroFloat(config.DrawdownPauseThreshold, defaults.DrawdownPauseThreshold), 0, 100)
	config.MaxTrendBadPosition = clampFloat(defaultIfZeroFloat(config.MaxTrendBadPosition, defaults.MaxTrendBadPosition), 0, 1)
	config.MaxOutsideBottomWindow = clampFloat(defaultIfZeroFloat(config.MaxOutsideBottomWindow, defaults.MaxOutsideBottomWindow), 0, 1)
	config.RebalanceBand = clampFloat(defaultIfZeroFloat(config.RebalanceBand, defaults.RebalanceBand), 0.001, 0.50)
	config.MaxWeightStep = clampFloat(defaultIfZeroFloat(config.MaxWeightStep, defaults.MaxWeightStep), 0.01, 1)
	if config.CorePosition > config.InitialPosition {
		config.CorePosition = config.InitialPosition
	}
	maxByCash := 1 - config.MinCash
	if config.MaxPosition > maxByCash {
		config.MaxPosition = maxByCash
	}
	config.BuyTier0Cap = minFloat(config.BuyTier0Cap, config.MaxPosition)
	config.BuyTier1Cap = minFloat(maxFloat(config.BuyTier1Cap, config.BuyTier0Cap), config.MaxPosition)
	config.BuyTier2Cap = minFloat(maxFloat(config.BuyTier2Cap, config.BuyTier1Cap), config.MaxPosition)
	config.BuyTier3Cap = minFloat(maxFloat(config.BuyTier3Cap, config.BuyTier2Cap), config.MaxPosition)
	config.MaxLeftSidePosition = minFloat(config.MaxLeftSidePosition, config.MaxPosition)
	config.MaxRightSidePosition = minFloat(maxFloat(config.MaxRightSidePosition, config.MaxLeftSidePosition), config.MaxPosition)
	if config.RebalanceBand > config.MaxWeightStep {
		config.RebalanceBand = config.MaxWeightStep
	}
	return config
}

func clampScoreWeights(config *Config, defaults Config) {
	config.BottomPreheatBuyScore = clampScore(defaultIfZeroFloat(config.BottomPreheatBuyScore, defaults.BottomPreheatBuyScore))
	config.BottomCoreBuyScore = clampScore(defaultIfZeroFloat(config.BottomCoreBuyScore, defaults.BottomCoreBuyScore))
	config.Drawdown50BuyScore = clampScore(defaultIfZeroFloat(config.Drawdown50BuyScore, defaults.Drawdown50BuyScore))
	config.Drawdown60BuyScore = clampScore(defaultIfZeroFloat(config.Drawdown60BuyScore, defaults.Drawdown60BuyScore))
	config.Drawdown70BuyScore = clampScore(defaultIfZeroFloat(config.Drawdown70BuyScore, defaults.Drawdown70BuyScore))
	config.CrossSMA200BuyScore = clampScore(defaultIfZeroFloat(config.CrossSMA200BuyScore, defaults.CrossSMA200BuyScore))
	config.CrossSMA20WBuyScore = clampScore(defaultIfZeroFloat(config.CrossSMA20WBuyScore, defaults.CrossSMA20WBuyScore))
	config.MomentumRecoveryBuyScore = clampScore(defaultIfZeroFloat(config.MomentumRecoveryBuyScore, defaults.MomentumRecoveryBuyScore))
	config.VolCoolingBuyScore = clampScore(defaultIfZeroFloat(config.VolCoolingBuyScore, defaults.VolCoolingBuyScore))
	config.Rebound20BuyScore = clampScore(defaultIfZeroFloat(config.Rebound20BuyScore, defaults.Rebound20BuyScore))
	config.Rebound30BuyScore = clampScore(defaultIfZeroFloat(config.Rebound30BuyScore, defaults.Rebound30BuyScore))
	config.BreakSMA200BuyPenalty = clampScore(defaultIfZeroFloat(config.BreakSMA200BuyPenalty, defaults.BreakSMA200BuyPenalty))
	config.BreakSMA20WBuyPenalty = clampScore(defaultIfZeroFloat(config.BreakSMA20WBuyPenalty, defaults.BreakSMA20WBuyPenalty))
	config.NewLowBuyPenalty = clampScore(defaultIfZeroFloat(config.NewLowBuyPenalty, defaults.NewLowBuyPenalty))
	config.HighRiskBuyPenalty = clampScore(defaultIfZeroFloat(config.HighRiskBuyPenalty, defaults.HighRiskBuyPenalty))
	config.ExpiredWindowBuyPenalty = clampScore(defaultIfZeroFloat(config.ExpiredWindowBuyPenalty, defaults.ExpiredWindowBuyPenalty))
	config.TopPreheatSellScore = clampScore(defaultIfZeroFloat(config.TopPreheatSellScore, defaults.TopPreheatSellScore))
	config.TopCoreSellScore = clampScore(defaultIfZeroFloat(config.TopCoreSellScore, defaults.TopCoreSellScore))
	config.TopLateExtendedScore = clampScore(defaultIfZeroFloat(config.TopLateExtendedScore, defaults.TopLateExtendedScore))
	config.SMA200Extension1 = clampFloat(defaultIfZeroFloat(config.SMA200Extension1, defaults.SMA200Extension1), 0, 5)
	config.SMA200Extension2 = clampFloat(defaultIfZeroFloat(config.SMA200Extension2, defaults.SMA200Extension2), config.SMA200Extension1, 6)
	config.SMA200Extension1Score = clampScore(defaultIfZeroFloat(config.SMA200Extension1Score, defaults.SMA200Extension1Score))
	config.SMA200Extension2Score = clampScore(defaultIfZeroFloat(config.SMA200Extension2Score, defaults.SMA200Extension2Score))
	config.ExtremeReturn90D = clampFloat(defaultIfZeroFloat(config.ExtremeReturn90D, defaults.ExtremeReturn90D), 0, 5)
	config.ExtremeReturn180D = clampFloat(defaultIfZeroFloat(config.ExtremeReturn180D, defaults.ExtremeReturn180D), 0, 8)
	config.ExtremeReturnSellScore = clampScore(defaultIfZeroFloat(config.ExtremeReturnSellScore, defaults.ExtremeReturnSellScore))
	config.BreakSMA20WSellScore = clampScore(defaultIfZeroFloat(config.BreakSMA20WSellScore, defaults.BreakSMA20WSellScore))
	config.BreakSMA50WSellScore = clampScore(defaultIfZeroFloat(config.BreakSMA50WSellScore, defaults.BreakSMA50WSellScore))
	config.ATHDrawdown20SellScore = clampScore(defaultIfZeroFloat(config.ATHDrawdown20SellScore, defaults.ATHDrawdown20SellScore))
	config.ATHDrawdown30SellScore = clampScore(defaultIfZeroFloat(config.ATHDrawdown30SellScore, defaults.ATHDrawdown30SellScore))
	config.ConstructiveTrendCredit = clampScore(defaultIfZeroFloat(config.ConstructiveTrendCredit, defaults.ConstructiveTrendCredit))
	config.NoDrawdownTrendCredit = clampScore(defaultIfZeroFloat(config.NoDrawdownTrendCredit, defaults.NoDrawdownTrendCredit))
}

func dateMS(year int, month time.Month, day int) int64 {
	return time.Date(year, month, day, 0, 0, 0, 0, time.UTC).UnixMilli()
}

func clampScore(value float64) float64 {
	return clampFloat(value, 0, 100)
}

func clampRange(start, end, defaultStart, defaultEnd int) (int, int) {
	start = defaultIfZeroInt(start, defaultStart)
	end = defaultIfZeroInt(end, defaultEnd)
	start = clampInt(start, 0, 2000)
	end = clampInt(end, start, 2000)
	return start, end
}

func clampInt(v, min, max int) int {
	if v < min {
		return min
	}
	if v > max {
		return max
	}
	return v
}

func clampFloat(v, min, max float64) float64 {
	return quant.ClipFloat64(v, min, max)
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

func minFloat(a, b float64) float64 {
	if a < b {
		return a
	}
	return b
}

func maxFloat(a, b float64) float64 {
	if a > b {
		return a
	}
	return b
}
