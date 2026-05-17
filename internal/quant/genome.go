package quant

type Chromosome struct {
	MicroReservePct           float64 `json:"micro_reserve_pct"`
	Beta                      float64 `json:"beta"`
	Gamma                     float64 `json:"gamma"`
	SigmaFloor                float64 `json:"sigma_floor"`
	SignalWeightMeanRev       float64 `json:"signal_w_meanrev"`
	SignalWeightTrend         float64 `json:"signal_w_trend"`
	SignalWeightAccel         float64 `json:"signal_w_accel"`
	MicroDeltaWeightThreshold float64 `json:"micro_delta_weight_threshold"`
	MicroVolRatioThreshold    float64 `json:"micro_vol_ratio_threshold"`
	MacroBaseOrderPct         float64 `json:"macro_base_order_pct"`
	MacroDiscountZ            float64 `json:"macro_discount_z"`
	MacroBearOrderBoost       float64 `json:"macro_bear_order_boost"`
	MacroPanicOrderBoost      float64 `json:"macro_panic_order_boost"`
	MacroCadenceDays          int     `json:"macro_cadence_days"`
	MacroMaxIdleDays          int     `json:"macro_max_idle_days"`
	ReleaseMinAgeDays         int     `json:"release_min_age_days"`
	ReleaseSoftCapPct         float64 `json:"release_soft_cap_pct"`
	ReleaseHardCapPct         float64 `json:"release_hard_cap_pct"`
	ReleaseProfitZ            float64 `json:"release_profit_z"`
}

type FloatBounds struct {
	Min float64
	Max float64
}

type IntBounds struct {
	Min int
	Max int
}

type ChromosomeHardBounds struct {
	MicroReservePct           FloatBounds
	Beta                      FloatBounds
	Gamma                     FloatBounds
	SigmaFloor                FloatBounds
	SignalWeightMeanRev       FloatBounds
	SignalWeightTrend         FloatBounds
	SignalWeightAccel         FloatBounds
	MicroDeltaWeightThreshold FloatBounds
	MicroVolRatioThreshold    FloatBounds
	MacroBaseOrderPct         FloatBounds
	MacroDiscountZ            FloatBounds
	MacroBearOrderBoost       FloatBounds
	MacroPanicOrderBoost      FloatBounds
	MacroCadenceDays          IntBounds
	MacroMaxIdleDays          IntBounds
	ReleaseMinAgeDays         IntBounds
	ReleaseSoftCapPct         FloatBounds
	ReleaseHardCapPct         FloatBounds
	ReleaseProfitZ            FloatBounds
}

var HardBounds = ChromosomeHardBounds{
	MicroReservePct:           FloatBounds{Min: 0.05, Max: 0.60},
	Beta:                      FloatBounds{Min: 0.30, Max: 8.00},
	Gamma:                     FloatBounds{Min: 0.00, Max: 4.00},
	SigmaFloor:                FloatBounds{Min: 0.001, Max: 0.150},
	SignalWeightMeanRev:       FloatBounds{Min: 0.00, Max: 3.00},
	SignalWeightTrend:         FloatBounds{Min: 0.00, Max: 3.00},
	SignalWeightAccel:         FloatBounds{Min: 0.00, Max: 3.00},
	MicroDeltaWeightThreshold: FloatBounds{Min: 0.005, Max: 0.200},
	MicroVolRatioThreshold:    FloatBounds{Min: 0.80, Max: 2.50},
	MacroBaseOrderPct:         FloatBounds{Min: 0.02, Max: 0.30},
	MacroDiscountZ:            FloatBounds{Min: 0.50, Max: 3.50},
	MacroBearOrderBoost:       FloatBounds{Min: 1.00, Max: 2.50},
	MacroPanicOrderBoost:      FloatBounds{Min: 1.00, Max: 3.00},
	MacroCadenceDays:          IntBounds{Min: 3, Max: 30},
	MacroMaxIdleDays:          IntBounds{Min: 7, Max: 60},
	ReleaseMinAgeDays:         IntBounds{Min: 7, Max: 365},
	ReleaseSoftCapPct:         FloatBounds{Min: 0.01, Max: 0.50},
	ReleaseHardCapPct:         FloatBounds{Min: 0.01, Max: 0.60},
	ReleaseProfitZ:            FloatBounds{Min: 0.20, Max: 3.50},
}

var DefaultSeedChromosome = Chromosome{
	MicroReservePct:           0.25,
	Beta:                      2.40,
	Gamma:                     1.20,
	SigmaFloor:                0.010,
	SignalWeightMeanRev:       1.40,
	SignalWeightTrend:         0.90,
	SignalWeightAccel:         0.70,
	MicroDeltaWeightThreshold: 0.030,
	MicroVolRatioThreshold:    1.15,
	MacroBaseOrderPct:         0.08,
	MacroDiscountZ:            1.25,
	MacroBearOrderBoost:       1.30,
	MacroPanicOrderBoost:      1.80,
	MacroCadenceDays:          7,
	MacroMaxIdleDays:          21,
	ReleaseMinAgeDays:         45,
	ReleaseSoftCapPct:         0.10,
	ReleaseHardCapPct:         0.25,
	ReleaseProfitZ:            1.10,
}

type SpawnPoint struct {
	Policy CapitalPolicy `json:"policy"`
	Risk   RiskBounds    `json:"risk"`
}

