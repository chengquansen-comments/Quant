export type StrategyCatalogItem = {
  strategyID: string
  title: string
  description: string
  color: string
  exchange: string
  pairs: string[]
  supportsEvolution: boolean
}

export const strategyCatalog: Record<string, StrategyCatalogItem> = {
  'sigbalance-btc-spot': {
    strategyID: 'sigbalance-btc-spot',
    title: '动态均衡策略',
    description: '围绕长期积累与活跃仓位调节构建，目标是在长期持有基础上提升资金利用效率。',
    color: '#2dd4bf',
    exchange: 'Bitget Spot',
    pairs: ['BTCUSDT'],
    supportsEvolution: true,
  },
  'hkipo-subscription': {
    strategyID: 'hkipo-subscription',
    title: '港股打新模型',
    description: '基于获配率、首日收益、融资成本与破发尾部风险的打新期望值评分模型。',
    color: '#f59e0b',
    exchange: 'HKEX IPO',
    pairs: ['HKD IPO'],
    supportsEvolution: false,
  },
}

export function getCatalogItem(strategyID?: string) {
  if (!strategyID) {
    return null
  }
  return strategyCatalog[strategyID] ?? null
}
