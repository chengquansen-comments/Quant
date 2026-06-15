package ga

import (
	"context"
	"hash/fnv"
	"math/rand"

	"quantsaas/internal/adapters/backtest"
	"quantsaas/internal/quant"
	"quantsaas/internal/strategies/pricecycleml"
)

type PriceCycleMLEvolvable struct{}

func NewPriceCycleMLEvolvable() EvolvableStrategy {
	return PriceCycleMLEvolvable{}
}

func (PriceCycleMLEvolvable) StrategyID() string {
	return pricecycleml.StrategyID
}

type priceCycleMLIntGene struct {
	bounds quant.IntBounds
	get    func(pricecycleml.Config) int
	set    func(*pricecycleml.Config, int)
}

type priceCycleMLFloatGene struct {
	bounds quant.FloatBounds
	get    func(pricecycleml.Config) float64
	set    func(*pricecycleml.Config, float64)
}

var priceCycleMLIntGenes = []priceCycleMLIntGene{
	{quant.IntBounds{Min: 1350, Max: 1600}, func(c pricecycleml.Config) int { return c.AverageCycleDays }, func(c *pricecycleml.Config, v int) { c.AverageCycleDays = v }},
	{quant.IntBounds{Min: 220, Max: 380}, func(c pricecycleml.Config) int { return c.TopPreheatStartDays }, func(c *pricecycleml.Config, v int) { c.TopPreheatStartDays = v }},
	{quant.IntBounds{Min: 360, Max: 520}, func(c pricecycleml.Config) int { return c.TopPreheatEndDays }, func(c *pricecycleml.Config, v int) { c.TopPreheatEndDays = v }},
	{quant.IntBounds{Min: 420, Max: 560}, func(c pricecycleml.Config) int { return c.TopCoreStartDays }, func(c *pricecycleml.Config, v int) { c.TopCoreStartDays = v }},
	{quant.IntBounds{Min: 560, Max: 720}, func(c pricecycleml.Config) int { return c.TopCoreEndDays }, func(c *pricecycleml.Config, v int) { c.TopCoreEndDays = v }},
	{quant.IntBounds{Min: 620, Max: 780}, func(c pricecycleml.Config) int { return c.TopLateStartDays }, func(c *pricecycleml.Config, v int) { c.TopLateStartDays = v }},
	{quant.IntBounds{Min: 760, Max: 980}, func(c pricecycleml.Config) int { return c.TopLateEndDays }, func(c *pricecycleml.Config, v int) { c.TopLateEndDays = v }},
	{quant.IntBounds{Min: 800, Max: 1100}, func(c pricecycleml.Config) int { return c.TopInvalidAfterDays }, func(c *pricecycleml.Config, v int) { c.TopInvalidAfterDays = v }},
	{quant.IntBounds{Min: 180, Max: 320}, func(c pricecycleml.Config) int { return c.BottomPreheatStartDays }, func(c *pricecycleml.Config, v int) { c.BottomPreheatStartDays = v }},
	{quant.IntBounds{Min: 280, Max: 400}, func(c pricecycleml.Config) int { return c.BottomPreheatEndDays }, func(c *pricecycleml.Config, v int) { c.BottomPreheatEndDays = v }},
	{quant.IntBounds{Min: 280, Max: 430}, func(c pricecycleml.Config) int { return c.BottomCoreStartDays }, func(c *pricecycleml.Config, v int) { c.BottomCoreStartDays = v }},
	{quant.IntBounds{Min: 380, Max: 560}, func(c pricecycleml.Config) int { return c.BottomCoreEndDays }, func(c *pricecycleml.Config, v int) { c.BottomCoreEndDays = v }},
	{quant.IntBounds{Min: 420, Max: 600}, func(c pricecycleml.Config) int { return c.BottomLateStartDays }, func(c *pricecycleml.Config, v int) { c.BottomLateStartDays = v }},
	{quant.IntBounds{Min: 520, Max: 740}, func(c pricecycleml.Config) int { return c.BottomLateEndDays }, func(c *pricecycleml.Config, v int) { c.BottomLateEndDays = v }},
	{quant.IntBounds{Min: 560, Max: 880}, func(c pricecycleml.Config) int { return c.BottomInvalidAfterDays }, func(c *pricecycleml.Config, v int) { c.BottomInvalidAfterDays = v }},
	{quant.IntBounds{Min: 320, Max: 520}, func(c pricecycleml.Config) int { return c.PreHalvingWideStartDays }, func(c *pricecycleml.Config, v int) { c.PreHalvingWideStartDays = v }},
	{quant.IntBounds{Min: 560, Max: 760}, func(c pricecycleml.Config) int { return c.PreHalvingWideEndDays }, func(c *pricecycleml.Config, v int) { c.PreHalvingWideEndDays = v }},
	{quant.IntBounds{Min: 420, Max: 560}, func(c pricecycleml.Config) int { return c.PreHalvingCoreStartDays }, func(c *pricecycleml.Config, v int) { c.PreHalvingCoreStartDays = v }},
	{quant.IntBounds{Min: 520, Max: 660}, func(c pricecycleml.Config) int { return c.PreHalvingCoreEndDays }, func(c *pricecycleml.Config, v int) { c.PreHalvingCoreEndDays = v }},
	{quant.IntBounds{Min: 10, Max: 40}, func(c pricecycleml.Config) int { return c.SMA20D }, func(c *pricecycleml.Config, v int) { c.SMA20D = v }},
	{quant.IntBounds{Min: 30, Max: 90}, func(c pricecycleml.Config) int { return c.SMA50D }, func(c *pricecycleml.Config, v int) { c.SMA50D = v }},
	{quant.IntBounds{Min: 60, Max: 180}, func(c pricecycleml.Config) int { return c.SMA100D }, func(c *pricecycleml.Config, v int) { c.SMA100D = v }},
	{quant.IntBounds{Min: 120, Max: 300}, func(c pricecycleml.Config) int { return c.SMA200D }, func(c *pricecycleml.Config, v int) { c.SMA200D = v }},
	{quant.IntBounds{Min: 100, Max: 220}, func(c pricecycleml.Config) int { return c.SMA20W }, func(c *pricecycleml.Config, v int) { c.SMA20W = v }},
	{quant.IntBounds{Min: 260, Max: 450}, func(c pricecycleml.Config) int { return c.SMA50W }, func(c *pricecycleml.Config, v int) { c.SMA50W = v }},
	{quant.IntBounds{Min: 7, Max: 30}, func(c pricecycleml.Config) int { return c.ATR14D }, func(c *pricecycleml.Config, v int) { c.ATR14D = v }},
	{quant.IntBounds{Min: 14, Max: 60}, func(c pricecycleml.Config) int { return c.ATR30D }, func(c *pricecycleml.Config, v int) { c.ATR30D = v }},
	{quant.IntBounds{Min: 6, Max: 20}, func(c pricecycleml.Config) int { return c.MACDFast }, func(c *pricecycleml.Config, v int) { c.MACDFast = v }},
	{quant.IntBounds{Min: 20, Max: 45}, func(c pricecycleml.Config) int { return c.MACDSlow }, func(c *pricecycleml.Config, v int) { c.MACDSlow = v }},
	{quant.IntBounds{Min: 5, Max: 18}, func(c pricecycleml.Config) int { return c.MACDSignal }, func(c *pricecycleml.Config, v int) { c.MACDSignal = v }},
}

