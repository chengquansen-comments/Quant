import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, BarChart3, Trash2 } from 'lucide-react'

import { Card } from '../../shared/ui/Card'
import { TableSkeleton } from '../../shared/ui/skeletons/TableSkeleton'
import { formatMoney, formatPercent, formatRelative } from '../../shared/lib/format'
import type { InstanceBacktestSummary } from '../../shared/services/dashboard'
import { getDashboard } from '../../shared/services/dashboard'
import { bindInstanceActiveGene, deleteInstance } from '../../shared/services/instances'
import { StatusBadge } from '../../shared/ui/StatusBadge'
import { getCatalogItem } from './strategyCatalog'

export function InstanceListPage() {
  const queryClient = useQueryClient()
  const [confirmID, setConfirmID] = useState<number | null>(null)
  const dashboardQuery = useQuery({
    queryKey: ['dashboard'],
    queryFn: getDashboard,
    refetchInterval: 60000,
  })

  const deleteMutation = useMutation({
    mutationFn: deleteInstance,
    onSuccess: async () => {
      setConfirmID(null)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['dashboard'] }),
        queryClient.invalidateQueries({ queryKey: ['trash'] }),
      ])
    },
  })
  const bindMutation = useMutation({
    mutationFn: (id: number) => bindInstanceActiveGene(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  if (dashboardQuery.isLoading) {
    return <TableSkeleton />
  }

  const portfolios = dashboardQuery.data?.portfolios ?? []
  const instances = dashboardQuery.data?.instances ?? []

  return (
    <Card className="p-6">
      <div className="mb-6 flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100">实例管理</h1>
          <p className="mt-2 text-sm text-slate-500">集中查看所有策略实例的状态、规模与跳转入口。</p>
        </div>
        <Link className="inline-flex items-center gap-2 rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950" to="/instances/new">
          创建新实例
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
      <div className="space-y-3">
        {instances.map((instance) => {
          const portfolio = portfolios.find((row) => row.instance_id === instance.id)
          const catalog = getCatalogItem(instance.template?.strategy_id ?? 'sigbalance-btc-spot')
          const summary = instance.backtest_summary ?? null
          return (
            <div key={instance.id} className="grid gap-4 rounded-lg border border-white/6 bg-white/[0.02] p-4 xl:grid-cols-[minmax(0,1.5fr)_140px_minmax(340px,1.4fr)_120px_auto] xl:items-center">
              <div className="min-w-0">
                <div className="text-base font-semibold text-slate-100">{instance.name}</div>
                <div className="mt-1 text-sm text-slate-500">
                  {catalog?.title ?? instance.template?.name} · {instance.symbol} · 参数 {instance.active_gene_id ? `#${instance.active_gene_id}` : '全局'}
                </div>
              </div>
              <div className="space-y-2">
                <StatusBadge status={instance.status.toLowerCase()} />
                <div className="font-mono text-sm text-slate-100">{formatMoney(portfolio?.total_equity ?? 0)} USDT</div>
              </div>
              <BacktestSummary summary={summary} />
              <div className="text-sm text-slate-400">{formatRelative(instance.created_at)}</div>
              <div className="flex flex-wrap items-center gap-2 xl:justify-end">
                <Link className="rounded-full border border-white/8 px-3 py-2 text-sm text-slate-300 hover:text-[#2dd4bf]" to={`/?instance=${instance.id}`}>
                  Dashboard
                </Link>
                <Link className="inline-flex items-center gap-2 rounded-full border border-white/8 px-3 py-2 text-sm text-slate-300 hover:text-[#2dd4bf]" to={`/backtesting?instance=${instance.id}`}>
                  <BarChart3 className="h-4 w-4" />
                  回测
                </Link>
                <button
                  className="rounded-full border border-white/8 px-3 py-2 text-sm text-slate-300 hover:text-[#2dd4bf] disabled:opacity-60"
                  disabled={bindMutation.isPending}
                  onClick={() => bindMutation.mutate(instance.id)}
                  type="button"
                >
                  同步参数
                </button>
                {confirmID === instance.id ? (
                  <button
                    className="rounded-full border border-rose-500/20 px-3 py-2 text-sm text-rose-300"
                    onClick={() => deleteMutation.mutate(instance.id)}
                    type="button"
                  >
                    确认删除
                  </button>
                ) : (
                  <button
                    className="rounded-full border border-white/8 p-2 text-slate-400 hover:text-rose-300"
                    onClick={() => setConfirmID(instance.id)}
                    type="button"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </Card>
  )
}

function BacktestSummary({
  summary,
}: {
  summary: InstanceBacktestSummary | null
}) {
  if (!summary) {
    return (
      <div>
        <div className="text-xs uppercase tracking-[0.18em] text-slate-600">回测指标</div>
        <div className="mt-2 text-sm text-slate-500">暂无回测数据</div>
      </div>
    )
  }

  return (
    <div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <div className="text-xs uppercase tracking-[0.18em] text-slate-600">回测指标</div>
        <div className="text-xs text-slate-500">{summaryLabel(summary)}</div>
      </div>
      <div className="mt-1 text-xs text-slate-500">{summaryRangeLabel(summary)}</div>
      <div className="mt-2 grid grid-cols-2 gap-x-5 gap-y-2 sm:grid-cols-4">
        <BacktestMetric label="ROI" tone={valueTone(summary.roi)} value={formatPercent(summary.roi)} />
        <BacktestMetric label="年化" tone={valueTone(summary.annualized_roi)} value={formatPercent(summary.annualized_roi)} />
        <BacktestMetric label="最大回撤" tone={summary.max_drawdown >= 0.25 ? 'negative' : 'neutral'} value={formatPercent(summary.max_drawdown)} />
        <BacktestMetric label="超额收益" tone={valueTone(summary.alpha_roi)} value={formatPercent(summary.alpha_roi)} />
      </div>
    </div>
  )
}

function BacktestMetric({
  label,
  tone,
  value,
}: {
  label: string
  tone: 'positive' | 'negative' | 'neutral'
  value: string
}) {
  const valueClass = tone === 'positive' ? 'text-emerald-300' : tone === 'negative' ? 'text-rose-300' : 'text-slate-100'
  return (
    <div className="min-w-0">
      <div className="text-[11px] text-slate-500">{label}</div>
      <div className={`mt-1 truncate font-mono text-sm ${valueClass}`}>{value}</div>
    </div>
  )
}

function summaryLabel(summary: InstanceBacktestSummary) {
  return `最近一次回测 · ${formatRelative(summary.updated_at)}`
}

function summaryRangeLabel(summary: InstanceBacktestSummary) {
  if (!summary.evaluated_from_ms || !summary.evaluated_to_ms) {
    return '范围 — · 时长 —'
  }
  return `范围 ${formatBacktestDate(summary.evaluated_from_ms)} 至 ${formatBacktestDate(summary.evaluated_to_ms)} · 时长 ${formatBacktestDuration(summary)}`
}

function formatBacktestDate(value: number) {
  return new Intl.DateTimeFormat('zh-CN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).format(new Date(value))
}

function formatBacktestDuration(summary: InstanceBacktestSummary) {
  const months = summary.month_count > 0 ? summary.month_count : estimateMonthSpan(summary.evaluated_from_ms, summary.evaluated_to_ms)
  if (months <= 0) {
    return '—'
  }
  const years = Math.floor(months / 12)
  const remainingMonths = months % 12
  return `${years}年${remainingMonths}月`
}

function estimateMonthSpan(fromMS: number, toMS: number) {
  if (!fromMS || !toMS || toMS <= fromMS) {
    return 0
  }
  const from = new Date(fromMS)
  const to = new Date(toMS)
  const months = (to.getUTCFullYear() - from.getUTCFullYear()) * 12 + to.getUTCMonth() - from.getUTCMonth()
  return Math.max(1, months)
}

function valueTone(value: number) {
  if (value > 0) {
    return 'positive' as const
  }
  if (value < 0) {
    return 'negative' as const
  }
  return 'neutral' as const
}
