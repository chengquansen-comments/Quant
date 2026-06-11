import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, ArrowUpDown, RefreshCw } from 'lucide-react'

import { formatDateTime, formatMoney, formatPercent } from '../../shared/lib/format'
import {
  calibrateHKIPOModel,
  formatHKIPOModelDisplayID,
  getHKIPODatasetSummary,
  getHKIPOModelBundle,
  getHKIPOModelComponents,
  getHKIPOPredictions,
  getHKIPOUnlistedSubscriptions,
  runHKIPOBacktest,
  type HKIPOBacktestMetrics,
  type HKIPOCalibrationReport,
  type HKIPODatasetSummary,
  type HKIPOModel,
  type HKIPOModelBundle,
  type HKIPOModelType,
  type HKIPOPrediction,
  type HKIPOTradeOutcome,
} from '../../shared/services/hkipoResearch'
import { Card } from '../../shared/ui/Card'
import { HKIPONavTabs } from './HKIPONavTabs'

type Density = 'compact' | 'comfortable'
type BacktestSortKey =
  | 'decision_ms'
  | 'stock_code'
  | 'public_subscription_multiple'
  | 'application_lots'
  | 'application_amount_hkd'
  | 'predicted_allocation_rate'
  | 'actual_allocation_rate'
  | 'predicted_day1_return_pct'
  | 'actual_exit_return_pct'
  | 'expected_net_hkd'
  | 'realized_pnl_hkd'
type BacktestSortDirection = 'asc' | 'desc'

const financingLeverage = 10
const hkipoResearchFromMS = 1743465600000 // 2025-04-01 UTC

