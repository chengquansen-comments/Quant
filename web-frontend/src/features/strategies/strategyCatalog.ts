import type { Template } from '../../shared/services/dashboard'

export type StrategyCatalogItem = {
  strategyID: string
  title: string
  description: string
  color: string
  exchange: string
  pairs: string[]
  dataIntervals: string[]
  supportsEvolution: boolean
  configKey?: string
}

export const strategyCatalog: Record<string, StrategyCatalogItem> = {
  'sigbalance-btc-spot': {
    strategyID: 'sigbalance-btc-spot',
    title: '\u52a8\u6001\u5747\u8861\u7b56\u7565',
    description:
      'Long-term accumulation with active floating-position rebalancing to improve capital efficiency.',
    color: '#2dd4bf',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'cyclesig-btc-spot': {
    strategyID: 'cyclesig-btc-spot',
    title: '\u56db\u5e74\u5468\u671f\u5747\u8861',
    description:
      'Adds four-year cycle phase controls to SigBalance accumulation, defense, and release behavior.',
    color: '#a3e635',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'cyclesig-donchian-btc-spot': {
    strategyID: 'cyclesig-donchian-btc-spot',
    title: '\u5468\u671f\u7a81\u7834\u5747\u8861',
    description:
      'Combines cycle-aware SigBalance accumulation with cycle-adjusted Donchian breakout participation.',
    color: '#f43f5e',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'cyclebreak-btc-spot': {
    strategyID: 'cyclebreak-btc-spot',
    title: '\u56db\u5e74\u5468\u671f\u7a81\u7834',
    description:
      'Strong timing BTC spot template with wide cycle windows, breakout adds, runner locks, and hard breakdown exits.',
    color: '#eab308',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'cycleguard-btc-spot': {
    strategyID: 'cycleguard-btc-spot',
    title: '\u56db\u5e74\u9876\u5e95\u5b88\u536b',
    description:
      'Four-year cycle top/bottom template with staged bottom attempts, staged top escapes, breakout adds, and cycle-failure dampening.',
    color: '#f59e0b',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'cyclepivot-btc-spot': {
    strategyID: 'cyclepivot-btc-spot',
    title: '\u56db\u5e74\u9876\u5e95\u8f6e\u52a8',
    description:
      'Four-year cycle pivot template focused on bottom retries, top escape retries, core holding, and FloatBTC overlays.',
    color: '#facc15',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'pricecycleml-btc-spot': {
    strategyID: 'pricecycleml-btc-spot',
    title: '\u4ef7\u683c\u5468\u671f ML',
    description:
      'BTC spot price-cycle template with rule-only fallback and optional external TCN/PatchTST score inputs.',
    color: '#06b6d4',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
    configKey: 'pricecycleml_btc_spot_config',
  },
  'shorttcn-btc-spot': {
    strategyID: 'shorttcn-btc-spot',
    title: 'ShortTCN Research',
    description:
      'Research-only BTC OHLC short-horizon surrogate lab for 4h primary and 1h shadow analysis.',
    color: '#22c55e',
    exchange: 'Bitget Spot Research',
    pairs: ['BTCUSDT'],
    dataIntervals: ['4h', '1h'],
    supportsEvolution: false,
  },
  'trendvol-btc-spot': {
    strategyID: 'trendvol-btc-spot',
    title: '\u8d8b\u52bf\u6ce2\u52a8\u7b56\u7565',
    description:
      'Maps medium-term trend strength and volatility budget into a BTC spot target weight.',
    color: '#38bdf8',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'cppi-tipp-btc-spot': {
    strategyID: 'cppi-tipp-btc-spot',
    title: 'CPPI/TIPP \u5730\u677f\u9884\u7b97',
    description:
      'Uses a floor-budget profile to control BTC exposure with a defensive cash buffer.',
    color: '#22c55e',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'donchian-vol-btc-spot': {
    strategyID: 'donchian-vol-btc-spot',
    title: 'Donchian \u7a81\u7834\u8282\u6d41',
    description:
      'Targets breakout participation while throttling exposure in high-volatility regimes.',
    color: '#0ea5e9',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'ema-regime-btc-spot': {
    strategyID: 'ema-regime-btc-spot',
    title: '\u53cc\u901f EMA \u4e09\u72b6\u6001',
    description:
      'Uses fast and slow EMA conditions to separate bullish, neutral, and defensive profiles.',
    color: '#6366f1',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'inventory-rebalance-btc-spot': {
    strategyID: 'inventory-rebalance-btc-spot',
    title: '\u5e93\u5b58\u504f\u7f6e\u518d\u5e73\u8861',
    description:
      'Anchors on a core BTC allocation and adjusts around inventory and price deviation.',
    color: '#14b8a6',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'dynamic-dca-va-btc-spot': {
    strategyID: 'dynamic-dca-va-btc-spot',
    title: '\u52a8\u6001 DCA/VA',
    description:
      'Adjusts capital deployment speed across cold, warm, and drawdown-sensitive conditions.',
    color: '#84cc16',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'drawdown-accum-btc-spot': {
    strategyID: 'drawdown-accum-btc-spot',
    title: '\u56de\u64a4\u654f\u611f\u52a0\u4ed3',
    description:
      'Raises target exposure in conservative layers when drawdown and oversold filters align.',
    color: '#f97316',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'kelly-lite-btc-spot': {
    strategyID: 'kelly-lite-btc-spot',
    title: '\u4fdd\u5b88 Kelly-Lite',
    description:
      'Applies conservative fractional-Kelly style sizing with strong caps and shrinkage.',
    color: '#ec4899',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    dataIntervals: ['1d'],
    supportsEvolution: true,
  },
  'hkipo-subscription': {
    strategyID: 'hkipo-subscription',
    title: '\u6e2f\u80a1\u6253\u65b0\u6a21\u578b',
    description:
      'Scores IPO subscription expected value using allocation, first-day return, cost, and tail risk.',
    color: '#f59e0b',
    exchange: 'HKEX IPO',
    pairs: ['HKD IPO'],
    dataIntervals: [],
    supportsEvolution: false,
  },
}

export function getCatalogItem(strategyID?: string) {
  if (!strategyID) {
    return null
  }
  return strategyCatalog[strategyID] ?? null
}

export function getTemplateCatalog(template?: Template | null): StrategyCatalogItem | null {
  if (!template) {
    return null
  }
  const fallback = getCatalogItem(template.strategy_id)
  const manifest = template.manifest
  return {
    strategyID: template.strategy_id,
    title: manifest?.title ?? fallback?.title ?? template.name,
    description: manifest?.description ?? fallback?.description ?? '',
    color: manifest?.color ?? fallback?.color ?? '#2dd4bf',
    exchange: manifest?.exchange ?? fallback?.exchange ?? (template.is_spot ? 'Spot' : 'Model'),
    pairs: manifest?.pairs?.length ? manifest.pairs : fallback?.pairs ?? (template.is_spot ? ['BTCUSDT'] : []),
    dataIntervals: manifest?.data_intervals?.length ? manifest.data_intervals : fallback?.dataIntervals ?? (template.is_spot ? ['1d'] : []),
    supportsEvolution: Boolean(manifest?.supports_evolution ?? fallback?.supportsEvolution),
    configKey: manifest?.config_key ?? fallback?.configKey,
  }
}
