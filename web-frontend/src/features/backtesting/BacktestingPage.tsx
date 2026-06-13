import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query'
import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { Card } from '../../shared/ui/Card'
import { formatMoney, formatPercent } from '../../shared/lib/format'
import { isPreferenceRecord, loadPreference, savePreference } from '../../shared/lib/preferences'
import { createBacktest, getBacktest } from '../../shared/services/backtests'
import type { BacktestMetrics, CapitalFlow, RebalanceEvent, TradeIntent } from '../../shared/services/backtests'
import { getDashboard } from '../../shared/services/dashboard'
import { getGenomes } from '../../shared/services/evolution'
import { getInstances } from '../../shared/services/instances'

const DEFAULT_BACKTEST_YEARS = 4
const BACKTEST_YEAR_OPTIONS = [1, 4, 8, 12] as const
const BACKTEST_PREFERENCES_KEY = 'backtesting-page'
const INSTANCE_COMPARISON_INITIAL_CAPITAL_USDT = 10000
const INSTANCE_COMPARISON_COLORS = ['#38bdf8', '#a3e635', '#f97316', '#c084fc', '#f43f5e', '#22c55e', '#eab308', '#60a5fa']

type BacktestDateRange = {
  from: string
  to: string
}

type ChartView = 'account' | 'budget'
type BacktestMode = 'champion' | 'challenger' | 'json'

type BacktestPreferences = {
  chartView: ChartView
  customJSON: string
  genomeID: number
  instanceID: number
  mode: BacktestMode
  range: BacktestDateRange
}

type ChartPoint = {
  btc: number | null
  dca: number | null
  index: number
  strategy: number | null
  totalBtc: number | null
  totalStrategy: number | null
  x: number
  [key: string]: number | null
}

type InstanceComparisonSeries = {
  color: string
  key: string
  name: string
  points: ChartPoint[]
}

