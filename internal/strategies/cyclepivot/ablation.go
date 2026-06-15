package cyclepivot

type AblationPreset struct {
	Name   string `json:"name"`
	Params Params `json:"params"`
}

func AblationPresets() []AblationPreset {
	return []AblationPreset{
		{Name: "cyclepivot_legacy", Params: presetParams(func(config Config) Config {
			config.Mode = ModeLegacy
			return config
		})},
		{Name: "adaptive_default", Params: presetParams(func(config Config) Config {
			config.Mode = ModeAdaptive
			return config
		})},
		{Name: "adaptive_conservative", Params: presetParams(func(config Config) Config {
			config.Mode = ModeAdaptive
			config.TopWatchSellPct = 0.05
			config.CandidateTopSellPct = 0.10
			config.RunnerPositionMinBeforeTop = 0.35
			config.ConfirmedTopScoreThreshold = 70
			return config
		})},
		{Name: "adaptive_balanced", Params: presetParams(func(config Config) Config {
			config.Mode = ModeAdaptive
			config.TopWatchSellPct = 0.03
			config.CandidateTopSellPct = 0.07
			config.RunnerPositionMinBeforeTop = 0.40
			config.ConfirmedTopScoreThreshold = 75
			config.ReclaimReentryPct = 0.40
			config.ReclaimBuybackPct = 0.40
			return config
		})},
		{Name: "adaptive_runner_heavy", Params: presetParams(func(config Config) Config {
			config.Mode = ModeAdaptive
			config.TopWatchSellPct = 0.02
			config.CandidateTopSellPct = 0.05
			config.RunnerPositionMinBeforeTop = 0.45
			config.ConfirmedTopScoreThreshold = 75
			config.ReclaimReentryPct = 0.50
			config.ReclaimBuybackPct = 0.50
			return config
		})},
		{Name: "adaptive_reclaim_aggressive", Params: presetParams(func(config Config) Config {
			config.Mode = ModeAdaptive
			config.ReclaimReentryPct = 0.60
			config.ReclaimBuybackPct = 0.60
			config.ReclaimRequiredHoldBars = 1
			config.WeeklyCloseNewATHStrongReset = true
			config.FailedReclaimLookbackWeeks = 2
			return config
		})},
		{Name: "adaptive_low_turnover", Params: presetParams(func(config Config) Config {
			config.Mode = ModeAdaptive
			config.MinRebalanceDelta = 0.05
			config.StateChangeCooldownBars = 5
			config.SameDirectionTradeCooldownBars = 7
			config.TopWatchSellPct = 0.03
			config.CandidateTopSellPct = 0.07
			return config
		})},
		{Name: "adaptive_low_turnover_v1", Params: presetParams(func(config Config) Config {
			config.Mode = ModeAdaptive
			config.MinRebalanceDelta = 0.05
			config.StateChangeCooldownBars = 5
			config.SameDirectionTradeCooldownBars = 7
			return config
		})},
		{Name: "adaptive_low_turnover_v2", Params: presetParams(func(config Config) Config {
			config.Mode = ModeAdaptive
			config.MinRebalanceDelta = 0.07
			config.StateChangeCooldownBars = 7
			config.SameDirectionTradeCooldownBars = 10
			return config
		})},
		{Name: "legacy_confirmed_risk_overlay", Params: presetParams(func(config Config) Config {
			config.Mode = ModeLegacyOverlay
			config.LegacyOverlayMode = LegacyOverlayConfirmedRisk
			return config
		})},
		{Name: "legacy_soft_top_overlay", Params: presetParams(func(config Config) Config {
			config.Mode = ModeLegacyOverlay
			config.LegacyOverlayMode = LegacyOverlaySoftTop
			return config
		})},
		{Name: "legacy_bottom_throttle_overlay", Params: presetParams(func(config Config) Config {
			config.Mode = ModeLegacyOverlay
			config.LegacyOverlayMode = LegacyOverlayBottomThrottle
			return config
		})},
		{Name: "legacy_low_turnover_overlay", Params: presetParams(func(config Config) Config {
			config.Mode = ModeLegacyOverlay
			config.LegacyOverlayMode = LegacyOverlayLowTurnover
			config.MinRebalanceDelta = 0.07
			config.StateChangeCooldownBars = 7
			config.SameDirectionTradeCooldownBars = 10
			return config
		})},
		{Name: "legacy_low_turnover_sell_bypass", Params: presetParams(func(config Config) Config {
			config.Mode = ModeLegacyOverlay
			config.LegacyOverlayMode = LegacyOverlayLowTurnoverSellBypass
			config.MinRebalanceDelta = 0.07
			config.StateChangeCooldownBars = 7
			config.SameDirectionTradeCooldownBars = 10
			return config
		})},
		{Name: "legacy_low_turnover_risk_bypass", Params: presetParams(func(config Config) Config {
			config.Mode = ModeLegacyOverlay
			config.LegacyOverlayMode = LegacyOverlayLowTurnoverRiskBypass
			config.MinRebalanceDelta = 0.07
			config.StateChangeCooldownBars = 7
			config.SameDirectionTradeCooldownBars = 10
			return config
		})},
		{Name: "legacy_low_turnover_drawdown_guard", Params: presetParams(func(config Config) Config {
			config.Mode = ModeLegacyOverlay
			config.LegacyOverlayMode = LegacyOverlayLowTurnoverDrawdownGuard
			config.MinRebalanceDelta = 0.07
			config.StateChangeCooldownBars = 7
			config.SameDirectionTradeCooldownBars = 10
			return config
		})},
		{Name: "legacy_low_turnover_hybrid", Params: presetParams(func(config Config) Config {
			config.Mode = ModeLegacyOverlay
			config.LegacyOverlayMode = LegacyOverlayLowTurnoverHybrid
			config.MinRebalanceDelta = 0.07
			config.StateChangeCooldownBars = 7
			config.SameDirectionTradeCooldownBars = 10
			return config
		})},
		{Name: "adaptive_low_turnover_bottom_only", Params: presetParams(func(config Config) Config {
			config.Mode = ModeAdaptive
			config.MinRebalanceDelta = 0.05
			config.BottomWatchRebalanceCooldown = 10
			config.BottomReclaimRebalanceCooldown = 7
			return config
		})},
	}
}

func presetParams(apply func(Config) Config) Params {
	params := DefaultParams()
	params.Config = ClampConfig(apply(params.Config))
	return params
}