export function HKIPOResearchPage() {
  const queryClient = useQueryClient()
  const [density, setDensity] = useState<Density>('compact')
  const [backtestDecisionModelID, setBacktestDecisionModelID] = useState('')

  const summaryQuery = useQuery({
    queryKey: ['hkipo-summary', hkipoResearchFromMS],
    queryFn: () => getHKIPODatasetSummary({ from_ms: hkipoResearchFromMS, limit: 5000 }),
  })
  const modelBundleQuery = useQuery({
    queryKey: ['hkipo-model-bundle'],
    queryFn: () => getHKIPOModelBundle(),
  })
  const modelComponentsQuery = useQuery({
    queryKey: ['hkipo-model-components'],
    queryFn: getHKIPOModelComponents,
  })
  const predictionsQuery = useQuery({
    queryKey: ['hkipo-predictions', financingLeverage, hkipoResearchFromMS],
    queryFn: () => getHKIPOPredictions({ from_ms: hkipoResearchFromMS, limit: 200, financing_leverage: financingLeverage }),
  })
  const unlistedSubscriptionsQuery = useQuery({
    queryKey: ['hkipo-unlisted-subscriptions'],
    queryFn: () => getHKIPOUnlistedSubscriptions({ limit: 500 }),
  })
  const backtestQuery = useQuery({
    queryKey: ['hkipo-backtest', financingLeverage, backtestDecisionModelID],
    queryFn: () => runHKIPOBacktest({
      starting_cash_hkd: 1_000_000,
      from_ms: hkipoResearchFromMS,
      financing_leverage: financingLeverage,
      decision_model_id: backtestDecisionModelID || undefined,
    }),
  })

  const predictions = useMemo(() => {
    const merged = new Map<string, HKIPOPrediction>()
    for (const record of unlistedSubscriptionsQuery.data?.records ?? []) {
      const prediction = record.prediction
      if (!prediction?.stock_code) {
        continue
      }
      merged.set(`${prediction.stock_code}-${prediction.decision_ms}`, {
        ...prediction,
        name: record.name ?? prediction.name,
        name_zh: record.name_zh ?? record.candidate?.name_zh ?? prediction.name_zh,
        industry: record.industry ?? prediction.industry,
        actual_allocation_rate: record.actual_allocation_rate ?? prediction.actual_allocation_rate,
        actual_day1_return_pct: record.actual_exit_return_pct ?? prediction.actual_day1_return_pct,
        actual_week1_return_pct: record.actual_week1_return_pct ?? prediction.actual_week1_return_pct,
        actual_cost_pct: record.actual_cost_pct ?? prediction.actual_cost_pct,
      })
    }
    for (const prediction of predictionsQuery.data?.predictions ?? []) {
      const key = `${prediction.stock_code}-${prediction.decision_ms}`
      if (!merged.has(key)) {
        merged.set(key, prediction)
      }
    }
    return [...merged.values()].sort((a, b) => {
      if (b.decision_ms !== a.decision_ms) {
        return b.decision_ms - a.decision_ms
      }
      return b.score - a.score
    })
  }, [predictionsQuery.data?.predictions, unlistedSubscriptionsQuery.data?.records])

  const calibrateMutation = useMutation({
    mutationFn: () => calibrateHKIPOModel({ from_ms: hkipoResearchFromMS, test_ratio: 0.25, ridge_lambda: 0.35 }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['hkipo-predictions'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-unlisted-subscriptions'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-summary'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-model-bundle'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-model-components'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-backtest'] })
    },
  })

  const summary = summaryQuery.data
  const calibrationReport = calibrateMutation.data?.report ?? modelBundleQuery.data?.return.report
  const loading =
    summaryQuery.isLoading ||
    predictionsQuery.isLoading ||
    unlistedSubscriptionsQuery.isLoading ||
    backtestQuery.isLoading ||
    modelBundleQuery.isLoading ||
    modelComponentsQuery.isLoading ||
    calibrateMutation.isPending

  function refreshAll() {
    void summaryQuery.refetch()
    void predictionsQuery.refetch()
    void unlistedSubscriptionsQuery.refetch()
    void backtestQuery.refetch()
    void modelBundleQuery.refetch()
    void modelComponentsQuery.refetch()
  }

  return (
    <div className="space-y-4">
      <HKIPONavTabs />
      <ResearchToolbar
        density={density}
        disabled={loading}
        summary={summary}
        onCalibrate={() => calibrateMutation.mutate()}
        onDensityChange={setDensity}
        onRefresh={refreshAll}
      />

      <div className="qs-table-shell overflow-hidden">
        <ModelControlStrip
          bundle={modelBundleQuery.data}
          components={modelComponentsQuery.data?.components?.length ? modelComponentsQuery.data.components : (modelBundleQuery.data?.components ?? [])}
          disabled={loading}
          value={backtestDecisionModelID}
          onChange={setBacktestDecisionModelID}
        />
        {modelBundleQuery.error ? <InlineError title="模型组合加载失败" error={modelBundleQuery.error} /> : null}
        {modelComponentsQuery.error && !modelBundleQuery.data ? <InlineError title="模型组件加载失败" error={modelComponentsQuery.error} /> : null}
        {backtestQuery.error ? <InlineError title="回测对比加载失败" error={backtestQuery.error} /> : null}
        {calibrateMutation.error ? <InlineError title="训练/校准失败" error={calibrateMutation.error} /> : null}
      </div>

      <MetricBand summary={summary} metrics={backtestQuery.data} calibration={calibrationReport} />

      {backtestQuery.data ? <BacktestPanel metrics={backtestQuery.data} /> : null}

      <PredictionTable density={density} loading={loading} predictions={predictions} />

      {calibrationReport ? <CalibrationPanel report={calibrationReport} /> : null}
    </div>
  )
}

function ResearchToolbar({
  density,
  disabled,
  summary,
  onCalibrate,
  onDensityChange,
  onRefresh,
}: {
  density: Density
  disabled: boolean
  summary?: HKIPODatasetSummary
  onCalibrate: () => void
  onDensityChange: (density: Density) => void
  onRefresh: () => void
}) {
  const dateRange = summary?.from_decision_ms && summary?.to_decision_ms
    ? `${formatDate(summary.from_decision_ms)} 至 ${formatDate(summary.to_decision_ms)}`
    : '等待样本区间'

  return (
    <div className="qs-table-shell px-4 py-3">
      <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100">港股打新预测</h1>
          <div className="mt-1 text-sm text-slate-500">
            {dateRange} · {summary?.count ?? 0} 个历史样本 · {financingLeverage} 倍融资假设
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-md border border-white/8 bg-white/[0.03] p-1">
            {(['compact', 'comfortable'] as const).map((item) => (
              <button
                className={`rounded px-3 py-1.5 text-xs font-medium transition ${density === item ? 'bg-[var(--qs-accent)] text-slate-950' : 'text-slate-400 hover:text-slate-100'}`}
                key={item}
                onClick={() => onDensityChange(item)}
                type="button"
              >
                {item === 'compact' ? '紧凑' : '舒展'}
              </button>
            ))}
          </div>
          <button
            className="qs-control inline-flex items-center gap-2 px-4 py-2 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-60"
            disabled={disabled}
            onClick={onRefresh}
            type="button"
          >
            <RefreshCw className={`h-4 w-4 ${disabled ? 'animate-spin' : ''}`} />
            刷新
          </button>
          <button
            className="qs-primary inline-flex items-center gap-2 px-4 py-2 text-sm disabled:cursor-not-allowed disabled:opacity-60"
            disabled={disabled || (summary?.count ?? 0) < 20}
            onClick={onCalibrate}
            type="button"
          >
            <RefreshCw className={`h-4 w-4 ${disabled ? 'animate-spin' : ''}`} />
            训练/校准模型
          </button>
        </div>
      </div>
    </div>
  )
}

function ModelControlStrip({
  bundle,
  components,
  disabled,
  value,
  onChange,
}: {
  bundle?: HKIPOModelBundle
  components: HKIPOModel[]
  disabled: boolean
  value: string
  onChange: (value: string) => void
}) {
  const decisionModels = useMemo(
    () =>
      components
        .filter((model) => model.model_type === 'decision')
        .sort((left, right) => {
          if (left.is_champion !== right.is_champion) {
            return left.is_champion ? -1 : 1
          }
          return numericModelID(right.id) - numericModelID(left.id)
        }),
    [components],
  )

  return (
    <div className="grid gap-4 border-b border-white/[0.08] p-4 xl:grid-cols-[1fr_420px] xl:items-center">
      <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-4">
        <BundleChip label="中签" modelType="allocation" modelID={bundle?.allocation_model_id} displayID={bundle?.allocation?.display_id} name={bundle?.allocation?.name} />
        <BundleChip label="申购倍数" modelType="subscription" modelID={bundle?.subscription_model_id} displayID={bundle?.subscription?.display_id} name={bundle?.subscription?.name} />
        <BundleChip label="涨幅" modelType="return" modelID={bundle?.return_model_id} displayID={bundle?.return?.display_id} name={bundle?.return?.name} />
        <BundleChip label="决策" modelType="decision" modelID={bundle?.decision_model_id} displayID={bundle?.decision?.display_id} name={bundle?.decision?.name} />
      </div>
      <label className="grid gap-2">
        <span className="text-xs font-medium text-slate-500">回测决策模型</span>
        <select
          className="h-10 w-full rounded-md border border-white/[0.1] bg-[#020617] px-3 text-sm font-medium text-slate-100 outline-none transition focus:border-[var(--qs-accent)]/50 disabled:cursor-not-allowed disabled:text-slate-500"
          disabled={disabled}
          onChange={(event) => onChange(event.target.value)}
          value={value}
        >
          <option className="bg-slate-950 text-slate-100" value="">当前默认 D</option>
          {decisionModels.map((model) => (
            <option className="bg-slate-950 text-slate-100" key={model.id} value={model.id}>
              {formatHKIPOModelDisplayID('decision', model.id, model.display_id)} · {model.role}
            </option>
          ))}
        </select>
      </label>
    </div>
  )
}

function BundleChip({
  displayID,
  label,
  modelID,
  modelType,
  name,
}: {
  displayID?: string
  label: string
  modelID?: string
  modelType: HKIPOModelType
  name?: string
}) {
  return (
    <div className="qs-panel px-3 py-2">
      <div className="text-[11px] text-slate-500">{label}</div>
      <div className="mt-1 font-mono text-sm text-slate-100">{formatHKIPOModelDisplayID(modelType, modelID, displayID)}</div>
      <div className="mt-0.5 truncate text-xs text-slate-500">{name ?? 'Baseline'}</div>
    </div>
  )
}

function MetricBand({
  calibration,
  metrics,
  summary,
}: {
  calibration?: HKIPOCalibrationReport
  metrics?: HKIPOBacktestMetrics
  summary?: HKIPODatasetSummary
}) {
  const settledCount = metrics?.settled_count ?? metrics?.subscribe_count ?? 0
  const annualized = metrics ? backtestAnnualizedReturn(metrics) : undefined
  const items = [
    { label: '历史样本', value: String(summary?.count ?? 0), tone: 'neutral' as const },
    { label: '首日均值', value: formatPercent(summary?.average_day1_return_pct ?? 0), tone: toneFromNumber(summary?.average_day1_return_pct ?? 0) },
    { label: '首日胜率', value: formatPercent(summary?.day1_win_rate ?? 0), tone: (summary?.day1_win_rate ?? 0) >= 0.5 ? 'up' as const : 'down' as const },
    { label: '破发率', value: formatPercent(summary?.day1_break_rate ?? 0), tone: (summary?.day1_break_rate ?? 0) > 0.35 ? 'down' as const : 'neutral' as const },
    { label: '回测年化', value: annualized === undefined ? '—' : formatPercent(annualized), tone: toneFromNumber(annualized ?? 0) },
    { label: '最大回撤', value: metrics ? formatPercent(metrics.max_drawdown) : '—', tone: (metrics?.max_drawdown ?? 0) > 0.1 ? 'down' as const : 'neutral' as const },
    { label: '官方结算', value: metrics ? `${settledCount}/${metrics.subscribe_count}` : '—', tone: 'neutral' as const },
    { label: '校准 RMSE', value: calibration ? formatPercent(calibration.test_rmse) : '—', tone: 'neutral' as const },
  ]

  return (
    <div className="grid gap-2 md:grid-cols-4 xl:grid-cols-8">
      {items.map((item) => (
        <MetricTile key={item.label} label={item.label} tone={item.tone} value={item.value} />
      ))}
    </div>
  )
}

function MetricTile({ label, tone, value }: { label: string; tone: 'neutral' | 'up' | 'down'; value: string }) {
  const valueClass = tone === 'up' ? 'text-[var(--qs-positive)]' : tone === 'down' ? 'text-[var(--qs-negative)]' : 'text-slate-100'
  return (
    <div className="qs-panel px-3 py-2">
      <div className="text-[11px] font-medium text-slate-500">{label}</div>
      <div className={`mt-1 font-mono text-lg font-semibold ${valueClass}`}>{value}</div>
    </div>
  )
}

function PredictionTable({ density, loading, predictions }: { density: Density; loading: boolean; predictions: HKIPOPrediction[] }) {
  const cell = density === 'compact' ? 'px-2 py-1.5' : 'px-3 py-2.5'
  const text = density === 'compact' ? 'text-xs' : 'text-sm'
  const stickyHead = 'sticky left-0 z-30 min-w-[260px] bg-[#06111e] qs-sticky-left'
  const stickyCell = 'sticky left-0 z-10 min-w-[260px] bg-[#07111f] qs-sticky-left group-hover:bg-[#0b1425]'

  return (
    <div className="qs-table-shell overflow-hidden">
      <div className="flex items-center justify-between border-b border-white/[0.08] px-4 py-3">
        <div>
          <h2 className="text-base font-semibold text-slate-100">预测列表</h2>
          <div className="mt-1 text-xs text-slate-500">股票名称为主标识，代码保留为副标识；列按发行、申购、预测、市场、真实结果分组。</div>
        </div>
        <div className="font-mono text-xs text-slate-500">{predictions.length} rows</div>
      </div>
      <div className="max-h-[76vh] overflow-auto">
        <table className={`hkipo-table-${density} min-w-[4200px] border-separate border-spacing-0 ${text}`}>
          <thead className="sticky top-0 z-20 bg-[#06111e]">
            <tr className="text-left text-[11px] text-slate-500">
              <GroupHeader className={stickyHead} colSpan={1} label="标的" />
              <GroupHeader colSpan={3} label="基础信息" />
              <GroupHeader colSpan={8} label="发行结构" />
              <GroupHeader colSpan={6} label="申购执行" />
              <GroupHeader colSpan={10} label="模型预测" />
              <GroupHeader colSpan={10} label="市场与基本面" />
              <GroupHeader colSpan={4} label="真实结果" />
            </tr>
            <tr className="text-left text-xs text-slate-500">
              <TableHeader className={stickyHead} label="名称 / 代码" />
              <TableHeader label="行业" />
              <TableHeader label="决策日" />
              <TableHeader label="上市日" />
              <TableHeader align="right" label="发行价" />
              <TableHeader align="right" label="每手" />
              <TableHeader align="right" label="锁资" />
              <TableHeader align="right" label="发行规模" />
              <TableHeader align="right" label="市值" />
              <TableHeader align="right" label="发行/市值" />
              <TableHeader align="right" label="公开发售" />
              <TableHeader align="right" label="基石" />
              <TableHeader align="right" label="申购额" />
              <TableHeader align="right" label="手数" />
              <TableHeader align="right" label="阶梯" />
              <TableHeader align="right" label="方式" />
              <TableHeader align="right" label="现金占用" />
              <TableHeader align="right" label="一手率" />
              <TableHeader align="right" label="预期获配" />
              <TableHeader align="right" label="公开倍数" />
              <TableHeader align="right" label="孖展倍数" />
              <TableHeader align="right" label="国际倍数" />
              <TableHeader align="right" label="资金 ROI" />
              <TableHeader align="right" label="预期净额" />
              <TableHeader align="right" label="首日/排序" />
              <TableHeader align="right" label="首周" />
              <TableHeader align="right" label="亏损概率" />
              <TableHeader align="right" label="评分" />
              <TableHeader align="right" label="近期均值" />
              <TableHeader align="right" label="胜率" />
              <TableHeader align="right" label="破发" />
              <TableHeader align="right" label="动量" />
              <TableHeader align="right" label="波动" />
              <TableHeader align="right" label="30日密度" />
              <TableHeader align="right" label="收入增长" />
              <TableHeader align="right" label="毛利率" />
              <TableHeader align="right" label="净利率" />
              <TableHeader align="right" label="保荐评分" />
              <TableHeader align="right" label="真实获配" />
              <TableHeader align="right" label="真实首日" />
              <TableHeader align="right" label="真实首周" />
              <TableHeader align="right" label="实际成本" />
            </tr>
          </thead>
          <tbody>
            {predictions.map((item) => (
              <PredictionRow cellClass={cell} item={item} key={`${item.stock_code}-${item.decision_ms}`} stickyClass={stickyCell} />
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
    </div>
  )
}

function GroupHeader({ className = '', colSpan, label }: { className?: string; colSpan: number; label: string }) {
  return (
    <th className={`border-b border-r border-white/[0.08] px-3 py-2 font-semibold ${className}`} colSpan={colSpan}>
      {label}
    </th>
  )
}

function TableHeader({ align = 'left', className = '', label }: { align?: 'left' | 'right'; className?: string; label: string }) {
  return (
    <th className={`border-b border-r border-white/[0.08] px-3 py-2 font-medium ${align === 'right' ? 'text-right' : 'text-left'} ${className}`}>
      {label}
    </th>
  )
}

function PredictionRow({ cellClass, item, stickyClass }: { cellClass: string; item: HKIPOPrediction; stickyClass: string }) {
  return (
    <tr className="group text-slate-300 transition hover:bg-white/[0.025]">
      <td className={`${stickyClass} ${cellClass}`}>
        <div className="max-w-[240px] truncate font-medium text-slate-100">{stockDisplayName(item)}</div>
        <div className="mt-0.5 truncate text-[11px] text-slate-500">{stockSecondaryName(item)}</div>
        <div className="mt-0.5 font-mono text-[11px] text-slate-600">{item.stock_code}</div>
      </td>
      <Cell className="max-w-[180px] truncate text-slate-400" value={item.industry} />
      <Cell value={formatDate(item.decision_ms)} />
      <Cell value={formatDate(item.listing_ms)} />
      <Cell align="right" mono value={`HK$ ${formatMoney(item.offer_price_hkd ?? 0)}`} />
      <Cell align="right" mono value={item.board_lot_size?.toLocaleString() ?? '—'} />
      <Cell align="right" mono value={item.days_locked ? `${item.days_locked}天` : '—'} />
      <Cell align="right" mono value={formatCompactHKD(item.offer_size_hkd)} />
      <Cell align="right" mono value={formatCompactHKD(item.market_cap_hkd)} />
      <Cell align="right" mono value={formatOptionalPercent(item.offer_to_market_cap_pct)} />
      <Cell align="right" mono value={formatOptionalPercent(item.public_offer_pct)} />
      <Cell align="right" mono value={formatOptionalPercent(item.cornerstone_pct)} />
      <Cell align="right" mono value={`HK$ ${formatMoney(item.application_amount_hkd ?? 0)}`} />
      <Cell align="right" mono value={item.application_lots ? `${formatMoney(item.application_lots)}手` : '—'} />
      <Cell align="right" content={<SignalPill tone={item.has_lot_tiers ? 'up' : 'warn'} label={formatApplicationTiers(item)} />} />
      <Cell align="right" content={<SignalPill tone={item.execution_mode === 'cash' ? 'neutral' : 'accent'} label={item.execution_mode === 'cash' ? '现金' : '融资'} />} />
      <Cell align="right" mono value={`HK$ ${formatMoney(item.cash_required_hkd ?? 0)}`} />
      <Cell align="right" mono value={formatPercent(item.one_lot_success_rate ?? 0)} />
      <Cell align="right" mono value={formatAllocationPercent(item.allocation_rate)} />
      <Cell align="right" mono value={formatMultiple(item.public_subscription_multiple)} />
      <Cell align="right" mono value={formatMultiple(item.margin_subscription_multiple)} />
      <Cell align="right" mono value={formatMultiple(item.international_subscription_multiple)} />
      <Cell align="right" content={<ReturnValue value={item.expected_cash_roi} />} />
      <Cell align="right" mono value={`HK$ ${formatMoney(item.expected_net_hkd)}`} />
      <Cell align="right" content={<ReturnStack expected={item.expected_day1_return_pct} ranking={item.return_ranking_return_pct} />} />
      <Cell align="right" content={<ReturnValue value={item.expected_week1_return_pct} />} />
      <Cell align="right" content={<RiskValue value={item.loss_probability} />} />
      <Cell align="right" content={<ScoreValue value={item.score} />} />
      <Cell align="right" content={<ReturnValue value={item.recent_ipo_avg_return ?? 0} muted={item.recent_ipo_avg_return === undefined} />} />
      <Cell align="right" mono value={formatOptionalPercent(item.recent_ipo_win_rate)} />
      <Cell align="right" mono value={formatOptionalPercent(item.recent_ipo_break_rate)} />
      <Cell align="right" content={<ReturnValue value={item.recent_ipo_momentum ?? 0} muted={item.recent_ipo_momentum === undefined} />} />
      <Cell align="right" mono value={formatOptionalPercent(item.recent_ipo_return_volatility)} />
      <Cell align="right" mono value={formatOptionalNumber(item.recent_ipo_count_30d)} />
      <Cell align="right" content={<ReturnValue value={item.revenue_growth ?? 0} muted={item.revenue_growth === undefined} />} />
      <Cell align="right" mono value={formatOptionalPercent(item.gross_margin)} />
      <Cell align="right" content={<ReturnValue value={item.net_margin ?? 0} muted={item.net_margin === undefined} />} />
      <Cell align="right" mono value={formatOptionalNumber(item.sponsor_score)} />
      <Cell align="right" mono value={formatOptionalAllocationPercent(item.actual_allocation_rate)} />
      <Cell align="right" content={<ReturnValue value={item.actual_day1_return_pct ?? 0} muted={item.actual_day1_return_pct === undefined} />} />
      <Cell align="right" content={<ReturnValue value={item.actual_week1_return_pct ?? 0} muted={item.actual_week1_return_pct === undefined} />} />
      <Cell align="right" mono value={formatOptionalPercent(item.actual_cost_pct)} />
    </tr>
  )
}

function Cell({
  align = 'left',
  className = '',
  content,
  mono,
  value,
}: {
  align?: 'left' | 'right'
  className?: string
  content?: React.ReactNode
  mono?: boolean
  value?: string
}) {
  return (
    <td className={`border-b border-r border-white/[0.05] px-3 py-2 ${align === 'right' ? 'text-right' : 'text-left'} ${mono ? 'font-mono' : ''} ${className}`}>
      {content ?? value ?? '—'}
    </td>
  )
}

function BacktestPanel({ metrics }: { metrics: HKIPOBacktestMetrics }) {
  const [sortKey, setSortKey] = useState<BacktestSortKey>('decision_ms')
  const [sortDirection, setSortDirection] = useState<BacktestSortDirection>('desc')
  const subscribedTrades = useMemo(
    () =>
      [...(metrics.trades ?? [])]
        .filter(isSubscribedBacktestTrade)
        .sort((left, right) => compareBacktestTrades(left, right, sortKey, sortDirection)),
    [metrics.trades, sortDirection, sortKey],
  )
  const baselineMetrics = metrics.baseline?.metrics
  const baselineLabel = metrics.baseline?.display_id || metrics.baseline?.id || 'D-baseline'
  const modelLabel = metrics.model?.display_id || metrics.model?.id || '当前冠军'
  const deltaROI = metrics.delta?.roi ?? (metrics.roi - (baselineMetrics?.roi ?? 0))
  const deltaProfit = metrics.delta?.net_profit_hkd ?? (metrics.net_profit_hkd - (baselineMetrics?.net_profit_hkd ?? 0))

  function toggleSort(nextKey: BacktestSortKey) {
    if (sortKey === nextKey) {
      setSortDirection((value) => (value === 'asc' ? 'desc' : 'asc'))
      return
    }
    setSortKey(nextKey)
    setSortDirection(nextKey === 'decision_ms' ? 'desc' : 'asc')
  }

  return (
    <div className="qs-table-shell overflow-hidden">
      <div className="grid gap-4 border-b border-white/[0.08] bg-[#081827] px-4 py-3 lg:grid-cols-[1fr_auto] lg:items-end">
        <div>
          <h2 className="text-base font-semibold text-slate-100">{modelLabel} vs {baselineLabel}</h2>
          <div className="mt-1 text-sm text-slate-400">使用真实中签和实际首日收益结算，对比固定 10 倍融资、同批次平均资金、全部出手的 baseline。</div>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <HeroMetric label="冠军净利" value={`HK$ ${formatMoney(metrics.net_profit_hkd)}`} tone={toneFromNumber(metrics.net_profit_hkd)} />
          <HeroMetric label="基线净利" value={baselineMetrics ? `HK$ ${formatMoney(baselineMetrics.net_profit_hkd)}` : '—'} tone={toneFromNumber(baselineMetrics?.net_profit_hkd ?? 0)} />
          <HeroMetric label="收益差" value={`HK$ ${formatMoney(deltaProfit)}`} tone={toneFromNumber(deltaProfit)} />
          <HeroMetric label="ROI 差" value={formatPercent(deltaROI)} tone={toneFromNumber(deltaROI)} />
        </div>
      </div>
      <div className="max-h-[42vh] overflow-auto">
        <table className="min-w-[1280px] border-separate border-spacing-0 text-xs">
          <thead className="sticky top-0 z-10 bg-[#06111e]">
            <tr className="text-left text-xs text-slate-500">
              <SortableHeader activeKey={sortKey} direction={sortDirection} label="决策日" onClick={() => toggleSort('decision_ms')} sortKey="decision_ms" />
              <SortableHeader activeKey={sortKey} direction={sortDirection} label="代码" onClick={() => toggleSort('stock_code')} sortKey="stock_code" />
              <SortableHeader activeKey={sortKey} align="right" direction={sortDirection} label="公开倍数" onClick={() => toggleSort('public_subscription_multiple')} sortKey="public_subscription_multiple" />
              <SortableHeader activeKey={sortKey} align="right" direction={sortDirection} label="手数" onClick={() => toggleSort('application_lots')} sortKey="application_lots" />
              <SortableHeader activeKey={sortKey} align="right" direction={sortDirection} label="申购额" onClick={() => toggleSort('application_amount_hkd')} sortKey="application_amount_hkd" />
              <SortableHeader activeKey={sortKey} align="right" direction={sortDirection} label="预测获配" onClick={() => toggleSort('predicted_allocation_rate')} sortKey="predicted_allocation_rate" />
              <SortableHeader activeKey={sortKey} align="right" direction={sortDirection} label="实际获配" onClick={() => toggleSort('actual_allocation_rate')} sortKey="actual_allocation_rate" />
              <SortableHeader activeKey={sortKey} align="right" direction={sortDirection} label="预测首日" onClick={() => toggleSort('predicted_day1_return_pct')} sortKey="predicted_day1_return_pct" />
              <SortableHeader activeKey={sortKey} align="right" direction={sortDirection} label="实际首日" onClick={() => toggleSort('actual_exit_return_pct')} sortKey="actual_exit_return_pct" />
              <SortableHeader activeKey={sortKey} align="right" direction={sortDirection} label="预期净额" onClick={() => toggleSort('expected_net_hkd')} sortKey="expected_net_hkd" />
              <SortableHeader activeKey={sortKey} align="right" direction={sortDirection} label="实际收益" onClick={() => toggleSort('realized_pnl_hkd')} sortKey="realized_pnl_hkd" />
            </tr>
          </thead>
          <tbody>
            {subscribedTrades.map((trade, index) => (
              <tr className="text-slate-300 transition hover:bg-white/[0.025]" key={`${trade.decision_ms}-${trade.stock_code}-${index}`}>
                <Cell value={formatDate(trade.decision_ms)} />
                <Cell content={
                  <div>
                    <div className="font-medium text-slate-100">{stockDisplayName(trade)}</div>
                    <div className="mt-0.5 truncate text-[11px] text-slate-500">{stockSecondaryName(trade)}</div>
                    <div className="mt-0.5 font-mono text-[11px] text-slate-600">{trade.stock_code}</div>
                  </div>
                } />
                <Cell align="right" mono value={formatMultiple(trade.public_subscription_multiple)} />
                <Cell align="right" mono value={trade.application_lots ? formatMoney(trade.application_lots) : '—'} />
                <Cell align="right" mono value={`HK$ ${formatMoney(trade.application_amount_hkd ?? 0)}`} />
                <Cell align="right" mono value={formatOptionalAllocationPercent(trade.predicted_allocation_rate)} />
                <Cell align="right" mono value={formatOptionalAllocationPercent(trade.actual_allocation_rate)} />
                <Cell align="right" content={<ReturnValue value={trade.predicted_day1_return_pct ?? 0} muted={trade.predicted_day1_return_pct === undefined} />} />
                <Cell align="right" content={<ReturnValue value={trade.actual_exit_return_pct ?? 0} muted={trade.actual_exit_return_pct === undefined} />} />
                <Cell align="right" mono value={`HK$ ${formatMoney(trade.expected_net_hkd)}`} />
                <Cell align="right" content={<MoneyValue value={trade.realized_pnl_hkd} />} />
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function CalibrationPanel({ report }: { report: HKIPOCalibrationReport }) {
  return (
    <Card className="p-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h2 className="text-base font-semibold text-slate-100">校准结果</h2>
          <div className="mt-1 text-sm text-slate-500">
            {report.model_kind ?? 'ridge_v1'} · 训练 {report.train_count} · 测试 {report.test_count}
          </div>
        </div>
        <div className="grid gap-2 sm:grid-cols-4 xl:grid-cols-7">
          <MiniMetric label="特征数" value={String(report.feature_count ?? 0)} />
          <MiniMetric label="方向率" value={formatPercent(report.test_direction_rate)} />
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
    <div className="qs-panel px-3 py-2">
      <div className="text-[11px] text-slate-500">{label}</div>
      <div className="mt-1 font-mono text-sm text-slate-100">{value}</div>
    </div>
  )
}

function InlineError({ title, error }: { title: string; error: unknown }) {
  const message = error instanceof Error ? error.message : String(error)
  return (
    <div className="border-t border-rose-500/20 px-4 py-3 text-sm text-rose-300">
      <span className="font-semibold text-rose-200">{title}</span>
      <span className="ml-2">{message}</span>
    </div>
  )
}

function HeroMetric({ label, tone, value }: { label: string; tone: 'neutral' | 'up' | 'down'; value: string }) {
  const valueClass = tone === 'up' ? 'text-[var(--qs-positive)]' : tone === 'down' ? 'text-[var(--qs-negative)]' : 'text-slate-100'
  return (
    <div className="qs-panel min-w-[130px] px-3 py-2">
      <div className="text-[11px] text-slate-500">{label}</div>
      <div className={`mt-1 font-mono text-sm font-semibold ${valueClass}`}>{value}</div>
    </div>
  )
}

function SignalPill({ label, tone }: { label: string; tone: 'neutral' | 'accent' | 'up' | 'warn' }) {
  const toneClass = {
    accent: 'border-[var(--qs-accent)]/20 bg-[var(--qs-accent)]/10 text-[var(--qs-accent)]',
    neutral: 'border-sky-500/20 bg-sky-500/10 text-sky-300',
    up: 'border-emerald-500/20 bg-emerald-500/10 text-emerald-300',
    warn: 'border-amber-500/20 bg-amber-500/10 text-amber-300',
  }[tone]
  return <span className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] ${toneClass}`}>{label}</span>
}

function ReturnValue({ muted = false, value }: { muted?: boolean; value: number }) {
  if (muted) {
    return <span className="font-mono text-slate-600">—</span>
  }
  const positive = value >= 0
  const Icon = positive ? ArrowUp : ArrowDown
  return (
    <span className={`inline-flex items-center justify-end gap-1 font-mono ${positive ? 'text-[var(--qs-positive)]' : 'text-[var(--qs-negative)]'}`}>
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

function RiskValue({ value }: { value: number }) {
  const className = value >= 0.45 ? 'text-[var(--qs-negative)]' : value >= 0.25 ? 'text-amber-300' : 'text-[var(--qs-positive)]'
  return <span className={`font-mono ${className}`}>{formatPercent(value)}</span>
}

function ScoreValue({ value }: { value: number }) {
  const className = value >= 0.65 ? 'text-[var(--qs-positive)]' : value <= 0.35 ? 'text-[var(--qs-negative)]' : 'text-slate-300'
  return <span className={`font-mono ${className}`}>{value.toFixed(3)}</span>
}

function MoneyValue({ value }: { value: number }) {
  const className = value >= 0 ? 'text-[var(--qs-positive)]' : 'text-[var(--qs-negative)]'
  return <span className={`font-mono ${className}`}>HK$ {formatMoney(value)}</span>
}

function SortableHeader({
  activeKey,
  align = 'left',
  direction,
  label,
  onClick,
  sortKey,
}: {
  activeKey: BacktestSortKey
  align?: 'left' | 'right'
  direction: BacktestSortDirection
  label: string
  onClick: () => void
  sortKey: BacktestSortKey
}) {
  const active = activeKey === sortKey
  return (
    <th className="border-b border-r border-white/[0.08] px-3 py-2 font-medium">
      <button
        className={`inline-flex w-full items-center gap-1.5 ${align === 'right' ? 'justify-end text-right' : 'justify-start text-left'} transition hover:text-slate-200`}
        onClick={onClick}
        type="button"
      >
        <span>{label}</span>
        {active ? (
          direction === 'asc' ? <ArrowUp className="h-3.5 w-3.5" /> : <ArrowDown className="h-3.5 w-3.5" />
        ) : (
          <ArrowUpDown className="h-3 w-3 text-slate-600" />
        )}
      </button>
    </th>
  )
}

function compareBacktestTrades(left: HKIPOTradeOutcome, right: HKIPOTradeOutcome, sortKey: BacktestSortKey, sortDirection: BacktestSortDirection) {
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

function toneFromNumber(value: number): 'neutral' | 'up' | 'down' {
  if (value > 0) {
    return 'up'
  }
  if (value < 0) {
    return 'down'
  }
  return 'neutral'
}

function stockDisplayName(item: { stock_code: string; name?: string; name_zh?: string }) {
  return item.name_zh?.trim() || item.name?.trim() || item.stock_code
}

function stockSecondaryName(item: { stock_code: string; name?: string; name_zh?: string }) {
  const nameZH = item.name_zh?.trim()
  const name = item.name?.trim()
  if (nameZH && name && nameZH !== name) {
    return name
  }
  return item.stock_code
}

function numericModelID(id: string) {
  const normalized = id.startsWith('gene:') ? id.slice(5) : id
  const parsed = Number(normalized)
  return Number.isFinite(parsed) ? parsed : 0
}

function formatDate(value?: number) {
  if (!value) {
    return '—'
  }
  return formatDateTime(value).split(' ')[0]
}

function formatOptionalPercent(value?: number) {
  return value === undefined || value === 0 ? '—' : formatPercent(value)
}

function formatAllocationPercent(value: number) {
  return formatPercent(value, 3)
}

function formatOptionalAllocationPercent(value?: number) {
  return value === undefined || value === 0 ? '—' : formatAllocationPercent(value)
}

function formatApplicationTiers(item: HKIPOPrediction) {
  const tiers = item.application_lot_tiers ?? []
  if (!item.has_lot_tiers || tiers.length === 0) {
    return '未接入'
  }
  const preview = tiers.slice(0, 4).map((tier) => tier.toLocaleString()).join('/')
  const suffix = tiers.length > 4 ? '/...' : ''
  return `${applicationTierSourceLabel(item.application_lot_tiers_source)} ${tiers.length}档 ${preview}${suffix}`
}

function applicationTierSourceLabel(source?: string) {
  switch (source) {
    case 'official_allotment_result':
      return '官方'
    case 'hkex_prospectus':
    case 'official_prospectus':
      return '招股'
    case 'manual_import':
      return '手工'
    case 'derived_public_offer_cap':
      return '派生'
    default:
      return '阶梯'
  }
}

function formatOptionalNumber(value?: number) {
  return value === undefined || value === 0 ? '—' : formatMoney(value)
}

function formatMultiple(value?: number) {
  return value === undefined || value === 0 ? '—' : `${formatMoney(value)}x`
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