export function BacktestingPage() {
  const queryClient = useQueryClient()
  const [searchParams, setSearchParams] = useSearchParams()
  const [initialPreferences] = useState(() => loadPreference(BACKTEST_PREFERENCES_KEY, defaultBacktestPreferences(), normalizeBacktestPreferences))
  const [instanceID, setInstanceID] = useState<number>(() => Number(searchParams.get('instance') ?? 0) || initialPreferences.instanceID)
  const [backtestRange, setBacktestRange] = useState<BacktestDateRange>(() => parseBacktestDateRange(searchParams, initialPreferences.range))
  const [mode, setMode] = useState<BacktestMode>(initialPreferences.mode)
  const [genomeID, setGenomeID] = useState<number>(initialPreferences.genomeID)
  const [customJSON, setCustomJSON] = useState(initialPreferences.customJSON)
  const [activeRunID, setActiveRunID] = useState<string | null>(null)
  const [chartView, setChartView] = useState<ChartView>(initialPreferences.chartView)

  const dashboardQuery = useQuery({ queryKey: ['dashboard'], queryFn: getDashboard, refetchInterval: 60000 })
  const instancesQuery = useQuery({ queryKey: ['instances'], queryFn: getInstances })
  const currentInstances = useMemo(
    () => dashboardQuery.data?.instances ?? instancesQuery.data ?? [],
    [dashboardQuery.data?.instances, instancesQuery.data],
  )
  const selectedInstance = currentInstances.find((instance) => instance.id === instanceID) ?? null
  const selectedStrategyID = selectedInstance?.template?.strategy_id
  const genomesQuery = useQuery({
    queryKey: ['evolution-genomes', selectedStrategyID],
    queryFn: () => getGenomes(selectedStrategyID),
    enabled: Boolean(selectedStrategyID),
    refetchInterval: mode === 'challenger' ? 5000 : false,
  })
  const runQuery = useQuery({
    queryKey: ['backtest-run', activeRunID],
    queryFn: () => getBacktest(activeRunID!),
    enabled: Boolean(activeRunID),
    refetchInterval: (query) => (query.state.data?.status === 'running' ? 3000 : false),
  })

  const createMutation = useMutation({
    mutationFn: createBacktest,
    onSuccess: async (run) => {
      setActiveRunID(run.id)
      await queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      await queryClient.invalidateQueries({ queryKey: ['instances'] })
    },
  })

  useEffect(() => {
    if (!currentInstances.length || currentInstances.some((instance) => instance.id === instanceID)) {
      return
    }
    const firstID = currentInstances[0].id
    setInstanceID(firstID)
    setSearchParams(buildBacktestSearchParams(firstID, backtestRange), { replace: true })
  }, [backtestRange, currentInstances, instanceID, setSearchParams])

  useEffect(() => {
    savePreference(BACKTEST_PREFERENCES_KEY, {
      chartView,
      customJSON,
      genomeID,
      instanceID,
      mode,
      range: backtestRange,
    })
  }, [backtestRange, chartView, customJSON, genomeID, instanceID, mode])

  const selectableGenomes = useMemo(
    () =>
      (genomesQuery.data?.genomes ?? []).filter(
        (genome) => (genome.role === 'champion' || genome.role === 'challenger') && genome.strategy_id === selectedStrategyID,
      ),
    [genomesQuery.data?.genomes, selectedStrategyID],
  )
  const selectedGenome = selectableGenomes.find((genome) => genome.id === genomeID) ?? null
  const isBacktestRangeValid = isValidBacktestDateRange(backtestRange)
  const comparisonQueries = useQueries({
    queries: currentInstances.map((instance) => {
      const strategyID = instance.template?.strategy_id
      return {
        queryKey: [
          'backtest-instance-comparison',
          instance.id,
          strategyID,
          instance.symbol,
          instance.active_gene_id ?? 0,
          backtestRange.from,
          backtestRange.to,
          INSTANCE_COMPARISON_INITIAL_CAPITAL_USDT,
        ],
        queryFn: () =>
          createBacktest({
            instance_id: instance.id,
            from_ms: dateInputToStartMS(backtestRange.from),
            to_ms: dateInputToEndMS(backtestRange.to),
            use_champion: true,
            capital_policy: standardComparisonCapitalPolicy(),
          }),
        enabled: Boolean(strategyID && instance.symbol && isBacktestRangeValid),
        refetchOnWindowFocus: false,
        retry: false,
        staleTime: 5 * 60 * 1000,
      }
    }),
  })
  const metrics = runQuery.data?.result
  const hasTimeAxis = Boolean(metrics?.equity_timestamps?.length && metrics.equity_timestamps.length === metrics.equity_curve.length)
  const curveData = useMemo<ChartPoint[]>(() => {
    if (!metrics) {
      return []
    }
    const totalBudgetCurve = normalizedCurve(metrics.total_budget_curve, metrics.equity_curve.length) ?? deriveTotalBudgetCurve(metrics)
    const btcAllInCurve = normalizedCurve(metrics.btc_all_in_curve, metrics.equity_curve.length) ?? deriveBTCAllInCurve(metrics, totalBudgetCurve)
    return metrics.equity_curve.map((value, index) => {
        const timestamp = metrics.equity_timestamps?.[index]
        return {
          index,
          x: hasTimeAxis && timestamp ? timestamp : index,
          strategy: value,
          dca: metrics.dca_baseline.equity_curve?.[index] ?? null,
          btc: metrics.btc_price_curve?.[index] ?? null,
          totalStrategy: totalBudgetCurve?.[index] ?? null,
          totalBtc: btcAllInCurve?.[index] ?? null,
        }
      })
  }, [hasTimeAxis, metrics])
  const instanceComparisonSeries = useMemo<InstanceComparisonSeries[]>(
    () =>
      currentInstances
        .map((instance, index) => {
          const comparisonMetrics = comparisonQueries[index]?.data?.result
          const points = comparisonMetricsToChartPoints(comparisonMetrics, instanceComparisonSeriesKey(instance.id))
          if (!points.length) {
            return null
          }
          return {
            color: INSTANCE_COMPARISON_COLORS[index % INSTANCE_COMPARISON_COLORS.length],
            key: instanceComparisonSeriesKey(instance.id),
            name: instance.name,
            points,
          }
        })
        .filter((series): series is InstanceComparisonSeries => Boolean(series)),
    [currentInstances, comparisonQueries],
  )
  const instanceComparisonCurveData = useMemo(
    () => mergeInstanceComparisonChartData(instanceComparisonSeries),
    [instanceComparisonSeries],
  )
  const comparisonPendingCount = comparisonQueries.filter((query) => query.isPending).length
  const hasChartData = curveData.length > 0 || instanceComparisonCurveData.length > 0 || comparisonPendingCount > 0

  const monthlyReturns = useMemo(
    () => metrics?.monthly_returns ?? [],
    [metrics],
  )
  const rebalanceEvents = useMemo(
    () => metrics?.rebalance_events ?? [],
    [metrics],
  )
  const capitalFlows = useMemo(
    () => metrics?.capital_flows ?? [],
    [metrics],
  )
  const visibleCapitalFlows = useMemo(
    () => capitalFlows.slice(-120).reverse(),
    [capitalFlows],
  )
  const visibleRebalanceEvents = useMemo(
    () => rebalanceEvents.slice(-120).reverse(),
    [rebalanceEvents],
  )

  useEffect(() => {
    if (genomeID && !selectableGenomes.some((genome) => genome.id === genomeID)) {
      setGenomeID(0)
    }
  }, [genomeID, selectableGenomes])

  return (
    <div className="space-y-4">
      <Card className="p-6">
        <h1 className="text-2xl font-semibold text-slate-100">回测实验台</h1>
        <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <SelectCard
            label="实例"
            onChange={(value) => {
              const nextID = Number(value)
              setInstanceID(nextID)
              if (nextID) {
                setSearchParams(buildBacktestSearchParams(nextID, backtestRange))
              }
            }}
            options={currentInstances.map((instance) => ({ label: instance.name, value: String(instance.id) }))}
            value={instanceID ? String(instanceID) : ''}
          />
          <DateRangeInput
            range={backtestRange}
            onChange={(range) => {
              setBacktestRange(range)
              if (instanceID) {
                setSearchParams(buildBacktestSearchParams(instanceID, range))
              }
            }}
          />
          <SelectCard
            label="参数来源"
            onChange={(value) => setMode(normalizeBacktestMode(value, mode))}
            options={[
              { label: '使用当前最优参数', value: 'champion' },
              { label: '使用指定基因参数', value: 'challenger' },
              { label: '自定义 JSON', value: 'json' },
            ]}
            value={mode}
          />
          {mode === 'challenger' ? (
            <SelectCard
              label="基因参数"
              onChange={(value) => setGenomeID(Number(value))}
              options={selectableGenomes.map((genome) => ({
                label: `#${genome.id} · ${genome.role} · ${formatScore(genome.score_total)}`,
                value: String(genome.id),
              }))}
              value={genomeID ? String(genomeID) : ''}
            />
          ) : null}
        </div>
        {mode === 'json' ? (
          <textarea
            className="mt-4 h-48 w-full rounded-lg border border-white/6 bg-white/[0.02] p-4 font-mono text-sm text-slate-100 outline-none"
            onChange={(event) => setCustomJSON(event.target.value)}
            value={customJSON}
          />
        ) : null}
        <div className="mt-6">
          <button
            className="rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-60"
            disabled={createMutation.isPending || !selectedInstance || !isBacktestRangeValid || (mode === 'challenger' && !selectedGenome)}
            onClick={() => {
              createMutation.mutate({
                instance_id: selectedInstance?.id,
                from_ms: dateInputToStartMS(backtestRange.from),
                to_ms: dateInputToEndMS(backtestRange.to),
                use_champion: mode === 'champion',
                genome_id: mode === 'challenger' ? selectedGenome?.id : undefined,
                param_pack: mode === 'json' ? JSON.parse(customJSON) : undefined,
              })
            }}
            type="button"
          >
            开始回测
          </button>
          {createMutation.error ? (
            <div className="mt-3 rounded-lg border border-rose-500/20 bg-rose-500/10 px-3 py-2 text-sm text-rose-200">
              {formatBacktestRunError(createMutation.error)}
            </div>
          ) : null}
        </div>
      </Card>

      {metrics ? (
        <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <Stat label="总收益率" value={formatPercent(metrics.roi)} />
            <Stat label="终值资产" value={`${formatMoney(metrics.final_equity)} USDT`} />
            <Stat label="累计注入" value={`${formatMoney(metrics.total_injected)} USDT`} />
            <Stat label="最大回撤" value={formatPercent(metrics.max_drawdown)} />
          </div>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <Stat label="决策次数" value={String(metrics.decision_count)} />
            <Stat label="DCA 收益率" value={formatPercent(metrics.dca_baseline.roi)} />
            <Stat label="策略 Alpha" value={formatPercent(metrics.alpha_roi)} />
            <Stat label="DCA 最大回撤" value={formatPercent(metrics.dca_baseline.max_drawdown)} />
            <Stat label="回撤差值" value={formatPercent(metrics.drawdown_delta)} />
          </div>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <Stat label="月目标达标率" value={`${metrics.monthly_target_hit_count}/${metrics.month_count} · ${formatPercent(metrics.monthly_target_hit_rate)}`} />
            <Stat label="平均月收益" value={formatPercent(metrics.average_monthly_roi)} />
            <Stat label="最差月收益" value={formatPercent(metrics.worst_monthly_roi)} />
            <Stat label="连续亏损月" value={String(metrics.max_consecutive_losing_months)} />
          </div>
        </>
      ) : null}

      {hasChartData ? (
        <BacktestChart
          chartView={chartView}
          curveData={curveData}
          hasTimeAxis={hasTimeAxis}
          instanceComparisonCurveData={instanceComparisonCurveData}
          instanceComparisonPendingCount={comparisonPendingCount}
          instanceComparisonSeries={instanceComparisonSeries}
          setChartView={setChartView}
        />
      ) : null}

      {metrics ? (
        <>
          <Card className="p-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-lg font-semibold text-slate-100">资金注入明细</h3>
                <div className="mt-1 text-sm text-slate-500">共 {capitalFlows.length} 笔资金流，显示最近 {visibleCapitalFlows.length} 笔</div>
              </div>
            </div>
            {visibleCapitalFlows.length ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[760px] text-left text-sm">
                  <thead className="border-b border-white/8 text-xs uppercase tracking-[0.18em] text-slate-500">
                    <tr>
                      <th className="w-36 py-3 pr-4 font-medium whitespace-nowrap">时间</th>
                      <th className="py-3 pr-4 font-medium whitespace-nowrap">类型</th>
                      <th className="py-3 pr-4 font-medium whitespace-nowrap">本次注入</th>
                      <th className="py-3 pr-4 font-medium whitespace-nowrap">累计注入</th>
                      <th className="py-3 font-medium whitespace-nowrap">注入后现金</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/6">
                    {visibleCapitalFlows.map((flow) => (
                      <tr key={`${flow.timestamp_ms}-${flow.kind}-${flow.total_injected}`} className="text-slate-300">
                        <td className="py-3 pr-4 font-mono text-slate-100 whitespace-nowrap">{formatEventTime(flow.timestamp_ms)}</td>
                        <td className="py-3 pr-4">{capitalFlowKindLabel(flow.kind)}</td>
                        <td className="py-3 pr-4 font-mono whitespace-nowrap">{formatMoney(flow.amount)} USDT</td>
                        <td className="py-3 pr-4 font-mono whitespace-nowrap">{formatMoney(flow.total_injected)} USDT</td>
                        <td className="py-3 font-mono whitespace-nowrap">{formatMoney(flow.usdt_balance_after)} USDT</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4 text-sm text-slate-500">本次回测没有资金注入记录。</div>
            )}
          </Card>
          <Card className="p-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-lg font-semibold text-slate-100">调仓明细</h3>
                <div className="mt-1 text-sm text-slate-500">共 {rebalanceEvents.length} 次调仓，显示最近 {visibleRebalanceEvents.length} 次</div>
              </div>
            </div>
            {visibleRebalanceEvents.length ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[1120px] text-left text-sm">
                  <thead className="border-b border-white/8 text-xs uppercase tracking-[0.18em] text-slate-500">
                    <tr>
                      <th className="w-36 py-3 pr-4 font-medium whitespace-nowrap">时间</th>
                      <th className="py-3 pr-4 font-medium whitespace-nowrap">动作</th>
                      <th className="py-3 pr-4 font-medium whitespace-nowrap">价格</th>
                      <th className="py-3 pr-4 font-medium whitespace-nowrap">金额 / 数量</th>
                      <th className="py-3 pr-4 font-medium whitespace-nowrap">仓位变化</th>
                      <th className="py-3 pr-4 font-medium whitespace-nowrap">触发原因</th>
                      <th className="py-3 font-medium whitespace-nowrap">关键诊断</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/6">
                    {visibleRebalanceEvents.map((event) => (
                      <tr key={`${event.timestamp_ms}-${formatOrderSummary(event)}`} className="align-top text-slate-300">
                        <td className="py-3 pr-4 font-mono text-slate-100 whitespace-nowrap">{formatEventTime(event.timestamp_ms)}</td>
                        <td className="py-3 pr-4">{formatOrderSummary(event)}</td>
                        <td className="py-3 pr-4 font-mono whitespace-nowrap">{formatMoney(event.price)} USDT</td>
                        <td className="py-3 pr-4 font-mono whitespace-nowrap">{formatOrderSize(event)}</td>
                        <td className="py-3 pr-4 font-mono whitespace-nowrap">{formatWeightChange(event)}</td>
                        <td className="py-3 pr-4 text-slate-400">{formatReasons(event)}</td>
                        <td className="py-3 text-slate-400">{formatDiagnostics(event)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4 text-sm text-slate-500">本次回测没有产生调仓动作。</div>
            )}
          </Card>
          <Card className="p-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-lg font-semibold text-slate-100">月度收益验收</h3>
                <div className="mt-1 text-sm text-slate-500">目标 {formatPercent(metrics.monthly_target_roi)} / 自然月</div>
              </div>
              <div className="rounded-lg border border-white/8 px-3 py-2 text-xs text-slate-400">
                共 {metrics.month_count} 个月 · {metrics.losing_month_count} 个亏损月
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[860px] text-left text-sm">
                <thead className="border-b border-white/8 text-xs uppercase tracking-[0.18em] text-slate-500">
                  <tr>
                    <th className="w-28 py-3 pr-4 font-medium whitespace-nowrap">月份</th>
                    <th className="py-3 pr-4 font-medium whitespace-nowrap">收益率</th>
                    <th className="py-3 pr-4 font-medium whitespace-nowrap">月内回撤</th>
                    <th className="py-3 pr-4 font-medium whitespace-nowrap">期初权益</th>
                    <th className="py-3 pr-4 font-medium whitespace-nowrap">注资</th>
                    <th className="py-3 font-medium whitespace-nowrap">验收</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/6">
                  {monthlyReturns.map((item) => (
                    <tr key={item.month} className="text-slate-300">
                      <td className="py-3 pr-4 font-mono text-slate-100 whitespace-nowrap">{item.month}</td>
                      <td className={`py-3 pr-4 font-mono ${item.roi >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>{formatPercent(item.roi)}</td>
                      <td className="py-3 pr-4 font-mono">{formatPercent(item.max_drawdown)}</td>
                      <td className="py-3 pr-4 font-mono">{formatMoney(item.beginning_equity)} USDT</td>
                      <td className="py-3 pr-4 font-mono">{formatMoney(item.cash_flow)} USDT</td>
                      <td className={item.target_hit ? 'py-3 text-emerald-300' : 'py-3 text-slate-500'}>{item.target_hit ? '达标' : '未达标'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      ) : null}
    </div>
  )
}

function BacktestChart({
  chartView,
  curveData,
  hasTimeAxis,
  instanceComparisonCurveData,
  instanceComparisonPendingCount,
  instanceComparisonSeries,
  setChartView,
}: {
  chartView: ChartView
  curveData: ChartPoint[]
  hasTimeAxis: boolean
  instanceComparisonCurveData: ChartPoint[]
  instanceComparisonPendingCount: number
  instanceComparisonSeries: InstanceComparisonSeries[]
  setChartView: (view: ChartView) => void
}) {
  const instanceComparisonKeys = useMemo(() => instanceComparisonSeries.map((series) => series.key), [instanceComparisonSeries])
  const yDomain = useMemo(
    () =>
      chartView === 'account'
        ? chartValueDomain(curveData, ['strategy', 'dca', 'btc'])
        : chartValueDomain(curveData, ['totalStrategy', 'totalBtc']),
    [chartView, curveData],
  )
  const instanceComparisonYDomain = useMemo(
    () => chartValueDomain(instanceComparisonCurveData, instanceComparisonKeys),
    [instanceComparisonCurveData, instanceComparisonKeys],
  )
  const hasBacktestCurve = curveData.length > 0
  const hasInstanceComparisonCurve = instanceComparisonCurveData.length > 0 && instanceComparisonSeries.length > 0

  return (
    <Card className="p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-lg font-semibold text-slate-100">资金走势</h3>
          <div className="mt-1 text-sm text-slate-500">
            {hasInstanceComparisonCurve
              ? `所有实例按 ${formatMoney(INSTANCE_COMPARISON_INITIAL_CAPITAL_USDT)} USDT 初始资金、不注资回测`
              : instanceComparisonPendingCount
                ? `正在生成 ${instanceComparisonPendingCount} 个实例的标准回测`
                : '等待实例标准回测'}
          </div>
        </div>
        {hasBacktestCurve ? (
          <div className="inline-flex rounded-lg border border-white/10 bg-slate-950/60 p-1">
            {(['account', 'budget'] as const).map((view) => (
              <button
                className={[
                  'min-w-24 rounded-md px-4 py-2 text-sm font-semibold transition',
                  chartView === view ? 'bg-[#2dd4bf] text-slate-950 shadow-sm' : 'text-slate-300 hover:bg-white/[0.06] hover:text-slate-100',
                ].join(' ')}
                key={view}
                onClick={() => setChartView(view)}
                type="button"
              >
                {chartViewLabel(view)}
              </button>
            ))}
          </div>
        ) : null}
      </div>
      {hasBacktestCurve ? (
        <div className="h-96">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={curveData}>
              <CartesianGrid stroke="rgba(148,163,184,0.08)" vertical={false} />
              <XAxis
                axisLine={false}
                dataKey="x"
                domain={['dataMin', 'dataMax']}
                minTickGap={36}
                stroke="#64748b"
                tickFormatter={(value) => formatChartTick(Number(value), hasTimeAxis)}
                tickLine={false}
                type="number"
              />
              <YAxis stroke="#64748b" tickLine={false} axisLine={false} width={80} domain={yDomain} />
              <Legend
                align="right"
                formatter={(value) => formatSeriesName(String(value))}
                height={32}
                iconType="line"
                verticalAlign="top"
                wrapperStyle={{ color: '#cbd5e1', fontSize: 12, paddingBottom: 8 }}
              />
              <Tooltip
                contentStyle={{ background: '#020617', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 16 }}
                formatter={(value, name) => [`${formatMoney(Number(value))} USDT`, formatSeriesName(String(name))]}
                labelFormatter={(value) => formatChartLabel(Number(value), hasTimeAxis)}
              />
              {chartView === 'account' ? (
                <>
                  <Area dataKey="strategy" name="strategy" stroke="#2dd4bf" fill="rgba(45,212,191,0.16)" strokeWidth={2.4} />
                  <Area dataKey="dca" name="dca" stroke="#64748b" fill="rgba(100,116,139,0.02)" strokeDasharray="6 6" strokeWidth={1.6} />
                  <Line
                    activeDot={false}
                    connectNulls
                    dataKey="btc"
                    dot={false}
                    isAnimationActive={false}
                    name="btc"
                    stroke="#f59e0b"
                    strokeWidth={2.4}
                    type="monotone"
                  />
                </>
              ) : (
                <>
                  <Area dataKey="totalStrategy" name="totalStrategy" stroke="#2dd4bf" fill="rgba(45,212,191,0.16)" strokeWidth={2.4} />
                  <Line
                    activeDot={false}
                    connectNulls
                    dataKey="totalBtc"
                    dot={false}
                    isAnimationActive={false}
                    name="totalBtc"
                    stroke="#f59e0b"
                    strokeWidth={2.4}
                    type="monotone"
                  />
                </>
              )}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      ) : null}
      {hasInstanceComparisonCurve ? (
        <div className={hasBacktestCurve ? 'mt-8 border-t border-white/10 pt-6' : ''}>
          <div className="mb-3 text-sm font-semibold text-slate-300">所有实例标准回测走势</div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={instanceComparisonCurveData}>
                <CartesianGrid stroke="rgba(148,163,184,0.08)" vertical={false} />
                <XAxis
                  axisLine={false}
                  dataKey="x"
                  domain={['dataMin', 'dataMax']}
                  minTickGap={36}
                  stroke="#64748b"
                  tickFormatter={(value) => formatChartTick(Number(value), true)}
                  tickLine={false}
                  type="number"
                />
                <YAxis stroke="#64748b" tickLine={false} axisLine={false} width={80} domain={instanceComparisonYDomain} />
                <Legend
                  align="right"
                  formatter={(value) => formatSeriesName(String(value))}
                  height={32}
                  iconType="line"
                  verticalAlign="top"
                  wrapperStyle={{ color: '#cbd5e1', fontSize: 12, paddingBottom: 8 }}
                />
                <Tooltip
                  contentStyle={{ background: '#020617', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 16 }}
                  formatter={(value, name) => [`${formatMoney(Number(value))} USDT`, formatSeriesName(String(name))]}
                  labelFormatter={(value) => formatChartLabel(Number(value), true)}
                />
                {instanceComparisonSeries.map((series) => (
                  <Line
                    activeDot={false}
                    connectNulls
                    dataKey={series.key}
                    dot={false}
                    isAnimationActive={false}
                    key={series.key}
                    name={series.name}
                    stroke={series.color}
                    strokeWidth={1.8}
                    type="monotone"
                  />
                ))}
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>
      ) : null}
    </Card>
  )
}

type ChartValueKey = string

function instanceComparisonSeriesKey(instanceID: number) {
  return `instance_${instanceID}`
}

function standardComparisonCapitalPolicy() {
  return {
    initial_capital_usdt: INSTANCE_COMPARISON_INITIAL_CAPITAL_USDT,
    monthly_inject_usdt: 0,
    cold_sealed_btc: 0,
  }
}

function comparisonMetricsToChartPoints(metrics: BacktestMetrics | undefined, key: string): ChartPoint[] {
  const timestamps = metrics?.equity_timestamps
  if (!metrics || !timestamps || timestamps.length !== metrics.equity_curve.length) {
    return []
  }
  const points: ChartPoint[] = []
  metrics.equity_curve.forEach((value, index) => {
    const timestamp = timestamps[index]
    if (!Number.isFinite(value) || !Number.isFinite(timestamp)) {
      return
    }
    points.push({
      btc: null,
      dca: null,
      index,
      strategy: null,
      totalBtc: null,
      totalStrategy: null,
      x: timestamp,
      [key]: value,
    })
  })
  return points
}

function mergeInstanceComparisonChartData(instanceComparisonSeries: InstanceComparisonSeries[]) {
  const points = new Map<number, ChartPoint>()

  for (const series of instanceComparisonSeries) {
    for (const seriesPoint of series.points) {
      const x = seriesPoint.x
      const existing = points.get(x)
      const point = existing ?? {
        btc: null,
        dca: null,
        index: -1,
        strategy: null,
        totalBtc: null,
        totalStrategy: null,
        x,
      }
      point[series.key] = seriesPoint[series.key]
      points.set(x, point)
    }
  }

  return Array.from(points.values()).sort((left, right) => left.x - right.x)
}

function normalizedCurve(curve: number[] | undefined, expectedLength: number) {
  if (!Array.isArray(curve) || curve.length !== expectedLength) {
    return null
  }
  return curve.every((value) => Number.isFinite(value)) ? curve : null
}

function deriveTotalBudgetCurve(metrics: BacktestMetrics) {
  const equityCurve = normalizedCurve(metrics.equity_curve, metrics.equity_curve.length)
  if (!equityCurve) {
    return null
  }
  const totalInjected = metrics.total_injected
  const timestamps = metrics.equity_timestamps ?? []
  const flows = (metrics.capital_flows ?? [])
    .filter((flow) => Number.isFinite(flow.timestamp_ms) && Number.isFinite(flow.total_injected))
    .slice()
    .sort((a, b) => a.timestamp_ms - b.timestamp_ms)

  if (!Number.isFinite(totalInjected) || timestamps.length !== equityCurve.length || flows.length === 0) {
    return equityCurve
  }

  let flowIndex = 0
  let injectedAtPoint = flows.find((flow) => flow.kind === 'initial')?.total_injected ?? flows[0].total_injected
  return equityCurve.map((equity, index) => {
    const timestamp = timestamps[index]
    while (flowIndex < flows.length && flows[flowIndex].timestamp_ms <= timestamp) {
      injectedAtPoint = flows[flowIndex].total_injected
      flowIndex += 1
    }
    const remainingPlannedCash = Math.max(0, totalInjected - injectedAtPoint)
    return equity + remainingPlannedCash
  })
}

function deriveBTCAllInCurve(metrics: BacktestMetrics, totalBudgetCurve: number[] | null) {
  const btcPriceCurve = normalizedCurve(metrics.btc_price_curve, metrics.equity_curve.length)
  if (!totalBudgetCurve || !btcPriceCurve || totalBudgetCurve.length === 0 || btcPriceCurve.length === 0) {
    return null
  }
  const budgetBase = totalBudgetCurve[0]
  const btcBase = btcPriceCurve[0]
  if (!Number.isFinite(budgetBase) || !Number.isFinite(btcBase) || btcBase <= 0) {
    return null
  }
  return btcPriceCurve.map((value) => budgetBase * (value / btcBase))
}

function chartValueDomain(data: ChartPoint[], keys: ChartValueKey[]): [number, number] {
  let min = Number.POSITIVE_INFINITY
  let max = Number.NEGATIVE_INFINITY
  for (const point of data) {
    for (const key of keys) {
      const value = point[key]
      if (typeof value === 'number' && Number.isFinite(value)) {
        min = Math.min(min, value)
        max = Math.max(max, value)
      }
    }
  }
  if (!Number.isFinite(min) || !Number.isFinite(max)) {
    return [0, 1]
  }
  const range = max - min
  const padding = range > 0 ? range * 0.08 : Math.max(Math.abs(max) * 0.05, 1)
  return [Math.max(0, min - padding), max + padding]
}

function SelectCard({
  label,
  value,
  onChange,
  options,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  options: Array<{ label: string; value: string }>
}) {
  return (
    <label className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <select
        className="mt-3 w-full bg-transparent text-lg text-slate-100 outline-none"
        onChange={(event) => onChange(event.target.value)}
        value={value}
      >
        <option value="">请选择</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  )
}

function DateRangeInput({
  range,
  onChange,
}: {
  range: BacktestDateRange
  onChange: (range: BacktestDateRange) => void
}) {
  const invalid = !isValidBacktestDateRange(range)
  const activePreset = inferBacktestYearPreset(range)
  const applyPreset = (years: number) => {
    const reference = dateInputToDate(range.to) ?? new Date()
    onChange(dateRangeForBacktestYears(years, reference))
  }

  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4 md:col-span-2">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs uppercase tracking-[0.22em] text-slate-500">回测日期范围</div>
        <div className="inline-flex overflow-hidden rounded-lg border border-white/8 bg-white/[0.03]">
          {BACKTEST_YEAR_OPTIONS.map((years) => (
            <button
              className={[
                'px-3 py-1.5 text-xs font-medium transition',
                activePreset === years ? 'bg-[#2dd4bf] text-slate-950' : 'text-slate-400 hover:text-slate-100',
              ].join(' ')}
              key={years}
              onClick={() => applyPreset(years)}
              type="button"
            >
              {years}年
            </button>
          ))}
        </div>
      </div>
      <div className="mt-3 grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end">
        <label className="min-w-0">
          <span className="text-xs text-slate-500">开始</span>
          <input
            className="mt-1 w-full bg-transparent font-mono text-lg text-slate-100 outline-none"
            onChange={(event) => onChange({ ...range, from: event.target.value })}
            type="date"
            value={range.from}
          />
        </label>
        <label className="min-w-0">
          <span className="text-xs text-slate-500">结束</span>
          <input
            className="mt-1 w-full bg-transparent font-mono text-lg text-slate-100 outline-none"
            onChange={(event) => onChange({ ...range, to: event.target.value })}
            type="date"
            value={range.to}
          />
        </label>
        <div className={invalid ? 'pb-0.5 text-sm text-rose-300' : 'pb-0.5 text-sm text-slate-400'}>
          {invalid ? '日期范围无效' : `时长 ${formatDateRangeDuration(range)}`}
        </div>
      </div>
    </div>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <Card className="p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <div className="mt-2 font-mono text-xl text-slate-100">{value}</div>
    </Card>
  )
}

function defaultBacktestPreferences(): BacktestPreferences {
  return {
    chartView: 'account',
    customJSON: '{}',
    genomeID: 0,
    instanceID: 0,
    mode: 'champion',
    range: defaultBacktestDateRange(),
  }
}

function normalizeBacktestPreferences(value: unknown, fallback: BacktestPreferences): BacktestPreferences {
  if (!isPreferenceRecord(value)) {
    return fallback
  }

  const range = normalizeStoredBacktestRange(value.range) ?? fallback.range
  return {
    chartView: normalizeChartView(value.chartView, fallback.chartView),
    customJSON: typeof value.customJSON === 'string' ? value.customJSON : fallback.customJSON,
    genomeID: normalizePositiveInteger(value.genomeID, fallback.genomeID),
    instanceID: normalizePositiveInteger(value.instanceID, fallback.instanceID),
    mode: normalizeBacktestMode(value.mode, fallback.mode),
    range,
  }
}

function normalizeStoredBacktestRange(value: unknown) {
  if (!isPreferenceRecord(value)) {
    return null
  }
  const range = {
    from: normalizeDateInput(typeof value.from === 'string' ? value.from : null) ?? '',
    to: normalizeDateInput(typeof value.to === 'string' ? value.to : null) ?? '',
  }
  return isValidBacktestDateRange(range) ? range : null
}

function normalizeBacktestMode(value: unknown, fallback: BacktestMode): BacktestMode {
  return value === 'champion' || value === 'challenger' || value === 'json' ? value : fallback
}

function normalizeChartView(value: unknown, fallback: ChartView): ChartView {
  return value === 'account' || value === 'budget' ? value : fallback
}

function normalizePositiveInteger(value: unknown, fallback: number) {
  const number = typeof value === 'number' ? value : Number(value)
  return Number.isFinite(number) && number > 0 ? Math.trunc(number) : fallback
}

function parseBacktestDateRange(searchParams: URLSearchParams, preferredRange?: BacktestDateRange): BacktestDateRange {
  const fallback = preferredRange && isValidBacktestDateRange(preferredRange) ? preferredRange : defaultBacktestDateRange()
  const from = normalizeDateInput(searchParams.get('from')) ?? fallback.from
  const to = normalizeDateInput(searchParams.get('to')) ?? fallback.to
  return { from, to }
}

function formatBacktestRunError(error: unknown) {
  if (error instanceof Error && error.message) {
    return error.message
  }
  return '回测启动失败'
}

function defaultBacktestDateRange(reference = new Date()): BacktestDateRange {
  return dateRangeForBacktestYears(DEFAULT_BACKTEST_YEARS, reference)
}

function dateRangeForBacktestYears(years: number, reference = new Date()): BacktestDateRange {
  const to = toDateInputValue(reference)
  const fromDate = new Date(reference)
  fromDate.setFullYear(fromDate.getFullYear() - years)
  return { from: toDateInputValue(fromDate), to }
}

function inferBacktestYearPreset(range: BacktestDateRange) {
  const toDate = dateInputToDate(range.to)
  if (!toDate) {
    return null
  }
  for (const years of BACKTEST_YEAR_OPTIONS) {
    const preset = dateRangeForBacktestYears(years, toDate)
    if (preset.from === range.from && preset.to === range.to) {
      return years
    }
  }
  return null
}

function buildBacktestSearchParams(instanceID: number, range: BacktestDateRange) {
  return {
    instance: String(instanceID),
    from: range.from,
    to: range.to,
  }
}

function normalizeDateInput(raw: string | null) {
  if (!raw || !/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
    return null
  }
  return Number.isNaN(dateInputToStartMS(raw)) ? null : raw
}

function isValidBacktestDateRange(range: BacktestDateRange) {
  return Boolean(range.from && range.to && dateInputToStartMS(range.from) <= dateInputToStartMS(range.to))
}

function formatDateRangeDuration(range: BacktestDateRange) {
  const from = parseDateInputParts(range.from)
  const to = parseDateInputParts(range.to)
  if (!from || !to) {
    return '0年0月'
  }
  let months = (to.year - from.year) * 12 + (to.month - from.month)
  if (to.day < from.day) {
    months -= 1
  }
  const safeMonths = Math.max(0, months)
  const years = Math.floor(safeMonths / 12)
  const remainingMonths = safeMonths % 12
  return `${years}年${remainingMonths}月`
}

function toDateInputValue(date: Date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function dateInputToDate(value: string) {
  const parts = parseDateInputParts(value)
  if (!parts) {
    return null
  }
  return new Date(parts.year, parts.month - 1, parts.day)
}

function dateInputToStartMS(value: string) {
  const parts = parseDateInputParts(value)
  if (!parts) {
    return Number.NaN
  }
  return Date.UTC(parts.year, parts.month - 1, parts.day)
}

function dateInputToEndMS(value: string) {
  const parts = parseDateInputParts(value)
  if (!parts) {
    return Number.NaN
  }
  return Date.UTC(parts.year, parts.month - 1, parts.day, 23, 59, 59, 999)
}

function parseDateInputParts(value: string) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value)
  if (!match) {
    return null
  }
  const year = Number(match[1])
  const month = Number(match[2])
  const day = Number(match[3])
  const date = new Date(Date.UTC(year, month - 1, day))
  if (date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) {
    return null
  }
  return { year, month, day }
}

function formatEventTime(value: number) {
  return new Intl.DateTimeFormat('zh-CN', { day: '2-digit', month: '2-digit', year: 'numeric' }).format(new Date(value))
}

function capitalFlowKindLabel(kind: CapitalFlow['kind']) {
  if (kind === 'initial') {
    return '初始资金'
  }
  if (kind === 'monthly_inject') {
    return '月度增量注资'
  }
  return kind || '资金注入'
}

function formatOrderSummary(event: RebalanceEvent) {
  const orders = event.orders ?? []
  const transitions = event.lot_transitions ?? []
  const orderText = orders.map((order) => `${engineLabel(order.engine)} ${actionLabel(order.action)} ${lotTypeLabel(order.lot_type)}`)
  const transitionText = transitions.map((transition) => `${lotTypeLabel(transition.from_lot_type)} -> ${lotTypeLabel(transition.to_lot_type)}`)
  return [...orderText, ...transitionText].join(' / ') || '调仓'
}

function formatOrderSize(event: RebalanceEvent) {
  const orders = event.orders ?? []
  if (!orders.length) {
    const released = (event.lot_transitions ?? []).reduce((sum, transition) => sum + (transition.qty_btc ?? 0), 0)
    return released > 0 ? `${formatBTC(released)} BTC` : '—'
  }
  return orders.map((order) => formatSingleOrderSize(order, event.price)).join(' / ')
}

function formatSingleOrderSize(order: TradeIntent, price: number) {
  if (order.action === 'BUY') {
    return `${formatMoney(order.amount_usdt ?? 0)} USDT`
  }
  const qty = order.qty_asset ?? 0
  return `${formatBTC(qty)} BTC · ${formatMoney(qty * price)} USDT`
}

function formatReasons(event: RebalanceEvent) {
  const reasons = [
    ...(event.orders ?? []).map((order) => order.reason),
    ...(event.lot_transitions ?? []).map((transition) => transition.reason),
  ].filter(Boolean)
  return Array.from(new Set(reasons)).join(' / ') || '—'
}

function formatDiagnostics(event: RebalanceEvent) {
  const diagnostics = event.diagnostics ?? {}
  const targetWeight = numberDiagnostic(diagnostics, 'target_weight', 'micro_target_weight')
  const currentWeight = numberDiagnostic(diagnostics, 'current_weight', 'current_micro_weight')
  const deltaWeight = numberDiagnostic(diagnostics, 'delta_weight')
  const orderUSD = numberDiagnostic(diagnostics, 'actual_order_usd', 'order_usd', 'micro_order_usd')
  const state = stringDiagnostic(diagnostics, 'market_state')
  const parts = [
    state ? `状态 ${state}` : '',
    currentWeight !== null ? `当前 ${formatPercent(currentWeight)}` : '',
    targetWeight !== null ? `目标 ${formatPercent(targetWeight)}` : '',
    deltaWeight !== null ? `差值 ${formatPercent(deltaWeight)}` : '',
    orderUSD !== null ? `理论 ${formatMoney(orderUSD)} USDT` : '',
  ].filter(Boolean)
  return parts.join(' · ') || '—'
}

function formatWeightChange(event: RebalanceEvent) {
  const before = portfolioWeight(event.portfolio_before, event.price)
  const after = portfolioWeight(event.portfolio_after, event.price)
  return `${formatPercent(before)} -> ${formatPercent(after)}`
}

function portfolioWeight(portfolio: RebalanceEvent['portfolio_before'], price: number) {
  const total = portfolio.usdt_balance + (portfolio.dead_btc + portfolio.float_btc + portfolio.cold_sealed_btc) * price
  if (total <= 0) {
    return 0
  }
  return (portfolio.float_btc * price) / total
}

function numberDiagnostic(diagnostics: Record<string, unknown>, ...keys: string[]) {
  for (const key of keys) {
    const value = diagnostics[key]
    if (typeof value === 'number' && Number.isFinite(value)) {
      return value
    }
  }
  return null
}

function stringDiagnostic(diagnostics: Record<string, unknown>, key: string) {
  const value = diagnostics[key]
  return typeof value === 'string' && value ? value : null
}

function actionLabel(action: string) {
  if (action === 'BUY') {
    return '买入'
  }
  if (action === 'SELL') {
    return '卖出'
  }
  return action
}

function engineLabel(engine: string) {
  if (engine === 'MACRO') {
    return '宏观'
  }
  if (engine === 'MICRO') {
    return '微观'
  }
  return engine || '策略'
}

function lotTypeLabel(lotType: string) {
  switch (lotType) {
    case 'DEAD_STACK':
      return '底仓'
    case 'FLOATING':
      return '浮仓'
    case 'COLD_SEALED':
      return '冷封存'
    default:
      return lotType || '仓位'
  }
}

function formatBTC(value: number) {
  return value.toFixed(6)
}

function formatScore(value?: number | null) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return '—'
  }
  return value.toFixed(4)
}

function formatChartTick(value: number, hasTimeAxis: boolean) {
  if (!hasTimeAxis) {
    return String(Math.round(value))
  }
  return new Intl.DateTimeFormat('zh-CN', { month: '2-digit', year: '2-digit' }).format(new Date(value))
}

function formatChartLabel(value: number, hasTimeAxis: boolean) {
  if (!hasTimeAxis) {
    return `第 ${Math.round(value) + 1} 天`
  }
  return new Intl.DateTimeFormat('zh-CN', { day: '2-digit', month: '2-digit', year: 'numeric' }).format(new Date(value))
}

function chartViewLabel(view: ChartView) {
  return view === 'account' ? '账户权益' : '总预算'
}

function formatSeriesName(name: string) {
  const names: Record<string, string> = {
    btc: 'BTC 走势',
    dca: 'DCA 基准',
    strategy: '策略权益',
    totalBtc: 'BTC 一次性买入',
    totalStrategy: '策略总资金',
  }
  return names[name] ?? name
}