var priceCycleMLFloatGenes = []priceCycleMLFloatGene{
	{quant.FloatBounds{Min: 0.0005, Max: 0.0300}, func(c pricecycleml.Config) float64 { return c.VolFloor }, func(c *pricecycleml.Config, v float64) { c.VolFloor = v }},
	{quant.FloatBounds{Min: 4, Max: 24}, func(c pricecycleml.Config) float64 { return c.BottomPreheatBuyScore }, func(c *pricecycleml.Config, v float64) { c.BottomPreheatBuyScore = v }},
	{quant.FloatBounds{Min: 8, Max: 40}, func(c pricecycleml.Config) float64 { return c.BottomCoreBuyScore }, func(c *pricecycleml.Config, v float64) { c.BottomCoreBuyScore = v }},
	{quant.FloatBounds{Min: 2, Max: 20}, func(c pricecycleml.Config) float64 { return c.Drawdown50BuyScore }, func(c *pricecycleml.Config, v float64) { c.Drawdown50BuyScore = v }},
	{quant.FloatBounds{Min: 2, Max: 20}, func(c pricecycleml.Config) float64 { return c.Drawdown60BuyScore }, func(c *pricecycleml.Config, v float64) { c.Drawdown60BuyScore = v }},
	{quant.FloatBounds{Min: 2, Max: 20}, func(c pricecycleml.Config) float64 { return c.Drawdown70BuyScore }, func(c *pricecycleml.Config, v float64) { c.Drawdown70BuyScore = v }},
	{quant.FloatBounds{Min: 4, Max: 30}, func(c pricecycleml.Config) float64 { return c.CrossSMA200BuyScore }, func(c *pricecycleml.Config, v float64) { c.CrossSMA200BuyScore = v }},
	{quant.FloatBounds{Min: 2, Max: 24}, func(c pricecycleml.Config) float64 { return c.CrossSMA20WBuyScore }, func(c *pricecycleml.Config, v float64) { c.CrossSMA20WBuyScore = v }},
	{quant.FloatBounds{Min: 2, Max: 24}, func(c pricecycleml.Config) float64 { return c.MomentumRecoveryBuyScore }, func(c *pricecycleml.Config, v float64) { c.MomentumRecoveryBuyScore = v }},
	{quant.FloatBounds{Min: 0, Max: 16}, func(c pricecycleml.Config) float64 { return c.VolCoolingBuyScore }, func(c *pricecycleml.Config, v float64) { c.VolCoolingBuyScore = v }},
	{quant.FloatBounds{Min: 0, Max: 18}, func(c pricecycleml.Config) float64 { return c.Rebound20BuyScore }, func(c *pricecycleml.Config, v float64) { c.Rebound20BuyScore = v }},
	{quant.FloatBounds{Min: 0, Max: 18}, func(c pricecycleml.Config) float64 { return c.Rebound30BuyScore }, func(c *pricecycleml.Config, v float64) { c.Rebound30BuyScore = v }},
	{quant.FloatBounds{Min: 2, Max: 30}, func(c pricecycleml.Config) float64 { return c.BreakSMA200BuyPenalty }, func(c *pricecycleml.Config, v float64) { c.BreakSMA200BuyPenalty = v }},
	{quant.FloatBounds{Min: 0, Max: 24}, func(c pricecycleml.Config) float64 { return c.BreakSMA20WBuyPenalty }, func(c *pricecycleml.Config, v float64) { c.BreakSMA20WBuyPenalty = v }},
	{quant.FloatBounds{Min: 4, Max: 30}, func(c pricecycleml.Config) float64 { return c.NewLowBuyPenalty }, func(c *pricecycleml.Config, v float64) { c.NewLowBuyPenalty = v }},
	{quant.FloatBounds{Min: 8, Max: 40}, func(c pricecycleml.Config) float64 { return c.HighRiskBuyPenalty }, func(c *pricecycleml.Config, v float64) { c.HighRiskBuyPenalty = v }},
	{quant.FloatBounds{Min: 4, Max: 30}, func(c pricecycleml.Config) float64 { return c.ExpiredWindowBuyPenalty }, func(c *pricecycleml.Config, v float64) { c.ExpiredWindowBuyPenalty = v }},
	{quant.FloatBounds{Min: 4, Max: 24}, func(c pricecycleml.Config) float64 { return c.TopPreheatSellScore }, func(c *pricecycleml.Config, v float64) { c.TopPreheatSellScore = v }},
	{quant.FloatBounds{Min: 8, Max: 40}, func(c pricecycleml.Config) float64 { return c.TopCoreSellScore }, func(c *pricecycleml.Config, v float64) { c.TopCoreSellScore = v }},
	{quant.FloatBounds{Min: 0, Max: 24}, func(c pricecycleml.Config) float64 { return c.TopLateExtendedScore }, func(c *pricecycleml.Config, v float64) { c.TopLateExtendedScore = v }},
	{quant.FloatBounds{Min: 0.50, Max: 1.80}, func(c pricecycleml.Config) float64 { return c.SMA200Extension1 }, func(c *pricecycleml.Config, v float64) { c.SMA200Extension1 = v }},
	{quant.FloatBounds{Min: 1.00, Max: 3.00}, func(c pricecycleml.Config) float64 { return c.SMA200Extension2 }, func(c *pricecycleml.Config, v float64) { c.SMA200Extension2 = v }},
	{quant.FloatBounds{Min: 4, Max: 30}, func(c pricecycleml.Config) float64 { return c.SMA200Extension1Score }, func(c *pricecycleml.Config, v float64) { c.SMA200Extension1Score = v }},
	{quant.FloatBounds{Min: 4, Max: 30}, func(c pricecycleml.Config) float64 { return c.SMA200Extension2Score }, func(c *pricecycleml.Config, v float64) { c.SMA200Extension2Score = v }},
	{quant.FloatBounds{Min: 0.35, Max: 1.50}, func(c pricecycleml.Config) float64 { return c.ExtremeReturn90D }, func(c *pricecycleml.Config, v float64) { c.ExtremeReturn90D = v }},
	{quant.FloatBounds{Min: 0.60, Max: 2.50}, func(c pricecycleml.Config) float64 { return c.ExtremeReturn180D }, func(c *pricecycleml.Config, v float64) { c.ExtremeReturn180D = v }},
	{quant.FloatBounds{Min: 2, Max: 24}, func(c pricecycleml.Config) float64 { return c.ExtremeReturnSellScore }, func(c *pricecycleml.Config, v float64) { c.ExtremeReturnSellScore = v }},
	{quant.FloatBounds{Min: 4, Max: 30}, func(c pricecycleml.Config) float64 { return c.BreakSMA20WSellScore }, func(c *pricecycleml.Config, v float64) { c.BreakSMA20WSellScore = v }},
	{quant.FloatBounds{Min: 6, Max: 40}, func(c pricecycleml.Config) float64 { return c.BreakSMA50WSellScore }, func(c *pricecycleml.Config, v float64) { c.BreakSMA50WSellScore = v }},
	{quant.FloatBounds{Min: 0, Max: 24}, func(c pricecycleml.Config) float64 { return c.ATHDrawdown20SellScore }, func(c *pricecycleml.Config, v float64) { c.ATHDrawdown20SellScore = v }},
	{quant.FloatBounds{Min: 0, Max: 30}, func(c pricecycleml.Config) float64 { return c.ATHDrawdown30SellScore }, func(c *pricecycleml.Config, v float64) { c.ATHDrawdown30SellScore = v }},
	{quant.FloatBounds{Min: 0, Max: 24}, func(c pricecycleml.Config) float64 { return c.ConstructiveTrendCredit }, func(c *pricecycleml.Config, v float64) { c.ConstructiveTrendCredit = v }},
	{quant.FloatBounds{Min: 0, Max: 24}, func(c pricecycleml.Config) float64 { return c.NoDrawdownTrendCredit }, func(c *pricecycleml.Config, v float64) { c.NoDrawdownTrendCredit = v }},
	{quant.FloatBounds{Min: 0.10, Max: 0.50}, func(c pricecycleml.Config) float64 { return c.InitialPosition }, func(c *pricecycleml.Config, v float64) { c.InitialPosition = v }},
	{quant.FloatBounds{Min: 0.05, Max: 0.45}, func(c pricecycleml.Config) float64 { return c.CorePosition }, func(c *pricecycleml.Config, v float64) { c.CorePosition = v }},
	{quant.FloatBounds{Min: 0.25, Max: 0.85}, func(c pricecycleml.Config) float64 { return c.MaxPosition }, func(c *pricecycleml.Config, v float64) { c.MaxPosition = v }},
	{quant.FloatBounds{Min: 0.10, Max: 0.60}, func(c pricecycleml.Config) float64 { return c.MinCash }, func(c *pricecycleml.Config, v float64) { c.MinCash = v }},
	{quant.FloatBounds{Min: 0.20, Max: 0.70}, func(c pricecycleml.Config) float64 { return c.MaxLeftSidePosition }, func(c *pricecycleml.Config, v float64) { c.MaxLeftSidePosition = v }},
	{quant.FloatBounds{Min: 0.35, Max: 0.85}, func(c pricecycleml.Config) float64 { return c.MaxRightSidePosition }, func(c *pricecycleml.Config, v float64) { c.MaxRightSidePosition = v }},
	{quant.FloatBounds{Min: 25, Max: 55}, func(c pricecycleml.Config) float64 { return c.BuyTier1Threshold }, func(c *pricecycleml.Config, v float64) { c.BuyTier1Threshold = v }},
	{quant.FloatBounds{Min: 45, Max: 75}, func(c pricecycleml.Config) float64 { return c.BuyTier2Threshold }, func(c *pricecycleml.Config, v float64) { c.BuyTier2Threshold = v }},
	{quant.FloatBounds{Min: 60, Max: 90}, func(c pricecycleml.Config) float64 { return c.BuyTier3Threshold }, func(c *pricecycleml.Config, v float64) { c.BuyTier3Threshold = v }},
	{quant.FloatBounds{Min: 0.05, Max: 0.35}, func(c pricecycleml.Config) float64 { return c.BuyTier0Cap }, func(c *pricecycleml.Config, v float64) { c.BuyTier0Cap = v }},
	{quant.FloatBounds{Min: 0.15, Max: 0.50}, func(c pricecycleml.Config) float64 { return c.BuyTier1Cap }, func(c *pricecycleml.Config, v float64) { c.BuyTier1Cap = v }},
	{quant.FloatBounds{Min: 0.25, Max: 0.70}, func(c pricecycleml.Config) float64 { return c.BuyTier2Cap }, func(c *pricecycleml.Config, v float64) { c.BuyTier2Cap = v }},
	{quant.FloatBounds{Min: 0.35, Max: 0.85}, func(c pricecycleml.Config) float64 { return c.BuyTier3Cap }, func(c *pricecycleml.Config, v float64) { c.BuyTier3Cap = v }},
	{quant.FloatBounds{Min: 45, Max: 85}, func(c pricecycleml.Config) float64 { return c.SellReduceThreshold }, func(c *pricecycleml.Config, v float64) { c.SellReduceThreshold = v }},
	{quant.FloatBounds{Min: 55, Max: 90}, func(c pricecycleml.Config) float64 { return c.DrawdownPauseThreshold }, func(c *pricecycleml.Config, v float64) { c.DrawdownPauseThreshold = v }},
	{quant.FloatBounds{Min: 0.15, Max: 0.65}, func(c pricecycleml.Config) float64 { return c.MaxTrendBadPosition }, func(c *pricecycleml.Config, v float64) { c.MaxTrendBadPosition = v }},
	{quant.FloatBounds{Min: 0.20, Max: 0.75}, func(c pricecycleml.Config) float64 { return c.MaxOutsideBottomWindow }, func(c *pricecycleml.Config, v float64) { c.MaxOutsideBottomWindow = v }},
	{quant.FloatBounds{Min: 0.005, Max: 0.080}, func(c pricecycleml.Config) float64 { return c.RebalanceBand }, func(c *pricecycleml.Config, v float64) { c.RebalanceBand = v }},
	{quant.FloatBounds{Min: 0.050, Max: 0.450}, func(c pricecycleml.Config) float64 { return c.MaxWeightStep }, func(c *pricecycleml.Config, v float64) { c.MaxWeightStep = v }},
}

