import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, RefreshCw } from 'lucide-react'

import { formatDateTime, formatMoney, formatPercent } from '../../shared/lib/format'
import {
  calibrateHKIPOModel,
  formatHKIPOModelDisplayID,
  getHKIPODatasetSummary,
  getHKIPOModelBundle,
  getHKIPOPredictions,
  runHKIPOBacktest,
  type HKIPOBacktestMetrics,
  type HKIPOCalibrationReport,
  type HKIPOModelBundle,
  type HKIPOPrediction,
  type HKIPOTradeOutcome,
} from '../../shared/services/hkipoResearch'
import { Card } from '../../shared/ui/Card'
import { HKIPONavTabs } from './HKIPONavTabs'

export function HKIPOResearchPage() {
  const queryClient = useQueryClient()
  const financingLeverage = 10
  const summaryQuery = useQuery({
    queryKey: ['hkipo-summary'],
    queryFn: () => getHKIPODatasetSummary({ limit: 5000 }),
  })
  const modelBundleQuery = useQuery({
    queryKey: ['hkipo-model-bundle'],
    queryFn: () => getHKIPOModelBundle(),
  })
  const predictionsQuery = useQuery({
    queryKey: ['hkipo-predictions', financingLeverage],
    queryFn: () => getHKIPOPredictions({ limit: 200, financing_leverage: financingLeverage }),
  })
  const backtestQuery = useQuery({
    queryKey: ['hkipo-backtest', financingLeverage],
    queryFn: () => runHKIPOBacktest({ starting_cash_hkd: 1_000_000, financing_leverage: financingLeverage }),
  })

  const predictions = useMemo(
    () =>
      [...(predictionsQuery.data?.predictions ?? [])].sort((a, b) => {
        if (b.decision_ms !== a.decision_ms) {
          return b.decision_ms - a.decision_ms
        }
        return b.score - a.score
      }),
    [predictionsQuery.data?.predictions],
  )

  const calibrateMutation = useMutation({
    mutationFn: () => calibrateHKIPOModel({ test_ratio: 0.25, ridge_lambda: 0.35 }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['hkipo-predictions'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-summary'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-model-bundle'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-model-components'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-backtest'] })
    },
  })

  const summary = summaryQuery.data
  const loading = summaryQuery.isLoading || predictionsQuery.isLoading || backtestQuery.isLoading || modelBundleQuery.isLoading || calibrateMutation.isPending
  const calibrationReport = calibrateMutation.data?.report ?? modelBundleQuery.data?.return.report

  return (
    <div className="space-y-4">
      <HKIPONavTabs />
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100">港股打新预测</h1>
          <div className="mt-2 text-sm text-slate-500">
            {summary?.from_decision_ms ? formatDateTime(summary.from_decision_ms).split(' ')[0] : '—'} 至{' '}
            {summary?.to_decision_ms ? formatDateTime(summary.to_decision_ms).split(' ')[0] : '—'}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            className="inline-flex items-center gap-2 rounded-full border border-white/8 bg-white/[0.03] px-4 py-2 text-sm font-medium text-slate-300 transition hover:border-[#2dd4bf]/20 hover:text-[#2dd4bf]"
            disabled={loading}
            onClick={() => {
              void summaryQuery.refetch()
              void predictionsQuery.refetch()
              void backtestQuery.refetch()
            }}
            type="button"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            刷新
          </button>
          <button
            className="inline-flex items-center gap-2 rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-[#5eead4] disabled:cursor-not-allowed disabled:opacity-60"
            disabled={loading || (summary?.count ?? 0) < 20}
            onClick={() => calibrateMutation.mutate()}
            type="button"
          >
            <RefreshCw className={`h-4 w-4 ${calibrateMutation.isPending ? 'animate-spin' : ''}`} />
            训练/校准模型
          </button>
        </div>
      </div>

      <ModelBundlePanel bundle={modelBundleQuery.data} />
      {calibrationReport ? <CalibrationPanel report={calibrationReport} /> : null}
      {backtestQuery.data ? <BacktestPanel metrics={backtestQuery.data} /> : null}
      {calibrateMutation.error ? (
        <Card className="border-rose-500/20 p-4 text-sm text-rose-300">{calibrateMutation.error.message}</Card>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Stat label="样本数" value={String(summary?.count ?? 0)} />
        <Stat label="首日均值" value={formatPercent(summary?.average_day1_return_pct ?? 0)} tone={(summary?.average_day1_return_pct ?? 0) >= 0 ? 'up' : 'down'} />
        <Stat label="首日胜率" value={formatPercent(summary?.day1_win_rate ?? 0)} />
        <Stat label="破发率" value={formatPercent(summary?.day1_break_rate ?? 0)} tone={(summary?.day1_break_rate ?? 0) > 0.25 ? 'down' : 'up'} />
      </div>

      <div className="grid gap-4 md:grid-cols-3 xl:grid-cols-4">
        <Coverage label="公开认购倍数" count={summary?.public_subscription_multiple_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="一手中签率" count={summary?.one_lot_success_rate_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="滚动新股情绪" count={summary?.recent_ipo_feature_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="短期情绪动量" count={summary?.recent_ipo_momentum_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="近期首日波动" count={summary?.recent_ipo_volatility_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="30天上市密度" count={summary?.recent_ipo_count_30d_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="发行/市值比例" count={summary?.offer_to_market_cap_count ?? 0} total={summary?.count ?? 0} />
      </div>

      <Card className="overflow-hidden">
        <div className="border-b border-white/6 px-5 py-4">
          <h2 className="text-lg font-semibold text-slate-100">预测列表</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-white/6">
            <thead className="bg-white/[0.02]">
              <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
                <th className="px-5 py-3 font-medium">代码</th>
                <th className="px-5 py-3 font-medium">名称</th>
                <th className="px-5 py-3 font-medium">行业</th>
                <th className="px-5 py-3 font-medium">上市日</th>
                <th className="px-5 py-3 text-right font-medium">发行价</th>
                <th className="px-5 py-3 text-right font-medium">每手</th>
                <th className="px-5 py-3 text-right font-medium">锁资天</th>
                <th className="px-5 py-3 text-right font-medium">发行规模</th>
                <th className="px-5 py-3 text-right font-medium">市值</th>
                <th className="px-5 py-3 text-right font-medium">发行/市值</th>
                <th className="px-5 py-3 text-right font-medium">公开发售</th>
                <th className="px-5 py-3 text-right font-medium">基石</th>
                <th className="px-5 py-3 text-right font-medium">申购额</th>
                <th className="px-5 py-3 text-right font-medium">手数</th>
                <th className="px-5 py-3 text-right font-medium">阶梯</th>
                <th className="px-5 py-3 text-right font-medium">方式</th>
                <th className="px-5 py-3 text-right font-medium">现金占用</th>
                <th className="px-5 py-3 text-right font-medium">中签率</th>
                <th className="px-5 py-3 text-right font-medium">一手率</th>
                <th className="px-5 py-3 text-right font-medium">公开倍数</th>
                <th className="px-5 py-3 text-right font-medium">孖展倍数</th>
                <th className="px-5 py-3 text-right font-medium">国际倍数</th>
                <th className="px-5 py-3 text-right font-medium">资金ROI</th>
                <th className="px-5 py-3 text-right font-medium">预期净额</th>
                <th className="px-5 py-3 text-right font-medium">首日预期</th>
                <th className="px-5 py-3 text-right font-medium">首周预期</th>
                <th className="px-5 py-3 text-right font-medium">亏损概率</th>
                <th className="px-5 py-3 text-right font-medium">评分</th>
                <th className="px-5 py-3 text-right font-medium">近期均值</th>
                <th className="px-5 py-3 text-right font-medium">近期胜率</th>
                <th className="px-5 py-3 text-right font-medium">近期破发</th>
                <th className="px-5 py-3 text-right font-medium">动量</th>
                <th className="px-5 py-3 text-right font-medium">波动</th>
                <th className="px-5 py-3 text-right font-medium">30日密度</th>
                <th className="px-5 py-3 text-right font-medium">收入增速</th>
                <th className="px-5 py-3 text-right font-medium">毛利率</th>
                <th className="px-5 py-3 text-right font-medium">净利率</th>
                <th className="px-5 py-3 text-right font-medium">保荐分</th>
                <th className="px-5 py-3 text-right font-medium">真实中签</th>
                <th className="px-5 py-3 text-right font-medium">真实首日</th>
                <th className="px-5 py-3 text-right font-medium">真实首周</th>
                <th className="px-5 py-3 text-right font-medium">实际成本</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/6">
              {predictions.map((item) => (
                <PredictionRow item={item} key={`${item.stock_code}-${item.decision_ms}`} />
              ))}
              {!loading && predictions.length === 0 ? (
                <tr>
                  <td className="px-5 py-8 text-center text-sm text-slate-500" colSpan={42}>
                    暂无样本
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function ModelBundlePanel({ bundle }: { bundle?: HKIPOModelBundle }) {
  const allocation = bundle?.allocation
  const subscription = bundle?.subscription
  const returnModel = bundle?.return
  const decision = bundle?.decision
  return (
    <Card className="p-5">
      <div className="flex flex-col gap-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">当前模型组合</h2>
          <div className="mt-1 text-sm text-slate-500">预测与回测默认使用四个 Champion 组件组合。</div>
        </div>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          <BundleChip label="中签" modelID={bundle?.allocation_model_id} displayID={allocation?.display_id} name={allocation?.name} activatedAt={allocation?.activated_at} />
          <BundleChip label="申购倍数" modelID={bundle?.subscription_model_id} displayID={subscription?.display_id} name={subscription?.name} activatedAt={subscription?.activated_at} />
          <BundleChip label="涨幅" modelID={bundle?.return_model_id} displayID={returnModel?.display_id} name={returnModel?.name} activatedAt={returnModel?.activated_at} />
          <BundleChip label="决策" modelID={bundle?.decision_model_id} displayID={decision?.display_id} name={decision?.name} activatedAt={decision?.activated_at} />
        </div>
      </div>
    </Card>
  )
}

function BundleChip({ label, modelID, name, activatedAt, displayID }: { label: string; modelID?: string; name?: string; activatedAt?: string; displayID?: string }) {
  return (
    <div className="rounded-lg border border-white/8 bg-white/[0.02] px-4 py-3">
      <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{label}</div>
      <div className="mt-2 font-mono text-sm text-slate-100">{formatHKIPOModelDisplayID(bundleLabelToModelType(label), modelID, displayID)}</div>
      <div className="mt-1 truncate text-sm text-slate-400">{name ?? 'Baseline'}</div>
      {activatedAt ? <div className="mt-2 text-xs text-slate-500">{formatDateTime(activatedAt)}</div> : null}
    </div>
  )
}

function bundleLabelToModelType(label: string) {
  switch (label) {
  case '中签':
    return 'allocation' as const
  case '涨幅':
    return 'return' as const
  case '决策':
    return 'decision' as const
  default:
    return undefined
  }
}

function BacktestPanel({ metrics }: { metrics: HKIPOBacktestMetrics }) {
  const [sortKey, setSortKey] = useState<BacktestSortKey>('decision_ms')
  const [sortDirection, setSortDirection] = useState<BacktestSortDirection>('desc')
  const tradeWinRate = metrics.subscribe_count > 0 ? metrics.win_count / metrics.subscribe_count : 0
  const annualizedReturn = backtestAnnualizedReturn(metrics)
  const settledCount = metrics.settled_count ?? metrics.subscribe_count
  const missingActualCount = metrics.missing_actual_allocation_count ?? 0
  const subscribedTrades = useMemo(
    () =>
      [...(metrics.trades ?? [])]
        .filter(isSubscribedBacktestTrade)
        .sort((left, right) => compareBacktestTrades(left, right, sortKey, sortDirection)),
    [metrics.trades, sortDirection, sortKey],
  )

  function toggleSort(nextKey: BacktestSortKey) {
    if (sortKey === nextKey) {
      setSortDirection((value) => (value === 'asc' ? 'desc' : 'asc'))
      return
    }
    setSortKey(nextKey)
    setSortDirection(nextKey === 'decision_ms' ? 'desc' : 'asc')
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-8">
        <Stat label="回测 ROI" value={formatPercent(metrics.roi)} tone={metrics.roi >= 0 ? 'up' : 'down'} />
        <Stat label="整体年化" value={formatPercent(annualizedReturn)} tone={annualizedReturn >= 0 ? 'up' : 'down'} />
        <Stat label="回测收益" value={`HK$ ${formatMoney(metrics.net_profit_hkd)}`} tone={metrics.net_profit_hkd >= 0 ? 'up' : 'down'} />
        <Stat label="最大回撤" value={formatPercent(metrics.max_drawdown)} tone={metrics.max_drawdown > 0.1 ? 'down' : 'neutral'} />
        <Stat label="申购次数" value={String(metrics.subscribe_count)} />
        <Stat label="官方结算" value={String(settledCount)} />
        <Stat label="预测补算" value={String(missingActualCount)} tone={missingActualCount > 0 ? 'down' : 'neutral'} />
        <Stat label="申购胜率" value={formatPercent(tradeWinRate)} />
      </div>

      <Card className="overflow-hidden">
        <div className="border-b border-white/6 px-5 py-4">
          <h2 className="text-lg font-semibold text-slate-100">回测明细</h2>
          <div className="mt-1 text-sm text-slate-500">仅展示模型实际决定申购的票，便于对照预测与结算结果。</div>
        </div>
        <div className="max-h-[70vh] overflow-auto">
          <table className="min-w-[1400px] divide-y divide-white/6">
            <thead className="bg-[#0f172a]">
              <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
                <SortableHeader
                  activeKey={sortKey}
                  className="sticky left-0 top-0 z-30 min-w-[132px] bg-[#0f172a] px-5 py-3 font-medium"
                  direction={sortDirection}
                  label="决策日"
                  onClick={() => toggleSort('decision_ms')}
                  sortKey="decision_ms"
                />
                <SortableHeader
                  activeKey={sortKey}
                  className="sticky top-0 z-20 min-w-[108px] bg-[#0f172a] px-5 py-3 font-medium"
                  direction={sortDirection}
                  label="代码"
                  onClick={() => toggleSort('stock_code')}
                  sortKey="stock_code"
                />
                <SortableHeader activeKey={sortKey} align="right" className="sticky top-0 z-20 bg-[#0f172a] px-5 py-3 font-medium" direction={sortDirection} label="公开倍数" onClick={() => toggleSort('public_subscription_multiple')} sortKey="public_subscription_multiple" />
                <SortableHeader activeKey={sortKey} align="right" className="sticky top-0 z-20 bg-[#0f172a] px-5 py-3 font-medium" direction={sortDirection} label="手数" onClick={() => toggleSort('application_lots')} sortKey="application_lots" />
                <SortableHeader activeKey={sortKey} align="right" className="sticky top-0 z-20 bg-[#0f172a] px-5 py-3 font-medium" direction={sortDirection} label="申购额" onClick={() => toggleSort('application_amount_hkd')} sortKey="application_amount_hkd" />
                <SortableHeader activeKey={sortKey} align="right" className="sticky top-0 z-20 bg-[#0f172a] px-5 py-3 font-medium" direction={sortDirection} label="预测获配" onClick={() => toggleSort('predicted_allocation_rate')} sortKey="predicted_allocation_rate" />
                <SortableHeader activeKey={sortKey} align="right" className="sticky top-0 z-20 bg-[#0f172a] px-5 py-3 font-medium" direction={sortDirection} label="实际获配" onClick={() => toggleSort('actual_allocation_rate')} sortKey="actual_allocation_rate" />
                <SortableHeader activeKey={sortKey} align="right" className="sticky top-0 z-20 bg-[#0f172a] px-5 py-3 font-medium" direction={sortDirection} label="预测中签额" onClick={() => toggleSort('predicted_allocated_hkd')} sortKey="predicted_allocated_hkd" />
                <SortableHeader activeKey={sortKey} align="right" className="sticky top-0 z-20 bg-[#0f172a] px-5 py-3 font-medium" direction={sortDirection} label="实际中签额" onClick={() => toggleSort('allocated_hkd')} sortKey="allocated_hkd" />
                <SortableHeader activeKey={sortKey} align="right" className="sticky top-0 z-20 bg-[#0f172a] px-5 py-3 font-medium" direction={sortDirection} label="预测首日" onClick={() => toggleSort('predicted_day1_return_pct')} sortKey="predicted_day1_return_pct" />
                <SortableHeader activeKey={sortKey} align="right" className="sticky top-0 z-20 bg-[#0f172a] px-5 py-3 font-medium" direction={sortDirection} label="实际首日" onClick={() => toggleSort('actual_exit_return_pct')} sortKey="actual_exit_return_pct" />
                <SortableHeader activeKey={sortKey} align="right" className="sticky top-0 z-20 bg-[#0f172a] px-5 py-3 font-medium" direction={sortDirection} label="预期净额" onClick={() => toggleSort('expected_net_hkd')} sortKey="expected_net_hkd" />
                <SortableHeader activeKey={sortKey} align="right" className="sticky top-0 z-20 bg-[#0f172a] px-5 py-3 font-medium" direction={sortDirection} label="实际收益" onClick={() => toggleSort('realized_pnl_hkd')} sortKey="realized_pnl_hkd" />
              </tr>
            </thead>
            <tbody className="divide-y divide-white/6">
              {subscribedTrades.map((trade, index) => (
                <tr className="group text-sm text-slate-300 transition hover:bg-white/[0.025]" key={`${trade.decision_ms}-${trade.stock_code}-${index}`}>
                  <td className="sticky left-0 z-10 bg-[#020617] px-5 py-3 text-slate-400 group-hover:bg-[#0b1425]">{formatDateTime(trade.decision_ms).split(' ')[0]}</td>
                  <td className="px-5 py-3 font-mono text-slate-100">{trade.stock_code}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{formatMultiple(trade.public_subscription_multiple)}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{trade.application_lots ? `${formatMoney(trade.application_lots)} 手` : '—'}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{trade.application_amount_hkd ? `HK$ ${formatMoney(trade.application_amount_hkd)}` : '—'}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{formatOptionalPercent(trade.predicted_allocation_rate)}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">
                    <div>{formatOptionalPercent(trade.actual_allocation_rate)}</div>
                    <div className="mt-1 text-[11px] text-slate-500">{allocationSourceLabel(trade.actual_allocation_source)}</div>
                  </td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{trade.predicted_allocated_hkd ? `HK$ ${formatMoney(trade.predicted_allocated_hkd)}` : '—'}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{trade.allocated_hkd ? `HK$ ${formatMoney(trade.allocated_hkd)}` : '—'}</td>
                  <td className="px-5 py-3 text-right">
                    {trade.predicted_day1_return_pct == null ? <span className="text-slate-500">—</span> : <ReturnValue value={trade.predicted_day1_return_pct} />}
                  </td>
                  <td className="px-5 py-3 text-right">{trade.settled ? <ReturnValue value={trade.actual_exit_return_pct ?? 0} /> : <span className="text-slate-500">—</span>}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">HK$ {formatMoney(trade.expected_net_hkd)}</td>
                  <td className={`px-5 py-3 text-right font-mono ${trade.realized_pnl_hkd >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
                    {trade.settled ? `HK$ ${formatMoney(trade.realized_pnl_hkd)}` : <span className="text-slate-500">未结算</span>}
                  </td>
                </tr>
              ))}
              {subscribedTrades.length === 0 ? (
                <tr>
                  <td className="px-5 py-8 text-center text-sm text-slate-500" colSpan={13}>
                    暂无申购记录
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function isSubscribedBacktestTrade(trade: HKIPOTradeOutcome) {
  const action = (trade.action ?? '').toUpperCase()
  return action === 'SUBSCRIBE' || (action === '' && (trade.application_amount_hkd ?? 0) > 0)
}

function backtestAnnualizedReturn(metrics: HKIPOBacktestMetrics) {
  if (metrics.annualized_return_pct != null) {
    return metrics.annualized_return_pct
  }
  if (metrics.annualized_return != null) {
    return metrics.annualized_return
  }
  const dates = (metrics.trades ?? [])
    .map((trade) => trade.decision_ms)
    .filter((value) => Number.isFinite(value) && value > 0)
  if (dates.length < 2) {
    return metrics.roi
  }
  const fromMS = Math.min(...dates)
  const toMS = Math.max(...dates)
  const years = (toMS - fromMS) / (365 * 24 * 60 * 60 * 1000)
  if (years <= 0) {
    return metrics.roi
  }
  if (metrics.roi <= -1) {
    return -1
  }
  return Math.pow(1 + metrics.roi, 1 / years) - 1
}

type BacktestSortKey =
  | 'decision_ms'
  | 'stock_code'
  | 'public_subscription_multiple'
  | 'application_lots'
  | 'application_amount_hkd'
  | 'predicted_allocation_rate'
  | 'actual_allocation_rate'
  | 'predicted_allocated_hkd'
  | 'allocated_hkd'
  | 'predicted_day1_return_pct'
  | 'actual_exit_return_pct'
  | 'expected_net_hkd'
  | 'realized_pnl_hkd'

type BacktestSortDirection = 'asc' | 'desc'

function SortableHeader({
  activeKey,
  align = 'left',
  className,
  direction,
  label,
  onClick,
  sortKey,
}: {
  activeKey: BacktestSortKey
  align?: 'left' | 'right'
  className?: string
  direction: BacktestSortDirection
  label: string
  onClick: () => void
  sortKey: BacktestSortKey
}) {
  const active = activeKey === sortKey
  return (
    <th className={className}>
      <button
        className={`inline-flex w-full items-center gap-1.5 ${align === 'right' ? 'justify-end text-right' : 'justify-start text-left'} transition hover:text-slate-200`}
        onClick={onClick}
        type="button"
      >
        <span>{label}</span>
        {active ? (
          direction === 'asc' ? <ArrowUp className="h-3.5 w-3.5" /> : <ArrowDown className="h-3.5 w-3.5" />
        ) : (
          <span className="text-[10px] text-slate-600">↕</span>
        )}
      </button>
    </th>
  )
}

function compareBacktestTrades(
  left: HKIPOTradeOutcome,
  right: HKIPOTradeOutcome,
  sortKey: BacktestSortKey,
  sortDirection: BacktestSortDirection,
) {
  const leftValue = backtestTradeSortValue(left, sortKey)
  const rightValue = backtestTradeSortValue(right, sortKey)
  if (leftValue === rightValue) {
    return 0
  }
  const result = leftValue > rightValue ? 1 : -1
  return sortDirection === 'asc' ? result : -result
}

function backtestTradeSortValue(trade: HKIPOTradeOutcome, sortKey: BacktestSortKey) {
  switch (sortKey) {
  case 'stock_code':
    return trade.stock_code ?? ''
  case 'public_subscription_multiple':
    return trade.public_subscription_multiple ?? Number.NEGATIVE_INFINITY
  case 'application_lots':
    return trade.application_lots ?? Number.NEGATIVE_INFINITY
  case 'application_amount_hkd':
    return trade.application_amount_hkd ?? Number.NEGATIVE_INFINITY
  case 'predicted_allocation_rate':
    return trade.predicted_allocation_rate ?? Number.NEGATIVE_INFINITY
  case 'actual_allocation_rate':
    return trade.actual_allocation_rate ?? Number.NEGATIVE_INFINITY
  case 'predicted_allocated_hkd':
    return trade.predicted_allocated_hkd ?? Number.NEGATIVE_INFINITY
  case 'allocated_hkd':
    return trade.allocated_hkd ?? Number.NEGATIVE_INFINITY
  case 'predicted_day1_return_pct':
    return trade.predicted_day1_return_pct ?? Number.NEGATIVE_INFINITY
  case 'actual_exit_return_pct':
    return trade.actual_exit_return_pct ?? Number.NEGATIVE_INFINITY
  case 'expected_net_hkd':
    return trade.expected_net_hkd
  case 'realized_pnl_hkd':
    return trade.realized_pnl_hkd
  case 'decision_ms':
  default:
    return trade.decision_ms
  }
}

function CalibrationPanel({ report }: { report: HKIPOCalibrationReport }) {
  return (
    <Card className="p-5">
      <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">校准结果</h2>
          <div className="mt-1 text-sm text-slate-500">
            {report.model_kind ?? 'ridge_v1'}，训练样本 {report.train_count}，留出测试 {report.test_count}
          </div>
        </div>
        <div className="grid gap-3 sm:grid-cols-5 xl:grid-cols-7">
          <MiniMetric label="特征数" value={String(report.feature_count ?? 0)} />
          <MiniMetric label="测试方向" value={formatPercent(report.test_direction_rate)} />
          <MiniMetric label="测试 RMSE" value={formatPercent(report.test_rmse)} />
          <MiniMetric label="基线 RMSE" value={formatPercent(report.baseline_rmse)} />
          <MiniMetric label="破发 AUC" value={report.break_auc.toFixed(3)} />
          <MiniMetric label="收益斜率" value={(report.return_calibration_slope ?? 1).toFixed(2)} />
          <MiniMetric label="P05/P95" value={`${formatPercent(report.return_residual_p05 ?? -0.18)} / ${formatPercent(report.return_residual_p95 ?? 0.25)}`} />
        </div>
      </div>
    </Card>
  )
}

function MiniMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] px-3 py-2">
      <div className="text-[11px] uppercase tracking-[0.18em] text-slate-500">{label}</div>
      <div className="mt-1 font-mono text-sm text-slate-100">{value}</div>
    </div>
  )
}

function PredictionRow({ item }: { item: HKIPOPrediction }) {
  return (
    <tr className="text-sm text-slate-300 transition hover:bg-white/[0.025]">
      <td className="px-5 py-4 font-mono text-slate-100">{item.stock_code}</td>
      <td className="max-w-[320px] truncate px-5 py-4 text-slate-200">{item.name ?? '—'}</td>
      <td className="max-w-[180px] truncate px-5 py-4 text-slate-400">{item.industry ?? '—'}</td>
      <td className="px-5 py-4 text-slate-400">{formatDateTime(item.listing_ms).split(' ')[0]}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">HK$ {formatMoney(item.offer_price_hkd ?? 0)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{item.board_lot_size?.toLocaleString() ?? '—'}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{item.days_locked || '—'}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatCompactHKD(item.offer_size_hkd)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatCompactHKD(item.market_cap_hkd)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.offer_to_market_cap_pct)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.public_offer_pct)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.cornerstone_pct)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">HK$ {formatMoney(item.application_amount_hkd ?? 0)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{item.application_lots ? `${formatMoney(item.application_lots)} 手` : '—'}</td>
      <td className="px-5 py-4 text-right text-xs">
        <span className={`rounded-full border px-2 py-1 ${item.has_lot_tiers ? 'border-emerald-500/20 bg-emerald-500/10 text-emerald-300' : 'border-amber-500/20 bg-amber-500/10 text-amber-300'}`}>
          {item.has_lot_tiers ? `${item.application_tier_count ?? 0}档` : '未接入'}
        </span>
      </td>
      <td className="px-5 py-4 text-right text-xs">
        <span className={`rounded-full border px-2 py-1 ${item.execution_mode === 'cash' ? 'border-sky-500/20 bg-sky-500/10 text-sky-300' : 'border-violet-500/20 bg-violet-500/10 text-violet-300'}`}>
          {item.execution_mode === 'cash' ? '现金' : '融资'}
        </span>
      </td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">HK$ {formatMoney(item.cash_required_hkd ?? 0)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatPercent(item.allocation_rate)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.one_lot_success_rate)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatMultiple(item.public_subscription_multiple)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatMultiple(item.margin_subscription_multiple)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatMultiple(item.international_subscription_multiple)}</td>
      <td className="px-5 py-4 text-right">
        <ReturnValue value={item.expected_cash_roi} />
      </td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">HK$ {formatMoney(item.expected_net_hkd)}</td>
	      <td className="px-5 py-4 text-right">
	        <ReturnStack expected={item.expected_day1_return_pct} ranking={item.return_ranking_return_pct} />
	      </td>
      <td className="px-5 py-4 text-right">
        <ReturnValue value={item.expected_week1_return_pct} />
      </td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatPercent(item.loss_probability)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{item.score.toFixed(3)}</td>
      <td className="px-5 py-4 text-right"><ReturnValue value={item.recent_ipo_avg_return ?? 0} /></td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.recent_ipo_win_rate)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.recent_ipo_break_rate)}</td>
      <td className="px-5 py-4 text-right"><ReturnValue value={item.recent_ipo_momentum ?? 0} /></td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.recent_ipo_return_volatility)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalNumber(item.recent_ipo_count_30d)}</td>
      <td className="px-5 py-4 text-right"><ReturnValue value={item.revenue_growth ?? 0} /></td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.gross_margin)}</td>
      <td className="px-5 py-4 text-right"><ReturnValue value={item.net_margin ?? 0} /></td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalNumber(item.sponsor_score)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.actual_allocation_rate)}</td>
      <td className="px-5 py-4 text-right">
        <ReturnValue value={item.actual_day1_return_pct ?? 0} />
      </td>
      <td className="px-5 py-4 text-right">
        <ReturnValue value={item.actual_week1_return_pct ?? 0} />
      </td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.actual_cost_pct)}</td>
    </tr>
  )
}

function Stat({ label, value, tone = 'neutral' }: { label: string; value: string; tone?: 'neutral' | 'up' | 'down' }) {
  const valueClass = tone === 'up' ? 'text-emerald-300' : tone === 'down' ? 'text-rose-300' : 'text-slate-100'
  return (
    <Card className="p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <div className={`mt-2 font-mono text-xl ${valueClass}`}>{value}</div>
    </Card>
  )
}

function Coverage({ label, count, total }: { label: string; count: number; total: number }) {
  const pct = total > 0 ? count / total : 0
  return (
    <Card className="p-4">
      <div className="flex items-center justify-between gap-4">
        <div className="text-sm font-medium text-slate-200">{label}</div>
        <div className="font-mono text-sm text-slate-400">
          {formatMoney(count)} / {formatMoney(total)}
        </div>
      </div>
      <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/[0.04]">
        <div className="h-full rounded-full bg-[#2dd4bf]" style={{ width: `${Math.min(100, Math.max(0, pct * 100))}%` }} />
      </div>
    </Card>
  )
}

function ReturnValue({ value }: { value: number }) {
	const positive = value >= 0
	const Icon = positive ? ArrowUp : ArrowDown
	return (
    <span className={`inline-flex items-center justify-end gap-1 font-mono ${positive ? 'text-emerald-300' : 'text-rose-300'}`}>
      <Icon className="h-3.5 w-3.5" />
      {formatPercent(value)}
    </span>
	)
}

function ReturnStack({ expected, ranking }: { expected: number; ranking?: number }) {
	return (
		<div className="flex flex-col items-end gap-1">
			<ReturnValue value={expected} />
			{ranking !== undefined ? (
				<div className="text-[11px] text-slate-500">
					排序 <ReturnValue value={ranking} />
				</div>
			) : null}
		</div>
	)
}

function formatOptionalPercent(value?: number) {
  return value === undefined || value === 0 ? '—' : formatPercent(value)
}

function formatOptionalNumber(value?: number) {
  return value === undefined || value === 0 ? '—' : formatMoney(value)
}

function formatMultiple(value?: number) {
  return value === undefined || value === 0 ? '—' : `${formatMoney(value)}x`
}

function allocationSourceLabel(source?: string) {
  switch (source) {
    case 'official_allotment_ladder':
      return '官方分档'
    case 'event_actual_allocation_rate':
      return '事件真实率'
    case 'model_estimated_allocation_rate':
      return '预测补算'
    default:
      return source || '—'
  }
}

function formatCompactHKD(value?: number) {
  if (!value) {
    return '—'
  }
  if (Math.abs(value) >= 1_000_000_000) {
    return `HK$ ${(value / 1_000_000_000).toFixed(2)}B`
  }
  if (Math.abs(value) >= 1_000_000) {
    return `HK$ ${(value / 1_000_000).toFixed(2)}M`
  }
  return `HK$ ${formatMoney(value)}`
}