type CapitalPolicy struct {
	InitialCapitalUSDT float64 `json:"initial_capital_usdt"`
	MonthlyInjectUSDT  float64 `json:"monthly_inject_usdt"`
	ForceDeployPct     float64 `json:"force_deploy_pct"`
	ColdSealedBTC      float64 `json:"cold_sealed_btc"`
}

type RiskBounds struct {
	TakerFeeRate       float64 `json:"taker_fee_rate"`
	GlobalStopDrawdown float64 `json:"global_stop_drawdown"`
	MinOrderUSDT       float64 `json:"min_order_usdt"`
}

func ClampChromosome(c Chromosome) Chromosome {
	c.MicroReservePct = ClipFloat64(c.MicroReservePct, HardBounds.MicroReservePct.Min, HardBounds.MicroReservePct.Max)
	c.Beta = ClipFloat64(c.Beta, HardBounds.Beta.Min, HardBounds.Beta.Max)
	c.Gamma = ClipFloat64(c.Gamma, HardBounds.Gamma.Min, HardBounds.Gamma.Max)
	c.SigmaFloor = ClipFloat64(c.SigmaFloor, HardBounds.SigmaFloor.Min, HardBounds.SigmaFloor.Max)
	c.SignalWeightMeanRev = ClipFloat64(c.SignalWeightMeanRev, HardBounds.SignalWeightMeanRev.Min, HardBounds.SignalWeightMeanRev.Max)
	c.SignalWeightTrend = ClipFloat64(c.SignalWeightTrend, HardBounds.SignalWeightTrend.Min, HardBounds.SignalWeightTrend.Max)
	c.SignalWeightAccel = ClipFloat64(c.SignalWeightAccel, HardBounds.SignalWeightAccel.Min, HardBounds.SignalWeightAccel.Max)
	c.MicroDeltaWeightThreshold = ClipFloat64(c.MicroDeltaWeightThreshold, HardBounds.MicroDeltaWeightThreshold.Min, HardBounds.MicroDeltaWeightThreshold.Max)
	c.MicroVolRatioThreshold = ClipFloat64(c.MicroVolRatioThreshold, HardBounds.MicroVolRatioThreshold.Min, HardBounds.MicroVolRatioThreshold.Max)
	c.MacroBaseOrderPct = ClipFloat64(c.MacroBaseOrderPct, HardBounds.MacroBaseOrderPct.Min, HardBounds.MacroBaseOrderPct.Max)
	c.MacroDiscountZ = ClipFloat64(c.MacroDiscountZ, HardBounds.MacroDiscountZ.Min, HardBounds.MacroDiscountZ.Max)
	c.MacroBearOrderBoost = ClipFloat64(c.MacroBearOrderBoost, HardBounds.MacroBearOrderBoost.Min, HardBounds.MacroBearOrderBoost.Max)
	c.MacroPanicOrderBoost = ClipFloat64(c.MacroPanicOrderBoost, HardBounds.MacroPanicOrderBoost.Min, HardBounds.MacroPanicOrderBoost.Max)
	c.MacroCadenceDays = clampInt(c.MacroCadenceDays, HardBounds.MacroCadenceDays.Min, HardBounds.MacroCadenceDays.Max)
	c.MacroMaxIdleDays = clampInt(c.MacroMaxIdleDays, HardBounds.MacroMaxIdleDays.Min, HardBounds.MacroMaxIdleDays.Max)
	c.ReleaseMinAgeDays = clampInt(c.ReleaseMinAgeDays, HardBounds.ReleaseMinAgeDays.Min, HardBounds.ReleaseMinAgeDays.Max)
	c.ReleaseSoftCapPct = ClipFloat64(c.ReleaseSoftCapPct, HardBounds.ReleaseSoftCapPct.Min, HardBounds.ReleaseSoftCapPct.Max)
	c.ReleaseHardCapPct = ClipFloat64(c.ReleaseHardCapPct, HardBounds.ReleaseHardCapPct.Min, HardBounds.ReleaseHardCapPct.Max)
	c.ReleaseProfitZ = ClipFloat64(c.ReleaseProfitZ, HardBounds.ReleaseProfitZ.Min, HardBounds.ReleaseProfitZ.Max)

	if c.MacroMaxIdleDays < c.MacroCadenceDays {
		c.MacroMaxIdleDays = c.MacroCadenceDays
	}
	if c.MacroBearOrderBoost < 1 {
		c.MacroBearOrderBoost = 1
	}
	if c.MacroPanicOrderBoost < c.MacroBearOrderBoost {
		c.MacroPanicOrderBoost = c.MacroBearOrderBoost
	}
	if c.ReleaseHardCapPct < c.ReleaseSoftCapPct {
		c.ReleaseHardCapPct = c.ReleaseSoftCapPct
	}
	totalSignalWeight := c.SignalWeightMeanRev + c.SignalWeightTrend + c.SignalWeightAccel
	if totalSignalWeight < 0.30 {
		c.SignalWeightMeanRev += 0.30 - totalSignalWeight
		c.SignalWeightMeanRev = ClipFloat64(c.SignalWeightMeanRev, HardBounds.SignalWeightMeanRev.Min, HardBounds.SignalWeightMeanRev.Max)
	}
	if c.MicroReservePct+c.MacroBaseOrderPct > 0.85 {
		c.MacroBaseOrderPct = maxFloat64(HardBounds.MacroBaseOrderPct.Min, 0.85-c.MicroReservePct)
	}

	return c
}

func clampInt(v, lo, hi int) int {
	if lo > hi {
		lo, hi = hi, lo
	}
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}