func (PriceCycleMLEvolvable) Sample(rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := pricecycleml.DefaultConfig()
	for _, gene := range priceCycleMLIntGenes {
		gene.set(&c, sampleInt(rng, gene.bounds))
	}
	for _, gene := range priceCycleMLFloatGenes {
		gene.set(&c, sampleFloat(rng, gene.bounds))
	}
	return clampPriceCycleMLGene(c)
}

func (PriceCycleMLEvolvable) Mutate(gene Gene, prob, scale float64, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	c := toPriceCycleMLConfig(gene)
	for _, gene := range priceCycleMLIntGenes {
		gene.set(&c, mutateInt(rng, gene.get(c), gene.bounds, prob, scale))
	}
	for _, gene := range priceCycleMLFloatGenes {
		gene.set(&c, mutateFloat(rng, gene.get(c), gene.bounds, prob, scale))
	}
	return clampPriceCycleMLGene(c)
}

func (PriceCycleMLEvolvable) Crossover(parentA, parentB Gene, rng *rand.Rand) Gene {
	rng = ensureRNG(rng)
	a := toPriceCycleMLConfig(parentA)
	b := toPriceCycleMLConfig(parentB)
	child := pricecycleml.DefaultConfig()
	for _, gene := range priceCycleMLIntGenes {
		gene.set(&child, pickInt(rng, gene.get(a), gene.get(b)))
	}
	for _, gene := range priceCycleMLFloatGenes {
		gene.set(&child, pickFloat(rng, gene.get(a), gene.get(b)))
	}
	return clampPriceCycleMLGene(child)
}

func (PriceCycleMLEvolvable) Fingerprint(gene Gene) string {
	c := toPriceCycleMLConfig(gene)
	hasher := fnv.New64a()
	for _, gene := range priceCycleMLIntGenes {
		writeInt(hasher, int64(gene.get(c)))
	}
	for _, gene := range priceCycleMLFloatGenes {
		writeQuantizedFloat(hasher, gene.get(c))
	}
	return hashString(hasher.Sum64())
}

func (e PriceCycleMLEvolvable) Evaluate(ctx context.Context, gene Gene, plan EvaluablePlan) (FitnessResult, error) {
	params := pricecycleml.Params{
		Config:     toPriceCycleMLConfig(gene),
		SpawnPoint: plan.Spawn,
	}
	fingerprint := e.Fingerprint(gene)
	return evaluatePlanWindows(ctx, e.StrategyID(), fingerprint, plan, func(ctx context.Context, window quant.CrucibleWindow, scratch *backtest.Scratch) (backtest.Metrics, error) {
		return backtest.RunPriceCycleMLWindowBacktest(ctx, window, params, plan.LotStep, plan.LotMin, scratch)
	})
}

func (PriceCycleMLEvolvable) DecodeElite(raw []byte) Gene {
	if len(raw) == 0 {
		return pricecycleml.DefaultConfig()
	}
	params, err := pricecycleml.DecodeParams(raw)
	if err != nil {
		return pricecycleml.DefaultConfig()
	}
	return clampPriceCycleMLGene(params.Config)
}

func (PriceCycleMLEvolvable) EncodeResult(gene Gene, spawn *quant.SpawnPoint) ([]byte, error) {
	params := pricecycleml.DefaultParams()
	params.Config = toPriceCycleMLConfig(gene)
	if spawn != nil {
		params.SpawnPoint = *spawn
	}
	return pricecycleml.EncodeParams(params)
}

func toPriceCycleMLConfig(gene Gene) pricecycleml.Config {
	c, ok := gene.(pricecycleml.Config)
	if !ok {
		return pricecycleml.DefaultConfig()
	}
	return clampPriceCycleMLGene(c)
}

func clampPriceCycleMLGene(c pricecycleml.Config) pricecycleml.Config {
	defaults := pricecycleml.DefaultConfig()
	c.HalvingDatesMS = append([]int64(nil), defaults.HalvingDatesMS...)
	c.EstimatedNextHalvingMS = defaults.EstimatedNextHalvingMS
	c.RuleWeight = defaults.RuleWeight
	c.TCNWeight = defaults.TCNWeight
	c.PatchTSTWeight = defaults.PatchTSTWeight
	c.MaxModelDisagreement = defaults.MaxModelDisagreement
	c.LowConfidenceMultiplier = defaults.LowConfidenceMultiplier
	c.MinModelConfidence = defaults.MinModelConfidence
	c = pricecycleml.ClampConfig(c)
	if c.TopInvalidAfterDays < c.TopLateEndDays {
		c.TopInvalidAfterDays = c.TopLateEndDays
	}
	if c.BottomInvalidAfterDays < c.BottomLateEndDays {
		c.BottomInvalidAfterDays = c.BottomLateEndDays
	}
	if c.PreHalvingCoreStartDays < c.PreHalvingWideStartDays {
		c.PreHalvingCoreStartDays = c.PreHalvingWideStartDays
	}
	if c.PreHalvingCoreEndDays > c.PreHalvingWideEndDays {
		c.PreHalvingCoreEndDays = c.PreHalvingWideEndDays
	}
	if c.PreHalvingCoreEndDays < c.PreHalvingCoreStartDays {
		c.PreHalvingCoreEndDays = c.PreHalvingCoreStartDays
	}
	return pricecycleml.ClampConfig(c)
}
